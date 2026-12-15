# Service

In Kubernetes, a Service is an API resource that provides a stable access point for a group of Pods or an external service target. Pods can be recreated, change IPs, or move across nodes; a Service provides a DNS name and, for applicable types, a stable IP address/port so clients do not have to track individual Pods. Services are commonly used for service-to-service communication, in-cluster application access, and publishing applications to external networks.

A Service is a key part of the container and Kubernetes attack surface. A `LoadBalancer` or `NodePort` Service can open an external access path; an overly broad selector can send traffic to unintended Pods; permission to modify a Service, Pod labels, or `EndpointSlice` can alter the traffic destination; and an apparently internal Service can still allow other workloads in the cluster to call it if network controls and application authentication are absent.

A Service primarily provides discovery and network-layer traffic distribution. It does not authenticate callers, decide which users may read data, or replace `NetworkPolicy`, workload identity, TLS, or application authorization. Evaluate Services together with Pods, namespaces, DNS, Ingress/Gateway, cloud load balancers, network policies, and Kubernetes API permissions.

This lesson explains the Service object, the `ClusterIP`/`NodePort`/`LoadBalancer`/`ExternalName` types and headless Services, how selectors and `EndpointSlice` identify backends, how DNS service discovery works, how to control exposure in the cluster and cloud, how to protect configuration changes, and how to test traffic paths within approved scope.

## Learning objectives

After this lesson, you can:

- Explain the role of Services in Kubernetes networking and service discovery.
- Distinguish `ClusterIP`, `NodePort`, `LoadBalancer`, `ExternalName`, and headless Services.
- Understand `port`, `targetPort`, `nodePort`, `selector`, and `appProtocol` fields.
- Explain how `EndpointSlice` represents backend endpoints.
- Evaluate the impact of readiness, `publishNotReadyAddresses`, and session affinity.
- Inventory Services, DNS names, listeners, endpoints, and exposure paths.
- Restrict access using `NetworkPolicy`, RBAC, cloud firewalls, and workload identity.
- Secure public/private Services and integrations with Ingress or Gateway API.
- Identify risks from misconfigured selectors, spoofed endpoints, DNS, and external targets.
- Test traffic routing, policies, and Service changes in an approved environment.

## 1. Services in Kubernetes architecture

A Pod is an application deployment unit with its own IP address inside the cluster. Pods can be replaced during rollouts, scaling, rescheduling, or node failures. Clients should not depend on a specific Pod IP.

A Service creates a stable abstraction over a set of endpoints. For a standard Service with a `ClusterIP`, Kubernetes allocates a cluster-scoped virtual IP. The cluster's dataplane forwards traffic sent to that IP/port to an eligible endpoint. The underlying mechanism may use kube-proxy with iptables, IPVS, or nftables, or another dataplane such as eBPF depending on the platform.

Basic flow:

~~~mermaid
flowchart LR
    C[Client Pod] -->|DNS name / ClusterIP| S[Kubernetes Service]
    S --> E[EndpointSlice]
    E --> P1[Ready Pod A]
    E --> P2[Ready Pod B]
    E --> P3[Ready Pod C]
    P1 --> APP[Application container]
    P2 --> APP
    P3 --> APP
~~~

`Service` and `EndpointSlice` are two distinct objects. The `Service` describes how clients reach the service and how endpoints are selected; `EndpointSlice` holds the endpoint addresses associated with the Service. Controllers usually maintain `EndpointSlice` based on selectors and Pod status. For selectorless Services, endpoints can be managed separately by an appropriate mechanism.

### 1.1. A Service is not an authorization layer

A Service makes Pods reachable via a stable address, but does not verify whether a caller is authorized for business actions. The fact that a Pod can connect to a `ClusterIP` does not prove a request is valid.

Separate these questions:

- **Discovery:** By which name or address does the client find the service?
- **Reachability:** Does the network path allow the client to connect to the endpoint?
- **Authentication:** How does the backend verify who the caller is?
- **Authorization:** Which operations on which resources is the caller allowed to perform?
- **Confidentiality/integrity:** Is traffic protected by TLS/mTLS?
- **Operations:** Who is allowed to create, modify, expose, or delete the Service?

Services address primarily discovery and routing. The remaining layers must be explicitly designed and coordinated.

## 2. Structure of a Kubernetes Service

A Service manifest typically declares `apiVersion`, `kind`, `metadata`, `spec`, `selector`, and `ports`. Depending on type, it may include fields for external traffic, load balancers, session affinity, or address families.

Minimal `ClusterIP` example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
    app.kubernetes.io/component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

In this example:

- `port` is the Service port used by clients.
- `targetPort` is the container/Pod endpoint port to which traffic is forwarded.
- `targetPort` can be a port number or a named port declared on the Pod.
- `selector` picks Pods with matching labels.
- `protocol` is typically `TCP`; `UDP` or `SCTP` can be used when supported by the application and allowed by the cluster.

The Service port does not need to match the container port. You can publish port 80 and forward to port 8080 inside the Pod. Use clear port names for easier inventorying and to avoid confusion when multiple ports are declared.

### 2.1. Service selectors

Selectors usually use equality-based label matching to select Pods. Example:

~~~yaml
selector:
  app: billing
  tier: backend
~~~

