# Verifying the Application's Actual Identity and Access Permissions

A Spring application can call the Kubernetes API only when multiple conditions are simultaneously satisfied: the client connects to the right API server, credentials are accepted, the request targets the right namespace/resource, and the identity holds the corresponding permissions. Knowing that a Pod is `Running` or that a kubeconfig exists is not enough to conclude the application can read ConfigMaps, Secrets, Services, or EndpointSlices.

This lesson belongs to the **Kubernetes API Connectivity** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module integrates Spring applications with Kubernetes via `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; therefore, identity and permissions must be verified directly in the runtime used by those features.

The goal of this lesson is to distinguish:

- which identity the application is actually running under;
- whether the identity has passed authentication;
- whether RBAC permits the exact verb/resource/namespace;
- whether permissions tested from an admin workstation match those of the Pod;
- how to verify safely without exposing tokens or Secrets.

## 1. Authentication and Authorization Are Two Distinct Steps

The request flow to the Kubernetes API can be summarized as:

```mermaid
sequenceDiagram
    participant A as Spring application
    participant C as Java client
    participant K as API server
    participant AU as Authentication
    participant RB as Authorization/RBAC
    A->>C: Read ConfigMap or discovery
    C->>K: HTTPS request + credentials
    K->>AU: Which identity owns these credentials?
    AU-->>K: User/ServiceAccount or reject
    K->>RB: Does identity have this verb/resource/namespace?
    RB-->>K: Allow or Deny
    K-->>C: Resource or error
    C-->>A: Data, Forbidden, or Unauthorized
```

**Authentication** answers "who sent the request?". **Authorization** answers "what is that identity allowed to do?".

| Outcome | Common Meaning |
|---|---|
| Cannot connect | DNS, routing, proxy, API endpoint, or TLS |
| `401 Unauthorized` | Credentials missing, wrong, or expired; identity unconfirmed |
| `403 Forbidden` | Identity recognized, but RBAC denies the operation |
| `404 Not Found` | Resource/name/namespace does not exist or API path is wrong |
| Success | Connectivity, authentication, authorization, and request all aligned |

A `Forbidden` error is not fixed by switching Java clients. An `Unauthorized` error is not fixed by adding `watch` to a Role.

## 2. Where Does the Application's Identity Come From?

### Application Running Inside a Pod

When a Pod uses a ServiceAccount, its identity typically takes the form:

```text
system:serviceaccount:<namespace>:<service-account-name>
```

For example, a Pod in the `shop` namespace using ServiceAccount `catalog-app`:

```text
system:serviceaccount:shop:catalog-app
```

The Deployment must explicitly declare the ServiceAccount:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  template:
    spec:
      serviceAccountName: catalog-app
      containers:
        - name: catalog
          image: example.invalid/catalog-service:demo
```

Do not infer which ServiceAccount a Pod uses from the Deployment name. If `serviceAccountName` is omitted, the Pod may use the namespace's `default` ServiceAccount; that account's permissions may differ from your design.

### Application Running Outside the Cluster

An out-of-cluster application may use a user in kubeconfig, client certificate, temporary token, or exec plugin. The actual identity depends on the context and credentials selected by the process, not on the kubeconfig filename.

```text
kubeconfig
  → context
  → user/credentials
  → API server recognizes identity
  → RBAC decides permissions
```

Even a context named `prod-readonly` can point to the wrong endpoint if files were merged or modified. When verifying outside the cluster, record the endpoint, context, and user safely without logging tokens or private keys.

## 3. A ServiceAccount Is Not a Role

Three objects are commonly confused:

| Object | Role |
|---|---|
| ServiceAccount | Workload's identity inside the cluster |
| Role/ClusterRole | Set of verb rules on resources |
| RoleBinding/ClusterRoleBinding | Binds rules to subjects |

ServiceAccount `catalog-app` does not automatically possess permission to read ConfigMaps. Role `catalog-config-reader` likewise has no effect unless bound to the exact ServiceAccount.

Complete single-namespace example:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-app
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-app
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
```

A RoleBinding is namespaced. `roleRef` can point to a Role in the binding's namespace or to a ClusterRole according to Kubernetes rules, but inspect the exact manifest rather than guessing from names.

## 4. Effective Permissions Are a Combination of Factors

An API permission can be described as a tuple:

```text
(identity, verb, apiGroup, resource, namespace, resourceName, subresource)
```

For example:

```text
system:serviceaccount:shop:catalog-app
  + get
  + core API group
  + configmaps
  + namespace shop
  + catalog-settings
