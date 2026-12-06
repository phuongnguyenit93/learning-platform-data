# Distinguishing a Service's Logical Address from Active Endpoint Addresses

## 1. Two Address Types Solving Two Different Needs

In a Kubernetes cluster, applications calling a service typically need a stable address, whereas the Pods executing that service may be continuously created, deleted, replaced, or moved across nodes. If clients had to store individual Pod IPs themselves, every rollout or self-healing event could render client configuration stale.

Kubernetes solves this problem by separating the **logical address of a Service** from the **actual active endpoint addresses**:

- **Logical address (service address):** the DNS name and, for a ClusterIP Service, the stable virtual IP address that clients use to call a service. This address represents the service and hides changes to backend Pods behind it.
- **Endpoint address:** the IP address and port of each backend eligible to receive traffic at a given point in time, typically a Pod IP together with a target port. These addresses can change when Pods are created, deleted, replaced, or transition to an unready state.

For example, a client calls `orders.production.svc.cluster.local:80`. This DNS name resolves to the ClusterIP of the `orders` Service. The cluster's traffic-forwarding mechanism picks an eligible endpoint, such as `10.244.2.17:8080` or `10.244.3.21:8080`. The client keeps the same Service address while the list of backend Pods behind it can change.

The flow can be visualized as follows:

```mermaid
flowchart LR
    C[In-cluster client] -->|orders.production.svc:80| DNS[Cluster DNS]
    DNS -->|ClusterIP 10.96.40.12| S[Service orders]
    S --> DP[Service data path]
    DP --> E1[Endpoint 10.244.2.17:8080]
    DP --> E2[Endpoint 10.244.3.21:8080]
    DP --> E3[Endpoint 10.244.4.8:8080]
    E1 --> P1[Pod orders A]
    E2 --> P2[Pod orders B]
    E3 --> P3[Pod orders C]
```

The Service address is the stable call target. An endpoint is a destination that the data path can select to handle a connection or traffic flow. A Service is not a process or a container listening on the ClusterIP; it is an API abstraction realized by DNS and the cluster's forwarding mechanism.

## 2. How Does a Service Provide a Logical Address?

A Service is a Kubernetes API object describing a group of backends and how clients access that group. For a standard `ClusterIP` Service, the control plane allocates a virtual IP from the Service CIDR range. This IP remains stable for the lifecycle of the Service, even when backend Pods change.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Important fields:

| Field | Role |
|---|---|
| `metadata.name` and `namespace` | Forms the Service name within a namespace scope |
| `spec.type` | Selects how the service is exposed, such as ClusterIP, NodePort, or LoadBalancer |
| `spec.clusterIP` | Virtual IP allocated to a ClusterIP Service |
| `spec.selector` | Selects backend Pods by label |
| `spec.ports[].port` | Port clients call on the Service |
| `spec.ports[].targetPort` | Destination port on the endpoint/Pod |
| `spec.ports[].protocol` | Protocol, defaulting to TCP if unspecified |

In the example, clients call port 80 on the Service. The Service forwards traffic to the port named `http` on matching Pods; if the container declares the port named `http` as 8080, endpoints will use port 8080. `containerPort` in the Pod template declares and names ports for reference, though it does not open firewalls or create a Service on its own.

### Service DNS Name

Cluster DNS, typically implemented with CoreDNS, creates records for Services. The full name usually takes the form:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

For the example above:

```text
orders.production.svc.cluster.local
```

Clients in the same namespace can typically use the short name `orders`; clients in other namespaces can use `orders.production` or the full name. The cluster domain may be configured to something other than `cluster.local`, so use the cluster's actual domain.

For a standard ClusterIP Service, DNS returns the ClusterIP address. Clients do not need to know which Pod IPs exist. This virtual IP address is typically handled by kube-proxy or an equivalent data path mechanism provided by the networking platform.

## 3. Endpoints and EndpointSlices Hold Actual Backend Addresses

The Service selector identifies the Pod group by label. The EndpointSlice controller watches the Service and matching Pods, then creates or updates EndpointSlices to describe the endpoints. EndpointSlice is the API used to represent backend lists in smaller chunks and scales better than the legacy Endpoints API.

An EndpointSlice typically contains:

- `addressType`: address type, usually IPv4 or IPv6.
- `endpoints[].addresses`: endpoint IP addresses, typically Pod IPs.
- `endpoints[].conditions`: conditions such as ready, serving, and terminating.
- `ports`: endpoint port and protocol corresponding to the Service port.

Abbreviated example of an EndpointSlice generated by Kubernetes from Pods matching the selector:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abcde
  namespace: production
  labels:
    kubernetes.io/service-name: orders
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.244.2.17
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      name: orders-7b8c9d-abcde
  - addresses:
      - 10.244.3.21
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      name: orders-7b8c9d-fghij
```

This is discovery data managed by the controller; operators usually read it for diagnostics rather than manually editing EndpointSlices generated from a Service selector.

`addresses` describes the backend addresses. `ports.port` is the destination port used for endpoints in the slice. Backend addresses are usually Pod IPs, not the Service's ClusterIP and not necessarily the IP of the node running the Pod.

EndpointSlices can split an endpoint list across multiple objects. Do not assume a Service has only one EndpointSlice or only one backend IP. When diagnosing, query all EndpointSlices carrying the matching `kubernetes.io/service-name` label.

### Service Selector and Pod Labels

For the controller to automatically create endpoints, the Service selector must match labels on the Pod template. For instance, the Service has selector `app: orders`, and Pods must carry the matching label:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: example/orders:1.4.0
          ports:
            - name: http
              containerPort: 8080
```

If Pod labels do not match the selector, the Service may still exist and DNS may still resolve the ClusterIP, yet no backend endpoints are selected. This is a common cause of clients reaching the logical address without receiving responses from the application.

A Service without a selector is also valid. In that case, Kubernetes does not automatically select Pods to generate endpoints; an operator or external controller must manage appropriate EndpointSlices. This approach can be used to represent external services or non-Pod backends.

## 4. How Do Service Addresses and Endpoint Addresses Change?

The difference becomes clear when workloads roll out or self-heal:

| Event | Service address | Endpoint address |
|---|---|---|
| Adding replicas | Usually unchanged | New Pod IP added after Pod is created and eligible |
| Deleting a Pod | Usually unchanged | Pod's endpoint is removed or updates conditions during termination |
| Container inside a Pod restarts | Usually unchanged | Pod IP usually remains unchanged because the Pod object and network sandbox persist; if the network sandbox is recreated, the address may be reallocated depending on CNI |
| Pod replaced by a new object | Usually unchanged | Old endpoint removed, new endpoint added with new Pod IP |
| Rolling out a new image | Usually unchanged | Endpoints change according to progress and readiness of new/old Pods |
| Changing Service selector | Logical address usually unchanged | Endpoint set is recalculated based on the new selector |
| Deleting and recreating Service | May be assigned a different ClusterIP | Endpoints rebuilt from selected backends |

Do not store Pod IPs long-term in client configuration or application config files. Pod IPs are backend implementation details that can change when Pods are replaced. Clients should use the Service's DNS name or ClusterIP to maintain a stable logical connection.

Also recognize the bounds of stability: ClusterIP is stable for the Service's lifecycle, not a permanent static IP across object deletion and recreation. If clients outside the cluster need a long-lived public address, consider exposure mechanisms such as LoadBalancer, Ingress, or Gateway alongside external DNS.

## 5. Readiness Determines Whether an Endpoint Is Eligible for Traffic

Being listed in endpoints does not mean a Pod is definitely serving requests. EndpointSlice provides conditions to represent backend status:

- `ready`: whether the endpoint is ready to receive traffic in the way Services use standard endpoints.
- `serving`: whether the endpoint is actively serving; useful when an endpoint is terminating.
- `terminating`: whether the endpoint is terminating.

For Pods managed by the EndpointSlice controller, Pod readiness typically influences the endpoint's `ready` condition. If the readiness probe fails, the Pod may remain in phase `Running` while no longer Ready; that endpoint is usually excluded from selection for new traffic.

For example, a Deployment requests three replicas, but only two Pods pass their readiness probe. The Service still has its ClusterIP and DNS as usual, yet only two endpoints are eligible to receive traffic. Clients calling the logical address do not need to know the third Pod is unhealthy; the forwarding mechanism should only pick eligible backends.

Several points to note:

