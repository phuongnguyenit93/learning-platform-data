# Distinguishing Argo CD API Permissions from Target-Cluster Kubernetes RBAC

Permission to call the Argo CD API and permission to call the Kubernetes API are two separate layers. A user allowed to sync an Application does not mean Argo CD's deployment credentials can create every resource in the target cluster. Conversely, someone with a privileged kubeconfig does not automatically receive matching permissions when calling the Argo CD API.

To diagnose accurately, identify **which API receives the request, which principal that API recognizes, and which action/verb is checked**. This lesson builds the two-layer permission model, highlights cases using remote credentials or impersonation, and practices verifying permission decisions without issuing new admin tokens.

## 1. A Sync Operation Passes Through at Least Two Permission Decisions

```mermaid
sequenceDiagram
    participant U as User or pipeline
    participant A as Argo CD API server
    participant C as Sync process
    participant K as Target Kubernetes API
    U->>A: Request Application sync
    A->>A: Authentication and Argo CD RBAC
    A->>A: Check project/window and related conditions
    A->>C: Record valid operation
    C->>K: Create/patch/delete resources with effective credentials
    K->>K: Authentication, authorization, and admission
    K-->>C: Accept or API error
    C-->>U: Operation status
```

Two principals might be:

```text
Argo CD identifies the user request:
  subject = user-12345
  groups = [org:payments:deployers]

Kubernetes identifies the deployment request:
  system:serviceaccount:rbac-layer-lab:lab-sync
```

The Kubernetes principal above is only an example. In real systems, it can come from the installation's service account, remote cluster credentials, cloud authentication mechanisms, or an impersonated service account. Do not swap the principal named in an error with the person who clicked Sync just because they initiated the operation.

## 2. Two RBAC Systems Use Different Objects and Syntax

| Aspect | Argo CD RBAC | Kubernetes RBAC |
|---|---|---|
| API being protected | Argo CD API | Target cluster Kubernetes API |
| Common principals | SSO subject/groups, local accounts, appropriate role tokens | Users, groups, service accounts, or identities via cluster auth |
| Configuration location | `argocd-rbac-cm`, AppProject roles | Role, ClusterRole, RoleBinding, ClusterRoleBinding |
| Resources in rules | `applications`, `projects`, `logs`, `exec`… | `configmaps`, `deployments`, `pods/log`… |
| Actions | `get`, `sync`, `update`, `delete`, or specific actions | API verbs such as `get`, `list`, `watch`, `create`, `patch`, `delete` |
| Scope | Argo CD permission objects, e.g., `payments/checkout-prod` | API group, resource/subresource, namespace, optionally object name |
| Decision enforcer | Argo CD server/corresponding evaluator | Kubernetes authorization layer |

Argo CD example:

```csv
p, role:payments-deployer, applications, sync, payments/checkout-prod, allow
g, org:payments:deployers, role:payments-deployer
```

Kubernetes example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-writer
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
```

The two rules do not replace each other. An Argo CD line does not create a Kubernetes RoleBinding. A Kubernetes Role does not add an `applications, sync` rule to Argo CD. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/), [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### The same word "role" does not mean the same role object

`role:payments-deployer` in an Argo CD policy is not a Kubernetes Role named `payments-deployer`. `proj:payments:deployer` is an AppProject role subject, nor is it a Kubernetes service account.

If an organization uses identical group names across both Argo CD's IdP and Kubernetes authentication, permissions are still decided by each API's own configuration. Matching group strings do not synchronize the two policy sets.

## 3. Credential Sources on the Target Cluster

### Cluster hosting the Argo CD installation

In an in-cluster model, Argo CD may use credentials from a service account associated with components running in the cluster. However, reading the controller Pod's `serviceAccountName` only gives part of the picture; you still need to check cluster/destination settings and whether impersonation is active.

Do not assume service account names are identical across all installation methods. Helm charts, custom manifests, or deployment configs can change names and permissions.

### Remote clusters

Argo CD maintains registered cluster configurations, including server and credential mechanisms. Depending on the environment, configurations may use bearer tokens, certificates, exec providers, or cloud identity integration. Do not infer the remote principal from the Argo CD controller Pod's service account in the management cluster. [Argo CD: Declarative cluster setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

False inference example:

```text
Controller Pod runs with SA argocd-controller on management cluster
    -> conclude every request to remote clusters uses that same SA
