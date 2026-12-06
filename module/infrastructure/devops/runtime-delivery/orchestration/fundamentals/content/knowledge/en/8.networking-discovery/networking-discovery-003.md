# Service Discovery via DNS or a Service Registry

## Why Do Workloads Need Service Discovery?

In a cluster, Pods have short lifecycles and their IP addresses can change when Pods are recreated, scheduled onto different nodes, or replaced during a rollout. If applications hardcode individual Pod IPs, a deployment or self-healing event can leave clients continuing to call invalid addresses. Therefore, workloads need a way to locate a service by a stable identity while keeping the set of currently serving instance addresses up to date.

**Service discovery** is the process by which a client finds the addresses and connection details of a service it needs to use. In Kubernetes, Services combined with internal DNS and EndpointSlices provide dynamic discovery: clients call by service name, and the cluster tracks the endpoints corresponding to matching Pods. In broader distributed systems, a service registry may store instance information for clients or proxies to look up when establishing connections.

Service discovery answers the question "where is the service and which instances exist?". It is related to, yet distinct from, load balancing, authentication, channel encryption, and access control. DNS can provide names or addresses, the Service dataplane can distribute connections, and applications and infrastructure still need to secure the communication flow.

## Stable Service Identity in Kubernetes

A Service provides a logical access point for a group of Pods. Rather than calling a Pod's IP directly, clients connect to the declared Service name and port. For example, a Service `catalog` in namespace `production` can represent multiple Pods carrying the label `app: catalog`.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: production
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Target Pods can declare a port named `http`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: production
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
      containers:
        - name: api
          image: registry.example.com/catalog:2.0.0
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /ready
              port: http
```

The Service selects Pods via `spec.selector`. The EndpointSlice controller watches the Service and matching Pods, then maintains EndpointSlices containing addresses and endpoint metadata. Unready Pods may still appear in an EndpointSlice with condition `ready: false`, but are typically not chosen by the Service dataplane for regular traffic; readiness conditions therefore affect where clients can be routed. A Service can exist even before matching Pods exist, though in that case no ready endpoints are available to receive traffic yet.

`port` is the port clients use when accessing the Service; `targetPort` is the port on the Pod endpoint. In the example, clients connect to Service port 80, while traffic is forwarded to port 8080 named `http` on the Pod. Using named ports makes Service configuration easier to read and reduces repeating port numbers across multiple manifests.

## Internal DNS in Kubernetes

Kubernetes typically deploys cluster DNS via CoreDNS. The cluster's DNS service enables Pods to resolve Service names into corresponding addresses. The default cluster domain is usually `cluster.local`, though it can be configured differently depending on the environment.

The full name of a Service follows the form:

```text
<service-name>.<namespace>.svc.<cluster-domain>
```

For the `catalog` Service in the `production` namespace, the default full name is:

```text
catalog.production.svc.cluster.local
```

Commonly used name forms:

| Name queried from a Pod | Scope and meaning |
|---|---|
| `catalog` | Short name; typically looks up the Service in the current namespace using the Pod's search domains |
| `catalog.production` | Service name in the `production` namespace |
| `catalog.production.svc` | Service name including the `svc` resource type segment |
| `catalog.production.svc.cluster.local` | Fully qualified domain name (FQDN) under the default cluster domain |

If the client and Service are in the same namespace, using the short name is usually convenient. When calling across namespaces, specify the namespace to avoid inadvertently resolving a Service with the same name in the current namespace. For configurations that need clarity across multiple environments, an FQDN explicitly identifies the connection target.

Inside a Pod, DNS configuration is typically set up by kubelet to query the cluster DNS service and append search domains corresponding to the namespace. Thus, a short-name query may be tried across multiple search suffixes. Exact resolution behavior depends on `dnsPolicy`, `dnsConfig`, cluster domain, and the container's resolver configuration.

## What Does DNS Return for Each Service Type?

DNS results depend on the Service type and how the Service is configured.

### ClusterIP Service

For a standard Service with a ClusterIP, an A or AAAA record query for the Service name returns the Service's virtual IP address (if the corresponding address family is supported). Clients connect to this IP; the cluster dataplane forwards the connection to an eligible endpoint. Here DNS provides a stable entry point, while connection distribution is handled by Service networking.

```bash
# Look up a Service name from inside a Pod
nslookup catalog.production.svc.cluster.local

