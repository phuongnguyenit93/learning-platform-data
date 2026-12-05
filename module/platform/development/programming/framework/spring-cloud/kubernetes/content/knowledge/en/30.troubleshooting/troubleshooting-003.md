# Expected Namespace or Resource Name Not Found

## 1. Objective and Scenario

In the **Troubleshooting** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through handling situations where an application cannot find a namespace, ConfigMap, Secret, or Service that the operator expects to already exist.

After this lesson, you can:

- Determine what resource type, name, and namespace the application is actually looking for.
- Distinguish wrong query scope from missing permissions, DNS failures, and missing endpoints.
- Check namespace resolution rules, configuration source names, and service IDs.
- Fix configuration on the right component: the application, DiscoveryServer, or Configuration Watcher.
- Verify the result using the failing component's actual identity and access path.

Running example:

| Component | Actual location/name |
| --- | --- |
| Application Deployment | `apps-lab/orders-api` |
| `spring.application.name` | `orders-api` |
| Application Service | `apps-lab/orders-service` |
| Dependent Service | `apps-lab/inventory` |
| ConfigMap needed by app | `config-lab/orders-settings` |
| Configuration Watcher if used | Running in `ops-lab` |

The application, Deployment, Service, and ConfigMap names in the example are intentionally different. Each name has its own role; do not assume they automatically map to one another.

The commands below are for the prepared lab environment. The documentation references the Spring Cloud Kubernetes 5.1 branch; for projects on another branch, check the exact dependencies, client type, and configuration loading mechanism before applying property names.

## 2. Turn "Not Found" into a Concrete Question

### 2.1. Record the Full Search Address

Instead of writing "cannot find orders", write:

~~~text
Requesting component: ConfigMap PropertySource of orders-api
Kubernetes target: cluster lab-a
API group/resource: core/configmaps
Queried namespace: apps-lab
Searched name: orders-api
Identity: system:serviceaccount:apps-lab:orders-api
Result: expected source could not be selected

Object the operator intended to use:
cluster lab-a / config-lab / ConfigMap / orders-settings
~~~

The two addresses above differ in both namespace and name. Creating an extra ConfigMap named `orders-api` in `apps-lab` might make the error disappear temporarily, but may not align with the original design.

For an API request, identify at minimum:

~~~text
cluster + API group/resource + namespace + name/selector + verb + identity
~~~

For a discovery call, add the service ID, discovery namespace scope, Service filters, and sync state. For DNS, record the actual hostname passed to the resolver and the calling Pod's namespace.

### 2.2. Classify the Result Before Changing Configuration

| Symptom | Cannot conclude yet | First investigation direction |
| --- | --- | --- |
| Cannot resolve namespace at startup | `default` namespace is the right choice | Namespace resolution source and early configuration |
| API returns `404 NotFound` | The object does not exist anywhere in the cluster | Right cluster, resource kind, namespace, and name? |
| API returns `403 Forbidden` | The namespace or resource does not exist | Identity, verb, and permission scope |
| API returns `401 Unauthorized` | Wrong ConfigMap name | Were credentials sent and accepted? |
| LIST succeeds but is empty | Resource does not exist anywhere | Namespace, label/field selectors, and data in that scope |
| Discovery returns zero instances | Service does not exist | Service name, endpoints, readiness, filters, and sync |
| DNS returns NXDOMAIN/unresolved | ServiceAccount lacks GET Service permission | Hostname, DNS search path, and DNS system |
| Timeout or TLS error | Wrong namespace name | Network path, API endpoint, CA, and matching credentials |

Read the root error and the component returning the response. An HTTP 404 from an Ingress or the application is not proof that the Kubernetes API returned NotFound.

Do not turn every exception into an empty list and diagnose it as "no Service exists". Doing so erases the difference between permission errors, connection errors, and valid query results.

## 3. Check Cluster, Namespace, and Observer Identity

### 3.1. Kubectl and the Application May Be Looking at Two Different Places

~~~powershell
kubectl config current-context
kubectl config view --minify -o jsonpath='{.contexts[0].context.namespace}'
~~~

An empty namespace in the kubectl context usually causes kubectl to use the default namespace for namespaced requests without `-n`. That does not determine which namespace Spring Cloud Kubernetes chose inside the Pod.

In investigation steps, specify the namespace explicitly:

