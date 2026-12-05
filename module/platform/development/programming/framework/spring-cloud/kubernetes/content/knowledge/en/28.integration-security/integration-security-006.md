# NetworkPolicy and Restricting Cross-Namespace Connectivity

## 1. Context and Objectives

Separating applications into namespaces helps organize resources, permissions, and operations. However, being in "different namespaces" cannot be used as proof that two Pods are blocked from communicating over the network.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Integration Security** chapter. The objective is to design the required network paths for Spring applications: calling services, discovery, loading ConfigMaps/Secrets, receiving updates from Configuration Watcher, and health checks.

After this lesson, you will be able to:

- Distinguish namespace scope, RBAC, and network connectivity permissions.
- Read ingress, egress, podSelector, and namespaceSelector accurately.
- Create a default-deny policy and then open only the exact sources, destinations, and ports needed.
- Keep DNS, the Kubernetes API, and refresh flows working as required.
- Test both permitted connections and connections that must be blocked.

Examples use the standard networking.k8s.io/v1 API. CNI extensions, service meshes, or cluster-wide administrative policies must be evaluated additionally in your deployment environment.

## 2. What Does NetworkPolicy Control?

Standard NetworkPolicies describe which connections are permitted to or from a group of Pods, based on network addresses/objects, ports, and protocols. The network plugin must support enforcement; merely creating a NetworkPolicy resource does not prove connections are restricted. [NetworkPolicy mechanism](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Keep the protection layers separate:

| Layer | Example | Question It Solves |
| --- | --- | --- |
| Namespace | shop-edge and shop-core | Where are resources organized? |
| RBAC | ServiceAccount allowed to list Services in shop-core | Who may perform which action on the Kubernetes API? |
| NetworkPolicy | Only web in shop-edge may call orders:8080 | Which network connections are permitted? |
| Application authentication | Spring Security protecting management endpoints | Who is calling the endpoint and what may they do? |
| TLS or mTLS | Verifying peers and protecting data in transit | Is the communication channel protected? |

A RoleBinding does not open a TCP path. An allow rule also does not grant Secret read permissions, authenticate HTTP callers, or encrypt traffic automatically.

NetworkPolicy uses Pod labels to select workloads; it does not verify ServiceAccount identity in HTTP connections. Therefore, permissions to create Pods and edit labels affect the trustworthiness of the policy. Multi-team isolation still requires combining control layers. [Multi-tenancy isolation](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

## 3. Scenario Model

Suppose the following workloads exist:

| Namespace | Deployment | Pod Label | Role and Ports |
| --- | --- | --- | --- |
| shop-edge | web | app: web | Calls orders business API |
| shop-edge | audit | app: audit | Test source not permitted to call orders |
| shop-core | orders | app: orders | Business TCP 8080, management TCP 9090 |
| shop-core | inventory | app: inventory | Internal API TCP 8080 |
| platform-config | config-watcher | app: config-watcher | Watches configuration and sends refresh |
| other-team | web | app: web | Test source with matching label in a different namespace |

Desired traffic flows:

~~~text
shop-edge / web
    |
    | TCP 8080
    v
shop-core / orders ---- TCP 8080 ----> shop-core / inventory
    ^
    | TCP 9090
    |
platform-config / config-watcher
    |
    +---- Kubernetes API connection per actual configuration

Pods needing name resolution ---- UDP/TCP 53 ----> cluster DNS
~~~

The lesson's primary policy set isolates **shop-core**. It does not automatically create default-deny for shop-edge, platform-config, other-team, or kube-system. When source namespaces already enforce egress policies, the source side must also allow the corresponding flows.

The manifests below are policies to integrate into a test environment that already has workloads and Services matching the table. They do not create Spring applications or a complete Kubernetes system.

## 4. Understanding Bidirectionality and Policy Aggregation

### 4.1. Ingress and Egress Are Evaluated Independently

Ingress is traffic entering a Pod selected by a policy; egress is traffic leaving that Pod.

A Pod can be isolated for ingress without being isolated for egress, or vice versa. When a direction is selected by a policy, the allow rules applying to that direction determine which connections are permitted.

For a connection from A to B:

~~~text
Allow new connection A -> B
    = A's egress allows it, or A is not egress-isolated
      AND
      B's ingress allows it, or B is not ingress-isolated
~~~

Allow rules from multiple NetworkPolicies are additive (unioned). Return traffic for an allowed connection is handled as part of that connection; you do not need to separately open ephemeral client ports. [Bidirectional and additive rules](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

### 4.2. Default Deny Does Not Outrank Allow

Suppose orders is selected by:

- A default policy blocking ingress.
- A policy allowing web to call TCP 8080.
- Another policy that accidentally allows any source to call any port.

The third policy defeats the intended restriction. Naming the first policy deny-all or creating it last does not make it override allow rules.

When evaluating a flow, inspect all policies selecting the Pod for each direction. In clusters with administrative policies or CNI extensions, evaluate those layers as well per the environment's documentation.

## 5. Selecting the Exact Namespace and Pods

### 5.1. Target Pods of the Policy

At the spec level, podSelector selects the affected Pods inside the NetworkPolicy's namespace:

~~~yaml
metadata:
  namespace: shop-core
spec:
  podSelector:
    matchLabels:
      app: orders
~~~

This snippet selects orders Pods in shop-core. It does not select Pods with the same label in another namespace.

### 5.2. Source or Destination in a Rule

Inside from or to:

| Peer | Selection Scope |
| --- | --- |
| podSelector only | Matching Pods in the same namespace as the policy |
| namespaceSelector only | Pods in matching namespaces |
| namespaceSelector and podSelector in the same peer | Matching Pods inside matching namespaces |
| namespaceSelector: {} | All namespaces |
| podSelector: {} in a peer without namespaceSelector | All Pods in the policy's namespace |

A single peer combining two selectors applies an intersection (AND); separate peers in a list create alternatives (OR). [NetworkPolicyPeer definition](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/).

Correct example when you only want web inside shop-edge:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: shop-edge
    podSelector:
      matchLabels:
        app: web
~~~

An example with a different meaning that grants broader access than intended:

~~~yaml
from:
  - namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: shop-edge
  - podSelector:
      matchLabels:
        app: web
~~~

The second example permits **every Pod in shop-edge**, or Pods with app: web in the policy's own namespace. Just one misplaced hyphen changes the entire scope.

This lesson uses the kubernetes.io/metadata.name namespace label automatically attached by Kubernetes with the namespace name as its value. Check actual labels before deploying. [Automatic namespace labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

Custom labels like team or environment can be convenient for grouping namespaces, but you must control who is allowed to set them. If users can self-assign trusted labels or create Pods bearing allowed labels inside a trusted namespace, the security meaning of the selection changes.

## 6. First Step: Isolate shop-core and Preserve DNS

### 6.1. Default Deny for Both Directions

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: shop-core
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

The policy selects all Pods in shop-core. Without additional allow rules, normal Pod flows are blocked in both selected directions.

Use empty lists here. An ingress field with an empty rule item, such as ingress: [{}], means something completely different: that rule places no source or port restrictions and can open all corresponding ingress.

Within a rule, the source/destination section and the ports section jointly constrain connections. Omitting the source/destination or ports section must not be assumed to mean blocked. [Ingress and egress rule structure](https://kubernetes.io/docs/reference/kubernetes-api/networking/network-policy-v1/).

Default deny in this lesson also restricts communication between Pods in the same namespace. orders cannot automatically call inventory merely because both live in shop-core.

### 6.2. Allowing DNS Queries to the Right Target

Suppose DNS runs as Pods in kube-system labeled k8s-app: kube-dns listening on UDP/TCP 53:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: shop-core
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

This policy opens traffic only to the selected DNS Pods on the two stated protocols. Do not open UDP/TCP 53 to all addresses.

Before applying, verify:

~~~bash
kubectl get pods -n kube-system -l k8s-app=kube-dns --show-labels
kubectl get service kube-dns -n kube-system -o yaml
kubectl exec -n shop-core deployment/orders -- cat /etc/resolv.conf
~~~

The exec command assumes the container includes cat; for minimal images, use an appropriate diagnostic approach. DNS setups and Service names may vary across clusters. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

If using NodeLocal DNSCache, the Pod's nameserver may be a node-local IP address; the rule selecting CoreDNS Pods above might not cover the hop from Pod to the DNS cache. Identify the actual destination and how the CNI handles it before writing exceptions. [NodeLocal DNSCache](https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/).

Having DNS open does not mean every service is open. Successfully resolving a name and connecting to the returned address are two separate steps to verify.

## 7. Opening the Exact Application Flows

### 7.1. Web Calls Business Port, Watcher Calls Management Port

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-approved-ingress
  namespace: shop-core
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop-edge
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-config
          podSelector:
            matchLabels:
              app: config-watcher
      ports:
        - protocol: TCP
          port: 9090
~~~

The two rules reflect two distinct responsibilities:

- web in the right namespace may call business port 8080.
- config-watcher in the right namespace may call management port 9090.

The rule does not open 9090 to web. It also does not open 8080 to all Pods in platform-config.

On TCP 9090, NetworkPolicy does not distinguish /actuator/refresh from other HTTP endpoints. Therefore, expose only needed endpoints and maintain application authentication/authorization.

### 7.2. Orders Calling Inventory

Allow egress from orders to inventory in the same namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-to-inventory
  namespace: shop-core
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
~~~

inventory is also under default-deny ingress, so a destination-side policy is required:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: inventory-from-orders
  namespace: shop-core
spec:
  podSelector:
    matchLabels:
      app: inventory
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: orders
      ports:
        - protocol: TCP
          port: 8080
~~~

At this point, orders has DNS egress via allow-cluster-dns and inventory egress via orders-to-inventory. inventory accepts connections from orders; new connections in the reverse direction from inventory to orders still require a separate decision.

### 7.3. If You Want to Restrict Web Egress

In shop-edge, you can create a policy selecting web specifically:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-approved-egress
  namespace: shop-edge
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: shop-core
          podSelector:
            matchLabels:
              app: orders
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
~~~

This policy isolates web's egress and then opens the two requirements in the model: orders and DNS. If web also calls external APIs, an identity provider, or a telemetry collector, add justified flows for those.

The policy does not select audit or other workloads in shop-edge. Meanwhile, allow rules from another policy selecting web can still expand overall egress permissions.

## 8. Kubernetes API: A Special Destination Requiring Actual Verification

### 8.1. Discovery and Business Connectivity Are Two Different Paths

With direct DiscoveryClient:

~~~text
Application
    |
    +-- Kubernetes API: fetch Services/endpoints, update instance list
    |
    +-- Target Pod or Service: execute business request
~~~

Opening a path to the API does not automatically open a path to inventory. Conversely, orders successfully calling inventory does not prove discovery can still update.

Spring Cloud Kubernetes supports both direct clients and HTTP clients using DiscoveryServer. If using DiscoveryServer, the application needs a path to that server, while the server needs a path to the Kubernetes API. [DiscoveryClient implementation options](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

When calling Services via DNS with no in-process integration reading the API, do not add an API exception merely because the application runs on Kubernetes.

### 8.2. Resource Namespace Is Not the API Network Path's Namespace

Reading a ConfigMap in shop-core means sending a request to the API server whose resource path belongs to shop-core. Network packets are not sent to a "ConfigMap Pod" inside that namespace.

Likewise:

- RBAC decides whether the identity may read ConfigMaps/Secrets.
- Spring's namespace property limits resource lookup scope.
- NetworkPolicy decides whether the process can reach the API server.

These three configurations work together; none of them automatically creates the other two.

### 8.3. Do Not Copy a Shared API IP Across Every Cluster

Inside a Pod, clients can use the Kubernetes Service or provided environment variables to locate the API server. The connection also needs the CA, credentials, and proper permissions. [Accessing the Kubernetes API from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/).

To determine the path in your test environment:

~~~bash
kubectl get service kubernetes -n default -o yaml
kubectl get endpointslices -n default -l kubernetes.io/service-name=kubernetes -o yaml
~~~

If the control plane mechanism does not fully represent endpoints through these resources, gather details from your cluster configuration and documentation. The Service port may differ from the post-translation endpoint port.

Conditional example: suppose you have verified that the CNI evaluates the post-NAT destination as an API endpoint at 192.0.2.10, TCP 6443. An exception for orders takes the form:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-to-kubernetes-api
  namespace: shop-core
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 192.0.2.10/32
      ports:
        - protocol: TCP
          port: 6443
~~~

**192.0.2.10 is a documentation address, not a real cluster address to deploy.** Replace it with your verified destination/port. Clusters with multiple endpoints or IPv6 must cover all active destinations accurately.

Whether NAT happens before or after policy enforcement depends on the environment. For Services, test the exact address and port the CNI evaluates; do not assume opening only ClusterIP:443 or only endpoint:6443 is sufficient. [Services and forwarding mechanisms](https://kubernetes.io/docs/concepts/services-networking/service/).

If your CNI provides a specialized rule selecting the API server, evaluate that feature according to CNI documentation. That is an extension, not standard NetworkPolicy syntax portable across every cluster.

For Configuration Watcher when egress-isolated in platform-config, an API exception is needed on the Watcher Pods themselves, alongside DNS and the path to orders:9090. Policies in shop-core do not grant egress to Pods in platform-config.

## 9. Connecting Configuration Watcher and Spring Management Port

### 9.1. Setting Clear Management Paths

Example of orders using business port 8080 and management port 9090:

~~~yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: "health,refresh"
~~~

Spring Boot allows using management.server.port to separate the management port. The refresh endpoint requires the appropriate Spring Cloud dependency and application endpoint protection settings. [Monitoring Spring Boot over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html).

The application's Service can declare the port and actuator path details for Watcher:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop-core
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: 8080
    - name: management
      port: 9090
      targetPort: 9090
~~~

Configuration Watcher supports specifying a non-default actuator path/port via this annotation. Cross-check with the version in use. [Configuration Watcher HTTP targets](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Declaring a containerPort or Service port does not replace allow rules; a policy also does not make a process that isn't listening on a port reachable.

### 9.2. Verifying the Entire Update Chain

A configuration change via volume and Watcher can flow through:

~~~text
ConfigMap/Secret changes
    |
    +-- Kubelet updates volume
    |
    +-- Watcher receives change via API
            |
            v
       Watcher finds target instances
            |
            v
       Watcher calls refresh endpoint
            |
            v
       Application reloads config and updates matching beans
~~~

Networking is only one part of the chain. An updated file does not guarantee beans have been refreshed; receiving an HTTP success status must also be cross-checked against the configuration values actually in use.

Distinguish the requirements:

| Component | Path to Review |
| --- | --- |
| App reading only mounted files | Filesystem reads; no need to call the API itself just to get files |
| App using API property sources | Egress to API, token/CA, and RBAC |
| HTTP Watcher | API, DNS if used, and application's management port |
| Watcher using Spring Cloud Bus | API and broker per chosen mechanism |
| Health contributor querying API | Separate API path matching the contributor's needs |

Do not open every Pod in platform-config to every port in shop-core just to fix a refresh error. Pinpoint where in the chain traffic stops before adding rules.

When using a service mesh, proxies may introduce extra connection hops or alter the source observed by the network layer. Test the actual path, especially if intermediate proxies terminate and re-originate connections.

## 10. Testing Policies with a Connectivity Matrix

### 10.1. Test Environment Preconditions

Prepare workloads according to the table in Section 3, under these conditions:

- orders and inventory expose a test route /demo on TCP 8080.
- orders exposes its management endpoint on TCP 9090.
- Test source Pods include curl or an equivalent tool.
- DNS and Services work before evaluating policies.
- The CNI enforces NetworkPolicy with no unexpected allow rules.
- Test source egress is permitted per scenario; otherwise, blocks might originate from the source side.

You do not need business endpoints carrying sensitive data to test TCP/HTTP reachability. A simple test route separates application errors from network errors.

### 10.2. Inventorying Resources and How Policies Are Interpreted

~~~bash
kubectl get namespace shop-edge shop-core platform-config other-team --show-labels
kubectl get pods -n shop-core --show-labels
kubectl get pods -n shop-edge --show-labels
kubectl get networkpolicy -n shop-core
kubectl describe networkpolicy orders-approved-ingress -n shop-core
kubectl get service orders inventory -n shop-core -o yaml
kubectl get endpointslices -n shop-core -l kubernetes.io/service-name=orders -o yaml
~~~

If a policy looks right yet connections remain permitted, inspect other policies selecting the same Pods and CNI enforcement status. Do not inspect only the newly created policy.

Behavioral testing is an essential step after declaring policies. [NetworkPolicy hands-on guide](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/).

### 10.3. Expected Matrix

The rows below assume normal Pods without hostNetwork and without extra policies expanding access:

| Source | Destination | Expected Result |
| --- | --- | --- |
| web in shop-edge | orders TCP 8080 | Allowed |
| web in shop-edge | orders TCP 9090 | Blocked |
| audit in shop-edge | orders TCP 8080 | Blocked |
| web in other-team | orders TCP 8080 | Blocked |
| orders in shop-core | inventory TCP 8080 | Allowed |
| inventory in shop-core | orders TCP 8080 | Blocked |
| config-watcher in platform-config | orders TCP 9090 | Allowed |
| config-watcher in platform-config | orders TCP 8080 | Blocked |
| orders or inventory | Configured DNS target, UDP/TCP 53 | Allowed per matching DNS rule |

The audit row tests Pod labels; the web-in-other-team row tests namespaces. Omitting either test can miss selector combination mistakes.

### 10.4. Executing from the Exact Sources

Permitted connections:

~~~bash
kubectl exec -n shop-edge deployment/web -- curl -sS --connect-timeout 2 --max-time 5 -o /dev/null -w '%{http_code}' http://orders.shop-core.svc:8080/demo
kubectl exec -n shop-core deployment/orders -- curl -sS --connect-timeout 2 --max-time 5 -o /dev/null -w '%{http_code}' http://inventory.shop-core.svc:8080/demo
~~~

Tests that must be blocked:

~~~bash
kubectl exec -n shop-edge deployment/web -- curl -sS --connect-timeout 2 --max-time 5 -o /dev/null -w '%{http_code}' http://orders.shop-core.svc:9090/actuator/health
kubectl exec -n shop-edge deployment/audit -- curl -sS --connect-timeout 2 --max-time 5 -o /dev/null -w '%{http_code}' http://orders.shop-core.svc:8080/demo
kubectl exec -n other-team deployment/web -- curl -sS --connect-timeout 2 --max-time 5 -o /dev/null -w '%{http_code}' http://orders.shop-core.svc:8080/demo
~~~

The numbers 2 and 5 are test timeouts for bounded completion, not mandatory operational values.

For connections expected to be blocked, contrast the network failure against a live target and an allowed source succeeding. Do not assume every timeout means NetworkPolicy succeeded; DNS issues, empty Services, or unlistening processes can also cause errors.

HTTP 401 or 403 indicates an HTTP layer responded. Do not treat that as proof NetworkPolicy dropped packets. Those responses come from the application or a proxy; identify which component replied.

### 10.5. Separating DNS, Service, and Pod IP

If a request by name fails:

1. Check DNS resolution from the exact source Pod.
2. Check Service port and targetPort.
3. Check endpoints and readiness status.
4. Compare connecting via Service name against the Pod IP obtained from endpoints.
5. Cross-check CNI, NAT, and proxies along the path.

DNS tools in the test environment can test both UDP and TCP 53. If tools are missing from application images, use an appropriately managed diagnostic Pod; ensure its namespace, labels, and network path match the test target.

Calling from a laptop or via kubectl port-forward does not simulate the same source as web in shop-edge. Do not use such results as sole proof for source selectors.

When multiple replicas or multiple nodes exist, test Pods representing each path. deployment/web may pick an arbitrary Pod; specify an exact Pod name when repeatable results are needed.

## 11. Limitations to Factor into Deployment Decisions

### 11.1. The Standard API Does Not Express Every Security Requirement

Requirements such as "only POST /actuator/refresh", "call only this partner domain", "authenticate by ServiceAccount", or "enforce mTLS" require mechanisms beyond standard NetworkPolicy.

A CNI may offer FQDN rules, identity awareness, or cluster-level policies; a service mesh or the application can enforce controls at higher layers. Document such dependencies if used rather than presenting them as standard manifests portable everywhere.

Multiple containers in the same Pod share a network namespace. NetworkPolicy selects Pods, not an individual container to allow 9090. If different trust boundaries are needed between components, revisit workload separation.

### 11.2. Nodes, hostNetwork, and Existing Connections

Traffic involving nodes and hostNetwork has environment-specific enforcement limits. Do not use standard Pod examples to claim complete isolation of nodes or hostNetwork Pods.

Policy updates also do not guarantee existing connections are closed immediately. CNIs may behave differently. Therefore, test with new connections when verifying a change, while checking effects on open HTTP pools and active WATCHes. [Limitations and existing connections](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Kubelet probes originate from the node and thus cannot be inferred solely from Pod-to-Pod call matrices. Test actual probes, but avoid opening all namespaces to the management port just to resolve an unverified assumption.

### 11.3. Policies Have Convergence Time

The API accepting a manifest does not mean every dataplane has applied it immediately. Retest new connections after the system converges; do not treat a single immediate result as steady state.

Spring applications need bounded timeouts and retries for transient connection errors. Liveness probes should not trigger restart loops on brief API or dependency hiccups; synchronized restarts can amplify discovery and configuration load.

If logging blocked connections is needed, use observability tools provided by the CNI or infrastructure. Standard NetworkPolicy resources do not generate HTTP logs or per-connection deny logs on their own.

## 12. Layered Diagnosis and Rolling Out Changes

### 12.1. Diagnostic Table

| Symptom | Points to Check | Evidence-Based Action |
| --- | --- | --- |
| Every Service name fails | DNS egress, nameserver, NodeLocal DNS | Fix rule to target the right DNS destination |
| DNS works but HTTP times out | Source egress, destination ingress, ports, endpoints | Check both sides and listening targets |
| Disallowed source still connects | Another allow policy, wrong selector, CNI not enforcing | Review combined policies and run negative tests |
| Service reachable but discovery stops updating | API/DiscoveryServer path, WATCH, and auth | Check the discovery path separately |
| API returns 403 | Identity and RBAC permissions | Fix permissions per need; do not widen network access |
| API reports cert or token error | CA, audience, lifetime, and token source | Fix authentication/TLS layer |
| Watcher sees change but refresh never arrives | Path to management port and target configuration | Check 9090 and the address Watcher uses |
| Refresh arrives but values unchanged | File updated yet, property source, beans | Inspect the configuration update chain |
| New Pods fail while old Pods keep running | Convergence time, stale connections, new Pod labels | Test fresh connections and actual configuration |
| Fails only on some nodes | CNI dataplane, routing, or proxy | Compare flows and state per node |

### 12.2. Rollout Sequence

Before changing policies on running workloads:

1. Build a matrix of sources, destinations, protocols, and ports from actual flows.
2. Inspect CNI, DNS, Kubernetes API, proxies, and existing policies.
3. Prepare default-deny alongside required allow rules.
4. Test in a suitable environment or canary scope.
5. Run positive tests, negative tests, and configuration update flows.
6. Monitor errors, latency, readiness, and reconnect behavior.
7. Expand scope once evidence confirms; retain rollback capability for the exact change.

Back up configurations before changing them per deployment management procedures. If an incident occurs, fix the rule or roll back the relevant version; deleting every NetworkPolicy in a namespace alters many flows beyond the scope under diagnosis.

In multi-team clusters, permissions to manage NetworkPolicies and namespace/Pod labels must align with operational responsibilities. One team must not accidentally reopen an isolated zone via an overly broad allow rule.

## 13. Target Outcomes After the Exercise

The exercise is complete when you can demonstrate:

- The CNI enforces the created policies.
- orders accepts 8080 only from web in the right namespace and 9090 only from config-watcher in the right namespace per the model.
- orders can call inventory; undeclared directions are not implicitly opened.
- DNS functions over the cluster's actual path.
- Components needing the Kubernetes API have appropriate network paths, authentication, and RBAC.
- Refresh flows and health checks operate as designed.
- Both wrong-label sources and wrong-namespace sources are blocked in controlled tests.
- No other allow rule inadvertently widens the intended scope.

The final result is a connectivity matrix expressed in policies and verified by actual behavior. Every exception must map to a specific feature of the application or integration component.
