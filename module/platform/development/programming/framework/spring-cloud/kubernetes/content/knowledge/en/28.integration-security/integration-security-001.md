# Evaluating API Server Access Permissions for Each Component

## 1. Purpose of Permission Evaluation

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you on determining which components actually need to call the Kubernetes API server, under which identity they call it, and which operations they need permission to perform.

After this lesson, you will be able to:

- Build a permission matrix for DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher.
- Distinguish between application permissions, supporting controller permissions, and deployer permissions.
- Write Roles and RoleBindings with clear scope.
- Verify both permitted operations and operations that must be denied.
- Recognize configurations that only filter data on the client side without restricting permissions at the API server.

Ongoing scenario: namespace `integration-lab` contains the `orders-api` application, the `inventory-api` service, an optional DiscoveryServer, and a Configuration Watcher. The application can read configuration from mounted files or from the API, depending on the deployment profile.

The profiles in this lesson are **alternative options**, not a requirement to combine all permissions into a single ServiceAccount. Examples use Kubernetes RBAC structures and cross-reference features with the Spring Cloud Kubernetes 5.1 branch documentation. Projects using another branch must verify the exact dependencies, configuration, and behavior of that branch.

The desired outcome is not a single Role that is "enough for every starter." It is a table that justifies each remaining permission with a specific feature and a specific call path.

## 2. Identifying Who Actually Sends the Request

### 2.1. Libraries Do Not Have Their Own RBAC Identity

Within a Spring Boot process, the following components may share the same Kubernetes client or read the same Pod credentials:

~~~text
orders-api
  ├─ DiscoveryClient
  ├─ ConfigMap PropertySource
  ├─ Secrets PropertySource if enabled
  └─ some metadata observation components
           │
           └─ credentials available in the process
                    │
                    └─ Kubernetes API server
~~~

If all of them use the token of the `orders-api-reader` ServiceAccount, the API server sees the same subject:

~~~text
system:serviceaccount:integration-lab:orders-api-reader
~~~

Creating multiple beans or using different package names does not create permission isolation. The effective permissions of the identity must cover the union of operations that the enabled features actually perform.

To separate permissions more cleanly, responsibilities can be moved to another process/Pod and ServiceAccount, such as DiscoveryServer or Configuration Watcher. That approach introduces an additional communication path that must be secured and operated.

### 2.2. Separating Subjects in the System

| Subject | Example Identity | Role in Evaluation |
| --- | --- | --- |
| Business application | ServiceAccount of `orders-api` | Retains only permissions needed for features inside the application |
| DiscoveryServer | Dedicated ServiceAccount | Reads the Kubernetes catalog on behalf of HTTP discovery clients |
| Configuration Watcher | Dedicated ServiceAccount | Watches configuration and emits notifications |
| Kubelet | Cluster-managed node identity | Fetches volume sources and runs Pods via Kubernetes mechanisms |
| Deployment pipeline | CI/CD identity | Creates or updates assigned workloads |
| Troubleshooter | Operations account | Reads resources or impersonates when granted permission |

An application reading a mounted Secret does not mean the application's token sent a request to read that Secret. Kubelet and the application process are two different subjects.

Conversely, if a Kubernetes client inside the application is used to read Secrets via the API, you must evaluate the permissions of the credential that this specific client uses.

### 2.3. Verifying Identity in a Real Environment

The actual identity may differ from the intended one if:

- The Pod uses the wrong `serviceAccountName`.
- The client is configured with a different kubeconfig or token.
- A sidecar has its own credential.
- An out-of-cluster runtime uses a developer's credential.
- Admission webhooks or an identity management system injects volumes/tokens.

Do not use "it works on my local machine" to conclude that the ServiceAccount in the cluster has the right permissions.