- `readinessProbe` checks a container's ability to accept traffic. It does not validate all business flows if the probe endpoint is designed too simplistically.
- `publishNotReadyAddresses: true` on a Service alters the publication behavior of unready endpoints; this option typically serves peer discovery systems needing visibility into Pods before they become Ready.
- Terminating endpoints may be represented with `terminating: true`; `ready` is usually false, while `serving` can indicate whether the endpoint is still serving.
- Updating EndpointSlices and the data path involves brief propagation latency. Applications must still handle active connections and in-flight requests during rollouts or shutdowns.

Do not simply count `Running` Pods to conclude a Service has enough backends. Inspect Pod conditions, EndpointSlice conditions, and actual requests.

## 6. Service Types and How Logical Addresses Are Exposed

Service types alter how clients reach the logical address; they do not change the principle that actual backends can be a dynamic set of endpoints.

| Service type | Logical address/entry point | Backends |
|---|---|---|
| `ClusterIP` | ClusterIP and internal DNS | Endpoints selected from EndpointSlices |
| `NodePort` | Node IP with node port, in addition to internal ClusterIP/DNS | Service endpoints |
| `LoadBalancer` | External load balancer IP or hostname, in addition to internal ClusterIP | Service endpoints, depending on cloud/provider implementation |
| `ExternalName` | DNS CNAME pointing to an external hostname | Does not create a ClusterIP or backend EndpointSlices in the standard selector-based way |

### ClusterIP

This is the default type for intra-cluster communication. Clients call the ClusterIP or DNS name. The data path forwards the connection to an eligible endpoint.

### NodePort

Kubernetes allocates a port across nodes so external clients can reach the Service. ClusterIP still exists for internal communication. Node addresses together with the node port form an additional entry point; final backends remain the Service's endpoints.

### LoadBalancer

Cloud platforms or load balancer controllers can provision an external IP/hostname. External clients call this address; traffic is forwarded to the Service and backends according to the provider's implementation. The load balancer address serves as the edge logical access point, while EndpointSlices still describe the backends behind it.

### ExternalName

`ExternalName` creates a CNAME record in cluster DNS pointing to an external hostname, such as a managed database. This Service type has no ClusterIP and does not automatically create EndpointSlices containing Pod IPs. It is a DNS alias, not a traffic-proxying mechanism via ClusterIP.

## 7. Headless Service: When DNS Returns Endpoints Instead of ClusterIP

A headless Service is declared with `clusterIP: None`. Kubernetes does not allocate a virtual ClusterIP for the Service. For a headless Service with a selector, DNS can return the addresses of matching endpoints instead of a single VIP.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: database
  namespace: production
spec:
  clusterIP: None
  selector:
    app: database
  ports:
    - name: client
      port: 5432
      targetPort: 5432
```

When a client queries `database.production.svc.cluster.local`, DNS can return multiple backend Pod addresses. The client or discovery library must handle the address list, choose an endpoint, and adapt when the list changes.

Headless Services are often useful for StatefulSets or systems needing to discover individual members. A StatefulSet can pair with a governing Service to provide stable per-Pod DNS, such as `database-0.database.production.svc.cluster.local`, while the Pod's IP address may still change after recreation.

With a headless Service, pay particular attention to DNS caching. Clients retaining DNS responses too long may keep using Pod IPs that are no longer valid. Record TTLs, runtime caches, and client retry logic must match the pace of endpoint changes.

## 8. How Does the Data Path Forward from Logical Address to Endpoint?

ClusterIP is a virtual address; how traffic is forwarded to backends depends on the cluster's network implementation. In traditional Kubernetes, kube-proxy watches Services and EndpointSlices and programs forwarding rules on nodes, such as iptables or IPVS. Some platforms use eBPF or an equivalent mechanism to replace kube-proxy.

At a high level:

1. The client opens a connection to the ClusterIP and Service port.
2. The data path on the node identifies the Service and selects an eligible endpoint.
3. The connection is forwarded to the chosen Pod IP and target port, potentially accompanied by NAT or corresponding load-balancing handling.
4. Responses return to the client through the data path and cluster networking mechanism.

Do not infer that every request passes through kube-apiserver or CoreDNS. The API server and DNS publish/maintain discovery configuration; they are not in the data path of regular application packets. The data path can continue forwarding using programmed rules even if the control plane is temporarily unavailable, depending on the platform and node state.

DNS is also not a per-request load balancer for standard ClusterIP Services. DNS typically returns the ClusterIP; Pod endpoint selection happens in the data path when connections are handled. For headless Services, DNS returns endpoint addresses and clients can choose backends themselves.

## 9. Troubleshooting When a Service Has an Address but Is Unreachable

When clients report connection errors, trace layer by layer from the logical address to backends. Do not start by swapping Pod IPs into client config, as that masks the underlying discovery issue.

### Step 1: Confirm the Service Exists and Is Configured Properly

```bash
# View Service, type, ClusterIP, and ports
kubectl get service orders -n production -o wide

