# Evaluating Availability, Scalability, and Operational Cost

## Scope and Goals

In the **Discovery Server** chapter of the **SPRING_CLOUD_KUBERNETES** module, introducing a discovery server into a system must be evaluated as an operational decision. It centralizes the Kubernetes API read path and serves data over HTTP, while introducing another component that applications may depend on.

This lesson helps you:

- Define what healthy discovery means beyond Pods merely being Running.
- Design and verify fault tolerance across multiple replicas.
- Estimate HTTP load, memory usage, Kubernetes API load, and headroom resources.
- Account for cost categories to decide whether Discovery Server is needed.

All capacity, latency, and resource numbers in this lesson are **illustrative assumptions for calculation**, not benchmarks, product defaults, or performance guarantees. The examples use Discovery Server behind the Kubernetes Service `kubernetes-discovery` in the `platform` namespace, serving applications discovering services in the `demo` namespace.

## 1. Identify Exactly Which Component Is Being Evaluated

Discovery Server exposes HTTP endpoints such as `/apps` and `/apps/{name}`. It uses the Kubernetes API to retrieve discovery data and requires appropriate read permissions. Applications using HTTP DiscoveryClient can fetch information through this server. [Spring Cloud Kubernetes Discovery Server documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html)

~~~mermaid
flowchart LR
    A[Application and HTTP DiscoveryClient] --> B[Kubernetes Service]
    B --> C[Discovery Server Pod A]
    B --> D[Discovery Server Pod B]
    C --> E[Kubernetes API and endpoint data]
    D --> E
    A --> F[Selected business instance]
~~~

Two paths must be evaluated separately:

~~~text
Discovery path:
application -> Discovery Server Service -> discovery data

Business path:
application -> business instance or Service
~~~

Discovery Server does not automatically proxy business requests. The server still returning a catalog does not prove the application can call every address inside it. Conversely, an already active business connection can keep serving for some time even if a new discovery update fails.

Therefore, measure both discovery quality and its impact on consuming applications, rather than conflating every business error with a discovery server outage.

## 2. Defining Availability Based on Usable Data

A Running Pod only indicates process state at the Kubernetes level. An HTTP 200 only indicates a successful response at the HTTP layer. For discovery, the data must also have the right structure, right scope, and sufficient freshness for its intended use.

| Metric | Question to answer |
| --- | --- |
| Discovery request success rate | Do clients retrieve valid responses? |
| p95/p99 latency | Does the tail of the distribution make applications wait too long? |
| Endpoint propagation latency | How long does a source change take to reach the server and applications? |
| Cross-replica data divergence | Do two server Pods expose different target sets for too long? |
| Data age during fallback | Within what bounds are clients serving stale data? |
| Recovery time | After an incident, how soon do the catalog and applications return to acceptable behavior? |

Example of an experimental target set by a team:

~~~text
Evaluation window:                            30 days
Discovery request compliance rate:            >= 99.9%
Latency threshold for those requests:         <= 300 ms
Convergence threshold after endpoint change:  <= 60 seconds
~~~

These thresholds must be chosen based on application needs and measured data. If measured by requests, the error budget is at most `0.1%` of requests in the window, which does not automatically equal a fixed number of outage minutes.

If measured by time, `99.9%` of an exact 30-day month corresponds to roughly `43.2 minutes` of non-compliance. That is a different measurement method; state the calculation method explicitly before reporting.

Do not always treat an empty list as an error. A Service can be valid with no backends yet, or a discovery scope may genuinely contain no services. For a probe service known beforehand to require instances, suddenly seeing zero instances is a signal to investigate.

### Freshness Is Not Merely HTTP Receipt Time

A client having just received a response does not mean the Kubernetes data inside was just verified fresh. The server might return a stale cache when the source synchronization path fails.

Nor should data be flagged stale merely because no endpoint events occurred recently: a stable system may remain unchanged for hours. Combine source sync status, connection/watch errors, and convergence measurements from controlled changes.

Freshness metrics may require adding instrumentation or external checks; do not assume the server image already exports every metric in the table out of the box.

## 3. Analyzing Failure Domains Before Adding Replicas

