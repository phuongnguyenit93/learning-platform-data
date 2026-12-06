# Unable to Connect to Service Due to DNS, Network Routing, or Access Policies

When an application fails to reach another service in Kubernetes, client error messages usually indicate only that the request failed. The root cause may lie in DNS resolution, Service configuration, Pod endpoints, inter-node routing, CNI, NetworkPolicies, firewalls, or gateways. Troubleshooting by guesswork often leads operators to edit the wrong layer, grant overly broad access, or spread the outage to other workloads.

An effective diagnostic workflow starts from the exact source Pod and exact destination the application is calling. First distinguish name-resolution errors, TCP connection-establishment errors, HTTP/TLS protocol errors, and authorization errors. Then trace the path through DNS, Service, EndpointSlice, Pod IP, node, and network policies. Each step requires verifiable evidence.

## 1. Classify Symptoms Before Changing Configuration

Application error messages often suggest which layer is failing:

| Symptom | Suspected layer | First check |
| --- | --- | --- |
| `no such host`, `NXDOMAIN` | DNS or target name | Service name, namespace, cluster domain, and DNS response |
| DNS query timeout | Path to DNS resolver | Pod UDP/TCP 53 egress, CoreDNS/NodeLocal DNSCache, and routing |
| `SERVFAIL` | DNS server/upstream | CoreDNS logs, plugins, upstream resolver, and API watch |
| `connection refused` | TCP reached destination, but no listener or wrong port | Service `port`, `targetPort`, container listener, and endpoints |
| `i/o timeout`, TCP timeout | Packets dropped, broken route, or unresponsive backend | NetworkPolicy, CNI, firewall, routes, and Pod IP |
| `no route to host` | Routing or network path | Pod/node routes, CNI, node conditions, and firewalls |
| `connection reset` | Connection closed mid-stream | Application, proxy, conntrack, MTU, or network appliance |
| HTTP `401` or `403` | Authentication/authorization at gateway or application | Token, identity, role, and application policies |
| HTTP `502`, `503`, `504` | Proxy/gateway cannot reach backend or backend is unhealthy | Route, Service, EndpointSlice, health checks, and upstream logs |
| TLS handshake/SAN error | TLS, SNI, or certificate | Hostname, certificate chain, trust bundle, and validity period |

These indicators guide isolation rather than serving as final proof. For example, `connection refused` could result from an app not listening, a wrong `targetPort`, or the dataplane rejecting connections when no backends exist; cross-check EndpointSlices and inspect the Pod directly.

Separate three layers:

1. **Name resolution:** does the hostname resolve to the expected address?
2. **Network transport:** can the source Pod open a connection to the target IP and port?
3. **Application protocol and authorization:** does the service accept TLS/HTTP/gRPC requests and authorize the current identity?

HTTP `403` is not evidence that a NetworkPolicy is dropping packets. NetworkPolicies generally drop traffic or block connections outright; permissions at the API server or application are enforced at a separate authorization layer.

## 2. Safe Triage Workflow

Before altering policies or routes, document the impact scope and start time:

- Are a single Pod, one Deployment, one namespace, or multiple namespaces affected?
- Is only one destination failing or all services across the cluster?
- Does it affect same-node traffic, cross-node traffic, or traffic leaving the cluster?
- Did it start with a new version or after a DNS, CNI, firewall, or NetworkPolicy change?
- Is the failure continuous or intermittent, by zone, or by node?
- Do requests fail during name resolution, TCP handshake, TLS, or HTTP response?

Triage sequence:

1. Record source Pod, namespace, labels, node, target Service/FQDN, port, protocol, and timestamp.
2. Test DNS from inside the source Pod's own network namespace.
3. If DNS is accurate, inspect the Service, port mapping, and EndpointSlices.
4. Test connectivity to ClusterIP/Service DNS and Pod IPs to separate Service dataplane issues from Pod networking.
5. Check NetworkPolicies on both source egress and destination ingress.
6. If failures occur across nodes or zones, inspect CNI, routing, MTU, and underlying network infrastructure.
7. If TCP succeeds, inspect TLS, HTTP statuses, and application authorization.
8. Change only one layer backed by evidence; re-test from the same source and record results.

