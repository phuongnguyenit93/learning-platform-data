# Enforcing Traffic Policies Between Workload Groups

## Why Is Traffic Segmentation Needed in a Cluster?

In a Kubernetes cluster, multiple workloads coexist across nodes and namespaces: frontends receive user requests, APIs process business logic, databases store data, workers execute background tasks, and monitoring systems collect metrics. If every Pod can connect to every other Pod, a compromised workload can probe internal services or access resources outside its intended scope.

Network segmentation restricts communication flows based on workload roles. For instance, the frontend only needs to call the API; the API needs to access the database; the database does not need to accept direct connections from the frontend. When a Pod is compromised, network policies reduce lateral movement toward other workload groups.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, Kubernetes `NetworkPolicy` is the standard mechanism for describing allowed ingress and egress flows at the Pod level. Policies must be tied to meaningful workload and namespace labels, have clear default rules, and be tested on the cluster's actual CNI.

A segmentation design typically answers four questions:

- Which workloads need to communicate with which workloads?
- In which direction does communication occur: ingress, egress, or both?
- Over which protocols and ports?
- Should remaining flows be blocked or permitted?

## 1. Where Does NetworkPolicy Operate?

`NetworkPolicy` is a namespaced resource in the `networking.k8s.io/v1` API group. It selects one or more Pods in a namespace and specifies allowed inbound or outbound traffic.

`NetworkPolicy` takes effect only when the active network plugin/CNI supports and enforces `NetworkPolicy`. Successfully creating the object via the API server does not prove the dataplane has applied the rules. If the CNI lacks `NetworkPolicy` support, objects may exist without producing the expected traffic isolation.

Related layers:

| Component | Role |
|---|---|
| NetworkPolicy API | Stores selectors, directions, peers, protocols, and ports |
| CNI NetworkPolicy controller/dataplane | Watches policies and enforces rules on nodes/networks |
| Pod labels | Identify selected workloads and remote peer workloads |
| Namespace labels | Group administrative domains or environments |
| Service and EndpointSlice | Provide stable access points to backends; do not create security boundaries themselves |

Standard Kubernetes `NetworkPolicy` primarily controls L3/L4 traffic between Pods and IP addresses. It does not encrypt connections, authenticate application identities, or filter HTTP paths, methods, or request payloads. Those requirements call for TLS, application-layer authentication/authorization, service meshes, API gateways, or CNI-specific extensions.

## 2. Ingress and Egress

`NetworkPolicy` distinguishes two traffic directions from the perspective of the selected Pod:

- **Ingress:** connections entering the Pod.
- **Egress:** connections leaving the Pod.

Example request flow from frontend to API:

~~~mermaid
flowchart LR
    U[Client] --> F[Frontend Pod]
    F -->|TCP 8080| A[API Pod]
    A -->|TCP 5432| D[Database Pod]
    W[Worker Pod] -->|TCP 5432| D
~~~

For the frontend-to-API call to succeed, both ends must be checked:

1. The frontend's egress policy must allow connections to the API if the frontend is egress-isolated.
2. The API's ingress policy must allow connections from the frontend if the API is ingress-isolated.

Similarly, API-to-database traffic must be permitted by the API's egress policy and the database's ingress policy if both Pods are isolated in those respective directions. `NetworkPolicy` allows return traffic belonging to an already permitted connection; there is no need to create a separate reverse rule just for response packets of that connection.

Do not inspect policies solely on the destination side or solely on the source side. A flow can be blocked by an ingress policy at the destination or an egress policy at the source.

## 3. When Is a Pod Isolated?

Pods are not isolated by default. If no `NetworkPolicy` selects a Pod for a given direction, traffic in that direction is permitted according to `NetworkPolicy` semantics.

When one or more `NetworkPolicy` objects select a Pod for ingress, the Pod becomes ingress-isolated. Then, only ingress connections matching at least one allow rule across the applicable policies are accepted. Egress works identically: a Pod becomes egress-isolated when a policy selects it for the egress direction.

You can create a policy solely to isolate without opening any flows:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
~~~

This policy selects all Pods in the `shop` namespace and isolates ingress. Because no ingress rules are defined, no new ingress connections are allowed under that `NetworkPolicy`.

Default-deny egress is a separate policy:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

The second policy selects all Pods in the `shop` namespace and isolates egress. Applying both policies isolates all Pods in the namespace for both ingress and egress until policies permitting necessary flows are added.

For production workloads, explicitly specify `policyTypes` instead of relying on defaulting. When egress rules are present, Kubernetes often infers `policyTypes` to include `Ingress` and `Egress` if omitted; declaring it explicitly makes manifests easier to review and avoids misunderstandings.

