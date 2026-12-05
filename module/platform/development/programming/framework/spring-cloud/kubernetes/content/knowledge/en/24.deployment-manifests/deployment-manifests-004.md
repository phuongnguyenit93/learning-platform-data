# Attaching ServiceAccount and RBAC Resources

This lesson belongs to the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module. Its goal is to declare the right identity for Pods and grant the exact Kubernetes API permissions needed for the Spring features actually in use: DiscoveryClient, reading ConfigMaps/Secrets, Spring Cloud LoadBalancer, and Configuration Watcher.

A successfully running Deployment does not prove the application has the required API permissions. Conversely, an overly broad Role may make errors disappear while granting far more permissions than the feature requires. We need to connect four things: **which identity the Pod uses, which API it calls, in which namespace, and with which verbs**.

## 1. Objectives and end-to-end scenario

After this lesson, you will be able to:

- Attach a ServiceAccount to the right Pod template in a Deployment.
- Distinguish the roles of ServiceAccount, Role, ClusterRole, RoleBinding, and ClusterRoleBinding.
- Write permissions by API group, resource, verb, and namespace scope.
- Separate permissions for discovery, config, Secrets, and watcher rather than granting all permissions across every application.
- Use `kubectl auth can-i` and inspect live Pods to verify both required permissions and permissions that must be denied.
- Distinguish identity errors, RBAC errors, TLS/network errors, and Spring configuration errors.

Main scenario: `catalog-service` runs in the `training` namespace and uses a DiscoveryClient that calls the Kubernetes API directly in this namespace. The initial lab uses the `Endpoints` path and does not read ConfigMaps or Secrets via the API. Later extensions add permissions per requirement rather than automatically applying everything to the initial manifest.

## 2. When does an application need Kubernetes API permissions?

Not every Spring application running on Kubernetes needs API read permissions.

| How the application uses the platform | Does the app process call the Kubernetes API itself? | Impact on ServiceAccount/RBAC |
| --- | --- | --- |
| Calling `http://inventory` via Kubernetes Service and DNS | Not just for using DNS | No need for Service read permission solely for HTTP client name resolution |
| Reading env vars or mounted ConfigMap/Secret files provided to the Pod | Not just for reading env/files | Does not automatically need `get secrets` or `get configmaps` API permissions |
| Using DiscoveryClient backed by Fabric8/Kubernetes Java Client calling the API | Yes | Needs identity and read permissions for corresponding discovery resources |
| Loading ConfigMap/Secret via Spring Cloud Kubernetes API integration | Yes | Needs permissions on the exact config source matching how the client queries |
| Using LoadBalancer with instance source directly from DiscoveryClient | Depends on instance source | Permissions belong to the instance-fetching path, not from the LoadBalancer name alone |
| Running Configuration Watcher | Yes on the watcher workload | Watcher needs its own identity and permissions per watched scope |
| App using HTTP DiscoveryClient talking to DiscoveryServer | API is usually accessed by the server | Evaluate server permissions and client HTTP path separately |

API read permissions of an application's ServiceAccount are not the mechanism authorizing kubelet to mount Secrets into a Pod. A deployer's permissions to create/update Pods still must be controlled separately, because a Pod can be configured to use different data or identities.

