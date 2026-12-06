# Distinguishing Application Availability from Control Plane Availability

## 1. Two Different Questions When Evaluating a Cluster

A Kubernetes cluster can encounter a situation where the API server is unreachable, yet running applications continue to handle requests. Conversely, the Kubernetes control plane may operate normally—with `kubectl get nodes` returning all nodes—while an application stops serving because all backend Pods are not Ready or the database has failed.

This happens because **application availability** and **control plane availability** are related yet distinct properties:

- **Application availability:** whether users or dependent systems can execute business functions while meeting target success rates and latency.
- **Control plane availability:** whether Kubernetes management components can accept API requests, store cluster state, and orchestrate workloads.

The control plane creates and maintains the conditions for applications to run. Applications, in turn, serve traffic through Pods, nodes, networking, storage, and dependencies. The two layers can affect each other, but the status of one layer cannot serve as sufficient proof for the other.

## 2. The Control Plane and Data Plane Model

Kubernetes is commonly described in terms of two logical component groups:

- **Control plane:** stores desired state, serves the Kubernetes API, schedules Pods, and runs controllers to reconcile actual state.
- **Data plane:** the nodes and networking/runtime components that execute Pods, route traffic, and provide resources for workloads to operate.

Within the scope of this lesson, the application plane is the layer of applications and dependencies performing business functions on top of the data plane. Some documentation uses the term data plane with a narrower or broader scope; what matters is clearly identifying which component is being measured.

```mermaid
flowchart TB
    subgraph CP[Control plane - management and orchestration]
        API[Kubernetes API Server]
        ETCD[(etcd - cluster state)]
        SCH[Scheduler]
        CTRL[Controller Manager]
        API <--> ETCD
        SCH --> API
        CTRL --> API
    end
    subgraph DP[Data plane - workload execution]
        N1[Worker node 1\nkubelet / runtime / network]
        N2[Worker node 2\nkubelet / runtime / network]
        N3[Worker node 3\nkubelet / runtime / network]
        APP1[Application Pods]
        APP2[Application Pods]
        APP3[Application Pods]
        N1 --> APP1
        N2 --> APP2
        N3 --> APP3
    end
    API <--> N1
    API <--> N2
    API <--> N3
    APP1 <--> APP2
    APP2 <--> APP3
```

The diagram illustrates logical relationships. In many clusters, control plane components run as static Pods on control plane nodes; etcd may run on the same nodes (stacked) or on separate nodes. With managed Kubernetes, the provider may operate the control plane on behalf of users, while workloads still run on the nodes/data plane provided for the cluster.

## 3. Components Affecting Control Plane Availability

### 3.1. Kubernetes API Server

The API server is the primary entry point for the Kubernetes API. `kubectl`, controllers, the scheduler, kubelet, and other integrations send requests to the API server to read or modify resources.

If the API server is unavailable:

- Operators may be unable to run `kubectl get`, `apply`, `delete`, or other administrative operations.
- Controllers cannot read or write state through the API to continue reconciliation.
- The scheduler cannot pick up unassigned Pods or write binding results.
- Kubelet cannot receive Pod spec changes or report updated status back to the API server.
- Deployment systems, autoscalers, or operators that depend on the Kubernetes API may stall.

The API server can be deployed as multiple instances behind a load balancer. Running multiple instances reduces reliance on a single process or machine, though it still requires working endpoints, certificates, DNS, the load balancer, and connectivity to etcd.

### 3.2. etcd

etcd is the distributed key-value store that holds Kubernetes state, including resources, configuration, and metadata. The API server relies on etcd to read and write cluster state.

etcd uses quorum-based consensus. For a cluster with (N) members, quorum is:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| etcd members | Required quorum | Members that can be lost while retaining quorum |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

With three members, the cluster can still accept changes when one member fails if the remaining two members can communicate and are healthy. If quorum is lost, etcd cannot safely commit new changes, and the API server may be unable to serve operations that require reading or writing data.

