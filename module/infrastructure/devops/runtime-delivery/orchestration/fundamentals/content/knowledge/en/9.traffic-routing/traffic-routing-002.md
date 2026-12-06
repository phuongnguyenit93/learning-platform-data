# Role of Load Balancing Across Ready Replicas

A Kubernetes service typically runs multiple Pods to increase serving capacity and maintain availability when a replica fails. However, creating multiple Pods is not enough for applications to use them. Clients need a stable access point, the cluster needs to know which Pods can receive traffic, and the data plane must distribute connections across eligible replicas.

In Kubernetes, a Service provides a stable access address for a group of endpoints. EndpointSlice reflects the Pod addresses belonging to the service group and their readiness conditions. The cluster's data plane uses this information to forward connections to an eligible endpoint. As a result, clients do not need to track changing IP addresses of individual Pods when a Deployment scales, rolls out, or self-heals.

In the **DevOps Orchestration Fundamentals** module, learners need to understand how workloads are orchestrated through discovery, scheduling, and Pod lifecycle while ensuring traffic reaches replicas capable of serving. This lesson focuses on the role of load balancing across ready replicas, how Kubernetes forms the endpoint set, and operational caveats to keep in mind.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why a Service provides a stable access point for a set of Pods that changes over time.
- Describe the relationship between selectors, EndpointSlices, and Pod Ready conditions.
- Distinguish connection-layer load balancing from per-HTTP-request load balancing.
- Explain how kube-proxy or an equivalent data plane distributes connections to endpoints.
- Identify the effects of readiness, session affinity, long-lived connections, and topology on traffic distribution.
- Use `kubectl` to inspect endpoints and diagnose cases where a Service fails to forward traffic.

## 1. Why Load Balance Across Replicas?

Suppose a `catalog` service runs four Pods of the same application version. If a client calls a single Pod's IP directly, the client must know that IP, track when the Pod is replaced, and pick another Pod when the replica fails. This access pattern tightly couples the client to the internal lifecycle of the workload.

A Service solves this with a stable address and DNS name. Clients open connections to the Service; the cluster's data plane picks an endpoint belonging to the Service to forward traffic. When Pods are added, removed, or change Ready status, the endpoint set is updated, and new connections can be distributed across the updated list.

Load balancing provides several benefits:

- **Traffic sharing:** multiple replicas can serve concurrently instead of sending all requests to a single Pod.
- **Hiding IP changes:** clients use a stable Service address while Pods can be recreated or moved across nodes.
- **Excluding unready endpoints:** Pods not meeting serving conditions can be excluded from the endpoint set receiving normal traffic.
- **Supporting scaling:** when replica count increases, new endpoints can join connection distribution once updated.
- **Improving fault tolerance:** when a Pod is no longer eligible to serve, new traffic can be routed to the remaining endpoints.

Load balancing does not automatically make an application highly available. Pods must be distributed appropriately and have sufficient resources, accurate readiness probes, and capable dependencies. If all replicas share an overloaded database, even distribution of traffic across Pods will not resolve that bottleneck.

## 2. Service Creates a Stable Access Point

A standard `ClusterIP` Service provides a virtual IP address inside the cluster. Internal DNS typically creates a name such as `catalog.shop.svc.cluster.local` for the `catalog` Service in the `shop` namespace; clients can use shorter names when in the same namespace and permitted by DNS configuration.