Only Pods having both labels with matching values match the selector. A selector is not an identity verification mechanism. Any principal permitted to update Pod labels or the Service selector can alter the selected backend set.

Use namespaced labels such as `app.kubernetes.io/name` and `app.kubernetes.io/component`, managed through deployment templates. Avoid generic selectors like `app: api` if multiple applications or environments might share the same label.

### 2.2. Named targetPort

Named `targetPort` allows a Service to reference a container port by name:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http
~~~

Port names must remain consistent in the Pod template. When changing a container port, update the Pod and Service in a controlled release. Inspect `EndpointSlice` after rollout to confirm actual published endpoint ports are correct.

### 2.3. appProtocol

The `appProtocol` field hints the application protocol for a Service port. It does not automatically enable TLS, authenticate peers, or guarantee the application actually follows the declared protocol. Use it according to the capabilities of the cluster, proxies, or service mesh, and test actual behavior.

## 3. Service types

Kubernetes defines primary types: `ClusterIP`, `NodePort`, `LoadBalancer`, and `ExternalName`. A Headless Service is a Service with `clusterIP: None`—not a separate type, though it has different discovery semantics.

| Type | Purpose | Typical exposure |
|---|---|---|
| ClusterIP | Internal access within the cluster | Internal virtual IP |
| NodePort | Opens a port on cluster nodes | Reachable via node addresses and `nodePort` |
| LoadBalancer | Integrates an external load balancer | Usually creates an external or internal cloud LB |
| ExternalName | Provides a DNS alias to an external hostname | DNS CNAME; does not proxy traffic |
| Headless | Direct endpoint discovery | DNS returns endpoint addresses rather than a `ClusterIP` |

Type is only part of exposure. A `ClusterIP` can still be reachable across multiple namespaces if network policies permit; a `LoadBalancer` can be configured as internal depending on provider; a `NodePort` might be blocked by a firewall yet still requires inventorying.

## 4. ClusterIP

`ClusterIP` is the default type. Kubernetes assigns an internal virtual IP for in-cluster clients to call the Service. A `ClusterIP` is typically not directly routable from the Internet, but that does not mean only one authorized workload can reach it.

### 4.1. When to use

- Communication between APIs and backends.
- Accessing in-cluster databases or caches.
- Internal service endpoints for workers.
- Backends for Ingress or Gateway controllers.
- Service discovery for applications running in the cluster.

### 4.2. Risks

- Workloads in other namespaces can call the Service without an appropriate `NetworkPolicy`.
- Backends may implicitly trust all requests coming from the cluster network.
- Overly broad selectors can route traffic to unintended Pods.
- Ports or service names can be probed via DNS and internal connections.
- `ClusterIP` does not prevent compromised workloads from reaching other services.

### 4.3. Controls

- Apply default-deny `NetworkPolicy` per namespace or workload, then open only required flows.
- Authenticate workloads using mTLS or an identity-aware mechanism when required.
- Enforce independent authorization on the backend.
- Restrict `list`/`watch` permissions on `Service`, `EndpointSlice`, and `Pod`.
- Use specific selectors and manage labels via templates.
- Do not expose management/debug ports in the same Service as public application ports unless needed.
- Monitor east-west traffic and deviations from baseline.

## 5. NodePort

`NodePort` allocates a port across cluster nodes to forward traffic to the Service. The port is typically chosen from the cluster-configured NodePort range; a common default range is `30000-32767`, though configurable.

`NodePort` can be used by an external load balancer or in certain direct-access architectures. It increases the number of network points requiring protection because node addresses and `nodePort` can become entry paths.

### 5.1. Risks

- `NodePort` may open on many nodes, not only nodes running the target Pod.
- Broad firewalls or security groups can allow direct Internet access.
- `NodePort` can bypass edge policies if callers hit nodes directly.
- Exposing node addresses and ports facilitates service discovery/probing.
- An internal Service can be unintentionally exposed by default manifests or charts.

### 5.2. Controls

- Use `NodePort` only when architecturally required.
- Restrict inbound traffic via cloud security groups, firewalls, or network ACLs.
- Do not open the NodePort range broadly to the Internet.
- Review node public IPs and route tables.
- Verify whether the external load balancer is the sole access path.
- Monitor changes to Service type and `nodePort`.
- Prefer private load balancers or managed gateways when appropriate.

### 5.3. NodePort addresses and externalIPs

`NodePort` can bind across node addresses depending on dataplane configuration. Some kube-proxy implementations support limiting listening addresses via `nodePortAddresses`; other dataplanes have their own mechanisms. Inspect actual interfaces and firewalls instead of assuming `NodePort` binds only to private addresses.

The `externalIPs` field of a Service lets you declare IPs already routed by external networks to cluster nodes. Kubernetes does not allocate, own, or configure routes for these IPs. If someone permitted to edit a Service declares an unauthorized IP and the network routes that IP to the cluster, traffic may be received or redirected unexpectedly. Use `externalIPs` only when the network owner allocates and manages the addresses; restrict RBAC and reconcile routes/firewalls.

## 6. LoadBalancer

The `LoadBalancer` type asks the platform to provision or integrate an external load balancer. In cloud environments, a controller may create a load balancer, listeners, target groups/backend pools, and health checks from the Service manifest and provider annotations/classes.