# Another DNS tool can be used if available in the image
dig catalog.production.svc.cluster.local
```

A ClusterIP is not the IP of a specific Pod. When replicas change, the Service name and ClusterIP usually remain stable for the lifecycle of the Service; EndpointSlices update the set of target Pods behind it.

### Headless Service

When `clusterIP: None` is set, the Service becomes a headless Service. Kubernetes does not allocate a ClusterIP to represent the endpoint group. DNS can return the addresses of the matching Pod endpoints instead of a single virtual IP.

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

Headless Services are commonly used with StatefulSets or applications that need to discover individual instances. Each endpoint can resolve to its own address; clients can pick an instance themselves, maintain connections to a specific replica, or implement application-layer load distribution logic. This differs from a ClusterIP Service, where clients typically only call a single logical address.

With a StatefulSet paired with a headless Service, Pods can have stable DNS identities based on Pod name, ordinal, and Service subdomain. A common example is `database-0.database.production.svc.cluster.local`. This is useful when members have distinct identities, such as database clusters or distributed storage systems.

### SRV Records for Named Ports

If a Service declares named ports with appropriate protocols, DNS can provide SRV records so clients discover both the port and target name. For a port named `http` with protocol TCP, the query name has the form:

```text
_http._tcp.catalog.production.svc.cluster.local
```

SRV records are useful when clients need to discover service ports instead of assuming a fixed port. For headless Services, SRV records can describe specific endpoints; for ClusterIP Services, records represent the Service target according to Kubernetes DNS rules.

### ExternalName Service

`ExternalName` maps a Service name inside the cluster to an external DNS name using a CNAME record. Kubernetes does not allocate a ClusterIP or proxy traffic for this Service type.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-legacy
  namespace: production
spec:
  type: ExternalName
  externalName: payments.example.net
```

Clients in the `production` namespace can access `payments-legacy.production.svc.cluster.local`; DNS returns a CNAME pointing to `payments.example.net`. Actual connectivity to the external system still depends on external DNS, network routing, firewalls, and TLS. `ExternalName` does not replace a proxy or load balancer when network-layer traffic handling is required.

## From Service to EndpointSlice: Updating Serving Instances

The Service selector identifies the Pod group by label. The EndpointSlice controller watches related objects and updates EndpointSlices when Pods are created, deleted, relabeled, change addresses, or change readiness. Endpoints can carry conditions such as `ready`, `serving`, and `terminating`, helping the dataplane know whether an endpoint is eligible to receive traffic or is in the process of terminating.

```mermaid
flowchart TD
    A[Client calls catalog.production.svc.cluster.local] --> B[CoreDNS resolves Service name]
    B --> C[Service ClusterIP]
    C --> D[Service dataplane]
    D --> E[EndpointSlice]
    E --> F[Pod catalog-1 Ready]
    E --> G[Pod catalog-2 Ready]
    E --> H[Pod catalog-3 Ready]
    I[Deployment / Pod changes] --> J[Service selector and EndpointSlice controller]
    J --> E
```

EndpointSlice is an endpoint data source that scales better than the legacy Endpoints model when a Service has many target addresses. Operators can inspect them with:

```bash
kubectl get service catalog -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog
kubectl describe service catalog -n production
```

If a Service has no selector, Kubernetes does not automatically match Pods to generate endpoints from a selector. In this case, a separately managed EndpointSlice or an external controller can provide target addresses. This approach works when a Service represents an external system or non-Pod backends, but requires deliberate management of address updates and endpoint states.

## DNS Is Name Discovery, Not a Guarantee of Successful Connection

DNS helps clients find addresses, but successful name resolution does not guarantee the target application is functioning. The following steps can be distinguished:

1. **Name resolution:** the resolver looks up DNS records and obtains an IP or CNAME.
2. **Network connectivity:** whether the client can route to the target IP and port.
3. **Endpoint selection:** the Service dataplane or client picks an instance from the endpoint set.
4. **Session establishment:** whether TCP, TLS, or the application protocol completes its handshake.
5. **Request processing:** whether the application has the capacity and authorization to handle the request.

Failures at each step require different diagnostics. `NXDOMAIN` may indicate an incorrect Service name or namespace; DNS timeouts may point to CoreDNS, network policies, or resolver configuration; DNS returning the right IP while connections are refused may be due to Service port, targetPort, endpoints, or an application not listening. Successful connections with failing requests may stem from application configuration, dependencies, or access permissions.

DNS caching also affects how quickly changes are observed. Resolvers, client libraries, or applications may cache results for a period of time. When endpoints change, clients may keep using stale results until the cache expires or is refreshed. Do not assume every client re-queries DNS on every request; examine TTLs, cache policies, and how connection libraries manage addresses.