During production incidents, prefer reverting the most recent known-culprit change. Avoid bulk-deleting NetworkPolicies, restarting all CoreDNS Pods, or editing routes across many nodes before identifying the blast radius.

## 3. Testing from the Exact Source Pod

DNS and NetworkPolicies can vary by namespace, Pod labels, node, and CNI. Testing from a laptop, node shell, or an arbitrary debug Pod can yield different results than the actual application.

Gather the source Pod's identity:

~~~bash
kubectl get pod <source-pod> -n <source-namespace> -o wide
kubectl get pod <source-pod> -n <source-namespace> --show-labels
kubectl describe pod <source-pod> -n <source-namespace>
~~~

Record the namespace, labels, node, container/image version, ServiceAccount if calling the Kubernetes API, `/etc/resolv.conf` contents, and the exact target hostname/port/protocol from config or logs.

If the application image lacks `dig`, `curl`, or `nc`, use an ephemeral container if permitted by the cluster:

~~~bash
kubectl debug -it pod/<source-pod> -n <source-namespace> \
  --image=<approved-debug-image> --target=<container-name> -- sh
~~~

An ephemeral container shares the Pod's network namespace, making it useful for checking routes and connectivity within the same Pod. Use an approved debug image and comply with cluster access policies.

If ephemeral containers are unavailable, launch a debug Pod in the same namespace with matching labels to test label-selected NetworkPolicies. A separate debug Pod may still differ in ServiceAccount, node, sidecars, or security context; document any differences before drawing conclusions. Do not rely on results from a Pod with a different identity to prove policies for the original workload are correct.

## 4. Checking DNS

### 4.1. Reading Resolver Configuration in the Pod

~~~bash
cat /etc/resolv.conf
~~~

Typically you will see:

- `nameserver`: IP address of the DNS resolver the Pod uses, such as kube-dns Service IP or NodeLocal DNSCache.
- `search`: suffixes automatically appended by the resolver, usually including the namespace, `svc`, and the cluster domain.
- `options ndots`: number of dots required before a name is treated as an absolute name.

Do not assume the cluster domain is always `cluster.local`. That is common, but clusters can configure a custom domain. When an absolute name is needed, use an FQDN with a trailing dot if the client/tool supports it, such as `orders-api.orders.svc.<cluster-domain>.`.

### 4.2. Resolving Services by FQDN

Standard Service naming format:

~~~text
<service>.<namespace>.svc.<cluster-domain>
~~~

For example, Service `catalog` in namespace `store` can be queried using:

~~~bash
nslookup catalog.store.svc.<cluster-domain>
dig catalog.store.svc.<cluster-domain>
getent hosts catalog.store.svc.<cluster-domain>
~~~

Within the same namespace, a short name like `catalog` works via search domains. Across namespaces, a short name may resolve to an identically named Service in the source Pod's own namespace or fail to resolve. Use the FQDN in cross-namespace tests to eliminate ambiguity.

### 4.3. Interpreting DNS Responses

| Result | Meaning | What to check |
| --- | --- | --- |
| `NOERROR` with A/AAAA | Matching record found | Proceed to TCP check against the returned address |
| `NXDOMAIN` | Name does not exist in queried DNS zone | Check spelling, namespace, Service, cluster domain, and search suffixes |
| `NOERROR` with empty answer | Name may exist, but no matching record type | Check headless Service, endpoints, A/AAAA query type, and readiness |
| `SERVFAIL` | Resolver failed to process query | CoreDNS logs, Kubernetes plugin, API connectivity, or upstream |
| `REFUSED` | Resolver refused the query | DNS server policy, ACLs, or configuration |
| Timeout | No response received | Routing, NetworkPolicy, resolver availability, UDP/TCP 53, and node-local path |

A standard ClusterIP Service has a DNS record pointing to its ClusterIP even when no backend Pods are Ready. Thus, DNS returning the right IP while connections fail can point to EndpointSlice, selector, or network dataplane issues.

