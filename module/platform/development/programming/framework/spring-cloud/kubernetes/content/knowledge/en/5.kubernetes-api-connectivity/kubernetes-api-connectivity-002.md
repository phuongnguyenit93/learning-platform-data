# In-Cluster Authentication with ServiceAccount

## 1. What Problem Does a ServiceAccount Solve?

When a Spring application runs in Kubernetes and needs to read ConfigMaps, Secrets, Services, or EndpointSlices via the Kubernetes API, the API server must know which identity the request comes from. A ServiceAccount provides that identity for a workload inside the cluster.

A ServiceAccount is not a human user account and is not a credential for business APIs. It is a namespaced identity used by a Pod when calling the Kubernetes API.

A complete call path has two steps:

1. **Authentication** determines which ServiceAccount the request belongs to.
2. **Authorization** checks what that ServiceAccount is allowed to do via RBAC.

~~~text
Spring Pod
   |
   | token + CA + API endpoint
   v
kube-apiserver
   |
   +--> Authentication: which ServiceAccount is this?
   |
   +--> Authorization: does this identity have the right verb/resource/scope?
   |
   v
Kubernetes API response
~~~

If `checkout` only calls `http://orders:8080` via Service DNS, it does not need a ServiceAccount with permission to list Pods in order to send HTTP requests. If `checkout` uses Spring Cloud Kubernetes Discovery or Config integration backed by the Kubernetes API, ServiceAccount and RBAC become part of the design.

## 2. ServiceAccount vs. User

Kubernetes can authenticate multiple types of identities:

- operators using certificates, tokens, or integrated mechanisms;
- controllers using ServiceAccounts;
- Pods using their assigned ServiceAccounts;
- external systems using cluster-supported identities.

A ServiceAccount is identified by its namespace and name, conceptually in the form:

~~~text
system:serviceaccount:<namespace>:<name>
~~~

For example, a ServiceAccount named `checkout` in the `shop` namespace is identified differently from a ServiceAccount named `checkout` in the `staging` namespace.

Do not use the default ServiceAccount for every workload. Using a dedicated identity helps to:

- make clear which application is calling the API;
- grant permissions according to actual need;
- revoke or change permissions for a single workload independently;
- read audit logs more easily;
- prevent one application from inheriting permissions of another.

Creating a ServiceAccount does not automatically grant permission to read resources. Permissions come from Roles, ClusterRoles, and Bindings.

## 3. Assigning a ServiceAccount to a Pod

Minimal manifest:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout
  namespace: shop
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      serviceAccountName: checkout
      containers:
        - name: checkout
          image: registry.example.com/checkout:1.0.0
~~~

The `serviceAccountName` field is inside the Pod template. With a Deployment, every newly created Pod from that template uses the `checkout` ServiceAccount. Existing Pods do not automatically change identity just because the Deployment template is edited; rolling out or replacing Pods is part of the update process.

If `serviceAccountName` is not specified, the Pod may use the `default` ServiceAccount in the namespace depending on cluster configuration. Do not rely on default behavior for workloads requiring specific permissions.

## 4. In-Cluster Tokens

### 4.1. What Information Does an In-Cluster Client Obtain?

A Kubernetes client running inside a Pod typically needs:

- the API server endpoint;
- the CA certificate to verify the server;
- the ServiceAccount token or credentials;
- the default namespace if the client needs to scope requests.

Kubernetes can inject ServiceAccount information into a Pod via a projected volume. Common paths inside the container are:

~~~text
/var/run/secrets/kubernetes.io/serviceaccount/token
/var/run/secrets/kubernetes.io/serviceaccount/ca.crt
/var/run/secrets/kubernetes.io/serviceaccount/namespace
~~~

These are common paths, not a contract that an application should hard-code across every environment. Client libraries usually provide an in-cluster configuration mechanism to read this information appropriately.

Spring Cloud Kubernetes and its underlying client library can use in-cluster configuration when the application runs in a Pod. The application typically does not need custom code to read the token if the integration already supports this configuration style.

### 4.2. A Token Is Not an Application Password

