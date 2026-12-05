# Revoking Permissions, Auditing Broad Grants, and Testing 403 Errors

In the **RBAC Authorization** chapter of the **SPRING_CLOUD_KUBERNETES** module, granting permissions is only half the job. When an application drops a feature, switches how it loads configuration, or finishes a pilot phase, unused permissions must be revoked and proven to be denied.

This lesson builds a three-part workflow: identify all relevant permission grant paths, narrow them to actual needs, then verify both retained functionality and that revoked requests receive `403 Forbidden`. The running example is the orders application that needs to read only a single ConfigMap by name; previously broad ConfigMap and Secret read permissions must be removed.

The RBAC-modifying commands in this lesson are intended for a lab environment and a lab management identity. They are not commands the business application itself should be permitted to run.

## 1. Define the Target Outcome Before Revoking

A request like "remove orders' broad permissions" is not concrete enough to verify. Turn it into a behavior matrix:

| Request by the Orders Application | Desired Final State |
| --- | --- |
| Get ConfigMap `orders-service` in the application namespace | Allowed |
| Get a ConfigMap not belonging to orders | Denied |
| List or watch all ConfigMaps in the namespace | Denied if the app does not need watching |
| Get, list, or watch Secrets via the Kubernetes API | Denied if the app does not use this path |
| Write ConfigMaps, modify Deployments, manage RBAC | Denied |
| Read the same resource type in another namespace | Denied unless clearly required |

For a Configuration Watcher, the matrix differs: `list/watch` permissions on watched sources may still need to be kept. Revoking permissions must follow deployed feature choices rather than applying one rule set to every Spring process.

### A Narrow Role Does Not Override a Broad Role

Kubernetes RBAC adds permissions from rules applying to an identity; there is no `deny` rule for a narrow Role to negate permissions granted elsewhere. Therefore, creating an extra Role that only gets one ConfigMap does not remove Secret read permissions from an old binding. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

You can picture it as:

```mermaid
flowchart LR
    A["ServiceAccount orders-app"] --> B["Dedicated config binding"]
    A --> C["Legacy broad read binding"]
    A --> D["Binding granted to ServiceAccount group"]
    B --> E["Effective permission set"]
    C --> E
    D --> E
```

Revoking one grant path achieves the goal only if no other path grants that same permission.

## 2. Identify the Real Identity and Related Bindings

### 2.1. Start from Running Pods

Check both the Deployment template and current Pods:

```powershell
kubectl -n shop-prod get deployment orders-service -o jsonpath="{.spec.template.spec.serviceAccountName}"

kubectl -n shop-prod get pods -l app=orders-service -o custom-columns=NAME:.metadata.name,SERVICEACCOUNT:.spec.serviceAccountName
```

The Deployment having a changed account does not mean every old Pod has been replaced. If no dedicated account is declared, Pods are assigned the namespace's `default` ServiceAccount. Account assignment is described in [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Example identity to audit:

```text
ServiceAccount: shop-prod/orders-app
Username: system:serviceaccount:shop-prod:orders-app
```

Also verify whether the client uses external credentials instead of the Pod's token. A test under the right ServiceAccount does not represent an actual process using an operator's kubeconfig.

### 2.2. Do Not Miss Group-Granted Permissions

A ServiceAccount is identified by its username and corresponding groups. Subjects to examine include:

```text
ServiceAccount shop-prod/orders-app
User system:serviceaccount:shop-prod:orders-app
Group system:serviceaccounts
Group system:serviceaccounts:shop-prod
Group system:authenticated
```

