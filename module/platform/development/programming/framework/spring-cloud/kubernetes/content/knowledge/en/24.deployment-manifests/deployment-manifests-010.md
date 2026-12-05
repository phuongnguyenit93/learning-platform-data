# NetworkPolicy for the API Server, Application, and Management Endpoints

This lesson belongs to the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module. Its goal is to identify and declare the network connections a Spring application actually needs: calling the Kubernetes API for discovery/config, calling business services, receiving notifications from Configuration Watcher, and exposing management endpoints to authorized callers.

NetworkPolicy controls connectivity at the IP, protocol, and port layer. It does not replace ServiceAccount/RBAC, HTTP authentication, TLS, or Actuator endpoint configuration. An application with sufficient permission to read ConfigMaps can still fail to reach the API server; a Pod with an exposed management port must still authenticate and authorize callers at the application layer.

## 1. Objectives and practice model

After this lesson, you will be able to:

- Build a connectivity matrix before writing policies and open only required paths.
- Distinguish ingress, egress, target Pod selectors, and peer selectors.
- Write policies for DNS, the API server, business HTTP traffic, and a separate management port.
- Recognize limits when the API server or DNS is not a regular Pod, especially with NAT and NodeLocal DNSCache.
- Verify both allowed connections and connections that must be blocked from the exact source Pods.
- Distinguish network errors from TLS, authentication, RBAC, and HTTP authorization errors.

The running scenario uses `catalog-service` in the `training` namespace. The application listens for business traffic on TCP `8080`, management on TCP `9090`, calls `inventory`, and uses selected Spring Cloud Kubernetes integrations.

The namespaces and labels below are **lab conventions** and must be verified against your real cluster before applying:

| Component | Namespace | Pod label in lab | Role |
| --- | --- | --- | --- |
| Catalog | `training` | `app: catalog-service` | Application to protect |
| Checkout | `training` | `app: checkout` | Business HTTP client allowed to call catalog |
| Inventory | `training` | `app: inventory` | Service catalog is allowed to call outbound |
| Gateway | `ingress-system` | `app: ingress-gateway` | Proxy forwarding business requests into catalog |
| Configuration Watcher | `platform-config` | `app: configuration-watcher` | Sends management HTTP notifications when the architecture uses this path |
| Metrics collector | `observability` | `app: metrics-collector` | Scrapes metrics over the management port |
| Cluster DNS | `kube-system` | `k8s-app: kube-dns` | Assumes standard CoreDNS in the example |

Additional assumptions: the CNI supports NetworkPolicy enforcement, namespaces already exist, workloads use regular Pod networking, and no other policy already allows all traffic to catalog. DNS/gateway labels in particular must be checked because they vary across distributions.

## 2. Building a connectivity matrix by Spring feature

First identify **which process** initiates each connection, not just the framework name:

| Source → Destination | Target protocol/port in lab | When is it needed? |
| --- | --- | --- |
| Gateway → Catalog | TCP `8080` | Public business routes passing through gateway |
| Checkout → Catalog | TCP `8080` | Permitted internal service communication |
| Catalog → Inventory | TCP `8080` | Calling business dependency |
| Catalog → DNS | UDP and TCP `53` | Resolving Services or required domains |
| Catalog → Kubernetes API | HTTPS; observed address/port depends on cluster | Direct DiscoveryClient or reading ConfigMap/Secret via API |
| Watcher → Catalog | TCP `9090` | HTTP notification mechanism to configured management endpoint |
| Metrics collector → Catalog | TCP `9090` | Scraping enabled metrics endpoint |