```

A Role granting `get` on ConfigMaps in `shop` does not grant:

- permission to read Secrets;
- permission to read ConfigMaps in the `test` namespace;
- `watch` permission if `watch` is not listed;
- permission to read Services or EndpointSlices;
- cluster-wide permissions;
- permissions on other resources merely because they share a similar name.

A successful request depends on both the API group and resource name. `services` belongs to the core API group, whereas `endpointslices` belongs to `discovery.k8s.io`. Entering the wrong group in a Role yields a syntactically valid manifest that fails to grant the needed permission.

## 5. How Do `get`, `list`, and `watch` Differ?

| Verb | Operation | Risk / Scope |
|---|---|---|
| `get` | Read a single resource by name | Can be restricted to specific resources via rules |
| `list` | Retrieve a list of resources | Can expose multiple objects within scope |
| `watch` | Stream resource changes | Maintains an open stream and requires lifecycle handling |

A client reading a single known ConfigMap may only need `get` if it does not use list/watch. Discovery or watchers usually require `list` for initial state and `watch` to receive updates.

Never grant `*` verbs just because of a `Forbidden` error. Identify the exact requests the library sends and add only the required verbs.

## 6. Checking Permissions with SelfSubjectAccessReview

Kubernetes provides a mechanism to check whether a subject is allowed to perform a specific action. `SelfSubjectAccessReview` uses the identity of the request submitting the review itself; it is the right way to inspect effective permissions without querying another user's permissions.

Example manifest:

```yaml
apiVersion: authorization.k8s.io/v1
kind: SelfSubjectAccessReview
spec:
  resourceAttributes:
    namespace: shop
    verb: get
    group: ""
    resource: configmaps
    name: catalog-settings
```

The response includes `status.allowed` and may include additional reasons or evaluation details depending on the server. The review only answers the authorization question for the submitted attributes; it does not read the resource and does not prove the ConfigMap actually exists.

Multiple tuples can be checked individually:

```text
get configmaps/catalog-settings in shop
list configmaps in shop
watch configmaps in shop
get secrets/catalog-credentials in shop
list services in shop
watch endpointslices in shop
```

If the review is submitted from an admin workstation using admin credentials, the result does not represent the Pod. Reviews must run under the application's actual identity or an identity holding identical permissions.

## 7. SelfSubjectRulesReview and Its Limitations

`SelfSubjectRulesReview` shows the rules the current identity can exercise within a namespace. It is a useful tool for exploring effective permissions, though its output should not be treated as a ready-made list for granting production permissions.

```yaml
apiVersion: authorization.k8s.io/v1
kind: SelfSubjectRulesReview
spec:
  namespace: shop
```

The output can indicate what the identity is allowed to do in the namespace. Cross-check it against your RoleBinding design, and then verify with minimal real requests. Do not dump full permission outputs into application logs if they reveal cluster-wide scope details.

## 8. "Can I" from an Admin Machine Can Be Misleading

Administrative tools typically provide a `can-i` permission check command. It is helpful when you know the exact user and kubeconfig in use, yet results can lose context if:

- the admin machine uses an admin context;
- the context points to a different namespace;
- merged kubeconfigs select a different `current-context`;
- checks run as a local user instead of the Pod's ServiceAccount;
- the command checks `list` while the application needs `get` on a named resource;
- the command omits the exact API group.

To make results meaningful, record:

```text
checked identity
API server/cluster
namespace
verb
apiGroup
resource
resourceName if applicable
```

Then repeat the exact same tuple from the application runtime or a debug Pod sharing the same ServiceAccount and network path.

## 9. Verifying in the Pod Runtime

A safe workflow that never prints tokens:

1. Identify the Pod and namespace.
2. Check the Pod's `spec.serviceAccountName`.
3. Inspect RoleBindings/ClusterRoleBindings targeting that ServiceAccount.
4. Submit a `SelfSubjectAccessReview` using the Pod's identity if procedures permit.
5. Attempt a read request against a designated non-sensitive resource.
6. Check error logs and API audit logs at the appropriate level.

Diagnostic flowchart:

```mermaid
flowchart TD
    A[Application receives API error] --> B{"Can reach API server?"}
    B -->|No| C[DNS, route, proxy, TLS]
    B -->|Yes| D{"Authentication succeeded?"}
    D -->|No| E[Token/certificate/context]
    D -->|Yes| F{"Right identity?"}
    F -->|No| G[ServiceAccount/kubeconfig]
    F -->|Yes| H{"Right namespace, resource, group?"}
    H -->|No| I[Fix request or context]
    H -->|Yes| J{"RBAC allows verb?"}
    J -->|No| K[Role/RoleBinding/ClusterRole]
    J -->|Yes| L[Check NotFound, data, and client mapping]
