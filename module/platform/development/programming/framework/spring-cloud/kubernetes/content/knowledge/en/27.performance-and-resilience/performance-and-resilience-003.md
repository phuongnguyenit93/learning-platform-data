# Restricting Namespaces and Labels to Reduce Watched Resources

## Objectives and Scope

In the **Performance and Resilience** chapter of the **SPRING_CLOUD_KUBERNETES** module, restricting namespaces and labels is how you control how much data a Spring application receives from Kubernetes. This decision directly affects DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, and RBAC permissions.

After this lesson, you can:

- Identify the required resource set for each integration feature.
- Configure discovery by namespace and Service labels.
- Distinguish filtering at the Kubernetes API from filtering after data is already downloaded.
- Keep configuration reading, change watching, and refresh targeting scopes consistent.
- Verify effectiveness using actual received data, caches, and business behavior.

Spring property examples below reference the **Spring Cloud Kubernetes 5.1** documentation. When using another version, cross-check the corresponding version's docs and the exact implementation: Fabric8, Kubernetes Java Client, or HTTP DiscoveryClient. Capacity numbers are illustrative assumptions, not benchmarks.

## 1. Start from the Application's Dependency Set

Suppose checkout-api runs in the `commerce` namespace:

| Namespace | Relevant resources | checkout-api needs |
| --- | --- | --- |
| commerce | inventory-api, pricing-api, checkout-api | Discover two dependent services and watch its own application configuration |
| shared-runtime | tax-api, shared configuration | Discover tax-api and read a defined configuration group |
| analytics | Analytics services | No discovery or configuration needed |
| sandbox | Test services | Not part of production transaction flows |

If checkout-api watches all namespaces, data from analytics and sandbox enters its processing scope even though the application never calls them.

We need to describe at least four separate sets:

```text
D = Services and endpoints needed for discovery
C = ConfigMaps/Secrets needed to read as configuration
W = ConfigMaps/Secrets needed to watch for changes
T = Applications/instances needing refresh notifications
```

There is no reason to assume `D = C = W = T`. For instance, checkout-api needs to discover tax-api without needing to read tax-api's Secrets. A watcher may need to watch a shared ConfigMap while the refresh targets are multiple applications.

A solid scope inventory should answer:

```text
Which feature uses the data?
Which resource is read?
Which namespace contains the resource?
Which name or selector identifies the resource?
Which service account is permitted to read it?
When the resource changes, who needs to react?
```

This forms the basis for configuration and measurement, instead of starting with everything enabled and narrowing only when errors appear.

## 2. Namespaces and Labels Narrow Along Two Different Dimensions