## Service Registry Mechanisms

In some distributed systems, each service instance needs to register its information in a centralized registry (service registry). This information typically includes service name, address, port, version, deployment zone, metadata, and health status. Clients or proxies query the registry to find available instances.

The registration lifecycle typically involves these steps:

1. **Instance initialization:** the application or agent learns the address and port on which the instance will serve.
2. **Registration:** the instance sends its information to the registry with the service identity and required metadata.
3. **Health check or heartbeat:** the registry or agent checks whether the instance is still active; the instance may send periodic heartbeats to renew registration.
4. **Discovery:** clients query the registry by service name and receive a list of valid instances.
5. **Deregistration:** when the instance shuts down gracefully, it or the agent removes the registration so clients stop selecting that instance.
6. **Expiration or eviction:** if an instance dies abruptly without deregistering, TTLs or health checks help the registry detect stale registrations and remove them from the healthy list.

A service registry must handle concurrent updates, sudden instance failures, duplicate registrations, client-side caching, network partitions, and the availability of the registry itself. If the registry goes down, the system may continue serving via stale caches, yet fail to discover new instances or evict failed ones promptly. Registries are therefore typically deployed with high availability and clear TTL/health-check mechanisms.

## Discovery Patterns Using a Service Registry

There are two common ways to distribute registry results:

| Pattern | How it works | Advantages and trade-offs |
|---|---|---|
| Client-side discovery | Client queries the registry, receives a list of instances, and selects an address to call | Client controls selection and can use zone- or load-aware algorithms; every client must integrate discovery, caching, and load balancing libraries |
| Server-side discovery | Client calls a stable name/address of a proxy or load balancer; the proxy queries the registry or receives endpoint lists and chooses an instance | Simpler clients; the proxy becomes a critical component requiring scaling, monitoring, and high availability |

Some ecosystems use registries such as Consul or Eureka to store dynamic instances. DNS can also serve as a discovery interface if the registry updates DNS records or provides a DNS API; in that case clients still must handle TTLs, caching, and address changes.

A service registry does not necessarily have to be managed by the application itself. In Kubernetes, Services and EndpointSlices together with controllers already handle most endpoint registration and updates for workloads managed via label selectors. Users declare Services and Pods; Kubernetes automatically updates endpoint lists as Pod lifecycles change. Adding a separate registry only makes sense when multi-cluster federation, multi-platform support, non-Kubernetes discovery, rich metadata, or specific client-side patterns beyond Service DNS are needed.

## Comparing DNS-Based Discovery and Registry-Based Discovery

| Criterion | DNS-based discovery | Registry-based discovery |
|---|---|---|
| Identity | Stable DNS name, typically by service and namespace | Logical name or service ID in the registry |
| Result | IP, CNAME, or SRV records | List of instances and metadata |
| Updates | DNS controller or DNS provider updates records; clients are affected by TTL/cache | Instance/agent registration, heartbeats, health checks, and deregistration |
| Endpoint selection | Can be performed by Service dataplane, resolver, or client depending on architecture | Client or proxy typically picks an instance from the list |
| Metadata | Limited to DNS record types | Can contain rich version, zone, tag, weight, and status attributes |
| Integration | Broadly supported by operating systems and networking libraries | Requires APIs, agents, or libraries compatible with the registry |
| Operations | Requires ensuring proper DNS, TTLs, and caching | Requires operating the registry, health checks, security, and high availability |

DNS is typically suitable when applications just need to look up a stable name and let Services or network infrastructure handle endpoints. A registry fits when clients need rich instance metadata, attribute-based endpoint selection, or cross-environment discovery. Both approaches can be combined: a registry manages instances and publishes results via DNS or proxies.

## How Do DNS and Service Discovery Work Together in Kubernetes?

In Kubernetes, a typical service call flow proceeds as follows:

1. An application in a Pod calls `catalog.production.svc.cluster.local`.
2. The resolver inside the container sends a query to the cluster DNS service per the Pod configuration.
3. CoreDNS looks up the Service information and returns the ClusterIP (for a standard Service) or endpoint addresses (for a headless Service).
4. If the client calls the ClusterIP, the Service dataplane forwards the connection to an eligible endpoint in the EndpointSlice.
5. The target Pod receives the connection and processes the request.
6. When new Pods become Ready or old Pods terminate, the controller updates the EndpointSlice; subsequent connections use the updated endpoint set once components observe the changes.