## 4. How Kubernetes Combines Multiple NetworkPolicies

`NetworkPolicy` is an additive allow-list model. There is no rule priority order and no explicit deny rule in the standard API:

- If a Pod is not isolated in a direction, traffic in that direction is allowed by default.
- If a Pod is isolated in a direction, only traffic permitted by matching rules passes through.
- Allow rules from all `NetworkPolicy` objects selecting the Pod are unioned together.
- Another policy cannot use a deny rule to negate an allow rule granted by a different policy.

For example, policy A allows API Pods to access database port 5432, and policy B allows monitoring Pods to access database port 9187. Both flows are allowed when matching their rules; neither policy overrides the other based on order.

~~~mermaid
flowchart TD
    P[Pod selected by multiple policies] --> A[Allow rules from Policy A]
    P --> B[Allow rules from Policy B]
    P --> C[Allow rules from Policy C]
    A --> U[Union of all permitted flows]
    B --> U
    C --> U
    U --> D[Unmatched flows are blocked if Pod is isolated]
~~~

This is important when reviewing network privileges: to narrow access, you must find and modify/remove the policy granting broad access. Adding a narrow policy does not revoke access already granted by another broader policy.

## 5. Selectors Identifying Workloads at Both Ends

`NetworkPolicy` uses label selectors to choose Pods and peers. Three common forms exist:

| Selector | Scope |
|---|---|
| `podSelector` at `spec` level | Selects Pods in the namespace containing the `NetworkPolicy` |
| `podSelector` in a peer | Selects Pods in the same namespace as the policy if no `namespaceSelector` accompanies it |
| `namespaceSelector` in a peer | Selects Pods belonging to namespaces with matching labels |

If a single peer item contains both `namespaceSelector` and `podSelector`, both conditions must hold: the namespace must match its selector and the Pod within that namespace must also match its selector.

Example selecting frontend Pods in the `web` namespace:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: web
    podSelector:
      matchLabels:
        app: frontend
~~~

This example selects Pods labeled `app=frontend` inside the namespace labeled with name `web`. On modern Kubernetes versions, namespaces automatically carry the immutable `kubernetes.io/metadata.name` label; verify actual labels on older clusters or custom namespace setups.

Two separate peer items in the same list represent an OR choice:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        team: platform
  - podSelector:
      matchLabels:
        app: frontend
~~~

The rule above allows sources from Pods in any namespace labeled `team=platform`, OR Pods labeled `app=frontend` in the policy's own namespace. It does not mean a frontend Pod in the platform namespace must match both selectors.

### Choosing Security-Meaningful Labels

Labels used in policies become part of the security boundary. If an untrusted user can attach `role=trusted-client` to a Pod, they can make that Pod match an allow policy. Therefore:

- Use clear conventions such as `app`, `role`, `team`, and `environment`.
- Restrict RBAC for users who can create or modify Pod and namespace labels.
- Use admission policies to control sensitive labels if needed.
- Do not treat self-declared workload labels as cryptographic proof of identity.
- Review selector changes just like firewall rule changes.

## 6. Designing Segmentation Across Frontend, API, and Database Groups

Suppose the `shop` namespace contains three workload groups:

| Group | Label | Required Flows |
|---|---|---|
| Frontend | `app=frontend` | Call API on TCP 8080 |
| API | `app=api` | Accept from frontend TCP 8080; call database TCP 5432 |
| Database | `app=database` | Accept from API TCP 5432 |

Default model:

- Block ingress and egress for all Pods.
- Open DNS egress for Pods needing name resolution.
- Open frontend egress to the API.
- Open API ingress from the frontend.
- Open API egress to the database.
- Open database ingress from the API.

The following policies illustrate splitting rules by responsibility. Target ports must match the Pod port the application actually listens on; if a Service uses a `port` different from `targetPort`, verify the path through the CNI dataplane.

### Default-Deny for the Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: shop
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

This policy isolates both ingress and egress for all Pods in `shop`. After applying it, required flows must be opened with dedicated policies. Deploying default-deny in a live environment can disrupt DNS, health checks, metrics, external API calls, or internal connections; inventory flows before enabling it.

### Allowing Frontend to Call API

Egress from frontend:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 8080
~~~

Ingress to API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-frontend
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

These two policies open only TCP port 8080 from frontend Pods to API Pods within the `shop` namespace. If the API uses multiple ports, add only the genuinely required ports.

### Allowing API to Call Database

Egress from API:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
~~~