```

A `get` request on a non-sensitive ConfigMap verifies connectivity, but it does not prove the application can read Secrets or watch EndpointSlices. Each capability needs its own verification tuple.

## 10. Verification Inside the Spring Application

Applications should not expose public endpoints returning tokens, kubeconfigs, or complete permission lists. If an internal diagnostic endpoint is needed, return only filtered status information:

```json
{
  "cluster": "shop-dev",
  "namespace": "shop",
  "serviceAccount": "catalog-app",
  "checks": {
    "getConfigMap": "allowed",
    "watchConfigMap": "allowed",
    "getSecret": "denied"
  }
}
```

These values should come from controlled checks, never exposing tokens. Such endpoints must be protected by application authentication/authorization and enabled only in appropriate operational profiles.

For `DiscoveryClient`, permission checks must mirror the resources used by the implementation. Do not test only `get services` if the client initializes by running `list services` followed by `watch endpointslices`.

## 11. Verifying Secrets Without Exposing Secrets

Secrets carry higher sensitivity than ConfigMaps. When verifying:

- verify the identity has `get` Secret permission via AccessReview;
- check whether an actual request succeeds or is denied;
- confirm only key presence and parseability if policy permits;
- never write plaintext into logs, exception messages, metric labels, or trace baggage;
- never dump raw objects returned by the API server;
- use synthetic test data in integration tests.

A `Forbidden` error on reading a Secret via the API may be intentional by design if the application only reads Secrets via mounted files. Do not add API permissions simply because a Secret is associated with the Pod.

## 12. ServiceAccount Tokens and Credential Rotation

Workload credentials can be rotated. Applications must not assume a token is a permanent static string. When a client reads credentials from the environment or files, understand whether it reloads upon file changes or reads once when the client is constructed.

Questions to answer:

1. Where does the client obtain its token?
2. Which error does the client see when a token expires?
3. Does the client reload or recreate credentials?
4. Does the connection pool hold open connections authenticated with an old credential?
5. Do watches reconnect after credentials rotate?

If automatic rotation is not supported by the client, design a safe restart/refresh strategy. Never handle expired credentials with infinite retries; retrying only delays noticing that the identity is no longer valid.

## 13. Separating Application Identity from Tooling Identity

A common mistake is running a check via `kubectl` or a local tool and concluding the application holds the same permissions. Build a comparison table:

| Component | Identity | Cluster | Namespace | Purpose |
|---|---|---|---|---|
| Developer CLI | user in kubeconfig | dev/prod per context | current context | diagnostics |
| CI job | pipeline identity | test or deploy | pipeline namespace | testing/deployment |
| `catalog` Pod | `system:serviceaccount:shop:catalog-app` | runtime cluster | `shop` | ConfigMap/discovery |
| Separate watcher | dedicated ServiceAccount | runtime cluster | `shop` | watch/refresh |

If a watcher and the application use two distinct ServiceAccounts, the watcher's permissions do not represent the application's permissions. Each client must be verified using its own real identity.

## 14. Verifying Effective RoleBindings

When RBAC does not behave as expected, trace the chain:

```text
Pod.spec.serviceAccountName
  → ServiceAccount exists in Pod's namespace
  → RoleBinding subject kind/name/namespace
  → roleRef kind/name
  → Role/ClusterRole rules
  → apiGroup/resource/verb/namespace
  → actual request
```

Frequent mistakes:

- RoleBinding sits in `shop`, while the subject ServiceAccount belongs to `test`;
- ServiceAccount name differs by a single character;
- `roleRef` points to a non-existent ClusterRole;
- resource pluralization or API group is misspelled;
- Role grants `get`, while the client invokes `list`/`watch`;
- application targets a namespace outside the Role's scope;
- Pod rolled out with a new ServiceAccount while someone is still inspecting an older manifest.

Do not inspect only YAML in the repository; effective permissions come from resources applied in the cluster and the currently running Pod.

## 15. Verifying DiscoveryClient

Discovery usually requires more permissions than a DNS Service call. Verification workflow:

```text
1. Identify whether the client reads Services, Endpoints, or EndpointSlices.
2. Identify target namespaces and label filters.
3. Verify list/get/watch for the corresponding resources.
4. Check that the Service has backends and Pods pass readiness.
5. Compare ServiceInstance addresses, ports, and schemes used by the app.
6. Verify cache behavior after endpoints change.
```

An identity might be allowed to `list` Services yet forbidden from `list` EndpointSlices. In that case, discovery may find service names but fail to populate complete instances. It is also possible for discovery to succeed while the client calls the wrong port or targets are not ready — which is not an identity issue.

## 16. Verifying Configuration Watcher

A watcher requires at least:

- the right identity;
- `list`/`get` permissions for initial state if required by the implementation;
- `watch` permission on the target resources;
- matching namespace/resource selectors;
- reconnect and resync handling;
- a path to apply changes to beans or trigger rollouts.

Verify across four milestones:

```text
AccessReview allowed
  → watch connection opens successfully
  → MODIFIED event is received
  → bean/client/rollout adopts the new value
