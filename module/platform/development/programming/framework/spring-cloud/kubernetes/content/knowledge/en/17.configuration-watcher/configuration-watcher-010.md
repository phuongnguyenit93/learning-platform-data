# Watcher Authorization and Securing the Notification Channel

## Objectives and Context

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, the Watcher is a component capable of reading configuration state and asking applications to refresh their runtime state. Authorizing it requires evaluating both Kubernetes data access and the impact of notifications on Spring applications.

After this lesson, you will be able to:

- Separate Kubernetes API read permissions from permissions to call HTTP endpoints or publish via a broker.
- Create a dedicated ServiceAccount and namespace-scoped RBAC aligned with enabled features.
- Evaluate the risks of `list/watch` permissions on Secrets, workload modification privileges, and notification-routing metadata.
- Protect the callback path with network controls, identity, TLS, and endpoint authorization.
- Test both allowed operations and operations that must be denied without printing secret values.

The example uses a Watcher in namespace `watcher-system` monitoring ConfigMaps of `pricing-service` in namespace `shop-apps`. The application reads configuration via a volume; the refresh endpoint is at `8081/manage/refresh`. Initially, Secret watching and HA are disabled. These choices define the example's scope, not a requirement that every system adopt the exact same architecture.

## 1. Multiple Permission Boundaries Exist in a Single Update Flow

```mermaid
flowchart LR
    U[Human or pipeline edits config] --> K[Kubernetes API]
    W[Configuration Watcher] -->|ServiceAccount identity and RBAC| K
    K -->|Sources and discovery data| W
    W -->|Network, TLS, and HTTP permissions| A[Application refresh endpoint]
    A --> R[Reload sources and update eligible beans]
    W -.->|Broker identity and ACLs if using Bus| B[Message broker]
    B -.-> A
```

Three main permission groups must be designed separately:

| Permission Group | Where It Is Enforced | Example |
| --- | --- | --- |
| Reading or writing cluster resources | Kubernetes authorization, typically RBAC | Watcher can `watch configmaps` in `shop-apps` |
| Network path reachability | NetworkPolicy, firewall, proxy, or service mesh | Only the Watcher workload can reach the management port |
| Executing management actions | Spring Security, identity proxy, or broker ACLs | Only authorized identities may request a refresh |

A ServiceAccount able to read ConfigMaps does not mean the application accepts its HTTP requests. A NetworkPolicy allowing traffic through does not mean requests are authenticated. A valid certificate likewise does not decide which endpoints a caller may invoke.

The Watcher does not need permission to edit ConfigMaps merely to detect changes. It does not need permission to edit Deployments merely to send HTTP refreshes. If another architectural choice performs extra operations, grant permissions strictly for those operations rather than pre-granting broad admin rights for hypothetical cases.

## 2. Lock Down Features Before Writing a Role

Configuration Watcher can emit signals via HTTP or Spring Cloud Bus. Watch scope, discovery, Secrets, and HA all affect required permissions. Properties must be checked against the deployed Spring Cloud Kubernetes version and client. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Build a design table before choosing permissions:

| Question | Example Choice | Consequence |
| --- | --- | --- |
| Where does the Watcher run? | `watcher-system` | ServiceAccount lives in this namespace |
| Where are target resources? | Only `shop-apps` | Role/RoleBinding resides in `shop-apps` |
| Which sources are watched? | ConfigMaps | Grant no Secret permissions for an unused feature |
| How does discovery work? | Client calls API directly, configured for EndpointSlices | Needs exact discovery API group and resource |
| Does the client read Pods? | Yes in the illustrative profile | Grants Pod read access; omit if actual implementation doesn't need it |
| How are signals delivered? | HTTP to management port | Needs dedicated network path and endpoint authorization |
| Is HA enabled? | Not yet enabled | Grant no Lease permissions for the initial profile |
| Does the receiving app call the API? | No, volume-only reading | Do not share the Watcher's API permissions with the application |

This is an illustrative profile showing how to derive permissions. There is no single minimal Role valid for every image, client, and discovery mode. During deployment, verify the exact requests made by the running version.

