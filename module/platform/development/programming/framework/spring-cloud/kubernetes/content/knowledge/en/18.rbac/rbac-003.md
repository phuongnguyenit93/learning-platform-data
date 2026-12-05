# Role and RoleBinding Within a Single Namespace

## Lesson Objectives

In the RBAC Authorization chapter of the Spring Cloud Kubernetes module, this lesson guides you through granting a Spring application permission to read Kubernetes resources in exactly one namespace.

After this lesson, you will be able to:

- Distinguish between a ServiceAccount identity, a Role permission set, and a RoleBinding association.
- Write manifests granting ConfigMap read permissions for an application.
- Attach the right ServiceAccount to Deployment Pods.
- Verify allowed permissions and permissions that must be denied using `kubectl auth can-i`.
- Tailor permissions to the Spring Cloud Kubernetes features actually in use, rather than granting one broad permission set to every application.

The examples use the stable RBAC API `rbac.authorization.k8s.io/v1`. This practice focuses on authorization; it does not replace configuring Spring data sources, discovery, or Configuration Watcher properly for your deployed version.

## 1. Start from a Concrete Requirement

Suppose the `spring-app` application runs in the `sck-rbac-lab` namespace. The application needs to read ConfigMaps to load configuration via the Kubernetes API.

Initial requirements:

| Need | Decision in the Example |
| --- | --- |
| Application identity | Dedicated ServiceAccount named `spring-app` |
| Data scope | `sck-rbac-lab` namespace |
| Resource to read | `configmaps` |
| Operations needed for the illustrative read mode | `get`, `list`, `watch` |
| ConfigMap write operations | Not granted |
| Read Secrets, manage Deployments, read logs, or exec into Pods | Not granted |
| Read ConfigMaps in other namespaces | Not granted by this manifest set |

All three read permissions are chosen here to illustrate a client that performs list and change-watch operations. If the actual client only reads a single object directly by name, re-evaluate to narrow the permissions.

Before writing YAML, identify which component actually calls the Kubernetes API. Merely running an application on Kubernetes is not a reason to grant it read permissions across the entire namespace.

## 2. Three Objects Have Three Different Roles

### 2.1. ServiceAccount Defines Identity

A ServiceAccount is an identity for processes running inside the cluster. In the example, the full identity of the application when authenticating with the ServiceAccount is:

```text
system:serviceaccount:sck-rbac-lab:spring-app
```

The name `spring-app` in another namespace forms a different identity. A Deployment name or `app=spring-app` label does not substitute for a ServiceAccount. [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/)

### 2.2. Role Describes the Permission Set

A Role is a namespaced object containing rules under `rules`. A Role can describe permissions over specific resource types, API groups, and operations. [Role API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-v1/)

Example:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: spring-config-reader
  namespace: sck-rbac-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

Read this rule in order:

```text
In namespace sck-rbac-lab,
allow get/list/watch on configmaps resources in the core API group.
```

Creating a Role only defines a permission set. A binding is required to assign that permission set to an identity.

### 2.3. RoleBinding Attaches Permissions to Recipients

A RoleBinding uses `subjects` to specify recipients and `roleRef` to reference a Role. With `roleRef.kind: Role`, the Role is looked up in the same namespace as the RoleBinding. The RoleBinding's namespace determines the scope of the permission grant. [RoleBinding API](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/)

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: spring-app-config-reader
  namespace: sck-rbac-lab
subjects:
  - kind: ServiceAccount
    name: spring-app
    namespace: sck-rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: spring-config-reader
```

In this example:

- `subjects[0].name` is the ServiceAccount name, not the Pod name.
- `subjects[0].namespace` specifies where the ServiceAccount exists.
- `roleRef.name` must match the Role name.
- `metadata.name` of the RoleBinding is the binding's own name; it does not have to match the Role or ServiceAccount name.

```mermaid
flowchart LR
    subgraph NS[Namespace sck-rbac-lab]
        POD[Pod of spring-app] -->|serviceAccountName| SA[ServiceAccount spring-app]
        RB[RoleBinding spring-app-config-reader] -->|subjects| SA
        RB -->|roleRef| ROLE[Role spring-config-reader]
        ROLE -->|get, list, watch| CM[ConfigMaps in namespace]
    end