If using only Kubernetes Service/DNS and mounted Pod configuration, catalog does not automatically need egress to the API server. If using HTTP DiscoveryClient via DiscoveryServer, the API call path may reside on the server rather than each application. [Spring Cloud Kubernetes: DiscoveryClient types](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Spring Cloud LoadBalancer also does not dictate a single policy. If it picks Pod IPs from DiscoveryClient, business traffic may go straight to the selected Pod; policies must permit the **actual destination**, not just the Service address visible to the person writing config.

ConfigMap reads and Secret reads both go through the API server, so they can share the same network path to the API. Distinguishing which resource types and namespaces are readable is the job of RBAC. Standard NetworkPolicy cannot express “allow get ConfigMap while denying get Secret”.

```mermaid
flowchart LR
    G[Gateway] -->|TCP 8080| C[Catalog]
    U[Checkout] -->|TCP 8080| C
    W[Configuration Watcher] -->|TCP 9090| C
    M[Metrics collector] -->|TCP 9090| C
    C -->|TCP 8080| I[Inventory]
    C -->|UDP and TCP 53| D[Actual Pod DNS]
    C -->|HTTPS if using API integration| A[Kubernetes API]
```

These are unidirectional connection initiations. Return packets for permitted connections are handled via connection tracking; you do not need to open a reverse business rule just for responses to flow back.

## 3. Foundational rules to understand

### 3.1. Policies only take effect when an enforcer exists

The API server accepting YAML does not prove the CNI is blocking or allowing traffic properly. A cluster without suitable enforcement can store NetworkPolicies while traffic still passes freely. [Kubernetes: NetworkPolicy and CNI requirements](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Therefore, you must know your cluster's CNI, enforcement mode, and platform exceptions. Verifying live traffic is part of deployment, not merely running `kubectl apply`.

### 3.2. Ingress and egress are isolated independently

Inside a NetworkPolicy:

- `spec.podSelector` selects the Pods protected by the policy in the policy's namespace.
- `policyTypes: [Ingress]` scopes inbound control.
- `policyTypes: [Egress]` scopes outbound control.
- `ingress[].from` and `egress[].to` select permitted peers.
- `ports` selects destination ports and protocols, not ephemeral client source ports.

A Pod A → Pod B connection requires A's egress and B's ingress to both allow it if both sides are isolated. Opening ingress on catalog does not automatically fix blocked egress on watcher or checkout.

### 3.3. Allow policies are additive

Policies do not behave like a top-down ordered firewall list. With standard NetworkPolicy, allow rules applying in the same direction are unioned; an isolating policy does not override another policy that grants broad access.

If the namespace has a policy selecting all Pods with `ingress: [{}]`, adding a policy allowing only watcher will not narrow management access. Inspect all policies selecting the Pods, not only the newly added file.

### 3.4. Selectors in the same peer are ANDed; separate peers are ORed

To allow only watcher Pods **inside** the `platform-config` namespace, both selectors must live in the same peer entry:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: platform-config
    podSelector:
      matchLabels:
        app: configuration-watcher
```

Splitting them into two list items widens the scope:

```yaml
# Easily miswritten example; do not use to achieve the goal above.
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: platform-config
  - podSelector:
      matchLabels:
        app: configuration-watcher
```

The second version allows all Pods in `platform-config` **or** Pods carrying the watcher label in the policy's own namespace. A peer with only `podSelector` evaluates in the policy's namespace; a peer with only `namespaceSelector` does not restrict Pod labels.

Additionally, omitting `ports` in an allow rule can open every port to the selected peers. [Kubernetes API: NetworkPolicy peer and rule semantics](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/).

The namespace label `kubernetes.io/metadata.name` selects by namespace name in the example. You must still verify Pod labels and permissions to modify labels/deploy workloads: standard NetworkPolicy does not authenticate a request's HTTP identity or ServiceAccount. [Kubernetes: Well-known namespace labels](https://kubernetes.io/docs/reference/labels-annotations-taints/).

## 4. Separating Spring Boot's business port and management port

### 4.1. Why a dedicated port helps

If business routes and `/actuator/refresh` both sit on TCP `8080`, a policy allowing gateway onto `8080` cannot permit `/api/**` while blocking `/actuator/**`. NetworkPolicy does not inspect HTTP paths, methods, or tokens.

The lab moves management to `9090` for a clean L4 boundary. Illustrative Spring Boot configuration:

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
```

`prometheus` only exposes an endpoint when the project integrates the corresponding metrics library; omit it if metrics are not needed. The example does not yet enable `refresh`. Only add state-mutating endpoints when supported by your libraries, actually used by the architecture, and protected with proper HTTP authentication/authorization.

`management.server.port` creates a dedicated management listener; declaring `containerPort` or a Service alone does not make the application listen on that port. If management is configured to bind only to loopback, other Pods cannot reach it even if policies allow it. [Spring Boot: Changing management port and address](https://docs.spring.io/spring-boot/how-to/actuator.html).

### 4.2. Health probes still test the business port

`add-additional-paths` exposes liveness/readiness health groups at `/livez` and `/readyz` on the main port. This avoids situations where the management server responds while the business HTTP server is failing. [Spring Boot: Probes on the application port](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

The relevant Pod template snippet can declare:

```yaml
spec:
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      containers:
        - name: app
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /livez
              port: http
```

This snippet is meant to be merged into an existing Deployment, not used as a complete Deployment. If Spring Security is present, allow probe callers to hit the exact health paths by design; do not open all of Actuator to fix a `401`.

### 4.3. Service and public ingress path

Internal Service for the lab:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-service
  namespace: training
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  type: ClusterIP
  selector:
    app: catalog-service
  ports:
    - name: http
      port: 8080
      targetPort: http
    - name: management
      port: 9090
      targetPort: management
```

Gateway/Ingress routes business traffic only to port `http`; do not create a public route to `management`. The annotation describing the management location can be used by Configuration Watcher; it does not automatically enable endpoints, open policies, or grant HTTP permissions.

Watcher configuration must align with the actual port/path. If choosing broker messaging instead of HTTP notifications, the connectivity matrix must change to the corresponding broker path. [Spring Cloud Kubernetes: Watcher and management port](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Omitting port `9090` from the Service is not sufficient isolation: other Pods can still attempt to call the Pod IP directly if networking and policies allow it. Conversely, having a management Service port does not mean that port must be made public.

## 5. Isolating catalog and opening required ingress sources

### 5.1. Baseline policy for the specific workload

The following policy selects catalog in `training`, placing both ingress and egress into an isolated state according to CNI semantics:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-isolate
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: catalog-service
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

This policy does not select checkout, inventory, or the entire namespace. A namespace-wide baseline is a different administrative choice and must cover the needs of every selected workload. [Kubernetes: Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/).

### 5.2. Allowing gateway and checkout to the business port

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-business-ingress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: catalog-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: ingress-gateway
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: training
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 8080
```

This grants connection acceptance from selected peers, not authorization to call a specific list of HTTP paths. Gateway must restrict routes at L7, while the application still enforces business authentication/authorization.

### 5.3. Opening the management port only to watcher and metrics collector

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-management-ingress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: catalog-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-config
          podSelector:
            matchLabels:
              app: configuration-watcher
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: metrics-collector
      ports:
        - protocol: TCP
          port: 9090
```

Both watcher and metrics collector having connectivity to `9090` means NetworkPolicy cannot stop the collector from attempting to call the refresh path on that same port. Use HTTP identities and per-endpoint/method permissions so the collector only scrapes metrics and watcher only performs granted actions.

Do not treat a label like `app: configuration-watcher` as HTTP authentication proof. Controlling who can create Pods, edit labels, or deploy into trusted namespaces is an essential companion part of the design.

## 6. Opening egress to DNS and business services

### 6.1. DNS must have both required UDP and TCP paths

When isolating egress, Service names may fail to resolve even when policies to the target application are right. Assuming DNS consists of Pods labeled `k8s-app: kube-dns` in `kube-system`, use:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-dns-egress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: catalog-service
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
```

Do not open UDP/TCP `53` to all destinations just because you have not identified the resolver yet. Check the DNS Service, EndpointSlices, and Pod DNS config; the `cluster.local` domain in this lesson is an assumption, not a constant across all clusters. [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

If DNS Pods also have isolated ingress, the DNS side must permit the corresponding sources. Policies on catalog govern only catalog's outbound direction.

### 6.2. NodeLocal DNSCache is a different case

Pods may use a node-local resolver instead of calling CoreDNS Pods directly. In that case, a policy selecting only CoreDNS by label may not match the actual first hop.

Determine the actual nameserver, how your CNI handles node-local/host-network traffic, and existing platform policies. You may need rules for the resolver address or CNI-specific mechanisms; do not copy a link-local address blindly from another cluster. [Kubernetes: NodeLocal DNSCache](https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/).

### 6.3. Allowing catalog to call inventory

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-inventory-egress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: catalog-service
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: training
          podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
```

The policy selects inventory Pods by label, not the Kubernetes Service by name. In the lab, the inventory Service and target Pods both use port `8080` to avoid confusing Service port with target port.

If inventory also needs ingress isolation and catalog is a permitted source in the lab, declare on the receiving side:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-from-catalog
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: training
          podSelector:
            matchLabels:
              app: catalog-service
      ports:
        - protocol: TCP
          port: 8080
```

This policy affects inventory, not just catalog. If inventory has other clients, document all needed sources before isolating it.

## 7. Allowing connections to the Kubernetes API server

### 7.1. Network permissions and API permissions are two separate layers

Direct DiscoveryClient or API config integration typically requires HTTPS connectivity to the API server. For the feature to work, all of the following are needed simultaneously:

1. DNS/routing and policies permitting access to the actual address/port.
2. Proper certificate and hostname validation using the appropriate CA.
3. Valid workload credentials.
4. RBAC for the resource, verb, and namespace requested by the client.

A policy opening TCP to the API does not grant `list services` permission. A Role allowing `get configmaps` also does not open the network path.

An application only needs to call the API when its chosen features require it. Components not needing the API should omit this egress rule and avoid automounting credentials just to match a generic template.

### 7.2. There is no single CIDR/port that works across every cluster

An application may see Service `kubernetes.default` on port `443`, while the dataplane translates it to a control-plane endpoint on another port, such as `6443`. The API server may also sit outside the Pod network or be a managed endpoint.

Whether NAT occurs before or after NetworkPolicy enforcement is not standardized across every combination of CNI, Service implementation, and provider. Thus, a rule targeting only ClusterIP `:443` or only backend `:6443` is not a universal template.

Do not select the API server with `namespaceSelector`/`podSelector` just because its name includes Kubernetes: the control plane may not be a regular Pod, may use `hostNetwork`, or may live outside the cluster.

### 7.3. Template for an identified endpoint

The following policy only illustrates a case where platform enforcement has been confirmed to see the API server at a **specific address, TCP 6443**. `192.0.2.10/32` is a documentation address and **must be replaced before applying** with your cluster's verified address/port:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-apiserver-egress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: catalog-service
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 192.0.2.10/32
      ports:
        - protocol: TCP
          port: 6443
```

If the cluster enforces against the Service VIP, the address/port must match that behavior. If there are multiple API endpoints or dual-stack, cover all IPv4/IPv6 paths actually used rather than just whichever endpoint happened to answer during a test.

Standard `ipBlock` accepts CIDRs, not hostnames. For managed endpoints with changing IPs, use platform-managed mechanisms or CNI-extended policies if available and verified. A CNI's service/entity/FQDN extension is not a field you can arbitrarily place inside a `networking.k8s.io/v1 NetworkPolicy`.

Do not open `0.0.0.0/0` on `443` or the entire node network as a blanket fix. Permitted ranges must come from operational data with a plan for updating when endpoints change.

### 7.4. Gathering information to write the rule

Operators with inspection permissions can check:

```powershell
kubectl get service kubernetes -n default -o yaml
kubectl get endpointslices -n default -l kubernetes.io/service-name=kubernetes -o yaml
```

Not every managed cluster publishes full backends via these objects. If data is absent or does not reflect enforcement, get details from the platform team and observe the dataplane/CNI. Seeing a single IP in the Service is not enough to prove how to write the policy.

Test both initial connections and reconnections after a watch drops. A watch connection held open before changing policies can skew tests; existing-connection behavior depends on the implementation.

## 8. Policies on the watcher, metrics, and gateway sides

The policies above govern only catalog, except the explicitly noted inventory policy. If watcher has isolated egress in `platform-config`, add the path to catalog TCP `9090` in watcher's policy set.

Example **rule to merge** into watcher's egress configuration:

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: training
        podSelector:
          matchLabels:
            app: catalog-service
    ports:
      - protocol: TCP
        port: 9090
```

This is not a complete policy for watcher. Watcher may also need DNS, the Kubernetes API, discovery, and a broker depending on the actual architecture. Creating a new Egress policy containing only this rule can isolate watcher and break those paths unless permitted by another policy.

Similarly, a metrics collector or gateway with isolated egress needs policies in its own namespace allowing the corresponding destinations. An ingress allow on catalog does not override an egress deny on the source.

Watcher's port/path configuration, Service annotation, Actuator exposure, and HTTP authorization must stay aligned. If `404`, `401`, or `403` comes back from the application, an HTTP response already arrived; do not automatically widen NetworkPolicy.

With Spring Cloud Bus, design the path to the broker, broker permissions, and notification scope. Opening the management port to watcher does not replace messaging paths; keep rules used by the architecture and remove unneeded ones.

## 9. Limits to factor in for health and the control plane

### 9.1. Traffic from nodes and `hostNetwork`

Standard NetworkPolicy is not a comprehensive mechanism to isolate nodes from Pods. The standard model makes exceptions for traffic from the node where the Pod runs, and behavior with `hostNetwork` depends on the plugin's ability to distinguish traffic.

Therefore, do not use a test from a node to conclude peer Pods are blocked. If a gateway or monitoring agent uses `hostNetwork`, the Pod selectors in the examples may not behave like regular Pod networking.

If host traffic control is required, evaluate platform host-policy/firewall features and verify separately; do not express that requirement with a standard policy and assume it is satisfied.

### 9.2. Probes, listeners, and test paths

Kubelet typically calls probes from the node to the Pod. Verify actual behavior on your cluster's CNI and configuration, especially when extra host policies exist. Do not open ingress from all namespaces just to turn probes green.

Probes on the management port can succeed while the business listener fails; the example uses `/livez` and `/readyz` on `8080` to test the main HTTP server directly. Liveness should not hard-depend on an external system that causes every Pod to restart when the API server or database has an outage.

### 9.3. Paths you must not use as sole proof

- `kubectl port-forward` travels through a separate control/stream path; succeeding through it does not prove policy from a real Pod client is right.
- Calling from a personal laptop or node does not replace testing from the source namespace and labels under control.
- `kubectl auth can-i` queries Kubernetes API authorization, not network reachability.
- Image pulls performed by kubelet are not HTTP egress initiated by the catalog process; `ImagePullBackOff` requires investigating the corresponding registry path.

Standard NetworkPolicy also does not establish TLS, authorize by HTTP path, select ServiceAccounts as peers, or provide allow/drop logs in a standard format. Use CNI observability when dataplane evidence is needed.

## 10. Applying in a controlled manner in the lab

The commands below guide learners on an authorized test cluster; the lesson does not assume they have already been executed.

### 10.1. Pre-flight checks

```powershell
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get pods -n training --show-labels
kubectl get pods -n platform-config --show-labels
kubectl get pods -n observability --show-labels
kubectl get pods -n ingress-system --show-labels
kubectl get pods -n kube-system -l k8s-app=kube-dns --show-labels
kubectl get networkpolicy -n training
```

Cross-check the CNI, actual DNS, active cluster-wide policies or extensions, and permissions to manage namespaces/labels. Do not conclude from an empty last command that the platform has no other policies.

Before executing, finalize the API server address/port and adjust DNS rules for your cluster. Assuming the adjusted policies are saved as `catalog-networkpolicy.yaml` in the lab project:

```powershell
kubectl apply --dry-run=server -f .\catalog-networkpolicy.yaml
kubectl diff -f .\catalog-networkpolicy.yaml
kubectl apply -f .\catalog-networkpolicy.yaml
kubectl describe networkpolicy -n training
```

Server-side dry-run checks structure and API requests, not CNI enforcement. Apply the full required configuration set per lab procedures to avoid leaving an isolating baseline active for long without declared DNS/API paths.

Policy enforcement is asynchronous; there may be a transient window where connections do not yet reflect final state. Observe new connections and application retry behavior rather than checking only an already-open TCP session.

### 10.2. Preparing test sources with the right network identity

In the lab, use real client Pods or an authorized diagnostic container sharing the network namespace of the Pod under test. An arbitrary debug Pod with a different namespace/label is not subject to the same policy set.

The sample commands below assume source Pods already include `curl` and `nslookup` via a platform-approved image/diagnostic tool. Do not install extra utilities into production images just to complete the exercise.

```powershell
$catalogPod = kubectl get pods -n training -l app=catalog-service -o 'jsonpath={.items[0].metadata.name}'
$checkoutPod = kubectl get pods -n training -l app=checkout -o 'jsonpath={.items[0].metadata.name}'
$watcherPod = kubectl get pods -n platform-config -l app=configuration-watcher -o 'jsonpath={.items[0].metadata.name}'
```

If multiple replicas exist, clearly select the Pod and node for each test; repeat as needed to detect per-node differences. Confirm variables hold valid Pod names before proceeding.

### 10.3. Testing DNS and dependencies

```powershell
kubectl exec -n training $catalogPod -- nslookup inventory.training.svc.cluster.local
kubectl exec -n training $catalogPod -- curl --connect-timeout 2 --max-time 5 -sS http://inventory.training.svc.cluster.local:8080/api/ping
```

`/api/ping` is a GET verification endpoint provided by the lab application; substitute an appropriate endpoint if your project uses another path. DNS testing should cover both UDP and TCP with suitable DNS tools; one successful `nslookup` does not prove every required DNS path works.

If DNS fails while connecting to a known destination IP succeeds, investigate the resolver first. If DNS succeeds yet TCP times out, check policies on both ends, ports, and the Service/Pod path. [Kubernetes: Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/), [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

### 10.4. Testing business and management ingress

```powershell
kubectl exec -n training $checkoutPod -- curl --connect-timeout 2 --max-time 5 -sS http://catalog-service.training.svc.cluster.local:8080/api/ping
kubectl exec -n training $checkoutPod -- curl --connect-timeout 2 --max-time 5 -sS http://catalog-service.training.svc.cluster.local:9090/actuator/health
kubectl exec -n platform-config $watcherPod -- curl --connect-timeout 2 --max-time 5 -sS http://catalog-service.training.svc.cluster.local:9090/actuator/health
```

The checkout → `8080` test must reach the business endpoint. Checkout → `9090` must be rejected at the network layer in the lab model with no other allow rules. Watcher → `9090` must connect; the final HTTP status depends on endpoint security.

Do not interpret `401` or `403` as NetworkPolicy blocking the port: they typically indicate the server received the request and answered at the HTTP layer. For state-mutating management endpoints, use valid credentials per lab mechanisms and verify action permissions; do not remove security just to make tests pass.

### 10.5. Testing the API server via the real path

If the Pod genuinely uses API integration and has the CA mounted per in-cluster configuration, you can use an unauthenticated request without a token to separate TLS/connectivity checks from RBAC:

```powershell
kubectl exec -n training $catalogPod -- curl --connect-timeout 2 --max-time 5 --cacert /var/run/secrets/kubernetes.io/serviceaccount/ca.crt -sS https://kubernetes.default.svc/version
```

An HTTP response, even if denied for anonymous access, confirms the request reached the endpoint over valid TLS. That result does not prove the client uses the right token or has discovery/config RBAC. Afterward, verify with the application's actual Kubernetes client, without printing tokens to the terminal and without using `-k` to skip certificate checks.

## 11. Allow and deny verification matrix

Fill in actual results along with CNI, timestamp, source Pod/node, and target address. Open a new connection for each test after policies have converged.

| Connection | Lab expectation | If unexpected, inspect first |
| --- | --- | --- |
| Checkout → Catalog `8080` | Connects | Source/target labels, catalog ingress, checkout egress, and listener |
| Gateway → Catalog `8080` | Connects | Gateway namespace/label, `hostNetwork`, and proxy path |
| Checkout → Catalog `9090` | Blocked at L3/L4 | Other allow rules, OR-split selectors, or unenforced policy |
| Gateway → Catalog `9090` | Blocked at L3/L4 | Public/management ports exposed together or overly broad policy |
| Watcher → Catalog `9090` | Connects, HTTP per permissions | Catalog ingress, watcher egress, port/path, and HTTP identity |
| Metrics collector → Catalog `9090` | Connects, only permitted endpoints at L7 | Metrics registry/exposure and authorization |
| Untrusted Pod → Catalog | Blocked for controlled Pod network traffic | Labels, namespace, additive policies, and enforcement |
| Catalog → Inventory `8080` | Connects | Catalog egress and inventory ingress |
| Catalog → Actual DNS | DNS works over required protocols | CoreDNS/NodeLocal, port 53, and receiver side |
| Catalog → Kubernetes API | Needed only with API integration; TLS and function must pass | NAT, actual endpoint, CA, token, and RBAC |
| Catalog → Lab-owned test destination outside allowlist | Blocked within policy scope | Other egress policies, host exceptions, and CNI extensions |

Metrics collector and watcher both reaching the same port do not automatically share the same HTTP permissions. Add a test verifying the collector is denied refresh actions at L7 if the architecture exposes that endpoint.

Do not prove only the allowed paths. A deployment with only positive tests can overlook a policy allowing all traffic.

## 12. Distinguishing errors and investigating by layer

| Symptom | Likely layer | What to cross-check |
| --- | --- | --- |
| `UnknownHostException`/DNS timeout | DNS | Actual nameserver, UDP/TCP, CoreDNS/NodeLocal, and resolver config |
| TCP timeout | Network/dataplane | Policies on both ends, routing, listener, and observed flows |
| Connection refused | Listener/destination or network reject | Is process listening, right `targetPort`, endpoint, and CNI behavior |
| TLS handshake/certificate error | TLS | CA, hostname, proxy, and truststore |
| HTTP `401` from API | API authentication | Token, expiration, audience, and credential loading mechanism |
| HTTP `403` saying cannot list/get/watch | API authorization | ServiceAccount, RBAC, namespace, and resource |
| HTTP `401/403` from Actuator | Application security | HTTP identity and endpoint/method permissions, including CSRF policies |
| HTTP `404` on management | Exposure/path/port | Does endpoint exist, is it exposed, right base path and listener? |
| Readiness green yet business requests fail | Health scope | Which listener the probe checks and actual startup/dependencies |
| Watch keeps running after policy change | Existing connection | Open a new connection; CNI handling of established sessions |
| Apply succeeds yet all sources still connect | Enforcement or another allow rule | CNI, selectors, broad policies, `hostNetwork`, and test source |

An HTTP error response does not mean the entire network is always right, yet it is reason enough not to blindly open more CIDRs/ports. Gather actual addresses/ports, client logs, and CNI flows before changing the design.

When rolling back in the lab, restore a known-working manifest set and re-verify functionality. Deleting an allow rule while keeping an isolating baseline can leave the application disconnected; adding an allow-all rule as a temporary patch can leave forgotten broad access behind.

## 13. Hands-on lab and completion criteria

Perform in a managed lab environment:

1. Confirm CNI, Pod/namespace labels, DNS resolver, and actual API server path.
2. Write the connectivity matrix for selected Spring Cloud Kubernetes features; omit API/watcher/broker paths if the application does not use them.
3. Separate business and management listeners, and configure probes alongside proper HTTP security.
4. Adjust and apply the isolation, ingress, and egress policy set; do not use documentation CIDRs as real config.
5. Test from the exact source Pods, including DNS, API, business HTTP, watcher/metrics, and paths that must be blocked.
6. Trigger a controlled watch reconnect or new Pod creation to verify behavior after network changes.
7. Save connectivity evidence and classify errors by DNS, TCP, TLS, authentication, RBAC, or HTTP authorization.
8. Re-read all policies selecting the workload to ensure no broad allow rule negates your narrowing goal.

Sample handoff template for the practice project:

```text
Selected workload/namespace/labels: ...
CNI and enforcement mode: ...
Actual DNS resolver: ...
API endpoint seen from dataplane, port, and info source: ...
Business flows to allow: ...
Management flows to allow and corresponding HTTP permissions: ...
Relevant platform-level policies or exceptions: ...
Allowed tests: ...
Blocked tests: ...
hostNetwork/node/NAT and existing-connection limits: ...
Endpoint update or rollback plan: ...
```

Completed when you can explain why each flow is opened, prove out-of-scope flows are properly controlled, and know which protection layer owns IP/ports, TLS, RBAC, and management endpoint permissions.

### Self-check questions

1. Why can a ServiceAccount with `list services` permission still fail to call the Kubernetes API?
2. If you allow only DNS UDP `53`, in what case do you still need to check TCP or another resolver?
3. How do namespace and Pod selectors in the same peer differ from splitting them into two peers?
4. Why is a policy selecting only the API Service ClusterIP `:443` not guaranteed to work on every CNI?
5. Can a policy allowing gateway onto port `8080` block `/actuator/refresh` also on `8080`?
6. Why must a metrics collector allowed onto `9090` still be restricted in HTTP permissions separately from watcher?
7. Why is `kubectl port-forward` or a request from a node not full proof for Pod → Pod connectivity?
8. Is a new NetworkPolicy guaranteed to immediately sever an already-open watch connection?
9. If adding a narrow policy still lets an unauthorized source connect, how do you inspect additive policies?
10. When switching from direct DiscoveryClient to DNS or DiscoveryServer, where must the connectivity matrix change?