A `LoadBalancer` can be provisioned as public or internal depending on provider and configuration. Never assume every `LoadBalancer` Service is public, nor assume it is private merely because backends sit inside the cluster.

### 6.1. Risks

- Unintended creation of a public load balancer.
- Security groups or firewalls allowing overly broad sources.
- Listeners opening unnecessary ports.
- Misconfigured health checks or backend targets.
- Provider-specific annotations changing scheme, subnet, target type, or access policy.
- Dangling load balancers left behind after improper Service updates or deletion.
- Clients reaching nodes/backends directly outside the load balancer.
- Cross-zone or cross-network routing expanding trust boundaries.

### 6.2. Controls

- Explicitly decide public vs. internal before creating the Service.
- Use `loadBalancerClass` and annotations conforming to approved platform standards.
- Restrict source ranges if supported by the implementation and verify live cloud policies.
- Review listeners, subnets, security groups, target groups, and health checks.
- Use TLS at the edge and TLS/mTLS to backends per threat model.
- Grant least privilege to the cloud controller/service account.
- Reconcile provisioned cloud resources against Service objects.
- Audit changes to scheme, IPs, DNS, certificates, and firewalls.
- Check `allocateLoadBalancerNodePorts` and related NodePorts if the provider/controller routes backend traffic through nodes; do not assume identical behavior across implementations.

Illustrative internal `LoadBalancer` Service example; exact annotations depend on the cloud provider:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: reports-internal
  namespace: analytics
  annotations:
    service.example.com/scheme: internal
spec:
  type: LoadBalancer
  selector:
    app.kubernetes.io/name: reports
  ports:
    - name: https
      port: 443
      targetPort: https
~~~

`service.example.com/scheme` is only a placeholder, not a standard Kubernetes annotation. Replace it with provider-supported configuration and verify the actual load balancer uses an internal scheme.

### 6.3. Source ranges and external traffic policy

Some implementations support restricting source IP ranges via `loadBalancerSourceRanges`. Not all cloud controllers implement this identically; verify enforcement in cloud firewalls/security groups rather than relying solely on YAML.

`externalTrafficPolicy: Local` can preserve client source IPs in certain dataplanes and route external traffic only to endpoints on the receiving node. This affects load distribution, health checks, and nodes lacking local endpoints. `Cluster` can forward to endpoints on other nodes and often alters source IP depending on dataplane. Check platform semantics before selecting.

## 7. ExternalName

`ExternalName` creates a DNS CNAME from the in-cluster Service name to an external hostname. It does not allocate a `ClusterIP`, create a proxy, or forward connections.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: partner-api
  namespace: integrations
spec:
  type: ExternalName
  externalName: api.partner.example
~~~

Clients resolving the Service name receive a DNS alias to the specified hostname. Actual connectivity from client to hostname depends on DNS, routing, egress policies, and TLS.

### 7.1. Risks

- Principals able to edit `ExternalName` can change the application's DNS destination.
- Workloads can be directed to unintended hostnames.
- TLS hostname/SNI may not match the Service name used by the client.
- DNS resolution can change over time.
- Egress to external targets may bypass policies if unrestricted.
- `ExternalName` can create a false expectation that traffic is being proxied or controlled by the Service.

`ExternalName` is not an SSRF proxy in the sense of fetching URLs on behalf of callers, but it can change application discovery results. If consumers use this DNS name to connect, control egress targets and verify TLS hostnames.

### 7.2. Controls

- Permit `ExternalName` only for clear use cases.
- Allowlist target hostnames and govern changes via review.
- Apply appropriate egress `NetworkPolicy`/firewalls.
- Do not use `ExternalName` to replace a service mesh or TLS validation.
- Monitor DNS resolution and certificates.
- Restrict RBAC for modifying Services in integration namespaces.

## 8. Headless Service

A Headless Service is created with `clusterIP: None`. Instead of providing a virtual IP that proxies to endpoints, DNS can return the addresses of eligible endpoints. Clients or libraries pick an address and connect directly to the Pod.

Headless Services are commonly used with StatefulSets, database clusters, or workloads requiring per-member discovery.

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: database-peers
  namespace: data
spec:
  clusterIP: None
  selector:
    app.kubernetes.io/name: database
  ports:
    - name: peer
      port: 7000
      targetPort: peer
~~~

### 8.1. Risks and controls

- DNS can return multiple Pod IPs; clients must handle changing endpoints.
- Clients connect directly to Pods, so policies must protect individual endpoints.
- No `ClusterIP` proxy path exists as in standard Services.
- Verify TLS identity against each Pod's name/identity.
- Readiness and `publishNotReadyAddresses` affect which endpoints are published.
- `NetworkPolicy` is still needed to control traffic to Pods.
- Clients must not treat a Pod IP address as proof of identity.

With StatefulSets, DNS records can map to individual Pods via a governing Service. Ensure clients handle lifecycle events properly when Pods restart, scale, or change endpoints.

## 9. Selectors and EndpointSlices

`EndpointSlice` is a Kubernetes resource representing a subset of endpoints belonging to a Service. Kubernetes splits endpoints into multiple slices to scale better than one large endpoint list. An `EndpointSlice` typically contains addresses, ports, protocols, address types, and endpoint status conditions.

