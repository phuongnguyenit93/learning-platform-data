# Checking NetworkPolicy, CNI, and Infrastructure Network Policies

A Kubernetes application can have `Running` Pods, passing readiness probes, and an existing Service, yet still fail to connect to another Pod, a database, or an external system. Sometimes the fault lies in a **NetworkPolicy** blocking traffic, but it can also come from the **CNI** failing to set up Pod networking properly, from the **Service** routing path, or from infrastructure firewalls, routes, and network policies. These layers produce similar symptoms; you must separate them with evidence rather than guessing at configuration edits.

This lesson belongs to the **Infrastructure Troubleshooting** chapter in module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Learners apply orchestration concepts from Pods, Deployments, and Services through networking, storage, scheduling, RBAC, and autoscaling to inspect **desired state and actual state** of traffic. After this lesson, you will be able to read NetworkPolicy semantics accurately, trace packet paths, pinpoint CNI/infrastructure issues, and verify changes safely.

## 1. Understanding the Three Layers That Can Disrupt Connectivity

A request traveling from Pod `frontend` to `api.backend.svc.cluster.local:8080` typically passes through these steps:

```mermaid
flowchart LR
    A[Pod frontend] --> B[DNS resolution]
    B --> C[Service ClusterIP]
    C --> D[EndpointSlice and Pod endpoints]
    D --> E[Pod api]
    F[NetworkPolicy ingress and egress] -.controls.-> A
    F -.controls.-> E
    G[CNI: IP, routes, dataplane] -.transports.-> A
    G -.transports.-> E
    H[Underlay: nodes, firewalls, routes] -.connects nodes.-> G
```

| Layer | Role | Failure Examples |
| --- | --- | --- |
| **NetworkPolicy** | Expresses **allowed** sources, destinations, directions, protocols, and ports by Pod/namespace/IP; enforced only if the network plugin supports policies | Pod selected by default-deny egress cannot call DNS or APIs |
| **CNI and dataplane** | Assigns IPs, sets up interfaces and routes, forwards Pod traffic, and may enforce NetworkPolicy; mechanisms vary by plugin | Pod sandbox creation fails, missing IP, CNI agent failure, cross-node loss |
| **Infrastructure network** | Provides paths across nodes/VPCs/subnets and externally: routes, firewalls, security groups, ACLs, NAT, tunnels | Same-node Pods talk, cross-node Pods time out; Internet access blocked |

Service, EndpointSlice, DNS, and the application process are additional checkpoints. For instance, a `Service` with no Ready endpoints can cause access failures even when all NetworkPolicies allow traffic. Similarly, an HTTP `401`/`403` error is usually **application-layer authentication/authorization**, not sufficient evidence to conclude a network policy is blocking traffic.

**Important:** the API server can accept a `NetworkPolicy` object even if the active network plugin **does not enforce** that policy type. Seeing an object in `kubectl get networkpolicy` does not prove traffic is actually being filtered.

## 2. Collect Evidence Before Making Changes

Record the **source**, **destination**, **protocol/port**, **timing**, and **path** of the failing case. For a failed connection, determine: namespace, Pod, Pod labels, and nodes hosting the source and destination Pods; whether access uses DNS, Service IP, or Pod IP; and whether failures occur continuously or only on certain nodes. Verify the current cluster/context to avoid querying the wrong environment.

```bash
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get nodes -o wide

# Example: client Pod in frontend, Service api and target Pods in backend.
kubectl -n frontend get pods -o wide --show-labels
kubectl -n backend get pods -o wide --show-labels
kubectl -n backend get service api -o wide
kubectl -n backend describe service api
kubectl -n backend get endpointslice \
  -l kubernetes.io/service-name=api -o wide

# List all policies; then inspect relevant namespaces closely.
kubectl get networkpolicy -A
kubectl -n frontend get networkpolicy -o yaml
kubectl -n backend get networkpolicy -o yaml
```

`frontend`, `backend`, and `api` are examples only. Always use real workload names. When checking `EndpointSlice`, verify endpoint addresses, the `ready` condition, and target ports; never assume a Service selects the right Pods just because the Service name matches the Deployment name. If the Service uses a `selector`, compare the Service's selector against **Pod labels**; Services without selectors may have separately managed EndpointSlices.

### Test from the actual source Pod

