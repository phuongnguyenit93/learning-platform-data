# ServiceAccount, Role, and RoleBinding

## 1. Why Does a Pod Need an Identity?

When a Spring application only calls a Service via DNS, the Pod typically does not need to read the Kubernetes API. However, features such as discovery via Kubernetes, reading a `ConfigMap` or `Secret` through the API, and some configuration-watching mechanisms must send requests to the API server. Kubernetes must know who those requests come from and what that identity is allowed to do.

RBAC separates three questions:

1. **Who is calling the API?** A `ServiceAccount` provides the identity for a workload.
2. **Which operations on which resources are allowed?** A `Role` or an equivalent permission resource describes the rules.
3. **Who receives the rules and in what scope?** A `RoleBinding` links the identity to permissions within a namespace.

High-level relationship:

```text
Spring Pod
    |
    | serviceAccountName
    v
ServiceAccount
    |
    | RoleBinding
    v
Role
    |
    | apiGroups + resources + verbs
    v
Kubernetes API decides allow/deny
```

A `ServiceAccount` is an identity, not a permission list. A `Role` is a set of rules, and does not grant permissions to a Pod by itself. A `RoleBinding` is a link, not a new account. Only when all three parts are assembled properly are the application's requests permitted.

This lesson belongs to the **Kubernetes Foundations** section of the **Spring Cloud Kubernetes** module. The goal is to grant just enough permissions for `DiscoveryClient`, `ConfigMap`, `Secret`, or Configuration Watcher while preserving namespace boundaries and limiting blast radius if a Pod is compromised.

## 2. ServiceAccount: Workload Identity

A namespace can use the default `ServiceAccount`, but an application should have its own `ServiceAccount` for traceability and permission scoping:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-runtime
  namespace: shop
```

A Pod or Deployment uses this identity via `serviceAccountName`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order
  template:
    metadata:
      labels:
        app: order
    spec:
      serviceAccountName: order-runtime
      containers:
        - name: app
          image: example/order-service:1.0
          ports:
            - name: http
              containerPort: 8080
```

The `ServiceAccount` name must live in the same namespace as the Pod. Declaring the name does not automatically create a `RoleBinding`. Without a binding, the API server can still return `403 Forbidden`.

If a Pod does not specify `serviceAccountName`, Kubernetes typically uses the namespace's `default` ServiceAccount. This is why broad permissions should never be granted to `default`: a new workload in the same namespace could accidentally inherit permissions it does not need.

A `ServiceAccount` is not synonymous with a user account. It represents a workload inside the cluster, formatted with namespace and account name. For example:

```text
system:serviceaccount:shop:order-runtime
```

When inspecting a `RoleBinding`, match the exact namespace, name, and subject kind. A `RoleBinding` for `ServiceAccount` `shop/order-runtime` does not grant permissions to a `ServiceAccount` of the same name in another namespace.

## 3. Role Describes Permissions by Resource

A `Role` holds RBAC rules inside one namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Each rule typically answers four parts:

| Component | Question |
|---|---|
| `apiGroups` | Which API group does the resource belong to? |
| `resources` | Which resource types may be accessed? |
| `verbs` | Which operations are permitted? |
| `resourceNames` | Is access restricted to specific resource names? |

The empty API group `[""]` is the core API group, containing `Service`, `ConfigMap`, `Secret`, and `Pod`. `EndpointSlice` belongs to `discovery.k8s.io`. A common mistake is granting permissions on `endpoints` while the integration actually reads `EndpointSlice`, or vice versa.

Common verbs:

- `get`: read a single resource by name.
- `list`: read a list of resources.
- `watch`: stream changes to keep caches updated.
- `create`, `update`, `patch`: create or modify resources.
- `delete`: delete resources.

Applications reading discovery usually only need `get/list/watch`. Do not add `create`, `update`, `patch`, or `delete` if the application does not manage resources. Write permissions can turn an application bug or dependency vulnerability into infrastructure modification.

### 3.1. Permissions to Read ConfigMaps

If an application must read ConfigMaps via the Kubernetes API, permissions can be granted per namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

Determine how the integration operates. An application reading a single known `ConfigMap` name may only need `get`, whereas label-based discovery or refresh mechanisms may need `list/watch`. Do not trim permissions blindly based on "only reading config" before verifying the actual API requests.

If using ConfigMaps mounted as files or environment variables, the application may not need API permissions to retrieve those values. In that case, `ConfigMap` updates still follow their own rules: environment variables are tied to container lifecycle, while mounted files update with delay and do not automatically alter Spring beans.

### 3.2. Permissions to Read Secrets

Secrets are more sensitive than ConfigMaps:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-secret-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get"]
    resourceNames: ["order-credentials"]