Both ServiceAccount groups and username conventions are described in [Authenticating](https://kubernetes.io/docs/reference/access-authn-authz/authentication/). A binding granted to a group can keep granting permissions even after the direct binding to the ServiceAccount is deleted.

### 2.3. List Bindings Across a Sufficiently Broad Scope

An auditor with RBAC read permissions can start with:

```powershell
kubectl get rolebindings -A -o wide
kubectl get clusterrolebindings -o wide
```

A RoleBinding resides in the target namespace where permissions are granted, not necessarily the same namespace as the ServiceAccount. A ClusterRoleBinding applies cluster-wide per the referenced ClusterRole. See the structure of [RoleBinding](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/) and [ClusterRoleBinding](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-binding-v1/).

The following PowerShell snippet filters bindings associated with a ServiceAccount and its typical groups:

```powershell
$saNamespace = "shop-prod"
$saName = "orders-app"
$saIdentity = "system:serviceaccount:" + $saNamespace + ":" + $saName
$saGroups = @(
    "system:serviceaccounts",
    "system:serviceaccounts:$saNamespace",
    "system:authenticated"
)

$roleBindingsJson = kubectl get rolebindings -A -o json
if ($LASTEXITCODE -ne 0) { throw "Failed to read all RoleBindings." }
$roleBindings = ($roleBindingsJson | ConvertFrom-Json).items

$clusterBindingsJson = kubectl get clusterrolebindings -o json
if ($LASTEXITCODE -ne 0) { throw "Failed to read all ClusterRoleBindings." }
$clusterBindings = ($clusterBindingsJson | ConvertFrom-Json).items

$matchedBindings = foreach ($binding in @($roleBindings) + @($clusterBindings)) {
    foreach ($subject in @($binding.subjects)) {
        $subjectNamespace = $subject.namespace
        if (-not $subjectNamespace) {
            $subjectNamespace = $binding.metadata.namespace
        }

        $matchesServiceAccount = (
            $subject.kind -eq "ServiceAccount" -and
            $subject.name -eq $saName -and
            $subjectNamespace -eq $saNamespace
        )
        $matchesUser = (
            $subject.kind -eq "User" -and
            $subject.name -eq $saIdentity
        )
        $matchesGroup = (
            $subject.kind -eq "Group" -and
            $saGroups -contains $subject.name
        )

        if ($matchesServiceAccount -or $matchesUser -or $matchesGroup) {
            [pscustomobject]@{
                BindingKind = $binding.kind
                Namespace = $binding.metadata.namespace
                Binding = $binding.metadata.name
                RoleKind = $binding.roleRef.kind
                Role = $binding.roleRef.name
                SubjectKind = $subject.kind
                Subject = $subject.name
            }
        }
    }
}

$matchedBindings | Format-Table -AutoSize
```

This is a reference-discovery helper, not an engine computing all effective permissions. Inspect every discovered Role/ClusterRole and test actual permissions. If the inventory command gets Forbidden, record the unaudited scope; never treat an incomplete list as proof that "no bindings remain."

For each match, inspect the referenced object:

```powershell
kubectl -n shop-prod get role orders-config-reader -o yaml
kubectl get clusterrole shared-application-reader -o yaml
```

Substitute names and namespaces from actual output; never infer permissions solely from names like `reader`, `view`, or `application`.

## 3. Identify Broad Permissions and Their Source

Audit against business requirements while watching for these signs:

| Sign | What to Verify |
| --- | --- |
| `verbs: ["*"]` or `resources: ["*"]` | Are unused verbs/resources being granted to the app? |
| ClusterRoleBinding for a single-namespace app | Is cluster scope genuinely needed? |
| Get/list/watch Secrets with no clear need | Is Secret data being exposed unintentionally? |
| Permission to create Pods or workloads | Can it run processes with stronger data or identities? |
| `pods/exec`, token creation, `impersonate`, `bind`, `escalate` | Why would a runtime application need these capabilities? |
| Binding to `default` or a broad ServiceAccount group | How many workloads inherit those same permissions? |
| Config write rules on a read-only application | Can `create/update/patch/delete` be removed? |

Secret `list/watch` permissions can also return contents. Workload creation rights also carry indirect impact through mounted resources or selected ServiceAccounts. These risks are explained in [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

### Inspect Aggregated ClusterRoles

If a ClusterRole has `aggregationRule`, effective rules are aggregated from ClusterRoles matching the selector. When auditing, check the aggregation sources too; editing controller-managed rules directly may not persist.

`aggregationRule` structure is described in [ClusterRole API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/cluster-role-v1/). This is why you must inspect the live running objects rather than reading only a YAML snippet handed down in deployment docs.

### Locate the Desired-State Owner

Before modifying permissions, identify which manifest, Helm release, operator, or GitOps workflow creates the binding. If a controller still declares the broad binding as desired state, direct deletion can be reverted.

Kubernetes default roles also have their own reconciliation mechanism. Do not bulk-edit `system:` objects to narrow application permissions; see default roles and auto-reconciliation in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

For business workloads, you should normally replace bindings owned by the application team and update the corresponding deployment source.

## 4. Build a Verifiable Revocation Plan

A typical plan can proceed in order:

1. Record the identity, enabled features, and requests to retain.
2. Snapshot current permission results and granting bindings.
3. Create or confirm the narrow Role/RoleBinding serving retained functionality.
4. Remove the exact broad binding or subject that should no longer hold permissions.
5. Re-verify both allowed requests and denied requests.
6. Test the workload on fresh startup, refresh, or watch reconnection.
7. Update desired state and save post-change evidence.

Example change record:

```text
Workload: orders-service
Identity: shop-prod/orders-app
Keep: get ConfigMap orders-service in shop-prod
Remove: reading other ConfigMaps, reading Secrets via API, watching config
Grant source to remove: RoleBinding orders-legacy-read
Expected impact: no discovery or watcher in this process
Verification: primary config request succeeds; revoked requests receive Forbidden
```

If the broad Role is shared, editing that Role affects all bound subjects. For a single workload, you may need to separate the identity or binding first.

A RoleBinding's `roleRef` is immutable. Instead of trying to patch it to another Role, create a new binding pointing to the narrow Role and then delete the old binding after verification. This field restriction is described in [RoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/).

The "grant narrow first, remove broad second" order fits routine permission tightening. When handling a compromised identity, prioritize cutting access per incident procedures; do not leave broad permissions active by default just to avoid disruption.

## 5. Lab: Keep Dedicated Config Permissions and Revoke Broad Reads

### 5.1. Model and Prerequisites

The lab uses an existing `rbac-revoke-lab` namespace, ServiceAccount `orders-app`, two ConfigMaps, and one dummy Secret. Do not use production data for the lab Secret.

One narrow binding holds `get` on `orders-service`. Binding `orders-legacy-read` simulates legacy permissions granting broad ConfigMap and Secret reads. The goal is to delete the legacy binding while keeping the primary config-reading path intact.

### 5.2. Initial-State Manifests

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-app
  namespace: rbac-revoke-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: rbac-revoke-lab
data:
  app.config.revision: "cfg-1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: unrelated-config
  namespace: rbac-revoke-lab
data:
  app.owner: "another-application"
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-only-secret
  namespace: rbac-revoke-lab
type: Opaque
stringData:
  demo-value: "lab-only-no-real-credential"
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: rbac-revoke-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-service"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader
  namespace: rbac-revoke-lab
subjects:
  - kind: ServiceAccount
    name: orders-app
    namespace: rbac-revoke-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: legacy-config-reader
  namespace: rbac-revoke-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-legacy-read
  namespace: rbac-revoke-lab
subjects:
  - kind: ServiceAccount
    name: orders-app
    namespace: rbac-revoke-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: legacy-config-reader
```

If saving the block above as `rbac-revoke-lab-initial.yaml` in the learning environment, the lab administrator applies:

```powershell
kubectl apply -f .\rbac-revoke-lab-initial.yaml
```

The Secret holds only a dummy value so an object exists when testing requests. Using `stringData` in the manifest helps populate lab data; do not turn manifests into storage for real credentials. See resource characteristics in [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 6. Record Permissions Before Making Changes

The commands below use impersonation. The tester must be permitted to impersonate the corresponding identity. Do not grant impersonation permissions to the application just to run these checks.

```powershell
$labNamespace = "rbac-revoke-lab"
$workloadIdentity = "system:serviceaccount:" + $labNamespace + ":orders-app"

kubectl auth can-i get configmaps/orders-service --as=$workloadIdentity -n $labNamespace
kubectl auth can-i get configmaps/unrelated-config --as=$workloadIdentity -n $labNamespace
kubectl auth can-i list configmaps --as=$workloadIdentity -n $labNamespace
kubectl auth can-i watch configmaps --as=$workloadIdentity -n $labNamespace
kubectl auth can-i get secrets/lab-only-secret --as=$workloadIdentity -n $labNamespace
kubectl auth can-i list secrets --as=$workloadIdentity -n $labNamespace
kubectl auth can-i watch secrets --as=$workloadIdentity -n $labNamespace
kubectl auth can-i patch configmaps/orders-service --as=$workloadIdentity -n $labNamespace
```

Syntax for checking a request by verb/resource/name is described in [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Expected results if no extra permissions are granted:

| Request | Before Revocation | After Revocation |
| --- | --- | --- |
| Get `configmaps/orders-service` | yes | yes |
| Get `configmaps/unrelated-config` | yes | no |
| List ConfigMaps | yes | no |
| Watch ConfigMaps | yes | no |
| Get `secrets/lab-only-secret` | yes | no |
| List Secrets | yes | no |
| Watch Secrets | yes | no |
| Patch `configmaps/orders-service` | no | no |

You can use `can-i --list` as supporting context, yet you still must verify every critical request with its exact name, namespace, and verb.

When explicitly adding `--as-group`, simulate all required groups. Do not pass an arbitrary group and assume you reproduced the workload identity. The impersonation implementation distinguishes explicitly specified groups from inferred ServiceAccount groups; see [Kubernetes impersonation filter](https://github.com/kubernetes/apiserver/blob/v0.34.0/pkg/endpoints/filters/impersonation.go).

## 7. Revoke the Exact Grant Path

In the lab, use the management identity to delete the exact legacy binding:

```powershell
kubectl -n rbac-revoke-lab delete rolebinding orders-legacy-read
```

Do not pass `--as=$workloadIdentity` for this administrative operation: the application does not need permission to edit RBAC itself.

The command targets a specific object rather than deleting the whole namespace, ServiceAccount, or shared Role. Deletion syntax by type and name is described in [kubectl delete](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_delete/).

Verify the narrow binding remains intact:

```powershell
kubectl -n rbac-revoke-lab get rolebinding orders-config-reader -o yaml
kubectl -n rbac-revoke-lab get rolebinding orders-legacy-read
```

The second command is expected to return NotFound because **the binding object was deleted**. This is not yet proof that the workload's Secret read requests are denied; permission checks must be executed separately.

The `legacy-config-reader` Role can remain after deleting the binding. A Role alone grants no permissions to a ServiceAccount; an active binding is required. You do not need to delete a shared Role just to remove permissions from one workload.

### Persist the Change in Desired State

The final-state manifest must omit the `orders-legacy-read` binding. Do not re-apply the original initial-state manifest after the lab, as it will recreate the broad binding.

Running `kubectl apply` on a new file containing only the narrow binding does not automatically delete unmentioned legacy bindings. Pruning is a separate option whose scope must be carefully managed; see [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/). With GitOps, use your deployment workflow's object management and deletion mechanisms.

## 8. Test 403 Errors with Real Requests

### 8.1. First Keep a Positive Check

Use the same workload identity to read the still-permitted source:

```powershell
kubectl --as=$workloadIdentity get --raw "/api/v1/namespaces/rbac-revoke-lab/configmaps/orders-service"
```

The output must contain the orders ConfigMap. This check proves requests reach the API server and the test identity traverses the expected authentication/impersonation path.

### 8.2. Send Revoked Requests

```powershell
kubectl --as=$workloadIdentity get --raw "/api/v1/namespaces/rbac-revoke-lab/secrets/lab-only-secret"

kubectl --as=$workloadIdentity get --raw "/api/v1/namespaces/rbac-revoke-lab/configmaps"

kubectl --as=$workloadIdentity get --raw "/api/v1/namespaces/rbac-revoke-lab/configmaps?watch=true&timeoutSeconds=5"
```

These requests sequentially test Secret `get`, ConfigMap `list`, and opening a **new watch**. Expect `Forbidden` for the exact resource and identity, not merely a non-zero exit code.

An illustrative Status response:

```json
{
  "apiVersion": "v1",
  "kind": "Status",
  "status": "Failure",
  "message": "secrets \"lab-only-secret\" is forbidden: User \"system:serviceaccount:rbac-revoke-lab:orders-app\" cannot get resource \"secrets\" in API group \"\" in the namespace \"rbac-revoke-lab\"",
  "reason": "Forbidden",
  "details": {
    "name": "lab-only-secret",
    "kind": "secrets"
  },
  "code": 403
}
```

`kubectl` may format the error as `Error from server (Forbidden)` instead of printing raw JSON. The critical details are the identity, verb, resource, namespace, and response source.

### 8.3. can-i=no Is Not Yet a Resource Request Receiving 403

`kubectl auth can-i` queries the authorization decision for an action. A `no` result is useful, yet does not prove the application sent the right request and handled the denied response.

Keep both pieces of evidence: permission check results and real resource request results. The authentication/authorization sequence and request attributes are described in [Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

In particular, if the tester lacks impersonation rights, they can also receive Forbidden—yet the error mentions `impersonate`, not `get/list/watch` on the target resource. That is a test failure, not a workload permission revocation result.

## 9. How Far Does Permission Revocation Reach?

### 9.1. New Requests and Already-Open Streams Must Be Checked Separately

For new requests, re-verify after policy changes are observed by relevant components. Do not rely on a fixed delay like "waiting one second is always enough" across all clusters.

Do not assume deleting a RoleBinding immediately closes every already-open watch. The authorization filter checks requests before passing them to handlers; from that mechanism, the lifecycle of an already-accepted long-lived stream must be verified separately. The reference implementation basis is [Kubernetes authorization filter](https://github.com/kubernetes/apiserver/blob/v0.34.0/pkg/endpoints/filters/authorization.go).

In the revocation plan, actively trigger the client to close/reopen streams using an appropriate operational step, then verify the new watch is denied. Do not take an old stream continuing to receive events as proof that all causes were misidentified.

### 9.2. Tokens and Permissions Are Two Different Layers

Deleting a RoleBinding changes permission grant paths; that operation does not delete the ServiceAccount or invalidate its token's authentication.

If credentials were leaked, handle credential lifecycles and accessed data per incident procedures. Kubernetes has object-bound, time-limited token mechanisms; see [Managing Service Accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/). Do not treat creating an extra narrow Role as remediation for a leaked token.

### 9.3. Already-Read Data Does Not Disappear Automatically

After revocation, the application may still retain configuration in the Environment, beans, discovery caches, or other memory. New permissions do not retroactively erase bytes already read.

If Secrets were delivered into the container via volumes/env, that delivery path must be evaluated separately too. Revoking the application's API permissions does not automatically delete mounted data. Thus, "the application is still running" does not prove old permissions remain; send a fresh request under the exact identity.

Conversely, an application running cleanly from cache does not prove a restart will succeed after revocation either.

## 10. Verify Spring Application Behavior After Tightening

### 10.1. Keep Only ConfigMap get When the Read Path Actually Uses get

If applying the lab's narrow Role to a Spring application, ensure the implementation and enabled features match the requirement. Taking **Spring Cloud Kubernetes 5.1.0, Kubernetes Java Client** as the baseline, the named-source read path can select `SINGLE`; batch mode has broader `list` requirements.

Example source selection snippet:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        name: orders-service
        namespace: rbac-revoke-lab
        read-type: SINGLE
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
```

This is only configuration related to loading sources. Remove or separately configure any other features calling the API in the same process. Do not use a ConfigMap-`get`-only Role for an application that still needs discovery, informers, or Pod metadata via the API.

Read modes, profile-specific sources, and fail-fast are described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

### 10.2. Distinguish Application and Controller Permissions

If orders receives notifications from Configuration Watcher, the watcher's permissions remain on a separate ServiceAccount. When the application does not need to watch directly, you can revoke `watch` on the application while keeping required permissions for the controller.

Conversely, revoking observation permissions on the watcher can break configuration updates even though the application still reads startup values. The controller's notification role is described in [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If removing client-side discovery in favor of DNS calls, confirm the application truly no longer uses the API discovery path. Namespace scope and DiscoveryClient implementations are described in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 10.3. Define How Forbidden Is Handled

| Situation | Behavior to Design and Observe |
| --- | --- |
| Required config denied at startup | Clear failure; do not put the instance into service with undefined config |
| Optional config source denied | Intentional fallback policy with observable signals |
| Refresh fails to read new config | Know which config version remains active; do not report update success |
| Discovery fails to resync | Recognize data may be stale and apply the app's operational policy |
| Watcher denied `list/watch` | Detect that the update feature is broken even while the container stays running |

Do not retry `403` endlessly without limits or alerts. If this was an intentionally revoked permission, tight retries cannot fix the design; if it is a permission to keep, trace the missing request before changing rules.

When testing, observe fresh startups, refresh operations, and watch reconnections. A single business HTTP check does not cover these paths.

## 11. Distinguish 403 from Other Errors

| Result | Meaning to Check |
| --- | --- |
| `403` for the right username and API resource | Request was denied at the corresponding authorization path |
| `403` saying cannot impersonate | Tester could not simulate the workload |
| `401` | Check credentials, tokens, and the authentication path |
| `404` on the deleted RoleBinding | Confirms the RBAC object is gone; does not yet confirm effective permissions |
| `404` on the config resource | Check name/namespace and whether the resource exists |
| Timeout, DNS error, or TLS error | Check connectivity before concluding anything about RBAC |
| `403` from HTTP Actuator | Check authentication/authorization of the receiving application |
| Request is still allowed | Find other bindings, other groups, other credentials, or desired-state sources restoring permissions |

A system may have proxies or additional authorizers; not every Forbidden comes from a single RoleBinding. Always identify which service emitted the response and the exact error text.

If requests still succeed after revocation, check sequentially:

1. Does the request use the exact workload identity?
2. Did the deleted binding have the right namespace and name?
3. Does another RoleBinding or ClusterRoleBinding grant the same permission?
4. Does the permission come from a group the ServiceAccount belongs to?
5. Did a controller/GitOps recreate the binding?
6. Is the client serving stale data instead of sending a new request?
7. Does an authorization policy outside RBAC affect the decision?

This checklist prevents accidentally raising permissions while trying to revoke them.

## 12. Save Evidence and Completion Criteria

When the cluster has auditing configured, inspect request metadata: user, groups, verb, request URI, objectRef, namespace, and response status. For impersonation tests, distinguish the original caller from the impersonated identity.

The `Metadata` audit level logs request details without recording request/response bodies. You do not need to log full Secret payloads just to prove Forbidden; see [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

A result log can follow this structure:

```text
Workload: orders-service
Tested identity: system:serviceaccount:rbac-revoke-lab:orders-app
Change: deleted RoleBinding orders-legacy-read
Retained: orders-config-reader
Get ConfigMap orders-service: PASS, allowed
Get Secret lab-only-secret: PASS, Forbidden for get secrets
List ConfigMaps: PASS, Forbidden for list configmaps
New Watch ConfigMaps: PASS, Forbidden for watch configmaps
Desired state: legacy binding no longer declared
App behavior: verified relevant execution paths
Limits: previously read data and existing streams evaluated separately
```

The PASS lines above are a **report template to fill in after execution**, not pre-run output from this lesson.

Revocation is complete when required permissions still work, excess permissions are denied on new requests, deployment sources do not restore the old binding, and post-change application behavior has been verified within the right scope. Never declare completion solely from a successful delete command or a `can-i=no` result.
