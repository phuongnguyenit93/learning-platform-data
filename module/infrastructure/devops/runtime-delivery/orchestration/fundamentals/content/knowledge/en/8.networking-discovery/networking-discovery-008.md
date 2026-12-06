# Evaluating Latency, Connection Limits, and Name Resolution Errors

A workload in Kubernetes may be running steadily yet still serve slowly or fail to call dependent services. The cause may lie in DNS resolution, the path through a Service, inter-Pod networking, connection establishment, connection pool limits, or the destination application itself. Symptoms such as timeouts, connection refused, NXDOMAIN, and elevated latency point to different failure layers; identify the right layer before changing configuration.

Service discovery provides stable names so workloads can locate services even when Pods are recreated and Pod addresses change. DNS maps names to addresses, EndpointSlices describe Service endpoints, and the cluster dataplane forwards traffic to target Pods. These mechanisms do not on their own guarantee that connections always succeed, latency stays low, or the destination application has capacity to accept more connections.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to evaluate latency stage by stage, identify connection limits across client, node, and server, and diagnose DNS and service discovery failures to operate reliable workloads.

## 1. Path of a Call Between Two Workloads

Suppose an orders application Pod calls the catalog API by Service name within the same cluster. A fresh call may pass through these steps:

1. The application asks the resolver to resolve the service name.
2. The resolver in the Pod checks its cache and may send a query to cluster DNS.
3. DNS returns the ClusterIP for a standard Service, or endpoint addresses for a headless Service.
4. The client establishes a TCP connection to the target address and port; if using HTTPS, both sides also perform a TLS handshake.
5. The cluster dataplane forwards the connection through the Service to an eligible endpoint.
6. The target Pod accepts the connection, queues the request, and executes application logic.
7. The response travels back to the client.

~~~mermaid
flowchart TD
    A["Orders Pod: calls catalog Service"] --> B["DNS resolver inside Pod"]
    B --> C["CoreDNS / cluster DNS"]
    C --> D["ClusterIP or headless Service endpoints"]
    D --> E["Service dataplane and EndpointSlice"]
    E --> F["Catalog Pod: TCP listener"]
    F --> G["Queue, app processing, and dependencies"]
    G --> H["Response back to client"]
~~~

Not every request performs a new DNS lookup and TCP/TLS handshake. Resolvers can cache DNS answers; applications can reuse connections in a connection pool. With HTTP/1.1 keep-alive or HTTP/2, many requests can traverse an already established connection. Therefore, when measuring latency, distinguish:

- **Cold request:** no cached DNS entry or reusable connection yet.
- **Warm request:** DNS is cached and/or a connection already exists.
- **Request processing time:** time the server spends processing after receiving the request.
- **End-to-end latency:** total time the client waits from sending until receiving the complete response.

A request's latency can increase at any hop. DNS is only one part of the path; scaling replicas or changing DNS servers will not fix application queues, slow databases, or exhausted connection pools.

## 2. Service Discovery and DNS in Kubernetes

### 2.1. Services Create Stable Access Names

Pods have short lifecycles. When a Pod is replaced, the new Pod may receive a different IP. If clients hardcode a Pod's IP, that configuration easily breaks during workload rollouts, scaling, or self-healing.

A Service provides a stable entry point for a group of Pods selected by a selector. For a standard Service with a ClusterIP, clients in the cluster can call it by DNS name. The full name typically has the form:

~~~text
<service-name>.<namespace>.svc.<cluster-domain>
~~~

For example, a Service named **catalog** in the **commerce** namespace has the full name:

~~~text
catalog.commerce.svc.cluster.local
~~~

The default cluster domain is usually cluster.local, though a cluster can configure another domain. Within the same namespace, clients usually only need to call **catalog**. From another namespace, use **catalog.commerce** or the full name to avoid namespace ambiguity.

A DNS name locates the Service. The Service and cluster dataplane handle forwarding connections to endpoints. A successful DNS lookup does not prove target Pods are Ready or the application is listening on the right port.

### 2.2. Service Types and Resolution Results