Ingress to database:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-from-api
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: api
      ports:
        - protocol: TCP
          port: 5432
~~~

The database does not need port 5432 opened to the frontend. If a worker needs database access, add a dedicated peer selecting the worker's exact label; do not open access to an entire namespace just because one workload group needs a connection.

## 7. Allowing Cross-Namespace Communication

In practice, frontend and API may live in different namespaces to separate teams or environments. In that case, peers require both `namespaceSelector` and `podSelector`.

Example where the API accepts connections only from the frontend in the `web` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-from-web-namespace
  namespace: services
spec:
  podSelector:
    matchLabels:
      app: catalog-api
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

The policy is created in the `services` namespace, so it applies only to Pods labeled `app=catalog-api` in that namespace. Permitted sources must simultaneously reside in namespace `web` and have label `app=frontend`.

Using only `namespaceSelector` permits all Pods in the selected namespace as sources. Using only `podSelector` matches Pods strictly within the policy's own namespace. Inspect YAML indentation carefully to avoid accidentally opening access to an entire namespace.

## 8. DNS When Default-Deny Egress Is Enabled

Pods typically need DNS to resolve Service names such as `catalog-api.services.svc`. When default-deny egress is applied, DNS queries will also be blocked unless an allow rule is present.

Example opening DNS to CoreDNS Pods in the `kube-system` namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: shop
spec:
  podSelector: {}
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

`k8s-app=kube-dns` is a common label for DNS Pods, though not all distributions use it. Verify the actual namespace, Pod labels, and DNS architecture before applying. Some clusters use NodeLocal DNSCache or DNS addresses not hosted directly on CoreDNS Pods; in such cases, peers and ports must match the real traffic path.

If DNS Pods are also ingress-isolated by a policy in `kube-system`, the policy on the DNS side must permit queries from Pods in `shop`. Opening egress at the source does not automatically open ingress at the destination.

## 9. Ingress Controllers, Health Checks, and Monitoring Systems

Default-deny ingress can block traffic from ingress controllers, load balancers, Prometheus, or health check systems. Include all legitimate sources in the communication matrix before enforcing.

Example where the API accepts traffic from an ingress controller in the `ingress-system` namespace:

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: ingress-system
        podSelector:
          matchLabels:
            app.kubernetes.io/component: controller
    ports:
      - protocol: TCP
        port: 8080
~~~

This is an illustrative rule snippet to include in a `NetworkPolicy` selecting the target Pod. Ingress controller labels vary by installation; fetch the real labels rather than assuming all controllers share the same selector.

Key considerations:

- Liveness/readiness probes executed by kubelet may follow a different network path than standard Pod traffic; behavior depends on the CNI, host networking, and node configuration.
- Nodes, `hostNetwork` Pods, load balancers, and NATed traffic can have differing semantics across CNIs.
- If Prometheus scrapes Pods directly, open ingress from the exact monitoring group and metrics port.
- If using a service mesh, sidecars may generate additional control plane, telemetry, and health check flows.

Do not add overly broad rules like permitting the entire cluster CIDR just to make health checks pass. Identify the true source, inspect CNI flow logs, and open only the required flows.

## 10. Using Ports, Protocols, and `ipBlock`

`NetworkPolicy` rules can restrict destination protocols and ports:

| Field | Meaning |
|---|---|
| `protocol` | `TCP`, `UDP`, or `SCTP` depending on CNI support |
| `port` | Destination port of the connection; can be numeric or a named Pod port |
| `endPort` | End of a port range when supported by cluster/CNI |
| `ipBlock` | IP/CIDR range allowed or excluded via `except` |

When using named ports, the name must match the port declared on the Pod. Numeric ports are generally easier to inspect in examples and troubleshooting.

Example allowing egress to an external IP range:

~~~yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.64/26
    ports:
      - protocol: TCP
        port: 443
~~~

The `203.0.113.0/24` range is a documentation-only address block, not a live Internet endpoint. `ipBlock` suits stable CIDRs such as partner networks or managed subnets. If an endpoint's IP changes frequently, rules quickly go stale; consider an egress gateway, proxy, or CNI-specific FQDN policy feature.

Standard `NetworkPolicy` has no hostname/FQDN field. You cannot specify `api.partner.example` in `ipBlock`; you must determine IP ranges or use CNI-supported extensions.

### Caution with NAT and Services

Connections to Services may undergo DNAT/SNAT or custom dataplane handling. With `ipBlock`, the source/destination addresses seen by the policy can depend on the order of policy enforcement and CNI NAT. When traffic passes through external load balancers or NodePorts, source IPs may also be rewritten.

