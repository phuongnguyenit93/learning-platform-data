# Memory Cost of Resource Lists and Metadata

## 1. Context and Objectives

A Spring application might call only a few services yet still retain information in its heap about thousands of Services, endpoints, or Pods. This memory belongs to the Kubernetes integration path; it can grow with cluster scale even when business traffic stays unchanged.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Performance and Resilience** chapter. The goal is understanding the cost of discovery and configuration data so you can choose only the features you actually need: DiscoveryClient, Spring Cloud LoadBalancer, ConfigMap/Secret sources, and Configuration Watcher.

After this lesson, you can:

- Distinguish API response size, temporary allocation memory, and retained memory.
- Estimate the impact of resource counts, endpoint counts, metadata, and replica counts.
- Narrow discovery scope while preserving routing behavior and configuration updates.
- Measure memory at startup, during steady-state operation, and during data resynchronization.
- Distinguish legitimately large caches from unintended retention of stale data.

This lesson assumes you already know Services, namespaces, labels, annotations, and how Spring applications retrieve ServiceInstance lists. Figures below are **hypothetical for calculation purposes**, not benchmarks or fixed library limits.

## 2. Which Layers Does a Resource List Pass Through?

Consider an application using an in-process Kubernetes client to serve DiscoveryClient:

~~~text
Kubernetes API
    |
    | Initial LIST and updates via WATCH
    v
HTTP buffers / decoded data
    |
    v
Java objects: Service, Endpoints, or EndpointSlice...
    |
    v
Client store/cache and indexes, if used by the implementation
    |
    v
ServiceInstance list and metadata maps
    |
    v
LoadBalancer supplier/cache and application references
~~~

The diagram shows layers **that may exist**. It does not claim every implementation builds all layers or copies all data.