```

The diagram illustrates the authorization relationship. On an actual request, the API server evaluates the identity and related permissions; the application does not read the RoleBinding before each ConfigMap read.

## 3. Understand Commonly Confused Fields

### 3.1. Three API Group Locations

| Location | Value in Example | Meaning |
| --- | --- | --- |
| `apiVersion` of Role or RoleBinding | `rbac.authorization.k8s.io/v1` | API version of the authorization object |
| `rules[].apiGroups` | `[""]` | API group of the permitted resource; ConfigMap belongs to the core group |
| `roleRef.apiGroup` | `rbac.authorization.k8s.io` | API group containing the referenced Role |

Do not put `v1` in `rules[].apiGroups`. API version and API group are two different things. Do not put an empty string in `roleRef.apiGroup` of a RoleBinding referencing an RBAC Role.

In `subjects`, ServiceAccount belongs to the core group; the `apiGroup` field can be omitted as in the example, or left as an empty string. Do not copy `roleRef`'s `apiGroup` onto the ServiceAccount subject.

### 3.2. Resource Names and Verbs

In `resources`, use plural API names like `configmaps`, `pods`, `services`; do not use `ConfigMap` or the name of a specific object.

| Verb | Interpretation via a ConfigMap Request |
| --- | --- |
| `get` | Read a single ConfigMap by name |
| `list` | Read a list of ConfigMaps |
| `watch` | Watch the ConfigMap change stream |
| `create` | Create a new ConfigMap |
| `update` | Replace/update an object |
| `patch` | Partially update an object |
| `delete` | Delete an object |

Having `get` does not imply having `list` or `watch`. Therefore, an application that reads configuration successfully at startup but fails when opening an informer may still be missing permissions.

Authorization does not fix incorrect API calling patterns: a `list` request is evaluated against `list` permission, even if the developer only wants a single ConfigMap from the result.

## 4. Complete Manifest Set for the Lab

### 4.1. Prepare the Environment

Use a test cluster. The operator must be allowed to create namespaces and the objects in this lesson, as well as bind the corresponding permission sets. An account that only has permission to create applications might not be allowed to grant RBAC permissions.

The following example uses PowerShell and a new, non-existent namespace:

```powershell
kubectl config current-context
kubectl create namespace sck-rbac-lab
```

If the namespace already exists, verify it is an approved lab environment and inspect existing bindings before continuing.

### 4.2. Create the ServiceAccount, Sample Data, Role, and RoleBinding

The block below passes manifests directly to `kubectl` without creating intermediate YAML files:

```powershell
$rbacManifest = @'
apiVersion: v1
kind: ServiceAccount
metadata:
  name: spring-app
  namespace: sck-rbac-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: spring-app
  namespace: sck-rbac-lab
data:
  application.yaml: |
    demo:
      message: Hello from ConfigMap
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: spring-config-reader
  namespace: sck-rbac-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: spring-app-config-reader
  namespace: sck-rbac-lab
subjects:
  - kind: ServiceAccount
    name: spring-app
    namespace: sck-rbac-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: spring-config-reader
'@