| Failure | How can multiple Pods help? | What still must be handled |
| --- | --- | --- |
| One server process crashes | Another Pod can keep serving | Failure detection, endpoint removal, and remaining Pod capacity |
| One node loses connectivity | Helps if Pods exist on other nodes | Actual placement and resources on other nodes |
| One zone is disrupted | Helps if replicas and dependencies are spread properly | DNS, network, capacity, and path to Kubernetes API |
| Kubernetes API temporarily unreachable | Existing data can help sustain partial operation | Staleness limits and re-synchronization |
| Misconfigured RBAC or filters | All replicas can fail identically | Fix configuration/permissions and verify source data |
| Sudden HTTP traffic spike | Can share load | Quotas, startup, connection distribution, and shared limits |
| A buggy new version | Old replicas can help if rollout retains them | Early fault detection and rollback procedure |

Two Pods on the same node do not protect against losing that node. Two Pods on different nodes within the same zone still share a zone-level failure domain. [Kubernetes topology spread documentation](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)

All replicas sharing the same bad configuration or losing API read permissions can serve the same wrong results. This is why overall system availability cannot be computed from Pod count alone.

In a highly simplified mathematical model, if each replica has availability `A` and failures are completely independent, a two-replica group has at least one replica operating with probability:

~~~text
A_two_replicas = 1 - (1 - A)^2
~~~

If `A = 0.99`, the formula yields `0.9999`. The result only illustrates the benefit of independent redundancy; it ignores all shared dependencies, stale data, and insufficient capacity. Do not use that figure in place of an SLO measured from the client side.

## 4. Multi-Replica Design Must Account for Startup and Update Behavior

### 4.1. One Stable Service in Front of Multiple Pods

Clients should have a stable bootstrap address, such as:

~~~text
http://kubernetes-discovery.platform.svc.cluster.local:80
~~~

The Service selects qualifying server Pods as backends. Do not configure clients pinned to a single server Pod IP if the goal is surviving Pod replacement.

Replicas must be consistent in namespaces, filters, endpoint readiness policy, and client-compatible version. Even so, do not assume replica caches always hold the exact same state at every instant.

When clients hold connection pools or long-lived connections, requests can distribute unevenly across Pods. Evaluate request counts and latency per replica, not solely the Deployment-wide average.

### 4.2. Probes Should Reflect Accurate Responsibilities

Kubernetes distinguishes startup, readiness, and liveness probes. Startup probes protect startup duration; readiness determines eligibility to serve traffic; liveness can trigger container restarts when failures persist. [Kubernetes probes documentation](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)

For Discovery Server:

- **Startup:** give Java and initialization enough time before other probes intervene.
- **Readiness:** stop receiving traffic when the component does not meet serving conditions per chosen policy.
- **Liveness:** detect processes needing restart, avoiding tying every transient dependency error directly to this condition.

Do not assume a built-in readiness health endpoint proves the discovery cache is fresh enough. Check the actual health contributors of the image and configuration in use; if readiness must depend on data sync, design and measure that condition explicitly.

If every Kubernetes API disconnect fails liveness, all replicas may restart together, wiping loaded data and creating extra startup load. Restarting also cannot fix broken RBAC permissions.

### 4.3. Rolling Updates and Voluntary Disruptions

Deployments govern how many Pods can be unavailable and how many extra Pods are added during a rolling update via `maxUnavailable` and `maxSurge`. [Deployment documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment)

A PodDisruptionBudget helps limit disruptions during operations respecting the Eviction API, such as certain node drains. It cannot prevent node crashes, protect against all direct deletions, or replace the Deployment's rolling update strategy. [Disruptions and PDB documentation](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)

Keeping one Pod available may still be insufficient for load. If one Pod can only serve half the required traffic, a PDB allowing one remaining Pod can still lead to an SLO breach.

## 5. Configuration Example for Discussing Fault Tolerance

The manifest below illustrates two replicas, probes, resources, Service, and PDB. It is **not a complete configuration to deploy verbatim**: the image is a placeholder; the ServiceAccount and RBAC must exist, the namespace must be prepared, and health endpoints must match the chosen image.

CPU, memory, and probe timings are only starting points for measurement.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubernetes-discovery
  namespace: platform
spec:
  replicas: 2
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: kubernetes-discovery
  template:
    metadata:
      labels:
        app: kubernetes-discovery
    spec:
      serviceAccountName: discovery-reader
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: kubernetes-discovery
      containers:
        - name: discovery-server
          image: registry.example.com/platform/discovery-server:approved-version
          ports:
            - name: http
              containerPort: 8761
          env:
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALL_NAMESPACES
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: "demo"
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: kubernetes-discovery
  namespace: platform