Conditions can include:

- `ready`: whether the endpoint is ready to receive normal traffic under controller/dataplane semantics.
- `serving`: whether the endpoint is currently serving, including during certain termination states.
- `terminating`: whether the endpoint is terminating.

Exact usage of conditions and routing behavior depend on Kubernetes version and dataplane. Do not assume all implementations handle terminating endpoints identically.

### 9.1. Services with selectors

For a Service with a selector, the controller watches Pod labels and status and updates the corresponding `EndpointSlice`. When a Pod no longer matches or becomes ineligible, its endpoint is updated or removed per lifecycle.

Risks can arise if:

- The selector matches unintended Pods.
- Users have permission to edit Pod labels.
- Another workload is created with overlapping labels.
- Deployment template labels change without updating the Service properly.
- Readiness probes falsely report healthy or fail to reflect serving capability.

### 9.2. Selectorless Services

Selectorless Services can represent out-of-cluster backends or manually managed endpoints. In this case, `EndpointSlice` objects can be created and managed separately. Control permissions to edit `EndpointSlice` and verify destination addresses.

Do not allow untrusted workloads to create endpoints pointing to sensitive internal IPs or addresses outside allowlists. Inspect egress policies and `EndpointSlice` administration scope.

### 9.3. RBAC and EndpointSlice

`EndpointSlice` directly determines where traffic is sent. Restrict `create`, `update`, `patch`, and `delete` permissions on `EndpointSlice`. Permissions to edit Service selectors and Pod labels can also indirectly alter routing.

Audit actions on:

- `services`
- `endpointslices`
- `pods` and pod labels
- `deployments`/`statefulsets`/`daemonsets`
- ingress/gateway resources
- `networkpolicies`
- service-related cloud annotations

Do not grant namespace-wide `edit` just so a developer can change a port or debug. Use `Role`/`RoleBinding` with minimal resources and verbs.

## 10. DNS service discovery

Kubernetes typically provides DNS records for Services via a DNS add-on such as CoreDNS. The fully qualified name typically follows:

~~~text
<service>.<namespace>.svc.<cluster-domain>
~~~

The cluster domain is usually `cluster.local`, though configurable. Within the same namespace, clients can use the short Service name; across namespaces, include the namespace or full FQDN.

### 10.1. DNS records

For a `ClusterIP` Service, DNS typically returns the `ClusterIP` address. For a headless Service, DNS can return endpoint addresses. `ExternalName` returns a CNAME to the declared hostname.

Some Services with named ports may receive SRV records under Kubernetes DNS conventions. Clients must use records compatible with their libraries and protocols.

### 10.2. DNS risks

- DNS names can be spoofed or redirected via Service configuration.
- `ExternalName` can point clients to another hostname.
- Search paths and short names can resolve differently than expected if a client runs in another namespace.
- Modifying CoreDNS/configuration can alter service discovery.
- DNS caches can retain stale endpoints for a period.
- Clients not verifying TLS hostnames can connect to the wrong endpoint.
- Pods with internal DNS access can enumerate service names and topology.

### 10.3. DNS controls

- Restrict RBAC for modifying Services and CoreDNS configuration.
- Use FQDNs when needed to avoid ambiguity.
- Never use DNS names as proof of authentication.
- Verify backend TLS certificates/SANs.
- Restrict DNS exposure and egress per threat model.
- Monitor DNS record and configuration changes.
- Configure TTL/caching according to endpoint change tolerance.
- Do not let applications construct hostnames from user input without an allowlist.

## 11. Services and readiness

Service endpoints are typically updated based on Pod state and readiness. Unready Pods are normally excluded from receiving regular traffic unless the Service configures special settings such as `publishNotReadyAddresses: true`.

Readiness must reflect business-request readiness. If a probe reports ready too early, the Service may send traffic to a Pod still initializing. If readiness is overly strict, endpoints may flap and reduce capacity.

### 11.1. publishNotReadyAddresses

This field is used in certain peer-discovery models where Pods must see each other before becoming ready. It changes endpoint publication semantics and can cause clients to send traffic to unready Pods.

Enable it only when the application genuinely requires discovery before readiness. Assess client behavior, stateful bootstrapping, authentication, and the risk of an unready Pod receiving unexpected traffic.

### 11.2. Startup, liveness, and readiness

A Service does not replace probes. Liveness decides if a process needs restarting; readiness decides if a Pod should receive traffic; startup protects slow-starting apps. Misdesigned probes can cause continuous `EndpointSlice` churn and routing instability.

## 12. Session affinity and traffic policy

A Service can configure `sessionAffinity: ClientIP` to prefer routing requests from the same client IP to the same endpoint for a period. This is a Service-layer affinity mechanism, not session authentication or a guarantee a user always hits the same Pod.

Considerations:

- Client IP may be a shared NAT/proxy address.
- A single user may change IPs.
- Affinity can cause load imbalance.
- Pod restarts or endpoint changes break affinity.
- Do not store session state solely in one Pod's memory if availability is required.
- Never use `ClientIP` affinity instead of proper session management.

`internalTrafficPolicy: Local` can restrict internal traffic to endpoints on the receiving node when supported by the implementation. This can impact load distribution and availability if a node has no local endpoint. Verify behavior by version and dataplane.