A headless Service (`clusterIP: None`) returns records based on endpoints/Pods according to readiness publishing configuration. Without eligible endpoints, DNS may return no addresses. This is an important distinction when troubleshooting StatefulSets and service discovery.

### 4.4. Testing Both UDP and TCP 53

DNS commonly uses UDP, but TCP is also required for large responses, truncation fallback, and certain retries. An egress NetworkPolicy allowing only UDP 53 can let normal queries pass while large responses or TCP fallbacks fail.

If `dig` is available:

~~~bash
dig +time=2 +tries=1 catalog.store.svc.<cluster-domain>
dig +tcp +time=2 +tries=1 catalog.store.svc.<cluster-domain>
~~~

If only `nslookup` is available, run basic queries and verify the resolver and path using available network tools. Do not conclude DNS works simply by pinging the resolver IP; ICMP can be blocked while UDP/TCP 53 work, or vice versa.

### 4.5. Checking CoreDNS and NodeLocal DNSCache

~~~bash
kubectl get svc kube-dns -n kube-system -o wide
kubectl get endpointslice -n kube-system \
  -l kubernetes.io/service-name=kube-dns -o wide
kubectl get pods -n kube-system -o wide
kubectl describe pod <coredns-pod> -n kube-system
kubectl logs <coredns-pod> -n kube-system --since=15m
kubectl get events -n kube-system --sort-by=.metadata.creationTimestamp
~~~

CoreDNS Pod labels vary depending on installation method. Identify the exact Deployment/Pods and check:

- Are CoreDNS Pods Ready with sufficient replicas?
- Does the `kube-dns` Service have EndpointSlices pointing to CoreDNS Pods?
- Does CoreDNS report errors reading the Kubernetes API or watching Services/EndpointSlices?
- Are there errors forwarding external domain queries to upstream resolvers?
- Have CPU/memory throttling, restarts, or saturation increased?
- Was the CoreDNS ConfigMap changed around the time the incident started?

If the cluster runs NodeLocal DNSCache, Pods may query a link-local IP on the node instead of the `kube-dns` ClusterIP. In that case, inspect the NodeLocal DNSCache DaemonSet, logs, and local routes. Pod-selector NetworkPolicies may not fully represent paths to a `hostNetwork` resolver; behavior depends on the CNI and node-local configuration. Consult your dataplane documentation before adding IP-based rules.

### 4.6. Search Paths and `ndots`

An unqualified or partially qualified name may be tried against multiple search suffixes before querying as an absolute name. With `ndots:5`, hostnames containing fewer than five dots are generally tried with search domains first. This can multiply DNS queries, add latency, or surface errors if suffixes mismatch.

For external hostnames, inspect actual queries using `dig` and `/etc/resolv.conf`. Where appropriate, use an FQDN with a trailing dot in client configuration to avoid unintended search-suffix lookups. Only change `ndots` after measuring the impact on applications and DNS load.

## 5. Checking Service and EndpointSlices

If DNS resolves to a valid IP, confirm the Service has the right selector and port mapping:

~~~bash
kubectl get svc <service-name> -n <service-namespace> -o yaml
kubectl describe svc <service-name> -n <service-namespace>
kubectl get pods -n <service-namespace> --show-labels -o wide
kubectl get endpointslice -n <service-namespace> \
  -l kubernetes.io/service-name=<service-name> -o yaml
~~~

### 5.1. Checking Selectors and Endpoints

The Service selector must match the backend Pods' labels. If the selector is wrong, the Service exists and DNS still returns a ClusterIP, yet EndpointSlices have no matching endpoints.

Check the Service selector, actual labels on Pods, Pod `Ready=True` conditions, addresses/ports in EndpointSlices, `ready`/`serving`/`terminating` conditions, and `publishNotReadyAddresses` if the workload relies on it.

For selectorless Services, EndpointSlices may be managed manually or by another controller. Do not assume all endpoints are generated from Pod selectors.

### 5.2. Checking Port Mapping

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: store
spec:
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
  type: ClusterIP
~~~

If `targetPort` is a name, the backend container must declare a `containerPort` with that exact name and port number. `port` is the Service port clients call; `targetPort` is the backend port. Do not confuse declaring `containerPort` with guaranteeing the application is listening on that port: declaring `containerPort` does not open a socket.