$rbacManifest | kubectl apply --dry-run=server -f -
# Apply only after the dry-run command succeeds.
$rbacManifest | kubectl apply -f -
```

In this example, the operator account creates the sample ConfigMap. The `spring-app` ServiceAccount only gets read access; the application is not granted create permissions just so the manifest set can be deployed.

Dry-run validates the request against the API server. It does not prove the Spring application loaded configuration or that all permission checks passed.

Read back the created authorization objects:

```powershell
kubectl -n sck-rbac-lab get serviceaccount spring-app
kubectl -n sck-rbac-lab get role spring-config-reader -o yaml
kubectl -n sck-rbac-lab get rolebinding spring-app-config-reader -o yaml
```

Check the name, namespace, rules, subject, and roleRef. You do not need to print the ServiceAccount token to confirm the binding.

## 5. Attach That Identity to the Spring Application

The Deployment must set `serviceAccountName` in the Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-app
  namespace: sck-rbac-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: spring-app
  template:
    metadata:
      labels:
        app: spring-app
    spec:
      serviceAccountName: spring-app
      containers:
        - name: application
          image: registry.example.com/training/spring-app:1.0.0
          ports:
            - name: http
              containerPort: 8080
```

The image above is a placeholder. Replace it with a Spring application image configured to read ConfigMaps via the API, with dependencies and configuration compatible with your Spring Cloud Kubernetes version.

If no ServiceAccount is specified, Pods usually use the namespace's `default` ServiceAccount. Creating a dedicated ServiceAccount and forgetting to attach it to the Pod is a common reason why a correct RoleBinding still results in the application being denied. Changing `serviceAccountName` must be done on the template to create new Pods; you cannot directly change the identity of an existing Pod. [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/)

Verify on actual Pods:

```powershell
kubectl -n sck-rbac-lab get pods -l app=spring-app `
    -o 'custom-columns=NAME:.metadata.name,SERVICEACCOUNT:.spec.serviceAccountName'
```

Expect every Pod belonging to this Deployment to use `spring-app`. If you just updated the template, wait for the rollout to complete and re-check the serving Pods.

RoleBinding changes do not require renaming the ServiceAccount or manually creating tokens. However, correct RBAC is still insufficient if the client lacks credentials, uses a different kubeconfig, targets the wrong namespace, or cannot reach the API server.

When an application needs to call the API using auto-mounted credentials, check `automountServiceAccountToken` on both the Pod and the ServiceAccount. For applications that do not need to call the API, you can disable automount after confirming other components in the Pod do not need it either.

## 6. Verify Both Granted Permissions and Denied Permissions

### 6.1. Check Using the Exact Identity

`kubectl auth can-i` checks whether an action is allowed. Using `--as` requires impersonation permissions; an error forbidding impersonation is an error on the checking account, not a verdict on the application's permissions. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

The following example is for an operator permitted to impersonate both the ServiceAccount and the corresponding groups:

```powershell
$rbacIdentity = @(
    '--as=system:serviceaccount:sck-rbac-lab:spring-app',
    '--as-group=system:serviceaccounts',
    '--as-group=system:serviceaccounts:sck-rbac-lab',
    '--as-group=system:authenticated'
)

