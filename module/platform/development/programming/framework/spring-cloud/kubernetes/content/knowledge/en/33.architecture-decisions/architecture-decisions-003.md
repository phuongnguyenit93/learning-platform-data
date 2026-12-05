# Choosing Direct API Access vs. Discovery Server

In the **Architecture Decisions** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, this lesson guides the decision on where to place discovery data reads: inside each application or in a shared Spring Cloud Kubernetes Discovery Server.

Both options can provide a `DiscoveryClient` to a Spring application. The differences lie in the identity calling the Kubernetes API, where discovery data is held, the update propagation path, the blast radius on failure, and operational responsibilities.

Running scenario: the `checkout` service needs to find instances of `orders` in the `commerce` namespace. One option lets `checkout` read Services and EndpointSlices itself; the other has it query a Discovery Server placed in the `platform-discovery` namespace.

After this lesson, you should be able to:

- Accurately diagram the instance-retrieval path and the business call path.
- Compare the two options on permissions, fault tolerance, data freshness, and operational cost.
- Recognize when Kubernetes Service DNS already satisfies the requirement.
- Define verification criteria and write a revisitable architecture decision.

## 1. Identify Discovery Needs Before Choosing Deployment Placement

First, distinguish two requirements:

| Requirement | Approach to evaluate |
| --- | --- |
| Call a stable Service in the cluster without needing to know individual Pods | Kubernetes Service DNS may already be enough |
| Retrieve an instance list, metadata, or apply a client-side instance selection policy | Need to evaluate DiscoveryClient and its data source |