~~~bash
kubectl get pod <backend-pod> -n store -o yaml
kubectl exec <backend-pod> -n store -- sh -c 'ss -lnt'
~~~

`ss` may not exist in the image. Use a debug container or equivalent tooling if needed.

### 5.3. Isolating Service VIP Issues from Pod Networking

From the source Pod, test in order: Service DNS name/port, ClusterIP/Service port, and then individual backend Pod IP/targetPort:

~~~bash
nc -vz -w 3 catalog.store.svc.<cluster-domain> 80
nc -vz -w 3 <cluster-ip> 80
nc -vz -w 3 <pod-ip> <target-port>
curl -sv --connect-timeout 3 http://catalog.store.svc.<cluster-domain>:80/healthz
~~~

Interpretation:

- Pod IP succeeds while ClusterIP fails: check the Service dataplane, kube-proxy or eBPF service implementation, port mapping, and conntrack.
- ClusterIP succeeds while DNS name fails: focus on resolver/search path or client DNS caching.
- Both Pod IP and ClusterIP fail: check the backend listener, NetworkPolicy, Pod routing, and node firewalls.
- One backend succeeds while another fails: check Pod readiness, node/zone, image/config, and network path for each backend.

`kubectl port-forward` tunnels via the API server to a Pod/Service and can bypass the Service dataplane or NetworkPolicies applied to Pod-to-Pod traffic. A successful port-forward does not prove other in-cluster applications can connect normally.

## 6. Checking NetworkPolicy

NetworkPolicy controls traffic to/from Pods based on namespaces, Pod selectors, IP blocks, ports, and protocols. Policies take effect only when the cluster's CNI/plugin supports and enforces NetworkPolicy. Creating a NetworkPolicy object in the API without CNI enforcement does not filter traffic.

### 6.1. Ingress and Egress Mechanics

- If a Pod is selected by a policy with `policyTypes: [Ingress]`, inbound traffic to the Pod is restricted to allowed ingress rules.
- If a Pod is selected by a policy with `policyTypes: [Egress]`, outbound traffic from the Pod is restricted to allowed egress rules.
- Multiple NetworkPolicies selecting the same Pod combine their allow rules additively; traffic is permitted if at least one applicable rule for that direction allows it.
- For Pod A calling Pod B, if A is egress-isolated, A's egress policies must allow it; if B is ingress-isolated, B's ingress policies must also allow it. Both sides must permit traffic when both are isolated.

An ingress policy does not implicitly allow egress, or vice versa. A policy allowing TCP 8080 into a backend does not automatically permit DNS or connections from the backend to its database.

### 6.2. Checking Which Pods a Policy Selects

~~~bash
kubectl get networkpolicy -A
kubectl describe networkpolicy <policy-name> -n <namespace>
kubectl get pod <source-pod> -n <source-namespace> --show-labels
kubectl get pod <destination-pod> -n <destination-namespace> --show-labels
~~~

Inspect `podSelector`, `namespaceSelector`, `policyTypes`, `ingress`, `egress`, and ports. Verify whether selectors actually match the source and destination Pods. The standard namespace label `kubernetes.io/metadata.name` is commonly useful for selecting namespaces by name.

Within a single peer entry, specifying both `namespaceSelector` and `podSelector` evaluates as logical AND: the Pod must reside in a matching namespace and match the Pod selector. Separate peer items in a `from` or `to` list represent OR alternatives. Confusing AND/OR is a frequent cause of overly broad or non-matching rules.

### 6.3. Default Deny and Allowing DNS

A default-deny egress policy can block DNS too. If a workload needs name resolution, you must allow traffic to the actual resolver over UDP and TCP 53.

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: store
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

Adjust this example to match actual CoreDNS labels and your CNI. Combining `namespaceSelector` and `podSelector` in a single peer requires both selectors to match. If the cluster uses NodeLocal DNSCache or another resolver, the actual destination may not be CoreDNS Pods; inspect `/etc/resolv.conf`, routes, and how your CNI evaluates policies before applying this rule.

