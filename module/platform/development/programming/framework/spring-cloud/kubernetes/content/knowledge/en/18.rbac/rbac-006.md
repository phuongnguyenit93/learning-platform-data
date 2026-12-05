# Permissions on Services, Endpoints, Pods, and Configuration Resources

In the **SPRING_CLOUD_KUBERNETES** module, features such as DiscoveryClient, loading ConfigMaps/Secrets via API, and Configuration Watcher need to read different Kubernetes resources. An application that only calls Services via DNS does not have the same permission needs as an application that queries the API itself to select individual instances.

This lesson belongs to the **RBAC Authorization** chapter and guides you through translating each feature's requirements into resources, API groups, verbs, and namespace scope. Spring configurations are illustrated based on the **Spring Cloud Kubernetes 3.3.x** branch. When using a different version or implementation, verify against documentation and actual API requests; do not copy a single Role containing every resource for every application.

## 1. Start from the Data Access Path

Before writing a Role, identify **which process calls the Kubernetes API**.

~~~mermaid
flowchart TD
    A["What information does the application need?"] --> B["Call Service via DNS"]
    A --> C["Query Kubernetes API directly"]
    A --> D["Read mounted ConfigMap/Secret files"]
    B --> E["No API read permissions needed just to make HTTP calls via Service"]
    C --> F["Identify ServiceAccount, resource, verb, and namespace"]
    D --> G["Kubelet provides volume; application reads files"]
    F --> H["Appropriate Role or ClusterRole"]
    H --> I["Binding to the right ServiceAccount"]
~~~

For example, calling `http://inventory.sck-lab.svc.cluster.local:8080` is application network communication, with an illustrative cluster domain of `cluster.local`. It is not equivalent to requesting to read a `Service` object from the Kubernetes API. If other features still call the API, they still need their own permissions.

| Actually Used Feature | Data Source | How to Determine Permissions |
| --- | --- | --- |
| Call Service via DNS | DNS and network connection to Service | Do not add API permissions just for this call |
| DiscoveryClient accesses API directly | Service, backend addresses, Pod info | Read permissions on discovery resources used by the client |
| DiscoveryClient gets data from Discovery Server | HTTP to intermediary server | Kubernetes API permissions sit on the server process |
| Spring Cloud LoadBalancer picks instances from discovery | Instance list provided by discovery source | Check where the instance source calls the API |
| Read ConfigMaps via API | ConfigMap objects | Permissions on `configmaps` |
| Read Secrets via API | Secret objects | Permissions on `secrets` when this feature is enabled |
| Read configuration via volume | Files in container | No API permissions needed for the app just to read files |
| Configuration Watcher | Config events and target refresh info | Config watch permissions and discovery permissions for Watcher |

This table helps avoid the inference "running on Kubernetes means needing read permissions across the whole namespace." Keep the needs of business applications, Discovery Server, and Configuration Watcher separate.

## 2. Use the Exact Resource Names and API Groups

In RBAC, `resources` uses API resource names, which are typically plural and lowercase.

| Object | `resources` | `apiGroups` | Role in Spring Integration |
| --- | --- | --- | --- |
| Service | `services` | `""` | Service name, ports, selectors, and metadata |
| Endpoints | `endpoints` | `""` | Backend addresses and ports per the Endpoints API |
| EndpointSlice | `endpointslices` | `discovery.k8s.io` | Backend address slices per the EndpointSlice API |
| Pod | `pods` | `""` | Metadata, status, and Pod details needed by the client |
| ConfigMap | `configmaps` | `""` | Non-sensitive configuration via API |
| Secret | `secrets` | `""` | Sensitive data via API |

`apiGroups: [""]` denotes the **core API group**, not all API groups. For EndpointSlice, do not write `apiGroups: ["discovery.k8s.io/v1"]`: this field contains only the group, without the version.

Compare API paths:

~~~text
/api/v1/namespaces/sck-lab/services
/api/v1/namespaces/sck-lab/endpoints
/api/v1/namespaces/sck-lab/pods
/api/v1/namespaces/sck-lab/configmaps
/api/v1/namespaces/sck-lab/secrets

/apis/discovery.k8s.io/v1/namespaces/sck-lab/endpointslices
~~~

"Endpoint" is also used to refer to application URLs like `/actuator/health`. That URL is not the Kubernetes `endpoints` resource. Permission to read `endpoints` does not bypass Actuator authentication.

Per the [EndpointSlices documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/), EndpointSlices store backend information and there may be multiple objects for a single Service. Therefore, you should not assume EndpointSlice names equal the Service name to restrict `resourceNames`.

## 3. Distinguish get, list, and watch

The three read verbs do not substitute for one another:

| Verb | Meaning | Example |
| --- | --- | --- |
| `get` | Read a single object whose name is known | Read ConfigMap `catalog-api` |
| `list` | Read a collection of objects | List Services in a namespace |
| `watch` | Monitor changes over time | Receive Pod changes from an informer |
| `create` | Create an object | Create a new ConfigMap |
| `update`, `patch` | Modify an object | Change ConfigMap data |
| `delete` | Delete an object | Delete a Pod |