```

`resourceNames` can narrow read permissions when a client reads by name. However, if a mechanism requires `list` or `watch`, restricting by name may not satisfy that behavior. Check the design and library before choosing constraints.

Permission to read Secrets can allow retrieving secret payloads, not just listing names. Therefore:

- Only grant permissions when the application genuinely needs to read Secrets itself.
- Never write tokens, passwords, or Secret contents to logs.
- Consider mounting Secrets or using a secret manager if the application does not need the API.
- Do not grant `list secrets` for convenience when only one named Secret is needed.
- Evaluate the lifecycle when a Secret rotates: does the process re-read, reinitialize connections, or require a rollout?

Secret data encoded in base64 in manifests or the API does not mean the data is encrypted against parties who hold read permissions.

## 4. RoleBinding Links Permissions to an Identity

A `RoleBinding` binds a `Role` to one or more subjects in a namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-runtime
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-discovery-reader
```

Three points must align:

- `subjects[].kind` is `ServiceAccount`.
- `subjects[].name` is the ServiceAccount name.
- `subjects[].namespace` and the binding's namespace are the namespace holding the identity and Role.

`roleRef` points to the `Role` by name. After creating a `RoleBinding`, editing rules in the `Role` affects the bound subjects. You do not need to create a new binding for every small rule change.

A `RoleBinding` can also reference a `ClusterRole`. In that case, permissions are defined in the `ClusterRole`, while the binding still restricts where those permissions apply to the `RoleBinding`'s namespace. This is an important difference from `ClusterRoleBinding`:

| Pattern | Where permissions are defined | Scope of grant |
|---|---|---|
| `Role` + `RoleBinding` | In a namespace `Role` | Single namespace |
| `ClusterRole` + `RoleBinding` | In a `ClusterRole` | The `RoleBinding`'s namespace |
| `ClusterRole` + `ClusterRoleBinding` | In a `ClusterRole` | Entire cluster or cluster-scoped resources |

If an application operates solely in namespace `shop`, `Role` and `RoleBinding` are usually easier to control. `ClusterRoleBinding` grants permissions across namespaces and should be reserved for cases genuinely needing cluster-wide scope, such as a controller managing cluster-wide resources.

## 5. Complete Example for DiscoveryClient

Suppose `order-service` needs to retrieve Service backend lists in namespace `shop`. A minimal manifest set might include:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-runtime
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: order-runtime
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-discovery-reader
```

The Deployment must point to the `ServiceAccount`:

```yaml
spec:
  template:
    spec:
      serviceAccountName: order-runtime
```

The permissions above are only an illustrative starting point. Specific integrations may also need to read `endpoints`, `pods`, `configmaps`, or other metadata depending on configuration. Permissions across multiple namespaces might also be needed if the application is designed for cross-namespace discovery. Even then, review architectural boundaries rather than defaulting to `ClusterRoleBinding`.

If `order-service` only calls `inventory-service.shop.svc` via DNS, you can omit discovery API access from the Order Pod. Service/DNS handles the access point, and the Pod needs no `Role` to read Services or EndpointSlices just for fixed HTTP calls.

## 6. Permissions for Configuration Watcher and Config Updates

An application can read `ConfigMap` or `Secret` directly. Alternatively, a separate Configuration Watcher can watch changes and send a refresh signal to the application. The two designs have different permission scopes.

### 6.1. Application Directly Reading Configuration

```text
Application Pod
    | Application ServiceAccount
    | get/list/watch ConfigMap or Secret
    v
Kubernetes API
```

The application needs permission to read configuration resources. If using file mounts only, the application may not need a corresponding `Role`, though it must handle re-reading files and applying new values.

### 6.2. Watcher Reading Configuration

```text
Configuration Watcher
    | Watcher ServiceAccount
    | watch configuration resources
    v
Kubernetes API

Watcher -> refresh notification -> Spring application
```

Separating a watcher does not automatically remove all permissions from the application. If, upon receiving a signal, the application still calls the API to read the updated `ConfigMap`, the application still needs read permissions. If the watcher pushes configuration payloads over another channel, the application's API permissions can be reduced, but that channel and payload must be secured.

Assign separate `ServiceAccount`s to the watcher and the application when the two components have different needs. Do not reuse a Secret-reading account across every Pod just because sharing manifests is easier.

## 7. Tokens and How Pods Authenticate

Inside a cluster, Kubernetes clients usually use the `ServiceAccount` credentials mounted into the Pod to authenticate with the API server. How a library reads the token, CA, and API server address depends on the client and platform version.

Operational principles:

- Never treat tokens as non-sensitive or log/bake them into images.
- Never disable TLS verification to bypass certificate errors.
- Never copy an admin kubeconfig into a container.
- Verify which `ServiceAccount` the Pod is actually running with.
- Understand how tokens are issued and rotated in the current environment.
- Consider disabling automatic token mounting for Pods that do not need the Kubernetes API, after checking all components in the Pod.

Token automounting and RBAC permissions are two separate layers. Disabling token mounting does not replace narrowing a `Role`; issuing a token does not mean that token has permission to read resources.

When running outside a cluster during development, clients may use a developer's kubeconfig. This easily masks RBAC errors because developer accounts usually have far broader permissions than production ServiceAccounts. Test with an identity carrying production-equivalent scope.

## 8. Evidence-Based Permission Checks

When an application receives `403 Forbidden`, check in order:

1. Does the Pod use the expected `serviceAccountName`?
2. Is the `ServiceAccount` in the right namespace?
3. Does the `RoleBinding` reference the exact subject?
4. Does the `RoleBinding` reference the right `Role` or `ClusterRole`?
5. Do the rules list the exact `apiGroups`, `resources`, and `verbs`?
6. Which namespace is the client reading?
7. Is the client calling `EndpointSlice` or `Endpoints`?
8. Is a `NetworkPolicy` or TLS failing before RBAC is even evaluated?

You can check permissions following the "can I" principle using an admin CLI:

```text
kubectl auth can-i list endpointslices \
  --api-group=discovery.k8s.io \
  --as=system:serviceaccount:shop:order-runtime \
  -n shop