NetworkPolicy selects Pods by labels and namespace. Therefore, a newly created debug Pod with different labels might succeed while the application Pod is blocked. Prefer running test commands **from the actual source Pod** or using an ephemeral container inside that same Pod if RBAC and environment policies allow.

```bash
# The commands below require the source Pod to have the corresponding utilities.
kubectl -n frontend exec <client-pod> -- cat /etc/resolv.conf
kubectl -n frontend exec <client-pod> -- nslookup api.backend.svc.cluster.local
kubectl -n frontend exec <client-pod> -- \
  curl -sv --connect-timeout 3 --max-time 8 \
  http://api.backend.svc.cluster.local:8080/health

# After identifying the target Pod IP, test the same port and protocol.
kubectl -n frontend exec <client-pod> -- nc -vz -w 3 <api-pod-ip> 8080
```

Strings inside `<...>` are placeholders and must be replaced with real values before running. Minimal images may lack `nslookup`, `curl`, or `nc`; an `executable file not found` error reflects **missing tools**, not a broken network path. `kubectl exec` requires `pods/exec` permissions; ephemeral containers typically require `pods/ephemeralcontainers`. If you receive `Forbidden`, check RBAC permissions instead of assuming resources do not exist:

```bash
kubectl auth can-i get networkpolicies.networking.k8s.io -n backend
kubectl auth can-i list pods -n frontend
kubectl auth can-i create pods/exec -n frontend
```

### Read symptoms accurately

| Sign | Priority Hypothesis | Next Evidence |
| --- | --- | --- |
| `NXDOMAIN` on name resolution | Wrong Service/namespace name, DNS record does not exist | Check FQDN, Service, EndpointSlice, and CoreDNS; `NXDOMAIN` differs from timeout |
| DNS timeout or `SERVFAIL` | DNS server, path to DNS, or egress policy issue | `/etc/resolv.conf`, DNS Service, CoreDNS Pods, UDP/TCP 53 egress policy, DNS logs |
| TCP connect **timeout** | Policy drop, missing route, firewall drop, CNI/dataplane error, or unresponsive target | Test Pod IP/Service IP, both policy directions, source/destination nodes |
| `Connection refused` | Path reaches target, but no listener or network stack returns RST | Is container listening on right port/address? Is Service `targetPort` correct? |
| Pod IP succeeds, Service IP fails | Service selector/EndpointSlice, NAT/Service dataplane, or different routes | Compare `svc`, EndpointSlice, kube-proxy or CNI Service replacement |
| Same-node works, cross-node fails | Inter-node networking, tunnel, routes, MTU, infrastructure firewall, or CNI | Inspect node IPs, CNI agent/node, events, and underlay network path |
| TCP/TLS succeeds but returns HTTP `403`/`500` | Application permissions, gateway, upstream, or request handling error | HTTP headers, app/Ingress logs; do not immediately blame NetworkPolicy |

`ping` is not a decisive test: the NetworkPolicy API primarily models TCP/UDP/SCTP, while ICMP handling varies by plugin. For TCP applications, always test the exact TCP port from the exact origin.

## 3. Reading NetworkPolicy Semantics Accurately

`NetworkPolicy` is a **namespaced** resource selecting a set of Pods within the **policy's own namespace** via `spec.podSelector`. Policies specify allowed flows; multiple policies selecting the same Pod are **additive**. There is no higher-priority "deny" rule to override a flow already permitted by another policy.

| Field | Key Meaning |
| --- | --- |
| `spec.podSelector: {}` | Selects **all Pods** in the policy's namespace |
| `spec.podSelector.matchLabels` | Selects Pods with matching labels in that namespace |
| `policyTypes: [Ingress, Egress]` | Places selected Pods under isolation for **both directions** |
| `ingress: []` with `Ingress` | Permits no ingress **from this policy**; if no other policy opens ingress, Pods deny all ingress |
| `egress: []` with `Egress` | Same for egress; can break DNS and outbound connections |
| `ingress[].from` | Allowed sources into target Pods selected by the policy |
| `egress[].to` | Allowed destinations from source Pods selected by the policy |
| `ports[].protocol`, `ports[].port` | Connection protocol and port; protocol defaults to TCP if omitted |
| `ipBlock.cidr` and `except` | Selects IP ranges; typically better suited for IPs outside the cluster |