Adding etcd members does not automatically increase availability. Members must be placed across independent failure domains with appropriate network latency, disk capacity, and stable I/O. Five members placed in the same power zone or rack can still fail together when that failure domain experiences an outage.

### 3.3. Scheduler and Controller Manager

The scheduler watches unassigned Pods, evaluates requests, affinity, taints/tolerations, topology, and other constraints, and selects a suitable node. If the scheduler stops running, new or replacement Pods may remain in Pending because they have not been assigned to a node; already running Pods do not stop simply because the scheduler is down.

The Controller Manager runs controllers such as the Deployment/ReplicaSet, Node, Job, and EndpointSlice controllers (depending on which controllers are deployed). If a controller stops running, existing state may continue to exist, but new reconciliation actions are delayed. For example, a deleted Pod may not be recreated, or replica changes may not take effect.

The scheduler and controller manager typically run multiple replicas using leader election so that only one instance acts as leader at a time for each functional group. Standby instances take over when the leader fails, though leader election and API reconnection still take time.

### 3.4. Other Control Plane Components

The Cloud Controller Manager integrates Kubernetes with the underlying infrastructure platform, such as managing cloud nodes, routes, or load balancers. If this component fails, operations depending on the cloud provider may slow down or fail to complete even while the API server remains operational.

Admission webhooks, API extensions, CRD controllers, and operators can also affect the handling of certain API requests. For example, a misconfigured or unreachable webhook can cause resource creation requests to time out if the failure policy and timeout are set inappropriately. Therefore, control plane availability must account for extended dependencies, not only the API server and etcd.

## 4. Application Availability Is Measured Where Users Experience It

An application is available when required functionality actually serves users or dependent systems. A Pod status of `Running` only indicates that containers have started; it does not prove that business requests succeed.

An application can be unavailable even when the control plane is healthy in cases such as:

- All replicas are NotReady or in a crash loop.
- A Service selector is incorrect or there are no Ready endpoints.
- An Ingress/API gateway cannot reach the backend.
- The database, cache, message broker, or authentication service fails.
- The application is deadlocked, exhausts its connection pool, or responds too slowly.
- Storage fails, preventing the application from reading or writing data.
- A NetworkPolicy, service mesh, or DNS causes inter-component connectivity to fail.

Conversely, if one Pod fails while other replicas continue serving, application availability may still meet its target even though one component in the cluster is degraded.

### 4.1. Defining SLIs and SLOs

To measure application availability, an appropriate Service Level Indicator (SLI) is needed. For an API, a common SLI is the ratio of valid requests handled successfully within latency bounds:

\[
Availability = \frac{\text{Successful requests}}{\text{Total valid requests}} \times 100\%
\]

The definition of a successful request must be explicit. For example, HTTP 2xx and certain 3xx responses might count as successes, while 5xx or timeouts count as failures; 4xx responses caused by invalid client input may be excluded from the denominator if that is the SLI convention. There is no single HTTP status rule that fits every product.

An SLO is the target for an SLI over a time window. For example, a service might set a monthly availability SLO of 99.9% and a p95 latency target under 300 ms. Measuring only Pod Ready or node Ready can cause operations teams to miss failures that users are actively experiencing.

### 4.2. Time-Based Availability

Under a time-based model:

\[
Availability = \frac{T_{total} - T_{downtime}}{T_{total}} \times 100\%
\]

Over a 365-day window, theoretical availability targets correspond approximately to the following maximum downtime durations:

| Availability target | Maximum downtime in 365 days |
| ---: | ---: |
| 99% | 3 days 15 hours 36 minutes |
| 99.9% | 8 hours 45 minutes 36 seconds |
| 99.95% | 4 hours 22 minutes 48 seconds |
| 99.99% | 52 minutes 34 seconds |

This is a reference conversion based on a 365-day year; actual SLOs may be calculated monthly, per request, or exclude certain events per service agreements.