A ServiceAccount token is used to authenticate to the Kubernetes API. It does not authenticate `checkout` to `orders` and should not be sent in business API headers unless that is an explicit, separately secured identity design.

Do not:

- bake tokens into container images;
- commit tokens into source control;
- write tokens to logs;
- pass tokens in URLs;
- reuse the Kubernetes token as a shared credential across multiple APIs.

If `orders` needs to authenticate `checkout`, use business API authentication mechanisms, mTLS, workload identity, or an appropriate token audience according to the system's security design.

### 4.3. Short-Lived Tokens and Projected Tokens

Modern clusters often use ServiceAccount tokens with expiration times and audiences. Tokens may be updated by the kubelet or the projected volume mechanism when nearing expiration. The application or client library must read and refresh them using supported mechanisms rather than assuming a token is a permanent string.

A client holding a token in memory must track token expiration and refresh behavior. Usually, it is best to rely on a Kubernetes library or integration that already handles in-cluster authentication.

The token's audience also matters. A token issued for one audience is not necessarily valid for another API. Do not broaden audiences arbitrarily just to make authentication errors disappear.

## 5. Authentication Is Not Authorization

Authentication answers "who is this?". Authorization answers "what is this identity allowed to do?".

For example:

- A valid token authenticates the request as the `checkout` ServiceAccount.
- Missing RBAC rules cause the request to be rejected with 403.
- An expired token or wrong CA can cause authentication or TLS to fail.
- An unreachable API server is a connectivity error, not an RBAC error.

Classification table:

| Symptom | Layer to Check |
| --- | --- |
| Cannot connect to API server | DNS, route, Service, and API port |
| Invalid TLS certificate | CA bundle, endpoint, and trust configuration |
| 401 Unauthorized | Token, audience, expiration, or authentication |
| 403 Forbidden | Role, ClusterRole, Binding, verb, resource, and namespace |
| 404 Not Found | API path, group/version, or resource name |
| Request succeeds but returns no data | Selector, namespace, resource state, and filters |

Do not try to fix a 403 by replacing the token if the token already authenticates properly and the identity simply lacks permission. In that case, adjust RBAC according to the principle of least privilege.

## 6. Role Scoped to a Single Namespace

Suppose `checkout` needs to read a ConfigMap named `checkout-settings` in the `shop` namespace. You can create a Role:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["checkout-settings"]
    verbs: ["get"]
~~~

This Role demonstrates a narrow scope:

- the core API group is represented by an empty string;
- only reads ConfigMaps;
- only a single resource name;
- only the `get` verb;
- only the `shop` namespace.

Not every library uses only `get` on a specific name. An integration may need `list` and `watch` to discover or track resources. Permissions must match the actual behavior of the integration, though you should not add `list`/`watch` merely for convenience when unnecessary.

Binding the ServiceAccount to the Role:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: shop
roleRef:
  kind: Role
  name: checkout-config-reader
  apiGroup: rbac.authorization.k8s.io
~~~

A RoleBinding is namespaced. The ServiceAccount subject must specify the exact namespace; a RoleBinding in `shop` does not grant permissions to a `checkout` ServiceAccount in another namespace.

## 7. Role for DiscoveryClient

If DiscoveryClient needs to read Services and EndpointSlices in the `shop` namespace, a conceptual example is:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

Binding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: shop
roleRef:
  kind: Role
  name: checkout-discovery-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Specific resources and verbs depend on the implementation, version, and how discovery is configured. Some integrations read `Endpoints`, while others use `EndpointSlice` or read additional related resources. Do not copy this rule without checking actual requirements.

If `checkout` only uses Service DNS, this discovery Role is not needed.

## 8. ClusterRole and When Cluster Scope Is Needed

A ClusterRole can describe cluster-level permissions or permissions that can be bound within a single namespace. Using a ClusterRoleBinding grants cluster-wide permissions to the subject, so use caution.

Only consider cluster scope when the requirement truly involves:

- discovery across multiple namespaces;
- controllers managing cluster-wide resources;
- policies or operators that need to read cluster-level resources;
- an integration explicitly designed to observe multiple namespaces.