~~~powershell
kubectl -n apps-lab get deployment orders-api
kubectl -n apps-lab get service inventory -o name
kubectl -n config-lab get configmap orders-settings -o name
~~~

If another context must be selected, use the verified context for the right environment. Do not modify resources just because output from one context does not match expectations.

Namespaces partition the naming scope of many resources. ConfigMaps with the same name can exist in multiple namespaces and are distinct objects. See [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### 3.2. The Pod's Namespace Is Not Every Feature's Default Namespace

Select one Pod belonging to the exact Deployment:

~~~powershell
kubectl -n apps-lab get pods -l app=orders-api -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName
~~~

Labels only help with initial lookup; check owner references if multiple workloads might share a label.

There are at least four scopes to keep separate:

- The namespace where the application Pod runs.
- The namespace where ConfigMap/Secret sources live.
- The namespace(s) discovery is configured to search.
- The namespace(s) Watcher is configured to monitor.

In the example, the Pod runs in `apps-lab` while the ConfigMap lives in `config-lab`. There is no conflict if the API path and RBAC allow it. However, mounting a ConfigMap/Secret via standard volume references must point to a source in the Pod's namespace; do not invent a namespace field on a volume source to mount across namespaces.

### 3.3. When Checking the Namespace Object

An operator with appropriate permissions can check:

~~~powershell
kubectl get namespace apps-lab
kubectl get namespace config-lab
~~~

If the command gets Forbidden, there is still no evidence the namespace does not exist. Ask an admin channel with sufficient rights to verify the object in the right cluster.

An application reading a ConfigMap in one namespace does not inherently need permission to list all Namespace objects. Do not grant `list namespaces` or cluster-wide read rights just to fix a namespace-selection mistake.

Nor should you use `kubectl get all` as proof that every resource type was checked; query `configmaps`, `secrets`, `services`, or the relevant resource directly.

## 4. Where Does Spring Cloud Kubernetes Resolve the Namespace From?

### 4.1. Prefer Source-Specific Configuration When the Design Requires It

For ConfigMaps/Secrets, the namespace can be specified in the source configuration. When no specific namespace is set, the documentation describes a lookup chain consisting of:

1. `spring.cloud.kubernetes.client.namespace`.
2. The file configured by `spring.cloud.kubernetes.client.serviceAccountNamespacePath`.
3. The standard file `/var/run/secrets/kubernetes.io/serviceaccount/namespace`.
4. The underlying client's namespace lookup mechanism if supported by the client.

Failure to determine a namespace can throw an exception; do not assume Spring Cloud Kubernetes always falls back to `default`. See [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

For a specific project, record both feature-level and per-source configuration. An old `sources[].namespace` entry can still redirect reads even after the operator updated the client's default namespace.

### 4.2. Check the Effective Value, Not Only Files in the Repository

Sources that can make the effective value differ from what was intended:

| Source | Example mismatch |
| --- | --- |
| Container env | Still has `SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE=old-lab` |
| System properties/command line | Overrides configuration packaged inside the image |
| Profile | A profile file selects a different namespace |
| `sources` list | One entry still specifies the old namespace |
| Underlying client | Kubeconfig or Fabric8-specific mechanism |
| Rendered template | Pipeline injects a prefix or different environment value |
| Old Pod | Not yet replaced after editing env/template |

Spring Boot defines precedence rules among configuration sources. Cross-check the value actually loaded and at the right phase, rather than looking at just one YAML file. See [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Do not treat the following variables as equivalent:

- `POD_NAMESPACE` is just an arbitrary variable name you define; it does not automatically configure every client.
- `KUBERNETES_NAMESPACE` may be supported by an underlying client, but it is not a universal convention across all implementations.
- `SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE` maps to the corresponding Spring property.
- `KUBERNETES_SERVICE_HOST` indicates the API target via environment variables, not the application namespace.

### 4.3. Provide the Pod Namespace via Downward API

If the goal is to use the Pod's namespace as the client namespace, you can supply it directly:

~~~yaml
env:
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
~~~

This snippet attaches to an existing container. Downward API supplies the namespace metadata without requiring the application to call the API to list namespaces. See [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

This configuration does not grant credentials or RBAC. When token automounting is disabled, the standard namespace file might not be provided at the default path; supplying the namespace via env only solves scope selection, not API client authentication.

### 4.4. Avoid Startup Dependency Cycles

Do not place the sole locator needed to find a ConfigMap inside that very ConfigMap that cannot be found yet.

For example, putting the namespace setting only inside `orders-settings` when the application must know the namespace beforehand to load that source. Without an earlier source, the design creates a dependency cycle.

Place required locator settings in a source available before the read: packaged config, env, startup arguments, or a defined client mechanism. When errors happen during the import/bootstrap phase, an endpoint that only exists after the application starts cannot prove what the import step selected; examine logs and configuration from that exact phase.

## 5. Check ConfigMap, Secret, and Secondary Source Names

### 5.1. Distinguish Resource Name from Data Key

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  namespace: config-lab
data:
  application.yaml: |-
    orders:
      display:
        revision: "display-v1"
~~~

In this example:

| Value | Meaning |
| --- | --- |
| `orders-settings` | `metadata.name` of the ConfigMap |
| `config-lab` | Namespace of the ConfigMap |
| `application.yaml` | Key inside `data`, holding the configuration document |
| `orders.display.revision` | Spring property after the content is parsed |

`kubectl get configmap application.yaml` looks for a different resource, not a key inside `orders-settings`.

Likewise, the Secret name and a key `password` inside that Secret are two separate things. Having a Secret with the right name that is missing the referenced key is a different error from the Secret not existing.

### 5.2. Default Rules May Look Up a Different Name Than You Expect

The ConfigMap PropertySource documentation describes source naming based on `spring.cloud.kubernetes.config.name`, the application name, or `application` depending on configuration. `sources` lets you specify multiple sources and namespaces. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

In this lesson's example, if no source is specified and the application name is `orders-api`, you should not expect the library to infer ConfigMap `orders-settings` in another namespace.

Explicit locator configuration for the Config Data API path, with a compatible starter already present:

~~~yaml
spring:
  application:
    name: orders-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        include-profile-specific-sources: false
        sources:
          - name: orders-settings
            namespace: config-lab
      secrets:
        enabled: false
~~~

This snippet loads only ConfigMaps for troubleshooting purposes and does not enable reading Secrets unnecessarily. `kubernetes:` requires the proper dependency and import mechanism for your version; adding the string alone does not install a Kubernetes client. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Place the locator configuration above in an early source as in section 4.4. If additional sources are configured in env or profiles, check the entire effective bound list.

### 5.3. Profiles Can Generate Secondary Source Names

With a named source and the `dev` profile, configuration may also look up secondary sources such as `orders-settings-dev`. A message about a missing secondary source is not enough to prove the base ConfigMap does not exist.

Determine:

- The exact name being looked up.
- Which profiles are actually active.
- Which sources are mandatory under the startup contract.
- Whether the error halts startup or merely reflects a secondary source lookup.
- Whether `include-profile-specific-sources` fits the version/source-selection design.

The example above disables profile-specific sources to reduce variables in the lab. Do not disable this mechanism in systems that rely on profile sources by design just to quiet logs.

`fail-fast: false`, optional imports, or retries do not fix a wrong name or namespace. An application starting up with defaults also does not prove it loaded the intended source.

### 5.4. Rendered Names and Names Written in Code May Differ

Packaging tools can add prefixes, suffixes, or hash-appended names, such as:

~~~text
Intended in application config: orders-settings
Object after rendering: lab-orders-settings-7m4d2
~~~

Inspect the rendered manifests and actual references. Do not strip hashes or create duplicate short-named resources before understanding the release pipeline.

References inside PodSpec may be transformed by tooling, while a string name embedded in application config might not be transformed along with them. Check both places.

If permitted to search in expected namespaces, fetch only necessary metadata:

~~~powershell
kubectl -n config-lab get configmaps -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,UID:.metadata.uid
~~~

The returned list depends on the caller's permissions and scope. For Secrets, read/list permissions can grant access to secret contents even if output formatting only displays metadata; never grant these permissions merely for convenience when looking up names. Secrets PropertySource must also have its mount/API path and enabled state evaluated separately. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

## 6. Verify Permissions Using the Application's Exact Identity

### 6.1. "My Kubectl Can Read It" Is Not Enough

An operator might be able to read `config-lab/orders-settings` while the application using ServiceAccount `apps-lab/orders-api` is denied.

With an operator account permitted to impersonate the identity and its corresponding groups:

~~~powershell
$appIdentity = @(
  '--as=system:serviceaccount:apps-lab:orders-api'
  '--as-group=system:serviceaccounts'
  '--as-group=system:serviceaccounts:apps-lab'
  '--as-group=system:authenticated'
)

kubectl auth can-i get configmaps/orders-settings -n config-lab @appIdentity
kubectl auth can-i list configmaps -n config-lab @appIdentity
kubectl auth can-i watch configmaps -n config-lab @appIdentity
kubectl -n config-lab get configmap orders-settings -o name @appIdentity
~~~

`can-i` checks whether an operation is permitted, not whether the resource exists. The final GET checks one specific read request; it still does not prove a client using LIST/WATCH has sufficient permissions for its lifecycle. See [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

If impersonation is denied, that is an error on the verification channel, not a verdict on the target application's permissions. Do not grant impersonate permissions to the runtime just to run these commands.

Results represent only the chosen identity. If the Kubernetes client uses different credentials via kubeconfig, env, or custom configuration, identify the real identity from configuration and appropriate audit channels.

### 6.2. GET, LIST, and WATCH Can Differ

A Role allowing GET on `orders-settings` does not automatically allow LIST on all ConfigMaps in the namespace. A batch-reading client or informer can issue different requests from a manual GET command.

When using `resourceNames`, LIST/WATCH requires requests compatible with the name restriction and matching field selector. Application-side label filtering does not create label-based read permission at the API server. See [RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

If GET works but the application still fails:

1. Read the actual verb and resource in the error.
2. Check which read mode the client uses.
3. Check permissions for initial load, watching, and resyncing.
4. Pick a read mechanism or Role matching the contract, rather than adding cluster-wide permissions.

### 6.3. Cross-Namespace RoleBindings Must Live in the Right Place

Suppose Role `orders-config-reader` already exists in `config-lab` with the resources/verbs matching the verified read path. The binding for the application's ServiceAccount must reside in the source namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-config-reader
  namespace: config-lab
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: apps-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
~~~

The two namespace fields mean different things:

- `metadata.namespace: config-lab`: where the Role and authorized resources reside.
- `subjects[].namespace: apps-lab`: where the ServiceAccount is defined.

Placing the binding in `apps-lab` does not grant permission to read ConfigMaps in `config-lab`. Nor should you create a duplicate-named ServiceAccount in `config-lab` if the real subject remains the Pod's ServiceAccount in `apps-lab`.

Do not change the application's global namespace to "follow the RoleBinding" if the design only needs one source from another namespace. Fix the source scope and the subject's permissions properly.

## 7. When DiscoveryClient or LoadBalancer Cannot Find a Service

### 7.1. Service ID Is Usually the Service Name, Not the Deployment Name

In the example:

~~~text
Deployment: inventory-api
spring.application.name: inventory-api
Service metadata.name: inventory
~~~

With Service-name-based discovery, calling `getInstances("inventory-api")` does not automatically map to `inventory`. Likewise, controller-generated Pod names with suffixes are not the default service ID.

Spring Cloud Kubernetes returns service names from `Service.metadata.name`; `spring.application.name` does not rename Kubernetes registrations. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Inspect the object first:

~~~powershell
kubectl -n apps-lab get service inventory -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,TYPE:.spec.type
kubectl -n apps-lab get service inventory -o jsonpath='{.spec.selector}'
~~~

If the application uses a client with LoadBalancer, check the service ID/hostname the target-selection layer actually receives. Do not look only at a variable name in code or a URL shown on one config page.

### 7.2. Discovery Has Its Own Namespace Scope

Targeted configuration when only the `apps-lab` catalog is needed:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - apps-lab
~~~

Check whether env/profiles have overriding values. Discovery's namespace list is distinct from `config.sources[].namespace`.

In particular, do not change `spring.cloud.kubernetes.client.namespace` from `apps-lab` to `config-lab` just to find a ConfigMap and accidentally send a default-namespace discovery feature looking in the wrong place. Prefer configuring the right level when only one feature needs a different namespace.

With HTTP DiscoveryClient, the component querying Kubernetes may be DiscoveryServer. You must fix the scope on that server, not just on the HTTP-calling application. Setting namespaces on the wrong process does not alter the requests the server sends.

### 7.3. The Service Exists but Has No Usable Instances

When GET Service succeeds, shift the investigation branch:

~~~powershell
kubectl -n apps-lab get endpointslices -l kubernetes.io/service-name=inventory -o wide
kubectl -n apps-lab get pods -l app=inventory -o wide
~~~

The `app=inventory` label in the Pod command is only an example; replace it with the Service's actual selector.

Check:

- Does the Service selector match Pod labels?
- Are the target Pods Ready per design?
- Do EndpointSlices contain appropriate addresses and conditions?
- Are the Service port, targetPort, and port-selection rules right?
- Does the client use Endpoints or EndpointSlices, and does it have permissions for the right resource?
- Has the client completed syncing, or is there a background error?

A Service and its endpoints are two different layers. Kubernetes provides guidance for investigating selectors, endpoints, and traffic paths at [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

Do not enable discovering unready addresses just to mask readiness failures for business traffic. If that capability is needed for monitoring, evaluate it as a separate goal.

### 7.4. Filters Can Exclude a Rightly Named Service

For discovery, distinguish:

| Configuration | Target evaluated |
| --- | --- |
| `discovery.namespaces` | Namespace of resources in the catalog |
| `discovery.service-labels` | Labels on the Service object itself |
| `discovery.filter` | Filter expression supported by the implementation |
| Service `spec.selector` | Labels of Pods selected by the Service |
| Readiness rules | Endpoint addresses used for the corresponding target |

A Service having selector `app=inventory` does not mean the Service itself carries metadata label `app=inventory`. If discovery filters by that metadata label while the Service lacks it, the Service can be excluded even though it selects the right Pods.

If multi-namespace lookup is enabled, identically named Services can make interpreting the catalog harder. Do not look at one single name in `getServices()` and conclude it came from the right namespace; check instance metadata and actual search scope.

Empty caches, sync failures, or swallowed exceptions in a wrapper layer can also produce a "no instances" symptom. Record the root exception and sync state instead of increasing retries for the same wrong service ID.

### 7.5. Separate DNS Errors from Discovery Errors

From a Pod in `ops-lab`, the short hostname `inventory` is normally searched in the calling Pod's namespace. It does not automatically resolve to the `inventory` Service in `apps-lab`.

To call across namespaces via DNS, use a namespace-qualified name or appropriate FQDN, such as:

~~~text
inventory.apps-lab.svc.cluster.local
~~~

`cluster.local` is an illustrative cluster domain; verify your environment's actual domain. See [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

If a plain HTTP client calls DNS, that uses the DNS system's resolution path. If `@LoadBalanced` or a LoadBalancer filter is used, the hostname may be interpreted as a discovery service ID. Do not replace a service ID with an FQDN and assume every implementation handles it like a DNS resolver.

Spring Cloud Kubernetes LoadBalancer offers POD/SERVICE modes with corresponding target-lookup paths; SERVICE mode does not automatically mean a pure DNS HTTP client without API calls. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Being able to GET a Service from the API does not prove DNS works for the calling Pod. DNS resolving also does not prove the target endpoint is serving on the expected port.

## 8. Configuration Watcher: Two Scopes and One Name Mapping

In the example, Watcher is in `ops-lab`, the ConfigMap is in `config-lab`, and the application Service is in `apps-lab`. Check each separately:

~~~text
Where does Watcher watch sources?
  -> config-lab / ConfigMap / orders-settings

Where does Watcher look for applications to refresh?
  -> apps-lab / Service / orders-service

Where is the application told to read sources from?
  -> config-lab / ConfigMap / orders-settings
~~~

### 8.1. Watch Scope Is Not Discovery Scope

Illustrative env configuration on the **Watcher** Deployment:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
    value: "config-lab"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
    value: "apps-lab"
~~~

These are two entries added to an existing Watcher configuration; compatible dependencies/image, RBAC, filters, and notification mechanism for your version are required.

If Watcher only watches its own namespace, modifying the ConfigMap in `config-lab` may not trigger a notification. If it sees the event while discovery only searches `config-lab`, it still cannot find the application in `apps-lab`.

### 8.2. Source Name Is Not Necessarily the Target Application Name

According to the documented routing mechanism, when the source name and the discovery application name differ, the target application can be specified via an appropriate annotation. For example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  namespace: config-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-service"
data:
  application.yaml: |-
    orders:
      display:
        revision: "display-v1"
~~~

Here `orders-service` is the example's target name in discovery, not inferred from Deployment `orders-api`. Verify target-selection rules and supported labels/annotations for your exact version. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

A properly named annotation does not grant permissions or guarantee the HTTP endpoint is reachable. If label-based target selection coexists, check actual precedence rules rather than inspecting only one annotation.

### 8.3. Verify Each Subject

Watcher needs permissions on **Watcher**'s ServiceAccount to watch ConfigMaps and read the target catalog. The application needs its own permissions/mounts to reload configuration. Two subjects do not share permissions simply by participating in the same refresh flow.

If logs shift from "target not found" to HTTP 401, 403, 404, or timeout on the management endpoint, source/target lookup may have already succeeded. Move to the corresponding authentication, path, port, or network branch; do not keep changing namespaces at random.

Finally, still verify the effective configuration on each replica. "Found the Service" or "sent refresh" does not prove every bean applied the intended source.

## 9. Investigation Decision Tree

~~~mermaid
flowchart TD
    A["Not found message"]
    A --> B{"Identified exact component, target, and identity?"}
    B -->|"No"| C["Record cluster, resource, namespace, name/selector, verb"]
    B -->|"Yes"| D{"What is the underlying result?"}
    D -->|"401 or TLS/timeout"| E["Check credentials, CA, API target, and network"]
    D -->|"403"| F["Check permissions for exact subject and operation"]
    D -->|"404 or empty LIST"| G["Compare name/namespace/selector with rendered sources and API"]
    D -->|"Discovery has no instances"| H["Check Service ID, scope, filters, endpoints, and readiness"]
    D -->|"DNS fails to resolve"| I["Check hostname, caller namespace, and DNS"]
    G --> J{"Right object exists and is readable?"}
    J -->|"No"| K["Fix deployment source or reference per design"]
    J -->|"Yes"| L["Check import, profiles, client, and effective values"]
    H --> M["Compare application data with API at the same timestamp"]
    L --> N["Verify behavior and replicas after fix"]
    M --> N
    K --> N
~~~

The decision tree guides investigation rather than replacing reading detailed errors. If a proxy or wrapper transformed an error, trace back to the component producing the underlying result.

### 9.1. A Minimal Investigation Pass

| Step | Evidence to gather | Allowed conclusion |
| --- | --- | --- |
| 1 | Context/API target and Pod namespace | Which environment is being observed |
| 2 | Expected object kind, name, namespace | Intended resource address |
| 3 | Component's effective locator configuration | Where it is actually looking |
| 4 | Request and error under actual identity | Wrong scope, missing permissions, or connection error |
| 5 | Appropriate GET/LIST result | Present/absent in the checked scope |
| 6 | Filters, endpoints, readiness if using discovery | Why no usable instance is available |
| 7 | Behavior after applying the fix | Whether the intended access path works |

Do not skip step 3: most confusion in the example stems from the operator inspecting the right resource while the application queries a different one.

### 9.2. When the Resource Truly Does Not Exist Yet

After confirming the right cluster, kind, namespace, name, and permissions, you may find the deployment source never created the needed object.

At this point check:

- Does the rendered manifest include that object?
- Has the deployment step creating the namespace/source completed?
- Did the release tool rename or conditionally omit the source?
- Was the resource replaced or pruned by another controller/process?
- Did the application start before a mandatory source, or is it holding a stale reference?

Create the resource from managed sources with approved content. Never create an empty Secret or copy data from another environment just to silence a NotFound error.

## 10. Hands-On Exercise: Finding the Right Source and Service

### 10.1. Prepare the Lab

Prepare through the lab deployment process:

- Namespaces `apps-lab`, `config-lab`; add `ops-lab` if testing Watcher.
- Application `orders-api` using a version-compatible starter with a way to observe non-sensitive configuration.
- ConfigMap `config-lab/orders-settings` as shown in the example.
- Service `apps-lab/inventory` with a target workload and valid endpoints.
- Application ServiceAccount with permission to read the exact needed source/catalog.
- A safe marker, such as `orders.display.revision=display-v1`, to confirm the source is actually loaded.

This is a hands-on guide; the article does not automatically deploy or run tests against your cluster.

### 10.2. Reproduce Each Scenario Independently

| Scenario | How to create in the lab | Symptom to distinguish |
| --- | --- | --- |
| Namespace unresolved | Remove namespace sources used by the test configuration | Namespace resolution error, distinct from non-existent object |
| Wrong source namespace | Configure lookup for ConfigMap in `apps-lab` | Does not query the right address `config-lab/orders-settings` |
| Wrong source name | Look up `orders-api` instead of `orders-settings` | Application name does not automatically map to ConfigMap name |
| Profile secondary source absent | Enable a profile and matching secondary-source lookup | Distinguish secondary source from mandatory source |
| Missing permissions | Remove one required grant in a controlled lab | Forbidden/missing permission; do not conclude the source vanished |
| Wrong service ID | Query discovery for Deployment name instead of `inventory` | API has the Service, but caller queries another name |
| Service filtered out | Filter by a label the Service lacks | Distinct from Service selector choosing Pods |
| No ready endpoints | Target unready or wrong selector in the lab | Service exists, but has no usable instances |
| Watcher wrong scope | Watch only Watcher's own namespace | Misses events from out-of-scope sources |
| Watcher wrong target name | Use ConfigMap name as service ID when the two differ | Sees event, but cannot find the right application |

For each scenario, hold other factors constant and collect evidence before fixing. If introducing multiple faults at once, record the resolution order because a later error may surface only after an earlier one is resolved.

Removing a namespace source in a lab using standard credentials/files may still leave a valid fallback. To test the "namespace unresolved" branch, understand and control all fallbacks of the test client; do not assume removing one env variable suffices.

### 10.3. Fix at the Right Level and Verify

For the main lesson case:

1. Keep the client default namespace aligned with the Pod/catalog as needed.
2. Specify `config.sources[].name=orders-settings` and namespace `config-lab`.
3. Verify the application ServiceAccount's permissions for the actual read request.
4. Use service ID `inventory` and restrict discovery to `apps-lab`.
5. If using Watcher, set source scope `config-lab`, discovery scope `apps-lab`, and target mapping `orders-service`.
6. Apply changes according to the mechanism supported by the application and version in use.
7. Check the configuration marker, instance catalog, and business requests across relevant replicas.

Changing namespace/name can involve re-initializing configuration sources or informers. Do not assume POST refresh reconfigures every client and watch automatically; use a controlled rollout/restart when the deployment contract requires it.

After fixing, re-verify unauthorized paths as well. Finding the right source should not come with accidentally opening read access to all namespaces or all Secrets.

## 11. Quick Fixes That Mask the Root Cause

| Hasty fix | Risk/limitation | Better alternative |
| --- | --- | --- |
| Enable `all-namespaces` | Broad reads; may encounter duplicate Service names | Pin required namespaces and grant matching permissions |
| Grant `cluster-admin` | Hides permission bugs behind an overly broad grant | Verify subject, resource, and verb |
| Create duplicate-named source in `default` | Application may read unintended config | Point references to the designed source |
| Change `spring.application.name` to fix everything | Affects multiple features, still does not change Service metadata | Specify source name/service ID at the right level |
| Copy Secrets across environments | Can use wrong credentials or expose secrets | Provision proper sources via security process |
| Increase retries | Repeats the same wrong request | Fix target, name, or scope first |
| Disable fail-fast/mark optional | May run with unintended defaults | Classify mandatory sources and verify effective config |
| Enable unready addresses | May send traffic to Pods not ready to serve | Fix readiness/selectors or use a separate monitoring target |
| Continuous restarts | Does not fix wrong names; erases initial traces | Record error and search address before changing |

Only create or rename namespaces/resources as a managed design change. Namespaces, resource names, and RBAC are part of the deployment contract, not random variables to tweak until logs turn silent.

## 12. Evidence Required to Close the Incident

The closing record should state:

~~~text
Failing component:
Client version and type:
Cluster/API endpoint:
Pod name/UID and ServiceAccount:
Resource kind and API group:
Namespace/name or selector before fix:
Intended source/target address per design:
Original result and failing operation:
Confirmed root cause:
Applied change:
Evidence of reading/finding under the right identity:
Evidence of effective config/instances/actual behavior:
Checked replicas and scope:
Remaining limitations or follow-up steps:
~~~

Do not include tokens, Secret contents, or full environment dumps in this record.

Only declare the incident resolved when the failing component finds the right object in the right scope, executes the permitted operation, and the related functionality behaves as designed. One successful kubectl command under another account or the disappearance of warning logs is not enough to replace that evidence.