kubectl auth can-i get configmaps -n sck-rbac-lab @rbacIdentity
kubectl auth can-i list configmaps -n sck-rbac-lab @rbacIdentity
kubectl auth can-i watch configmaps -n sck-rbac-lab @rbacIdentity
```

All three expected results are `yes`.

The groups are included to reflect the ServiceAccount identity more completely when group-based bindings exist. Do not grant impersonation permissions to the application itself just to run these checks. [Kubernetes authentication and impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)

### 6.2. Check the Boundaries

```powershell
kubectl auth can-i patch configmaps -n sck-rbac-lab @rbacIdentity
kubectl auth can-i delete configmaps -n sck-rbac-lab @rbacIdentity
kubectl auth can-i get secrets -n sck-rbac-lab @rbacIdentity
kubectl auth can-i create deployments.apps -n sck-rbac-lab @rbacIdentity
kubectl auth can-i list configmaps -n default @rbacIdentity
kubectl auth can-i list nodes @rbacIdentity
```

In a lab with no extra permissions for this identity or these groups, all results must be `no`.

| Check | Expected with Sample Manifest Set |
| --- | --- |
| Read a ConfigMap in `sck-rbac-lab` | `yes` |
| List/watch ConfigMaps in `sck-rbac-lab` | `yes` |
| Write or delete ConfigMap | `no` |
| Read Secret | `no` |
| Create Deployment | `no` |
| Read ConfigMap in `default` | `no` |
| List cluster Nodes | `no` |

RBAC adds permissions from active bindings; there is no `deny` rule for a narrow Role to override a broad Role. If a negative check returns `yes`, look for permissions granted by another binding. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

In particular, never test using a developer's admin account and conclude the application has permission. The exact same `kubectl get configmaps` command under different identities can yield completely different results.

### 6.3. Test an Actual Read Request

```powershell
kubectl -n sck-rbac-lab get configmap spring-app @rbacIdentity
```

This command should read the sample ConfigMap. To test an actual `watch`, open a terminal:

```powershell
kubectl -n sck-rbac-lab get configmaps --watch @rbacIdentity
```

Use `Ctrl+C` to end the watch. If you need to make a change to observe, do so with an operator account that has write permissions, not with the application's identity.

`can-i` reports the authorization decision; an actual read request also helps detect typos or nonexistent resources. Still, these two checks do not replace testing the client running inside the Pod.

## 7. Set Namespace Boundaries Correctly

In the sample manifest set, all namespaces are `sck-rbac-lab`, yet each position has a distinct meaning:

| Namespace Position | Role |
| --- | --- |
| `metadata.namespace` of ServiceAccount | Where the `spring-app` identity exists |
| `metadata.namespace` of Role | Where the namespaced permission set is defined |
| `metadata.namespace` of RoleBinding | Where the permission-granting binding takes effect |
| `subjects[].namespace` | Namespace of the ServiceAccount receiving permissions |
| Namespace in the API request | Where the client is requesting to read the resource |

If the application sends requests to `default`, the RoleBinding in `sck-rbac-lab` does not make that request valid.

A RoleBinding can point to a ServiceAccount in another namespace, yet resource scope is still determined by the RoleBinding's namespace. For example, a binding in a data namespace can grant permissions to a controller in a tooling namespace. That is a different design; this lab keeps both identity and resources in the same namespace for easy verification.

With `roleRef.kind: Role`, you cannot add `roleRef.namespace` to reference a Role elsewhere. If you later need to reuse a permission set, you can consider a ClusterRole bound by a RoleBinding in each namespace; doing so does not automatically turn the RoleBinding into cluster-wide permissions.

Do not use cluster-wide list requests just because the application has list permissions in one namespace. Configuring multi-namespace discovery or watcher must be accompanied by a corresponding permission model.

## 8. Choose Permissions by Spring Cloud Kubernetes Feature

Spring Cloud Kubernetes documentation describes common read permissions for discovery and configuration; the actual permission set depends on the feature, client, and version. [Spring Cloud Kubernetes Security configurations](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html)

Use the following table as a starting point for design, then verify against actual API requests:

| How the Application Operates | Permission Design Direction |
| --- | --- |
| Read ConfigMaps directly via Kubernetes API | Grant ConfigMap permissions matching the read mode |
| Read Secrets via Kubernetes API | Add Secret permissions only when genuinely needed |
| DiscoveryClient queries Kubernetes resources | Identify Service, Endpoints, Pod, or EndpointSlice read permissions used by the implementation |
| Call services only via Kubernetes DNS | Do not assume API Service read permission is needed |
| Receive configuration only via volumes or environment variables | Do not assume API read permissions are needed for the app process |
| Receive HTTP refresh from Configuration Watcher | HTTP endpoint security and config source read permissions must be evaluated separately |

If discovery needs the corresponding core resources, you can add the following rule to the Role after confirming the need:

```yaml
# Rules excerpt; not a standalone manifest.
- apiGroups: [""]
  resources: ["services", "endpoints", "pods"]
  verbs: ["get", "list", "watch"]
