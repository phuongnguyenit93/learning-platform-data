# Testing Networking, Service Discovery, and Access Permissions

## 1. Testing Goals

A Kubernetes workload can be in the `Running` state yet still fail to use a service. A Pod may fail to resolve DNS names, a Service may have no endpoints, a NetworkPolicy may drop traffic, `port`/`targetPort` may mismatch, or a ServiceAccount may lack permissions to call the Kubernetes API.

Therefore, network and access testing must verify the entire path from client to dependency while distinguishing connectivity failures from authentication and authorization failures.

In the container orchestration module, relevant components include:

- **Pod networking:** Each Pod has an IP address and communicates through the CNI.
- **Service discovery:** DNS and Services help clients locate target workloads without knowing fixed Pod IPs.
- **Service routing:** A Service selects Pods via label selectors and forwards traffic to matching endpoints.
- **NetworkPolicy:** Controls ingress and egress traffic between Pods and network destinations, if supported by the CNI.
- **Kubernetes API access:** ServiceAccounts, tokens, and RBAC determine which actions a workload may perform against the API server.
- **Ingress/Gateway and external dependencies:** Routes traffic from outside into the cluster or from workloads outward.

A sound testing process must prove both directions:

1. Permitted flows work.
2. Disallowed flows are blocked as intended by policy.

Testing only a single successful request is insufficient. If every Pod can call every service or every ServiceAccount holds broad permissions, the system may function while failing isolation and security requirements.

## 2. Path Model to Test

An internal request typically traverses DNS, Service, EndpointSlice, network policies, and the target Pod:

```mermaid
flowchart LR
    C[Client Pod] --> D[Cluster DNS]
    D -->|Service name to ClusterIP| S[Service]
    S --> E[EndpointSlice]
    E --> N[Destination Pod]
    N --> A[Application]
    C -.->|NetworkPolicy egress| X[Source policy]
    X -.-> S
    N -.->|NetworkPolicy ingress| Y[Destination policy]
```

If an application calls the Kubernetes API, the path differs:

```mermaid
flowchart LR
    P[Application Pod] --> T[ServiceAccount token]
    T --> API[Kubernetes API server]
    API --> AU[Authentication]
    AU --> AZ[RBAC authorization]
    AZ -->|Allowed| R[API response]
    AZ -->|Denied| F[Forbidden]
```

Separate the questions during testing:

| Question | Layer to Inspect |
|---|---|
| Can the client resolve the service name? | DNS/CoreDNS |
| Does the Service have a ClusterIP and matching selector? | Service configuration |
| Does the Service have Ready endpoints? | EndpointSlice/Pod readiness |
| Can a TCP connection reach the Pod? | Routing, CNI, firewall, NetworkPolicy |
| Does the application respond per protocol? | Application/HTTP/gRPC |
| Is the client allowed to access the Kubernetes API? | Authentication and RBAC |
| Is the workload allowed to reach dependencies over the network? | Egress policy, routing, and external firewall |

An error at an upper layer can mask issues at a lower layer. For example, HTTP 403 indicates the request reached a responding component but was rejected by application or API policy; that is not the same class of failure as a TCP timeout.

## 3. Preparing the Test Environment

Before running tests, record:

- Source namespace and destination namespace.
- Names of Pods, Deployments, Services, and ServiceAccounts.
- Pod labels and namespace labels.
- Cluster domain, DNS service, and CNI in use.
- Service `port`, `targetPort`, `protocol`, and endpoints.
- NetworkPolicies applying to source Pods and destination Pods.
- RBAC Roles/RoleBindings attached to the ServiceAccount.
- Approved registry for test images.
- Traffic origin: in-cluster, external, or from a node.

Do not use arbitrary debug images in production. Pick a small, approved image containing required tools such as `curl`, `nslookup`, `dig`, or `nc`. Test Pods should run non-root, unprivileged, and exist only as long as needed.

A temporary debug Pod can be created from a manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: network-check
  namespace: team-frontend
  labels:
    app: network-check
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: registry.example.com/approved/curl:8.10
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

The image, version, and registry in the example are illustrative values; substitute an organization-approved image. If the image lacks a shell or `sleep`, use an entrypoint compatible with the chosen image.

After applying, verify the Pod is Ready and has an IP:

```bash
kubectl apply -f network-check.yaml
kubectl get pod network-check -n team-frontend -o wide
kubectl describe pod network-check -n team-frontend
```