```

What must be verified is the actual credentials used by the destination config and the principal recognized by the remote API. Two service accounts sharing the same name string in two clusters do not make their credentials interchangeable.

### When sync impersonation is enabled

Argo CD supports using a configured service account per destination via impersonation. Sample mapping in an AppProject:

```yaml
spec:
  destinationServiceAccounts:
    - server: https://kubernetes.default.svc
      namespace: rbac-layer-lab
      defaultServiceAccount: lab-sync
```

A mapping neither enables the feature nor creates Roles/RoleBindings. It requires a supporting version/CRD, proper system configuration, and impersonate permissions for the initial principal. The target service account still needs API permissions for the operations it will execute. [Argo CD: Application Sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

Do not enable an instance-wide feature just to run a permission-layer exercise on a shared system. If an integrated impersonation lab is needed, prepare an isolated installation or use an environment configured by operators for that purpose.

### Version-dependent behavior

Record the server version and effective configuration. The Argo CD 3.4 to 3.5 upgrade guide notes that impersonation was extended to server operations such as reading logs, events, deleting resources, and resource actions, rather than only sync as before. Consequently, Kubernetes permissions required for UI/API operations can change upon upgrade. [Argo CD: Impersonation extended to server operations](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/3.4-3.5/#impersonation-extended-to-server-operations).

Also understand what happens when no matching mapping exists. Versions/configurations may require a mapping or allow fallback depending on enforcement settings; do not guess that every Application uses a dedicated service account just because the impersonation flag is on.

## 4. Deployment Service Account Differs from Workload Service Account

A Deployment manifest may declare:

```yaml
spec:
  template:
    spec:
      serviceAccountName: application-runtime