# View full configuration and related events
kubectl describe service orders -n production

# View YAML stored by the API
kubectl get service orders -n production -o yaml
```

Check whether the Service has the right namespace, selector, port, targetPort, and protocol. Clients in other namespaces must specify the proper namespace. For LoadBalancer Services, check external address status and conditions published by the provider.

### Step 2: Check DNS

From a Pod with DNS tools, verify the Service name:

```bash
# Test short-name resolution within the same namespace
nslookup orders

# Test name with namespace
nslookup orders.production

# Test full name
nslookup orders.production.svc.cluster.local
```

If DNS fails to resolve, inspect CoreDNS, Pod DNS configuration, search domains, cluster domain, and network policies permitting DNS access. If DNS returns the expected ClusterIP, that only confirms name discovery; it does not prove endpoints or the data path are working.

### Step 3: Check EndpointSlice

```bash
# View all EndpointSlices belonging to Service orders
kubectl get endpointslices \
  -n production \
  -l kubernetes.io/service-name=orders \
  -o wide

# View full addresses, ports, and conditions
kubectl get endpointslices \
  -n production \
  -l kubernetes.io/service-name=orders \
  -o yaml

# View Pod labels and readiness
kubectl get pods -n production -l app=orders -o wide
```

If the Service has a selector yet has no endpoints, check:

- Does the Service selector match the actual Pod labels?
- Do the Pods exist in the right namespace?
- Are Pods Ready or excluded from the ready endpoint set?
- Are Pods terminating or marked non-serving?
- Does `targetPort` reference the correct port name and container port?

If the Service has no selector, verify whether separately managed EndpointSlices exist, carry the exact `kubernetes.io/service-name` label, and specify the right address type, port, and backend addresses.

### Step 4: Test Connectivity to Endpoints

Once you know a Pod IP and target port, try testing connectivity directly from a diagnostic Pod in the same network context. If direct endpoint access also fails, investigate the application, container port, NetworkPolicy, CNI, and inter-node path. If direct endpoint access works while the Service IP fails, focus on kube-proxy or the equivalent data path, node rules, Service CIDR, and EndpointSlice synchronization state.

### Step 5: Check Application and Readiness

Review Pod logs, restart counts, probes, and metrics. An application might be listening on `127.0.0.1` instead of `0.0.0.0`, preventing connections from other Pods from reaching it. The actual listening port might not match `targetPort`, or the process might not be ready yet despite the container being Running.

## 10. Common Failure Patterns and Isolation

| Symptom | Possible cause | Where to check first |
|---|---|---|
| DNS cannot find the Service | Wrong name/namespace, CoreDNS, or DNS config error | `kubectl get svc`, DNS queries, CoreDNS logs |
| DNS returns ClusterIP but connection times out | No Ready endpoints, data path or NetworkPolicy blocking | EndpointSlice, Pod conditions, network policies, kube-proxy/eBPF |
| Service has ClusterIP but no endpoints | Selector mismatch, Pods not Ready, no Pods, or selectorless Service missing EndpointSlice | Service selector, Pod labels, EndpointSlice |
| Endpoints exist but connection refused | Application not listening, wrong targetPort, container not ready | Pod spec, listening process/port, logs and probes |
| Some requests succeed, some fail | Partial endpoint failures or inconsistent configuration | Individual EndpointSlice endpoints, Pod logs, readiness, and rollouts |
| Clients fail using old Pod IPs after rollout | Client hardcoding or overly long endpoint caching | Client config, DNS cache, Service usage |
| Headless Service returns multiple IPs with unusable ones | Stale endpoints, readiness/termination, or client cache | EndpointSlice conditions, DNS TTL, retry logic |
| ExternalName unreachable | Target CNAME fails to resolve or network cannot reach external hostname | Client DNS, external DNS, and egress policy |

A Service having a valid logical address without eligible backends is entirely possible. Likewise, an EndpointSlice can contain addresses while the application at those endpoints fails to respond properly. Discovery provides destination information; it does not guarantee backend business quality.

## 11. Practice Scenario: Stable Service Address Across a Rollout

A `catalog` Deployment initially has two Pods:

- `10.244.1.10:8080`
- `10.244.2.14:8080`

The `catalog` Service has ClusterIP `10.96.18.30`, port 80, and targetPort 8080. Clients call `catalog.production.svc.cluster.local:80`.

During a new version rollout, Kubernetes creates new Pods and waits for readiness to succeed. During the transition:

1. Service DNS still returns ClusterIP `10.96.18.30`.
2. EndpointSlices are updated as new Pods become eligible to serve.
3. Old Pods transition to terminating and their endpoints are no longer selected for new connections according to data path conditions.
4. Once the rollout completes, EndpointSlices contain the new Pods, such as `10.244.3.7:8080` and `10.244.4.9:8080`.
5. Clients keep calling the same Service name and port 80; clients do not need to know Pod IPs changed.

If a client hardcoded `10.244.1.10`, it could continue calling the deleted old Pod. When a client calls the Service name, backend replacement is handled by Kubernetes and the data path according to the new configuration.

The operational lesson is to keep logical addresses in client configuration, monitor endpoints to understand actual backends, and design clients with appropriate timeouts/retries when endpoints change.

## 12. Design and Operational Principles

- Use DNS names or Service addresses as stable call targets for in-cluster workloads; avoid hardcoding Pod IPs.
- Declare selectors consistent with Pod template labels. After changing labels or selectors, check EndpointSlices.
- Set `port` and `targetPort` clearly; prefer consistent port names when using multiple ports or multiple containers.
- Design readiness probes that reflect traffic-serving capability. Do not let unhealthy endpoints remain selectable just because a container is Running.
- Use headless Services when clients need to discover individual members; design DNS caching, retries, and IP change handling in clients.
- For selectorless Services or external backends, explicitly manage EndpointSlices and monitor address validity.
- During rollouts, coordinate readiness, graceful termination, and client timeouts to reduce errors while endpoints change.
- Monitor both Service-level metrics and per-endpoint signals: request success rate, latency, connection errors, Ready/Serving endpoint counts, and EndpointSlice changes.

## 13. Self-Check

1. Why can a ClusterIP stay the same when backend Pods are replaced?
2. Distinguish `port` and `targetPort` in a Service. If Service port is 80 and targetPort is 8080, which port should clients call?
3. What information does an EndpointSlice provide that the Service object does not list directly?
4. A Service has a ClusterIP and DNS resolves properly, yet there are no Ready endpoints. What symptoms might clients encounter?
5. Why is a `Running` Pod not necessarily included in the ready endpoint set?
6. How does a headless Service differ from a standard ClusterIP Service in how DNS returns results?
7. When a Service has no selector, who is responsible for providing endpoints?
8. If an endpoint is directly reachable yet the ClusterIP is unreachable, which layer should you focus on checking?

**Suggested answers:**

1. ClusterIP represents the Service object and does not depend on individual Pod lifecycles; the EndpointSlice controller updates the backend list as Pods change.
2. `port` is the port clients call on the Service; `targetPort` is the destination port on the endpoint. Clients call port 80.
3. EndpointSlice lists backend addresses, address type, ports, and endpoint ready/serving/terminating conditions.
4. Clients may encounter timeouts or errors indicating no backend is available to forward to, even though DNS and ClusterIP are valid.
5. `Running` only describes the Pod phase; readiness probes, readiness gates, or termination can keep an endpoint ineligible for traffic.
6. A standard ClusterIP Service resolves DNS to a single VIP; a headless Service has no VIP and DNS can return endpoint addresses directly.
7. An operator or external controller must manage appropriate EndpointSlices.
8. Check the Service data path such as kube-proxy or eBPF, forwarding rules on nodes, Service CIDR, and EndpointSlice synchronization status.