| Service type | What DNS typically returns | Meaning |
|---|---|---|
| ClusterIP | The Service's ClusterIP address. | Clients connect to the virtual IP; the dataplane forwards connections to endpoints. |
| Headless Service (clusterIP: None) | One or more IP addresses of matching endpoints. | Clients receive endpoint addresses directly and can pick/coordinate connections themselves. |
| ExternalName | A CNAME record pointing to an external name. | DNS alias; Kubernetes does not create a Service proxy for that target. |
| NodePort / LoadBalancer | Typically still has a DNS record pointing to the internal ClusterIP. | External exposure type does not change how in-cluster clients normally locate the Service. |

With a headless Service, clients may receive multiple Pod addresses and need strategies for endpoint selection, retries, and handling invalid addresses. DNS is not an HTTP-layer load balancer; resolvers or client libraries may pick addresses differently.

A Service can have a DNS name even when no ready endpoints exist yet. In that case the name still resolves to a ClusterIP, while connections may fail or have no serving backends. Check EndpointSlices alongside DNS.

### 2.3. EndpointSlice Reflects Service Backends

Kubernetes uses EndpointSlice to store endpoints belonging to a Service. An EndpointSlice indicates addresses, ports, topology, and endpoint conditions. Controllers update EndpointSlices when Pods are added, removed, or change relevant state.

Inspect Service and EndpointSlices:

~~~bash
kubectl get service catalog -n commerce -o wide
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=catalog -o wide
kubectl describe service catalog -n commerce
~~~

If the Service has a selector, check whether Pod labels match the selector. If the Service has no selector, endpoints may be managed separately and require checking how EndpointSlices are created.

Regarding endpoint readiness, unready endpoints are normally excluded from serving regular traffic. However, the **publishNotReadyAddresses** setting can alter endpoint publication behavior, commonly used in certain discovery models for StatefulSets. Therefore, inspect EndpointSlice conditions and Service configuration rather than merely counting Running Pods.

### 2.4. CoreDNS and Pod Resolver Configuration

In many clusters, CoreDNS provides DNS service discovery for Kubernetes. Pods are typically configured to use the cluster's DNS service via **/etc/resolv.conf**. You can view it with:

~~~bash
cat /etc/resolv.conf
~~~

Common entries:

- **nameserver:** IP address of the DNS resolver to which the Pod sends queries.
- **search:** DNS suffixes tried when a name is not fully qualified.
- **options ndots:** dot threshold used by the resolver to decide whether to try search suffixes first.

A Pod may have search paths such as:

~~~text
commerce.svc.cluster.local
svc.cluster.local
cluster.local
~~~

And may have **ndots:5** under common defaults. For external names with fewer than five dots, the resolver may try multiple search suffix variants before trying the absolute name. This can generate extra DNS queries and increase resolution time, especially when an application repeatedly looks up external names without caching.

A trailing dot can be used to represent an absolute DNS name in some resolver tools, such as **api.partner.example.**. Exact behavior depends on the DNS library used by the application.

### 2.5. Caching and DNS Record Time-to-Live

DNS records carry a TTL indicating how long an answer may be cached by resolvers. CoreDNS may cache answers; applications or runtime libraries may maintain their own caches. Some clients retain addresses longer than the TTL or do not re-resolve until creating a new connection.

This matters when target Pods are replaced:

- With a ClusterIP Service, the Service address stays stable; backends change behind the Service via EndpointSlices and the dataplane.
- With a headless Service, DNS can return Pod addresses directly; stale caches can cause clients to keep trying addresses no longer in use.
- With ExternalName or names outside the cluster, DNS TTLs and external system caching also apply.

Do not assume every client honors TTLs identically. When investigating stale DNS, examine record TTLs, resolver caches, runtime caches, and how the application reuses connections.

## 3. Evaluating Latency Stage by Stage

End-to-end latency is the sum of multiple components. A simple model:

\[
T_{total} =
T_{DNS} + T_{connect} + T_{TLS} + T_{network} +
T_{queue} + T_{processing} + T_{response}
\]

In practice, phases may overlap or be absent on a given request. For instance, an existing keep-alive connection skips a new TCP/TLS handshake; a DNS cache hit skips querying CoreDNS.