```

This field selects the service account for workload Pods; it is not an instruction telling Argo CD to use `application-runtime` to patch the Deployment during sync.

| Identity | Responsibility |
|---|---|
| Argo CD user principal | Requests `get`/`sync`/`update`/`delete` via Argo CD API |
| Target-cluster deployment principal | Sends API requests to create/modify/delete resources per operation |
| Application Pod service account | Used by the workload per config when the Pod runs and calls APIs if applicable |

If a sync error says the deployment principal cannot patch a Deployment, granting permissions to the runtime service account will likely not affect the denied request. Conversely, a successful sync does not prove the application inside the Pod has whatever Kubernetes API permissions it needs.

Distinguishing these three identities avoids adding permissions to the wrong RoleBinding simply because a service account name looks related to the application.

## 5. One Argo CD Action Can Require Multiple Kubernetes API Verbs

There is no simple "sync = create" mapping. An operation may need to read state, create missing resources, update existing ones, or prune excess resources.

| Task via Argo CD | Typical Argo CD check | Related Kubernetes API to verify |
|---|---|---|
| View Application | `applications, get` | Display may use cache and system read activity; do not directly infer viewer `kubectl` permissions |
| Sync creating new ConfigMap | `applications, sync` | Appropriate read/discovery and `create` ConfigMap |
| Sync updating ConfigMap | `applications, sync` | `get`, `patch`, or `update` depending on actual strategy |
| Sync with prune | `applications, sync` and sync conditions | `delete` on pruned resources, plus other operation actions |
| View Pod logs via Argo CD | `logs, get` per policy | Pod read and `pods/log` permissions of effective principal per version |
| Exec via Argo CD | `exec, create` per config | `pods/exec` subresource permissions of executing principal |
| Resource action | Specific action in Argo CD policy | API verbs depend on the executed action |

This is an investigative guide, not a complete least-privilege baseline for every installation. The control plane also requires discovery/list/watch and other resources; do not use a lab ConfigMap-writer Role as a complete template for registering every cluster.

### Naming differences in rules

- AppProject resource rules use `group` and Kind, such as `apps` + `Deployment`.
- Kubernetes Roles use `apiGroups` and API resources, such as `apps` + `deployments`.
- Argo CD RBAC uses Argo CD resources such as `applications` and objects like `project/app`.

Using the wrong naming scheme for another layer is a common reason a rule has no effect.

## 6. Two-Layer Permission Matrix

Holding other conditions constant, consider a request through the Argo CD API:

| User allowed by Argo CD? | Deployment principal allowed Kubernetes API request? | Outcome to understand |
|---|---|---|
| No | No | Request blocked at Argo CD layer; deployment path not yet tested |
| No | Yes | Controller permissions do not let the user bypass Argo CD RBAC |
| Yes | No | Operation may start but fails at the Kubernetes API |
| Yes | Yes | Both permission layers align for those checks; still needs project/window/render/admission and other steps |

A `can-i` returning `Yes` on one side only proves the decision for the queried parameters on that side. It does not prove the object exists, manifests are valid, or every request in a complex sync is permitted.

### Administrative privileges do not transfer across systems

Argo CD's `role:admin` is not Kubernetes' `cluster-admin` ClusterRole. Kubernetes `cluster-admin` also does not automatically create an Argo CD admin login session.

Nevertheless, very broad permissions on the cluster hosting the control plane can permit editing Argo CD ConfigMaps/Secrets or workloads, thereby indirectly affecting the system. Two layers being mechanically independent does not mean someone who can edit the control plane itself cannot alter permission settings. Evaluate configuration governance paths too when designing separation of duties.

## 7. Identifying the Denying Layer

### Argo CD permission error

Information to look for:

```text
resource: applications
action: sync
object: rbac-layer-lab/layer-demo
subject: Argo CD login identity
```

If a role only has `get`, the user can read but cannot sync. Adding a ConfigMap RoleBinding in the target cluster will not make a `sync` policy line appear in Argo CD.

### Kubernetes authorization error

Example message using a lab identity:

```text
configmaps "layer-demo" is forbidden:
User "system:serviceaccount:rbac-layer-lab:lab-sync"
cannot patch resource "configmaps" in API group ""
in the namespace "rbac-layer-lab"
```

Valuable investigative parts are principal, verb, API group, resource, and namespace. Inspect the effective Role/RoleBinding for that principal in the exact cluster.

### Project or deployment condition error

If the message states the repository/destination/resource is not permitted by the project, or sync is blocked by a window, that is not the same issue as a Kubernetes RoleBinding missing `patch`.

### Pre-RBAC errors

Connection timeouts, TLS errors, expired cluster credential tokens, or Kubernetes authentication errors must be resolved at their respective layers. Do not grant `cluster-admin` to fix a certificate error or unreachable endpoint.

## 8. Three Contexts Must Be Recorded Separately

| Variable/context | Meaning |
|---|---|
| `ARGO_CONTEXT` | Argo CD CLI server and credentials |
| `CONTROL_CONTEXT` | Kubeconfig pointing to the cluster holding Application/AppProject objects |
| `TARGET_CONTEXT` | Kubeconfig pointing to the target cluster for workload resources |

Two clusters may be the same physical cluster, yet you still need to know each command's target. Do not inspect a RoleBinding in the management cluster when the error occurred in a remote target cluster.

When supported, you can inspect the current `kubectl` principal:

```bash
kubectl --context training-target auth whoami -o json
```

This is the principal of the calling kubeconfig, not necessarily the principal Argo CD uses. [Kubernetes: kubectl auth whoami](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_whoami/).

Similarly:

```bash
argocd account get-user-info --argocd-context training-argocd
```

This is current Argo CD session info, not the service account on the target cluster. If the CLI uses an environment token, verify the actual principal without printing token values in reports.

## 9. Practice Two Independent Decisions in a Lab Environment

The lab has two parts:

- A local Argo CD policy allowing a simulated subject to sync an Application.
- A dedicated service account and Role in a lab namespace to test Kubernetes verbs.

The two parts **do not automatically link the lab service account to a running Argo CD**. We use them to observe that changing permissions in one layer does not fix policies in the other. If end-to-end testing is desired, you need an environment configured with the right deployment principal as in section 10.

### 9.1. Local Argo CD policy

Save `argo-api-lab.csv`:

```csv
p, role:layer-deployer, applications, get, rbac-layer-lab/layer-demo, allow
p, role:layer-deployer, applications, sync, rbac-layer-lab/layer-demo, allow
g, lab:developer, role:layer-deployer
```

Check:

```bash
argocd admin settings rbac validate --policy-file argo-api-lab.csv