Example Service selecting Pods with label `app: catalog`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
```

In this configuration:

- `port: 80` is the port clients use when calling the Service.
- `targetPort: 8080` is the target port on the Pod endpoint.
- `selector` identifies the group of Pods the Service watches.
- `ClusterIP` is a stable address within the cluster network scope.

A Service does not launch Pods and does not directly inspect business logic. It defines how to identify a group of endpoints and provides an access point. Kubernetes controllers and the data plane work together to turn that definition into traffic paths.

A Service can be exposed in different ways. `ClusterIP` serves internal communication; `NodePort` opens a port on nodes; `LoadBalancer` requests infrastructure integration to provision an external load balancer. Regardless of the exposure method, the Service can still use the endpoint set generated from its selector to forward traffic to Pods.

## 3. EndpointSlice and the List of Replicas Eligible for Traffic

When a Service has a selector, the EndpointSlice controller watches matching Pods and creates or updates **EndpointSlices**. EndpointSlices store endpoint information such as IP addresses, ports, nodes, and conditions related to serving status.

An endpoint can carry key conditions:

- `ready`: whether the endpoint is considered ready to receive normal traffic.
- `serving`: whether the endpoint is currently serving; useful for distinguishing serving state from termination.
- `terminating`: whether the endpoint is in the process of terminating.

Normally, a Pod becomes Ready only after its required containers are running and its readiness probe succeeds. The EndpointSlice controller reflects that status so the data plane can select eligible endpoints. Pods that are not Ready are generally not used for normal Service traffic.

```mermaid
flowchart TD
    A[Pod labels and status] --> B[Service selector]
    B --> C[EndpointSlice controller]
    C --> D[EndpointSlice: IP, port, conditions]
    D --> E[Cluster dataplane]
    F[Client] --> G[Service ClusterIP and port]
    G --> E
    E --> H[Endpoint Pod Ready 1]
    E --> I[Endpoint Pod Ready 2]
    E --> J[Endpoint Pod Ready 3]
```

If a Service has no selector, Kubernetes does not automatically search for Pods by label. Operators or another controller must manage the corresponding EndpointSlices/endpoints. This pattern can represent services outside the cluster, but endpoint addresses and lifecycles must be managed separately.

### Readiness Determines Whether a Replica Participates in Serving

A readiness probe checks whether an application container is capable of receiving traffic. For example, an application may have opened its listening port but not yet finished loading caches or establishing connections to required dependencies. The readiness endpoint should return success only when the application can genuinely handle requests.

Example configuration in a Pod template:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
```

When the probe fails, the Pod may remain in the `Running` phase, while its `Ready` condition becomes false. The corresponding endpoint is typically excluded from new traffic through a standard Service. When the probe succeeds again, the endpoint can rejoin serving.

Readiness must accurately reflect serving capability. If the probe is too simplistic, a Pod may be marked Ready before the application can actually process requests. If the probe is too strict or depends on an unstable service, multiple Pods may be removed from endpoints simultaneously, causing an outage even though the processes are still running.

A readiness probe is also not a per-request check. It is a periodic signal for Kubernetes to update readiness state. Applications still need to handle per-request errors, timeouts, and dependencies at runtime.

## 4. How Does the Data Plane Distribute Connections?

When a client connects to a Service's ClusterIP and port, the data plane on the node forwards the connection to a corresponding endpoint. In traditional Kubernetes setups, kube-proxy watches Services and EndpointSlices and programs forwarding rules on nodes. Implementations can use iptables or IPVS; some clusters use an eBPF-based data plane or another networking solution instead of kube-proxy.

At a high level, a connection follows this path:

1. The client resolves the Service name via DNS or uses a known ClusterIP.
2. The client opens a connection to the ClusterIP and Service port.
3. The data plane looks up the Service rules and eligible endpoint set.
4. An endpoint is chosen; the destination address is translated to the Pod IP and target port.
5. Packets traverse the cluster network to the node hosting the destination Pod.
6. The Pod receives the connection and the application processes the request.

```mermaid
sequenceDiagram
    participant C as Client Pod
    participant S as Service ClusterIP
    participant D as Dataplane
    participant P1 as Pod catalog-1
    participant P2 as Pod catalog-2
    C->>S: TCP connection to port 80
    S->>D: Forward according to Service rules
    D->>P2: Select endpoint and send to port 8080
    P2-->>C: Response over the connection
```

The key takeaway is that the Service abstraction does not require every cluster to use the same data plane implementation. Operators need to know whether their cluster uses kube-proxy, eBPF, or another solution when investigating packet paths.

## 5. Load Balancing Does Not Mean Even Distribution per Request