| Component | What increases latency? | Signals to observe |
|---|---|---|
| DNS lookup | Overloaded CoreDNS, packet loss, many search suffixes, slow upstream DNS. | DNS query latency, timeouts, SERVFAIL, NXDOMAIN. |
| TCP connect | SYN retransmissions, endpoint not listening, conntrack or firewall drops. | Connect time, connection timeouts, refused, retransmits. |
| TLS handshake | TLS negotiation, certificate validation, high CPU or RTT. | TLS handshake duration, certificate errors, CPU. |
| Service/network path | CNI, overlay, routing, policies, MTU, or overloaded dataplane. | Packet loss, retransmissions, network latency. |
| Server-side queue | Worker/thread pool, accept queue, or connection pool exhausted. | Queue depth, active connections, pending requests. |
| Application processing | CPU throttling, lock contention, GC, slow code or dependencies. | P95/P99 latency, CPU, memory, trace spans. |
| Database/dependency | Connection pool, slow queries, server or network limits. | DB pool wait, query duration, active sessions, errors. |

### 3.1. Measure Percentiles, Not Just Averages

Average latency can mask slow requests. Track at least:

- **P50:** experience of a typical request.
- **P95:** 95% of requests complete at or below this value.
- **P99:** reflects the slow tail, useful for spotting timeouts and queuing.
- **Error rate:** percentage of failed requests.
- **Throughput:** number of requests or transactions per unit of time.

If P50 is steady while P99 spikes sharply, only a subset of requests may be hitting contention, queuing, or retries. If both P50 and P99 rise together, there may be a broader bottleneck such as an overloaded server, slow network path, or congested dependency.

### 3.2. Allocating a Latency Budget

A request with an 800 ms deadline might allocate its budget across hops as in this example:

| Component | Example budget |
|---|---:|
| DNS on cache miss | 40 ms |
| TCP/TLS connection | 120 ms |
| Network and service routing | 40 ms |
| API queuing and processing | 250 ms |
| Database/dependency call | 250 ms |
| Serialization and response | 50 ms |
| Buffer | 50 ms |
| **Total** | **800 ms** |

This is only a planning example, not a Kubernetes default. When designing timeouts, account for the total deadline across nested calls. If service A has an 800 ms deadline and calls B, B should not run for another full 800 ms; B needs the remaining deadline or a shorter timeout.

### 3.3. Measuring DNS and HTTP Separately

From a container with appropriate tools, measure resolution time:

~~~bash
time nslookup catalog.commerce.svc.cluster.local
~~~

Measure milestones of an HTTP request with curl:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} starttransfer=%{time_starttransfer} total=%{time_total}\n' \
  http://catalog.commerce.svc.cluster.local/health
~~~

Curl's fields have distinct meanings:

- time_namelookup: name resolution time using the resolver curl relies on.
- time_connect: time to complete the TCP connection.
- time_appconnect: time to complete the TLS handshake; for non-TLS HTTP, this field is not meaningful.
- time_starttransfer: time to first byte, encompassing several preceding phases.
- time_total: total time for curl to finish receiving the response.

If repeated within the same curl invocation, certain caches or connections may be reused depending on how it is run and the protocol. To compare cold vs. warm behavior, carefully control process creation, resolver caching, and connection reuse.

## 4. Connection Limits Across Client, Node, and Server

A TCP connection consumes resources in multiple places. A system can fail even when DNS works and Pods are Ready if a connection limit is hit.

### 4.1. Application Connection Pools

Clients typically use connection pools to avoid opening a new TCP/TLS connection per request. Pools may enforce limits on:

- Maximum total connections.
- Maximum connections per host.
- Number of idle connections retained.
- Wait time to acquire a connection from the pool.
- Maximum lifetime or idle timeout of a connection.

If the pool is full, new requests wait for a connection to be returned. A common symptom is rising pool wait time even when client and server CPU are not high. Too small a pool caps throughput; too large a pool can overload servers or databases.

Distinguish **pool acquisition timeout** from **connect timeout** and **request timeout**. A request can expire while still waiting for a connection in the pool, before any TCP packet is sent.

### 4.2. Connection Counts Grow with Replica Count

Server-side limits must account for the total across all client replicas. If each Pod has a pool of at most 40 connections to the database and HPA can scale up to 15 replicas, theoretical connections can reach:

\[
40 \times 15 = 600 \text{ connections}
\]

Actual counts also depend on number of pools, database endpoints, sidecars, and idle connections. When scaling horizontally, connection counts can scale along with it. HPA increases Pods but does not automatically increase the database's max_connections or target server capacity.