If a Pod is **not selected by any policy in a given direction**, that direction is allowed by default under the standard NetworkPolicy model. Once a Pod is selected by at least one policy for that direction, it may only send/receive traffic matching the union of allow rules from **all** policies selecting it. A source Pod → target Pod connection succeeds only when both **source egress** and **destination ingress** permit it, whenever each side is isolated in its respective direction.

For example: frontend has egress allowing traffic to backend, but backend has ingress deny-all; the connection still fails. Conversely, backend allowing ingress from frontend while frontend denies egress is also blocked.

### `podSelector` and `namespaceSelector`: AND or OR?

This is a very common configuration mistake:

```yaml
# Inside ONE item of `from`: namespace condition AND Pod label.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
    podSelector:
      matchLabels:
        role: caller
```

The snippet above allows only Pods with `role=caller` **in namespace `frontend`**. The `kubernetes.io/metadata.name` label is automatically set on namespaces in modern Kubernetes versions; still verify with `kubectl get namespaces --show-labels` in the real cluster.

```yaml
# TWO separate items: namespace frontend OR Pod role=caller
# in the same namespace as the NetworkPolicy (broader than intended).
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: frontend
  - podSelector:
      matchLabels:
        role: caller
```

A standalone `podSelector` inside `from`/`to` selects Pods only in the **NetworkPolicy's** namespace—it does not automatically search for Pods with that label across all namespaces. A `from` or `to` array with multiple items is evaluated as **OR**; multiple selector conditions inside **the same item** are evaluated as **AND**. YAML indentation and dashes therefore directly affect the allowed scope.

### Default-deny and supplemental policies

Suppose `api` runs in namespace `backend`, and Pods are labeled `app=api`. The following policy isolates both ingress and egress for those Pods:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-default-deny
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Create an **additional** policy to allow TCP 8080 ingress to the API for Pods with `role=caller` in namespace `frontend`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-frontend
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              role: caller
      ports:
        - protocol: TCP
          port: 8080
```

Because NetworkPolicies are **additive**, `api-allow-frontend` permits this ingress even while `api-default-deny` remains in place; it **does not** open backend API egress. If the API must call DNS, a database, or another service, it needs a dedicated egress policy specifying the exact permitted destinations.

If `frontend` is also egress-isolated, the following supplemental policy may be needed. This example assumes DNS Pods carry label `k8s-app=kube-dns` in namespace `kube-system`; always verify actual DNS Pod labels and the cluster's DNS mechanism before applying:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: caller-allow-api-and-dns
  namespace: frontend
spec:
  podSelector:
    matchLabels:
      role: caller
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: backend
          podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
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
```

**Do not copy-paste these three manifests verbatim into production.** Actual namespace names, Pod labels, target ports, DNS setup, and outbound flows may differ. Specifically, DNS using **NodeLocal DNSCache**, a DNS proxy, or external resolvers may require different egress rules; whether policies inspect IPs before or after Service NAT also depends on the CNI implementation. Read `/etc/resolv.conf`, inspect DNS Pods/Services, and test connectivity before selecting peers.

### Limitations to keep in mind

- Standard Kubernetes policies filter primarily at **L3/L4** (IPs/labels, TCP/UDP/SCTP, and ports). They do not natively inspect HTTP methods, paths, JWTs, or user identities; L7 policies are **plugin-specific extensions** where available.
- `ipBlock` for internal Pod/Service traffic can be affected by NAT and plugin differences. For in-cluster Pods, prefer `namespaceSelector`/`podSelector` whenever possible.
- Standard NetworkPolicy provides no way to negate a rule allowed by another policy, nor does it guarantee control over all `hostNetwork`, node-local, or node-originated traffic. Host endpoint policies, host firewalls, or CNI-specific policies must be checked if failures occur on those paths.
- Some plugins enforce NetworkPolicy while others only provide basic Pod networking. Plugin-specific policy CRDs do not automatically appear in `kubectl get networkpolicy`; verify the actual policy resources used in your cluster.
- Having no NetworkPolicy does not mean the cluster has no network restrictions: cloud firewalls, security groups, gateways, and network ACLs can still block traffic.

## 4. Distinguishing CNI Issues from Policy Errors

The CNI is the interface/plugin used by the runtime to configure Pod networking; depending on the stack, it allocates addresses, attaches veth pairs, installs routes, and forwards traffic using iptables, IPVS, eBPF, encapsulation, or direct routing. **NetworkPolicy expresses intent in the API**, whereas **the CNI/dataplane** determines how traffic is inspected and forwarded.