If the application only reads ConfigMaps and Services in `shop`, a Role and RoleBinding in `shop` are usually easier to audit.

A ClusterRole can be bound to a single namespace using a RoleBinding, though you should clearly verify the binding's namespace and resource scope. Do not assume every ClusterRole must be paired with a ClusterRoleBinding.

## 9. Automount and Reducing the Credential Surface

Pods can automatically receive a ServiceAccount token depending on configuration. If a workload does not call the Kubernetes API, consider disabling automount on the Pod or ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: shop
automountServiceAccountToken: false
~~~

Or on the Pod:

~~~yaml
spec:
  automountServiceAccountToken: false
  containers:
    - name: orders
      image: registry.example.com/orders:1.0.0
~~~

Do not disable the token mechanically if Spring Cloud Kubernetes integrations need to call the API. Identify which workloads genuinely need a Kubernetes identity.

If the Pod has a sidecar or agent that requires a token, disabling it at the Pod level can break that component. Automount scope must be evaluated alongside the entire Pod design.

The principle is not to place Kubernetes credentials into workloads that only call HTTP Services. Eliminating unnecessary tokens limits the blast radius if a container is compromised.

## 10. ServiceAccount for Spring Cloud Kubernetes

Before enabling discovery or config integration, document clearly:

~~~text
Workload: checkout
Namespace: shop
ServiceAccount: checkout
API resources: ConfigMap, Service, EndpointSlice
Verbs: get/list/watch per integration
Scope: shop namespace
Fallback: cached values or fail startup per policy
~~~

Spring Cloud Kubernetes can use the Kubernetes client library to automatically pick up in-cluster configuration. The application must configure the proper namespace, resource names, and discovery/config mode. Property names and starters must match the project's dependency version.

If the integration does not need the API server because ConfigMaps are injected via environment variables or volumes, do not enable the API client just to re-read data already present in the Pod.

When the API server temporarily fails:

- discovery can use the cached list for a bounded time;
- config can retain current values;
- startup can fail if configuration is mandatory;
- watchers need to reconnect;
- the application must expose metrics indicating stale data.

These choices are application policies; they do not emerge automatically from a ServiceAccount.

## 11. Checking ServiceAccount Permissions

Operators can check expected permissions using `auth can-i`:

~~~bash
kubectl auth can-i get configmaps/checkout-settings \
  --as=system:serviceaccount:shop:checkout -n shop

kubectl auth can-i list endpointslices \
  --api-group=discovery.k8s.io \
  --as=system:serviceaccount:shop:checkout -n shop

kubectl auth can-i list secrets \
  --as=system:serviceaccount:shop:checkout -n shop
~~~

Expected results in this example:

- get required ConfigMap: `yes`;
- list EndpointSlice if discovery needs it: `yes`;
- list Secret when Secrets are unused: `no`.

This command checks authorization against the current policy. It does not prove the Pod can reach the API server, that the token is unexpired, that the CA is correct, or that the integration targets the right namespace.

Do not grant permission to list Secrets just to test whether RBAC works. Check only the required resources and revoke any temporary diagnostic permissions afterward.

## 12. Inspecting from Inside a Pod

When deep diagnostics are needed, a client inside the Pod can call the API server using the token and CA via cluster-supported mechanisms. However, never print the token to a terminal or log.

A safer workflow:

1. Identify which ServiceAccount the Pod uses.
2. Inspect Roles and Bindings with operator privileges.
3. Use `auth can-i` to verify authorization.
4. Check integration events and logs.
5. Verify the API endpoint, CA, and TLS errors without exposing credentials.
6. Call only the minimal resource needed for verification.

Production applications should not embed diagnostic shell commands into health endpoints. Health endpoints should not read all Secrets or list every resource just to report "UP".

## 13. Tokens and Rotation

When a token is provisioned via a projected volume, file contents can change during the Pod's lifecycle. The client library needs to know how to reload the token or issue requests using the refreshed credentials.

Do not read the token once in a static initializer and hold onto it forever if the token has an expiration. If the library in use already provides in-cluster authentication and refresh, prefer that mechanism.