## 5. What Happens When the Control Plane Is Disrupted but Applications Keep Running?

This is an important scenario for distinguishing the two types of availability. Suppose the API server and etcd temporarily cannot serve requests, while worker nodes remain healthy, containers stay running, and data plane networking is unaffected.

During that window, the following can occur:

- Running containers continue processing requests.
- Kubelet on each node continues managing assigned containers, monitoring processes, and restarting containers according to the Pod spec it already received.
- Existing network flows and Service rules already programmed on nodes generally continue to work.
- Applications continue calling dependencies as long as networking, DNS, storage, and those dependencies remain healthy.
- New operations requiring the Kubernetes API may fail or time out.
- The scheduler cannot schedule new Pods if it cannot reach the API.
- Controllers cannot perform full reconciliation, such as creating replacement Pods or updating endpoints via the API.
- Kubelet cannot report new status or receive Pod spec updates from the API server while disconnected.

This means an application can continue meeting its SLO for a period while the control plane is unavailable. However, cluster-level self-healing is degraded: if additional Pods fail, a node goes down, or scaling out is needed during the control plane outage, the system may be unable to create replacements in time.

It should not be assumed that every data plane function always continues during every control plane outage. Some network plugins, gateways, storage provisioners, or policy controllers may depend on the API server or their own control plane. Actual behavior depends on the CNI, kube-proxy/eBPF implementation, CSI driver, service mesh, and how each component caches configuration.

## 6. What Happens When the Control Plane Is Healthy but the Application Is Unavailable?

Suppose the API server, etcd, scheduler, and controller manager are operating normally. Operators can create Deployments, inspect Pods, and update configuration. However, if the application has a logic bug or an unavailable dependency, requests still fail.

For example:

1. A Deployment has three replicas and all three Pods are `Running`.
2. The readiness endpoint returns errors because the database connection pool is exhausted.
3. Pods transition to NotReady and are removed from the Service's Ready endpoints.
4. The EndpointSlice may have no Ready endpoints left.
5. The Service has no eligible backends to route requests to; clients receive errors or timeouts.
6. The control plane remains healthy because the API and controllers continue functioning normally.

In this situation, increasing the replica count may not help if the database is a shared bottleneck. You need to measure application SLIs, inspect dependencies, and identify the root cause in the right layer.

## 7. Failure Matrix: Which Layer Fails and What Is the Impact?

| Incident | Control plane availability | Application availability | Priority action |
| --- | --- | --- | --- |
| One API server instance fails, others still serve | May still meet target | Usually unchanged | Check the load balancer and replace the failed instance |
| etcd loses quorum | Severely degraded or unavailable for writes | Existing workloads may continue short-term | Restore etcd quorum, protect data, and avoid destructive actions |
| Scheduler stops | API may remain reachable, but new Pods struggle to be assigned to nodes | Running workloads can continue; replacement capacity is reduced | Restore the scheduler and monitor Pending Pods |
| Controller Manager stops | API can still serve requests | Existing workloads can run; reconciliation is degraded | Restore controllers and check desired/actual state drift |
| Entire control plane loses connectivity | Cannot administer the cluster normally | Existing traffic may continue if the data plane is healthy | Restore the control plane; monitor nodes and applications independently |
| One worker node fails | Control plane may remain healthy | May lose replicas or part of capacity | Assess Pods, node, and storage, and create replacements when safe |
| All backend Pods are NotReady | Control plane may remain healthy | Unavailable | Restore the application/dependencies and check EndpointSlices |
| Shared database fails | Control plane is usually unaffected | Multiple dependent applications may fail | Restore the database, fail over, and verify data consistency |
| CNI or node dataplane fails | Control plane may remain healthy | Pod connectivity may be disrupted | Check the network plugin, routes, policies, and specific node |

This matrix describes common tendencies. A single incident can span multiple layers—for example, etcd losing quorum at the same time a gateway or node fails. During investigation, record the actual scope of impact instead of attributing every symptom to one component.