Spring Cloud Kubernetes includes clients based on Fabric8, Kubernetes Java Client, and an HTTP client using DiscoveryServer. With the HTTP client, account for memory on both the discovery server and the application side. [DiscoveryClient Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 2.1. Data on the Wire

JSON size or compressed payload size describes only transfer volume. After decoding, the application may hold additional Java objects, arrays, maps, strings, and index structures.

Therefore, a small network response does not prove the corresponding data occupies little heap. There is no universal multiplier such as "JSON times three" that holds accurately across all clients and JVMs.

### 2.2. Long-Lived Retained Memory

**Retained memory** is live memory kept alive because an owner holds references, directly or indirectly. For example, a store holds a Service; the Service holds metadata; metadata holds label and annotation maps.

Distinguish:

- **Shallow size**: memory of the object itself.
- **Retained size**: memory that would be reclaimed if that owner and objects reachable solely through it became unreachable.

A list object itself may be tiny while the elements it holds consume many MiB. Conversely, two lists may simply hold references to the same elements, so summing both retained sizes would double-count.

### 2.3. Temporary Allocations and Allocation Rate

A single list fetch may simultaneously require receive buffers, in-flight decoded objects, and processed objects. When converting to ServiceInstance, the application may also allocate new lists or maps.

Two symptoms to diagnose separately:

- Live heap after GC cycles increases: inspect resource counts, caches, and reference owners.
- Live heap stays flat while GC runs frequently: inspect list creation rate, metadata transformation, and query frequency.

Heap spiking during data ingestion and then dropping does not by itself prove a memory leak. What matters is which data remains retained after the processing burst completes.

## 3. Which Data Creates Cost?

| Data group | What increases memory | Question to answer |
| --- | --- | --- |
| Service | Service count, port count, and per-Service metadata | Which Services does the application need to see? |
| Endpoints or EndpointSlice | Address count, ports, conditions, and container objects | How many total instances must be routed to? |
| Pod, if feature actually reads Pods | Spec, status, containers, metadata, and indexes | Is the entire Pod object needed for this requirement? |
| ConfigMap | Source count, payload size, and parsed representations | Are another application's configs being read? |
| Secret | API-received payload, decoded representation, and held config values | Which component genuinely needs to read Secrets? |
| ServiceInstance | Converted endpoint count, metadata, and live snapshot count | How often is this list rebuilt and how long is it kept? |
| Event queues | Change rate and processing speed | Is the consumer keeping up with events? |

Service count alone is insufficient to describe scale. One Service with thousands of endpoints can cost more than many small Services. Nor should Pod count mechanically substitute for ServiceInstance count: ports, address families, readiness status, and client conversion logic all affect the result.

If enabling additional Pod data or another watch feature, inspect the implementation and actual API traffic. Do not assume discovery always downloads full Pods, or that one metadata flag guarantees adding exactly one Pod cache.

## 4. Memory Estimation Model

### 4.1. Steady-State Memory of One Process

You can start with this model:

~~~text
H_stable ≈ H_base
         + Σ(N_resource_type × B_retained_per_resource)
         + H_indexes
         + H_instance_snapshots
         + H_queues
         + H_other_features
~~~

Where:

- H_base is baseline application heap under the same load conditions.
- N_resource_type is the number of objects actually retained per resource type.
- B_retained_per_resource is the average cost per object of that type.
- H_indexes is the exclusive portion of indexes, without double-counting object data already counted.
- H_instance_snapshots is the additional portion for retained ServiceInstances and metadata.
- H_queues is memory for unprocessed events.
- H_other_features includes other features such as config sources and business caches.

This is a decomposition for asking questions and structuring measurements. When using a heap analyzer, exclude shared portions across groups to avoid double-counting.

### 4.2. Calculation Example

Suppose an experimental measurement yields the following. Each row represents **exclusive** memory not counted in another row:

| Component | Quantity | Hypothetical cost | Subtotal |
| --- | ---: | ---: | ---: |
| Services in store | 1,200 | 6 KiB/Service | 7,200 KiB |
| Endpoint container objects | 1,200 | 14 KiB/object | 16,800 KiB |
| ServiceInstances plus exclusive metadata | 12,000 | 1.5 KiB/instance | 18,000 KiB |
| Indexes and supporting structures | One set | 5 MiB | 5 MiB |

Total discovery integration portion:

~~~text
(7,200 + 16,800 + 18,000) / 1,024 + 5
= 46.015625 MiB
≈ 46.02 MiB
~~~

If 30 replicas hold equivalent datasets:

~~~text
30 × 46.015625 ≈ 1,380.47 MiB
               ≈ 1.35 GiB
~~~

That is only the discovery heap portion in this assumption. It excludes baseline heap, off-heap memory, network buffers, and each replica's business workload.

This example illustrates the effect of cache replication. Scaling replicas to handle traffic typically multiplies copies of discovery data; it does not automatically partition the list each replica watches.

### 4.3. Peak Estimation

Steady-state heap does not reflect total demand during startup or data updates:

~~~text
H_peak ≈ H_stable
       + H_buffers_in_flight
       + H_new_objects_in_flight
       + H_old_snapshots_still_referenced
       + H_event_backlog
~~~

Do not assume peak is always double steady state. Some implementations update incrementally; other processing paths retain the old snapshot while constructing a new one. Measure the exact client, version, and enabled features.

In particular, retaining an old list in a history variable, a publisher, or a custom cache can extend data lifetime even after the library's cache has replaced it.

## 5. Why Is Metadata Easily Underestimated?

### 5.1. Metadata Can Appear in Multiple Representations

For a Service with E instances and exclusive metadata of size B:

~~~text
Maximum extra duplication in simple model ≈ E × B
~~~

Suppose E equals 250 and each exclusive metadata map occupies 4 KiB; the extra portion is roughly 1,000 KiB, or nearly 0.98 MiB.

If instances share one immutable map, this model overstates cost. If maps are copied while strings are shared, cost lies in between. Inspect actual reference structures in the heap; do not infer byte counts from `getMetadata()` call counts.

### 5.2. Labels and Annotations Must Be Evaluated by Usage Need

A short label key may drive environment or application-group routing. An annotation containing multi-line config can exceed all the data needed for endpoint selection.

Easily overlooked costs include:

- Map entries and references beyond visible characters.
- Identical keys that may not share the same string object.
- Kubernetes management metadata such as `ownerReferences` or `managedFields`, if the client downloads and retains those fields.
- Stale snapshots still alive after an update.
- Metadata changes triggering processing work even when endpoint addresses stay unchanged.

There is no need to delete labels used by operations tooling. The goal is avoiding forwarding and retaining data that does not serve the component under consideration.

### 5.3. How Effective Is Disabling Output Metadata?

Spring Cloud Kubernetes provides flags to include labels, annotations, port info, and Pod metadata in discovery results. [Property Catalog](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Distinguish two scopes:

~~~text
Original resources retained by the client
    !=
Metadata attached to ServiceInstance
~~~

Disabling annotation inclusion on ServiceInstance can shrink output objects. That setting does not prove annotation fields vanished from the underlying Service in the store. Nor does it prove resource counts or API response sizes shrank.

This follows from data placement in the pipeline: to shrink a layer, you must act on how that layer fetches, transforms, or retains data, then verify with measurements.

## 6. Narrow Data Before Increasing Heap

### 6.1. Select Required Namespaces and Services

DiscoveryClient supports restricting namespaces and selecting Services by label. With the HTTP client, discovery scope must be configured on DiscoveryServer. [DiscoveryClient Search Scope](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The example below is for an application using an in-process client, needing discovery only in the `commerce` namespace. This snippet integrates into a project already using a compatible dependency set:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - commerce
        service-labels:
          discovery-scope: commerce
        metadata:
          add-labels: false
          add-annotations: false
          add-ports: false
          add-pod-labels: false
          add-pod-annotations: false
~~~

The metadata flags in this example fit only when consumers do not use those extra fields. Verify property names against the deployed version. [Discovery Properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

A Service participating in the discovery set can be declared as:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: commerce
  labels:
    discovery-scope: commerce
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: 8080
~~~

There are two independent selections in this example:

- Labels in `metadata.labels` determine which discovery set the Service belongs to.
- `spec.selector` determines which Pods back that Service.

Putting discovery labels only on Pods will not automatically give the Service matching labels. When evaluating impact, count both Services and endpoint resources still retained by the client; do not assume all stores shrink by the same ratio.

### 6.2. Distinguish Input Filtering from Post-Fetch Filtering

The `discovery.filter` property uses SpEL to filter after fetching data from the API. Therefore, a small output list does not prove low data-transfer cost. [Filter Property Description](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

For a custom client, selection in the API request looks like:

~~~http
GET /api/v1/namespaces/commerce/services?labelSelector=discovery-scope%3Dcommerce
~~~

This path illustrates namespace and label passed in the request. When inspecting a real application, check actual requests or item counts in the store instead of looking only at config YAML.

Filtering early generally has a chance to reduce more cost layers. Filtering in a Java list after full download may still be needed for business logic, but does not replace bounding collection scope.

### 6.3. Check Metadata Consumers

Before turning off a metadata group, locate where it is consumed:

| Consumer | What must be confirmed |
| --- | --- |
| Instance selection rules | Are labels or annotations used to pick version, group, or zone? |
| LoadBalancer or custom `ServiceInstanceListSupplier` | Does it read specific metadata keys? |
| Port selection | Does code read port information from metadata? |
| Configuration Watcher | Does target resolution use name or labels? |
| Observability and diagnostics | Do dashboards or logging code depend on the removed field? |

For example, Configuration Watcher supports resolving targets from labels inside `ServiceInstance` metadata; that mode requires `add-labels` enabled. [Configuration Watcher Metadata Requirements](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If a consumer needs labels, keep that portion and consider trimming annotations or discovery scope. Memory reduction only has value when features using the data continue working correctly.

## 7. LIST, WATCH, Pagination, and EndpointSlice

### 7.1. Smaller Individual Lists Do Not Guarantee Smaller Caches

Kubernetes supports splitting LIST results using `limit` and `continue`. If you fetch every page and retain every object, the final cache still holds the entire selected set. WATCH also does not mean the client holds no state. [List and Change Tracking Mechanisms](https://kubernetes.io/docs/reference/using-api/api-concepts/).

~~~text
One page has at most 200 objects
    |
    | Loop across 25 pages
    v
Store may still retain 5,000 objects
~~~

Pagination can reduce data currently in transit and decoding at one instant. It does not solve an application retaining too many objects afterward. Likewise, network compression does not eliminate decoded Java objects.

For custom clients, processing page by page and discarding unneeded data can help. For frameworks, verify the call path and version support that behavior; do not invent an undocumented Spring property.

### 7.2. Resynchronization Can Trigger a Fresh Allocation Burst

When WATCH receives `410 Gone` because required history is gone, the client must re-fetch state and resume watching. [Handling Expired resourceVersion](https://kubernetes.io/docs/reference/using-api/api-concepts/).

This is a scenario to measure alongside startup. An application with acceptable steady-state heap can still suffer a large spike when rebuilding its dataset.

Also distinguish resynchronizing from the API from "resync" in an informer library: the term resync may refer to re-processing already-cached objects depending on implementation; not every resync issues a new LIST.

### 7.3. EndpointSlice Splits the Unit of Update

EndpointSlice divides endpoint sets into smaller objects. This benefits endpoint distribution and updates at large scale. [EndpointSlice Design](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

However, if the application still needs all addresses, total endpoint data does not vanish. Container object counts, per-slice metadata, and indexes still affect footprint.

Evaluate switching to EndpointSlice with the same endpoint count and same features. Verify client support and corresponding access permissions; do not treat it as a switch guaranteed to shrink heap by a fixed percentage.

## 8. ConfigMap, Secret, Configuration Watcher, and RBAC

### 8.1. Account for Configuration Sources Separately

Discovery scope does not represent configuration read scope. When budgeting, separate components:

~~~text
Application:
  discovery resources
  + configuration actually loaded
  + parsed or bound configuration values

Configuration Watcher:
  watched resources
  + data identifying update targets
  + pending notification work
~~~

A ConfigMap can exist as a client object, raw content string, property source, and bound config object. These are representations to inspect, not a claim that every loading path retains all four copies.

Similarly, reading Secrets from the API can create decoded data and in-memory values in the application. Mounting a Secret in a volume does not stop its values from occupying heap once the application reads it. When capturing a heap dump for investigation, protect sensitive configuration data that may appear inside the dump.

Configuration Watcher has its own watched-namespace configuration. Scope this component to the set of applications it serves. [Configuration Watcher Scope](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

### 8.2. RBAC Supports Bounding Responsibility

Below is a **Role excerpt** for a discovery component using Services and EndpointSlices in the `commerce` namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: commerce-discovery-reader
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

A RoleBinding to the exact ServiceAccount is required; the excerpt above is not a complete deployment set. If the client uses Endpoints, permissions for that resource are needed. Add Pod, ConfigMap, or Secret only when the corresponding feature requires them.

Standard RBAC does not automatically restrict objects by label. Restricting list/watch via `resourceNames` also requires the client to send a matching `metadata.name` field selector. [RBAC Rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Therefore, namespaces and selectors inside the client still need explicit design. An overly broad request rejected with 403 creates an error to fix, not a memory-reduction strategy.

## 9. Measure the Right Memory Layer

### 9.1. Choose a Signal Set

Never conclude from a single memory number. Collect simultaneously:

| Signal | Helps answer | Limitation |
| --- | --- | --- |
| Heap used and heap after GC cycles | Is live data growing? | Must compare across equivalent load phases |
| Allocation rate and GC duration | Are too many short-lived objects being created? | Does not identify who retains data |
| Histogram and dominator tree | Which objects are numerous, and who holds them? | Histogram shows only shallow size per class |
| Container RSS or working set | How close is the container to its budget? | Differs from heap used |
| Resource counts and queue depth | Does footprint grow with scale or backlog? | May require custom metrics |
| LIST/WATCH, reconnects, and sync duration | Do spikes align with API updates? | Must align with memory timeline |
| Readiness, service call errors, and latency | Did optimization preserve desired behavior? | Must verify across business flows |

Do not attach individual Pod names or full metadata as labels on memory metrics. An aggregated metric by resource type and controlled namespace is usually easier to operate; adding unnecessary cardinality creates another observability cost.

### 9.2. Observing via Spring Boot Actuator

In a test environment with Actuator and the metrics endpoint properly exposed:

~~~bash
curl "http://localhost:8080/actuator/metrics"
curl "http://localhost:8080/actuator/metrics/jvm.memory.used?tag=area:heap"
curl "http://localhost:8080/actuator/metrics/jvm.memory.committed?tag=area:heap"
~~~

The metrics endpoint lets you view available meters and filter by tags. Meter names shown here may differ from naming conventions in your metric exporter. [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).

Heap used sampled at one instant may include garbage about to be reclaimed by GC. Record time series and compare equivalent steady-state intervals. Do not treat heap committed as live object bytes.

### 9.3. Inspecting the JVM in a Test Environment

The commands below illustrate HotSpot diagnostics, not mandatory production commands:

~~~bash
jcmd -l
jcmd <PID> GC.heap_info
jcmd <PID> GC.class_histogram
jcmd <PID> JFR.start name=k8s-memory settings=profile duration=60s filename=/tmp/k8s-memory.jfr
~~~

Replace `<PID>` with the actual PID. `jcmd` requires suitable environment and attach permissions. `GC.class_histogram` has high impact; use it only when measurement perturbation is acceptable. [jcmd Documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html).

When reading results, look for relevant groups:

- Models from the Kubernetes client in use.
- Maps, entries, Strings, and byte arrays.
- `ServiceInstance` objects and lists holding them.
- Stores, indexes, queues, and suppliers holding references.

The most numerous class name alone is not enough to pinpoint cause. For example, Strings could belong to configuration, HTTP, discovery, or business data. Use reference paths from GC roots and the dominator tree to determine which portion belongs to the watched resource set.

If container metrics rise while live heap stays flat, expand investigation to thread stacks, direct buffers, metaspace, and native allocations. Do not blame metadata for every discrepancy.

## 10. Hands-On: Shrinking Data While Keeping Functionality Intact

Perform this exercise in a test environment. There is no need to intentionally trigger OOM to prove memory cost.

### 10.1. Prepare a Fair Comparison

Keep constant:

- Versions of Spring Boot, Spring Cloud, Kubernetes client, and JDK.
- Application image, JVM flags, container resources, and replica count.
- Cluster resource counts, service-call load, and observation window.
- Enabled discovery, cache, and configuration features.

Record required namespaces, target Services, total endpoints, and metadata consumers. If the baseline already has a reasonable scope, use that baseline directly; do not open cluster-wide permissions solely to create a comparison.

### 10.2. Count the Observable Dataset

The read-only commands below run from an admin workstation with `kubectl`. They help inventory resources, not measure application heap:

~~~bash
kubectl get services -n commerce -o name
kubectl get services -n commerce -l discovery-scope=commerce -o name
kubectl get endpointslices.discovery.k8s.io -n commerce -l kubernetes.io/service-name=inventory -o json
kubectl top pod -n commerce --containers
~~~

The `top` command requires Metrics Server. Container numbers from `top` do not replace heap measurements and can miss brief spikes.

Cross-check the inventory against data the client actually retains. If the implementation lacks a store element count metric, use diagnostic tools in testing or add an aggregate metric in a layer controlled by the application. Avoid calling a guessed API that does not exist in the library.

### 10.3. Apply One Change at a Time

| Run | Change | What to observe |
| --- | --- | --- |
| A | Keep baseline | Resource counts, steady heap, startup peak, and discovery behavior |
| B | Narrow namespaces | Which datasets actually shrink? |
| C | Add appropriate Service selection labels | How do the Service store and endpoint data change? |
| D | Disable unused metadata groups | Does only `ServiceInstance` shrink, or do base resources shrink too? |
| E | Test controlled config updates and endpoint changes | Does cache update accurately, refresh hit targets, and peak stay in budget? |

Keep each change active long enough for caches to sync and the application to run through the same load cycle. Later runs inherit necessary settings from earlier runs; note that clearly in results.

On each run, sample at startup, steady state, and during endpoint changes. If testing WATCH recovery, use a controlled test scenario and record whether the client actually re-LISTs or simply resumes WATCH.

### 10.4. Results Recording Template

This is a **template**, not executed measurements:

| Configuration | Retained Services | Retained Endpoints | Steady heap after GC | Peak heap | Peak container memory | Time to ready | Functional result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in result |
| Restrict namespaces | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in result |
| Add selector | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in result |
| Reduce metadata | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in measurement | Fill in result |

A convincing result must explain resource counts, memory, and behavior together. For example: "`ServiceInstance` stopped holding annotation maps and output-layer heap dropped, while the Service store stayed nearly unchanged" is more specific than "the app got lighter."

## 11. Connection Between Memory and Resilience

### 11.1. Simultaneous Startups Create Simultaneous Load

When many replicas start simultaneously, they may fetch lists and build caches simultaneously. Total impact includes per-replica memory, API traffic, and processing time.

Also measure how many replicas start concurrently during a rollout. If individual Pods look fine running alone yet sync slowly when the full batch starts, review both the client side and API load.

### 11.2. Do Not Let Health Checks Amplify the Problem

Readiness checks must reflect real serving capacity, factoring in initial sync time. Forcing liveness to fail whenever the Kubernetes API briefly drops can trigger restarts, causing extra LISTs and higher allocation bursts.

When diagnosing, align these events on the same timeline:

~~~text
Resource event or disconnect
    -> sync activity
    -> allocations and GC
    -> readiness / service-call errors
    -> restarts if any
~~~

If restarts repeat, reducing watched data and fixing health check behavior can matter just as much as adding more memory.

### 11.3. Budget per Container

A simple planning model:

~~~text
Container budget
    > measured active and peak heap
    + observed off-heap portion
    + other memory accounted to the container
    + headroom margin for variance
~~~

This is an empirical budget, not an exact sum of RSS, heap committed, and working set. Those metrics have different definitions.

Memory limits are enforced at the container level, and exceeding the limit can lead to an OOM kill. Therefore, `-Xmx` should not be treated as the entire memory demand of a Java process. [Manage Container Resources](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Do not apply a single fixed heap ratio across all services. Measure actual load, sync peaks, and off-heap memory before setting requests, limits, and JVM flags.

## 12. Choose the Right Integration Level

| Need | Design direction to consider | Memory still required to budget |
| --- | --- | --- |
| Only call a stable Service address | Use Kubernetes DNS/Service if requirements are met | HTTP client, connections, and business data |
| Need an instance list for client-side selection | DiscoveryClient with explicit scope | Base resources, `ServiceInstance`, and related caches |
| Many apps need discovery through a shared server | Evaluate DiscoveryServer with availability requirements | Server-side caches and client-side results/caches |
| Need dynamic config updates | Choose config sources and Configuration Watcher scope | Config data, watch data, and notifications |
| Need per-Pod health observation | Identify exact data and dedicated component needed | Pod data or check results actually retained |

Using DNS/Service is an architectural choice when instance lists or metadata are not needed in the application; do not swap it in mechanically where logic depends on instance selection.

Moving discovery to a shared server also only shifts and reorganizes responsibility. The server still needs memory budget, fault tolerance, and appropriate data scope; clients may still retain results.

Upon completing the lab, you should arrive at a concrete decision: which resources to keep, which metadata to keep, which component owns updates, and what evidence demonstrates both steady-state and peak memory meet budget while functionality stays accurate.