Set pool max values based on the system-wide budget rather than a single Pod. A dedicated connection pooler or proxy can help manage backend session counts when the architecture warrants it.

### 4.3. File Descriptors and Sockets

Each open socket typically consumes a file descriptor in the process. If an application holds many open connections or files, it can hit the file descriptor limit of the process or container runtime environment. New socket operations may then fail even though the destination server is healthy.

Monitor:

- File descriptors in use and process limits.
- Sockets in ESTABLISHED, TIME_WAIT, SYN-SENT, and CLOSE-WAIT states.
- Leaked connections caused by applications failing to close responses or sockets.
- Threads or workers available to handle concurrent connections.

Prolonged CLOSE-WAIT often suggests the application has not closed sockets after the peer closed the connection. High TIME_WAIT counts can appear when repeatedly opening and closing short-lived connections; this is not automatically an error, but can increase port pressure and handshake overhead.

### 4.4. Ephemeral Ports and NAT

When a client opens an outbound TCP connection, the kernel typically chooses a temporary source port (ephemeral port). A tuple of source/destination addresses and ports identifies a flow. If a client creates too many short-lived connections to the same destination, ports may remain held in TIME_WAIT or be constrained by NAT/conntrack, causing new connections to fail or slow down.

Related factors:

- Ephemeral port range of the node or network namespace.
- Concurrent connections from the same source IP to the same destination tuple.
- NAT/SNAT and number of source IP addresses.
- TIME_WAIT duration and connection creation rate.
- Connection tracking table on the node or dataplane.

Connection reuse and keep-alive generally reduce new connection churn. However, long-lived connections can keep traffic pinned to one endpoint longer and do not automatically rebalance per request.

### 4.5. Conntrack and the Dataplane

Linux conntrack tracks flow state to support NAT and firewalls. When the conntrack table on a node fills up, new flows may be dropped or fail to be tracked properly. Symptoms can include intermittent connection failures, erratic timeouts, or packet drops under load.

The Kubernetes Service dataplane may be implemented by kube-proxy (iptables or IPVS depending on configuration) or an eBPF-based alternative. Specific observability and limits depend on the implementation. Do not assume every cluster uses the same mechanism.

Inspect CNI/dataplane metrics and logs, conntrack usage, packet drops, and network policies. Raising conntrack limits without addressing connection churn or leaks may merely delay an outage while increasing node memory pressure.

### 4.6. Listen Backlog and Server Accept Capacity

A server listens on a port and maintains a queue for incoming connections. If the application cannot accept fast enough or the backlog fills up, clients may experience connect timeouts or resets depending on the kernel and network path.

Common causes:

- Server lacks workers/threads to accept connections.
- Event loop blocked by synchronous code or heavy CPU processing.
- Server's internal connection pool exhausted.
- File descriptor or process limits reached.
- Pod receiving too many new connections because clients do not reuse connections.

A server may return **connection refused** if no process is listening on the address/port or a component actively rejects it. **Timeout** usually indicates no response arrived within the deadline; causes can be packet drops, routing, policies, backlog, or an overloaded server. The two errors should not be diagnosed identically.

## 5. Connection Reuse, Keep-Alive, and Load Balancing

### 5.1. Services Typically Distribute at the Connection Level

With a ClusterIP Service, the dataplane typically selects a backend when the flow/connection is established. Multiple HTTP requests sent over the same keep-alive connection can keep going to the same Pod. Thus, request counts per Pod may be uneven even when initial connections are balanced relatively evenly.

HTTP/2 allows multiplexing multiple streams over one TCP connection. This reduces open connections, yet can also cause one Pod to receive many requests over a single long-lived connection. Per-request load balancing requires an L7 mechanism such as an ingress controller or service mesh, depending on the architecture.

### 5.2. When Is Keep-Alive Helpful?

- Reduces repeated TCP handshakes.
- Reduces TLS handshakes and initial cryptographic overhead.
- Reduces connection churn, TIME_WAIT, and ephemeral port pressure.
- Improves connection pool efficiency.

However, keep-alive requires sensible timeouts. If a client holds a connection open longer than the server or proxy allows, the next request may fail on a connection already closed by the other side. Pools must evict stale connections and recreate them upon appropriate errors.