Even though many operations use HTTP GET, authorization still distinguishes `get`, `list`, and `watch` by request form. See [Kubernetes Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/#request-verbs-and-authorization).

Example:

~~~text
GET /api/v1/namespaces/sck-lab/configmaps/catalog-api
    -> get configmaps, name catalog-api

GET /api/v1/namespaces/sck-lab/configmaps
    -> list configmaps

GET /api/v1/namespaces/sck-lab/configmaps?watch=true
    -> watch configmaps
~~~

An informer typically needs to fetch the initial list and then watch for changes. Granting only `watch` does not guarantee initialization or reconnection will work. Conversely, a client that only loads configuration at startup does not inherently need `watch`.

An application reading and watching resources does not need permission to modify them just because Kubernetes continuously updates backends. Creating/deleting Pods and updating Endpoints belong to their respective controllers, not to discovery clients.

### Pod Permissions Do Not Mean Permissions Inside a Pod

Reading `pods` can retrieve status fields inside the Pod object. You do not need permission to modify `pods/status` just to inspect readiness.

Subresources such as `pods/log`, `pods/exec`, and `pods/portforward` are separate access paths. A typical discovery role does not need permission to read logs or open exec sessions. During troubleshooting, operators use operator identities and permissions rather than expanding the application ServiceAccount for convenience.

## 4. Connect ServiceAccount, Role, and Binding

A request succeeds only when the identity using the token is granted appropriate permissions on the right resource and scope.

- **ServiceAccount** is the identity attached to a Pod.
- **Role** describes permissions within a namespace.
- **RoleBinding** binds a Role or ClusterRole to subjects within the binding's namespace scope.
- **ClusterRoleBinding** can grant a ClusterRole's permissions at cluster scope.

A RoleBinding referencing a ClusterRole still restricts permissions on namespaced resources to the binding's namespace. Creating a ClusterRole does not mean every ServiceAccount has received those permissions.

RBAC permissions are additive: a narrow Role does not revoke permissions from another broad binding. These principles are described in [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole).

When reviewing a configuration, check each item separately:

1. Which `spec.serviceAccountName` is the Pod running with?
2. Does the subject in the binding have the exact name and namespace of that ServiceAccount?
3. Does `roleRef` point to the right name, kind, and API group?
4. Is the Role or binding placed in the namespace containing the resources to read?
5. Does another binding widen total permissions beyond what was intended?

## 5. Baseline Example: Discovery Only in One Namespace

Suppose `catalog-api` needs DiscoveryClient to access the API directly in `sck-lab`, using the Endpoints API and not reading ConfigMaps/Secrets via API.

[Spring Cloud Kubernetes 3.3 Security Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html) lists `pods`, `services`, and `endpoints` for Fabric8/Kubernetes Java Client discovery starters. This is a starting permission group for the example, not a guarantee that every mode of every version sends the exact same requests.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: sck-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sck-discovery-reader
  namespace: sck-lab
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints", "pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-api-discovery
  namespace: sck-lab
subjects:
  - kind: ServiceAccount
    name: catalog-api
    namespace: sck-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: sck-discovery-reader
~~~

In the application Deployment's Pod template, set:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: catalog-api
~~~

This is a snippet to merge into an existing Deployment, not a complete Deployment manifest. Template changes must be rolled out so new Pods use the right ServiceAccount.

Restrict discovery to the appropriate namespace in the application configuration:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - sck-lab
        use-endpoint-slices: false
~~~

Lookup configuration and RBAC scope must align with each other. The namespace list in Spring only decides where the client searches; it does not grant permissions.

This Role intentionally omits `configmaps`, `secrets`, write permissions, or cluster-wide resources like `nodes`. If the application reports missing those permissions, identify which feature is calling the API before adding them.

## 6. When the Client Uses EndpointSlice

Endpoints and EndpointSlice are two different resources. Permission to read `endpoints` in the core group does not include `endpointslices`.

Per [Spring Cloud Kubernetes 3.3 DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html), you can select EndpointSlice with:

~~~properties
spring.cloud.kubernetes.discovery.use-endpoint-slices=true
~~~

If the entire discovery flow in the example has switched to EndpointSlice, the corresponding Role can be declared as:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sck-discovery-reader
  namespace: sck-lab
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

This is an **alternative variant** of the discovery Role in the previous section, not a requirement to grant both APIs in every environment. Remove Endpoints permissions only after confirming no component still uses them. Simultaneously confirm both the cluster and client implementation support EndpointSlice.

You can check the resources exposed by the cluster with:

~~~powershell
kubectl api-resources --api-group=discovery.k8s.io
~~~

This command is run by an operator. The cluster exposing a resource does not prove the application ServiceAccount has permission to read it.

If the client still sends `list endpoints` requests, adding EndpointSlice permissions will not fix that error. Check the active effective configuration and client version.

## 7. Add ConfigMap Permissions When Actually Loading via API

Suppose in addition to discovery, `catalog-api` loads ConfigMaps via Spring Cloud Kubernetes at startup, without using event-driven reload yet.

You can separate configuration permissions into a dedicated Role:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sck-configmap-reader
  namespace: sck-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-api-configmap
  namespace: sck-lab
subjects:
  - kind: ServiceAccount
    name: catalog-api
    namespace: sck-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: sck-configmap-reader
~~~

Example application configuration, with the appropriate Config starter already on the classpath:

~~~yaml
spring:
  application:
    name: catalog-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        namespace: sck-lab
        name: catalog-api
      secrets:
        enabled: false
~~~

This snippet complements the earlier discovery configuration. Do not create a duplicate top-level `spring` key in the same YAML document; merge the branches into the existing configuration.

[ConfigMap PropertySource 3.3 Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html) describes selecting sources by name, namespace, labels, and profiles. The configured name is an input to the source-lookup algorithm; it is not a promise that the client sends only a single GET request by name.

In [Fabric8ConfigUtils 3.3.3 source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8ConfigUtils.java), the named config selection flow still fetches data from a namespace-scoped cache and filters it. Therefore, do not infer "setting `config.name` means needing only `get` on one ConfigMap."

When enabling event-watching components, you may need to add `watch` for the right resource. Test both initialization and reconnection. If reload or Watcher is not used, do not grant watch permissions merely because a sample manifest includes them.

Separating the configuration Role makes the reason for each permission clear. If you only disable the feature in Spring while leaving the binding in place, the Kubernetes permission remains granted.

## 8. Secrets Are a Different Data Scope from ConfigMaps

Do not add `secrets` to a discovery Role out of habit. Per [Secrets PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html), reading Secrets via API is disabled by default; the `spring.cloud.kubernetes.secrets.enableApi` property defaults to `false` in this branch.

When you need to enable the Secrets API, clearly determine:

- Which Secrets the application genuinely needs.
- Whether the client fetches each Secret by name or lists and filters.
- Whether changes are watched via API or read only at startup.
- Whether mounted Secret files can be used instead.

Crucially, `list` and `watch` on Secrets can return **Secret data**, not just names and metadata. See [RBAC practices on listing Secrets](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#listing-secrets).

If a client needs `list secrets` in a namespace, that permission is not limited to Secrets referenced by the Pod. Label selectors in Spring configuration do not create an authorization fence for the ServiceAccount either.

### Name-Restricted Example and Applicability Conditions

The following Role illustrates API permission to **GET a single named Secret**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-db-getter
  namespace: sck-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["catalog-db"]
    verbs: ["get"]
~~~

This is not a permission set guaranteed to make every Spring Cloud Kubernetes client work. Bind this Role only when the actual read path is compatible with named GETs. A client that lists the entire namespace will still get `403` even if it ultimately uses only `catalog-db`.

Per [Kubernetes resourceNames rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources), if restricting `list/watch` by name, the request must carry a matching `metadata.name` field selector. Having only a label selector or client-side filtering is not enough.

Do not mechanically widen to namespace-wide `list secrets` to fix errors. You can choose a different read path, separate namespaces by trust boundary, or adjust Secret distribution architecture. If broader permissions are required due to the implementation, understand the exact scope of data exposed.

Name restriction does not restrict keys inside a Secret either. When permitted to GET the `catalog-db` object, the client can read all data fields of that object; standard RBAC does not select an individual password key.

## 9. Applications Reading Volumes Do Not Need to Become API Clients

When a ConfigMap or Secret is declared as a volume, kubelet supplies the data to the Pod. An application reading files does not send GET requests for configuration resources using its ServiceAccount token.

A suitable configuration for an application using only DNS and files is a dedicated ServiceAccount without the API-reading bindings in this lesson:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-files
  namespace: sck-lab
automountServiceAccountToken: false
~~~

Snippet to merge into the Pod template:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: catalog-files
      automountServiceAccountToken: false
      containers:
        - name: app
          volumeMounts:
            - name: app-config
              mountPath: /etc/runtime/config
              readOnly: true
            - name: app-secret
              mountPath: /etc/runtime/secrets
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: catalog-api
        - name: app-secret
          secret:
            secretName: catalog-db
~~~

This is the volume configuration section to merge with the existing container and image. The ConfigMap/Secret objects must exist as required by the workload.

The application can use `spring.config.import` to load files or `configtree:` depending on how data is organized. Do not leave unused Kubernetes API features enabled and only disable the token; they will keep trying to call the API and report errors.

Per [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#opt-out-of-api-credential-automounting), `automountServiceAccountToken: false` disables automatic credential mounting. It does not delete existing RoleBindings and does not stop the application from using another credential if one is provided.

Also distinguish:

- An application without API permission to read Secrets can still read **Secrets mounted into it**.
- Someone with permission to create workloads may be able to request mounting sensitive data; that is the deployer's permission, not a permission to grant to the application.
- Token mounts and business Secret volumes are two volumes with different purposes.

Mounted Secret data and volume updates are described in [Kubernetes Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod). Reading a file successfully does not prove Spring has refreshed beans; that is a subsequent configuration processing step.

## 10. Configuration Watcher Permissions and Multi-Namespace Scope

### Watcher Uses a Separate Identity

Configuration Watcher runs outside the application, so it should have its own ServiceAccount, such as `configuration-watcher`. Its HTTP flow typically consists of:

1. Watching ConfigMaps/Secrets per configuration.
2. Finding target Services and instances.
3. Calling the application's refresh endpoint.

[Watcher 3.3 Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html) lists ConfigMap, Secret, Service, Endpoints, and Pod resources for the sample controller. Do not take that entire set and grant it to every business application.

In particular, do not conclude a resource needs no API permission just because it lacks a refresh-trigger label. The watcher component may still list or watch resources before filtering events. To omit Secret permissions, confirm the version and configuration genuinely do not initialize the corresponding Secret access path.

| Process | Example Need | Identity Granted Permissions |
| --- | --- | --- |
| File-reading application | Read mounted ConfigMap/Secret | No API-reading Role needed just for file reads |
| Watcher | Watch configuration and find instances | Watcher's ServiceAccount |
| Release pipeline | Create/modify ConfigMaps or rollouts | Deployment identity |
| Troubleshooter | View logs or exec as needed | Operator identity |

Kubernetes RBAC allowing Watcher to read resources does not automatically grant access to `/actuator/refresh`. Network connectivity and application endpoint authentication must still be configured separately.

### Expand Namespaces Only When Required

If an application in `sck-lab` needs to read services in `shared-services`, you can create an appropriate Role/RoleBinding in `shared-services`, with subject:

~~~yaml
subjects:
  - kind: ServiceAccount
    name: catalog-api
    namespace: sck-lab
~~~

The subject's namespace identifies the identity; the RoleBinding's namespace defines the scope of namespaced resources granted. The two values do not have to match.

Configure the client to look up the right list of namespaces. Multiple RoleBindings for several namespaces do not mean the client is allowed to send a **cluster-wide** list request. An API path without a namespace segment, such as `/api/v1/services`, requires matching permissions at that scope.

Only use a ClusterRoleBinding when an established cluster-wide requirement exists. A client that knows the exact namespace names to query does not automatically need permission to list `namespaces` resources.

## 11. Practice Checking Permissions per Configuration

The commands below use PowerShell and assume you have applied the corresponding manifests in a lab cluster with RBAC.

The person applying RBAC needs appropriate administrative permissions. The user passing `--as` must be allowed to impersonate the target identity; do not grant impersonation permissions to the application just to run this lesson. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

### Step 1: Confirm Pods Use the Right ServiceAccount

For the application Deployment named `catalog-api`:

~~~powershell
kubectl -n sck-lab get deployment catalog-api -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl -n sck-lab get pods -l app=catalog-api -o custom-columns='NAME:.metadata.name,SA:.spec.serviceAccountName'
~~~

The name in the template and on the inspected Pods must match the desired configuration. A changed template where old Pods have not yet been replaced is a situation to catch.

Do not use `kubectl get ...` results from an admin account to conclude the application has permissions. Two identities can receive different authorization results.

### Step 2: Check Endpoints-Only Discovery Configuration

~~~powershell
$targetSa = "system:serviceaccount:sck-lab:catalog-api"

kubectl auth can-i get services -n sck-lab --as=$targetSa
kubectl auth can-i list services -n sck-lab --as=$targetSa
kubectl auth can-i watch services -n sck-lab --as=$targetSa

kubectl auth can-i list endpoints -n sck-lab --as=$targetSa
kubectl auth can-i watch endpoints -n sck-lab --as=$targetSa
kubectl auth can-i list pods -n sck-lab --as=$targetSa

kubectl auth can-i list configmaps -n sck-lab --as=$targetSa
kubectl auth can-i get secrets/catalog-db -n sck-lab --as=$targetSa
kubectl auth can-i list secrets -n sck-lab --as=$targetSa

kubectl auth can-i patch services -n sck-lab --as=$targetSa
kubectl auth can-i delete pods -n sck-lab --as=$targetSa
kubectl auth can-i get pods --subresource=log -n sck-lab --as=$targetSa
kubectl auth can-i get nodes --as=$targetSa
~~~

Expected results for the baseline configuration, when no other broad bindings exist:

| Check | Expected Result |
| --- | --- |
| Read Service, Endpoints, Pod per discovery Role | `yes` |
| Read ConfigMap via API | `no` |
| GET Secret `catalog-db` or LIST Secrets | `no` |
| Modify Service, delete Pod, read Pod logs, read Nodes | `no` |

The `no` results here confirm the intended boundary, not errors to fix.

If using the EndpointSlice Role variant, check additionally:

~~~powershell
kubectl auth can-i list endpointslices.discovery.k8s.io -n sck-lab --as=$targetSa
kubectl auth can-i watch endpointslices.discovery.k8s.io -n sck-lab --as=$targetSa
~~~

The `get` verb does not prove `list` or `watch` succeeds. Similarly, valid permissions in `sck-lab` do not prove permissions in another namespace.

### Step 3: Check After Adding the ConfigMap Role

~~~powershell
kubectl auth can-i get configmaps/catalog-api -n sck-lab --as=$targetSa
kubectl auth can-i list configmaps -n sck-lab --as=$targetSa
kubectl auth can-i watch configmaps -n sck-lab --as=$targetSa
kubectl auth can-i list secrets -n sck-lab --as=$targetSa
~~~

With the illustrated startup `get/list` Role, the first two checks switch to `yes`; the last two remain `no`. If the actual feature requires `watch`, redesign the permissions accordingly instead of ignoring errors.

`can-i` evaluates permissions for the requested action; it does not confirm the resource exists or that data loaded properly into Spring. This check also does not test DNS, TLS, or network connectivity from the Pod.

If the system has group-based bindings, also test the groups the ServiceAccount actually belongs to using administrator-permitted impersonation. Impersonating only the username does not always simulate all attributes of the real identity.

### Step 4: Test Read Requests and Spring Behavior

You can test actual API requests with the exact identity:

~~~powershell
kubectl -n sck-lab get services --as=$targetSa
kubectl -n sck-lab get endpoints --as=$targetSa
kubectl -n sck-lab get pods --as=$targetSa
~~~

With the EndpointSlice configuration, replace the Endpoints read command with:

~~~powershell
kubectl -n sck-lab get endpointslices.discovery.k8s.io --as=$targetSa
~~~

Then verify DiscoveryClient inside the application. A simple observation controller placed in a package scanned by Spring Boot:

~~~java
package example.catalog;

import java.util.List;
import java.util.Map;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/discovery")
public class DiscoveryProbeController {

    private final DiscoveryClient discoveryClient;

    public DiscoveryProbeController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/services")
    public List<String> services() {
        return discoveryClient.getServices();
    }

    @GetMapping("/instances/{serviceId}")
    public List<Map<String, Object>> instances(
            @PathVariable("serviceId") String serviceId) {
        return discoveryClient.getInstances(serviceId).stream()
                .map(instance -> Map.<String, Object>of(
                        "host", instance.getHost(),
                        "port", instance.getPort()))
                .toList();
    }
}
~~~

Example for Java 17+ applications configured with DiscoveryClient using an appropriate starter. The observation endpoint should only be exposed within the lab or internally.

With an `inventory` Service having ready backends in an allowed namespace, call:

~~~text
GET /demo/discovery/services
GET /demo/discovery/instances/inventory
~~~

Expect the application to see the corresponding service and instances. If the list is empty, do not jump to concluding RBAC is missing: check the Service, selector, ready endpoints, and discovery filters.

When watching is enabled, additionally verify whether a valid backend change is reflected after convergence time. Successful read permissions at startup do not prove watch or reconnection works.

## 12. Read 403 Errors by Denied Request

Abbreviated message example:

~~~text
User "system:serviceaccount:sck-lab:catalog-api"
cannot list resource "endpointslices"
in API group "discovery.k8s.io"
in the namespace "sck-lab"
~~~

Break the error into attributes:

| Component | Value in Example | Verification Question |
| --- | --- | --- |
| Identity | `system:serviceaccount:sck-lab:catalog-api` | Is it the expected ServiceAccount? |
| Verb | `list` | Does the Role grant the right verb? |
| Resource | `endpointslices` | Was it confused with `endpoints`? |
| API group | `discovery.k8s.io` | Was the rule mistakenly placed in the core group? |
| Namespace | `sck-lab` | Is the RoleBinding in the right scope? |

The remediation workflow should stick to the concrete request:

1. Confirm whether the error comes from the Kubernetes API or from an application endpoint.
2. Identify which feature sent the request and why that data is needed.
3. Cross-check the identity and bindings.
4. Verify the exact verb, resource, group, and namespace using `can-i`.
5. Add the needed permission or disable the unused access path.
6. Re-run the request and also verify undesired permission boundaries.

Do not turn a `list endpointslices` error into a reason to add `resources: ["*"]` or grant `cluster-admin`.

### Distinguish Several Similar Symptoms

| Symptom | Initial Investigation Direction |
| --- | --- |
| Kubernetes API returns `401` | Credentials, token, audience, or authentication |
| Kubernetes API returns `403` | Identity was authenticated and the action was denied by authorization; read the specific message |
| No token due to disabled automount while API client is still enabled | How credentials are provided and whether the API is actually needed |
| Timeout or TLS error | Connectivity to API, CA, proxy, and NetworkPolicy |
| API reads succeed yet no instances appear | Service selector, ready endpoints, namespace, and filters |
| Config file changed yet beans remain stale | Refresh mechanism and bean lifecycle |
| `/actuator/refresh` returns `403` | Application endpoint security mechanism, not Kubernetes RBAC by default |

`403` does not mean opening up more permissions before verifying identity. For example, a Pod accidentally using the `default` ServiceAccount must have its identity configuration fixed, rather than granting permissions to `default` to mask the error.

## 13. Keep Policies Close to Actual Needs

An appropriate permission set should explain every resource group:

| Permission Present | Valid Justification Required |
| --- | --- |
| `services` | Which component reads Service definitions and metadata |
| `endpoints` or `endpointslices` | Which API the implementation uses to fetch backends |
| `pods` | Specific discovery, metadata, or health requirement |
| `configmaps` | Loading or watching configuration via API |
| `secrets` | Sensitive data need and accepted scope |
| `watch` | Event-watching component and reconnection flow |
| Permissions outside app namespace | Target namespace and why access is required |

Do not treat the presence of a dependency as a reason to grant all permissions of the module. A dependency may activate unused features; in that case, adjust the features or dependencies before expanding policy.

When upgrading Spring Cloud Kubernetes versions, switching from Fabric8 to Kubernetes Java Client, migrating from Endpoints to EndpointSlice, or adding Watcher, re-audit the actual request set. A Role that once sufficed may lack a new API; an old Role may also retain permissions no longer needed.

If reducing permissions in a test environment, check startup, config loading, backend updates, and reconnection. A pre-populated cache can make a flow look healthy while permissions to reload have already been removed.

RBAC, NetworkPolicy, and application authentication address different access paths. Design them at their proper enforcement points: the Kubernetes API, network connections, and business/management endpoints.

## 14. Reinforcement Scenario

**Scenario:** `catalog-api` calls `inventory` via DiscoveryClient using EndpointSlice, loads a ConfigMap via API at startup, and receives its database password from a mounted Secret. The application does not use event-driven reload.

An approach to verify with the deployed implementation:

- Discovery permissions on `services`, `pods`, and `endpointslices`, in the right API group and namespace.
- ConfigMap loading permissions matching the startup read path; do not add `watch` for configuration by default.
- Do not grant API Secret read permissions just because the password comes from a mounted Secret.
- Do not grant write permissions on Service/EndpointSlice, Pod deletion, or exec.
- Have tokens/credentials to execute the discovery and ConfigMap API portions; do not apply the token-disabling pattern meant for file-only applications.
- Verify the actual ServiceAccount, instance lookup behavior, and expected denied checks.

If a separate Watcher is added later, evaluate and grant permissions to the Watcher's ServiceAccount. Do not automatically merge all controller permissions into the application.

You complete this lab when you can prove the required discovery/configuration flow works, identify the corresponding resources and verbs, and confirm out-of-scope permissions remain ungranted. A broad Role that makes application errors disappear is not enough to prove an appropriate RBAC design.