Because this policy selects the Pod for egress isolation and permits only DNS, other outbound connections must still be allowed by appropriate rules. You can add application allow rules to this policy or in another NetworkPolicy selecting the Pod; allow rules combine additively.

### 6.4. Allowing Traffic Between Two Workload Groups

Example where backend `catalog` accepts TCP 8080 only from `frontend` Pods in namespace `web`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-web-to-catalog
  namespace: store
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: web
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

This rule selects target Pods `app=catalog` in namespace `store`; the source must be Pods with `app=frontend` in namespace `web`; port 8080 is the port on the destination Pod. Check whether `frontend` is also egress-isolated; if so, a matching egress rule is required in namespace `web`.

### 6.5. Checking DNS Egress and Application Egress Independently

A Pod may resolve names successfully yet still have service connections blocked by egress policies. Verify each destination and port:

- DNS resolver: UDP/TCP 53.
- Backend API: actual Service/Pod port.
- Database/cache/queue: corresponding ports.
- External APIs: egress gateway, NAT, or CNI FQDN policies if supported.

Standard Kubernetes NetworkPolicy does not have an FQDN selector. `ipBlock` rules match CIDRs only; if external IPs rotate, rules can quickly go stale. Some CNIs offer FQDN policies as proprietary extensions; do not assume extension syntax or semantics apply across all clusters.

### 6.6. Checking Policies in the Direction of Traffic

For frontend → backend connections:

1. Check whether the frontend Pod is egress-isolated.
2. Confirm frontend egress rules allow the backend IP/Pod/namespace and port.
3. Check whether the backend Pod is ingress-isolated.
4. Confirm backend ingress rules allow the frontend identity and port.
5. Verify the CNI enforces policies on both source and destination nodes.
6. Check underlying routing and firewalls if both policies allow the flow.

Never open `0.0.0.0/0` or allow an entire namespace just to clear errors. Write least-privilege rules scoped by source identity, destination identity, port, and protocol.

## 7. Checking Network Routing and CNI

If DNS, Service selectors, EndpointSlices, and policies are all valid yet connections still time out or have no route, inspect the Pod/node network layer.

### 7.1. Determining Same-Node vs. Cross-Node Failures

Compare the source Pod calling a backend on the same node, on another node, in another zone if multi-zone, and from another Pod on the same node/namespace.

If same-node works while cross-node fails, focus on overlay/underlay routing, tunnels, MTU, security groups, NACLs, firewalls, and CNI node agents.

### 7.2. Checking Nodes and Pod Placement

~~~bash
kubectl get pods -n <namespace> -o wide
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get pods -n kube-system -o wide
kubectl get ds -n kube-system
~~~

Check:

- Node `Ready` and network-related conditions.
- Whether source/destination Pods landed on a new or recently upgraded node.
- Whether the CNI DaemonSet has Ready Pods on all involved nodes.
- Whether CNI agents are restarting, crashing, or failing IP/route allocation.
- Whether nodes report `NetworkUnavailable` or abnormal routes/interfaces.
- Whether failures are isolated to one subnet, node pool, or zone.

CNI DaemonSet names and namespaces depend on the deployed implementation. Identify the specific agent Pod on the affected node and inspect its logs/events; do not assume all clusters use the same CNI or diagnostic commands.

### 7.3. Checking Routes Inside Pods and Nodes

~~~bash
ip addr
ip route
ip route get <destination-ip>
ss -nt
nc -vz -w 3 <destination-ip> <port>
~~~

Inside a Pod, the default route typically points to the Pod network gateway. Gateway addressing and forwarding mechanics depend on the CNI. On nodes, routing may use tunnels, direct routing, or an eBPF dataplane. Do not manually edit node routes managed by the CNI; out-of-band changes can be overwritten or break node connectivity.

### 7.4. MTU and Packet Fragmentation

An MTU mismatch can allow small handshakes to succeed while larger requests stall or reset, especially across overlays/tunnels. Typical signs are TCP connecting cleanly while TLS handshakes or large responses hang; only certain cross-node/zone paths failing; or errors starting after encapsulation, VPN, or network path changes.