When finished, delete the test Pod:

```bash
kubectl delete pod network-check -n team-frontend
```

## 4. Testing DNS and Service Discovery

Kubernetes typically integrates DNS so clients reach Services by stable names. For a standard Service, the DNS name follows:

```text
<service>.<namespace>.svc.<cluster-domain>
```

For example, for Service `orders-api` in namespace `team-orders`, the default cluster domain is usually `cluster.local`:

```text
orders-api.team-orders.svc.cluster.local
```

The cluster domain can be configured differently. Do not hard-code `cluster.local` if the cluster uses a custom domain.

### 4.1. Testing Short Names and Fully Qualified Names

From the source Pod, run:

```bash
nslookup orders-api.team-orders.svc.cluster.local
nslookup orders-api.team-orders
nslookup orders-api
```

The short name `orders-api` is typically resolved within the source Pod's namespace via DNS search paths. If the Service resides in another namespace, use at least `orders-api.team-orders` to avoid name ambiguity.

Check the resolver configuration:

```bash
cat /etc/resolv.conf
```

Typically this file contains the nameserver of the DNS service or NodeLocal DNSCache, along with search domains and options. Exact contents depend on the cluster.

### 4.2. Checking the Cluster DNS Service

```bash
kubectl get service -n kube-system
kubectl get pods -n kube-system -o wide
kubectl get endpointslices -n kube-system
```

Locate the DNS Service, commonly named `kube-dns`; CoreDNS deployments typically provide endpoints behind this Service. Some clusters use NodeLocal DNSCache or another DNS setup, so inspect actual labels, Pods, and configuration.

If DNS queries time out or return `SERVFAIL`:

1. Check whether the source Pod can reach the DNS IP/port.
2. Check whether DNS Pods and Service endpoints are Ready.
3. Check whether egress NetworkPolicies allow UDP and TCP port 53.
4. Check CoreDNS and upstream resolver logs.
5. Inspect `/etc/resolv.conf`, search domains, and cluster domain.
6. Distinguish internal DNS failures from external domain resolution failures.

DNS normally uses UDP 53 but can also use TCP 53, such as for large responses or fallback. If a policy allows only UDP, some queries may succeed while others fail.

### 4.3. Testing Headless Services

A headless Service sets `clusterIP: None`. DNS returns the IP addresses of the Pod endpoints instead of a single virtual ClusterIP. This Service type is commonly used with StatefulSets or applications requiring peer discovery.

Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger
  namespace: team-data
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: peer
      port: 7000
      targetPort: peer
      protocol: TCP
```

Verify:

```bash
nslookup ledger.team-data.svc.cluster.local
kubectl get endpointslices -n team-data \
  -l kubernetes.io/service-name=ledger
```

DNS results may contain multiple Pod IPs. Verify that endpoints correspond to the right Pods and readiness states. With `publishNotReadyAddresses: true`, a Service may intentionally publish unready endpoints for workload needs; understand this setting before concluding DNS returned invalid endpoints.

## 5. Testing Service Selectors, Ports, and EndpointSlices

A Service provides a stable address for a group of Pods. A standard Service selects Pods via a label selector; `EndpointSlice` reflects the endpoints managed by the Service.

### 5.1. Matching Selectors and Labels

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: team-orders
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Selected Pods must carry the matching label:

```yaml
metadata:
  labels:
    app: orders-api
```

If the selector does not match Pod labels, the Service will have no endpoints. Check:

```bash
kubectl get service orders-api -n team-orders -o yaml
kubectl get pods -n team-orders -l app=orders-api --show-labels
kubectl get endpointslices -n team-orders \
  -l kubernetes.io/service-name=orders-api -o wide
```

Do not arbitrarily modify selectors in production; a wrong selector can route traffic to Pods of a different application.

### 5.2. Distinguishing `port` and `targetPort`

- `port`: Service port used by clients.
- `targetPort`: destination container port receiving traffic; may be a port number or port name.
- `containerPort`: metadata declaring a container port in the Pod spec; it does not automatically open firewalls or make the app listen on that port.

Example Service accepting traffic on port 80 and forwarding to container port 8080:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    protocol: TCP
```

If using `targetPort: http`, the container must declare a named port `http`:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

A common mistake is the app listening on 8080 while the Service targets 8081, or the app binding only to `127.0.0.1` instead of an address reachable over the Pod network.

### 5.3. Checking Endpoint Readiness