### Signs to prioritize CNI investigation

| Sign | Check |
| --- | --- |
| Pod stuck in `ContainerCreating` with `FailedCreatePodSandBox` | `kubectl describe pod`; look for `failed to setup network`, IPAM errors, missing CNI config, or crashing plugin |
| Node `NotReady`, `NetworkPluginNotReady` | Node conditions, kubelet/runtime logs via authorized admin channels, CNI agent on the node |
| Multiple Pods on the same node lose networking simultaneously | CNI DaemonSet/agent for that node, route errors, IPAM, eBPF/iptables, node pressure |
| Same-node Pods talk, cross-node Pods fail | Underlay path, tunnel/encapsulation, routes, BGP if used, inter-node firewall, and MTU |
| NetworkPolicy exists yet is completely ignored | Verify whether plugin supports NetworkPolicy enforcement, agent/controller status, and enforcement mode |
| Service IP fails while Pod IP works | EndpointSlice, Service dataplane (`kube-proxy` or CNI replacement), conntrack/NAT; insufficient evidence to blame policy |

```bash
# Check nodes and Pod events first.
kubectl get nodes -o wide
kubectl describe node <suspect-node>
kubectl get events -A --sort-by=.lastTimestamp
kubectl -n frontend describe pod <client-pod>
kubectl -n backend describe pod <api-pod>

# Locate networking components; the CNI namespace may NOT be kube-system.
kubectl -n kube-system get daemonsets -o wide
kubectl -n kube-system get deployments -o wide
kubectl -n kube-system get pods -o wide

# Once the exact CNI agent Pod and container are identified:
kubectl -n <cni-namespace> logs <cni-pod> --all-containers=true --since=15m
kubectl -n <cni-namespace> describe pod <cni-pod>
```

Some plugins run separate node agents, operators/controllers, and Service-handling components; do not draw conclusions from fixed Pod names. For instance, Calico and Cilium can enforce NetworkPolicy, whereas basic Flannel setups typically need another component for enforcement. Service handling may use kube-proxy or an eBPF-based replacement, so the presence or absence of kube-proxy Pods must be interpreted within the cluster's actual architecture.

Check **agent coverage**: which node hosts the failing Pod, whether the agent on that node is Ready, whether log errors match the incident timestamp, and whether newly created Pods receive proper Pod IPs/routes. If only one node is affected, isolate to that node rather than modifying a NetworkPolicy applied across all nodes.

### MTU, tunnels, and inter-node networking

Pod traffic across two nodes may traverse an overlay (such as VXLAN/Geneve) or directly routed networks. Overlays add headers that shrink effective MTU below physical MTU. MTU errors or blocked tunnel protocols/ports can produce symptoms where **small connections succeed while large connections hang**, or failures occur only when Pods sit on different nodes. Cross-check the CNI's actual networking mode and documentation for tunnel/port requirements; never open ports broadly across every subnet.

If node access is permitted, inspect routes/interfaces/MTU/conntrack per infrastructure runbooks; directly altering iptables, routes, or eBPF config on a node has wide blast radius and is typically overwritten by the CNI controller. Prefer read-only observation and fix at the managed configuration source.

## 5. Checking Infrastructure-Layer Network Policies

Even when the CNI is healthy and NetworkPolicies allow the connection, the underlying infrastructure must still forward packets. Depending on the platform, these controls may live in cloud security groups, network ACLs, host firewalls, gateways, subnet route tables, peering, VPNs, or on-premise data center firewalls.

| Failing Traffic Direction | Infrastructure Layers to Cross-Check |
| --- | --- |
| Pod ↔ Pod **across nodes** | Node IPs/subnets, inter-node routes, CNI tunnel or direct-routing mode, stateful firewalls, and MTU |
| Pod → Internet/external API | Egress gateway, SNAT/NAT gateway, proxy, default route, outbound firewall, source IP allowlists |
| External → Ingress/LoadBalancer | Load balancer listeners/health checks, inbound firewall, NodePort if used, ingress gateway, and backend Service |
| Pod → private database | Routes/peering/VPN, private DNS, database firewall/security group, and post-SNAT source IP |
| Partial node or subnet failures | Compare security groups, ACLs, route tables, zones, and network agent status per node |

