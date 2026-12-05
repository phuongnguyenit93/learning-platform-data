# List and Watch Overhead as Application Pod Count Grows

## Objectives and Context

In the **Performance and Resilience** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains why scaling a Spring application can increase both load on the Kubernetes API server and memory usage inside each JVM. The scope covers DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, and operational decisions related to RBAC, configuration updates, and Pod health.

After this lesson, you can:

- Distinguish the cost of fetching initial state via list from the cost of maintaining a watch.
- Estimate the impact of replica count, namespaces, resources, and object change rates.
- Identify startup storms, reconnect storms, and discovery data staleness.
- Choose Spring Cloud Kubernetes features that match actual requirements.
- Design verification measurements before scaling up a deployment.

Capacity figures and thresholds in the examples are **hypothetical for calculation purposes**, not benchmarks or Kubernetes limits. Property examples should be checked against the versions of Spring Cloud Kubernetes, Spring Cloud, and the client library actually used by the application.

## 1. Two Pod Counts to Track Separately

Suppose `checkout-api` calls `inventory-api`:

```text
checkout-api: 80 replicas
    |
    | DiscoveryClient finds inventory-api instances
    v
Kubernetes API server
    |
    +-- inventory-api Service
    +-- EndpointSlice containing inventory-api Pod addresses
```

There are two independent quantities:

| Quantity | Meaning in the example | When increased, directly impacts |
| --- | --- | --- |
| Number of Pods running the client | checkout-api replicas connected to the Kubernetes API | Number of caches, subscriptions, and initializations |
| Number of watched objects | Services, EndpointSlices, or Pods within discovery scope | Snapshot size, cache size, and update volume |
| Object change rate | Creation, deletion, status change, or metadata change | Volume of events to distribute and process |

Scaling checkout-api from 10 to 80 replicas can multiply the number of cache copies by eight, even if inventory-api still has only 5 Pods. Scaling inventory-api from 5 to 500 Pods increases the address set that a single client may have to hold, even if checkout-api does not change.

Do not treat the total number of Pods across the entire cluster as the list size for every client. An application watching only EndpointSlices in a single namespace has a different scope from one listing all Pods across all namespaces. Before calculating cost, determine **who is calling, which resource is called, where, and with which filters**.

## 2. List Captures a Snapshot, Watch Receives Changes