```

Seeing `allowed: true` only proves authorization; it does not prove the watcher is running. Seeing an event arrive likewise does not prove business beans adopted the updated value.

## 17. Test Matrix for Effective Permissions

A test suite can use non-sensitive resources and a dedicated test identity:

| Scenario | Expectation |
|---|---|
| `get` ConfigMap in right namespace | Succeeds |
| `get` ConfigMap in another namespace | `Forbidden` or blocked per design |
| `list` ConfigMap when only `get` granted | Denied |
| `watch` ConfigMap when watch not granted | Denied |
| `get` Secret when only ConfigMap granted | Denied |
| `list` Service for discovery | Succeeds if feature requires it |
| `watch` EndpointSlice without grant | Explicitly denied |
| Non-existent resource | `NotFound`, not confused with `Forbidden` |
| Expired credentials | `Unauthorized`, refresh/restart per policy |

Tests must run with a production-like identity against test data, never using `cluster-admin` to force every case to pass.

## 18. Observability and Auditing

When permission is denied, application logs should record:

```text
resource=ConfigMap
name=catalog-settings
namespace=shop
verb=get
feature=config-loading
error=Forbidden
```

Never log `Authorization` headers, tokens, or Secret values. Cluster API audit logs can additionally supply subject, verb, resource, and response status per organizational policy. Combine audit logs with client logs to confirm which request was actually sent.

Metrics should distinguish:

- `authentication_failed`;
- `authorization_denied`;
- `resource_not_found`;
- `api_timeout`;
- `watch_reconnect`;
- `config_apply_failed`.

Lumping everything into `kubernetes_client_error` makes separating identity, RBAC, and networking much harder.

## 19. Dangerous Verification Practices

### Attaching `cluster-admin` to Test

This hides least-privilege requirements and introduces real security risk. Use AccessReview and narrowly scoped test Roles instead.

### Printing Tokens to Confirm They Exist

Tokens can persist in logs, traces, or shell history. Check only credential presence status and response codes.

### Disabling TLS Verification

This can mask an incorrect CA and leak credentials to a spoofed endpoint. Fix the CA/hostname properly.

### Testing with an Admin Context

A passing result does not represent the Pod's ServiceAccount. Run checks under the exact workload identity.

### Adding Permissions Until Errors Disappear

This accumulates excess privileges and fails to explain the real request. Identify the exact verb, group, resource, and namespace first.

## 20. Complete Diagnostic Workflow

When `catalog-service` reports it cannot read a ConfigMap:

1. Confirm which Pod and ServiceAccount the application runs under.
2. Confirm which cluster/API endpoint the client targets.
3. Distinguish network/TLS errors, `Unauthorized`, `Forbidden`, and `NotFound`.
4. Inspect the request tuple: `get`, core group, `configmaps`, namespace `shop`, resource name.
5. Run `SelfSubjectAccessReview` under the app's identity.
6. Cross-check applied RoleBindings and effective rules.
7. Test a non-sensitive resource or an intentionally wrong name to distinguish responses.
8. If permissions are right, check client mapping, data parsing, and Spring binding.
9. If using a watch, inspect connectivity, events, reconnects, and resync.
10. After fixing, re-verify under the real identity; do not stop just because an admin's `kubectl` works.

## 21. Pre-Production Checklist

- [ ] Actual identity of each Pod/client is verified.
- [ ] `serviceAccountName` is explicitly set in Deployments where needed.
- [ ] RoleBinding subjects specify the exact kind, name, and namespace.
- [ ] Roles/ClusterRoles use the exact API group and resource.
- [ ] `get`, `list`, and `watch` are granted selectively as needed.
- [ ] Secret permissions are separated from ConfigMap permissions.
- [ ] Discovery and watchers hold permissions for their exact respective resources.
- [ ] `SelfSubjectAccessReview` checks cover key operations.
- [ ] Tests run with a production-like identity, never `cluster-admin`.
- [ ] Logs contain no tokens, Secrets, or `Authorization` headers.
- [ ] Runbooks exist for credential rotation and `Unauthorized` errors.
- [ ] `Forbidden`, `NotFound`, `Unauthorized`, and network errors are clearly distinguished.
- [ ] Permissions are verified in the actual runtime namespace/cluster.

## 22. Conclusion

Verifying identity and permissions is not an afterthought once the client code is written. It is an integral part of Spring Cloud Kubernetes integration design. The application must know who it is, which cluster it calls, which namespace it targets, and which verbs on which resources it is allowed to invoke.

Check authentication before authorization, verify under the real identity rather than administrative tooling identities, use `SelfSubjectAccessReview` for each critical tuple, and keep Roles minimal. Once permissions are verified, proceed to diagnose namespace, resource name, ConfigMap/Secret parsing, discovery, or watchers.

A secure system does not prove access by granting maximum permissions. It proves access through specific requests, specific identities, specific outcomes, and logs informative enough to trace issues without leaking credentials.