## 13. External traffic and client IP

When external traffic enters a Service, the source IP may be preserved or modified by load balancers, kube-proxy/dataplane, and external traffic policies. Do not trust `X-Forwarded-For` or client IP headers unless you verify which trusted proxy added them.

Factors to inventory:

- Load balancer source IP.
- `NodePort` and node addresses.
- `externalTrafficPolicy`.
- Health check node port if used.
- Proxy protocol if supported by the provider.
- Forwarded header policies.
- Firewalls/security groups.
- Service mesh ingress gateways.

If an application uses IP for rate limiting or auditing, determine the exact trusted hop and how duplicate headers are handled. IP addresses should never be the sole factor for authorization.

## 14. Ingress, Gateway API, and Services

Ingress and Gateway API provide HTTP/TLS routing to backend Services. A Service remains the backend target in many architectures, while exposure is governed by listeners, routes, controllers, and cloud integrations.

### 14.1. Ingress

The Ingress resource describes host/path HTTP(S) routing. An Ingress controller is required to implement it. An Ingress object alone creates no proxy unless a matching controller is active in the cluster.

Review:

- Exposed hostnames and paths.
- TLS secrets and certificate lifecycles.
- Ingress class/controller.
- Provider/controller-specific annotations.
- Backend Service/port mappings.
- Authentication, WAF, and rate limits at the ingress layer.
- Default backends and wildcard hosts.
- Direct `NodePort`/`LoadBalancer` bypasses.

### 14.2. Gateway API

Gateway API separates listeners, routes, and backend references into resources such as `GatewayClass`, `Gateway`, `HTTPRoute`, and other route types. It supports role separation between platform owners and application teams via attachment policies and `allowedRoutes`.

Check:

- Who can create `GatewayClass`/`Gateway` and who can attach Routes.
- Listener hostnames, protocols, ports, and TLS.
- Route `parentRefs` and `backendRefs`.
- Namespace/`allowedRoutes` policies.
- `ReferenceGrant` for cross-namespace backend references.
- Controller implementation and extensions.
- Policy attachment and behavior when policies fail to apply.

Do not assume every controller supports every feature identically. Check `Accepted`/`Programmed`/`ResolvedRefs` status conditions and test live traffic.

### 14.3. Services still require authorization

Ingress/Gateway may enforce TLS, authentication, or route policies, yet backend Services/Pods may still be reachable via `ClusterIP`, `NodePort`, or another internal path. Check bypass paths and maintain authorization at the backend.

## 15. NetworkPolicy and Service reachability

Standard Kubernetes `NetworkPolicy` controls L3/L4 traffic to Pods based on namespace selectors, pod selectors, IP blocks, and ports. Policies take effect only if supported and enforced by the network plugin/CNI. `NetworkPolicy` does not attach directly to the Service object.

### 15.1. Default deny

Apply default-deny ingress and egress per namespace or workload, then open required flows. Ensure DNS, health checks, telemetry, and required dependency traffic remain permitted.

Illustrative example policy allowing only Pods in namespace `frontend` to call port 8080 of Pods labeled `app.kubernetes.io/name: orders-api`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress
  namespace: commerce
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Test this illustrative policy against the real CNI, namespace labels, and other flows such as monitoring, ingress controllers, or service mesh. If the namespace has default-deny, add mandatory allow rules to avoid outages.

### 15.2. Services and policy enforcement

Traffic sent to a `ClusterIP` ultimately reaches a Pod endpoint. Policies are typically enforced at the Pod/network layer, though NAT ordering and enforcement depend on the CNI/dataplane. Verify implementation behavior, especially with `hostNetwork`, external traffic, service mesh, or an eBPF dataplane.

### 15.3. NetworkPolicy is not an identity policy

`NetworkPolicy` typically relies on labels and IPs/ports rather than authenticating users or service principals at the application layer. An allowed Pod can still send unauthorized requests. Use mTLS/workload identity and authorization for sensitive services.

## 16. RBAC and Service administrative privileges

Kubernetes RBAC controls who can read or modify Service and related resources. `create`/`update`/`patch` on Services can alter `type`, `selector`, `port`, `externalName`, or annotations. Managing `EndpointSlice` can alter backend addresses.

### 16.1. Permissions to review

- `get`/`list`/`watch` `Service`.
- `create`/`update`/`patch`/`delete` `Service`.
- `get`/`list`/`watch`/`create`/`update`/`patch`/`delete` `EndpointSlice`.
- Patching Pod labels or workload templates.
- Managing Ingress/Gateway API routes.
- Managing `NetworkPolicy`.
- Managing Secrets holding TLS certificates.
- Managing namespace labels used in policies.
- Cloud IAM permissions of the load balancer provisioning controller.

Do not grant `cluster-admin` to developers merely to expose an application. Use namespace-scoped `Role`/`RoleBinding` with minimal resources and verbs. Separate application deployment rights from network boundary modification rights when appropriate.

### 16.2. Namespace and label governance

`NetworkPolicy` and Service selectors typically rely on labels. If a principal can edit namespace labels or critical Pod labels, they can influence policy selection or endpoint selection. Protect sensitive labels via admission policies, RBAC, and deployment workflows.

## 17. Cloud load balancer integration