The Spring Cloud Kubernetes permission list must be checked against the starter, version, features, and reading mode in use. Security docs list discovery and config resource groups; that does not mean every application must read both groups. [Spring Cloud Kubernetes: Security and ServiceAccounts](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

## 3. Identity and authorization chain

```mermaid
flowchart LR
    A[Deployment Pod template] -->|serviceAccountName| B[ServiceAccount catalog-runtime]
    B --> C[Identity of API requests]
    D[RoleBinding in training] -->|subject| B
    D -->|roleRef| E[Role catalog-discovery-reader]
    E --> F[Allowed resources and verbs in training]
    C --> G[API server authenticates and checks permissions]
    F --> G
```

### 3.1. What does each resource solve?

| Resource | Scope | Responsibility |
| --- | --- | --- |
| ServiceAccount | Namespace | Workload identity that can be attached to a Pod |
| Role | Namespace | Set of permissions for resources within one namespace |
| ClusterRole | Cluster-wide where declared | Reusable permission template; can also describe non-namespaced resources |
| RoleBinding | Namespace | Binds a Role or ClusterRole to subjects, limiting namespaced permissions to the binding's namespace |
| ClusterRoleBinding | Cluster-wide | Binds a ClusterRole cluster-wide according to its rules |

A ServiceAccount does not automatically have full permissions in its namespace. A Role does not grant permissions without a binding. Nor does a ClusterRole grant cluster-wide permissions just because it contains the word `Cluster`: the binding type determines the scope granted for namespaced resources.

An identity can receive permissions from multiple bindings; RBAC is purely additive and has no deny rules to override permissions granted elsewhere. Thus, adding a narrow Role does not revoke broad permissions from an older binding. [Kubernetes: RBAC objects and additive rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 3.2. Full identity includes the namespace

ServiceAccount `catalog-runtime` in `training` has the API username:

```text
system:serviceaccount:training:catalog-runtime
```

`catalog-runtime` in namespace `shared` is a different identity. When reading errors or checking permissions, match this full name against the Pod's namespace and the subject in the RoleBinding.

A Pod that does not specify a ServiceAccount gets assigned the `default` account in its namespace. Declaring it explicitly avoids depending on bindings that may already exist on `default`. [Kubernetes: Service accounts for Pods](https://kubernetes.io/docs/concepts/security/service-accounts/).

## 4. Designing permissions from API operations

### 4.1. API group, resource, and verb

Example rule allowing discovery data reads:

```yaml
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
```

Meaning:

- `apiGroups: [""]` is the core API group, not the string `v1`.
- `resources` uses the API resource names, plural and lowercase.
- `get` reads one object, `list` retrieves a collection, and `watch` streams changes via the API mechanism.

You cannot deduce RBAC verbs from the HTTP method alone. Various HTTP `GET` requests may be classified as `get`, `list`, or `watch` depending on endpoint and parameters. [Kubernetes: Mapping requests to authorization verbs](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

| Resource | API group in rule | Notes |
| --- | --- | --- |
| `pods`, `services`, `endpoints`, `configmaps`, `secrets` | `""` | Core API group |
| `endpointslices` | `discovery.k8s.io` | Distinct from the `endpoints` resource |
| `deployments` | `apps` | Not inherently needed just to read instance lists |
| `leases` | `coordination.k8s.io` | May be used for leader election; add only when the component truly needs it |
| `roles`, `rolebindings` | `rbac.authorization.k8s.io` | Business applications generally do not need to manage permissions themselves |

Permission on `pods` does not imply permission on `pods/log` or `pods/exec`. Subresources must be evaluated separately. An operator needing to view logs is not a reason to grant `pods/log` to the runtime ServiceAccount.

### 4.2. Choose namespace and resources before writing YAML

For the main scenario, the lab decisions are:

```text
Identity: system:serviceaccount:training:catalog-runtime
Discovery scope: training
Discovery path: Kubernetes API, Endpoints mode
Resources: services, endpoints, pods
Verbs: get, list, watch
Read config/secret via API: no
Write Kubernetes resources: no
```

The three discovery resources above follow the permission group described in Spring Cloud Kubernetes documentation for the direct client. This is a chosen lab configuration, not a claim that every version or option needs identical permissions. In real deployments, check your client's actual call flow and remove unused permissions after verification.

A label selector inside the application helps filter relevant data; it does not turn a namespace-wide Role into label-restricted authorization. Do not treat client-side filtering configuration as a security boundary.

## 5. Complete manifest for single-namespace discovery

### 5.1. Assumptions of the example

The application is packaged as an image, includes a direct Kubernetes DiscoveryClient compatible with the Spring Boot/Spring Cloud stack in use, and listens on port `8080`. The image's entrypoint accepts Spring Boot configuration arguments via `args`.

Filenames in this lesson are suggested names for the practice project. The `training` namespace has already been created by the lab administrator; this manifest does not create the namespace or grant permissions to the deployer.

Replace `registry.example.com/training/catalog-service:0.1.0` with a real image the cluster can pull. A Role does not solve image registry errors, health endpoints, or network policies.

### 5.2. ServiceAccount, Role, RoleBinding, and Deployment

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-runtime
  namespace: training
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-discovery-reader
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-discovery-reader-binding
  namespace: training
subjects:
  - kind: ServiceAccount
    name: catalog-runtime
    namespace: training
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-discovery-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: training
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      serviceAccountName: catalog-runtime
      automountServiceAccountToken: true
      containers:
        - name: app
          image: registry.example.com/training/catalog-service:0.1.0
          ports:
            - name: http
              containerPort: 8080
          args:
            - "--spring.cloud.kubernetes.discovery.all-namespaces=false"
            - "--spring.cloud.kubernetes.discovery.use-endpoint-slices=false"
            - "--spring.cloud.kubernetes.config.enabled=false"
            - "--spring.cloud.kubernetes.secrets.enabled=false"
          env:
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
```

This manifest does not attach permissions to read Secrets, ConfigMaps, create Pods, edit Deployments, or manage RBAC. Discovery options are written explicitly so client configuration matches the granted permissions.

Connections to verify:

1. `spec.template.spec.serviceAccountName` points to a ServiceAccount in the same namespace as the Pod.
2. `subjects[].name` and `subjects[].namespace` point to that exact identity.
3. RoleBinding and Role are both in `training`; `roleRef.name` matches the Role name.
4. `roleRef.apiGroup` is `rbac.authorization.k8s.io`. A ServiceAccount subject belongs to the core group; if `subjects[].apiGroup` is specified, its value is the empty string.
5. The namespace the client actually queries matches the Role's scope.

Do not place `serviceAccountName` directly under `Deployment.spec` or inside `containers[]`. It belongs to the Pod spec inside the template.

### 5.3. Why does the ServiceAccount disable automount while the Pod enables it?

The example sets `false` by default on the ServiceAccount, then enables it explicitly on the Pod that actually calls the API. When both places specify a value, the Pod setting takes precedence.

This choice clearly states the workload's requirement; it is not a way to revoke RBAC permissions from the identity. Another Pod could deliberately request the token given Pod-creation permissions and applicable admission policies. [Kubernetes: ServiceAccount attachment and automount precedence](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

If an application only uses DNS and mounted configuration, keep `automountServiceAccountToken: false` on the Pod and omit unnecessary API bindings. Disabling automount does not automatically remove credentials you mounted or configured separately.

### 5.4. Runtime tokens are not files inside the image

Modern Kubernetes clusters issue time-bound tokens via projected volumes/TokenRequest to Pods. The client must use the in-cluster environment's CA, token, and token-refresh mechanism; do not bake tokens or personal kubeconfigs into the image.

Do not create a long-lived token Secret to fix a “ServiceAccount has no auto-generated Secret” error. The absence of a pre-attached token Secret does not mean a Pod cannot receive credentials via the modern mechanism. [Kubernetes: Managing ServiceAccount credentials](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).

## 6. If DiscoveryClient uses EndpointSlice

`endpoints` and `endpointslices` are two distinct resources in two different API groups. Enabling the feature on the client without updating the Role can cause discovery to fail with `Forbidden`.

For versions supporting the option below, application configuration can select:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        use-endpoint-slices: true
```

Then add the matching rule to the discovery Role:

```yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
```

In the sample Deployment, you must update the argument currently setting `use-endpoint-slices=false`; adding a config file with `true` may not override the value passed on the command line.

Keep or remove `endpoints` permission according to the actual API path of your client version and enabled features. Do not grant both forever simply because you have not checked which path the client uses. [Spring Cloud Kubernetes: Discovery and EndpointSlice permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

EndpointSlice belongs to the `discovery.k8s.io` group; do not lump it under `apiGroups: [""]` and expect the rule to take effect. [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

## 7. Adding ConfigMap and Secret permissions based on reading mode

### 7.1. Do not use discovery permissions to infer config permissions

The discovery Role above cannot read ConfigMaps or Secrets. If the application only receives configuration via env/volumes, do not add API permissions just to read already-provided values.

If the application loads configuration via Spring Cloud Kubernetes API integration, determine whether it reads by individual name or lists the entire resource set. Having `config.name` in configuration alone does not prove the client only sends a `get` request for one name.

### 7.2. Case of reading a single ConfigMap at startup

Suppose a lab variant uses the API to read only the `catalog-settings` ConfigMap in `training`, with no watch/reload, no label-selected sources, and no profile-specific ConfigMap lookups. You can isolate permissions with a dedicated Role and RoleBinding:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-getter
  namespace: training
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["catalog-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-getter-binding
  namespace: training
subjects:
  - kind: ServiceAccount
    name: catalog-runtime
    namespace: training
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-getter
```

For this rule to match client behavior, you need a version-supported name-based read mode. Spring Cloud Kubernetes 5.1 documentation describes `SINGLE`, introduced in 5.0.0-M3; the default `BATCH` requires broader list permissions.

Example configuration for a variant satisfying the assumptions above:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: catalog-settings
        namespace: training
        read-type: SINGLE
        include-profile-specific-sources: false
      secrets:
        enabled: false
```

Only use properties and import mechanisms supported by your project's version. When modifying the sample Deployment, remove or update `--spring.cloud.kubernetes.config.enabled=false`; do not let the command line disable the configuration source you just enabled.

If you still use `BATCH`, multiple config sources, profile-specific sources, or other watch mechanisms, recalculate the request set and corresponding permissions. [Spring Cloud Kubernetes: ConfigMap PropertySource and read modes](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

### 7.3. `resourceNames` does not automatically make every request valid

A `get configmaps/catalog-settings` request differs from `list configmaps` followed by client-side filtering. When `resourceNames` is used with `list` or `watch`, the request must carry an appropriate `metadata.name` field selector per RBAC rules, and the client must actually send that selector.

Therefore, do not simply add `watch` to the Role and assume a label-based watcher will run. You must verify the concrete read path; standard label selectors do not satisfy resource-name restrictions.

### 7.4. When the application genuinely needs to read a Secret via API

Add a dedicated rule only for the required Secret name, for example:

```yaml
- apiGroups: [""]
  resources: ["secrets"]
  resourceNames: ["catalog-credentials"]
  verbs: ["get"]
```

This is a rule to be deliberately added to an appropriate Role, not a standalone manifest. Application configuration must use a compatible name-based read path; do not use this rule if the client still lists all Secrets.

`get` permission on a Secret allows reading that object's data, not merely its metadata or a single key in `data`. `list`/`watch` permissions on Secrets can also expose Secret contents; do not treat them as name-listing-only permissions. [Kubernetes: Secrets and access control](https://kubernetes.io/docs/concepts/configuration/secret/).

Separate Secrets from non-sensitive business ConfigMaps, do not print tokens or Secret data in diagnostic commands, and do not grant create/update/delete permissions on Secrets when the application only needs to read.

## 8. Discovering services in another namespace

### 8.1. Permission namespace differs from identity namespace

Suppose `catalog-service` stays in `training`, yet also needs to discover `inventory` in `shared`. One approach is creating a Role and RoleBinding in the target namespace `shared`, while the subject remains the ServiceAccount in `training`.

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-discovery-reader
  namespace: shared
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-reader-from-training
  namespace: shared
subjects:
  - kind: ServiceAccount
    name: catalog-runtime
    namespace: training
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-discovery-reader
```

The `shared` namespace must exist. Roles with the same name in `training` and `shared` are two distinct objects. The RoleBinding above references the Role in `shared`, not the Role in `training`.

Discovery configuration must also specify the allowed namespace set, for example in application config:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - training
          - shared
```

The client must issue requests per corresponding namespace. Permissions per namespace do not imply that a cluster-wide list request is permitted. Do not enable `all-namespaces=true` just to avoid listing a finite set of namespaces.

### 8.2. When to use a ClusterRole?

If multiple namespaces require the same permission template, you can define a ClusterRole and use a RoleBinding in each allowed namespace. This reuses rules without automatically granting access to namespaces lacking a binding.

| Binding pattern | Namespaced scope granted | Suitable scenario |
| --- | --- | --- |
| Role + RoleBinding in `training` | `training` | One workload reading only inside this namespace |
| ClusterRole + RoleBinding in `shared` | `shared` | Reusing a permission template for a designated namespace |
| ClusterRole + multiple RoleBindings | The namespaces with bindings | Finite list of namespaces |
| ClusterRole + ClusterRoleBinding | Cluster-wide per rules | Only when required and scope controls are appropriate |

Cluster-scoped resources, such as Nodes, are not granted cluster-wide effect by a namespaced RoleBinding. A typical discovery application does not need to read Nodes to solve Service-reading errors.

## 9. Configuration Watcher needs its own identity

Watcher is a change-observing workload; not every application Pod should carry ConfigMap/Secret watch permissions. Separate:

- `catalog-runtime`: permissions actually used by the business application.
- `configuration-watcher`: watch, discovery, or leader election permissions actually required by the watcher architecture.
- Deployer identity: creating/updating Deployments, Roles, and RoleBindings per governance policy.

If Secret watching is enabled for the watcher, Secret permissions belong to the watcher and must be reviewed separately. Object filtering labels help pick events to process, but standard RBAC does not restrict read access by label.

For Configuration Watcher versions with HA using Leases, documentation describes a dedicated rule:

```yaml
- apiGroups: ["coordination.k8s.io"]
  resources: ["leases"]
  verbs: ["get", "create", "update"]
```

Grant this only to the corresponding leader-election component. Do not put Lease write permissions or Deployment edit permissions into `catalog-service`'s Role if the application does not perform those actions. [Spring Cloud Kubernetes: Configuration Watcher and HA](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Kubernetes API RBAC does not grant permission to call `/actuator/refresh`. Application HTTP endpoints require their own protection mechanisms and network paths. Correct watch permissions also do not prove beans will update: you must verify the reload/refresh/rollout strategy compatible with your library versions and runtime mode.

## 10. Applying and verifying manifests

The commands below are instructions for learners to execute in an authorized lab cluster. The examples assume the main manifest has been saved as `catalog-rbac.yaml` in the practice project.

### 10.1. Pre-apply checks

```powershell
kubectl config current-context
kubectl get namespace training
kubectl apply --dry-run=server -f .\catalog-rbac.yaml
```

Server-side dry-run validates the request against the API server and relevant policies, but does not prove the application inside the image runs properly or can read the API using the Pod's token.

The person running apply uses the deployer identity in their kubeconfig, not the runtime ServiceAccount just declared. That user needs permissions to create/update the relevant resources and must satisfy privilege-escalation safeguards when creating Roles or bindings. Do not grant RBAC management permissions to the application to fix a deployer's apply error.

After verifying the image, namespace, and contents:

```powershell
kubectl apply -f .\catalog-rbac.yaml
kubectl rollout status -n training deployment/catalog-service
kubectl get serviceaccount,role,rolebinding -n training
```

### 10.2. Checking the identity attached to live Pods

```powershell
kubectl get deployment catalog-service -n training -o 'jsonpath={.spec.template.spec.serviceAccountName}'
kubectl get pods -n training -l app=catalog-service -o 'custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName'
kubectl describe rolebinding catalog-discovery-reader-binding -n training
```

Inspect new Pods after rollout, not just local YAML files or the template. Changing `serviceAccountName` on a Deployment alters the Pod template and triggers a rollout; do not treat editing an existing Pod's identity as a standard update operation.

### 10.3. Testing permissions with impersonation

Use `kubectl auth can-i` to query authorization for the application's identity. To reflect standard ServiceAccount groups in the check, you can prepare PowerShell arguments:

```powershell
$identityArgs = @(
    '--as=system:serviceaccount:training:catalog-runtime',
    '--as-group=system:serviceaccounts',
    '--as-group=system:serviceaccounts:training',
    '--as-group=system:authenticated'
)

kubectl auth can-i list services -n training @identityArgs
kubectl auth can-i watch endpoints -n training @identityArgs
kubectl auth can-i get pods -n training @identityArgs
```

The person running the check needs permission to impersonate the identity and corresponding groups. If the API server rejects impersonation, that is not yet a denial of `catalog-runtime`'s discovery permissions. Ask an administrator or an authorized pipeline to run it; do not elevate the application ServiceAccount's permissions to make this command succeed.

Also verify permissions that the main manifest must not have:

```powershell
kubectl auth can-i get secrets -n training @identityArgs
kubectl auth can-i list configmaps -n training @identityArgs
kubectl auth can-i create pods -n training @identityArgs
kubectl auth can-i patch deployments.apps -n training @identityArgs
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n training @identityArgs
kubectl auth can-i list services -n shared @identityArgs
```

With only the main manifest and no other bindings granting extra permissions, the three discovery reads are expected to return `yes`, and the unneeded actions afterward are expected to return `no`. After applying the cross-namespace variant, listing Services in `shared` is expected to change to `yes`.

After applying the name-based ConfigMap variant, test the exact name:

```powershell
kubectl auth can-i get configmaps/catalog-settings -n training @identityArgs
kubectl auth can-i get configmaps/unrelated-settings -n training @identityArgs
kubectl auth can-i list configmaps -n training @identityArgs
```

Expect `yes`, `no`, `no` respectively when only the described getter permission exists. Do not attempt to read or print real Secret data to prove permissions.

These checks only query authorization for the described requests. They do not verify that a token is mounted into the Pod, that the CA is right, that networking to the API server works, or that the client sends the same kind of request. [Kubernetes: `kubectl auth can-i`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### 10.4. Verifying with a real client

```powershell
kubectl logs -n training deployment/catalog-service
kubectl get pods -n training -l app=catalog-service
```

Continue calling the business flow or discovery verification endpoint designed in the lab. Observe that the client retrieves instances in the right namespace, handles Pod replacement, and recovers watches as expected.

`kubectl logs` here uses the operator's permissions and does not require the application to have permission to read its own logs. HTTP probes called by kubelet also do not inherently require the application to have `get pods` permission; only add API permissions if the application's health integration actually calls the API.

A health endpoint returning `UP` does not prove all discovery/config features have been tested. Conversely, a Kubernetes-related health indicator may fail due to token, network, or permission issues; read the root cause before modifying a Role.

## 11. Reading errors at the right layer

Example authorization error:

```text
User "system:serviceaccount:training:catalog-runtime" cannot list
resource "services" in API group "" in the namespace "shared"
```

Read in order: identity, verb, resource, API group, and namespace. With the main manifest, an error in `shared` matches the designed boundary; fix the client's namespace query configuration or intentionally extend permissions as required—do not grant `cluster-admin`.

| Symptom | Layer to inspect | How to isolate |
| --- | --- | --- |
| `Forbidden`, usually HTTP 403 | Authorization | Match identity, verb, resource, group, and namespace in the error |
| `Unauthorized`, usually HTTP 401 | Authentication | Token, expiration, audience, credential loading and refresh mechanism |
| Certificate/SSL error | TLS | CA, hostname, and client configuration; do not fix with RBAC |
| Connection timeout/refused | Network or endpoint | API server address, DNS, routing, NetworkPolicy, and proxy |
| No token at path expected by client | Credential provisioning | Automount on Pod/ServiceAccount, projected volume, and client config |
| Pod uses `default` | Identity attachment | Placement of `serviceAccountName`, live template, and rollout revision |
| `endpointslices` denied | Wrong resource/group | Rule for `discovery.k8s.io`, not core group |
| Services readable, ConfigMap list denied | Missing permission or wrong read mode | Is config enabled, and is the client using BATCH or SINGLE? |
| Has `get` permission, informer fails | Missing required request type | Is the client calling namespace-wide list/watch? |
| Fails only after running long | Token or long-lived connection | Credential rotation, watch reconnect, and client version behavior |
| Permission that should be blocked returns `yes` | Additive permissions | Direct bindings, group bindings, and active ClusterRoleBindings |
| Role/Binding apply rejected | Deployer identity | Deployer's permissions and bind/escalate rules, not runtime permissions |

Do not use `trust-certs=true`, static tokens, or a broad ClusterRoleBinding as a universal fix. Each error layer has its own signals and solutions.

## 12. Changing permissions and maintaining manifests

Role/RoleBinding are authorization configurations on the API server. Editing a rule usually does not require changing the image; the client may need to retry/reconnect or reinitialize the failed path depending on implementation. Do not assume restarting the Pod is required for RBAC changes to take effect.

Conversely, changing the ServiceAccount in the Pod template requires a new Pod. If changing the object `roleRef` points to, note that a binding's `roleRef` is immutable; plan a replacement binding instead of trying to patch that field in place.

When narrowing permissions:

1. Document the removed feature or changed API path.
2. Inspect all bindings granting permissions to the ServiceAccount and relevant groups.
3. Update the rule/binding in the owning source and re-verify both allowed and unwanted permissions.
4. Verify startup, business calls, watch/reconnect, and active config paths.

Do not conclude Secret permissions were revoked just because you removed a rule from a new Role, if an old ClusterRoleBinding still grants `get/list/watch secrets`. Nor should you create broad bindings for `default` to share among multiple applications with different needs.

Least privilege must be grounded in actual functionality while restricting permissions to create workloads, manage RBAC, or use stronger identities. [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

## 13. Hands-on lab and completion criteria

Perform in the assigned lab namespace, with an image containing a compatible direct DiscoveryClient:

1. Apply the main manifest for `catalog-service`; confirm the Pod uses `catalog-runtime`.
2. Check discovery read permissions in `training` and confirm there are no permissions to read Secrets, list ConfigMaps, or write workloads.
3. Call the flow using discovery; distinguish functional results from plain HTTP health checks.
4. In a controlled test run, target a namespace without granted permissions and read the full error. Restore configuration or add the cross-namespace variant per lab instructions.
5. If using EndpointSlice, update client configuration and add the right API group; confirm you are not relying on leftover permissions from prior tests.
6. Try the name-based ConfigMap variant if supported by your version; confirm reading `catalog-settings` works while listing the namespace or reading another name is denied.
7. If adding a watcher, use a dedicated ServiceAccount and Role; do not merge watcher permissions into the business runtime.
8. Record the allowed request set, checks that must return `no`, and the justification for each retained permission.

Sample handoff table for the practice project:

| Identity | Target namespace | Resource/API group | Verb | Feature requiring permission | Evidence |
| --- | --- | --- | --- | --- | --- |
| `training:catalog-runtime` | `training` | `services`, `endpoints`, `pods` / core | `get`, `list`, `watch` | Direct discovery per lab config | can-i and live client test |
| `training:catalog-runtime` | `training` | `configmaps` / core, name `catalog-settings` | `get` | Name-based config reading variant, if applied | Test allowed name and disallowed name |
| Dedicated watcher identity | Watched namespaces | Per actual watcher configuration | Per required operations | Watching and notifying changes | Watch/reconnect and update delivery path |

Completed when you can explain every link in the manifest, demonstrate that required permissions work, and verify that out-of-scope permissions are not accidentally granted by other bindings.

### Self-check questions

1. Why is creating a ServiceAccount not enough for DiscoveryClient to read Services?
2. Where must `serviceAccountName` sit in a Deployment, and why is editing an existing Pod not the standard way to change identity?
3. Can a RoleBinding in `shared` grant permissions to a ServiceAccount in `training`? Which namespace does it look in for the Role?
4. How does a ClusterRole attached via a RoleBinding differ from one attached via a ClusterRoleBinding?
5. Why must `get configmaps/catalog-settings` and `list configmaps` be checked separately?
6. Does a watcher's label selector restrict Secret read permissions via standard RBAC?
7. If `kubectl auth can-i` returns `yes` yet the Pod reports `Unauthorized`, which layer do you inspect first?
8. Why does adding a narrow Role not revoke broad permissions already granted by another binding?
9. When switching from Endpoints to EndpointSlice, which parts of the manifest and client configuration must change?
10. When using only Service DNS, mounted config files, and HTTP probes, why should discovery API permissions not be granted by default?