With a standard ClusterIP Service, DNS returns the Service address; the Service network infrastructure forwards traffic to backends. Headless Services have different DNS semantics and require separate evaluation. [DNS for Services and Pods — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

If the requirement is simply calling `http://orders.commerce.svc.cluster.local`, introducing a Discovery Server into the design needs an explicit additional justification. Do not choose an intermediary discovery layer just because the application runs on Kubernetes.

In the remainder of this lesson, we assume the application genuinely needs `DiscoveryClient`, for example wanting to retrieve an instance list and use Spring Cloud LoadBalancer to select target Pods.

## 2. Two Architectures Differ in the Data-Retrieval Path

### 2.1. Application reads the Kubernetes API directly

The application uses the Fabric8 or Kubernetes Java Client implementation. It has its own namespace configuration, API permissions, and corresponding data-observation mechanism.

```mermaid
flowchart LR
    A["checkout"] --> D["DiscoveryClient in checkout"]
    D --> K["Kubernetes API"]
    K --> R["Service and EndpointSlice"]
    D --> L["Instance list"]
    L --> B["LoadBalancer or target selection logic"]
    B --> O["orders Pod"]
```

Each consumer replica has its own client and discovery state. Direct access does not mean every business request calls the Kubernetes API: the implementation can use informers, watches, or caches to serve queries inside the application.

### 2.2. Application queries Discovery Server over HTTP

The application uses HTTP DiscoveryClient. Discovery Server is the component that calls the Kubernetes API and serves data over HTTP.

```mermaid
flowchart LR
    A["checkout"] --> H["HTTP DiscoveryClient"]
    H --> S["Discovery Server"]
    S --> K["Kubernetes API"]
    K --> R["Service and EndpointSlice"]
    H --> L["Instance list"]
    L --> B["LoadBalancer or target selection logic"]
    B --> O["orders Pod"]
```

Spring Cloud Kubernetes provides separate starters for the two direct-API implementations and for HTTP DiscoveryClient. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

Discovery Server publishes Service and instance information over HTTP. It does not automatically act as a proxy for every business request. After obtaining instances, the caller still needs a network path to the returned host and port. [Spring Cloud Kubernetes Discovery Server](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/spring-cloud-kubernetes-discoveryserver.html)

For example, a laptop might be able to reach Discovery Server yet fail to route to Pod IP `10.244.2.18:8080`. Successful discovery in that case does not create the ability to call the backend.

## 3. Comparison Table to Start the Decision

| Criterion | Direct API in the application | Discovery Server |
| --- | --- | --- |
| Kubernetes client | Distributed across consumers | Centralized in server replicas for the discovery path |
| API-reading identity | Each consumer's ServiceAccount | The server's ServiceAccount |
| Permissions consumer needs | Read permissions for discovery resources per scope | HTTP discovery access; may not eliminate other API needs |
| Components to operate | Clients, configs, and permissions of applications | Adds server, Service, HTTP protection, observability, and server upgrades |
| Instance-retrieval path | App reads client/informer data | Adds HTTP path to server, depending on caching |
| Individual failure blast radius | Bad permissions/config can affect one consumer | Server outage or shared misconfiguration can affect many consumers |
| Kubernetes API load | Depends on consumer replica count and watch scope | Can consolidate API readers into server replicas |
| Policy synchronization | Requires distributing config to consumers | Easier to centralize catalog scope, but boundaries must be properly enforced |
| Data freshness | Depends on client, watch, and cache in the app | Additionally depends on server, HTTP client, and related caches |
| Upgrades | Moves with consumer release cycles | Adds a version contract between server and client |

Do not use this table as a mechanical scoring rubric. One mandatory constraint—such as consumers not being allowed to read the Kubernetes API—can rule out the direct approach even when it is simpler on other criteria.

Conversely, if there is no team owning Discovery Server or catalog visibility permissions are undefined, consolidating clients behind a server does not automatically make the system easier to operate.

## 4. API Read Permissions Move; They Do Not Disappear

### With the direct approach

The `checkout` ServiceAccount needs read permissions for the resources the implementation uses in `commerce`. With EndpointSlice-based discovery, include API group `discovery.k8s.io`, not only core `endpoints`.

### With Discovery Server

The server needs permissions to read discovery sources. Consumers may no longer need those permissions, yet still must be authorized for HTTP access and permitted to view only the appropriate data.

Example adding read permissions in a business namespace for a server placed in a platform namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: commerce
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: platform-discovery-reader
  namespace: commerce
subjects:
  - kind: ServiceAccount
    name: discovery
    namespace: platform-discovery
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
```

This is an example of discovery permissions for a design using EndpointSlice. Cross-check the exact resources queried by the running version and enabled features. Never grant Secret read permissions or resource write permissions just to resolve a discovery error.

The RoleBinding lives in `commerce` and references the ServiceAccount in `platform-discovery`. If the server reads additional namespaces, grant permissions scoped strictly to them; avoid choosing `all-namespaces` just to bypass permission design. [Using RBAC Authorization — Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

### Two independent authorization layers

The Kubernetes API sees the server's identity when the server reads the catalog. It does not automatically know which HTTP caller will receive each slice of that data. Therefore, determine:

1. Which namespaces and resources may the server read?
2. Which catalog may each caller view?
3. Who authenticates and authorizes on the HTTP path?
4. Which metadata is permitted to be returned?

A client-side filter is not a security boundary. In the 5.0.0 HTTP client, some namespace filtering occurs after receiving data from the server; that filtering does not unsend data already transmitted over the network. [HTTP DiscoveryClient at tag 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-discovery/src/main/java/org/springframework/cloud/kubernetes/discovery/KubernetesAbstractBlockingDiscoveryClient.java)

For mutually untrusted tenants, consider dedicated catalogs/servers per trust domain or a verified HTTP authorization layer. Never assume a server reading all namespaces automatically enforces fine-grained authorization for every caller.

## 5. What Are the Trade-offs of Reducing API Readers?

A system with many replicas can generate many readers, watches, and copies of discovery data. Consolidating reads into a server can reduce that fan-out, while introducing HTTP traffic and a server that must be managed.

A simple estimation model:

```text
N = number of consumer replicas
M = number of Discovery Server replicas
S = number of watched namespaces
R = number of watched resource groups

Direct API:   approx N × S × R logical watch streams
Via server:   approx M × S × R logical watch streams
              plus consumer → server HTTP traffic
```

Hypothetical example `N=120`, `M=3`, `S=2`, `R=3`: the two numbers are 720 and 18. This illustrates logical reader scale, not measured TCP connections or a guaranteed load reduction at that exact ratio.

Actual results also depend on:

- How the client organizes informers, caches, and list/watch calls.
- How many Services, Pods, and slices exist in the namespace.
- How often endpoints change and watches must resynchronize.
- How frequently consumers call `getServices` or `getInstances`.
- The size of metadata returned over HTTP.
- Whether each server replica maintains its own reader or uses another coordination mechanism.

Scaling the server to three replicas does not mean a single replica reads the API. If each replica runs its own informer, API readers scale with the server replica count.

### Do not confuse discovery QPS with business QPS

An application handling 1,000 business requests per second does not necessarily send 1,000 requests to the Kubernetes API or Discovery Server. Conversely, if every instance selection calls HTTP discovery without an appropriate cache, the server can become a significant part of the request path.

With the blocking HTTP client at tag 5.0.0, uncached methods call the server endpoint to fetch data. To determine whether it sits on every target-selection call, examine both the LoadBalancer supplier and cache in use. [HTTP client source 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-discovery/src/main/java/org/springframework/cloud/kubernetes/discovery/KubernetesAbstractBlockingDiscoveryClient.java)

Spring Cloud LoadBalancer has its own caching mechanism. Avoid stacking caches blindly without understanding total staleness; at the same time, do not disable all caches while assuming load stays unchanged. [LoadBalancer Caching — Spring Cloud Commons](https://docs.spring.io/spring-cloud-commons/reference/5.0/spring-cloud-commons/loadbalancer.html)

## 6. Design for Data Freshness and Failure Behavior

Ask a concrete question: after a Pod is no longer eligible to receive traffic, how long until callers stop selecting that Pod?

With Discovery Server, the observation chain can include:

```text
Pod changes state
→ Kubernetes updates endpoint data
→ server observes change
→ HTTP client receives new data
→ LoadBalancer cache/supplier reflects change
→ new request selects target from updated set
```

Do not treat HTTP 200 health from the server as proof that data is fresh. Nor should you add together a few TTL values and treat the sum as a strict guarantee without understanding each layer's invalidation mechanism.

| Incident | Direct API | Via Discovery Server |
| --- | --- | --- |
| One consumer has wrong permissions | That consumer may fail to initialize/update discovery | Caller does not read API directly; check HTTP and server permissions |
| Kubernetes API temporarily disrupted | Readers are affected; stale data usage depends on implementation | Server is also affected at the source; it does not generate fresh data independently |
| Discovery Server unreachable | No server dependency | New lookups may fail; stale data behavior must be verified |
| All server replicas just restarted | Not applicable | May require time to repopulate state/caches |
| Two server replicas sync at slightly different times | Not applicable as a shared server | Callers may observe slightly different snapshots |
| Network path to backend Pod fails | Lookup can still succeed | Lookup can still succeed; server does not fix business network paths |

Behaviors such as "keep last known list", "fail startup", or "return error on stale data" must be verified for the specific version and configuration. Do not assume them as default guarantees of either approach.

### Lock down the stale-data policy

The decision must explicitly specify:

- Is last-known-good allowed when the source cannot be refreshed?
- What is the maximum acceptable staleness window?
- When no valid instances remain, return an error or use another call path?
- Who is responsible for detecting unrefreshed data?
- What happens when a process starts before any snapshot is available?

Falling back to DNS is only valid if it preserves required semantics around namespace, Service, port, security, and target selection. Do not silently switch from metadata-based Pod selection to a Service with a different scope just to avoid a lookup failure.

## 7. Illustrative Configuration for Both Approaches

The snippets below illustrate configuration placement, not a complete deployment package. URL properties are cross-checked against Spring Cloud Kubernetes 5.0.0 source; dependencies should be managed by a Cloud BOM compatible with your project's Boot version.

### 7.1. Direct API

Choose one client family, for example Kubernetes Java Client:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client</artifactId>
</dependency>
```

Configuration in the `checkout` application:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - commerce
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
        metadata:
          add-annotations: false
```

The application's ServiceAccount must have appropriate permissions in `commerce`. If choosing Fabric8, replace with the corresponding starter and keep one consistent client family.

### 7.2. HTTP DiscoveryClient

In the consumer application:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-discoveryclient</artifactId>
</dependency>
```

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        discovery-server-url: "http://discovery.platform-discovery.svc.cluster.local:80"
```

The address must be the Discovery Server URL with an appropriate scheme. Do not point this property at `https://kubernetes.default.svc`, because the HTTP discovery protocol differs from the Kubernetes API.

The canonical property name at the verified version is `spring.cloud.kubernetes.discovery.discovery-server-url`; check version-accurate configuration metadata rather than copying a property path from an old example. [KubernetesDiscoveryProperties 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/KubernetesDiscoveryProperties.java)

The example URL uses Service `discovery`, namespace `platform-discovery`, Service port 80, and cluster domain `cluster.local`. Replace values to match your real environment.

Bootstrapping to the server should rely on a known address, such as Service DNS. Do not create a circular dependency by requiring Discovery Server itself to resolve its own address before the client connects the first time.

### 7.3. API read scope configured on the server

Corresponding configuration in the Discovery Server process:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - commerce
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
        metadata:
          add-annotations: false
```

This is the scope the server reads and publishes. Consumer-side filters, if supported, do not alter the server's API permissions or replace HTTP authorization.

If relying on heartbeat/catalog watcher to propagate changes, verify the requirements to enable the feature on both the server and HTTP client for your version. Also align on caching/invalidation mechanisms; merely setting a URL does not prove callers receive updates on time. [Discovery Catalog Watch](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

### 7.4. Does the application really lose all need for Kubernetes tokens?

Moving discovery alone to HTTP may allow removing Service/EndpointSlice read permissions from consumers. However, if the application still reads ConfigMaps/Secrets via the API or participates in leader election, other access needs remain.

Only disable default API token mounting after inventorying actual enabled features and authentication mechanisms. HTTP discovery may also require workload identity depending on endpoint protection design. [Service Accounts — Kubernetes](https://kubernetes.io/docs/concepts/security/service-accounts/)

## 8. Network, Tenant, and Namespace Boundaries

### Successful discovery does not prove the backend is reachable

Paths to verify include:

1. Consumer → Discovery Server.
2. Discovery Server → Kubernetes API.
3. Consumer → returned backend host/port.

The HTTP server only participates in the first and second paths. Consumers outside the cluster or in another cluster need a separate design for the third path: appropriate routing, a gateway, or a chosen data-plane mechanism.

### NetworkPolicy does not replace catalog authorization

NetworkPolicy can restrict connections according to the network plugin's capabilities. It does not interpret authorization to view `orders` within each HTTP request. When identity authentication or catalog authorization is required, a corresponding mechanism must exist at the chosen layer. [Network Policies — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

For servers reading multiple namespaces, also handle internal details inside hosts, ports, labels, and annotations. Do not expose an aggregated catalog simply because consumers do not hold Kubernetes tokens.

### Duplicate Service IDs across namespaces

Suppose both `commerce` and `sandbox` have a Service named `orders`. A call to `getInstances("orders")` does not by itself express that the caller only wants the production environment.

The design must agree on:

- Which namespace scope the server publishes.
- Service naming and filtering rules.
- Preserved namespace metadata.
- How consumers choose the right business domain.
- Authentication/authorization boundaries so clients cannot widen scope on their own.

Do not rely on "the current client happens to filter properly" to protect another tenant's data.

## 9. Operating Discovery Server as a Shared Dependency

If you choose the server, assign an owning team before deployment. You need:

- A stable endpoint and a bootstrap path without circular dependencies.
- Replica count, failure distribution, and availability when losing one replica.
- Readiness policy when the server has not yet synced sources.
- Liveness reflecting process health, avoiding mass restarts simply because an external source is disrupted.
- Resource limits, timeouts, and budgeted retries.
- Observability for HTTP lookups, API errors, cache sync, and stale data.
- Upgrade, rollback, and image management procedures.

Adding replicas avoids losing a single process, yet does not fix a shared misconfigured RBAC rule or all replicas reading the same disrupted source.

Distinguish three health questions:

| Question | Evidence |
| --- | --- |
| Is the process still serving HTTP? | Probes, HTTP errors, resources, and logs |
| Has the catalog initialized or updated? | Sync status, observed change timestamps, list/watch errors |
| Can callers reach the right backends? | DiscoveryClient results, selected targets, and business requests |

When designing probes, note that aggregate health may include external dependencies. Use purposeful health groups and check readiness semantics under the chosen stale-data policy. [Kubernetes Probes — Spring Boot](https://docs.spring.io/spring-boot/4.0/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

Server and client upgrades also need verification of the JSON contract, metadata, port selection, endpoint status, and catalog watch. Do not treat sharing a major version number as sufficient proof of compatibility.

## 10. Three Scenarios to Practice the Decision

### Scenario A: few consumers, narrow scope

There are two Spring applications in `commerce`, each with two replicas. Only one application needs an instance list to run target-selection logic. The team can grant bounded read permissions and there is no team operating a shared discovery service yet.

**Reasonable choice:** use the direct API client for the application that genuinely needs discovery; ordinary Service calls continue using DNS.

**Rationale:** permission and client scope are small; there is not enough clear benefit yet to take on a server dependency. Still measure startup, API load, and update latency.

### Scenario B: many consumers, with a platform team

There are about 120 consumer replicas in the same trust domain. Organizational policy restricts granting discovery API permissions to individual applications. A platform team is able to operate HTTP discovery, secure endpoints, and manage upgrades.

**Option worth piloting:** a Discovery Server per trust domain, with explicit namespace scope and centralized API read permissions.

**Acceptance criteria:** prove callers need no discovery API permissions, data never exceeds the allowed catalog, freshness targets are met, and server/API failure behavior works properly.

A large consumer count is a motivation to measure; it does not by itself determine replica count or guarantee server performance.

### Scenario C: caller outside the cluster

An application outside the cluster can call the HTTP Discovery Server endpoint, yet the returned instances are Pod IPs that are unroutable from the caller's location.

**Conclusion:** adding Discovery Server has not completed the connectivity requirement.

**What to resolve:** select a data-plane path and reachable backend addresses. If the requirement is merely calling a business API from outside the cluster, evaluate an appropriate business endpoint/gateway instead of exposing the Pod catalog.

## 11. Sample ADR with Verifiable Criteria

An ADR is an Architecture Decision Record. It must describe rationale, consequences, and revisit criteria—not merely list technology names.

Example for Scenario B:

```text
Decision:
  Use Spring Cloud Kubernetes Discovery Server for the commerce catalog.

Context:
  Many consumer replicas need DiscoveryClient.
  Consumers are not granted permissions to read Services/EndpointSlices.
  The platform team owns HTTP discovery and the upgrade process.

Scope:
  Only Services belonging to the commerce namespace are published.
  Catalogs of tenants outside the same trust domain are not combined.
  Discovery Server does not proxy business requests.

Considered options:
  Service DNS: satisfies standard call paths but does not meet instance-awareness needs.
  Direct API: fewer components, incompatible with consumer permission policy.
  Discovery Server: aligns with permission placement, adds a dependency to operate.

Consequences:
  Requires protected HTTP endpoints, replicas, and data-freshness observability.
  Requires managing both server versions and client dependencies.
  Callers must still be able to connect to returned instance addresses.

Hypothetical acceptance criteria:
  p95 lookup in target-load lab is under 100 ms.
  Endpoint changes reflect in target selection within 10 seconds in standard tests.
  Losing one server replica does not disrupt lookups beyond the agreed budget.
  No caller receives catalog data outside its permitted scope.
  Clear rules exist for stale data, failed lookups, and startup without data.

Revisit when:
  Namespace/tenant or network path requirements change.
  Freshness targets, shared failures, or acceptable operational costs are missed.
  Instance awareness is no longer needed and Service DNS suffices.
```

The numbers above are hypothetical targets for writing criteria, not benchmarks or defaults of Spring Cloud Kubernetes. Replace them with your system's budgets and measured results.

## 12. Verifying Both Options Before Switching

### 12.1. Compare against the same discovery contract

Create two independent canary consumers: one using the direct API, one using HTTP DiscoveryClient. Both read the same scope and share the same rules for readiness, primary port, metadata, and EndpointSlices.

Do not simply add both starters into a single application and treat that as a test of two independent paths. When multiple DiscoveryClient implementations or auto-configurations are present together, check which bean and ordering serve queries.

Normalize results by:

```text
namespace + serviceId + host + port + secure
```

Compare as sets after valid deduplication; do not compare JSON ordering or count Service names while ignoring namespace.

### 12.2. Observe server API and caller results

PowerShell verification commands only; replace context with your real test environment:

```powershell
$validationContext = 'my-test-context'
$businessNamespace = 'commerce'
$serverNamespace = 'platform-discovery'
$serverIdentity = 'system:serviceaccount:platform-discovery:discovery'

kubectl --context $validationContext -n $businessNamespace get service orders
kubectl --context $validationContext -n $businessNamespace get endpointslices -l kubernetes.io/service-name=orders -o yaml
kubectl --context $validationContext auth can-i list services -n $businessNamespace --as=$serverIdentity
kubectl --context $validationContext auth can-i watch endpointslices.discovery.k8s.io -n $businessNamespace --as=$serverIdentity
kubectl --context $validationContext -n $serverNamespace port-forward service/discovery 18761:80
```

The `--as` test requires impersonation permissions. In another terminal, after setting up authentication if required by your environment:

```powershell
curl.exe --max-time 5 http://127.0.0.1:18761/apps/orders
```

`/apps/orders` is the instance-listing endpoint in the server API verified at tag 5.0.0. Calling it only proves part of the discovery path; continue verifying `getInstances("orders")` in the application and business requests to targets. [DiscoveryServerController 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-discoveryserver/src/main/java/org/springframework/cloud/kubernetes/discoveryserver/DiscoveryServerController.java)

Do not log bearer tokens or passwords into shared logs during verification.

### 12.3. Test changes and failures

| Test | What to measure |
| --- | --- |
| Scale backend up/down | Latency to add or remove instances at each layer |
| Pod becomes not Ready | Caller stops selecting target per agreed policy |
| Service has multiple ports | Correct target port and secure attribute |
| New consumer startup | Behavior when no snapshot exists yet |
| Loss of one server replica | Lookup recovery time and impact on callers |
| API temporarily unreachable | Data freshness, stale policy, and update errors |
| Server loses permissions in one namespace | Does not silently treat missing catalog as valid catalog |
| Duplicate Service ID across namespaces | Does not pick the wrong domain or environment |
| Caller outside cluster, if supported | Actual connectivity to backend addresses |
| Partial upgrade of server/client | Response contract and updates remain intact |

Track cold start and warm state separately. Shadow tests should compare discovery queries; never replay business transactions with side effects just to compare two options.

## 13. Scoped Migration and Rollback

A migration path from direct API to server can include:

1. Inventory existing namespaces, Services, permissions, and API features of consumers.
2. Deploy the server, scope the catalog, and verify data before onboarding real callers.
3. Run two independent canaries and compare data and failure behavior.
4. Migrate one group of consumers; observe lookups, actual targets, and backend changes.
5. Expand once ADR criteria pass.
6. Revoke now-unneeded discovery API permissions from consumers after checking other features.

Rolling back to direct API requires artifacts with the appropriate client, read permissions, and a path to the API server. If permissions were revoked, reverting a URL property alone is not enough to restore the old option.

Rolling back to DNS requires re-checking Service ports, backend selection scope, and routing semantics. Do not treat it as an automatic fallback equivalent to every instance-selection policy.

Changing discovery also does not move ConfigMap/Secret PropertySources to another server. If the application reads configuration via the API, that permission and config source path still exists separately. [Kubernetes PropertySource Implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/property-source-config.html)

Similarly, Configuration Watcher is a configuration-updating controller. If the refresh mechanism uses discovery to find instances, check the watcher's own discovery path, version, and permissions; changing a consumer's starter does not automatically change that controller. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/spring-cloud-kubernetes-configuration-watcher.html)

## 14. Conclusions to Avoid

| Hasty conclusion | Question to ask instead |
| --- | --- |
| "With a server, RBAC isn't needed" | Which identity reads the Kubernetes API and what scope is granted? |
| "Two replicas eliminate shared failure points" | Which configs, permissions, data sources, and network paths remain shared? |
| "Server returned HTTP 200 so discovery works" | Is the catalog complete, in the right namespace, right port, and fresh enough? |
| "Consumer has no token so data is protected" | Who can call HTTP and view which slice of the catalog? |
| "All business requests must go through the server" | When is lookup called, where is it cached, and what path does business traffic take? |
| "If discovery works, calling the Pod works" | Does the caller have routing, ports, protocol, and permissions to reach the backend? |
| "Server has more features so it's always better" | Which specific requirement offsets the added dependency and operational cost? |

A complete decision must identify **who reads the API, who may view the data, how fresh the data is, what happens when the source fails, and who operates the shared components**. Both options can be right in different scopes; explicit boundaries and verification evidence are what make a choice valuable.