```

The command above is an operator diagnostic example, not code the application runs. A `yes` result only confirms one specific operation; it does not prove the `ServiceAccount` has every permission needed.

Quick troubleshooting table:

| Observed error | Possibilities to check |
|---|---|
| `401 Unauthorized` | Token, authentication credentials, or API endpoint |
| `403 Forbidden` | `ServiceAccount`, `RoleBinding`, resource, verb, namespace |
| Service DNS call fails | DNS, Service, network; do not default to blaming RBAC |
| Discovery returns empty | Read permissions, filters, namespace, endpoints, or cache |
| `ConfigMap` changed yet app keeps old value | Refresh mechanism and whether beans support updates |
| New Pod has a token yet API calls are denied | Token carries identity, but binding or rule is missing |

Do not fix every error by granting `ClusterRoleBinding` or `cluster-admin`. Use the exact rejected request as the basis to add only the specific missing permission.

## 9. Least-Privilege Granting Model

A practical workflow:

1. List the features actually enabled: DNS, `DiscoveryClient`, `ConfigMap`, `Secret`, watcher, or controller.
2. Identify which components directly call the Kubernetes API.
3. Record required requests: API group, resource, namespace, and verb.
4. Create dedicated `ServiceAccount`s per workload with distinct permission boundaries.
5. Create `Role`s in the smallest possible namespace scope.
6. Bind the right `ServiceAccount` and avoid using `default` for sensitive permissions.
7. Test startup, refresh, temporary API outages, and Pod rollouts.
8. Monitor `401/403` errors, watch timestamps, and cache state without leaking secrets.
9. Remove excess permissions once functionality is verified.

Decision tree:

```text
Does the application only call Service/DNS?
    |
    +-- Yes --> No API read RBAC needed for that call
    |
    '-- No  --> Needs API?
                |
                +-- Discovery --> ServiceAccount + discovery read Role
                +-- ConfigMap --> Role reading ConfigMap
                +-- Secret --> Role reading Secret, tighter bounds
                '-- Watcher/controller --> Dedicated account matching management scope
```

The goal is not to write the shortest `Role` at any cost. The goal is permissions sufficient for functionality, easy to explain, and not extending to resources the workload does not own.

## 10. Common Mistakes That Cause Bugs

### "If a ServiceAccount exists, the application can already read the API"

A `ServiceAccount` only provides an identity. Without a matching `RoleBinding`, requests can still be denied.

### "A Role in any namespace grants permissions to the Pod"

A `Role` only applies within its own namespace. Pods in another namespace do not automatically inherit permissions from that `Role`.

### "RoleBinding and ClusterRoleBinding only differ in name"

A `RoleBinding` restricts the grant to a single namespace, even when it references a `ClusterRole`. A `ClusterRoleBinding` applies cluster-wide and requires greater caution.

### "Reading a Secret is just like reading a ConfigMap"

Secrets hold sensitive data and read access can expose credentials. Grant separately, restrict by `resourceNames` where suitable, and never log contents.

### "Granting list only reveals resource names"

For many resources, especially Secrets, list access can return full payloads the application does not need. Do not arbitrarily substitute `list` for `get`.

### "With a watcher, the application needs no config permissions"

If the application still reads the updated source after receiving a signal, read permissions are still required. Analyze the entire data flow.

## 11. Pre-Deployment Checklist

- Does the Pod use a dedicated `ServiceAccount` with a clear name?
- Is the `ServiceAccount` in the right namespace?
- Does the `Role` list the exact API groups and resources called by the client?
- Is `watch` included when the integration needs to track changes?
- Does the `RoleBinding` have the right subject and `roleRef`?
- Do permissions accidentally extend to unnecessary namespaces or resources?
- Is reading Secrets via the API truly necessary?
- Can Service/DNS or config mounts reduce API permissions?
- Does the new Deployment retain the right `serviceAccountName`?
- Has it been tested using an identity with production-equivalent permissions?
- Are `401`, `403`, refresh errors, and cache staleness observable?
- When permissions are revoked, does the application react and report errors clearly?

`ServiceAccount`, `Role`, and `RoleBinding` form the access-control foundation for Spring Cloud Kubernetes integrations. Separating identity, rules, and bindings lets applications use `DiscoveryClient`, `ConfigMap`, `Secret`, or Configuration Watcher according to real requirements while keeping RBAC controllable.