The common flow is to list a set of objects, store the `metadata.resourceVersion` of the result set, and then watch from that version. Watch returns change events such as `ADDED`, `MODIFIED`, and `DELETED`. If history has expired and the server returns `410 Gone`, the client needs to re-fetch state and open a new watch. This mechanism is described in [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

```mermaid
sequenceDiagram
    participant A as Client in Spring Pod
    participant K as Kubernetes API server
    participant C as Cache in JVM
    A->>K: LIST resources in required scope
    K-->>A: List with resourceVersion
    A->>C: Initialize local state
    A->>K: WATCH from resourceVersion
    K-->>A: Object change events
    A->>C: Update cache
    Note over A,K: Connection lost: attempt to resume watch
    K-->>A: 410 Gone if version is too old
    A->>K: Re-fetch state when needed
```

`resourceVersion` is a protocol token; do not treat it as a timestamp or subtract two values to infer the number of events.

Some server/client combinations support streaming initial state within a watch. In that case, you may not see a separate HTTP LIST, but initial state still has to be transferred and built. Therefore, the cost model below uses the concept of an **initial snapshot**, without forcing every implementation to have the same sequence of HTTP requests.

### Cost Components to Distinguish

| Activity | Server and network side | Application side |
| --- | --- | --- |
| Initial snapshot | Prepare and send the result set | Decode, allocate objects, build indexes/cache |
| Active watch | Maintain the stream and distribute matching events | Maintain connection, read and apply events |
| Reconnect | Re-establish request/connection | Retry, authenticate, and resume synchronization |
| Relist when needed | Resend state for the watched scope | Resynchronize and process initial data |
| Cache query | May incur no HTTP calls to Kubernetes | Search, filter, build ServiceInstance or other results |

**One call to `getInstances()` does not mean one Kubernetes list.** To know the actual path, you must observe the implementation and requests. Similarly, watches across many replicas still create distribution and processing work, even when each replica is not polling continuously.

## 3. Quantitative Model for Capacity Planning

Let:

| Symbol | Definition |
| --- | --- |
| `P` | Number of application Pods running the client |
| `I` | Average number of independent watch pipelines per Pod, including clients with overlapping scopes |
| `K` | Average number of namespace scopes per pipeline |
| `R` | Number of resource types watched by each pipeline |
| `N[r]` | Number of objects of type r in a representative scope |
| `b[r]` | Average bytes per transferred object of type r |
| `m[r]` | Average memory retained per object after decoding and indexing |
| `lambda[r]` | Changes per second matching a subscription of type r |
| `e[r]` | Average bytes per event of type r |

If all Pods have identical configuration and open separate subscriptions per namespace/resource, you can estimate:

```text
W ≈ P × I × K × R

D_initial ≈ P × I × K × Σ(N[r] × b[r])
M_total   ≈ P × I × K × Σ(N[r] × m[r])

E_delivery/s ≈ P × I × K × Σ(lambda[r])
D_watch/s    ≈ P × I × K × Σ(lambda[r] × e[r])
```

`W` is the number of logical subscriptions, not necessarily the exact number of TCP sockets. HTTP/2, the HTTP client, and how watches are opened can make the physical connection count differ.

This model also assumes the dataset across scopes is relatively similar. If namespaces vary in size or each resource type has a different selector, sum per subscription instead of multiplying by `K`. Watching across all namespaces via a single request can reduce the number of streams while increasing the object set; do not use that stream count to conclude lower load.

These formulas are estimation tools constructed for this lesson. They do not precisely predict API server CPU, etcd cost, watch cache effectiveness, or network compression ratios.

### Example: 120 Replicas Watching the Same Dataset

Assume each replica has one pipeline with two resource groups:

| Group | Object count | Average payload/object | Retained memory/object |
| --- | ---: | ---: | ---: |
| Service | 300 | 2 KiB | 6 KiB |
| EndpointSlice | 900 | 4 KiB | 12 KiB |

One replica receives a snapshot of:

```text
300 × 2 KiB + 900 × 4 KiB = 4.1015625 MiB
```

With 120 replicas:

```text
Total initial payload ≈ 492.2 MiB
Cache per replica     ≈ 12.3 MiB
Total cache           ≈ 1,476.6 MiB ≈ 1.44 GiB
Logical subscriptions ≈ 120 × 1 × 1 × 2 = 240
```

This is only the modeled cache portion; it does not include business heap, buffers, temporary objects, thread stacks, or native memory.

If each replica receives 15 EndpointSlice events/second, assuming 4 KiB per event:

```text
Total event deliveries = 120 × 15 = 1,800 deliveries/second
Event payload          = 1,800 × 4 KiB ≈ 7.0 MiB/second
```

There are still only 15 original changes per second in this assumption. The figure 1,800 represents event copies distributed to clients.

If all 120 replicas start within 10 seconds, snapshots alone create an average transfer demand of about 49.2 MiB/s during that window. Spreading startup over 120 seconds lowers the average to about 4.1 MiB/s. Total data is nearly unchanged, but instantaneous pressure differs markedly.

### When Can a Quadratic Trend Appear?

If every Pod watches the entire set of application Pods, and that set itself grows with the replica count, then `N ∝ P`. In that case, total cache and snapshot payload can tend toward `P × N = O(P²)`.

This is a consequence of **assuming every replica holds the entire growing set**, not a law that every Spring Cloud Kubernetes deployment scales quadratically. If the application only keeps a small set of Services, or the data scope is fixed, the outcome is different.

## 4. Where Does Cost Sit in Spring Cloud Kubernetes?

### DiscoveryClient and Catalog Watcher Are Different Layers

DiscoveryClient provides the list of Services/instances; underneath, there may be informers and caches. Spring's catalog watcher also emits periodic heartbeats to reflect catalog changes. The property `spring.cloud.kubernetes.discovery.catalog-services-watch-delay` controls the heartbeat interval, not the Kubernetes watch opening interval or a guarantee that an HTTP LIST occurs every interval. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

An inventory checklist should specify:

```text
Pod checkout-api
  - Which Kubernetes clients are initialized?
  - Does discovery read Service + Endpoints or EndpointSlice?
  - Is there an additional Pod cache to fetch metadata?
  - Is catalog watcher enabled?
  - Are ConfigMaps/Secrets read at startup or watched continuously?
  - Are there other clients created by business code or other starters?
```

Do not treat adding a starter to the classpath as proof that only a single shared cache exists. You need to inspect client instances, threads, and requests. Sharing informers within one JVM also does not make JVMs in separate Pods automatically share memory.

### ConfigMap, Secret, and Configuration Watcher

Reading configuration at startup creates load at startup time; watching for changes adds sustained load. Configuration Watcher is a component that can be deployed separately to send refresh notifications via HTTP or Spring Cloud Bus. This model and notification mechanisms are described in [the Configuration Watcher documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

With a central watcher, try setting two budgets:

```text
Budget A: Subscriptions and data from Kubernetes to the watcher.
Budget B: Notification fan-out and refresh cost inside the application.
```

Reducing subscriptions in business Pods does not necessarily reduce refresh load. If one ConfigMap triggers 120 replicas to refresh at once, bursts of object allocation, bean recreation, or dependency reconnection can still occur. Measure each part rather than just counting watchers.

Watcher replica count, HA mechanism, leader election, and notification behavior must be verified for the specific deployment. Do not infer that scaling watcher replicas automatically shards the resource set or deduplicates notifications.

### Spring Cloud LoadBalancer and the Request Path

In `POD` mode, Kubernetes LoadBalancer uses DiscoveryClient to obtain instances. `SERVICE` mode is a different processing path; inspect the implementation before concluding it eliminates all API access. Both modes are described in [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

If one transaction calls inventory-api three times, those are three business calls. The number of requests to Kubernetes depends on how the instance list is fetched and cached, and cannot be inferred directly from transaction count.

## 5. Narrow Scope Before Tuning Retries

The following example illustrates discovery configuration for an application that only needs the `commerce` namespace:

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
        service-labels:
          discovery-scope: checkout
        use-endpoint-slices: true
        metadata:
          add-pod-labels: false
          add-pod-annotations: false
        include-not-ready-addresses: false
```

These properties are listed in the [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). The intent of the example is to restrict namespaces, select Services with matching labels, use EndpointSlices when supported, and avoid requesting Pod metadata.

The label needs to be on the discovered **Service**; for example, the snippet below is part of the inventory-api manifest:

```yaml
metadata:
  name: inventory-api
  namespace: commerce
  labels:
    discovery-scope: checkout
```

`service-labels` is not the selector that chooses Pods behind the Service. Backend selection still belongs to `Service.spec.selector`. Nor should you assume a Service's label is automatically copied into an identical API selector for Pods, ConfigMaps, Secrets, or all EndpointSlices.

To prove a change reduces load, inspect the request URIs and actual object counts received per resource. A filter applied after data arrives in the JVM only reduces downstream processing results, not the data transferred over the wire.

If using HTTP DiscoveryClient with DiscoveryServer, Kubernetes access scope must be configured on the server side. Changing only the application making HTTP calls does not guarantee the dataset watched by the server has shrunk.

## 6. EndpointSlice Splits Updates Without Removing the Replica Factor

EndpointSlice splits backend addresses into multiple objects; by default, the control plane targets at most 100 endpoints per slice. This split avoids resending a single object containing every address for every small change. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Assume a Service has 1,000 backends, split into 10 slices, and one change updates only one slice:

```text
Single large object:
  1 change → may resend an object containing 1,000 addresses.

Multiple slices:
  1 change → in this assumption, resends the slice containing 100 addresses.
```

Actual results depend on slice size, endpoint packing, and how many slices change together. Normal watch events carry the updated object, not a patch containing only the changed address.

When 120 replicas subscribe to that scope, matching events still must reach 120 destinations. EndpointSlice improves the unit size of an update; it does not turn caches across JVMs into a single shared cache.

Do not take a low EndpointSlice count as proof of low memory: each slice also contains a list of endpoints. Measure object count along with total addresses, payload size, and retained heap.

## 7. RBAC Must Match Client Scope

The example below illustrates read discovery permissions for Services and EndpointSlices in the `commerce` namespace. It is a baseline configuration for the discovery path under consideration, not a complete permission set for every feature combination.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-discovery
  namespace: commerce
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery-reader
  namespace: commerce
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
  kind: Role
  name: checkout-discovery-reader
```

The Deployment needs `spec.template.spec.serviceAccountName: checkout-discovery`. If the implementation also reads Pods, Endpoints, or configuration through the API, add only the verified required permissions.

A RoleBinding restricts namespaced permissions to its namespace. A label selector is not an RBAC authorization boundary. In particular, list/watch permission on Secrets allows reading Secret contents within the granted scope; do not add that permission just to fix a discovery error. See [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Illustrative verification commands for a lab environment:

```powershell
kubectl auth can-i list services -n commerce --as=system:serviceaccount:commerce:checkout-discovery
kubectl auth can-i watch endpointslices.discovery.k8s.io -n commerce --as=system:serviceaccount:commerce:checkout-discovery
kubectl auth can-i list secrets -n commerce --as=system:serviceaccount:commerce:checkout-discovery
```

Expected results with the Role above are `yes`, `yes`, `no`, assuming no other binding grants additional permissions. The operator needs impersonation permission for the `--as` flag.

Repeated `403 Forbidden` errors are a signal to fix permissions or access scope. Retrying the same request continuously will only generate extra load and logs.

## 8. Reconnect and Relist Determine Resilience

A healthy system needs to tolerate interrupted watches. Key points to measure are reconnect frequency, how often state must be reloaded, and cache catch-up time.

| Scenario | What to distinguish | Response |
| --- | --- | --- |
| Connection closed by timeout | Can resume from last received version | Let the client library manage the watch lifecycle |
| History no longer valid | State must be resynchronized | Track frequency and volume of re-initialized data |
| API returns 429 or transient error | Overload or rate limiting | Backoff, jitter, respect Retry-After when present |
| API returns repeated 403 | Incorrect permissions or scope | Fix configuration/RBAC |
| Events arrive faster than processing | Client falling behind | Measure queue depth, CPU, GC, and processing time |

API Priority and Fairness can queue or reject requests under overload; large lists and watch fan-out also create work that must be accounted for. This mechanism is explained in [API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/).

An application-added retry policy could follow this idea:

```text
upperBound = min(maxDelay, baseDelay × 2^attempt)
delay      = random(0, upperBound)
```

This is an illustrative algorithm, not Spring Cloud Kubernetes configuration property names. For clients that already have retries, avoid wrapping an uncontrolled outer retry loop: layers can multiply attempt counts.

A feedback loop to avoid:

```text
Many Pods start together
  → simultaneous snapshots
  → slow API, slow cache sync
  → timeouts or probes kill Pods
  → Pods restart
  → more snapshots and reconnects
```

Recommended measures are reducing startup concurrency, narrowing the data scope, and setting appropriate startup budgets. Simply increasing timeouts can mask rising load.

Do not equate an informer `resync` with a network relist. A pass that re-processes cached data can consume CPU without fetching a new snapshot. Use actual requests to verify rather than inferring from log wording.

## 9. Cache, Freshness, and Pod Health

### A Network-Cheap Cache Can Still Return Stale Data

An instance removed from endpoints may not disappear immediately from every layer. Measure the timeline:

```text
Backend state changes
  → endpoint status updates
  → event arrives at client
  → discovery cache updates
  → LoadBalancer instance list reflects change
  → next backend selection
```

Spring Cloud LoadBalancer has its own cache and properties controlling TTL; the documentation also notes avoiding duplicate caching when DiscoveryClient already handles caching. See [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html#loadbalancer-caching).

For a specific system, before enabling/disabling caches, identify which layer makes network calls, which layer builds the list, and the invalidation mechanism. The fact that one layer uses an informer does not prove every upstream result will update immediately.

Do not use the timestamp of the most recent event as the sole measure of freshness: a resource can go unchanged for hours. Distinguish **no changes** from **lost ability to watch changes**. A controlled test event in a lab environment measures convergence time much more clearly.

### Probes Should Not Cause Extra Query Storms

If every replica performs a list inside a health check every 10 seconds, 120 replicas add:

```text
120 / 10 = 12 lists/second
```

That is load caused by the application's health check design. It can exist alongside a healthy active watch.

Spring Boot recommends that liveness not depend on external systems, because a shared failure can cause many instances to restart together. Readiness should be chosen based on actual ability to serve traffic. See [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

For checkout-api with an already-synced discovery cache, decide whether a brief loss of the API actually renders the application unable to process requests. Verify via business behavior and acceptable staleness policy rather than letting a deep list request decide liveness.

## 10. When Can You Reduce Integration Features?

Start from the information the application genuinely needs:

| Need | Option to evaluate | Cost to account for next |
| --- | --- | --- |
| Call a Service by stable name | DNS and Kubernetes Service | DNS, connections, and Service forwarding path |
| Select individual instances directly using metadata | Appropriate DiscoveryClient and LoadBalancer | Cache, subscriptions, endpoint freshness |
| Read configuration only at startup | One-time config read or volume-mounted config by design | Startup load and update workflow |
| Need live configuration updates | Configuration Watcher/Bus as required | Subscriptions and refresh fan-out |
| Need Pod's own name and namespace | Downward API | How needed values are injected and updated |
| Many applications need the same broad catalog | Evaluate shared DiscoveryServer | HA, HTTP load, caching, and new dependency point |

A standard Service has a DNS record pointing to a ClusterIP; applications can call a name like `inventory-api.commerce.svc.cluster.local` if the cluster uses that domain. Headless Services return addresses differently. See [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

Using DNS changes where the application obtains routing info; cluster infrastructure still has components watching resources. Therefore, comparisons must account for application load avoided alongside infrastructure work that remains.

The Downward API can provide the Pod's own name and namespace via `fieldRef`, avoiding API queries just to learn those two values. See [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```

A shared DiscoveryServer also does not reduce cost to zero. Budget separately for server count, HTTP client load, response size, caching, and what happens when the server loses connection to Kubernetes. Choose an option when measurements show total cost and resilience are suitable.

## 11. Which Signals Measure Load?

### Control Plane Metrics

Commonly used metrics include `apiserver_request_total`, `apiserver_request_duration_seconds`, `apiserver_longrunning_requests`, and `apiserver_response_sizes`. Names, labels, and availability should be verified against your cluster's [Kubernetes Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/).

Example PromQL for resources in the lesson's scope:

```promql
sum by (resource, verb) (
  rate(apiserver_request_total{
    verb=~"LIST|WATCH",
    resource=~"services|endpoints|endpointslices|pods|configmaps|secrets"
  }[5m])
)
```

```promql
sum by (resource) (
  apiserver_longrunning_requests{
    verb="WATCH",
    resource=~"services|endpoints|endpointslices|pods|configmaps|secrets"
  }
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le, resource) (
    rate(apiserver_request_duration_seconds_bucket{
      verb="LIST",
      resource=~"services|endpoints|endpointslices|pods|configmaps|secrets"
    }[5m])
  )
)
```

```promql
sum by (resource, code) (
  rate(apiserver_request_total{
    code=~"403|410|429|5..",
    resource=~"services|endpoints|endpointslices|pods|configmaps|secrets"
  }[5m])
)
```

Interpretation notes:

- WATCH request rate reflects stream openings, not the number of events flowing through active watches.
- A watch can report errors inside an already-open stream; looking only at HTTP status codes misses errors encountered by clients.
- The queries above aggregate all matching clients and do not isolate checkout-api.
- API metrics usually lack service account or calling Pod labels. Attribution requires client-side telemetry or administrator-configured audit logs.
- To estimate watch bandwidth, add network byte measurements and client-side event counts; do not derive them directly from request rate.

### Metrics to Add Inside the Application

| Signal | Question to answer |
| --- | --- |
| Initial cache sync duration | How long does a new replica take before it can discover backends? |
| Number of objects/endpoints in cache | Does the actual scope match the design? |
| Reconnect and resync counts | Is recovery cost rising abnormally? |
| Event processing time, queue depth if any | Is the client keeping up with changes? |
| Heap, allocations, GC pauses, and CPU | How large is the cost of decoding, indexing, and building results? |
| Backend selection errors, timeouts, business latency | Did control plane optimization degrade service quality? |
| Time from backend change to discovery result | Does actual freshness meet requirements? |

Rows in this table are signals to design or collect; this lesson does not assume Spring automatically exports each metric under a fixed name. Diagnostic logs should also be time-bounded and avoid logging Secret payloads.

## 12. Hands-On Verification by Varying One Variable at a Time

Run these in a test namespace with the existing sample application. The commands below are lab instructions, not actual run outputs.

### Step 1: Establish Baseline Data

Record server/client versions, discovery mode, namespace scope, replica count, and measurement window. Capture resource and backend counts as a baseline:

```powershell
kubectl get services -n commerce
kubectl get endpointslices.discovery.k8s.io -n commerce -l kubernetes.io/service-name=inventory-api
kubectl get pods -n commerce -l app=checkout-api
```

Do not use a single `kubectl get` output to conclude the application cache matches the server; this is only the reference state.

### Step 2: Scale Client Count, Keep Backend Set Fixed

Test 1, 5, 20, and then 50 checkout-api replicas in turn. At each level, measure the startup phase and steady state separately.

Prediction to verify: if each replica has an independent cache/subscription, total cost grows with client count, while object count in a single replica's cache stays roughly constant.

### Step 3: Hold Client Count, Grow Watched Set

Keep checkout-api at 5 replicas. Increase backend count or add test Services within the discovery scope.

Prediction to verify: initial payload and per-replica heap increase as the watched set grows. Subscription count may remain unchanged, so counting watches alone misses this increase.

### Step 4: Introduce Controlled Changes

Modify a backend in the lab environment, then record timestamps when the reference endpoint changes and when the application selects the new state. Then compare a slow rollout with an aggressive burst rollout, keeping the target scale the same.

A rollout goes through multiple state transitions; do not assume one Pod generates exactly one EndpointSlice event. Measure actual updates received.

### Step 5: Test Temporary Watch Loss

Use a fault-injection mechanism permitted in the lab environment to disrupt the client's API access path for a limited time. Do not stop the shared cluster's API server.

Observe whether clients retry smoothly or simultaneously, whether they reload snapshots or resume streams, and whether business traffic still succeeds using known state. After restoring connectivity, measure convergence time and CPU/GC peaks.

### Step 6: Narrow Scope and Compare

Apply the appropriate namespace and Service labels, re-verify RBAC, and repeat the measurements. Change only one factor per run to isolate cause.

Use a tracking table:

| Scenario | Client replicas | Data scale | Snapshot/cache sync | LIST rate | Open watches | Heap/Pod | Business errors |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| Baseline | 1 | Fixed | Measure | Measure | Measure | Measure | Measure |
| Scale clients | 20 | Same as baseline | Measure | Measure | Measure | Measure | Measure |
| Scale data | 5 | Larger | Measure | Measure | Measure | Measure | Measure |
| Burst rollout | 20 | Same as baseline | Measure | Measure | Measure | Measure | Measure |
| After narrowing | 20 | Filtered | Measure | Measure | Measure | Measure | Measure |

Define pass criteria beforehand. Hypothetical example: p95 cache sync under 15 seconds, change reflection latency under 5 seconds under normal conditions, no increase in business errors, and no sustained 429s. Adjust these numbers to match your system's SLOs and infrastructure budget.

An option only passes when steady-state load, rollout peaks, and recovery behavior are all acceptable. Lower LIST counts with heap exceeding limits or stale backends persisting too long still require action.

## 13. Common Misconceptions and How to Correct Them

| Misconception | More accurate assessment |
| --- | --- |
| “Watch is only one request so it is very cheap” | Measure hold duration, event count, bytes, and processing work across all clients |
| “API server has a cache so the JVM needs no RAM for discovery” | Account separately for state held on the server and inside each JVM |
| “Adding Pods only increases business CPU” | Also count clients, caches, snapshots, and subscriptions |
| “Filtering final results eliminates all network load” | Verify whether the filter enters the request and which resources are filtered |
| “Changing catalog watch delay changes every Kubernetes watch” | Identify the exact heartbeat, informer, and HTTP request layers |
| “A dropped watch always requires listing from scratch” | Check resume capability and resynchronization requirements |
| “EndpointSlice solves all scaling problems” | Measure payload per slice multiplied by the client factor |
| “When the API fails, restart all Pods to recover” | Evaluate existing cached data and recovery behavior to avoid startup storms |
| “A central watcher eliminates all configuration cost” | Include refresh fan-out and configuration reload inside each replica |

## 14. Applying This to Deployment Decisions

Before increasing checkout-api replicas, the operations team needs to answer four questions:

1. How many client pipelines does each replica create, and exactly which resource set does it watch?
2. How do snapshot, cache, and event budgets scale at target size?
3. When a watch drops, how long does recovery take and does it cause a simultaneous load spike?
4. Which features require Kubernetes data in the JVM, and which can use built-in platform capabilities?

With those answers and measurements, choosing DiscoveryClient, dynamic configuration, LoadBalancer, or Configuration Watcher becomes an evidence-based decision. The goal is to maintain required freshness and resilience while keeping the multiplied cost under control as Pod count grows.