```bash
kubectl get endpointslices -n team-orders \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl get pods -n team-orders -o wide
kubectl describe pod <pod-name> -n team-orders
```

Inspect `addresses`, `ports`, and `conditions.ready`, `serving`, and `terminating` where provided. Endpoints that are not Ready are generally not used by the Service under default configuration.

A misconfigured readiness probe can drop a Pod from traffic even while its process runs. Conversely, an overly lenient probe can add a Pod to endpoints before the app is truly ready.

## 6. Testing Connectivity to a Service

Once DNS and endpoints are verified, test connectivity from the source Pod to the Service:

```bash
# Test DNS first
nslookup orders-api.team-orders.svc.cluster.local

# Test HTTP via Service DNS and Service port
curl -v --connect-timeout 3 \
  http://orders-api.team-orders.svc.cluster.local/health

# Test TCP if no HTTP endpoint exists yet
nc -vz -w 3 orders-api.team-orders.svc.cluster.local 80
```

Also test directly against the Pod IP and `targetPort` to isolate Service routing issues from Pod networking issues:

```bash
kubectl get pods -n team-orders -l app=orders-api -o wide
curl -v http://<pod-ip>:8080/health
```

Interpreting results:

| Result | Likely Failing Layer |
|---|---|
| DNS fails to resolve | CoreDNS, resolver, DNS egress policy |
| DNS resolves but Service connection times out | Routing, CNI, NetworkPolicy, firewall, or Service dataplane |
| Service times out but Pod IP is reachable | Selector, EndpointSlice, Service `port`/`targetPort`, or Service dataplane |
| Both Service and Pod IP time out | Pod app not listening, Pod network, or policy |
| TCP connects but HTTP 500 | Application or internal application dependency |
| HTTP 401/403 | Reached HTTP endpoint; check application authentication/authorization |
| HTTP 404 | Reached application but path/route does not match |
| Connection refused | Target is reachable but no process is listening on that port |

`kubectl port-forward` is useful for debugging applications but does not replace testing Service networking. Port-forwarding creates a tunnel through the API server to the Pod/Service and does not prove a client Pod can traverse CNI, Service routing, or NetworkPolicies like normal traffic.

## 7. Testing NetworkPolicy Ingress and Egress

NetworkPolicy restricts traffic to and from selected Pods. Policies are enforced by the network plugin/CNI; if the CNI does not support NetworkPolicy, objects may be stored without being enforced as expected.

Key principles:

- Pods not selected by any policy are generally unrestricted by NetworkPolicy.
- When a Pod is selected by an ingress policy, ingress traffic is restricted to allowed rules.
- When a Pod is selected by an egress policy, egress traffic is restricted to allowed rules.
- Multiple NetworkPolicies are additive: traffic is permitted if at least one policy selecting the Pod allows that flow.
- Ingress and egress are evaluated independently; allowing one direction does not automatically allow the reverse direction in policy configuration.
- Standard NetworkPolicy operates at L3/L4; it does not replace application-layer HTTP path or identity policies.

### 7.1. Creating Default-Deny

Example blocking both ingress and egress for all Pods in a namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Once applied, Pods in the namespace may lose access to DNS, APIs, databases, or external services until corresponding allow policies exist. Never enable default-deny in production without preparing required flows and a rollback plan.

### 7.2. Allowing DNS Egress

Illustrative example allowing Pods in namespace `team-orders` to send DNS queries to CoreDNS Pods in `kube-system`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: team-orders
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
```

DNS Pod labels vary by cluster distribution. Check actual CoreDNS/NodeLocal DNSCache labels before using selectors. If DNS goes through a node-local cache or another resolver, allow the appropriate addresses and ports for that architecture.

### 7.3. Allowing Only Frontend to Call API

Example allowing Pods with label `app: frontend` in namespace `team-frontend` to reach port 8080 of `orders-api` Pods:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: team-orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: team-frontend
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Within a single `from` item, `namespaceSelector` and `podSelector` combine with logical AND: the Pod must belong to the selected namespace AND carry the selected label. Splitting them into two separate items in the list creates logical OR, widening scope beyond intent.

### 7.4. NetworkPolicy Test Matrix

| Source | Destination | Expected Result |
|---|---|---|
| Selected frontend | `orders-api:8080` | Allowed |
| Unrelated Pod in another namespace | `orders-api:8080` | Blocked |
| `orders-api` | DNS UDP/TCP 53 | Allowed if DNS egress rule exists |
| `orders-api` | Declared database port | Allowed only if corresponding rule exists |
| `orders-api` | Disallowed external destination | Blocked when egress isolation is active |

To prove policies are actually enforced, test both positive and negative paths from appropriate source Pods. Never read policy YAML alone and assume traffic is blocked.

## 8. Testing Kubernetes API Access with RBAC

Network connectivity to the API server and permission to call the API are separate concerns. A workload can resolve and open a TCP connection to the API server yet still receive `403 Forbidden` because RBAC denies the action.

Kubernetes uses `ServiceAccount` as workload identity. `Role`/`RoleBinding` grant permissions within a namespace; `ClusterRole`/`ClusterRoleBinding` grant cluster-wide permissions or reuse a ClusterRole within a namespace.

### 8.1. Minimal ServiceAccount and Role Example

A worker needing only to read ConfigMaps in its own namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: team-orders
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: team-orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader
  namespace: team-orders
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: team-orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
```