### 5.3. When Must Connections Be Closed or Recreated?

- Endpoints change or the target Pod is drained.
- Server configures a shorter idle timeout than the client.
- Certificates or TLS policies need updating.
- Connection is reset or no longer active.
- A long-lived connection skews load distribution while backends change.

Applications should handle connection errors with bounded recreation rather than infinite retries. If a request has side effects, ensure idempotency or use a request ID to prevent performing an operation twice when the client does not know how far the server processed it.

## 6. DNS Errors and How to Distinguish Them

DNS failures take several forms. Distinguishing them correctly avoids changing Services or NetworkPolicies when the fault lies in the resolver, or vice versa.

| Symptom | Meaning | Direction of investigation |
|---|---|---|
| NXDOMAIN | Resolver replies that the name does not exist. | Check spelling, namespace, Service name, cluster domain, and expected records. |
| SERVFAIL | DNS server could not complete the query. | Check CoreDNS logs, upstream DNS, plugins, recursion, and DNS Pod resources. |
| Timeout | Client did not receive a DNS response within the deadline. | Check route to DNS Service, UDP/TCP 53, NetworkPolicy, CNI, nodes, and CoreDNS capacity. |
| NOERROR with no records | Name exists in DNS but has no record matching the query type or published endpoints. | Check Service type, headless configuration, and endpoints. |
| Stale IP returned | Resolver or client cached old results, or endpoint/DNS records have not updated. | Check TTLs, caches, EndpointSlices, and how clients re-resolve. |
| Resolves yet connect times out | DNS returned an address; failure lies in the connection path or backend. | Check Service, EndpointSlice, policies, dataplane, listener, and server. |

### 6.1. NXDOMAIN: Name Does Not Exist

Common causes:

- Misspelled Service name or namespace.
- Client uses a short name from another namespace without specifying the namespace.
- Wrong cluster domain used.
- Service has not been created yet or was deleted.
- ExternalName target or external name does not exist.

Try the full name to rule out search paths:

~~~bash
nslookup catalog.commerce.svc.cluster.local
~~~

### 6.2. SERVFAIL: DNS Server Encountered an Error

SERVFAIL usually points to inspecting the DNS server side. CoreDNS may be unable to reach upstream, have misconfigured plugins, or lack resources. Inspect CoreDNS Pods and logs:

~~~bash
kubectl get pods -n kube-system -l k8s-app=kube-dns
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100
kubectl get service -n kube-system kube-dns
~~~

Label names or DNS deployment layouts may differ across clusters. Confirm the actual DNS deployment in the operating environment.

### 6.3. Timeout: Query Receives No Response

DNS typically uses UDP port 53 and can use TCP port 53 in certain cases. NetworkPolicy, firewalls, CNI, or node routing can block either path. If CoreDNS is overloaded or DNS Pods are not Ready, queries can also time out.

Do not assume every DNS query uses UDP or only UDP 53 needs to be open. Check TCP as well when needed, along with resolver metrics and logs.

### 6.4. DNS Succeeds Yet Connection Fails

When DNS returns a ClusterIP, inspect Service port/targetPort and EndpointSlices. If endpoints are empty or unready, the Service may lack serving backends. If endpoints carry addresses, check the listener inside target Pods, NetworkPolicy, dataplane, and the path from the client.

DNS only answers the question "what does this name map to?". It does not confirm "is that address accepting connections?" or "is the application replying properly?".

## 7. NetworkPolicy and Connectivity Boundaries

NetworkPolicy can control Pod ingress and egress when the CNI supports policy enforcement. An overly strict egress policy can block Pods from sending DNS queries to the DNS Service, causing applications to report name resolution failures. An ingress policy can block connections to target Pods even when Services and EndpointSlices hold valid data.

When debugging, inspect both sides:

- Does the source Pod have an egress rule for DNS and the destination service port?
- Does the target Pod have an ingress rule for traffic from the source namespace/Pod?
- Are DNS Pods permitted to receive UDP/TCP 53 from workloads?
- Are there namespace policies or cluster-level policies from another security platform?

For example, an egress policy allowing DNS to Pods labeled for DNS in kube-system and HTTPS to a group of target Pods will require selectors and ports matching the cluster. Do not copy sample selectors without confirming actual labels.