A ServiceAccount is attached to a Pod via `spec.serviceAccountName`; token automounting can be disabled, and the Pod-level setting takes precedence if it differs from the ServiceAccount setting. See [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

## 3. Translating Each Call Path into a Concrete Permission Requirement

Each evaluation entry should describe the following set of details:

~~~text
subject
+ API group
+ resource or subresource
+ verb
+ namespace
+ resource name if restricted
+ business/technical reason
~~~

Example:

~~~text
Subject:  system:serviceaccount:integration-lab:config-reader
API group: ""
Resource: configmaps
Verb: get
Namespace: integration-lab
Name: orders-settings
Reason: load a known ConfigMap by name at startup
~~~

### 3.1. HTTP GET Is Not Always Equivalent to RBAC get

| Illustrative Request | Verb to Evaluate |
| --- | --- |
| `GET /api/v1/namespaces/integration-lab/configmaps/orders-settings` | `get` |
| `GET /api/v1/namespaces/integration-lab/configmaps` | `list` |
| `GET /api/v1/namespaces/integration-lab/configmaps?watch=true` | `watch` |
| `POST` to create a resource | `create` |
| `PUT` to update a resource | `update` |
| `PATCH` to partially modify a resource | `patch` |

Kubernetes classifies requests by resource, scope, and operation. `get`, `list`, and `watch` permissions can all return object contents; `list` does not return only names. See [Kubernetes Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

A client using an informer may start with LIST, then WATCH, and may LIST again when resynchronizing. Therefore, observing a single successful GET does not prove sufficient permissions for that feature's full lifecycle.

### 3.2. Specifying the Correct API Group and Subresource

| Target Object | API Group in RBAC | Resource Name |
| --- | --- | --- |
| Pod | `""` | `pods` |
| Service | `""` | `services` |
| Endpoints | `""` | `endpoints` |
| ConfigMap | `""` | `configmaps` |
| Secret | `""` | `secrets` |
| EndpointSlice | `discovery.k8s.io` | `endpointslices` |
| Lease | `coordination.k8s.io` | `leases` |
| Pod logs | `""` | `pods/log` |

Do not write `apiGroups: ["v1"]` for core resources. API version and API group are two different concepts.

Do not infer from Pod read permission that reading logs or executing commands in a container is allowed. Subresources such as `pods/log` and `pods/exec` must be evaluated separately and are not default requirements for discovery.

### 3.3. Effective Permissions Are the Union of All Grants

RBAC is additive; there is no "deny" rule in a Role to subtract permissions granted by another binding. A Role is namespace-scoped; a ClusterRole can be reused via a RoleBinding or granted cluster-wide via a ClusterRoleBinding. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Therefore, inspecting only a newly created Role is not enough. You must consider RoleBindings, ClusterRoleBindings, the identity's groups, and other authorization policies if the cluster uses them.

A narrow Role does not protect an application if the same ServiceAccount still has a binding that reads across the entire cluster.

## 4. Permission Evaluation Matrix for Spring Cloud Kubernetes Components

The following table is a starting point for investigation, not a universal Role guaranteed to be minimal for every version.

| Component or Usage Pattern | Does the Application Need to Call the API Server Directly? | Resources/Operations to Review | Subject That Needs to Hold the Permission |
| --- | --- | --- | --- |
| Standard HTTP client calling a known Kubernetes Service DNS name | No, unless another feature uses the API | Do not grant Service read permission just for making HTTP calls to the Service | No runtime API permission arises from this call path |
| Reading mounted ConfigMap/Secret files | No, from reading the files | Evaluate mount configuration and workload creation permissions at the deployment layer | Kubelet performs source retrieval; the application only has permissions to the provided files |
| Receiving Pod name/namespace via Downward API | No, from reading the provided data | Do not grant `list pods` just to know the namespace | No query permission arises from this path |
| DiscoveryClient using Fabric8 or Kubernetes Java Client | Yes | `services`, `endpoints` or `endpointslices`, and `pods` depending on implementation/features; usually `get/list/watch` | Application's ServiceAccount |
| HTTP DiscoveryClient | Usually calls DiscoveryServer instead of the API for discovery | Check all other features in the same application | Client has HTTP access; DiscoveryServer has Kubernetes permissions |
| DiscoveryServer | Yes | Catalog resources in the served namespaces | Server's dedicated ServiceAccount |
| Spring Cloud LoadBalancer in POD mode | Follows the DiscoveryClient path in use | Permissions of the instance source | Identity of the process performing discovery |
| Spring Cloud Kubernetes LoadBalancer in SERVICE mode | May still look up Services via the API | Evaluate actual Service read/lookup requests | Identity of the integrated client |
| ConfigMap PropertySource via API | Yes | `configmaps`; GET by name or LIST depending on read mechanism, plus WATCH if watching is enabled | ServiceAccount of the loading/watching process |
| Secrets PropertySource via API | Yes, when this path is enabled | `secrets` within the approved scope | ServiceAccount of the reading process |
| Configuration Watcher | Yes | Watched ConfigMaps/Secrets, plus discovery resources if used to find targets | Watcher's dedicated ServiceAccount |
| Leader election enabled | May require write permissions | Lock resource and verbs matching the backend/version | Only components participating in leader election |
| Basic application HTTP probes | Not just for having probes | No Pod management permission needed to return internal health | No API permission arises from basic probes |
| Kubernetes health/info contributor | Must check the implementation in use | May add a Pod metadata read path | Actual identity of the contributor |

The Spring Cloud Kubernetes security guide lists resource groups associated with the starters, including Pod, Service, Endpoints, ConfigMap, and Secret. That table is an initial reference; you still must narrow it down based on the features actually enabled. See [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

### 4.1. Direct DiscoveryClient vs. HTTP Discovery

Spring Cloud Kubernetes offers Fabric8, Kubernetes Java Client, and HTTP DiscoveryClient options. Namespace and EndpointSlice settings affect query scope and which resource types require permissions. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

With HTTP discovery, permissions are shifted to a supporting process. DiscoveryServer still needs catalog read permissions; the documentation describes the need to read Pods, Services, and Endpoints. See [DiscoveryServer](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

Two-sided evaluation:

- Runtime clients can reduce Kubernetes permissions dedicated specifically to discovery.
- DiscoveryServer becomes a central point for metadata and read permissions; namespaces must be restricted and HTTP endpoints protected.
- If the runtime still loads ConfigMaps via the API, it still needs credentials and permissions for configuration.
- Do not conclude that "the application needs no token" just because you switched the discovery type.

### 4.2. LoadBalancer Does Not Automatically Eliminate Discovery Needs

Spring Cloud Kubernetes LoadBalancer has `POD` and `SERVICE` modes. SERVICE mode still involves a Service lookup step; do not equate it with a standard HTTP client calling a fixed DNS name. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

When building the matrix, trace the chain:

~~~text
HTTP client
  -> target selector
  -> ServiceInstanceListSupplier or equivalent component
  -> DiscoveryClient/Kubernetes client
  -> resources and namespaces actually queried
~~~

Adding caching can reduce call frequency, but it does not eliminate the need for permissions during initialization, cache misses, or resynchronization.

### 4.3. Health Observation Does Not Default to Pod Management Permissions

Spring Cloud Kubernetes Pod health indicator and info contributor expose Pod metadata. Individual contributors can be disabled if unused; check how the implementation retrieves metadata before granting extra permissions. See [Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html) and [Info Contributor](https://docs.spring.io/spring-cloud-kubernetes/reference/info-contributor.html).

If only the Pod name, namespace, or supported fields are needed, they can be provided via the Downward API instead of adding catalog queries. See [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Do not grant `get nodes` just because the health response includes a node name. Having the node name provided in Pod metadata does not mean reading the Node object is required.

## 5. Creating a Permission Profile Before Writing a Role

For each process, record at least the following details:

| Profile Field | Example |
| --- | --- |
| Process | `orders-api` |
| Feature | Reading configuration via API at startup |
| Version/client | Record the exact BOM and deployed implementation |
| Credential | Token of ServiceAccount `config-reader` |
| Resource | `configmaps` |
| Verb | `get` if the execution path only GETs a resource by name |
| Scope | Namespace `integration-lab`, name `orders-settings` |
| Lifecycle phase | Startup; re-evaluate if refresh/watch is enabled |
| Evidence | Version-matching documentation and requests observed in the lab |
| Permissions that must be absent | Reading Secrets, modifying ConfigMaps, creating Pods, reading other namespaces |

To find excess permissions, ask in order:

1. Is this feature actually used, or is it just auto-configured by a dependency?
2. Is there a DNS or mounted-file approach that satisfies the same requirement?
3. Does the client fetch a single exact object, or does it list the entire namespace and filter?
4. Does it open an informer/watch for additional resources?
5. On reconnect, enabling another profile, or adding new replicas, do the requests change?
6. If this permission is granted to the entire process, what is the blast radius if the credential is leaked?

A permission appearing in a general deployment example is not sufficient reason to keep it in a production Role. Conversely, a permission not appearing during a few minutes of observation is not sufficient reason to remove it if recovery paths have not been tested.

## 6. Profile A: Runtime Using Only DNS and Mounted Files

Suppose `orders-api` calls `inventory-api` via a known DNS name and reads configuration/Secrets from volumes. Other API-calling integrations have been disabled or removed after verification.

Dedicated ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: integration-lab
automountServiceAccountToken: false
~~~

The following Pod template snippet is a **patch into an existing Deployment**, not a complete Deployment manifest. The `orders-api` container should keep the project's existing image and business configuration.

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      containers:
        - name: orders-api
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          volumeMounts:
            - name: orders-config
              mountPath: /etc/orders/config
              readOnly: true
            - name: orders-secret
              mountPath: /etc/orders/secret
              readOnly: true
      volumes:
        - name: orders-config
          configMap:
            name: orders-settings
        - name: orders-secret
          secret:
            secretName: orders-db
~~~

The referenced ConfigMap and Secret must exist in the Pod's namespace; the application must be configured to actually read those files. Do not use `subPath` if you expect to receive volume updates through the standard mechanism.

In this profile, do not create a RoleBinding for reading ConfigMaps/Secrets for the runtime just to allow mounting. File access paths and workload deployment permissions must be evaluated separately. Kubernetes describes delivering Secrets to Pods via the volume/kubelet mechanism. See [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Disabling automount reduces automatic credential provisioning into the Pod; it is not a network rule blocking the API server, does not delete existing bindings, and does not prevent credentials from being supplied via another path.

Mounting a Secret does not make its data harmless either: a process allowed to read the file can still read the mounted secret itself. What is reduced here is the ability to use credentials to query additional resources beyond those explicitly provided.

## 7. Profile B: Direct Discovery in a Single Namespace

The example below uses a discovery profile via **Endpoints** following the permission group commonly seen in documentation. It is intentionally separated from ConfigMap and Secret read permissions.

This is a starting point to verify with the client in use; it does not claim that all three resources are minimal for every configuration.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-reader
  namespace: integration-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-catalog-reader
  namespace: integration-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-reader-catalog
  namespace: integration-lab
subjects:
  - kind: ServiceAccount
    name: discovery-reader
    namespace: integration-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-catalog-reader
~~~

The Pod or Deployment selects `serviceAccountName: discovery-reader` when using this profile. Appropriate credentials are required for the client, including the token mechanism and CA verification; do not blindly copy the disabled-token configuration from Profile A and assume the API client can still authenticate.

If using EndpointSlice, check the `spring.cloud.kubernetes.discovery.use-endpoint-slices` property and add the corresponding resource group:

~~~yaml
- apiGroups: ["discovery.k8s.io"]
  resources: ["endpointslices"]
  verbs: ["get", "list", "watch"]
~~~

This is an item inside `rules`. Once the query path has been switched to EndpointSlice, check via documentation and client behavior whether Endpoints permission is still needed. Do not keep both just to "be safe."

Similarly, evaluate the need for `pods` according to the implementation and metadata features. Neither remove permissions blindly from an insufficiently observed setup nor use the need for Pod metadata to justify permission to read logs, exec, or modify workloads.

### 7.1. Multiple Namespaces Do Not Necessarily Require a ClusterRoleBinding

If only two specific namespaces are needed, you can use a single ClusterRole for reading namespaced resources and create a RoleBinding in each target namespace.

~~~text
ServiceAccount in integration-lab
  -> RoleBinding in integration-lab
  -> RoleBinding in inventory-lab
  -> no binding in namespaces outside the list
~~~

A RoleBinding must reside in the namespace containing the target resources; `subjects[].namespace` identifies the ServiceAccount's namespace. These two locations have different meanings.

The `all-namespaces` setting can trigger cluster-wide list requests. Do not enable it and then grant a ClusterRoleBinding to fix an error caused by configuration exceeding actual needs.

The client's namespace list and the API server's permission boundaries must match. Setting namespaces only in application configuration does not remove permission to read other namespaces if the credential is still granted that permission.

## 8. Profile C: Reading a Known ConfigMap by Name

Suppose you have verified that the configuration loading path only GETs `orders-settings` in `integration-lab`, without batch listing, extra profiles, reload, or watch.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: integration-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-settings-getter
  namespace: integration-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-orders-settings
  namespace: integration-lab
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: integration-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-settings-getter
~~~

This Role expresses the contract for GET by name. It does not automatically make Spring Cloud Kubernetes switch from LIST to GET.

The 5.x ConfigMap PropertySource documentation distinguishes `BATCH` and `SINGLE`: batch may fetch a set of resources in the namespace before filtering; single fetches by name. Check the read mode and enabled configuration sources before applying a name-restricted Role. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Illustrative configuration for branches supporting this mode:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        read-type: SINGLE
        name: orders-settings
        namespace: integration-lab
        include-profile-specific-sources: false
~~~

This is only the read-mode portion of the configuration and does not replace the project's dependency configuration and config-source import mechanism. Other sources, profiles, label lookups, and reload features must be examined separately.

### 8.1. resourceNames Is Not a Post-Processing Filter

For LIST/WATCH restricted by name via RBAC, the client must send a matching `metadata.name` field selector to be authorized. A label selector does not substitute for that requirement. Do not assume that every client's informer sends the required selector.

If the client needs to LIST the entire namespace, make an explicit choice:

- Switch the read mechanism to a path that supports restriction by name.
- Accept broader permissions after evaluating the data in the namespace.
- Switch to mounted files if that meets requirements.

Do not mechanically add `list/watch` just to make 403 errors disappear.

### 8.2. Secret Is a Separate Authorization Decision

Secrets PropertySource has both a mount read path and an API read path; the API path must be enabled and evaluated separately. The documentation notes that Secret list permission may allow reading Secret values across the namespace. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

Do not add `secrets` to the same Role merely because ConfigMaps and Secrets are both configuration sources.

If there is a need to GET a Secret by name, design a separate rule and verify that the client actually only GETs the approved names. Enabling the Secret API must be accompanied by decisions on who can see the contents, in what scope, and for what purpose.

## 9. Evaluating Configuration Watcher as an Independent Controller

Watcher has two distinct permission directions:

~~~mermaid
flowchart LR
    API["Kubernetes API server"]
    W["Configuration Watcher"]
    APP["orders-api /actuator/refresh"]
    BUS["Spring Cloud Bus if used"]
    W -->|"Kubernetes credentials and RBAC"| API
    W -->|"HTTP call authorization to app"| APP
    W -->|"broker credentials and permissions"| BUS
~~~

### 9.1. Kubernetes-Side Permissions

Write separate profile entries:

| Watcher Function | Permissions to Investigate |
| --- | --- |
| Watching ConfigMaps | Verbs and scope on `configmaps` |
| Watching Secrets if enabled | Verbs and scope on `secrets` |
| Finding target instances via discovery | Catalog resources matching the client in use |
| Leader election/HA if enabled | Lock resources and write operations matching the backend |

A Watcher profile that only watches ConfigMaps should not implicitly be allowed to read Secrets. Disable the corresponding Secret watching path and verify at startup, during watching, and on reconnect that no unintended Secret requests occur.

Example read rules for a **ConfigMap + discovery via Endpoints** profile, once the required resource groups have been identified:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher-reader
  namespace: integration-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
~~~

This Role must be bound to Watcher's dedicated ServiceAccount, not to every business Pod. If Watcher does not use a discovery path or one of the resource groups above, continue narrowing it based on evidence.

Watch labels can reduce the number of sources processed; they are not an RBAC security boundary in standard Kubernetes. A credential with namespace-wide Secret LIST permission is not restricted to only the Secrets carrying labels chosen by the client.

### 9.2. Lock Update Permission Is Not Application Configuration Update Permission

With the Lease-based HA mechanism described in the 5.1 documentation, Watcher needs operations such as `get/create/update` on `leases` in `coordination.k8s.io`. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Add this only when that feature is actually enabled. Do not switch all ConfigMap/Secret rules to `verbs: ["*"]` just to make leader election work.

If another backend uses a ConfigMap as a lock, separate the lock object from business configuration ConfigMaps. Name and verb restrictions must be compatible with the lock creation/update path; `resourceNames` restrictions cannot automatically apply to every top-level resource CREATE request.

### 9.3. Refresh Call Permission Belongs to the Application

Kubernetes permission `get configmaps` does not grant HTTP `POST /actuator/refresh`. Conversely, a caller allowed to invoke refresh does not automatically gain permission to read Secrets from Kubernetes.

Therefore, evaluate separately:

- Who is allowed to call the management endpoint.
- How the caller is authenticated and authorized.
- Network restrictions to the endpoint.
- Which replicas are selected as targets.
- How successful configuration application is confirmed.

Do not assume a ServiceAccount token is automatically accepted by Spring Security. If you want to use it as a credential for internal HTTP calls, the application and identity verification mechanism must be designed accordingly.

If Bus is used, evaluate broker credentials and permissions along that path; do not use Kubernetes RBAC as a substitute for broker publish/subscribe permissions.

## 10. Verifying Permissions with can-i and Actual Requests

### 10.1. Checking Runtime Identity First

The commands below are lab instructions, run from an admin machine with permission to read workloads:

~~~powershell
kubectl -n integration-lab get deployment orders-api -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl -n integration-lab get deployment orders-api -o jsonpath='{.spec.template.spec.automountServiceAccountToken}'
kubectl -n integration-lab get pods -l app=orders-api -o custom-columns=NAME:.metadata.name,SA:.spec.serviceAccountName,AUTOMOUNT:.spec.automountServiceAccountToken
~~~

An empty automount value in one place is not enough to conclude false; check both the ServiceAccount and the actual Pod configuration. Workload templates and running Pods can also differ during a rollout.

Do not print tokens to the screen to verify identity. Use Pod configuration, redacted logs, and appropriate audit data.

### 10.2. Simulating a Subject with Impersonation

`kubectl auth can-i` checks whether an action is permitted; `--as` can be used to test another identity when the runner has impersonation permission. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

PowerShell example for `discovery-reader`:

~~~powershell
$discoveryIdentity = @(
  '--as=system:serviceaccount:integration-lab:discovery-reader'
  '--as-group=system:serviceaccounts'
  '--as-group=system:serviceaccounts:integration-lab'
  '--as-group=system:authenticated'
)

kubectl auth can-i list services -n integration-lab @discoveryIdentity
kubectl auth can-i watch endpoints -n integration-lab @discoveryIdentity
kubectl auth can-i list secrets -n integration-lab @discoveryIdentity
kubectl auth can-i patch services -n integration-lab @discoveryIdentity
kubectl auth can-i create pods -n integration-lab @discoveryIdentity
kubectl auth can-i get pods --subresource=log -n integration-lab @discoveryIdentity
kubectl auth can-i list services -n integration-other @discoveryIdentity
~~~

In a lab environment where Profile B is applied properly with no extra grants, the first two lines are expected to return `yes`, and the remaining lines are expected to return `no`.

Groups are specified explicitly so bindings granted to ServiceAccount groups are not missed. The runner needs permission to impersonate both the identity and the requested groups. If impersonation is denied, that is not a denial result for the target ServiceAccount. See [user impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation).

Do not grant impersonate permission to an application just to make these check commands run. This permission belongs to a controlled testing/operations channel.

### 10.3. Verifying a Name-Restricted Role Specifically

~~~powershell
$configIdentity = @(
  '--as=system:serviceaccount:integration-lab:config-reader'
  '--as-group=system:serviceaccounts'
  '--as-group=system:serviceaccounts:integration-lab'
  '--as-group=system:authenticated'
)

kubectl auth can-i get configmaps/orders-settings -n integration-lab @configIdentity
kubectl auth can-i get configmaps/unrelated-settings -n integration-lab @configIdentity
kubectl auth can-i list configmaps -n integration-lab @configIdentity
kubectl auth can-i update configmaps/orders-settings -n integration-lab @configIdentity
kubectl auth can-i get secrets/orders-db -n integration-lab @configIdentity
~~~

When only Profile C is applied, only the first line is expected to return `yes`.

Next, run read requests on non-sensitive lab ConfigMaps:

~~~powershell
kubectl -n integration-lab get configmap orders-settings -o name @configIdentity
kubectl -n integration-lab get configmaps -o name @configIdentity
~~~

GET by name is expected to succeed; unrestricted LIST is expected to be denied. `-o name` only changes kubectl's output formatting; it does not turn a LIST request into a "read names only" permission.

### 10.4. can-i Does Not Verify the Entire Connection Path

Authorization results do not prove:

- That the Pod actually has the right token.
- That the token is valid, has the right audience, and is reloaded by the client upon rotation.
- That the API server CA and hostname are verified properly.
- That networking from the Pod to the API server works.
- That the informer completes initialization and reconnects properly.
- That the feature actually sends only the predicted requests.

Modern ServiceAccount tokens use projected tokens and rotation; do not design applications around copying static tokens into configuration. See [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

Therefore, you must test using the actual deployed process in the lab, with the same client and configuration intended for use. Looking only at admin command results does not verify runtime credentials.

## 11. Using Audit Logs to Reconcile Granted vs. Used Permissions

When you have access to the cluster audit channel, inspect at minimum:

~~~text
user.username
user.groups
verb
objectRef.apiGroup
objectRef.resource
objectRef.subresource
objectRef.namespace
objectRef.name
responseStatus.code
requestURI
~~~

The `Metadata` audit level records request metadata without recording request/response bodies; exact fields depend on the audit policy and cluster service. See [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Example interpretation of a condensed record:

~~~text
user=system:serviceaccount:integration-lab:config-reader
verb=list
resource=configmaps
namespace=integration-lab
code=403
~~~

This indicates the client performed a LIST, contradicting the assumption of "only GET a single ConfigMap." The right response is to inspect the read mode, label-based sources, profiles, or client in use. Do not immediately add LIST by default.

Phases to observe:

1. Cold startup.
2. First discovery call.
3. Updating an allowed watched ConfigMap or Secret.
4. Watch disconnection and reconnection.
5. Joining of a new replica.
6. Leader change if leader election is enabled.
7. Credential rotation.

Not seeing a request in a short audit window is only evidence for that window. Caching or unexecuted code paths can hide actual requirements.

Do not enable Secret body logging for convenience during permission evaluation. Avoid placing Authorization headers, tokens, or secret values in application logs and test reports.

## 12. Easily Misunderstood Boundaries

### 12.1. Client Label and Namespace Selectors Do Not Replace RBAC

If a Role allows LIST on all ConfigMaps in a namespace, the client can send requests with different labels or no labels at all. Library-side filters help select data and reduce work; they do not create a server-side permission restricted to a subset of labels in standard Kubernetes RBAC.

Similarly, the namespace configured in the application is the intended query target. The actual permission scope still depends on bindings.

### 12.2. "Read-Only" Can Still Expose Sensitive Data

Reading Secrets can expose database credentials or access to other systems. Reading Pod/Service metadata can also expose internal addresses, application names, and annotations that should not be public.

Therefore, assess the impact of returned contents, not just whether a permission can modify resources.

### 12.3. Skipping API Secret Reads Still Requires Reviewing Workload Creation Permissions

A subject with permission to create workloads may be able to reference Secrets or choose a ServiceAccount in the namespace, depending on relevant admission controls. This is why deployment permissions and namespace boundaries must be reviewed alongside direct read permissions. See [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Do not use the runtime's lack of `get secrets` to conclude that the pipeline can create arbitrary Pods without impacting secrets.

### 12.4. NetworkPolicy, TLS, and RBAC Solve Different Layers

- Network restrictions determine which connection paths can reach the target.
- TLS verifies the target and protects data in transit as configured.
- Credentials establish the authenticated subject.
- Authorization decides which operations the subject is permitted to perform.

A successful connection does not prove sufficient permissions. TLS errors must not be fixed by adding Roles. 403 errors must not be fixed by disabling certificate verification.

### 12.5. Revoking Permissions Does Not Erase Already Read Data

Removing a binding does not automatically clear Secrets already read into RAM, mounted files, or copied data. Open watches/connections and credential rotation must also be evaluated according to actual mechanisms.

If a credential has been exposed, the remediation plan must address both the compromised credential and the secrets it could have read. Do not treat editing a Role as sufficient to revoke all distributed copies of data.

## 13. Exercise: Separating Permissions of a Shared-Account Deployment

Suppose the initial design uses one ServiceAccount for `orders-api`, DiscoveryServer, and Watcher. That account was allowed to read ConfigMaps, Secrets, Pods, Services, and Endpoints across multiple namespaces.

Actual requirements:

- `orders-api` only calls `inventory-api` DNS and reads mounted ConfigMaps/Secrets.
- DiscoveryServer only serves the catalog for `integration-lab`.
- Watcher only watches ConfigMaps and finds replicas that need refreshing.
- Leader election is not enabled in this lab deployment version.
- The pipeline is responsible for updating Deployments; the runtime does not modify workloads itself.

### 13.1. Target Design

| Component | ServiceAccount/Identity | Target Permissions | Permissions Removed from This Component |
| --- | --- | --- | --- |
| `orders-api` | `orders-runtime` | No API permissions needed for the stated paths; disable token automount | Reading catalog and Secrets via API |
| DiscoveryServer | `discovery-reader` | Read identified discovery resources in one namespace | Reading ConfigMaps/Secrets and modifying workloads |
| Watcher | `config-watcher` | Watch ConfigMaps, read catalog needed for target selection | Reading Secrets if disabled; writing locks when election is off |
| Pipeline | Dedicated CI/CD identity | Deployment permissions strictly within managed scope | Do not reuse this credential for runtime |

This is a target design to be verified, not a report claiming the lab system has already run successfully.

### 13.2. Verification Sequence in an Isolated Environment

1. Prepare namespace `integration-lab` and a control namespace `integration-other`.
2. Create non-sensitive configuration resources for testing; lab Secrets contain only dummy data.
3. Record the exact versions, enabled features, and ServiceAccount of each Pod.
4. Apply the corresponding permission profiles through an authorized deployment channel.
5. Verify allowed and expected-denied permissions using `can-i`.
6. Restart each lab component to observe initialization paths without relying on stale cache.
7. Invoke discovery, update a ConfigMap, and verify each replica receives configuration via the designed mechanism.
8. Test disconnecting/reconnecting the API path in the lab to observe generated LIST/WATCH calls.
9. Reconcile audit logs and redacted logs against the expected matrix.
10. Delete the old shared binding through the deployment process after confirming workloads have switched to their target identities.

Do not leave the old binding in place and declare success just because the new narrow Roles cause no errors. While broad grants still exist, the new permission boundary has not been proven.

### 13.3. Signals Requiring Further Investigation

| Symptom | What to Check |
| --- | --- |
| Runtime needs no API, yet Pod read requests still appear | A contributor or auto-configured feature is still enabled |
| ConfigMap by name still triggers LIST | Read mode, label source, profile, or implementation |
| Watcher triggers Secret requests despite a ConfigMap-only profile | Secret watching/loading feature is not disabled as intended |
| ServiceAccount can read the control namespace | Broad binding or group-level binding |
| Works with admin kubectl, but Pod gets 403 | Wrong subject, wrong permission group, or different actual request |
| HTTP discovery still requires a token in runtime | Another feature still calls Kubernetes API, or client config is wrong |
| Fails only on reconnect | Missing permissions for resync phase or differences from startup path |

## 14. Evaluation Deliverables to Hand Over

An evaluation usable for deployment decisions should contain:

- List of processes and the actual identity of each process.
- Enabled/disabled Spring Cloud Kubernetes features and relevant versions.
- Matrix of resources, API groups, verbs, namespaces, and restricted names.
- Selected Roles/Bindings along with the rationale for keeping each permission group.
- Sensitive permissions confirmed unnecessary, such as Secret, exec, log, or workload modification.
- Evidence of allows/denies and behavior across startup, watch, and recovery phases.
- Unverified assumptions and the scope requiring re-evaluation when new features are enabled.

Every time you add a starter, change the client type, switch from Endpoints to EndpointSlice, or enable Secret monitoring or leader election, the permission profile can change. Re-evaluate based on the resulting call paths instead of reusing a single broad Role for every component.