```

If the implementation uses EndpointSlices, the API group must be specified separately:

```yaml
# Add only when the client actually needs to read EndpointSlices.
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

Do not add both snippets just to silence every `Forbidden` message. First read the logs to learn which resource the client is calling and whether that feature is intentionally enabled.

Configuration Watcher is a separate process, so examine the Watcher's own ServiceAccount and permissions. If the Watcher monitors ConfigMaps on behalf of applications, do not deduce that every target application also needs `watch` on ConfigMaps. Conversely, an application still needs read permissions if its configuration loading path calls the API on refresh.

Kubernetes RBAC does not grant permission to call `/actuator/refresh`, does not configure NetworkPolicies, and does not protect business APIs. These layers must be designed according to actual access paths.

## 9. Narrow Further When Only One ConfigMap Is Needed

If the application only performs direct `get` on the `spring-app` ConfigMap, consider replacing the Role's entire `rules` with:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["spring-app"]
    verbs: ["get"]
```

This is an alternative to the initial example, not a restrictive rule to add alongside a broad read rule. If the old rule remains, the old permissions are still granted.

Do not apply this restriction without knowing whether the client performs `list/watch`. With `resourceNames`, a `list/watch` request needs a matching `metadata.name` selector to be authorized; a listing informer without that condition can fail. Label selectors do not create an RBAC boundary either. [RBAC: Referring to resources](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources)

Granting read permission to a ConfigMap grants read permission to the entire object, not just a single key in `data`. If parts of the data have different access requirements, redesign how the data is split instead of expecting a Role to filter individual keys.

For Secrets, narrowing requires extra care: `list/watch` can also expose Secret contents. Do not treat Secret read permissions as reading only names or metadata. [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)

## 10. Diagnose Errors by Identity, Resource, and Operation

Example message:

```text
configmaps is forbidden:
User "system:serviceaccount:sck-rbac-lab:spring-app"
cannot list resource "configmaps" in API group ""
in the namespace "sck-rbac-lab"
```

Break the message down into facts:

```text
Identity:    system:serviceaccount:sck-rbac-lab:spring-app
Operation:   list
Resource:    configmaps
API group:   core group, represented by an empty string
Namespace:   sck-rbac-lab
```

Then compare each part with the manifest and the corresponding `can-i` command. Do not fix a `cannot list configmaps` error by granting `cluster-admin` to the application.

| Symptom | What to Check First |
| --- | --- |
| Role exists yet still `Forbidden` | Does the RoleBinding exist and point to the right Role? |
| Binding is right yet identity in logs ends with `:default` | Is the Pod using the right `serviceAccountName`? |
| Can read one ConfigMap yet informer fails | Does the client also need `list/watch`? |
| Denied in the `default` namespace | Which namespace is the client targeting? |
| Role reference error or permissions not found | Is the Role in the same namespace as the RoleBinding with the right name? |
| `can-i` reports impersonation forbidden | Does the checking account have permission to check that identity? |
| Negative check returns `yes` | Is there another binding or group-based permission? |
| `Unauthorized` response | Check credentials, token, and identity before editing rules |
| Timeout, DNS error, or TLS error | Check connectivity and client config; adding a Role does not fix networking |
| Kubernetes API allows yet HTTP Actuator returns `403` | Check the application's endpoint security layer |

Recommended investigation workflow:

1. Confirm the cluster context and namespace under test.
2. Read the identity from logs or inspect the ServiceAccount on the actual Pod.
3. Record the exact verb, resource, API group, and namespace of the request.
4. Read the RoleBinding, then the referenced Role.
5. Check other bindings if effective permissions do not match expectations.
6. Use `can-i` for the right identity, then try an actual read request.
7. Re-check the application inside the Pod to confirm the client uses the same identity and namespace.

## 11. Controlled Permission Changes and Revocation

### 11.1. Editing a Role Affects Bound Subjects

If multiple RoleBindings reference `spring-config-reader`, changing the Role's `rules` can affect all related recipients. Therefore, a change made specifically for application A must be evaluated to see if it inadvertently opens permissions for application B.

Naming Roles by capability like `spring-config-reader` helps readers understand their purpose. When applications have differing needs, consider splitting the Role or ServiceAccount instead of continuing to expand a shared Role.

### 11.2. `roleRef` Cannot Be Changed Directly After Creation

`roleRef` on a RoleBinding is immutable. If you want to bind a different Role, you must replace the binding using an appropriate workflow; editing `roleRef.name` directly and applying will be rejected. [RoleBinding: roleRef](https://kubernetes.io/docs/reference/kubernetes-api/rbac/role-binding-v1/)

In operations, you can create a new binding to cut over and then delete the old binding. You must account for the window when both permission sets are active and re-verify permissions after the cutover.

Deleting one RoleBinding does not guarantee all permissions of an identity are gone if other bindings remain. Repeat both positive and negative checks after revocation.

### 11.3. Separate Deployment Identity and Runtime Identity

A CI/CD account may need to create or update Deployments, ConfigMaps, and authorization objects per organizational policy. A running application normally only needs to read the subset of resources serving its functionality.

Do not grant permissions to manage Roles, RoleBindings, or workloads to the runtime just because the pipeline uses those resources. Avoid wildcards when the required resources and operations are clearly known; permission to create workloads in a namespace can also lead to accessing other resources via the created Pods. [RBAC recommendations](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)

## 12. Self-Practice Exercise and Completion Criteria

Execute in order in the lab namespace:

1. Apply the manifest set and read back both the Role and RoleBinding.
2. Confirm the three ConfigMap read checks return `yes`.
3. Confirm the checks for writing ConfigMaps, reading Secrets, and reading other namespaces return `no`, assuming no extra permissions are granted.
4. Attach the ServiceAccount to the Spring application and verify the identity on each Pod.
5. If testing the `resourceNames` option, replace the broad rule and re-verify that only the designed operation remains allowed.
6. In the lab, temporarily delete the sample RoleBinding, re-check ConfigMap permissions, and then restore using the initial manifest.

Revocation command to test:

```powershell
kubectl -n sck-rbac-lab delete rolebinding spring-app-config-reader
kubectl auth can-i get configmaps -n sck-rbac-lab @rbacIdentity