Check MTUs across Pod interfaces, veth pairs, tunnels, and the underlay against your CNI/cloud network design. `ping` with DF/packet sizes can help when ICMP is allowed, though ping results do not replace TCP/HTTP checks. Never randomly lower MTUs on production nodes.

### 7.5. Conntrack, SNAT, and Firewalls

The Service dataplane may rely on conntrack/NAT. Exhausted conntrack tables, stale entries, or SNAT port exhaustion can cause intermittent connection failures. Firewalls, security groups, and NACLs can drop traffic even when NetworkPolicies allow it.

Check according to your infrastructure: node conntrack usage/drop counters; kube-proxy logs/rules if using kube-proxy; eBPF service maps/counters if the CNI replaces kube-proxy; SNAT/NAT gateway capacity; inter-subnet security groups/NACLs/firewalls; route tables and return paths.

Do not flush conntrack or restart the dataplane cluster-wide as a first test. Those actions can drop active connections; isolate the affected node/scope and prepare a recovery plan first.

## 8. Checking Ingress, Gateways, and Cluster Entry Paths

If errors occur only from outside the cluster, trace the inbound path:

~~~text
Client
  -> Public/private DNS
  -> Load Balancer / firewall
  -> Ingress Controller or Gateway
  -> Route / VirtualService
  -> Kubernetes Service
  -> EndpointSlice
  -> Backend Pod
~~~

~~~bash
kubectl get ingressclass,ingress -A
kubectl describe ingress <ingress-name> -n <namespace>
kubectl get svc -n <gateway-namespace>
kubectl get endpointslice -n <backend-namespace> \
  -l kubernetes.io/service-name=<service-name> -o wide
~~~

If using Gateway API, inspect `Gateway`, `HTTPRoute`/`GRPCRoute`, and `Accepted`, `Programmed`, and `ResolvedRefs` conditions according to the supported controller. Do not assume every cluster has Gateway API CRDs installed.

Classify findings:

- Wrong public/private DNS: inspect zones, records, TTLs, and client resolvers.
- Unhealthy Load Balancer: inspect health checks, listeners, target groups, node/Pod mode, and firewalls.
- Gateway/Ingress not accepting route: inspect host/path, class/controller, backend references, and TLS.
- Gateway receives request but returns 502/503: inspect Service/EndpointSlices and upstream connections.
- Backend returns 401/403: inspect auth policies, identities, and application authorization.

## 9. Distinguishing NetworkPolicy from RBAC and Application Permissions

Three authorization layers are frequently confused:

| Mechanism | What does it protect? | Example error |
| --- | --- | --- |
| NetworkPolicy/CNI | Which Pods may send/receive packets to specific IPs, ports, and protocols | TCP timeout or dropped traffic |
| Kubernetes RBAC | Which identities may call the Kubernetes API and act on resources | `kubectl`/API client receives `403 Forbidden` |
| Application/Gateway authorization | Which user/service identities may execute API operations | HTTP `401`/`403` from gateway or application |

If an application calls the Kubernetes API and receives `403`, inspect its ServiceAccount, token, and Role/RoleBinding:

~~~bash
kubectl auth can-i get services \
  --as=system:serviceaccount:<namespace>:<service-account> \
  -n <namespace>
~~~

This command checks Kubernetes API permissions for that identity; it does not test NetworkPolicies or permissions inside databases/business APIs. Do not escalate ServiceAccount permissions just to troubleshoot TCP timeouts.

## 10. Decision Table Based on Test Results

| Test result | Next focus area |
| --- | --- |
| Wrong FQDN, DNS `NXDOMAIN` | Service name, namespace, cluster domain, search path, Service object |
| DNS timeout from one Pod | Egress DNS policy, local route/resolver, Pod labels, and node |
| DNS timeout across multiple namespaces/nodes | CoreDNS/NodeLocal, DNS Service endpoints, CNI, or node networking |
| DNS returns ClusterIP, EndpointSlice empty | Service selector, Pod labels/readiness, target controller |
| Pod IP works, ClusterIP fails | Service port mapping, kube-proxy/eBPF, conntrack |
| Same-node works, cross-node fails | CNI tunnel/routing, MTU, node firewalls, cloud SG/NACL |
| Egress to external CIDR fails | Egress policy, NAT, route tables, firewalls, and return path |
| TCP works, HTTP 403 | Gateway/application auth, tokens, roles/permissions |
| TLS handshake error | SNI, certificate, trust chain, protocol/cipher, and gateway TLS config |
| Only one backend fails | Specific Pod/node, listener, readiness, CNI agent, and local policy |
| Fails only after rollout | Manifest, labels, Service selector, policy selector, ports, and image/config |