During rotation or Role changes:

- new requests can see updated permissions after the policy updates;
- clients should not cache authorization decisions indefinitely;
- a new token does not automatically grant permissions if RBAC has not changed;
- an old token should not be treated as safe after an identity is revoked;
- 401 and 403 errors should be tracked separately.

Token authentication and RBAC updates are two distinct events. Changing one does not automatically change the other.

## 14. Common Mistakes

### Pod Uses the Wrong ServiceAccount

The Deployment omits `serviceAccountName` or the template has not rolled out yet. Inspect the identity of the actual Pod, not just the desired manifest.

### ServiceAccount Exists but Gets 403

There may be a missing RoleBinding, a binding pointing to the wrong name, a resource with the wrong `apiGroup`, a missing verb, or an incorrect namespace.

### Token Is Present but the API Still Rejects It

Check expiration, audience, CA, endpoint, and environment clock skew. Do not widen permissions before identifying the failing layer.

### Config Integration Reads One Resource but Cannot Watch

Successful `get`/`list` does not imply `watch` works. Check the `watch` verb and the integration's behavior.

### Discovery Reads Services but Finds No Instances

Check EndpointSlices, selectors, readiness, namespace, and how the integration filters endpoints. API permissions are only one piece of the discovery path.

### Disabling Automount Breaks the Application

The workload or a sidecar genuinely needs the Kubernetes API. Restore it at the necessary scope and grant least-privilege permissions rather than enabling cluster-wide rights.

### Using the Kubernetes Token for Business APIs

Two trust domains are being mixed. Redesign business API authentication and use the ServiceAccount token solely for the Kubernetes API when needed.

## 15. Permission Design Exercise

Suppose `checkout` has three modes:

| Mode | Requirement | Expected Permissions |
| --- | --- | --- |
| DNS only | Call `orders` via Service | No Kubernetes API read permissions needed |
| Config startup | Read ConfigMap at startup via API | `get` on the specific ConfigMap |
| Discovery runtime | Track Services and EndpointSlices | `get`/`list`/`watch` on discovery resources |

Create a dedicated ServiceAccount for `checkout` and choose the Role matching the mode. Do not use a single ClusterRole granting read access to Pods, Secrets, Services, and ConfigMaps just because it covers all three cases.

If you later enable Configuration Watcher, update the design as a controlled change:

- what new resources need to be watched;
- which namespaces;
- which verbs;
- how new configuration is applied;
- how fallback behaves if the API loses connectivity;
- which logs and metrics prove the watcher is operating.

## 16. Safe Deployment Workflow

1. Create a dedicated ServiceAccount in the workload namespace.
2. Assign the ServiceAccount in the Pod template.
3. Identify the exact resources and verbs required by the integration.
4. Create a Role in the namespace if namespace scope is sufficient.
5. Create a RoleBinding pointing to the exact ServiceAccount.
6. Verify with `auth can-i` using the full identity.
7. Deploy one replica and observe authentication/authorization logs.
8. Test behavior when the API server is temporarily unreachable.
9. Protect tokens, Secrets, and logs.
10. Expand to a ClusterRole only when explicitly required and documented.

Do not use cluster-admin privileges to work around namespace configuration errors. Do not embed operator tokens in images or application Secrets.

## 17. Conclusion

A ServiceAccount provides an identity for a Pod when calling the Kubernetes API. The token and CA allow the client to authenticate to the API server; RBAC determines which resources that identity may read or watch. Creating a ServiceAccount does not grant permissions on its own, and having a valid token does not mean a request is authorized.

For Spring Cloud Kubernetes, separate three cases: calling Services via DNS does not necessarily require the Kubernetes API; discovery or config integration may require a ServiceAccount and Role; watchers additionally require `watch` permissions and reconnect handling. Using dedicated identities, namespaced Roles, and least-privilege permissions makes applications easier to audit and limits impact if a credential or container is compromised.

In-cluster authentication is the foundation for DiscoveryClient, ConfigMap, Secret, and Configuration Watcher, but it does not replace business API authentication between services.