When a `LoadBalancer` Service is created, the cloud controller or provider integration can provision resources outside Kubernetes. This extends the attack surface into the cloud account/project.

Associated resources may include:

- Load balancers and listeners.
- Target groups/backend pools.
- Security groups/firewall rules.
- Subnets and route tables.
- Health checks.
- Public or private IPs.
- DNS records.
- Certificates and secret references.
- Controller IAM roles/service accounts.

Reconcile Service manifests against actual cloud resources. Wrong annotations or overly broad controller roles can create public exposure, open ports, or alter subnets.

### 17.1. Least privilege for the cloud controller

The cloud controller needs permissions to create and manage required resources. Scope permissions by account, region, tag, resource type, or scope if supported by the provider. Do not grant full account-admin privileges merely to manage cluster load balancers.

### 17.2. Internal load balancers

Internal load balancers restrict access paths to private networks, but do not authenticate callers. Security groups, route tables, network segmentation, identity, and backend authorization remain necessary. Check whether peering, VPNs, transit gateways, or shared networks expand the caller set beyond expectations.

## 18. TLS and service-to-service identity

The Service object does not encrypt traffic. Pod-to-Pod traffic typically traverses a network overlay or node network; when confidentiality/integrity is required, implement TLS at the application or service mesh layer.

### 18.1. Application-layer TLS

- Backends serve proper HTTPS/gRPC TLS.
- Clients verify certificate chains and hostnames.
- Private CAs are managed and rotated.
- Never disable certificate verification to work around errors.
- Secrets containing private keys have restricted RBAC and mounts.
- TLS configuration matches protocol and client requirements.

### 18.2. mTLS and workload identity

A service mesh or framework can issue identities to workloads and enforce mTLS between services. Requirements:

- Identities bound to verified service accounts/workloads.
- Caller/service allowlist policies.
- Automatic certificate rotation and revocation handling.
- Authorization policies by namespace, service account, and operation.
- Bypass controls when Pods can be called directly outside the mesh.
- Audits of peer authentication and authorization policy changes.

mTLS authenticates workloads at the connection layer; applications still need user-, tenant-, and resource-level authorization.

## 19. DNS, ExternalName, and egress control

Service discovery can direct applications to internal addresses or external hostnames. Egress controls restrict workloads to connecting only to required destinations.

Requirements:

- Per-workload egress destination allowlists.
- Controlled DNS resolvers and CoreDNS configuration.
- Restricted permission to create `ExternalName`.
- Hostname and TLS certificate verification for external connections.
- Blocking metadata endpoints and sensitive IP ranges per policy.
- Monitoring anomalous DNS queries and record changes.
- Never constructing destinations from user input.
- Validating redirects and DNS resolution when applications fetch URLs.

Standard `NetworkPolicy` can restrict egress by namespace/pod selector, IP block, and port; FQDN-based controls usually require CNI features or a dedicated egress gateway. Do not assume standard `NetworkPolicy` can allowlist hostnames directly.

## 20. Service mesh and proxy sidecars

A service mesh can add proxy sidecars or an ambient dataplane for mTLS, telemetry, retries, timeouts, and traffic policies. The Service remains the discovery/routing abstraction; the mesh adds an identity and policy layer between workloads.

Risks to consider:

- Sidecar injection disabled or bypassed.
- Proxy policies not applied to new workloads.
- mTLS permissive mode left enabled longer than needed.
- Overly broad authorization policies.
- Retries/timeouts amplifying load or side effects.
- Mesh control plane compromised.
- Certificates or trust roots exposed.
- `hostNetwork` or excluded ports bypassing the proxy.

Inventory Services, workloads, mesh enrollment, peer authentication, authorization policies, egress gateways, and control planes. Test both mesh-routed paths and paths capable of bypassing the mesh.

## 21. Observability and Service auditing

Changes to `Service` and `EndpointSlice` can redirect traffic. Monitor both resource state and network behavior.

Record:

- `Service` create/update/delete.
- Type, port, selector, `externalName`, and annotation changes.
- `ClusterIP`, `nodePort`, and `loadBalancer` ingress changes.
- `EndpointSlice` create/update/delete and endpoint address changes.
- Selector/Pod label changes affecting backends.
- Ingress/Gateway route attachment changes.
- `NetworkPolicy` and namespace label changes.
- Cloud load balancer, listener, security group, and DNS changes.
- RBAC/`RoleBinding` changes.
- Deployment identity, actor, timestamp, and change reference.

Do not log secrets or certificate private keys. Configure Kubernetes audit logs with proper retention and access controls. Correlate resource changes with deployment IDs, Git commits, or change tickets to distinguish legitimate updates.

### 21.1. Useful metrics

| Metric | Purpose |
|---|---|
| Service count by type | Track public/private Service counts and anomalous changes |
| `LoadBalancer`/`NodePort` exposure | Detect endpoints opened unexpectedly |
| `EndpointSlice` endpoint count | Detect sudden drops or spikes in Service backends |
| Ready endpoint ratio | Track service availability |
| Service route errors | Detect `port`/`targetPort` or endpoint mismatches |
| DNS failure/latency | Monitor service discovery health |
| `NetworkPolicy` denials | Detect blocked flows or anomalous access attempts |
| Cross-namespace traffic | Observe east-west communication |
| `ExternalName` changes | Track changes to external targets |
| RBAC changes | Detect expanded `Service`/`EndpointSlice` management privileges |
| Cloud LB config drift | Detect listener/firewall/subnet drift from baseline |
| TLS/mTLS failures | Track identity or certificate errors |