Services provide stable names and entry points, DNS resolves names, EndpointSlices describe target instances, and the dataplane forwards traffic. Separating these responsibilities frees applications from tracking Pod IPs when using the standard Service model.

## Troubleshooting DNS and Services During Incidents

When an application fails to call a service, determine whether the error lies in name resolution, endpoints, or the network path. You can use a temporary diagnostic Pod equipped with DNS and networking tools in a test environment:

```bash
# View Service and ClusterIP
kubectl get svc catalog -n production -o wide

# View EndpointSlices created for the Service
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog -o wide

# View target Pods and readiness status
kubectl get pods -n production -l app=catalog -o wide

# View DNS configuration of an application Pod
kubectl exec -n production deploy/checkout -- cat /etc/resolv.conf

# Resolve a name from a Pod with nslookup available
kubectl exec -n production deploy/checkout -- nslookup catalog
```

If the application image lacks `nslookup`, `dig`, `curl`, or `nc`, use an organization-approved diagnostic image in an appropriate environment. Do not arbitrarily install tools into production containers just for a one-off check.

| Symptom | What to check |
|---|---|
| Name cannot be resolved | Service name, namespace, cluster domain, `/etc/resolv.conf`, DNS policy, CoreDNS Pods, and DNS Service |
| Name resolves to ClusterIP but connection times out | Service port/targetPort, EndpointSlice, CNI, NetworkPolicy, dataplane, and firewalls |
| ClusterIP exists but there are no endpoints | Service selector, Pod labels, readiness conditions, and EndpointSlice controller |
| Headless Service does not return expected addresses | Selector, endpoint status, namespace, topology, and `publishNotReadyAddresses` if configured |
| Only some clients see stale addresses | Client DNS cache, TTL, connection pools, and record update timing |
| ExternalName resolves but cannot connect | External DNS, egress routing, firewalls, TLS, and CNAME target |

Notes when inspecting:

- DNS records may resolve properly while the Service has no Ready endpoints.
- `kubectl get endpoints` may still show the legacy compatibility object, but EndpointSlice is the API to use for observing modern endpoint sets.
- NetworkPolicy can block DNS access or connections to target Pods; inspect namespace ingress/egress policies.
- `publishNotReadyAddresses` can expose unready endpoints for certain peer discovery patterns, but must be used deliberately because clients may connect to instances that are not ready.
- DNS caching and long-lived TCP connections mean endpoint updates do not necessarily sever already established connections immediately.

## Discovery Security and Reliability

Service names and endpoint addresses are generally not secrets, yet discovering a service does not mean a client is authorized to access it. RBAC controls who can read or modify Kubernetes objects; NetworkPolicy and firewalls control network flows; TLS or mTLS authenticates peers and encrypts data; application authentication mechanisms protect APIs.

With a standalone service registry, authenticate clients registering and querying, enforce authorization per namespace or tenant, protect sensitive metadata, encrypt connections, and audit changes. Untrusted instances should not be allowed to arbitrarily register under critical service names. Health checks must also reflect real serving capacity; checking only whether a process is alive can keep a broken instance in the discovery list.

Reliability depends on both DNS/registry and client behavior. Clients should set timeouts, bound retries, apply jittered backoff, and handle empty endpoint lists or stale addresses. Proxies or load balancers must evict unhealthy endpoints and avoid sending all traffic to a single instance. Monitor DNS error rates, query latency, Ready endpoint counts, connection errors, and request distribution across instances.

## Choosing the Right Discovery Mechanism

For workloads inside the same Kubernetes cluster, Service DNS is usually the default choice because names are stable, EndpointSlices are updated automatically, and applications do not need custom registry integration. Use ClusterIP when clients only need one logical entry point; use a headless Service when discovering individual endpoints or stable Pod identities is needed; use ExternalName when mapping a Service name to an external DNS name without proxying.

Choose a service registry when the system must discover instances across multiple clusters or platforms, needs rich metadata for zone/version-aware client selection, or requires a client-side discovery pattern. Before introducing a registry, define who registers and deregisters, how health checks work, how caches are refreshed, how APIs are secured, and what happens if the registry loses connectivity.

In container orchestration, discovery bridges workloads with changing lifecycles and applications needing a stable communication target. Understanding how DNS, Services, EndpointSlices, and registries coordinate helps operators design resilient connectivity, diagnose failures at the right layer, and maintain communication as Pods scale, are replaced, or move across the cluster.