# Restore the exact manifest created in the previous section.
$rbacManifest | kubectl apply -f -
```

Do not apply this fault-injection step on an application serving real users. If after deleting the binding the result is still `yes`, that is a sign to look for another permission source rather than concluding the deletion failed.

Complete the practice when you can explain every result by the exact identity, permission set, and namespace; the application reads the needed data while out-of-scope operations remain denied.

## 13. Knowledge Self-Check

1. **Does creating a Role already grant permissions to the application?** No. A RoleBinding is needed to attach the Role to the right subject.
2. **Why is `rules[].apiGroups` an empty string while `roleRef.apiGroup` is different?** The rule points to core resources; `roleRef` points to an RBAC object.
3. **If a RoleBinding has the same name as a Deployment, does the Pod automatically receive permissions?** No. You must attach the right ServiceAccount in the Pod template and in the subject.
4. **Does having `get` permission automatically give `watch`?** No. They are separate verbs.
5. **Does a narrow Role override permissions from another broad binding?** No. You must check all permission sources.
6. **Is the same ServiceAccount name in two namespaces the same identity?** No. The namespace is part of a ServiceAccount's identity.
7. **Does granting ConfigMap read permission automatically fix an Actuator forbidden error?** No. Those are two different authorization layers.

An appropriate RBAC setup connects four elements: the right identity, the right verbs, the right resources, and the right namespace. With Spring Cloud Kubernetes, determine the features actually needed first, then grant and verify the corresponding permissions.