## 22. Example: internal API and public entry point

An e-commerce system runs frontend, orders API, and database in Kubernetes. Only the frontend may call the orders API, via Ingress/Gateway; only the orders API may reach the database. The database Service is `ClusterIP`; the orders API is `ClusterIP` behind the Gateway. A dedicated `LoadBalancer` Service exists solely for the ingress controller.

| Component | Service/exposure | Controls |
|---|---|---|
| Frontend | `ClusterIP` behind public ingress | Public entry only at gateway/ingress |
| Orders API | `ClusterIP` | Only frontend and workers allowed via `NetworkPolicy` |
| Database | `ClusterIP` or headless depending on architecture | Only orders API/database peers allowed |
| Ingress/Gateway controller | `LoadBalancer` | Public listener, WAF, TLS, and source controls |
| Monitoring | Internal `ClusterIP` | Accessible only to monitoring agents |
| Admin/debug | No public Service | Restricted management path and strong identity |

Reference flow:

1. Internet client calls public hostname.
2. Cloud load balancer forwards traffic to ingress/gateway controller.
3. Gateway authenticates the request and routes to the orders Service.
4. Service selects ready Pod endpoints with exact matching labels.
5. Orders API verifies user/tenant and permissions on the order.
6. Orders API calls the database Service over the network path permitted by `NetworkPolicy`.
7. Database authenticates the workload and allows only required operations.
8. Metrics and audits record route, principal, and outcome without exposing secrets.

If an unrelated Pod in another namespace tries to call the orders Service, `NetworkPolicy` must block the flow. If an allowed Pod connects yet sends an unauthorized request, application authorization must still deny it.

## 23. Service control record template

The following YAML illustrates how to document a Service and related layers. Replace values with verified cluster configuration.

~~~yaml
kubernetes_service:
  id: orders-api
  owner: commerce-platform-team
  namespace: commerce
  service:
    type: ClusterIP
    selector:
      app.kubernetes.io/name: orders-api
      app.kubernetes.io/component: api
    ports:
      - name: http
        protocol: TCP
        port: 80
        target_port: http
    external_name: null
    publish_not_ready_addresses: false
  exposure:
    public: false
    entry_point: approved_gateway
    direct_nodeport: forbidden
    direct_backend_access: restricted
  endpoints:
    source: selector_managed_endpoint_slices
    expected_workload: orders-api
    readiness_required: true
    manual_endpoint_changes: restricted
  network:
    ingress_allowlist:
      - frontend-workload
      - order-worker
    egress_policy: default_deny_with_explicit_allow
    tls_or_mtls: required_by_service_policy
  authorization:
    service_is_auth_boundary: false
    backend_authentication: required
    object_level_authorization: required
  administration:
    service_edit: namespace_role_only
    endpoint_slice_edit: restricted
    pod_label_changes: controlled_deployment
    cloud_controller_permissions: least_privilege
  observability:
    audit_service_changes: true
    audit_endpoint_changes: true
    monitor_public_exposure: true
    log_secrets: false
  review:
    last_verified: "2026-11-28"
    test_suite: kubernetes-service-security
~~~

Fields such as `entry_point`, `ingress_allowlist`, and `tls_or_mtls` are reference control metadata, not standard Kubernetes Service API fields. Map them to corresponding `NetworkPolicy`, RBAC, Gateway/Ingress, mesh, and cloud policies.

## 24. Testing Services within approved scope

Testing uses only assigned namespaces, Services, Pods, client identities, and test data. Never create public `LoadBalancer`s, open `NodePort`s, or edit `EndpointSlice` in production without explicit approval.

### 24.1. Inventory and routing

- List Services by namespace and type.
- Reconcile selectors against Pod labels and `EndpointSlice`.
- Verify `port`, `targetPort`, protocol, and named ports.
- Verify `ClusterIP` DNS resolution.
- Verify headless Services return expected endpoints.
- Verify `ExternalName` resolves to the approved hostname.
- Verify no public Services or `NodePort`s exist outside the inventory.

### 24.2. Exposure and network policies

- Verify `NodePort` is open only from permitted sources.
- Verify `LoadBalancer` uses the designed internal/public scheme.
- Inspect security groups, firewalls, subnets, and listeners.
- Attempt to access the Service from an unauthorized namespace/workload and verify it is blocked.
- Verify authorized workloads can reach the right port.
- Verify direct Pod IPs and node addresses do not create unintended bypasses.
- Verify egress to `ExternalName` or external endpoints is restricted.

### 24.3. Selectors and EndpointSlice

- Check for duplicate labels or overly broad selectors in a test namespace.
- Verify unintended Pods do not become endpoints.
- Verify readiness transitions update endpoints per policy.
- Verify `publishNotReadyAddresses` is enabled only when required.
- Check patch permissions on `Service` and `EndpointSlice` for unauthorized roles.
- Verify manual endpoints do not point to IPs outside the allowlist.

### 24.4. Identity and TLS