argocd admin settings rbac can lab:developer sync applications rbac-layer-lab/layer-demo \
  --policy-file argo-api-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can lab:developer delete applications rbac-layer-lab/layer-demo \
  --policy-file argo-api-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Expect `sync` `Yes`, `delete` `No`. The subject is a simulated string; no real account or Application needs to exist. Some CLI versions still require a valid Kubernetes client config to run `admin settings` commands; passing a policy file keeps the evaluated policy source explicit without applying it to the cluster. [Argo CD CLI: rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

`No` cases may return exit code 1 per CLI behavior; that is the expected result, not an error to turn into `Yes`.

### 9.2. Prepare a dedicated Kubernetes namespace and principal

Namespace `rbac-layer-lab` is pre-created for the lesson with no real data or workloads. The person performing this section needs permissions to create RBAC resources in the lab namespace and impersonation permissions to query as the service account. Do not grant broad permissions to the Argo CD installation just to complete the lesson.

Bash variables:

```bash
TARGET_CONTEXT=training-target
TARGET_NAMESPACE=rbac-layer-lab
KUBE_PRINCIPAL=system:serviceaccount:rbac-layer-lab:lab-sync

kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
```

Manifest `kube-rbac-lab.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-sync
  namespace: rbac-layer-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-configmap-access
  namespace: rbac-layer-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-sync-binding
  namespace: rbac-layer-lab
subjects:
  - kind: ServiceAccount
    name: lab-sync
    namespace: rbac-layer-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lab-configmap-access
```

Inspect the manifest to confirm the right namespace and read-only ConfigMap permissions. Apply in the lab cluster with an appropriately authorized principal:

```bash
kubectl --context "$TARGET_CONTEXT" apply -f kube-rbac-lab.yaml
```

No tokens are issued or printed in this lesson. Creating a service account does not automatically grant ConfigMap create/patch permissions; the RoleBinding links only the read permissions shown.

### 9.3. Query as the exact principal using impersonation

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i get configmaps --as="$KUBE_PRINCIPAL"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i create configmaps --as="$KUBE_PRINCIPAL"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i patch configmaps --as="$KUBE_PRINCIPAL"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i delete configmaps --as="$KUBE_PRINCIPAL"
```

Assuming the lab principal holds no other grants, expect `get` `yes` and `create`/`patch`/`delete` `no`. `kubectl auth can-i` supports authorization checks and includes service account impersonation examples in Kubernetes documentation. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If the command is rejected because the caller lacks impersonate permissions, that means **the check could not be run under the target identity**, not a conclusion that `lab-sync` lacks ConfigMap permissions. Note the limitation and use results gathered by an operator with proper permissions; do not borrow another service account's token to test instead.

Impersonation itself is protected by dedicated Kubernetes permissions. When reproducing other principals/claims in real environments, reproduce all attributes relevant to authorization rather than guessing a single username. [Kubernetes: User impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation).

### 9.4. Why omitting `--as` leads to false conclusions

Compare with:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i patch configmaps
```

The result here reflects the current `kubectl` credentials' permissions. If the practitioner uses an administrative account, it can return `yes` while `lab-sync` returns `no`. Those are two different principals, not two tools contradicting each other.

Do not write in reports "the controller has patch permission because I could run `kubectl`." State the exact principal tested on every line.

### 9.5. Open only Kubernetes permissions in the lab

In the lab file's Role, change `verbs` to:

```yaml
verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
```

Keep the exact ConfigMap resource and lab namespace, re-apply the file, and run checks as `KUBE_PRINCIPAL`. Expect `create`/`patch`/`delete` to flip to `yes` provided no other condition affects authorization.

Now re-run the Argo CD `delete` check on the CSV file. It remains `No` because you did not edit the Argo CD policy. Conversely, `sync` in the file was already `Yes` even when the Kubernetes principal only had read access.

Kubernetes RBAC is additive; a read Role does not create a deny against permissions a principal received from another binding. If initial results already show `yes` for patch/delete, inspect other grants on the principal rather than deleting shared bindings to force lab results to match the table. [Kubernetes: Role and ClusterRole](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole).

### 9.6. Narrow Argo policy while keeping the Kubernetes Role unchanged

Remove the `sync` line from the lab CSV file, keeping `get`:

```csv
p, role:layer-deployer, applications, get, rbac-layer-lab/layer-demo, allow
g, lab:developer, role:layer-deployer
```

Validate and re-query Argo `sync`. Expect `No`. Kubernetes `can-i patch` as `lab-sync` remains `yes` because the Kubernetes Role did not change.

Summary results table:

| Stage | Argo subject allowed `sync` per file? | Lab SA allowed to `patch` ConfigMap? |
|---|---|---|
| CSV has `sync`, Role read-only | Yes | No |
| CSV has `sync`, Role adds write | Yes | Yes |
| CSV removes `sync`, Role keeps write | No | Yes |

This demonstrates independent decisions. No real sync call used the lab SA, so do not claim it as proof of successful Argo CD–Kubernetes integration.

### 9.7. Clean up the lab exercise

If the SA/Role were created solely for this standalone check and are not referenced by any Application or workflow, delete only the lab objects:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  delete rolebinding/lab-sync-binding role/lab-configmap-access serviceaccount/lab-sync
```

Do not delete a namespace prepared by another workflow. The local CSV file created no permissions on the server, so there are no server permissions to revoke from it. If using the integrated lab in the next section, handle Applications/resources per plan before deleting the deployment principal they reference.

## 10. Cross-Checking with a Real Application When an Integrated Environment Exists

This section applies to a prepared lab Application whose deployment principal has been confirmed by operators. Do not alter cluster credentials or enable system-wide impersonation to wire the SA from section 9 into production.

### 10.1. Check the Argo CD caller side

```bash
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd
APP=layer-demo

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications rbac-layer-lab/layer-demo \
  --argocd-context "$ARGO_CONTEXT"

argocd app get "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Record project, destination, revision, and current status. The permission object must match the installation's Application namespace model; do not infer from a target namespace name that it is always the project name.

### 10.2. Confirm the deployment principal

Evidence may include:

- The registered cluster's authentication mechanism, confirmed by the credential owner.
- Effective impersonation configuration and `destinationServiceAccounts` if used.
- API error messages containing principal/verb/resource/namespace.
- Kubernetes audit logs when configured and accessible to the investigator.

Do not print cluster Secrets or bearer tokens to identify the principal. You need credential type and identity details, not secret values. Auditing can provide evidence of API requests and identities; do not assume every cluster enables audit logging or retains the same level of detail. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### 10.3. Query the exact Kubernetes verb at the exact destination

If the error states ConfigMap patch is forbidden, check `patch configmaps` for the effective principal in that namespace. If the error mentions `list`/`watch` for observation, adding only `create` will not solve it. If the error says impersonation is forbidden, inspect the initial principal and impersonation permissions, not just the target SA's Role.

Combine findings with project/window policies and manifest contents. Avoid opening a broad ClusterRoleBinding when the actual issue is a single verb on a defined namespaced resource kind.

## 11. Workflow for Investigating a `Forbidden` Sync

1. **Read the error source.** Was the request rejected immediately by the Argo CD API, did the operation report a project error, or did the Kubernetes API reject a specific request?
2. **Record the exact principals.** On Argo's side, which user/group/role; on Kubernetes' side, which credentials or effective SA?
3. **Record permission parameters.** Argo: resource/action/object. Kubernetes: verb/group/resource/subresource/namespace/name.
4. **Confirm destination.** Inspect the exact cluster and namespace; do not use a convenient context pointing elsewhere.
5. **Check permissions without writing.** Use appropriate `can-i` checks or evidence supplied by an authorized operator.
6. **Check other condition layers.** AppProject, windows, authentication/TLS, admission, and rendering.
7. **Fix narrowly at the right source.** Update the relevant policy or binding via its official management source, then re-verify both allow and expected-deny cases.

Worksheet:

```text
Application namespace/name/project:
Destination cluster/namespace:
Argo CD version and operation type:
Argo caller principal:
Argo resource/action/object permission result:
Destination credential mechanism:
Impersonation/mapping/enforcement if any:
Effective Kubernetes principal:
Denied verb/group/resource/subresource/namespace/name:
Evidence and verification results:
Policy/binding source to modify:
```

A proper fix must explain why it resolves the denied request without unintentionally opening other scopes. "Added admin and sync worked" provides no evidence of least privilege.

## 12. Self-Check

**1. If `argocd account can-i sync ...` returns `Yes`, is that enough to conclude the controller can create a Namespace?**

No. That is an Argo CD permission decision. Project resource policy, Kubernetes principal, `create` Namespace permissions, and other conditions still apply.

**2. If `kubectl auth can-i patch deployments` using a personal account returns `Yes`, can we conclude Argo CD has patch permission?**

No. You must identify the principal Argo CD actually uses at the destination and test that exact principal.

**3. Will adding a RoleBinding for `application-runtime` fix a `lab-sync` sync error?**

No. A Pod's runtime SA and the deployment principal are two different identities.

**4. Why do Roles use `configmaps` while AppProject rules use `ConfigMap`?**

Two different schemas: Kubernetes RBAC uses API resource names, whereas AppProject resource rules use Kind.

**5. Does enabling impersonation guarantee every operation in every version uses the exact same principal as sync?**

Do not assume so. Check server version, mapping/enforcement, and supported operations; the 3.5 upgrade guide notes changes extending to server operations.

**6. Can someone with Kubernetes write permissions but no Argo CD `sync` sync via the Argo API?**

Not from those Kubernetes permissions. The two decisions are enforced by two different APIs.

When analyzing permissions, tie each conclusion to a specific API, principal, and operation. Doing so separates Argo CD caller errors from deployment credential errors and keeps permission changes strictly scoped to what is needed.