A standard Service distributes connections according to the data plane's mechanism, typically at the network or transport layer. In many configurations, an endpoint is chosen when a new connection is established; subsequent packets belonging to the same connection continue going to the same endpoint via connection tracking or an equivalent mechanism.

This has several consequences:

- A single long-lived TCP connection can send thousands of HTTP requests to the same Pod.
- A client opening multiple connections can be distributed across multiple Pods, but each Pod will not necessarily receive the exact same number of requests.
- Some connections have longer processing times or higher traffic volume, so an equal number of connections does not guarantee equal CPU or request load.
- When endpoints change, existing connections are not necessarily moved to another Pod. Current connections may continue, time out, or close depending on state and implementation.

Therefore, if the requirement is to distribute individual HTTP requests based on latency, current load, or weights, a simple L4 Service may not suffice. An L7 proxy or ingress/gateway capable of understanding HTTP, performing health checks, controlled retries, circuit breaking, or weighted routing may be required. These capabilities depend on the specific product and gateway configuration.

Do not assume default load balancing is always perfect round-robin. Algorithms and distribution characteristics depend on the data plane. Even when endpoint selection appears balanced, connection reuse and processing time differences still cause actual load to skew.

## 6. Session Affinity and Its Impact on Distribution

Some applications store session state locally in Pod memory. If a subsequent request from the same client reaches a different Pod, the application may not find the session. A more resilient design is to store sessions in a shared store or use tokens/stateless sessions. However, Kubernetes Services offer `sessionAffinity: ClientIP` to pin connections from the same client address to the same endpoint for a period of time.

Example:

```yaml
spec:
  selector:
    app: catalog
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
  ports:
    - port: 80
      targetPort: 8080
```

Session affinity can help legacy applications maintain session continuity, but it reduces distribution evenness. Many users behind the same NAT or proxy may appear under a single client address, concentrating traffic onto one endpoint. Affinity also does not guarantee that session data survives when a Pod is replaced.

For applications requiring scalability and self-healing, prefer storing session state in a shared system or designing stateless requests. Enable affinity only with a specific reason and after measuring its impact on load distribution.

## 7. Topology and Endpoint Location

In multi-node or multi-zone clusters, endpoints may be network-close to or far from the client. Routing to nearby endpoints can reduce latency and cross-zone traffic, but strictly preferring local endpoints can turn a zone with fewer replicas or heavy load into a hotspot.

Kubernetes provides mechanisms to support topology-aware distribution, such as topology-aware routing/hints or traffic distribution settings depending on version and data plane. Configurations can direct clients to endpoints in the same zone when appropriate, though behavior depends on endpoint counts, topology, and cluster policies. If conditions are not met, the data plane can fall back to endpoints in other zones to maintain availability.

Additionally, Services support `internalTrafficPolicy: Local` to restrict internal traffic to endpoints on the same node, while `externalTrafficPolicy: Local` can preserve the client source IP when receiving traffic via `NodePort` or `LoadBalancer`, depending on the path. These options alter the eligible endpoint set and can cause loss of service if a node receiving traffic has no local endpoint. Use them only after designing Pod placement and health checks appropriately.

## 8. Load Balancing During Rollouts and Self-Healing

When a Deployment updates its version, the controller creates new Pods according to the rollout strategy. New Pods should receive traffic only after their readiness probes succeed and endpoints are updated. Old Pods are marked terminating and excluded from the eligible endpoint set as termination proceeds.

General sequence:

1. The Deployment controller creates new Pods.
2. New Pods are scheduled and containers start.
3. Readiness probes confirm the new Pods can serve.
4. EndpointSlice reflects the new endpoints eligible to receive traffic.
5. The Deployment continues scaling down old Pods per the update strategy.
6. Old Pods terminate within the grace period; the application should stop accepting new requests and finish in-flight requests if possible.

When a Pod is no longer Ready, its endpoint typically stops receiving new connections. If a Pod is deleted, EndpointSlice is updated to remove that endpoint. The workload controller can create a replacement Pod; once the new Pod becomes Ready, the new endpoint joins distribution.