- Verify the Service is not treated as authentication.
- Call the backend without a valid token or workload identity and verify rejection.
- Verify TLS hostname/SAN and certificate validation.
- Verify mTLS peer identity and authorization policies if using a service mesh.
- Modify tenant/resource IDs in test requests and verify the backend denies out-of-scope access.

### 24.5. Cloud integration and lifecycle

- Change Service type in a test environment and verify cloud resources are created/deleted cleanly.
- Verify annotations do not open unintended public listeners.
- Verify load balancer health checks and target endpoints.
- Verify cleanup when a Service is deleted or changes type.
- Verify RBAC and auditing record the actor and changes.
- Check for configuration drift between Service manifests and cloud resources.

### 24.6. Stop conditions

Stop testing if traffic reaches out-of-scope workloads or addresses, unexpected public exposure appears, `EndpointSlice` points to unauthorized real resources, or changes cause service disruption. Record namespace, Service name, client identity, timestamp, and results; do not record secrets or business data. Report to the point of contact per Rules of Engagement.

## 25. Common mistakes

**Assuming ClusterIP means only trusted workloads can connect.** `ClusterIP` is an internal address, not authorization. Use `NetworkPolicy`, identity, and backend authorization.

**Using overly generic selectors.** Other Pods with matching labels can become endpoints. Use specific labels managed through deployment templates.

**Assuming a Service authenticates clients.** Services only provide discovery/routing. Backends must still verify callers and permissions.

**Creating NodePort or LoadBalancer without reviewing firewalls.** Nodes and cloud listeners can open new access paths. Inventory network paths and source ranges.

**Assuming LoadBalancer is always public or always private.** Scheme depends on provider/controller. Verify actual cloud resources.

**Treating ExternalName as a proxy.** `ExternalName` only creates a DNS alias. Clients still connect directly to the target hostname and require TLS/egress policies.

**Ignoring EndpointSlice.** Actual backends can differ from expectations if selectors, labels, or endpoints are altered. Audit `EndpointSlice` and RBAC.

**Using headless Services without testing client behavior.** Clients must handle multiple addresses and endpoint lifecycles. Test DNS caching and failover.

**Enabling publishNotReadyAddresses casually.** Clients may receive addresses of unready Pods. Enable only when applications require pre-readiness discovery.

**Using DNS names as identity.** DNS provides discovery only, not proof of service peer identity. Use TLS/mTLS and workload identity.

**Relying on NetworkPolicy without verifying CNI.** Policies may not be enforced if the plugin lacks support or is misconfigured. Test actual traffic.

**Granting developers broad EndpointSlice or label edit permissions.** They can redirect traffic to different backends. Restrict RBAC and admission policies.

**Protecting ingress while forgetting direct access paths.** `NodePort`, public Pod/host paths, or backend listeners can bypass gateways. Review all network paths.

**Not reconciling cloud resources post-deployment.** Annotations or controllers can create unintended listeners/security groups. Use drift detection and auditing.

## 26. Kubernetes Service review workflow

A review cycle can proceed in this sequence:

1. List all Services by cluster, namespace, type, owner, and environment.
2. Record DNS name, `ClusterIP`, ports, `nodePort`, external IP, `loadBalancer` address, and exposure path.
3. Reconcile selectors against Pod labels and live `EndpointSlice`s.
4. Classify Services as internal, public, partner, headless, or external alias.
5. Inspect `NodePort`, `LoadBalancer`, `externalIPs`, annotations, and cloud firewalls.
6. Review `ExternalName`, DNS, egress routes, and TLS hostnames.
7. Check Ingress/Gateway backend references and direct access bypasses.
8. Verify `NetworkPolicy`, CNI enforcement, namespace labels, and workload identity.
9. Review RBAC on `Service`, `EndpointSlice`, Pod labels, Gateway/Ingress, and `NetworkPolicy`.
10. Inspect readiness, `publishNotReadyAddresses`, session affinity, and traffic policies.
11. Reconcile cloud load balancers, security groups, subnets, listeners, and health checks against manifests.
12. Test routing, isolation, authentication, and lifecycle within approved scope.
13. Document findings, evidence, owners, priorities, and remediation deadlines.
14. Update the attack surface inventory whenever Services, endpoints, exposure, or cloud integrations change.

Every Service must have an owner, namespace, type, selector, port mapping, endpoint source, DNS name, caller allowlist, exposure path, `NetworkPolicy`, backend authentication, RBAC owner, cloud resource reference, and test evidence. Maintaining this information lets an organization know where traffic flows, which endpoints receive requests, and who has authority to alter those paths.

## Conclusion

Kubernetes Services provide stable names and access points for Pods or external hostnames, while also creating network paths that must be inventoried and controlled. Protecting Services requires choosing appropriate types and exposure; keeping selectors, `EndpointSlice`, and labels under proper administrative control; restricting `NodePort`/`LoadBalancer` and cloud firewalls; governing `ExternalName` and DNS/egress; enforcing CNI-verified `NetworkPolicy`; and protecting Services with workload identity, TLS/mTLS, and backend authorization. Review both Ingress/Gateway and direct access paths to prevent bypasses. Reconciling the Service inventory against `EndpointSlice`, RBAC, network policies, and cloud resources helps reduce unintended east-west access, misconfigured public exposure, and unauthorized routing changes.