NetworkPolicy is an L3/L4 layer. It does not replace application-layer authentication, TLS, or authorization. A connection permitted by policy can still be rejected by the server due to invalid credentials, certificates, or business logic.

## 8. Sequential Diagnostic Workflow

When users report "the service is slow" or "cannot resolve name", classify the symptom and step through the following layers.

### Step 1: Identify Exact Source and Destination

Record:

- Source namespace and Pod.
- Destination Service name, namespace, and port.
- Time of occurrence, frequency, and error rate.
- Whether the error is NXDOMAIN, SERVFAIL, timeout, refused, or an HTTP error.
- Whether only one Pod is affected or all replicas/clients see errors.

If only one Pod fails, compare its node, resolv.conf, policies, resource usage, and logs with a healthy Pod.

### Step 2: Check DNS

From the source Pod, inspect the resolver:

~~~bash
cat /etc/resolv.conf
nslookup catalog.commerce.svc.cluster.local
~~~

If dig is available:

~~~bash
dig catalog.commerce.svc.cluster.local
dig +tcp catalog.commerce.svc.cluster.local
~~~

Compare queries for the short name, namespace-qualified name, and FQDN. Record response codes, latency, TTLs, and returned addresses.

### Step 3: Check Service and EndpointSlice

~~~bash
kubectl get svc catalog -n commerce -o yaml
kubectl get endpointslices -n commerce \
  -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n commerce -l app=catalog -o wide
~~~

Cross-check selector, port, targetPort, endpoint addresses, and ready/serving/terminating conditions. Inspect readiness probes and Pod status.

### Step 4: Test TCP Connectivity

If the container has netcat:

~~~bash
nc -vz -w 3 catalog.commerce.svc.cluster.local 8080
~~~

This result only tests whether a TCP connection can open to the address and port. It does not test TLS, HTTP routing, authentication, or business logic.

If connecting to the ClusterIP fails while connecting directly to a Pod IP succeeds, investigate the Service dataplane, selector, port/targetPort, and EndpointSlices. If both fail, inspect the listener, policies, routes, CNI, and target Pod status.

### Step 5: Measure Latency Milestones

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  http://catalog.commerce.svc.cluster.local:8080/health
~~~

Compare cold/warm requests and ClusterIP/Pod IP in an appropriate diagnostic environment across multiple samples. Do not draw conclusions from a single sample; review P50/P95/P99 alongside error rates.

### Step 6: Check Connection Limits and Server Capacity

Observe:

- Active/idle/pending connection pools and pool wait time.
- Connection counts per endpoint.
- File descriptors and socket states.
- Ephemeral ports, conntrack, and packet drops.
- Server accept queue, worker/thread pools, and active requests.
- CPU throttling, memory pressure, and dependency latency.

If HPA scales replicas up, check total connections across all Pods. A pool that looks small per Pod can still exceed the database's max connections as replica counts grow.

### Step 7: Cross-Check NetworkPolicy and Dataplane

~~~bash
kubectl get networkpolicy -A
kubectl get pods -n kube-system -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Review logs and metrics from CoreDNS, CNI, kube-proxy, or replacement dataplanes according to how the cluster is deployed. Modify policies or node configurations only after confirming which flow is blocked and its blast radius.

## 9. Example: Slow API After Scaling Up Replicas

An orders API calls catalog via ClusterIP. Initially there are 3 orders replicas, each Pod with a max connection pool of 20. When load increases, HPA scales up to 12 replicas.

Theoretical total connections from orders to catalog can rise from:

\[
3 \times 20 = 60
\]

to:

\[
12 \times 20 = 240
\]

If catalog or the backing database only handles 150 connections, scaling orders can overload the destination server even though the scheduler placed Pods successfully and DNS resolves normally.

Symptoms may include:

- Normal DNS lookups.
- TCP connects succeed for some requests while server queues grow.
- Rising P95/P99 latency.
- Increasing pool wait or server active connections.
- Some requests timing out or receiving 503/5xx.

Remediation should consider multiple measures together:

1. Size pool max values according to a system-wide connection budget, accounting for maxReplicas.
2. Reuse connections rather than opening a new one per request.
3. Cap concurrency or apply queuing/backpressure to avoid pushing load beyond server capacity.
4. Scale catalog/database appropriately if possible and resources allow.
5. Configure bounded timeouts and retries; avoid synchronized retries causing a retry storm.
6. Monitor connection distribution across endpoints and consider L7 mechanisms if per-request balancing is needed.

Simply increasing timeouts can make more requests wait longer and hold connections longer, worsening pool exhaustion. Timeouts should be grounded in latency budgets and service objectives.

## 10. Designing Timeouts and Retries to Avoid Amplifying Incidents

A distributed system needs timeouts across multiple layers:

- DNS timeout: time waiting for the resolver.
- Connection pool timeout: time waiting to acquire a connection.
- Connect timeout: time establishing TCP.
- TLS handshake timeout: time negotiating TLS.
- Read/response timeout: time waiting for response data.
- End-to-end deadline: total time the client allows for a request to complete.

Timeouts must be coordinated. If connect timeout exceeds the remaining deadline, the request fails on the deadline before connect timeout matters. When chaining calls across multiple services, each dependency should receive its share of the remaining budget.

Retries can overcome transient errors yet can also amplify load:

- Cap the number of retries.
- Use exponential backoff with jitter to avoid clients retrying in lockstep.
- Retry only errors likely to be transient.
- Do not unconditionally retry operations with side effects.
- Use idempotency keys or request IDs for operations requiring deduplication.
- Bound total retry time within the request deadline.

If a service is overloaded, many clients timing out and retrying immediately generate extra traffic, slowing the service further. Circuit breakers, bulkheads, and concurrency limits help isolate failing dependencies, though they must be tuned to application load behavior and recovery characteristics.

## 11. Common Misconceptions

- **"Successful DNS resolution means the Service works."** DNS only returns addresses; check EndpointSlices, dataplane, policies, and listeners.
- **"ClusterIP is a Pod's IP."** ClusterIP is a stable virtual address of the Service; backend Pods can change.
- **"Services balance every HTTP request."** L4 dataplanes typically distribute per connection/flow. Multiple requests on keep-alive may land on the same backend.
- **"Pod IPs don't change so they can be hardcoded."** Pod replacement can assign new IPs; use Service names for stable discovery.
- **"DNS caches always expire right at TTL."** Runtimes or applications may cache under their own policies and keep open connections alive.
- **"Timeout and connection refused are the same error."** Refused usually indicates an active rejection; timeout usually means no timely reply arrived. Check listeners, routes, policies, and packet loss.
- **"Adding replicas always increases throughput."** Connection pools and dependencies can overload as client counts rise.
- **"Increasing timeouts solves slow requests."** Longer timeouts can hold connections and requests longer, exhausting pools.
- **"If NetworkPolicy allows the connection, requests will succeed."** Policies only govern network flows within supported scope; TLS, authentication, and application logic can still reject requests.
- **"CoreDNS is the only place DNS can be cached."** Pod resolvers, application libraries, NodeLocal DNSCache, and upstream resolvers can also cache.

## 12. Self-Check Questions

1. How does a ClusterIP Service DNS record differ from a headless Service?
2. Why can a Service name still resolve successfully when its EndpointSlice has no Ready endpoints?
3. Which components contribute to a request's end-to-end latency?
4. Why can P99 latency spike sharply while P50 stays steady?
5. When HPA scales from 3 to 12 replicas, how does the maximum total connection pool change?
6. How does connection reuse reduce ephemeral port pressure, and how might it affect load distribution?
7. By what signals do you distinguish NXDOMAIN, SERVFAIL, timeout, and connection refused?
8. Why can DNS queries time out when an egress NetworkPolicy blocks UDP/TCP 53?
9. When Service DNS resolves properly yet connects time out, which layers should be checked?
10. How can unbounded retries worsen an overload incident?

Evaluating cluster networking requires connecting three perspectives: whether service names resolve properly, whether connections are established and sustained within resource limits, and whether applications process requests within latency budgets. Services, EndpointSlices, DNS, and the dataplane provide mechanisms to locate and forward traffic; clients and servers must still manage connection pools, timeouts, retries, concurrency, and serving capacity. By measuring stage by stage and correlating the right signals, teams can separate name resolution faults from connection issues or overload and address the true root cause.