## 8. Designing a High-Availability Control Plane

Control plane HA requires eliminating single points of failure and placing components across appropriate failure domains.

### 8.1. Multiple API Servers Behind a Load Balancer

Deploying multiple API server instances allows requests to keep being served when one instance fails. The load balancer needs appropriate health check endpoints, TLS configuration, and stable DNS. API server instances must access the same etcd cluster and have compatible configurations.

Running multiple API servers does not solve etcd quorum loss, shared DNS failures, or a load balancer that is a single point of failure. Those dependencies also require HA and testing.

### 8.2. etcd with Quorum and Failure-Domain Distribution

For etcd, an odd number of members is typically chosen to balance fault tolerance and cost. Three members can tolerate one member failure; five members can tolerate two member failures as long as the remaining nodes can communicate and satisfy quorum.

Place members on independent nodes and failure domains, use storage with stable latency, and monitor disk fsync latency, database size, leader changes, and network RTT. Take periodic etcd snapshot backups and test the restore procedure in a safe environment.

Snapshot backups do not replace a healthy quorum. When etcd loses quorum, do not arbitrarily initialize a new cluster from fragmented data; follow the disaster recovery procedure to preserve revisions and consistency.

### 8.3. Redundant Scheduler and Controller Manager

Multiple scheduler/controller manager instances can run with leader election. Monitor leader status, lease renewals, API errors, and component logs. Leader election only transfers the active role; it does not fix a failing API server or etcd cluster.

### 8.4. Distributing the Control Plane Across Failure Domains

If the infrastructure supports multiple availability zones, place control plane components and etcd across independent zones to reduce the risk of a single-zone outage taking down quorum. Account for inter-zone network latency and storage characteristics. Do not place etcd members too far apart if latency slows commits down.

### 8.5. Managed Kubernetes

With managed Kubernetes services, the provider typically operates part or all of the control plane, including the API server, etcd, and orchestration components. Users still need to understand the SLA and shared responsibility model: the provider may guarantee the control plane endpoint, but does not automatically guarantee customer applications, worker nodes, CNI, storage, databases, or ingress.

## 9. Designing Application Availability Independently of the Control Plane

Applications need fault tolerance at the workload and dependency layers:

- Run multiple replicas across different nodes and failure domains.
- Use topology spread constraints or anti-affinity to avoid concentrating all replicas on one node or zone.
- Configure readiness probes to reflect actual serving capability; avoid using liveness probes to trigger mass restarts when a dependency is temporarily slow.
- Use Services and EndpointSlices instead of hardcoding Pod IPs.
- Set sensible resource requests and reserve capacity to replace Pods when a node fails.
- Design timeouts, bounded retries, circuit breakers, and graceful degradation for dependencies.
- Protect data with replication, backups, restores, and consistency checks.
- Use PodDisruptionBudgets to control certain voluntary disruptions; understand that PDBs do not prevent node crashes or all involuntary failures.
- Ensure ingress/gateway, DNS, storage, and database HA match the application's SLO.

For example, a three-replica Deployment spread across three different nodes can continue serving when one node fails. However, if all three replicas call a single database and that database fails, application availability can still drop to 0. HA design must cover the entire request path and essential dependencies.

## 10. Control Plane and Application Availability Need Separate SLIs

Do not lump every metric into a single "cluster healthy" indicator. Each layer needs appropriate SLIs:

| Layer | Suggested SLIs/metrics | Question |
| --- | --- | --- |
| Kubernetes API | Request success ratio, API latency p95/p99, 5xx, timeouts | Can operators and controllers access the API? |
| etcd | Quorum, leader changes, proposal failures, fsync/commit latency, disk space | Is cluster state stored safely and on time? |
| Scheduler | Pending Pods over time, scheduling latency, scheduling errors | Are new Pods placed on suitable nodes? |
| Controller Manager | Reconciliation delay, workqueue depth, leader status, controller errors | Is desired state reconciled promptly? |
| Node/data plane | Node Ready, kubelet errors, runtime health, CNI errors, disk/memory pressure | Can Pods keep running and communicating? |
| Service networking | Endpoint Ready, DNS success, connection errors, packet drops | Do requests reach backends? |
| Application | Request success ratio, latency, saturation, error rate, SLO burn rate | Can users complete their workflows? |
| Dependency | Database availability, replication lag, queue age, storage latency | Do dependencies meet requirements? |

### 10.1. Measuring the Control Plane

Track Kubernetes API request success rates and latency, not just endpoint pings. An API server may respond to a health check while resource creation requests fail due to etcd or an admission webhook. For etcd, track quorum and commit capability; for the scheduler and controller manager, track leader election and processing delay.

Kubernetes health endpoints such as `/livez` and `/readyz` help verify API server health. Use the proper endpoints and access permissions; a single passing health check does not replace monitoring live requests and downstream dependencies.

### 10.2. Measuring Application Availability

Use synthetic probes or client-side checks to verify a representative business journey, such as logging in, placing an order, or reading data. Combine application metrics, logs, and distributed tracing to pinpoint the failing layer.

If you only use Pod Ready as an SLI, an application can appear healthy while returning business errors. If you only use a single synthetic probe, you may miss errors affecting only specific tenants or regions. Combine real request metrics with synthetic checks and break them down by region or tenant as appropriate.

## 11. Diagnosing by Question: Who Is Unavailable?

When an alert fires, first identify what errors users are seeing and the scope of impact. Then separate control plane, node/data plane, application, and dependencies.

### 11.1. When the Kubernetes API Is Unreachable

Check:

1. API server DNS and load balancer endpoints.
2. Health/readiness of API server instances.
3. API server connectivity to etcd and quorum status.
4. Whether an admission webhook or API extension is blocking requests.
5. Certificates, system time, network policies, and firewalls across the control plane.
6. Control plane logs and error/latency metrics.

If the API server is unavailable, `kubectl` commands may fail. Do not conclude that applications have also stopped; verify independently via client or application monitoring.

### 11.2. When Replacement Pods Are Not Created

Check Deployment/ReplicaSet desired replicas, Pending Pods, scheduler events, node allocatable resources, quotas, PVCs, and taints/tolerations. If the API server or scheduler is failing, Pod objects may exist without being assigned to a node. If a controller is failing, desired state may not yet be translated into Pod objects.

### 11.3. When Pods Are Ready but Users Still See Errors

Check Service selectors, EndpointSlices, ingress/gateway, DNS, network policies, mesh policies, and dependencies. Inspect latency, error rates, traces, and application logs. Readiness is only meaningful when the endpoint accurately reflects the serving contract defined by the application.

### 11.4. Useful Observation Commands

```bash
# Check Kubernetes API reachability
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'

# Inspect nodes and Pods
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Inspect replica counts and Deployment status
kubectl get deployments -A
kubectl describe deployment <deployment-name> -n <namespace>

# Inspect Service endpoints
kubectl get endpointslices -n <namespace> \
  -l kubernetes.io/service-name=<service-name>

# Inspect recent events
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Check API server discovery/version
kubectl version
```

API health commands require a valid kubeconfig and appropriate permissions. With managed clusters, users do not always have access to logs or metrics for etcd, the scheduler, and the controller manager; in those cases, use the dashboards or telemetry provided by the vendor.

## 12. Scenario Example: Control Plane Disruption While the API Keeps Serving

Suppose a cluster has three worker nodes, a Deployment `orders-api` running three replicas, and a Service pointing to Ready Pods. The API server temporarily becomes unreachable due to an etcd incident.

During the first few minutes:

- Existing Pods on worker nodes can continue processing requests.
- Service routing already programmed on nodes can continue forwarding traffic to known endpoints.
- Kubelet continues monitoring local processes and can restart containers based on previously received configuration.
- Operators cannot rely on `kubectl` to make changes or inspect updated state.
- If a Pod is deleted or a node is lost, controllers and the scheduler cannot complete replacement while the API is unavailable.

When the control plane recovers, components resume reading state, processing watches/events, and reconciling. A burst of backlog processing or endpoint updates may occur. Operations teams should inspect Pods, nodes, EndpointSlices, and application SLOs once the API server returns.

This scenario shows that an application can maintain higher availability than the control plane over a short window, but cluster self-healing and configuration changes are degraded. If the control plane outage lasts longer, a subsequent application or node failure can turn into real downtime.

## 13. Testing Fault Tolerance at Both Layers

HA should not be evaluated solely from architecture diagrams. Controlled drills and observation of outcomes are required:

- **Control plane:** test API server instance failover, scheduler/controller manager leader election, and losing one etcd member in a test environment.
- **Data plane:** drain a node according to procedure and verify Pod replacement, scheduling, PDBs, volume attach, and recovery time.
- **Application:** stop a Pod or slow down a dependency in a test environment and verify readiness, retries, circuit breakers, and SLOs.
- **Networking:** test DNS, CNI, gateway, and service mesh behavior when an endpoint or node is lost.
- **Disaster recovery:** practice restoring etcd snapshots and application data backups; measure actual RTO and RPO.

Do not shut down multiple etcd members simultaneously or break quorum in production just to "prove HA." Tests require a clear plan, defined failure domains, abort conditions, and rollback procedures.

RTO (*Recovery Time Objective*) is the target time to restore service after an incident. RPO (*Recovery Point Objective*) is the maximum acceptable data loss, expressed in time or data points. Control plane RTO/RPO and application RTO/RPO can differ; define separate objectives for etcd state and business data.

## 14. Common Misconceptions

1. **A healthy API server means applications are healthy:** the API server only proves that part of the control plane is working; business requests must be measured.
2. **If the API server fails, all Pods stop:** existing Pods can keep running on nodes if the runtime and data plane remain healthy.
3. **A control plane failure has no impact on applications:** existing traffic may continue, but creating new Pods, scaling, updates, and self-healing are degraded.
4. **Pod Running means the service is available:** a Pod can be NotReady, have no endpoints, or have failing dependencies.
5. **Three API servers guarantee a high-availability control plane:** etcd, load balancers, DNS, networking, and admission dependencies also need HA.
6. **Three etcd members are enough:** quorum, independent failure domains, low latency, and stable storage are also required.
7. **Managed Kubernetes guarantees the entire application:** a provider's control plane SLA does not automatically cover customer workers, storage, networking, and application dependencies.
8. **PDBs protect against node crashes:** PDBs primarily control voluntary disruptions via the Eviction API and do not prevent every unexpected failure.
9. **Restoring the control plane means restoring application data:** etcd snapshots do not replace database or business file backups.

## 15. Self-Check Questions

1. How does application availability differ from control plane availability in what they measure?
2. When the API server is unreachable, why can some Pods and Services continue serving requests?
3. Which component stores cluster state, and why does etcd require quorum?
4. How does a stopped scheduler affect running Pods versus new Pods?
5. Why does a healthy control plane not guarantee application availability?
6. How is availability affected when an API has three replicas but a single database fails?
7. What dependencies must be accounted for when designing a high-availability control plane?
8. Which SLIs/metrics should be used separately for the API server, etcd, scheduler, and applications?
9. How do control plane RTO and RPO differ from business data RTO and RPO?

Kubernetes cluster availability and application availability must be designed, measured, and rehearsed separately. The control plane ensures management and orchestration capabilities; the data plane and dependencies execute workloads and serve traffic. Only when both layers have appropriate redundancy, are observed with distinct SLIs, and have tested recovery procedures can a system sustain service across diverse failures.