`terminationGracePeriodSeconds` and graceful shutdown must be designed together with readiness. When shutting down begins, the application should stop accepting new requests, finish in-flight requests within the allowed time, and then exit. If the process exits immediately or the endpoint is removed too late, clients can experience errors during rollouts.

## 9. Complete Example: Deployment and Service

The following manifest creates three replicas of the `catalog` service and a Service selecting them. The readiness probe marks a Pod ready only when `/readyz` responds successfully.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  labels:
    app: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Apply and verify:

```bash
kubectl apply -f catalog.yaml
kubectl rollout status deployment/catalog
kubectl get pods -l app=catalog -o wide
kubectl get service catalog
kubectl get endpointslice -l kubernetes.io/service-name=catalog
```

When all three Pods are Ready, the EndpointSlice will normally contain three eligible endpoints. If one Pod loses readiness, its endpoint condition changes and the data plane updates paths for new connections. When scaling the Deployment to five replicas, the controller creates additional Pods; new endpoints join only after meeting the Ready condition.

## 10. Diagnosing When a Service Does Not Distribute Traffic as Expected

Inspect in order from the Service definition down to Pods and the data plane:

| Symptom | Possible cause | Check |
|---|---|---|
| Service has a ClusterIP but no endpoints | Selector does not match Pod labels, Pods do not exist, or Pods are not Ready | `kubectl describe service`, `kubectl get pods --show-labels`, EndpointSlice |
| EndpointSlice has addresses but not Ready | Readiness probe failing or Pod terminating | `kubectl describe pod`, container logs, and endpoint conditions |
| Some Pods receive no traffic | Inconsistent labels, failing readiness, or topology/policy restricting endpoints | Pod labels, EndpointSlice, topology, and traffic policy |
| Requests fail during rollouts | Improper graceful shutdown, readiness reporting too early or too late | Deployment rollout, Pod events, probes, and application logs |
| Load concentrated on one Pod | Long-lived connections, session affinity, NAT, or connection-based distribution | Connection count, per-Pod request rate, Service affinity, and data plane |
| Client cannot connect to ClusterIP | NetworkPolicy, data plane, routing, or wrong `port`/`targetPort` | DNS, Service ports, EndpointSlice, CNI, and kube-proxy/eBPF logs |
| Pod is Ready yet requests still fail | Readiness does not accurately reflect serving capability or application-layer error | Check health endpoint, dependencies, and request logs |

Useful commands:

```bash
kubectl describe service catalog
kubectl get pods -l app=catalog --show-labels
kubectl get endpointslice -l kubernetes.io/service-name=catalog -o yaml
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c catalog
kubectl get events --sort-by=.lastTimestamp
```

If EndpointSlices look correct but connections still fail, continue checking the cluster data plane, CNI, network policies, firewalls, and inter-node paths. If only certain clients experience issues, check DNS caches, connection reuse, proxies/NAT, and Service affinity settings.

## 11. Principles for Designing Reliable Load Balancing

- **Use Services as stable access points:** clients should call Service names rather than retaining Pod IPs.
- **Align selectors with Pod labels:** selectors must target the right workload group and avoid label collisions with other applications.
- **Design meaningful readiness checks:** report Ready only when the application can genuinely accept requests; avoid overly shallow or overly sensitive probes.
- **Measure load by both requests and connections:** connection count alone does not fully reflect request count, processing time, or resource usage.
- **Understand your cluster's data plane:** identify whether kube-proxy, IPVS, iptables, or eBPF handles Services to diagnose accurately.
- **Be cautious with session affinity and topology:** they can improve continuity or latency but also narrow endpoint selection.
- **Coordinate readiness with graceful shutdown:** avoid sending traffic to unready Pods or allowing new requests into terminating Pods.
- **Observe individual replicas:** monitor request rate, error rate, latency, connection count, and Ready status per Pod.

A Service provides a stable access point; EndpointSlice describes endpoints and serving conditions; the data plane forwards connections to an eligible replica. When readiness, Pod placement, affinity policies, and rollout lifecycles are designed coherently, load balancing enables effective use of multiple replicas and maintains availability as workloads change.