Namespaces limit where namespaced resources are searched. Labels select a subset of objects within that scope. Resource names can repeat across namespaces; Nodes and some other resources are cluster-scoped rather than namespaced. See [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

In the example above, the desired Service set can be expressed as:

```text
namespace in {commerce, shared-runtime}
AND
Service has discovery-group=checkout-deps
AND
Service has environment=prod
```

Labels on the Namespace object itself do not propagate down to Services or Pods. For example, adding `environment=prod` to the commerce namespace does not give every Service inside it that same label.

Similarly, the `discovery.namespaces` list in Spring is a list of namespace names; do not interpret an entry like `team=commerce` as a Namespace label query.

### Filter Placement Determines Which Cost Is Reduced

```mermaid
flowchart TD
    A["Resource set the API can return"] --> B["Namespace restriction in request"]
    B --> C["Selector sent to Kubernetes API, if implementation supports it"]
    C --> D["Payload to client"]
    D --> E["Decode and cache in JVM"]
    E --> F["Post-load filtering"]
    F --> G["DiscoveryClient / config processing"]
```

A filter at the end of the chain can shorten the returned list while data at the front of the chain is still downloaded and stored.

Two independent outcomes must be verified:

| Outcome | Appropriate evidence |
| --- | --- |
| The application only sees required services | DiscoveryClient results and service-call behavior |
| The client receives less data from Kubernetes | Request URIs, selectors, received object/payload counts, and actual cache contents |

The API supports label selectors on list/watch via query parameters. However, the server returning fewer objects does not mean server-side CPU drops in the same proportion; it still depends on how requests are served and data structures. See [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/#list-and-watch-filtering).

## 3. Configuring DiscoveryClient with an Explicit Scope

For clients accessing Kubernetes directly, the following example limits discovery to two namespaces:

```yaml
spring:
  application:
    name: checkout-api
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - commerce
          - shared-runtime
        service-labels:
          discovery-group: checkout-deps
          environment: prod
        use-endpoint-slices: true
        include-not-ready-addresses: false
        metadata:
          add-pod-labels: false
          add-pod-annotations: false
```

`service-labels` applies to labels on the Service. If using HTTP DiscoveryClient with DiscoveryServer, Kubernetes access scope must be configured on the DiscoveryServer. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Roles of the property groups:

| Group | Configuration intent |
| --- | --- |
| all-namespaces + namespaces | Define the namespace scope for discovery |
| service-labels | Select Services by metadata.labels |
| use-endpoint-slices | Use EndpointSlices instead of Endpoints when supported |
| include-not-ready-addresses | Do not proactively expand results to non-ready addresses |
| metadata.add-pod-* | Do not request Pod metadata when business logic does not need it |

The full list of properties and descriptions is published in [Common application properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Do not set only `all-namespaces: false` and assume the namespace is determined. When no explicit list is provided, namespace resolution depends on client configuration and environment. Explicit namespace properties, the service account's namespace, and client mechanisms all participate in resolution. See [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

Discovery configuration must also be available before the client initializes. Do not place the only information needed to locate configuration inside an inaccessible config source itself.

### Why Not Use SpEL Alone?

`spring.cloud.kubernetes.discovery.filter` is a filter applied after Services have been retrieved from the Kubernetes API. It can enforce result-selection rules, but it does not replace input namespace scope and selectors when the goal is reducing downloaded data.

A value in the `service-labels` map also does not automatically become a set-based selector expression:

```yaml
# Do not use this map to express OR operations or "in" expressions.
service-labels:
  discovery-group: "in (checkout-deps, billing-deps)"
```

Use the representation actually supported by the property and implementation. Do not assume from `kubectl -l` syntax that every Spring config map accepts Kubernetes' full selector language.

## 4. Placing Labels on the Right Object

Consider an inventory-api Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
  namespace: commerce
  labels:
    discovery-group: checkout-deps
    environment: prod
spec:
  selector:
    app: inventory-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

The two sections serve different purposes:

- `metadata.labels` lets clients find the **Service** by discovery group.
- `spec.selector` selects **backend Pods** carrying the label `app=inventory-api`.

Backend Pods need matching labels, usually declared in `Deployment.spec.template.metadata.labels`. Labels in `Deployment.metadata.labels` belong to the Deployment and do not replace Pod labels.

How Services use selectors to pick backends is described in [Service](https://kubernetes.io/docs/concepts/services-networking/service/).

Therefore, putting `discovery-group=checkout-deps` only on Pods will not make the Service match the filter above. Putting it only on the Service will not alter the backend Pod selector either.

For tax-api in shared-runtime, its Service needs the same chosen label set. Being in a different namespace does not remove the label requirement.

### Do Not Assume Service Selectors Carry Over to EndpointSlices

EndpointSlices carry the `kubernetes.io/service-name` label linking them to their Service. Do not assume arbitrary custom Service labels are copied onto EndpointSlices. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#ownership).

You can inspect inventory-api's slices:

```powershell
kubectl get endpointslices.discovery.k8s.io -n commerce -l kubernetes.io/service-name=inventory-api
```

This command demonstrates how to look up reference slices. It does not prove Spring sends that same selector on every watch.

If the Service cache shrinks while the EndpointSlice cache stays the same, inspect each resource pipeline individually. Do not manually add labels to controller-managed slices just to force an assumption about the implementation to hold true.

## 5. Designing Selectors to Avoid Dropping Needed Items or Over-Matching

A comma-separated selector means AND. For example, `environment=prod,discovery-group=checkout-deps` requires both conditions simultaneously. A set-based selector `environment in (prod,staging)` accepts either value for the same key; it is not an arbitrary OR across distinct condition groups. Rules are described in [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/#label-selectors).

Compare:

```powershell
kubectl get services -n commerce -l 'environment=prod,discovery-group=checkout-deps'
kubectl get services -n commerce -l 'environment in (prod,staging),discovery-group=checkout-deps'
```

The second command illustrates an API selector, not a value to copy verbatim into the `service-labels` map.

Prefer positive selection for production groups: objects must carry the exact allowed label. A negated condition like `environment!=dev` can match objects missing the `environment` label altogether; that is usually an unwanted surprise in a production backend set.

### One Key Cannot Arbitrarily Represent Multiple Groups

A Service cannot simultaneously hold two different values for the same key `discovery-group`. The value `checkout-deps,billing-deps` is also not a list of two labels.

When multiple applications need the same Service, evaluate:

| Design | Benefit | What to control |
| --- | --- | --- |
| Domain grouping, e.g., discovery-domain=commerce | Easy to share with few labels | Scope may be broader than each individual consumer |
| Boolean labels per independent group | Can express multiple groups | More keys and higher administrative effort |
| Separate namespaces for large scopes | Clear operational boundaries | Requires cross-namespace permission and dependency design |

Choose stable groupings aligned with service architecture. Avoid using release versions, Pod UIDs, or timestamps as discovery scope labels: a rollout would accidentally change who is visible.

Boolean-like values such as `"true"` must be represented as strings in manifest labels.

## 6. Config Reading and Change Watching Need Separate Scopes

Setting `discovery.namespaces` does not automatically restrict ConfigMaps or Secrets. An application can discover only two namespaces yet still read configuration sources elsewhere if the config section is configured differently.

The example below illustrates only loading ConfigMaps through the installed Kubernetes integration:

```yaml
spring:
  application:
    name: checkout-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: commerce
        sources:
          - name: checkout-api
            namespace: commerce
          - namespace: shared-runtime
            labels:
              config-group: checkout-shared
```

With this intent, the application uses its own ConfigMap and a shared ConfigMap group. Declaring sources by name/label is described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

**A named source alone is not enough to conclude only an HTTP GET by name occurs.** The 5.1 documentation distinguishes `BATCH` and `SINGLE` read modes: check the active mode, label-source support, and actual requests before asserting the list scope has shrunk. Do not switch modes mechanically when label lookups are in use.

Also decide source precedence, duplicate key handling, and profile-specific sources. Having multiple ConfigMaps match a label does not mean the application reads only one object.

### Secrets Have Their Own Permission Budget

Only enable Secret reading via the API when the deployment flow requires it. Secret labels and Secret config sources must be designed separately; discovery labels on Services do not control Secret reads.

The [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html) documentation separately describes API reads and volume mounts. Permission to list Secrets allows reading values within the granted scope, so do not use application-side label filters as a substitute for authorization.

If a secret is mounted as a file, also determine how the application reloads the file. Seeing volume contents change does not prove all Spring beans are already using the new value.

## 7. Configuration Watcher Must Restrict Both Input and Refresh Targets

A watcher has two jobs:

```text
Input: watch the selected ConfigMaps/Secrets.
Output: locate the right applications/instances and send refresh notifications.
```

Example config snippet for the **Configuration Watcher process**, not checkout-api:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        namespaces:
          - commerce
          - shared-runtime
        config-maps-labels:
          watch-group: checkout
      secrets:
        enabled: false
      discovery:
        all-namespaces: false
        namespaces:
          - commerce
        service-labels:
          refresh-target-group: checkout
        use-endpoint-slices: true
```

A shared ConfigMap might carry metadata:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-shared-settings
  namespace: shared-runtime
  labels:
    config-group: checkout-shared
    watch-group: checkout
  annotations:
    spring.cloud.kubernetes.configmap.apps: checkout-api
data:
  checkout.timeout-ms: "1500"
```

`config-group` handles read source selection in the earlier example. `watch-group` serves as the watcher's input filter. The annotation specifies the target application for notifications; the checkout-api Service must be discoverable by the watcher, for example via the `refresh-target-group=checkout` label. Namespace, filter, and annotation mechanisms are described in [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If the watcher reuses `discovery-group=checkout-deps`, it might find inventory-api and pricing-api while missing checkout-api. In that case, watching the right ConfigMap is still insufficient for refreshes to reach their target.

An inventory should explicitly list:

| Component | Scope it needs to see |
| --- | --- |
| checkout-api discovery | Services that checkout-api calls |
| checkout-api config reader | Config sources that checkout-api consumes |
| Watcher change monitoring | Sources that should trigger notifications |
| Watcher discovery | Applications/instances receiving notifications |

For HTTP refresh, also verify management endpoints, ports, and access permissions between the watcher and the application. For Bus, check the deployment's event routing. Correctness of the watched resource set and correctness of notification targets are two separate requirements.

Do not mix legacy reload properties from other versions into this configuration. Nor assume multiple watcher replicas automatically partition namespaces among themselves.

## 8. RBAC Restricts Permissions; Selectors Restrict Requested Data

Selectors express what a client wants to read. RBAC determines which operations a client is allowed to perform. A service account with permission to list Services in a namespace does not lose access to other Services just because the application sends a label selector.

Example of a ServiceAccount in commerce granted discovery permissions in two namespaces via a reusable ClusterRole and two RoleBindings:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-discovery
  namespace: commerce
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: checkout-discovery-reader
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
  name: checkout-discovery-reader
  namespace: commerce
subjects:
  - kind: ServiceAccount
    name: checkout-discovery
    namespace: commerce
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: checkout-discovery-reader
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery-reader
  namespace: shared-runtime
subjects:
  - kind: ServiceAccount
    name: checkout-discovery
    namespace: commerce
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: checkout-discovery-reader
```

A RoleBinding referencing a ClusterRole still grants permissions only within the RoleBinding's namespace. It is not a ClusterRoleBinding granting the same permissions across every namespace. This mechanism and `resourceNames` restrictions are described in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The Deployment must declare:

```yaml
spec:
  template:
    spec:
      serviceAccountName: checkout-discovery
```

The permission set above only illustrates discovery with Services and EndpointSlices. If the implementation also reads Pods, or the application reads ConfigMaps via the API, add verified permissions accordingly. The watcher needs its own service account and permissions tailored to its own work.

Do not grant `get/list/watch` on Secrets inside discovery permissions to work around generic startup failures.

### Be Careful with resourceNames

`resourceNames` can restrict operations by name, but name-restricted list/watch calls require a matching `metadata.name` field selector to be authorized. Do not add `resourceNames` to a Role and expect an informer listing an entire namespace to keep working.

If you want strict per-name limits on config sources, align the client's read mode with RBAC. A permission change alone does not automatically turn batch reads into per-name reads.

## 9. Impact Must Be Calculated Per Resource

Let:

- `P`: number of replicas running the client.
- `N[r]`: number of resource r objects before narrowing.
- `n[r]`: number of resource r objects actually received by the client after narrowing.
- `b[r]`: average payload per object.
- `m[r]`: average retained memory per object in the client.

Assuming all replicas share the same scope and maintain independent caches:

```text
Snapshot payload before ≈ P × Σ(N[r] × b[r])
Snapshot payload after  ≈ P × Σ(n[r] × b[r])

Cache memory before     ≈ P × Σ(N[r] × m[r])
Cache memory after      ≈ P × Σ(n[r] × m[r])
```

This is an estimation model for this lesson. It omits compression, secondary indexes, temporary objects, and size variations across objects.

Assume 40 replicas; each previously received 2,400 Services and 4,800 EndpointSlices. After scoping, 30 Services and 80 EndpointSlices are measured. Assuming every object has an average payload of 3 KiB:

```text
Before: 40 × 7,200 × 3 KiB ≈ 843.75 MiB
After:  40 × 110 × 3 KiB   ≈ 12.89 MiB
```

The reduction in this assumption is roughly 98.5%. That is total aggregated data for one snapshot pass across clients, not bandwidth per second.

Yet if in reality only Services were filtered while all 4,800 EndpointSlices are still downloaded:

```text
40 × (30 + 4,800) × 3 KiB ≈ 566.02 MiB
```

The Service list shrank sharply, while total payload dropped by only about 32.9%. Thus, you cannot treat the Service reduction ratio as the total discovery savings ratio.

Watch stream counts may also remain unchanged after filtering: still one Service pipeline and one EndpointSlice pipeline, though each carries less data. Conversely, watching two namespaces with two separate watches can have more streams than one cluster-wide watch while transferring far less total data.

For events, measure the change rate within the selected set. A very small group that churns constantly can still generate heavy load; a low object count does not automatically guarantee low event traffic.

## 10. Three-Layer Filter Verification

Commands in this section target a lab environment with sample resources already deployed. They do not represent actual run outputs.

### Layer 1: Object Set in Kubernetes

Count and list matching Services in each namespace:

```powershell
$selector = 'discovery-group=checkout-deps,environment=prod'
$commerceServices = kubectl get services -n commerce -l $selector -o json | ConvertFrom-Json
$sharedServices = kubectl get services -n shared-runtime -l $selector -o json | ConvertFrom-Json

@($commerceServices.items).Count
@($sharedServices.items).Count

kubectl get services -n commerce -l $selector --show-labels
kubectl get services -n shared-runtime -l $selector --show-labels
```

Then inspect referenced backends:

```powershell
kubectl get endpointslices.discovery.k8s.io -n commerce -l kubernetes.io/service-name=inventory-api
kubectl get endpointslices.discovery.k8s.io -n shared-runtime -l kubernetes.io/service-name=tax-api
kubectl get configmaps -n shared-runtime -l config-group=checkout-shared
```

Do not output Secret contents just to count objects or prove a selector.

### Layer 2: Effective Service Account Permissions

```powershell
kubectl auth can-i list services -n commerce --as=system:serviceaccount:commerce:checkout-discovery
kubectl auth can-i watch endpointslices.discovery.k8s.io -n shared-runtime --as=system:serviceaccount:commerce:checkout-discovery
kubectl auth can-i list services -n analytics --as=system:serviceaccount:commerce:checkout-discovery
kubectl auth can-i list secrets -n commerce --as=system:serviceaccount:commerce:checkout-discovery
```

Based on the illustrative permission set and assuming no other bindings grant extra permissions, expected outputs are `yes`, `yes`, `no`, `no`. The operator needs impersonation permissions to use `--as`.

The `kubectl get` commands without `--as` in the previous layer use the operator's identity; they do not prove the application has the same permissions.

### Layer 3: Requests and Results Inside the Application

A Service list request filtered by namespace and labels might look like:

```http
GET /api/v1/namespaces/commerce/services?labelSelector=discovery-group%3Dcheckout-deps%2Cenvironment%3Dprod
```

Confirm via appropriate client logs, administrator-configured audit logs, or network observability mechanisms allowed by the environment:

| To verify | Indicator |
| --- | --- |
| Client actually restricts namespaces | Requests go only to expected namespaces |
| Filter is sent to server | Query string contains matching selector |
| All relevant pipelines inspected | Separate evidence for Services, endpoints, and additional resources |
| Discovery results are accurate | Contains inventory-api, pricing-api, tax-api and no out-of-group services |
| Config remains readable | Business values come from expected sources |
| Refreshes still reach targets | Test source change reflects in checkout-api |

Do not enable HTTP logging containing tokens or sensitive configuration payloads just to inspect query strings.

If cache metrics are unavailable, start with object counts in responses and application heap/GC. Add client metrics as needed; do not assume the framework automatically exports per-cache metrics under fixed names.

## 11. Comparing Before and After Without Confusing Causes

A sound test keeps replica count, business traffic, and baseline resource set constant. Change only one configuration group at a time:

| Run | Change | What to verify |
| --- | --- | --- |
| A | Current configuration | Baseline data for comparison |
| B | Restrict namespaces only | Out-of-scope resources no longer enter pipelines |
| C | Add service-labels | Unrelated Services in the namespace are excluded |
| D | Restrict config and watcher sources | Required configs or refreshes are not lost |
| E | Restart/rollout equivalent replica count | How startup cache-sync load peaks changed |

Record startup and steady-state phases separately. Measuring only during idle periods misses the benefits of reduced event churn and re-sync overhead.

Metrics to capture:

```text
- Objects and total bytes received per resource
- Initial cache sync duration
- Retained heap, allocations, and GC
- Reconnect/resync counts if exposed by client
- Endpoint/config change propagation latency
- Service call error rate and latency
```

Kubernetes provides request, latency, response size, and long-running request metrics; see [Kubernetes Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/). Example LIST rate query:

```promql
sum by (resource) (
  rate(apiserver_request_total{
    verb="LIST",
    resource=~"services|endpoints|endpointslices|configmaps|secrets|pods"
  }[5m])
)
```

LIST rate may stay flat even when payload drops. WATCH request rate is likewise not the watch event rate. Attributing load to checkout-api requires additional data: aggregate API metrics usually lack calling Pod or service account labels.

If only cluster-wide request counts are available, explicitly note the evidence boundary. Other controllers can generate traffic for the same resource types and shift the graphs.

## 12. Sequencing Scope Changes to Avoid Outages

A change that is right for performance can still break dependency resolution. A Service missing a label is easily dropped from discovery even while its backends are healthy.

Roll out in sequence:

1. List all services, configurations, and refresh targets actually required.
2. Add labels to all relevant objects via managed manifests.
3. Verify selectors return the exact intended set.
4. Prepare RoleBindings in target namespaces.
5. Test the narrowed configuration on a small replica group.
6. Verify service calls, backend changes, and config refreshes.
7. Expand the configuration and then revoke broad permissions no longer needed.

For label key/value changes, a transition phase may be needed: objects carry both old and new keys, clients update, verify, then remove the old key. If changing only the value of the same key, design a different transition because an object cannot hold two values for the same key simultaneously.

Do not treat discovery group labels as decorative metadata. Changing them can drop a Service from the set an application uses once caches update.

Also consider duplicate Service names across two namespaces. When a client calls only by serviceId such as `inventory-api`, do not assume it infers the intended target namespace automatically. Verify instance addresses and namespace metadata in results, or design scopes to prevent ambiguity.

Monitor Pod health and endpoint freshness after changes. One key test is replacing a serving backend and confirming the application selects the new state within the defined time budget. Do not use mass restarts to mask clients failing to converge.

Rollback must restore discovery/config-reader settings and corresponding permissions if they were revoked. Keeping new labels during a transition period is usually easier than reverting every change simultaneously.

## 13. Diagnosing Common Failures

| Symptom | Cause to check | How to verify |
| --- | --- | --- |
| Discovery returns no instances | Wrong namespace, missing label on Service, or backends not ready | List Services and EndpointSlices; check permissions |
| kubectl sees Service but Spring does not | Different identity, different selector, or unsynced cache | Compare actual requests and service account |
| Label on Deployment but Service selector does not match | Label placed on wrong object | Inspect Service metadata and Pod template |
| Service cache shrinks but heap does not drop proportionally | Endpoint/Pod pipeline still broad or other caches dominate | Measure per resource and retained heap |
| ConfigMap is readable but changes do not refresh | Watcher scope or notification target missing | Cross-check sets C, W, and T |
| Watcher watches properly but checkout-api receives no refresh | Watcher discovery misses target Service | Check checkout-api Service labels and path to endpoints |
| 403 when watching second namespace | Missing RoleBinding in target namespace | Test permissions with the exact service account |
| 403 after adding resourceNames | Request type incompatible with name-restricted permissions | Check field selectors and read mode |
| List includes unclassified objects | Negated condition matches objects missing the key | Switch to explicit positive selection criteria |
| Label change drops a dependency | Label updated out of sequence relative to clients | Inspect manifests and rollout status |

## 14. Exit Criteria for a Scoped Configuration

A change is acceptable once you have demonstrated:

- Every client has an explicit namespace list and resource selection rules.
- Filters are placed on the right Services, ConfigMaps, or Secrets, without relying on labels on other objects.
- Data reduction is evidenced per resource pipeline.
- All required callable services and readable config sources remain intact.
- The watcher still locates notification targets and refreshes succeed.
- RBAC matches required operations, especially for cross-namespace access.
- Rollouts, brief disconnects, and backend changes do not cause errors exceeding SLOs.

If an application only needs to call a Service by a stable name, evaluate whether bringing the Kubernetes catalog into the JVM is necessary or if existing DNS/Service mechanisms suffice. If live config updates are not needed, also reconsider running a watcher.

Effective scoping starts with selecting the right data for each feature. Namespaces narrow the search area, selectors narrow the object set, RBAC restricts permissions, and measurements reveal which costs were actually reduced.