Pod referencing the ServiceAccount:

```yaml
spec:
  serviceAccountName: config-reader
```

Enable token mounting only if the application genuinely needs to call the Kubernetes API. Otherwise, set `automountServiceAccountToken: false` on the ServiceAccount or Pod.

### 8.2. Checking Permissions with `kubectl auth can-i`

```bash
# Check permission to read ConfigMaps
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:team-orders:config-reader \
  -n team-orders

# Check permission to list Secrets (expect no if not granted)
kubectl auth can-i list secrets \
  --as=system:serviceaccount:team-orders:config-reader \
  -n team-orders

# Check permission in another namespace
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:team-orders:config-reader \
  -n team-analytics
```

Expected output with the Role above:

- Reading ConfigMaps in `team-orders`: `yes`.
- Listing Secrets in `team-orders`: `no`.
- Reading ConfigMaps in `team-analytics`: `no`, unless another binding grants access.

`--as` uses impersonation. The caller must have permission to impersonate the ServiceAccount; if not, command errors reflect the tester's permissions rather than proving whether the ServiceAccount holds access.

`kubectl auth can-i` checks authorization of the specified identity. It does not prove the Pod mounted the token, can resolve the API endpoint, or can establish a TLS connection.

### 8.3. Testing from the Workload Itself

To test end-to-end:

1. Verify the Pod specifies the right `serviceAccountName`.
2. Verify the token is mounted if the workload requires it.
3. Verify the Pod resolves and connects to the Kubernetes API endpoint.
4. Perform a read-only API request within granted permissions.
5. Confirm allowed actions succeed.
6. Confirm disallowed actions return `403 Forbidden`.
7. Never print tokens or Secret contents to logs.

Do not use a broadly privileged ServiceAccount token just to simplify testing. Tests must use the exact intended production identity.

## 9. Distinguishing RBAC, NetworkPolicy, and Application Authorization

Three mechanisms are frequently confused:

| Mechanism | What Does It Control? | Example |
|---|---|---|
| NetworkPolicy | Which Pods can connect to which Pods/IPs/ports | Only frontend can open TCP to `orders-api:8080` |
| Kubernetes RBAC | Which identity can perform which API verb on which resource | ServiceAccount can `get` ConfigMaps but cannot `list` Secrets |
| Application authorization | Which business action a user/client can perform | A user can view only orders belonging to their tenant |

A NetworkPolicy allowing connections to the API server does not grant permission to read Pods or Secrets. Conversely, a RoleBinding allowing `get` on ConfigMaps does not open the network path if egress policy blocks the API server.

HTTP 401 typically relates to authentication; HTTP 403 typically relates to authorization. Always inspect the response body and logs of the responding component, as custom applications can also emit these status codes.

## 10. Testing Ingress, Gateway, and External Access

For traffic entering from outside the cluster, inspect multiple layers:

1. Public/internal DNS points to the LoadBalancer or Gateway address.
2. LoadBalancer has an address and passing health checks.
3. Ingress/Gateway controller has Ready Pods and valid route configuration.
4. Hostname, path, TLS certificate, and SNI match.
5. Backend Service has Ready EndpointSlices.
6. NetworkPolicy allows traffic from the ingress controller to the backend.
7. Application returns the expected status and payload.

Example external client DNS and HTTPS check:

```bash
nslookup api.example.com
curl -v --connect-timeout 5 https://api.example.com/health
```