### Both Scopes Must Align

Source reading scope and discovery scope are two separate settings. The Watcher might watch ConfigMaps in `shop-apps` while discovery still searches instances in the Watcher Pod's default namespace if misconfigured.

Conversely, enabling cluster-wide discovery can cause the client to issue requests beyond a namespace-scoped Role. Do not fix that error by immediately granting a `ClusterRoleBinding`; first check requirements and narrow the client's scope. Namespace and EndpointSlice options are described in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

## 3. Dedicated ServiceAccount and Properly Scoped RoleBinding

### 3.1. The Watcher's Identity

Assume both namespaces already exist. Watcher's ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: watcher-system
automountServiceAccountToken: true
```

Corresponding Kubernetes identity:

```text
system:serviceaccount:watcher-system:config-watcher
```

The example enables automatic token mounting because the Watcher's client needs to call the Kubernetes API. That does not mean every container and every application should receive tokens. When using custom token projection, check file location, CA, audience, and the client's ability to reload rotated tokens.

### 3.2. Role to Read Resources in the Application Namespace

Role for the ConfigMap, Pod, Service, and EndpointSlice profile:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-reader
  namespace: shop-apps
rules:
  - apiGroups: [""]
    resources: ["configmaps", "services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

Key details to read accurately:

- `apiGroups: [""]` specifies only the core API group, not all API groups.
- `endpointslices` belongs to `discovery.k8s.io`, not the core group.
- No `create`, `update`, `patch`, or `delete` permissions on sources or workloads.
- No `secrets`, `roles`, `rolebindings`, `pods/exec`, or wildcards.
- Pod permissions reflect the chosen profile; if your client does not read Pod data, drop it from the permission design after verification.

If the client uses `Endpoints`, grant permissions for the core `endpoints` resource and configure the client accordingly. Do not grant both out of habit when only one is used. If your version/client issues extra requests for another feature, identify that feature before altering the Role.

### 3.3. Binding Resources and Identity Across Two Namespaces

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher-reader
  namespace: shop-apps
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: watcher-system
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-watcher-reader
```

The RoleBinding lives in `shop-apps`, where permissions are granted. The subject explicitly identifies the ServiceAccount in `watcher-system`. The referenced Role resides in the same namespace as the RoleBinding.

Creating a RoleBinding only in the Watcher's namespace does not grant permissions on `shop-apps` resources. Nor can you omit the subject's namespace expecting it to point to the intended identity.

When repeating the same permission set across several namespaces, you can use a reusable `ClusterRole` bound via a `RoleBinding` in each namespace. A `ClusterRole` does not mandate a `ClusterRoleBinding`. Only use cluster-wide scope when actual requirements demand it. Role and binding structures are documented in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 4. Watcher Configuration Must Match the Permission Profile

The following Pod template snippet illustrates identity and scope; it is not a complete Deployment:

```yaml
spec:
  template:
    metadata:
      labels:
        app: config-watcher
    spec:
      serviceAccountName: config-watcher
      containers:
        - name: watcher
          env:
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: shop-apps
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALL_NAMESPACES
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: shop-apps
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_USE_ENDPOINT_SLICES
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
```

The Deployment containing this snippet runs in `watcher-system`; `serviceAccountName` is resolved within the Pod's namespace. Pick the image by pinned version rather than using an arbitrary mutable tag as the basis for permission assumptions.

`reload.namespaces` and `discovery.namespaces` are configured separately. If using DiscoveryServer over HTTP instead of direct API reads, evaluate scope and permissions on that server component as well, not solely on the Watcher.

Do not disable token mounting on the Watcher and then add broader RBAC to fix missing-credential errors. Conversely, a valid token receiving `Forbidden` is an authorization or scope problem—not a reason to create a token with broader admin privileges.

### Receiving Applications Use a Different Identity

Example ServiceAccount for `pricing-service` reading volumes only:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pricing-runtime
  namespace: shop-apps