spec:
  selector:
    app: kubernetes-discovery
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: kubernetes-discovery
  namespace: platform
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: kubernetes-discovery
~~~

Points to interpret accurately:

- `replicas: 2` is an example of the mechanism, not a conclusion that two Pods suffice for every load.
- Topology spread depends on eligible nodes/domains. A single-node cluster will not sprout a second node; verify actual placement.
- If strictly requiring every Pod on a different node, evaluate appropriate placement constraints and their impact on scheduling/rollouts.
- `maxSurge: 1` requires room for the extra Pod, including CPU, memory, and data-loading time.
- `terminationGracePeriodSeconds` does not automatically configure application graceful shutdown. Verify shutdown behavior, endpoint removal, and in-flight connections.
- The ServiceAccount in `platform` must be granted appropriate permissions to read `demo` data. Namespace configuration does not grant permissions by itself.

Do not check only for valid YAML; the goal is that the remaining Pod actually serves traffic while another Pod is starting, stopping, or losing connectivity.

## 6. Modeling Load Before Choosing Replica Count

### 6.1. HTTP Load from Applications

A simple model:

~~~text
Q_http = N / T + L

N: number of clients fetching the full catalog periodically
T: catalog fetch period, in seconds
L: additional per-service lookup requests per second
~~~

Hypothetical example:

~~~text
N = 200 clients
T = 30 seconds
L = 40 requests/second

Q_http = 200 / 30 + 40
       ≈ 46.67 requests/second
~~~

The formula excludes retries, watchers, health checks, synchronized startups, or other requests. It also assumes intervals are spread evenly. If all 200 clients refresh simultaneously at the start of each period, peak load can be far higher than the average.

Unnecessary load can be reduced by querying only needed services, choosing an appropriate caching mechanism, and avoiding synchronized refreshes. Do not lengthen intervals arbitrarily if doing so exceeds the staleness limit accepted by applications.

### 6.2. Request Count Does Not Reflect Full Response Size

Suppose:

~~~text
/apps response:              250 kB
/apps/catalog-api response:    5 kB
Convention:                  1 kB = 1,000 bytes
~~~

With the load above:

~~~text
Average body bandwidth
    ≈ (200 / 30) × 250 + 40 × 5
    ≈ 1,866.67 kB/second
    ≈ 1.87 MB/second
~~~

This is payload body volume excluding headers, TLS, compression, retries, and real-world variance across services. Do not convert this figure directly into egress billing: intra-node, cross-node, cross-zone, and out-of-cluster traffic are metered differently.

A handful of large full-catalog requests can consume far more JSON serialization CPU, heap, and network than many small single-service lookups.

### 6.3. Sizing Remaining Capacity Under Failure

Let `C_slo` be the requests/second one Pod can serve while still meeting SLO, with the measured data shape and resources. Let `F` be the expected number of Pods that may fail simultaneously.

Preliminary capacity condition:

~~~text
(R - F) × C_slo >= Q_peak
~~~

Or:

~~~text
R >= ceil(Q_peak / C_slo) + F
~~~

For example, a hypothetical measurement gives `C_slo = 120 requests/second` and needs to sustain `Q_peak = 300 requests/second` when losing one Pod:

~~~text
R >= ceil(300 / 120) + 1
R >= 4
~~~

In this example, the two replicas from the earlier manifest are insufficient to meet the requirement at the stated peak load. Adjust baseline replicas, resources, or load demand before considering the design adequate.

The calculation assumes load is distributed fairly evenly with no other shared bottlenecks. With skewed connections, varying payloads, or Kubernetes API issues, re-measure rather than relying solely on the formula.

## 7. Horizontal Scaling Has Limits and Data Replication Costs

Adding Pods can distribute HTTP load, yet each replica may need to hold discovery data for the same scope. Therefore, total system memory usually does not drop by dividing endpoints evenly across replicas.

A preliminary capacity model:

~~~text
M_per_Pod ≈ M_jvm_base + M_catalog + M_request_handling

M_total ≈ R × M_per_Pod
~~~

This is a planning model, not an internal formula of Spring Cloud Kubernetes. Measure heap, off-heap memory, connection buffers, and GC behavior on the actual image.

Replicas can also generate additional Kubernetes API read/sync work. Do not assume one `/apps` request equals one API request, nor assume doubling Pods has zero effect on the API server.

Optimization levers carry different trade-offs:

| Adjustment | Potential benefit | Trade-off |
| --- | --- | --- |
| Narrow namespaces or Service set | Reduces data to discover and serve | Clients see only the selected scope |
| Add replicas | Distributes HTTP load, adds redundancy | Extra JVMs, caches, connections, and startup work |
| Increase CPU/memory per Pod | Reduces processing bottlenecks or GC pressure if that is the cause | Increases allocated resources and provisioning time |
| Client-side caching | Reduces repeated requests | Data may remain stale longer |
| Limit retries and add backoff | Reduces load amplification during errors | Some operations may fail faster |
| Trim unnecessary metadata | Can reduce payload size | Must retain metadata clients rely on |

With HTTP discovery, namespace scope and data filtering must be configured on Discovery Server, where the Kubernetes API is read. [Kubernetes DiscoveryClient configuration](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

### HPA Example

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: kubernetes-discovery
  namespace: platform
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: kubernetes-discovery
  minReplicas: 2
  maxReplicas: 6
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

HPA using CPU utilization requires appropriate resource requests and a working metrics pipeline. The `60%` target is calculated against the CPU request, not implicitly 60% of the CPU limit or the entire node. [HPA documentation](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)

The HPA example still uses a minimum of two Pods for illustration. If calculations already show four Pods are needed ready the moment peak load arrives, you cannot keep `minReplicas: 2` and assume HPA guarantees zero SLO breaches. Factor in load detection time, scheduling, JVM startup, and data synchronization.

CPU may also not be the bottleneck: catalog memory, source latency, or connection pools can dominate first. Choose additional metrics only when backed by measurements and matching metrics infrastructure.

When HPA manages replica count, avoid letting deployment tools continuously overwrite `spec.replicas` back to a fixed number. The `maxReplicas` cap must align with quotas, node capacity, and added load on the Kubernetes API.

## 8. Calculating Operational Cost Across Multiple Layers

### 8.1. Resource Cost Dedicated to the Server

Suppose an average of three replicas run for 30 days, each Pod requesting `0.25 vCPU` and `0.5 GiB`:

~~~text
Hours in period      = 30 × 24 = 720 hours

Pod-hours            = 3 × 720        = 2,160
Requested vCPU-hours = 3 × 0.25 × 720 = 540
Requested GiB-hours  = 3 × 0.5 × 720  = 1,080
~~~

These quantities help allocate or compare resources. They do not equal an actual invoice by themselves. Infrastructure may bill per node, per container resource, or via other models.

Do not double-count full node charges and converted CPU/RAM charges as two independent expenses if they represent the same underlying resources. Nor treat resource limits as the amount always consumed or always billed.

Budget extra headroom for fault tolerance, Pod surge during rollouts, and stranded capacity caused by placement constraints. Headroom is the cost of availability targets.

### 8.2. Network and Observability Costs

Items easily overlooked:

- Large catalog traffic and repeated requests.
- Cross-zone or out-of-cluster traffic if the architecture has those paths.
- Storing logs, metrics, traces, and retention windows.
- Duplicate traffic during retries or synchronized client refreshes.
- Rate limits and management overhead on Kubernetes API access.

Do not log full catalog bodies on every request just to measure load. Usually only status, latency, size, object count, and selective diagnostics are needed; large bodies inflate observability costs and obscure useful signals.

### 8.3. Human and Change Costs

| Activity | Why it arises |
| --- | --- |
| Upgrading images and aligning client/server | Prevent schema or feature-behavior drift |
| Managing namespaces and RBAC | Read scope evolves with the system |
| Managing TLS/identities if enabled | HTTP path must be operated as a network dependency |
| Adjusting capacity | Number of services, endpoints, clients, and payload sizes grow |
| On-call and alert handling | Must distinguish server, data-source, and client failures |
| Testing recovery and rollouts | Confirm redundancy still holds after changes |

A general accounting model:

~~~text
C_total =
    C_allocated_compute
  + C_network
  + C_observability
  + C_human_operations
  + C_dependencies_not_counted_above
~~~

Unit prices must come from the actual environment; this lesson assumes no vendor pricing. Compare options on the same scope and same SLO to avoid making an option look cheaper solely by dropping fault-tolerance requirements.

## 9. A Measurement Plan to Conclude from Evidence Instead of Guesswork

Execute in a test environment configured close to the target deployment. Measurements should preserve load shape, versions, namespace scope, and dataset size.

| Scenario | Observations | Passing indicators |
| --- | --- | --- |
| Baseline and peak load | p95/p99, errors, CPU, memory, GC, per-Pod distribution | Meets SLO with adequate headroom remaining |
| Loss of one server Pod | Client errors, recovery time, remaining Pod load | Stays within defined error budget |
| Loss of one node | Remaining placement and capacity | Does not lose all discovery backends |
| Rolling update | Serving Pods, cold starts, per-version data | Valid data throughout transition |
| Kubernetes API path disrupted | HTTP responses, data age, retries, source logs | Degraded behavior matches policy |
| Business endpoint changes | Timestamp change reaches each layer | Converges within chosen limit |
| Clients refresh/retry together | Load spikes and queues | Does not cause sustained overload loops |
| Catalog scale grows | Heap, payload, GC, data load time | Does not pass only on tiny datasets |

For update latency, record milestones:

~~~text
t0: change confirmed in observed Kubernetes data
t1: each server replica reflects the change
t2: client receives and uses the new list

Server latency     = t1 - t0
End-to-end latency = t2 - t0
~~~

Milestones must be measured consistently with sufficiently synchronized clocks. Do not substitute the timestamp a change command was issued for the timestamp source state actually changed without noting the offset.

When comparing replicas, normalize data by namespace, serviceId, host, and port; do not treat different array ordering as a different target set. Alert only on divergence exceeding a defined threshold to avoid noise during brief legitimate transitions.

You can inspect resources on a test cluster with read commands:

~~~sh
kubectl -n platform get deployment kubernetes-discovery
kubectl -n platform get pods -l app=kubernetes-discovery -o wide
kubectl -n platform get endpointslices -l kubernetes.io/service-name=kubernetes-discovery
kubectl -n platform get pdb kubernetes-discovery
kubectl -n platform get hpa kubernetes-discovery
kubectl -n platform top pods -l app=kubernetes-discovery
~~~

`kubectl top` requires an appropriate resource metrics source. The commands above do not replace client-side measurements; a healthy HPA or Deployment can still coincide with discovery data failing requirements.

## 10. Comparing Discovery Server Against Simpler Options

| Option | What it handles well | Operational aspects to evaluate |
| --- | --- | --- |
| Kubernetes DNS and Service | Calling an API by Service name when the app needs no instance catalog | DNS, Service, networking, and backend health |
| Direct Kubernetes API DiscoveryClient | Apps needing endpoints/metadata and reading discovery source directly | Identity, RBAC, connectivity, and resources on every app |
| HTTP DiscoveryClient via Discovery Server | Centralizing API read path, serving discovery over HTTP | Server redundancy, freshness, HTTP, capacity, and two-sided versions |

Centralizing API reads can reduce how many applications must directly manage Kubernetes access, but does not automatically reduce every cost category. A server with an overly broad scope and many clients fetching the full catalog can still consume more resources than a simpler option tailored to the actual need.

If you only need to call `catalog-api.demo.svc.cluster.local`, establish a concrete reason before adding a discovery server. If you need metadata-based instance selection, integration with Spring Cloud LoadBalancer, or HTTP discovery for many applications, the value of the intermediate layer becomes clearer.

Splitting into multiple servers by namespace group or administrative domain can shrink blast radius and payload size, but adds deployments, configuration, monitoring, and client URL selection. Treat it as an optimization only when benefits are measured and added operational overhead is accepted.

## 11. Documenting Deployment Decisions with Concrete Evidence

A concise yet sufficient evaluation record should state:

| Item | Details to finalize |
| --- | --- |
| Need | Why applications need discovery over HTTP |
| Data scope | Required namespaces, Services, and metadata |
| Targets | Request SLO, latency, freshness, and recovery time |
| Failure domains | Which Pod, node, or zone losses must be tolerated |
| Capacity | Baseline/peak load, measured `C_slo`, baseline replicas, and scaling limits |
| Degradation policy | When source or server fails, how long clients wait, fail, or serve stale data |
| Cost | Compute, headroom, network, observability, and operational effort |
| Re-evaluation triggers | When scale, SLO, versions, or namespace scope change |

Within Spring Cloud Kubernetes, ConfigMap, Secret, and Configuration Watcher can help provide or notify configuration updates, but do not replace server redundancy, capacity measurement, and catalog freshness checks. If a configuration change breaks all replicas simultaneously, adding Pods will not fix that root cause.

A design is well-founded when it demonstrates three things at once: **clients obtain satisfactory discovery data under expected failures, the system sustains target load after losing provisioned redundancy capacity, and total cost matches the value delivered by HTTP discovery**.