## 11. Example Runbook: Application Cannot Call an Internal API

Suppose Pod `checkout` in namespace `shop` cannot call `catalog` in namespace `store` over TCP 8080.

### Step 1: Record the Exact Destination

Confirm what the application config uses:

~~~text
catalog.store.svc.<cluster-domain>:8080
~~~

Record the source Pod, labels, node, ServiceAccount, image, and when failures started.

### Step 2: Check DNS from the Source Pod

~~~bash
cat /etc/resolv.conf
nslookup catalog.store.svc.<cluster-domain>
~~~

If `NXDOMAIN`, confirm the Service exists:

~~~bash
kubectl get svc catalog -n store
~~~

If timing out, inspect DNS egress policies, resolvers, CoreDNS/NodeLocal, and routes. Do not jump to editing Service ports before proving DNS returns the right IP.

### Step 3: Check Service and Endpoints

~~~bash
kubectl describe svc catalog -n store
kubectl get endpointslice -n store \
  -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n store --show-labels -o wide
~~~

If EndpointSlices have no Ready endpoints, check the Service selector and Pod readiness first. A valid ClusterIP DNS response does not prove backends are ready.

### Step 4: Test TCP via Service and Pod IP

~~~bash
nc -vz -w 3 catalog.store.svc.<cluster-domain> 8080
nc -vz -w 3 <catalog-pod-ip> <target-port>
~~~

If Pod IP works while the Service IP fails, inspect port mapping and the Service dataplane. If both fail, inspect policies and the Pod network path.

### Step 5: Check Policies on Both Sides

Inspect egress policies selecting `checkout` Pods and ingress policies selecting `catalog` Pods. Verify namespace selectors, Pod selectors, TCP ports, and CNI enforcement. If default deny is present, allow rules must exist in both directions whenever both source and destination are isolated.

### Step 6: Compare Same-Node vs. Cross-Node

Test against a backend on the same node and one on a different node. If only cross-node fails, inspect CNI agents, routes, MTU, node firewalls, and cloud network controls.

### Step 7: Verify at the HTTP Layer

Once TCP succeeds, send a health or test API request. If receiving `401`/`403`, inspect tokens and application permissions. If receiving `502`/`503`, inspect proxies/gateways and backend health.

### Step 8: Confirm Recovery

- Re-run the request from the exact source Pod.
- Verify DNS, TCP, TLS, and HTTP layer by layer.
- Monitor error rate and latency.
- Confirm policies remain scoped appropriately.
- Document changes, evidence, and resolution time.

## 12. Common Mistakes When Troubleshooting Connectivity

- **Testing DNS from a laptop and assuming Pods resolve the same way.** Pods have their own resolvers, search paths, and NetworkPolicies.
- **Using short Service names across namespaces.** Search paths may point to the wrong namespace; use FQDNs to verify.
- **Treating a ClusterIP DNS answer as a healthy service.** Check EndpointSlices and backend readiness.
- **Testing only UDP 53.** DNS may require TCP 53 for large responses or fallback.
- **Confusing Service `port` with backend `targetPort`.** Clients call the Service port; the dataplane forwards to `targetPort`.
- **Inspecting NetworkPolicy only on the destination side.** Source egress and destination ingress can both block traffic.
- **Assuming a NetworkPolicy object means the CNI enforces it.** Verify CNI support and active agents.
- **Opening all ingress/egress to test.** This hides the root cause and leaves overly broad permissions.
- **Using `kubectl port-forward` as proof of Pod-to-Pod connectivity.** API server tunnels do not replicate the regular dataplane.
- **Concluding TCP fails because ping fails.** ICMP can be blocked independently of TCP/UDP.
- **Restarting CoreDNS before reading metrics/logs.** Can disrupt DNS for many workloads without fixing the root cause.
- **Manually editing routes on CNI-managed nodes.** Can cause drift or break network paths.
- **Confusing HTTP 403 with NetworkPolicy.** That is usually API/gateway/application authorization after connectivity already succeeded.
- **Testing only one backend Pod.** A single broken node/replica can cause intermittent failures.
- **Overlooking recent changes.** DNS, policy, CNI, chart, or firewall changes often correlate directly with incident onset.