If DNS resolves correctly but TCP times out, check the LoadBalancer, firewalls, security groups, and listeners. If TLS handshake fails, inspect the certificate, chain, expiry, and hostname. On 404, check host/path routes; on 502/503, inspect the controller and backend endpoints.

For egress to the internet or external services, check DNS, NAT/egress gateway, firewalls, proxies, TLS, and NetworkPolicy. If an external provider requires source IP allowlisting, verify the actual egress IP instead of assuming it equals the Pod IP.

## 11. Designing a Test Matrix

A matrix should capture source, destination, protocol, identity, and expected result.

| Test | Source | Target/Action | Expected Result |
|---|---|---|---|
| Internal DNS | Frontend Pod | Resolve `orders-api.team-orders` | Valid DNS answer |
| Service TCP | Frontend Pod | TCP to `orders-api:80` | Connection succeeds |
| HTTP health | Frontend Pod | `GET /health` | Status per contract |
| Endpoint selection | Cluster API | Match Service selector and EndpointSlice | Only expected endpoints |
| Network allow | Frontend Pod | Call `orders-api:8080` | Allowed |
| Network deny | Analytics Pod | Call `orders-api:8080` | Timeout/drop per policy |
| DNS egress | Pod under default-deny | DNS query | Allowed via DNS rule |
| RBAC allow | `config-reader` SA | `get` ConfigMap in namespace | `yes`/200 |
| RBAC deny | `config-reader` SA | `list` Secrets | `no`/403 |
| Cross-namespace | `config-reader` SA | `get` ConfigMap in another namespace | `no` unless bound |
| Ingress TLS | External client | HTTPS to hostname | Valid TLS, routed properly |
| External egress | App Pod | Call permitted provider | Connection succeeds |

For each test case, record:

- Test ID and objective.
- Namespace, Pod labels, and source identity.
- Target, port, protocol, and hostname.
- Preconditions.
- Executed command or request.
- Expected result and actual result.
- Timestamp, correlation ID, and relevant logs/metrics.
- Pass/fail conclusion and tracking ticket if any.

Negative testing is critical: you must prove disallowed Pods are genuinely blocked, not just that valid Pods can connect.

## 12. Automating Smoke Tests in Pipelines

Smoke tests can run after deploying namespaces/network policies or before promotion to production. A Job can run basic DNS and HTTP checks:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: network-smoke
  namespace: team-frontend
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: smoke
          image: registry.example.com/approved/curl:8.10
          command:
            - sh
            - -c
            - |
              nslookup orders-api.team-orders.svc.cluster.local
              curl --fail --show-error --connect-timeout 3 \
                http://orders-api.team-orders.svc.cluster.local/health
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

This Job only checks the positive DNS and HTTP path. Negative tests require a source with different labels/namespace verifying connections are blocked per NetworkPolicy. RBAC tests require a dedicated ServiceAccount with least-privilege permissions verifying both allowed and denied actions.

In CI/CD:

1. Validate manifests and schemas before applying.
2. Deploy workloads and policies into a test namespace.
3. Wait for Pods/Services/EndpointSlices to reach desired states.
4. Run DNS, TCP, and HTTP smoke tests.
5. Run NetworkPolicy positive/negative tests.
6. Run RBAC authorization tests.
7. Archive test outputs and events.
8. Promote only when mandatory tests pass.

Never grant test Jobs `cluster-admin` privileges. Clean up test Jobs and Pods after collecting outputs per retention policy.

## 13. Bottom-Up Troubleshooting Workflow

When a client cannot reach a Service, inspect from the bottom up:

1. **Source Pod:** Is the Pod Running/Ready, with an IP and routes?
2. **DNS:** Does the hostname resolve properly? If not, inspect the resolver, CoreDNS, and DNS egress.
3. **Service:** Do `selector`, `port`, and `targetPort` match?
4. **EndpointSlice:** Are there Ready endpoints and matching ports?
5. **Destination Pod:** Is the application listening on the expected address/port?
6. **NetworkPolicy:** Do both source egress and destination ingress allow the flow?
7. **CNI/routing:** Are Pod CIDRs, node routes, overlays, firewalls, and MTU healthy?
8. **Application:** Are HTTP status, TLS, authentication, and dependencies correct?

When Kubernetes API calls fail:

1. Verify API endpoint DNS/TCP/TLS.
2. Verify the Pod uses the intended ServiceAccount.
3. Check token mount and token audience/expiry per cluster mechanism.
4. Check RBAC with `kubectl auth can-i`.
5. Distinguish 401 authentication failures from 403 authorization failures.
6. Check audit logs if you need to identify which policy/binding decided the request.

### Common Error Table

| Symptom | Possible Cause | Inspection Steps |
|---|---|---|
| `no such host` | Wrong DNS record/service name or DNS failure | `nslookup`, CoreDNS, namespace, and cluster domain |
| DNS timeout | Egress to DNS blocked or DNS Pod failing | NetworkPolicy UDP/TCP 53, DNS endpoints |
| Service has no endpoints | Selector mismatch or Pod not Ready | Service selector, Pod labels, EndpointSlice |
| Connection refused | No process listening or wrong `targetPort` | App bind address, container port, `targetPort` |
| Connection timeout | NetworkPolicy, route, CNI, or firewall | Positive/negative tests, CNI logs, policy |
| HTTP 404 | Route/path/host mismatch | Ingress/Gateway and app routes |
| HTTP 401 | Missing or invalid credentials | Authentication config, token/certificate |
| HTTP 403 | Identity recognized but lacks permission | RBAC or app authorization |
| Pod calls API server and gets 403 | Role/RoleBinding missing verb/resource/scope | `kubectl auth can-i`, audit |
| Network fails on one node only | CNI agent, route, MTU, or node-specific firewall | Compare Pods on healthy vs. failing nodes |
| Internal DNS works, external DNS fails | Upstream resolver, egress, or proxy | CoreDNS forwarder, NAT, firewall |

## 14. Test Design Mistakes to Avoid

- Testing only from a laptop via `kubectl port-forward` and concluding Pod-to-Service networking works.
- Checking only DNS without testing Service endpoints and TCP connectivity.
- Testing only positive paths while skipping negative tests.
- Treating `containerPort` as proof the application is listening.
- Assuming every cluster uses `cluster.local` or identical CoreDNS labels.
- Assuming NetworkPolicies take effect when the CNI does not enforce them.
- Treating NetworkPolicy as HTTP or Kubernetes API authorization.
- Using `kubectl auth can-i` to conclude a Pod has a mounted token and network access.
- Testing RBAC using an admin identity instead of the actual ServiceAccount.
- Using privileged debug Pods or untrusted images.
- Printing tokens, Secrets, or full environment dumps into logs.
- Changing multiple policies at once so the root cause cannot be isolated.
- Running negative tests in production in a way that disrupts live traffic.

## 15. Practice Scenario: Frontend Cannot Reach `orders-api`

Namespace `team-frontend` runs Pod `web-ui`; namespace `team-orders` runs Deployment `orders-api` and a Service of the same name. The web UI reports timeouts when calling the API.

Steps:

1. From the frontend Pod, resolve `orders-api.team-orders.svc.cluster.local`.
2. If DNS succeeds, inspect the Service ClusterIP and port 80.
3. Verify the Service selector matches label `app=orders-api`.
4. Verify EndpointSlice lists Ready endpoints on port 8080.
5. Call `Pod IP:8080` directly to separate Service routing from Pod connectivity.
6. Inspect egress NetworkPolicies in `team-frontend`.
7. Inspect ingress NetworkPolicies in `team-orders`.
8. Verify rules permit namespace `team-frontend` and Pod label `app=frontend` to reach TCP 8080.
9. Retry the HTTP request and check status/latency.

Suppose DNS and EndpointSlices are valid, and Pod IP is reachable from a test Pod inside `team-orders`, yet frontend times out. Focus on NetworkPolicies on both sides, namespace/pod selectors, and CNI enforcement. Do not alter the Service selector when endpoints are already accurate.

After adding the allow rule, re-run both tests: frontend is allowed to call the API and the analytics Pod is denied. This confirms both the valid flow and the isolation boundary.

## 16. Practice Scenario: Workload Cannot Read ConfigMap via API

A worker in namespace `team-orders` calls the Kubernetes API to read a ConfigMap and receives `403 Forbidden`.

Steps:

1. Confirm DNS/API endpoint and TLS connectivity work.
2. Check that the Pod spec defines `serviceAccountName: config-reader`.
3. Confirm the token is mounted if the workload relies on it.
4. Check that the Role grants `get` on resource `configmaps`.
5. Check that the RoleBinding lists the exact ServiceAccount and namespace as subject.
6. Run `kubectl auth can-i get configmaps --as=system:serviceaccount:team-orders:config-reader -n team-orders`.
7. Inspect audit logs if permissions still behave unexpectedly.
8. Re-verify disallowed actions, such as listing Secrets, are denied.