Distinguish **Pod CIDR**, **Service CIDR**, **Node IP**, and post-NAT IPs before auditing firewalls: a security group may see the node IP instead of the Pod IP depending on CNI routing and SNAT. Do not assume a firewall allows traffic just because the Pod IP is permitted if actual outbound traffic hits the infrastructure under a different source address. Likewise, a Service ClusterIP is an in-cluster virtual address—external machines cannot automatically route directly to it.

During a real incident, build a small matrix: `source Pod/node/subnet`, `destination Pod/IP/Service`, `protocol:port`, `allowed by policy`, `route/tunnel`, `PodIP result`, `Service result`. Comparing across nodes helps separate label-based policy issues from network topology errors.

## 6. Elimination-Ordered Diagnostic Flowchart

```mermaid
flowchart TD
    A[Source Pod cannot reach destination] --> B{Does target FQDN resolve?}
    B -->|No| C[Check CoreDNS, resolv.conf, DNS egress]
    B -->|Yes or using PodIP| D{Does PodIP:port connect?}
    D -->|No| E[Cross-check listener, ingress and egress policies]
    E --> F{Fails only cross-node?}
    F -->|Yes| G[Check CNI agent, routes, tunnels, firewalls, MTU]
    F -->|No| H[Check selector labels, CNI enforcement, Pod events]
    D -->|Yes| I{Does ServiceIP:port connect?}
    I -->|No| J[Check Service, EndpointSlice, kube-proxy/eBPF]
    I -->|Yes| K[Check DNS, gateway, and application-layer errors]
    C --> L[Fix confirmed root cause]
    G --> L
    H --> L
    J --> L
    K --> L
```

This diagram represents an **investigative order**, not an absolute rule. For instance, a CNI may evaluate NetworkPolicy differently before vs. after Service NAT; a successful test to Pod IP does not guarantee Service traffic is permitted in every plugin. Read logs, events, plugin documentation, and verify both paths before concluding.

## 7. Practical Scenarios

### Scenario A — Wrong selector scope causes backend to be blocked

**Context:** `frontend` runs Pods with `role=caller`; `backend` runs Pods with `app=api` on TCP port 8080. DNS resolves `api.backend.svc.cluster.local`, EndpointSlice has Ready Pod addresses, yet API calls time out. There is a default-deny ingress policy in `backend`.

**Clue:** the existing allow policy only contains:

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: caller
    ports:
      - protocol: TCP
        port: 8080
```

**Diagnosis:** `podSelector` inside `from` only selects `role=caller` **within the `backend` namespace**, so it does not allow clients from namespace `frontend`. The NetworkPolicy syntax is valid; the bug is an unintended source selection scope.

**Remediation:** place `namespaceSelector` selecting `frontend` and `podSelector` selecting `role=caller` into **the same item** of `from`, as shown in `api-allow-frontend` in Section 3. If `frontend` is also egress-denied, open egress toward `backend` and DNS. Verify connection logs and test from the actual source Pod; never open `from: - {}` just to make the timeout go away.

### Scenario B — DNS stops working after enabling deny-egress

**Context:** calling the API by direct IP still succeeds, while calling by FQDN times out on DNS immediately after deploying an egress policy for the client.

**Clue:** the Pod's `/etc/resolv.conf` points to the cluster resolver, and the new egress rule only permits TCP 8080 to `backend`; there is no rule for UDP/TCP 53 or the corresponding DNS path. If the cluster uses NodeLocal DNSCache, the resolver may be a node-local address and not necessarily match CoreDNS Pod IPs.

**Remediation:** check the resolver from the failing Pod, verify the DNS mechanism and actual endpoint labels. Add the appropriate DNS rule, covering both UDP and TCP 53 where needed, then retest both FQDN and TCP to the backend. Never edit `/etc/resolv.conf` to point to a public DNS address to hide an internal policy mistake.

### Scenario C — Fails only across nodes

**Context:** client and API succeed when running on the same node; when the scheduler places the API on another node, connections time out even though labels and NetworkPolicies are unchanged.

**Hypothesis:** inter-node routes/tunnels, firewalls, CNI agents, or MTU are priority investigative paths. Inspect Pod IPs and hosting nodes for both the passing and failing cases, check events/agents on the involved nodes, and identify the actual encapsulation or direct-routing mode. Do not relax NetworkPolicies before having evidence that policy is actually blocking that flow.

## 8. Safe Changes and Verification

In a live cluster serving users, modifying NetworkPolicies can cause immediate widespread access loss. For significant changes, prepare manifests reviewed in GitOps/CI/CD, verify management paths, and prepare a rollback to a known-working policy. Never delete all policies in a namespace "to test if the network clears up".

```bash
# Example validating a prepared manifest without mutating the cluster.
kubectl apply --dry-run=server -f networkpolicy.yaml
kubectl diff -f networkpolicy.yaml