Test policies along the exact access path your application uses: Pod IP, ClusterIP, ingress, NodePort, or load balancer. Do not assume the CIDR observed by a client is always the address seen by the policy.

## 11. NetworkPolicy Does Not Replace Other Security Layers

`NetworkPolicy` restricts connectivity, yet it does not authenticate callers at the application layer. A Pod permitted to reach an API still requires proper credentials, TLS, and authorization.

| Requirement | Appropriate Mechanism |
|---|---|
| Restrict which Pods can connect to which Pods | `NetworkPolicy` |
| Authenticate workload identity | ServiceAccount, workload identity, mTLS |
| Control API actions | Application/API gateway authentication and authorization |
| Encrypt traffic | TLS or mTLS |
| Filter HTTP methods/paths/headers | API gateway, ingress controller, or service mesh |
| Control Pod creation and label editing rights | RBAC and admission policies |
| Restrict access to Secrets | Kubernetes RBAC and secret management |
| Detect anomalous flows | CNI flow observability, network telemetry, and SIEM |

`NetworkPolicy` also does not cap CPU/memory, syscalls, or container kernel privileges. Combine it with Pod Security Standards, `securityContext`, seccomp, capability dropping, RBAC, and Secret management to establish defense in depth.

## 12. Safe Policy Rollout Process

Never turn on default-deny in a live namespace without knowing existing connections. A safe rollout process follows these steps:

1. Inventory active workloads, namespaces, labels, Services, and ports.
2. Build a source-destination, protocol, port, and purpose matrix for each flow.
3. Verify the CNI supports `NetworkPolicy` and understand implementation limits.
4. Standardize labels for frontend, API, database, worker, monitoring, and ingress controller workloads.
5. Create required allow policies and review selectors.
6. Apply default-deny per namespace or workload group within a controlled maintenance window.
7. Test DNS, health checks, business traffic, metrics, and external connections.
8. Monitor flow logs, `NetworkPolicy` events/metrics, and timeout errors.
9. Narrow broad rules or remove legacy policies after confirming no flows depend on them.
10. Store manifests in Git and review every selector/port change like a firewall change.

In critical environments, rolling out one namespace or Pod group at a time limits blast radius if a selector or rule is wrong.

## 13. Inspecting Policies with `kubectl` and Live Connectivity Tests

Commands to inspect state:

~~~bash
# List policies in a namespace or across the cluster
kubectl get networkpolicy -n shop
kubectl get networkpolicy -A

# View detailed selectors and rules
kubectl describe networkpolicy default-deny-all -n shop
kubectl describe networkpolicy api-from-frontend -n shop

# View Pod labels to cross-check podSelector
kubectl get pods -n shop --show-labels

# View namespace labels to cross-check namespaceSelector
kubectl get namespaces --show-labels

# View Services and EndpointSlices
kubectl get services,endpointslices -n shop
~~~

After applying policies, test from the actual source. If the application image includes suitable tools, `curl` or `nc` can check ports:

~~~bash
# From the frontend Pod, check the API
kubectl exec -n shop <frontend-pod> -- \
  curl --connect-timeout 3 http://<api-service>:8080/health

# From the frontend Pod, attempt direct database connection
kubectl exec -n shop <frontend-pod> -- \
  nc -vz -w 3 <database-service> 5432
~~~

In the segmentation model above, the request to the API is expected to succeed, while the direct connection from frontend to database is expected to be blocked. Commands work only if the image already includes those utilities; do not install extra tools into production containers just for testing.

Test at minimum:

- Permitted flows from the expected namespace and labels.
- Equivalent flows from an unpermitted Pod.
- UDP and TCP DNS.
- Correct and incorrect ports.
- Ingress from ingress controllers/monitoring.
- Egress to external dependencies.
- New connections and existing connections when policies change.

Some CNIs provide dedicated flow visibility or policy tracing tools. Use them to pinpoint which policy/rule allowed or blocked a connection rather than relying solely on application timeout errors.

## 14. Diagnosing Blocked Connections

When a request fails to reach a backend, check in order:

1. Are both source and destination Pods Running/Ready?
2. Does the Service have valid endpoints?
3. Is the application listening on the right port/protocol?
4. Is the source Pod egress-isolated?
5. Is the destination Pod ingress-isolated?
6. Does a policy allow the exact peer, port, and direction?
7. Do selectors match current labels?
8. Does the CNI enforce policies, and are flow logs available to confirm?

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Pod cannot resolve Service DNS | Default-deny egress blocks DNS or wrong DNS selector | Check UDP/TCP 53 rules, CoreDNS labels, and NodeLocal DNS |
| Frontend cannot reach API | Missing frontend egress allow or API ingress allow | Check both ends, namespace and Pod selectors |
| API fails calling database | Wrong port, wrong database label, or missing one policy direction | Compare target port, API egress, and database ingress |
| Policy exists yet traffic passes | CNI doesn't support/enforce or Pod isn't selected | Verify CNI and policy selectors |
| Monitoring cannot scrape | Missing ingress allow from monitoring namespace/Pods | Check metrics port and source labels |
| Traffic via ingress is blocked | Ingress controller not included in peer allow | Verify controller namespace, labels, and traffic path |
| `ipBlock` rule fails to behave as expected | NAT altered observed addresses | Check CNI, service translation, and actual source IP |
| Adding a policy did not reduce access | Allow policies are additive; another policy still opens the flow | List all policies selecting the Pod and remove overly broad rules |
| Some nodes behave differently | CNI agent/dataplane out of sync or node error | Inspect CNI daemons, logs, and per-node flow visibility |

`NetworkPolicy` typically drops connections silently, so applications often see timeouts rather than explicit rejection messages. Combine selector inspection, CNI logs, and flow telemetry to distinguish policy drops from DNS, Service, port, or application failures.

## 15. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Creating default-deny while forgetting DNS | Pods cannot resolve Service names | Add DNS rules matching the cluster architecture |
| Opening only ingress at destination | Source is egress-isolated so connections still fail | Check policies at both source and destination |
| Overly broad `namespaceSelector` | All Pods across multiple namespaces are permitted | Combine `namespaceSelector` with `podSelector` |
| Using easily editable labels as trust boundaries | Other workloads can self-assign labels to match rules | Restrict RBAC and enforce admission controls |
| Assuming policies have priority ordering | Broad allow rules in another policy remain active | Review the union of all policies selecting a Pod |
| Using `ipBlock` for dynamic IPs | Changing endpoint IPs make rules stale | Use an egress gateway/proxy or CNI FQDN features |
| Assuming `NetworkPolicy` filters HTTP paths | Unwanted application requests pass over open ports | Use an API gateway or service mesh |
| Enabling policies cluster-wide at once | DNS, metrics, or operational flows break | Roll out per namespace and test |
| Failing to verify the CNI | Manifests exist without enforcement | Verify dataplane capabilities and status |

## 16. Metrics and Long-Term Governance

To maintain effective segmentation, monitor:

- `NetworkPolicy` counts per namespace and number of selected Pods.
- Dropped flows by source, destination, port, and reason.
- Connection or DNS error rates following policy changes.
- CNI agent health and policy synchronization status on nodes.
- Rules with overly broad peers, large `ipBlock` ranges, or unnecessary port ranges.
- Changes to namespace labels and workload labels affecting selectors.

Every policy should have an owner, purpose, workload group, explanatory ticket or doc, and a review process. When a service is retired, review and delete unused rules. Avoid keeping legacy policies merely because no one knows which flows still depend on them.

## 17. Self-Check Questions

1. Does creating a `NetworkPolicy` guarantee the CNI is enforcing the rules? **No.** The CNI must support and implement `NetworkPolicy`.
2. Is a Pod ingress-isolated if no policy selects it for ingress? **No.** Under standard semantics, that direction is permitted by default.
3. If both frontend egress and API ingress are isolated, what must be opened? **Both an egress rule from frontend and an ingress rule at the API for the same flow.**
4. Are allow policies combined by priority order or by union? **By additive union; there is no priority order and no standard deny rule to override another allow.**
5. What does a peer containing both `namespaceSelector` and `podSelector` mean? **Both the namespace and the Pod must match their selectors.**
6. Why does default-deny egress often break DNS? **Because DNS queries are egress traffic and require a matching allow rule.**
7. Does standard `NetworkPolicy` filter HTTP paths or authenticate users? **No.** It primarily restricts L3/L4 traffic; application-layer mechanisms or a service mesh are required for that.
8. Why must labels used in selectors be protected? **Anyone able to modify labels could make a workload match an unintended allow policy.**

Effective traffic segmentation starts from an accurate communication matrix between workload groups. Use `NetworkPolicy` to isolate ingress and egress, open only exact peers/protocols/ports, protect labels, and preserve DNS and necessary operational flows. Because allow rules are additive, you must review all policies selecting a given Pod. Finally, verify enforcement on the CNI and test both permitted and blocked paths to ensure policies reflect the intended security boundaries.