## 13. Collecting Evidence and Coordinating Response

A minimal incident record should include:

| Category | Evidence |
| --- | --- |
| Source | Namespace, Pod name/UID, labels, node, image, ServiceAccount |
| Destination | FQDN, namespace, Service, ClusterIP, EndpointSlice, Pod IP, port/protocol |
| DNS | `/etc/resolv.conf`, query name/type, response code, resolver IP, latency |
| Network | TCP result, source/destination IPs, same-node/cross-node, routes, MTU |
| Policy | Applied NetworkPolicies, selector matches, CNI/plugin, and policy logs if available |
| Platform | CoreDNS/NodeLocal/CNI/kube-proxy or eBPF status, node conditions, events |
| Application | TLS error, HTTP status, logs, trace ID, request timestamp |
| Change | Commit/release, policy/route/DNS/firewall changes, operator actions |

Capture pre-change state whenever possible. If emergency mitigation is needed, record the exact rule/route changed, scope, operator, and rollback plan.

## 14. Practice Exercises and Completion Criteria

### Exercise 1: DNS Wrong Namespace

Create two namespaces and a Service of the same name in one of them. Call it using the short name from the other namespace, then using the full FQDN. Observe search paths and DNS responses.

### Exercise 2: EndpointSlice Without Backends

Deploy a Service whose selector does not match Pod labels. Confirm ClusterIP DNS still resolves while EndpointSlices have no matching endpoints. Fix the selector and verify requests.

### Exercise 3: Blocked DNS Egress

In a lab namespace, create a default-deny egress policy and allow only UDP 53 DNS. Test basic queries and TCP fallback; then add TCP 53 and verify. Match your lab's actual resolver/CNI when defining the peer.

### Exercise 4: Ingress Policy Blocking Backend

Create default-deny ingress for the backend and allow only `frontend` using `namespaceSelector` + `podSelector`. Test from a properly labeled frontend Pod and a Pod with different labels. Confirm the policy permits only the intended source.

### Exercise 5: Separating Service VIP from Pod Routing

Test ClusterIP, Service DNS, and Pod IP from the same source Pod. Change `targetPort` in the lab to observe the failure. Restore the manifest and inspect EndpointSlices.

### Exercise 6: Cross-Node Failures

Use a lab cluster with at least two nodes. Compare connectivity to same-node vs. cross-node backends. Collect CNI logs, node conditions, and routing evidence.

Completion criteria:

- [ ] Can identify the exact source and destination Pods.
- [ ] Distinguishes DNS failures, TCP/network failures, and application authorization.
- [ ] Reads `/etc/resolv.conf`, FQDNs, search paths, and DNS response codes.
- [ ] Inspects Service selectors, `port`/`targetPort`, and EndpointSlices.
- [ ] Checks source egress policies and destination ingress policies.
- [ ] Understands AND/OR selector evaluation and additive NetworkPolicy rules.
- [ ] Knows how to check CNI, node routes, MTU, firewalls, and cross-node paths.
- [ ] Does not rely on `port-forward` or `ping` as sole proof of Pod-to-Pod connectivity.
- [ ] Applies minimal policy changes and re-verifies from the exact source.
- [ ] Documents evidence, mitigations, rollbacks, and recovery results.

Learners master this topic when they can trace a request from hostname to resolver, Service, EndpointSlice, and backend Pod; pinpoint whether DNS, routing, or access policy is failing; and restore connectivity while upholding least-privilege principles and post-change verification evidence.