# Apply only after reviewing selector scope, sources/destinations, and impact.
kubectl apply -f networkpolicy.yaml

# Read back desired state and active rules.
kubectl -n backend describe networkpolicy api-allow-frontend
kubectl -n backend get networkpolicy api-allow-frontend -o yaml
```

`--dry-run=server` checks API acceptance of the manifest—it **does not validate** that the CNI will enforce it or that live traffic will flow. `kubectl diff` may exit with code `1` simply because differences exist; inspect the diff output. NetworkPolicy also does not require a Deployment rollout to take effect at the API level; when the dataplane updates and how it can be observed depend on the plugin.

After making changes, verify both **allowed** and **must-be-blocked** tests from the actual source namespace/Pod:

1. Does DNS resolve properly, and do TCP/UDP connection tests to the right target/port succeed?
2. Do Pod IP and Service IP behave appropriately, and does EndpointSlice have Ready endpoints?
3. Do namespace/Pod selector rules open access wider than intended? Test at least one unauthorized source.
4. Do Pods across different nodes behave identically? If failures occur only cross-node, inspect CNI/infrastructure before loosening rules.
5. Are application metrics, CoreDNS, CNI agents, and cluster events stable, with no new timeouts appearing on other workloads?

If a change causes an incident, restore the **verified policy version** through the standard configuration source; if an emergency action is required, record the cause, scope, and timestamp so configuration sync tools do not overwrite it unexpectedly. When escalating to networking/cloud teams, attach the source-destination-port matrix, Pod/node IPs, timestamps, events, logs, and connection test traces so they can check the right firewalls/routes.

## 9. Common Mistakes and How to Avoid Them

- **Looking only at NetworkPolicy in the destination namespace:** source egress can also isolate the Pod. Always inspect **both sides**.
- **Assuming two `from` items mean AND:** place `namespaceSelector` and `podSelector` inside **the same item** when both conditions must hold simultaneously.
- **Testing from a differently labeled debug Pod:** traffic allowed for a debug Pod does not prove traffic from the real workload is allowed.
- **Forgetting DNS:** default-deny egress can block domain lookups before application connections even begin.
- **Assuming a policy is enforced just because YAML exists:** verify the CNI plugin, agent status, and live tests.
- **Using `ping` instead of TCP/UDP tests:** ICMP does not accurately reflect NetworkPolicy behavior or application listeners.
- **Confusing HTTP `403` with a network drop:** an HTTP status code is a response from an application-layer component; inspect auth, gateway, or backend.
- **Deleting policies broadly to fix timeouts:** this can expose sensitive data across namespaces; make minimal evidence-based changes and verify unauthorized paths stay blocked.

### Self-Check Questions

1. A frontend Pod has deny-egress, and a backend Pod has a policy allowing ingress from frontend. Why does the connection still fail?
2. What is the difference between `from: [{namespaceSelector: ..., podSelector: ...}]` and two separate items under `from`?
3. Why can DNS time out after enabling default-deny egress while TCP connections to a Pod IP still succeed?
4. What evidence do you look for to distinguish a NetworkPolicy failure from a CNI/tunnel issue when only Pods on two different nodes cannot communicate?
5. What does `kubectl apply --dry-run=server` confirm—and what does it **not** confirm—about a NetworkPolicy?

### Official References

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): policy semantics, selectors, isolation, ingress/egress examples, and limitations.
- [Kubernetes — Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/): Pod, node, and Service networking model and connectivity components.
- [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/): Service, EndpointSlice, DNS, and traffic architecture.
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/): checking resolvers, CoreDNS, and name resolution errors.
- [Kubernetes — Debugging Clusters](https://kubernetes.io/docs/tasks/debug/debug-cluster/): investigating nodes and cluster components.