If `can-i` returns `no`, adjust the Role/RoleBinding with proper scope. If `can-i` returns `yes` yet Pod requests still get 403, check whether the Pod uses a stale token, a different ServiceAccount, incorrect audience/credentials, or reaches a different cluster/API endpoint. Never attach a broad `ClusterRoleBinding` to work around an undiagnosed error.

## 17. Test Completion Checklist

Before concluding networking and access permissions pass requirements, confirm:

- Internal DNS resolves Service names and namespaces properly.
- External DNS works according to egress policy.
- Service selectors match Pod labels.
- EndpointSlices contain Ready endpoints on expected ports.
- Service `port`/`targetPort` align with the application.
- TCP and application protocols succeed from approved sources.
- NetworkPolicy positive paths are allowed.
- NetworkPolicy negative paths are blocked.
- DNS egress continues working when default-deny is enabled.
- ServiceAccounts are accurate and tokens are mounted only when required.
- RBAC allow tests succeed.
- RBAC deny tests are rejected.
- Ingress/Gateway TLS and routes work if present.
- External egress traverses the expected gateway/NAT and source IP.
- Test logs contain no tokens, Secrets, or sensitive data.
- Debug Pods/Jobs have been cleaned up.
- Test results record timestamps, namespaces, sources, targets, and expected/actual results.

## 18. Self-Check

1. Why does a `Running` Pod not guarantee its Service can be called?
2. What is the full DNS name format for a Service?
3. How does a headless Service differ from a ClusterIP Service in DNS resolution?
4. How do `port`, `targetPort`, and `containerPort` differ?
5. What information is `EndpointSlice` used to inspect?
6. Why might DNS queries need both UDP and TCP port 53?
7. On which side are ingress and egress NetworkPolicies applied?
8. How do multiple NetworkPolicies selecting the same Pod combine rules?
9. Why must both positive and negative network paths be tested?
10. How does RBAC differ from NetworkPolicy?
11. Does `kubectl auth can-i` prove a Pod has mounted its token and can reach the API server?
12. Which failing layers do HTTP 401, 403, 404, and timeouts suggest?
13. Why does `kubectl port-forward` not replace Pod-to-Service testing?
14. If Service DNS works but there are no endpoints, what should you inspect?
15. When enabling default-deny egress, what rule must be prepared to keep DNS working?

**Suggested answers:**

1. A Pod can be running while DNS, Service selector, EndpointSlice, ports, NetworkPolicy, or application binding are still misconfigured.
2. `<service>.<namespace>.svc.<cluster-domain>`, e.g., `orders-api.team-orders.svc.cluster.local`.
3. A ClusterIP Service typically resolves to a stable ClusterIP; a headless Service resolves to endpoint Pod IPs.
4. `port` is the Service port; `targetPort` is the destination port on the Pod; `containerPort` is metadata in the Pod spec and does not open ports automatically.
5. `EndpointSlice` shows addresses, ports, and readiness/serving/terminating conditions of endpoints bound to a Service.
6. DNS normally uses UDP, but large responses or fallbacks can require TCP 53; policies allowing only UDP can cause partial failures.
7. Ingress controls inbound traffic to selected Pods; egress controls outbound traffic from selected Pods.
8. Policies are additive; traffic is permitted if any policy selecting the Pod allows that flow.
9. Positive tests verify permitted flows; negative tests prove isolation boundaries are actually enforced.
10. NetworkPolicy controls network connections; RBAC controls identity actions against the Kubernetes API.
11. No. `can-i` checks authorization; token mounting, DNS/TCP/TLS, and authentication must be verified separately.
12. 401 usually points to authentication, 403 authorization, 404 route/path, and timeouts generally point to DNS/network/routing/policy or unresponsive endpoints.
13. `port-forward` tunnels via the API server to the Pod and does not exercise regular traffic over CNI, Service dataplane, and NetworkPolicies.
14. Check Service selector, Pod labels, readiness probes, EndpointSlice conditions, and target ports.
15. Allow UDP and TCP port 53 to the appropriate DNS resolver/CoreDNS/NodeLocal DNSCache per cluster architecture.