automountServiceAccountToken: false
```

Application Pods must actually specify `serviceAccountName: pricing-runtime`; a Pod specification can override token-mounting defaults, so inspect the final resolved configuration. Do not attach the Watcher's Role to the application merely because it receives refreshes.

Kubelet projects ConfigMap/Secret volumes per the Pod specification. A process's permission to read mounted files and a ServiceAccount's permission to call the API are two separate paths. If you later enable DiscoveryClient or an API PropertySource inside the application, separately evaluate permissions for that feature.

## 5. Limits of Label Selectors and `resourceNames`

### Object Selection Labels Are Not an Authorization Boundary

A label such as:

```yaml
metadata:
  labels:
    spring.cloud.kubernetes.config: "true"
```

helps the Watcher decide which sources to process. It does not make RBAC allow reading solely objects carrying that label. If a Role grants `list/watch configmaps` in a namespace, API permissions are not narrowed by a label selector in application config.

In the example, the Role can read ConfigMaps across `shop-apps`, not just one labeled ConfigMap. If a namespace holds data the Watcher must not read, redesign the namespace boundary or a supported isolation solution rather than treating labels as a data-protection control.

### `resourceNames` Must Be Compatible With Client Requests

You can restrict names on certain operations with `resourceNames`. However, for `list/watch` restricted by name, the client must send a matching `metadata.name` field selector for the request to be authorized. An informer sending only a label selector or listing the whole namespace may not satisfy that condition.

Do not write a Role with `resourceNames: ["pricing-policy"]` and conclude the Watcher is guaranteed to read only that source and keep working. Verify the implementation and actual requests. A successful `kubectl get` by name does not prove the client's `list/watch` path will succeed.

RBAC does not support restricting top-level `create` by `resourceNames` the way reading an existing named object works. These limits are explained in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 6. Secrets Significantly Raise Permission Sensitivity

`get` on a Secret reads its data; `list` and `watch` can also expose Secret contents, not merely names or empty events. Secret watching permissions must be evaluated as permission to read credentials across the granted scope. See [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

If runtime secret updates are unnecessary, keep Secret watching disabled and grant no Secret permissions. Mounting a Secret into an application does not mean the Watcher automatically needs permission to read that Secret.

If Secret watching is genuinely required:

1. Identify which feature needs notifications when a Secret changes and which component must read its contents.
2. Restrict namespaces and accessible Secrets according to client capabilities.
3. Assess what data the Watcher's token would expose if compromised.
4. Add only the exact required permissions, never granting `edit` or `cluster-admin` in place of read access.
5. Verify logs, traces, and responses do not print Secrets or auth headers.
6. Verify application clients actually switch to new credentials before revoking old ones at the issuer.

Encryption at rest, TLS, and access control serve different roles. Data encrypted in etcd can still be returned in readable form to any caller holding API permissions. Never use "encrypted at rest" to justify broad Secret read permissions.

## 7. Control Both Source Editors and Notification Metadata

The Watcher can read sources and use routing metadata to instruct another application to refresh. Consequently, anyone able to edit sources or related metadata can cause indirect effects through the Watcher.

| Editable Element | Impact to Consider |
| --- | --- |
| ConfigMap data | Changes behavior or injects invalid configuration into apps |
| Watch labels | Adds new sources into or drops sources from processing scope |
| Target app annotation | Expands or redirects the set of apps asked to refresh |
| Service selector and discovery addresses | Alters the instance set discovered by the client |
| Management port/path metadata | Affects the callback URL built by the Watcher |
| Watcher Deployment or Pod | Executes different code with the Watcher's token, volumes, and identity |

This is why source integrity and deployment permissions must be governed alongside read permissions. Use review workflows, separate pipeline identities, and appropriate admission controls to constrain editable fields. Uncontrolled labels or annotations must not become an arbitrary blast-radius expander for a higher-privileged controller.

Users allowed to create or modify workloads can gain access to Secrets via volumes or run workloads under a higher-privileged ServiceAccount in the same namespace, depending on other cluster controls. Therefore, deployment rights, `exec`, and workload-identity mutation rights must also be reviewed. See [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).
