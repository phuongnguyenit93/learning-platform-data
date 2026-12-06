# Setting Up Service Discovery, Domains, and Access Endpoints

## 1. Why Is Service Discovery a Core Capability of a Runtime Platform?

In an **Internal Developer Platform (IDP)**, developers want more than just a successfully deployed application. They also need to know **where the service lives, who is allowed to call it, by what name, over which protocol, and when an endpoint is genuinely ready**. A platform that provisions containers, VMs, or managed runtimes without contracted service discovery and routing pushes DNS, reverse proxies, load balancers, TLS, and network policies back onto every application team.

For example, the Checkout team scaffolds `orders-api` from a standard template. The pipeline builds and deploys the image and instances report healthy, yet `payment-events-worker` cannot resolve `orders-api`; or `orders.prod.corp.example.com` points at the wrong gateway; or the TLS certificate mismatches the hostname. From a developer's perspective, the service is **not yet usable** even though the workload is running.

The runtime platform needs a **bounded self-service path**: starting from service identity and exposure requirements, the platform provisions endpoints, configures routing/certificates/policies, verifies connectivity from the caller's vantage point, and publishes accurate metadata into the service catalog.

**Core principle:** service discovery, DNS, access endpoints, routing, and authorization are related, yet none replaces another. Finding a hostname does not grant permission to call it; successful DNS resolution does not prove the app is healthy; listing a service in the catalog does not guarantee a live route exists.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **service identity, catalog discovery, runtime discovery, DNS, and API endpoints**.
2. Design service names, namespaces, domains, zones, and URLs across environments, owners, and lifecycles.
3. Understand Service/EndpointSlice/DNS/Gateway mechanics, ingress, load balancers, service meshes, and multi-cluster discovery.
4. Build internal/public exposure contracts, TLS, identity, policies, and hostname ownership controls.
5. Design self-service APIs/manifests enforcing collision checks, idempotency, provenance, and provider readback.
6. Handle rollouts, migrations, DNS propagation, decommissioning, and layered resolution/routing failures.
7. Measure and test endpoint behavior from developer and consumer perspectives.

## 2. Five Concepts That Must Stay Separate

| Concept | Question answered | Example | What it does NOT guarantee |
| --- | --- | --- | --- |
| **Service identity** | Which service, and who owns it? | `component:default/orders-api` | Does not automatically provide a network address |
| **Service catalog** | Where to find the service, owner, docs, dependencies, and lifecycle? | `orders-api` entity in the catalog | Metadata is not always live runtime state |
| **Runtime discovery** | How does a workload locate current backend targets? | `orders-api.checkout-prod.svc.cluster.local` | Does not automatically grant access rights |
| **DNS** | Which records/targets does a name resolve to? | `orders.prod.corp.example.com` | Does not confirm valid requests/app behavior |
| **Endpoint/routing** | Which protocol, port, gateway, and route do clients traverse? | `https://orders.prod.corp.example.com` | Does not guarantee business correctness |

**Service identity should remain stable** across the business lifecycle, while endpoints may change across clusters, regions, gateways, or providers. One service may expose **multiple endpoints**: a private API, partner API, internal metrics endpoint, or regional endpoints. A single catalog entity may also represent a product backed by multiple runtime workloads.

### Viewing from the caller's perspective

~~~mermaid
flowchart LR
    D[Developer] --> C[Service Catalog: find owner and contract]
    A[Consumer application] --> N[DNS / Discovery]
    N --> L[Gateway / Service VIP / LB]
    L --> P[Healthy backend instances]
    I[Identity + Network Policy] -.-> L
    I -.-> P
    C -->|Metadata and real endpoints| A
    P --> O[Metrics / Traces / Logs]
~~~

The catalog serves **semantic and governance discovery**. DNS and endpoint resolvers serve **runtime connectivity**. If a URL field is stored in the catalog, specify which configuration/observed state version it reflects and which mechanism updates it.

## 3. Conditions Required to Consider an Endpoint Ready

The platform needs to distinguish these milestones:

1. **Accepted:** API accepted the endpoint creation request and issued an operation ID.
2. **Authorized:** caller/owner is permitted to request that hostname, exposure, and policy.
3. **Configured:** records or manifests have been written to desired state.
4. **Provisioned:** gateway/load balancer and provider resources have been created.
5. **DNS observed:** queries through the appropriate resolver return expected records.
6. **TLS verified:** certificate and trust chain match hostname, validity period, and environment config.
7. **Route verified:** requests from permitted vantages reach the target backend/revision and pass contract tests.
8. **Ready for consumers:** owner receives real links, auth requirements, SLOs/runbooks, and live status.

Never treat a `201 Created` from a DNS API or an existing `Ingress` object in a cluster as proof that an endpoint is serving. DNS and load balancers propagate asynchronously; certificates may still be pending, backends unready, or network paths blocked by policy.

### Desired state differs from observed state

| Layer | Desired | Observed verification needed |
| --- | --- | --- |
| DNS | Hostname points to approved gateway target | Resolver on the target network sees accurate records and TTL |
| Gateway | Host/path binds listener and backend | Gateway programmed/accepted, address available per controller |
| TLS | Certificate covers hostname | TLS handshake and hostname validation succeed |
| Backend | Service has ready endpoints | Real traffic reaches target workload; smoke test passes |
| Security | Only authorized callers allowed | Positive/negative access tests pass across network zones |
| Catalog | Endpoint and owner registered | Metadata matches provider; no guessed links |

The criteria for `READY` must be documented in the **output contract**, never used as an unverified badge.

## 4. Naming Model: Service, Namespace, Environment, Domain

An IDP should define **stable, understandable, collision-resistant, and scalable naming rules**. If every team invents DNS names freely, services collide or end up tied to outdated team names after reorganizations.

### Naming layers that must stay unambiguous

| Identifier | Example | Lifecycle and scope |
| --- | --- | --- |
| Catalog service ref | `component:default/orders-api` | Business identity with owner/relations |
| Workload name | `orders-api` | Deployment identifier within a runtime scope |
| Kubernetes namespace | `checkout-prod` | API/policy scope; not automatically a complete trust boundary |
| Kubernetes Service name | `orders-api` | Internal target name within a namespace |
| Internal DNS | `orders-api.checkout-prod.svc.cluster.local` | Cluster DNS; suffix depends on configuration |
| Custom private FQDN | `orders.prod.corp.example.com` | Internal name in an org-managed zone |
| Public FQDN | `api.example.com` | Name approved for Internet publication |
| Endpoint URL | `https://orders.prod.corp.example.com/v1` | Scheme, host, port/path, and contract |
| Provider resource ID | Actual LoadBalancer/Gateway/service ID | Infrastructure identity for reconciliation/audit |

In Kubernetes, the default suffix is typically `cluster.local`, though **cluster domains can be configured differently**. Short Service names like `orders-api` rely on pod DNS search paths, making cross-namespace short names error-prone; use FQDNs or namespace-qualified names for clarity.

### Naming principles

- Explicitly separate **dev, staging, production, and preview**; avoid environment-less names for non-production endpoints.
- Validate names against provider DNS label/domain rules; never derive FQDNs automatically from display names containing spaces, accents, or invalid characters.
- Derive resource scopes from catalog identity/owner rather than letting clients pick arbitrary parts of hostnames.
- Avoid putting personal names or sensitive data into hostnames.
- Never reuse an active hostname without a transition plan and verification.
- Decouple stable consumer-facing names from ephemeral physical targets (IPs/instances/pods).

**A domain is not just a string.** It belongs to a zone with owners, update permissions, certificate policies, history, delegation rules, and conflict handling.

## 5. Classifying Access Endpoints and Trust Boundaries

A workload may require one or more exposure types, yet should never become public by default merely for opening an HTTP port.

| Endpoint type | Consumer | Recommended default | Guardrails |
| --- | --- | --- | --- |
| **No inbound** | Workers/crons receiving no requests | Create no HTTP hostname | Prevent pointless ingress |
| **Cluster-private** | Pods in eligible namespaces/clusters | Kubernetes Service / mesh identity | NetworkPolicy, workload identity, namespace rules |
| **Org-private** | Clients on corporate/VPC/private networks | Private DNS + internal gateway/LB | VPN/private connectivity, auth, TLS |
| **Partner** | Specific external partners | Dedicated controlled gateway | Appropriate auth/mTLS/OAuth, ACLs, quotas, approval |
| **Internet-public** | External Internet clients | Only with approval and clear use case | WAF/gateway, rate limits, auth, abuse monitoring, TLS |
| **Admin/management** | Operators or trusted automation | Never share with public business endpoints | Admin identity, audit, network isolation |
| **Observability** | Authorized collectors/scrapers | Internal paths/bindings | Never expose raw metrics or debug endpoints to Internet |

For instance, `payment-events-worker` does not need `worker.prod.example.com` just because it exposes a metrics port. Classification must follow **how users or systems actually connect**, not which ports a container opens.

### Internal does not automatically mean trusted

An API behind a private gateway can still be called by a compromised internal workload. Combine network reachability with **caller authentication, authorization, mTLS, or token validation** as appropriate, rather than treating "inside the same VPC" as proof of authorization.

## 6. Request Path: DNS Is Only One Step

For a private API, a request typically traverses this path:

~~~mermaid
flowchart TD
    A[Consumer app / browser on permitted network] --> B[Zone-appropriate DNS resolver]
    B --> C[Gateway/LB address]
    A -->|HTTPS to hostname| C
    C --> D[Gateway listener + routing rule]
    D --> E[Service backend / load balancing]
    E --> F[Ready instances]
    X[Certificate + auth + policy] -.-> C
    Y[Network policy + service identity] -.-> E
    Z[Catalog / traces + logs + metrics] -.-> A
    Z -.-> F
~~~

Remember: **a DNS resolver returns records; it does not forward HTTP requests**. Clients use DNS answers to open connections. The gateway inspects SNI/Host/path/headers/protocol and selects a backend per config. In-cluster discovery then distributes traffic across ready endpoints.

If DNS works but the gateway lacks a route, clients may see gateway 404s. If the gateway matches but backends are unready, clients may see upstream 503s. If the certificate mismatches, TLS handshakes fail **before any HTTP request is sent**. Test each layer systematically instead of just "pinging the host."

## 7. DNS Records and TTLs: What Platforms Must Know

Common DNS record types:

| Type | Function | Pitfalls |
| --- | --- | --- |
| `A` | Name → IPv4 | IPs can change when swapping LBs/providers |
| `AAAA` | Name → IPv6 | IPv6 clients need working routes/firewalls |
| `CNAME` | Alias one name → another name | Generally disallowed at zone apex per standard DNS; some providers offer custom ALIAS/ANAME |
| `SRV` | Publishes target/port for supporting protocols | Most HTTP clients ignore SRV records even if present |
| `TXT` | Metadata/ownership proof or DNS challenges | Never store arbitrary sensitive secrets |
| `CAA` | Restricts which CAs may issue certs for a domain | Misconfiguration breaks certificate issuance |
| `NS` | Delegates a zone to nameservers | Broken delegation breaks resolution for the entire zone |

An HTTP URL like `https://orders.prod.corp.example.com` does not need port 443 encoded in DNS; URL scheme semantics determine the default port. For non-standard ports, the endpoint contract must state port, protocol, and gateway policy explicitly.

### TTL does not guarantee synchronized cutovers

**Time to Live (TTL)** specifies how long resolvers may cache a record per DNS rules, yet clients, local resolvers, OS caches, libraries, and proxies cache or hold open connections differently. Even short TTLs do not move all traffic instantly; long TTLs stretch cutovers out. **Negative caching** also caches non-existent name responses.

Therefore, DNS target flips should not be your primary canary/rollback switch when instant traffic control is required. For HTTP, a gateway supporting weighted routing/traffic splitting offers far better control and observability; when DNS changes are unavoidable, plan coexistence windows and verify resolver behavior.

### Do not use round-robin DNS as a substitute for health-aware routing

Multiple A/AAAA records spread clients across addresses, yet DNS itself is unaware of pod readiness or business SLOs. Health-checked DNS routing or LBs, where offered, are provider-specific capabilities whose consistency, failover timing, and SLAs must be verified.

## 8. Zone Governance, Hostname Creation Rights, and Per-Environment Authorization

A DNS zone may be owned by platform, networking, or a dedicated team. Developers need self-service, not unrestricted write access across entire zones.

### Delegation workflow

1. Platform registers **approved zones** and properties: public/private, environment, region, DNS provider, allowed certificate issuers.
2. Each hostname request binds service identity, owner, workload, environment, and exposure type.
3. Backend verifies the caller can manage the target service/team and namespace.
4. Policy validates naming conventions, data classification, zone permissions, and hostname collisions.
5. A scoped DNS controller/worker creates or updates only authorized records.
6. Operation records record ID/zone ID, live target, and ownership evidence.
7. Portal/catalog displays whether the hostname is requested, programmed, verified, or blocked.

A request for `orders.prod.corp.example.com` should not be granted to the Finance team merely because they are authenticated developers. **Hostname ownership** affects brand, product access, data, and trust boundaries, not just string uniqueness.

### Preventing hostname hijacking

- Enforce **atomic reservations** per zone and FQDN so concurrent operations cannot claim the same host.
- Never transfer an assigned host to another owner just because an old repository was deleted.
- When changing targets, verify resource revision and real ownership rather than trusting request payload fields.
- During decommissioning, remove aliases pointing to released endpoints to prevent **dangling DNS/subdomain takeovers**.
- Manage TTLs, certificate revocation/expiry, and external references during ownership transfers.
- Audit every record change, requester, approver, and provider outcome.

## 9. Private DNS, Public DNS, and Split-Horizon

One name can resolve differently depending on network context. **Split-horizon DNS** returns different answers for the same name or namespace based on which resolver queries it. It helps internal clients hit private LBs while external clients hit public ones, though it complicates diagnostics.

| Model | Example | Advantages | Risks |
| --- | --- | --- | --- |
| Separate FQDNs by scope | `orders.prod.corp.example.com` vs. `api.example.com` | Clear consumer and exposure intent | Developers must pick the right name |
| Split-horizon on same FQDN | `orders.example.com` yields private/public targets | Clients can use one URL | DNS caching, resolver paths, TLS, and complex testing |
| Cluster-local DNS | `orders-api.checkout-prod.svc.cluster.local` | Integrated Service discovery | Usually meaningful only within that cluster/network |
| Multi-zone private DNS | Private zones per VPC/region | Scoped reach and permissions | Needs DNS forwarding, peering, collision controls |

**Do not assume "private DNS" equals private network reachability.** A resolver can return a private IP while route tables, security groups, firewalls, network policies, identity, or TLS still block traffic. A user on a VPN using the wrong resolver may see `NXDOMAIN` while pods inside the cluster resolve normally.

### Diagnostic rule

When a developer reports "DNS is broken," ask **where the query ran from**: a pod in the namespace, a VPC bastion, a VPN workstation, or the Internet. Querying a private zone from a laptop using a public resolver proves nothing about the private zone's configuration.

## 10. Service Discovery in Kubernetes: Service and EndpointSlice

In Kubernetes, a **Service** provides stable access to a set of backends. A Service typically uses selectors to match pods while controllers maintain endpoint lists. **EndpointSlice** represents endpoints bound to a Service and powers modern discovery/routing.

### Internal Service example

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: checkout-prod
  labels:
    app.kubernetes.io/name: orders-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Provided cluster DNS works and pods carry matching labels/ports, in-cluster clients can call `orders-api.checkout-prod.svc.cluster.local` (adjusting cluster domain if customized). A `ClusterIP` Service does not create an Internet-facing endpoint.

**Selectors are not security policies.** Pods with matching labels in the same namespace can be selected regardless of intent; control deployment/label permissions, NetworkPolicies, service accounts, and readiness. An existing Service object also does not prove ready endpoints exist or that the app handles requests properly.

### Service discovery and readiness

Readiness probes typically determine whether a pod joins ready endpoints; propagation through endpoint controllers, kube-proxy, or the dataplane carries latency. During rollouts, verify **ready endpoints and live traffic** rather than relying solely on `kubectl get service`.

### Headless Services

With `clusterIP: None`, DNS can return endpoint targets directly instead of a virtual ClusterIP. This suits certain stateful or client-side discovery systems, provided clients handle multiple endpoints, churn, and health properly. **Do not make headless Services the default for HTTP APIs** without a concrete need.

## 11. Service Discovery Is Not an HTTP Gateway

Inside a cluster, Service DNS may suffice for service-to-service traffic, whereas external clients require an **ingress/routing layer**. Distinguish these roles:

| Component | Role | What it does NOT automatically provide |
| --- | --- | --- |
| Kubernetes Service | Virtual endpoint/service over backends | User authentication or public hostnames |
| Ingress controller | HTTP(S) routing per Ingress rules | Complex policy APIs in every implementation |
| Gateway/API gateway | Listeners, routes, TLS, policies, observability per capability | Backend business authorization |
| Load balancer | Distributes connections across targets | Application-level business auth |
| Service mesh | Workload-to-workload identity/transport/routing per config | Catalog ownership or public DNS management |
| DNS controller | Syncs DNS records with desired resources | Certificate validity or healthy backends |
| Certificate controller | Issues/renews certs per issuer/ownership | Caller authorization |

An organization may use some subset of these components rather than all of them. A managed container runtime may include integrated HTTPS routing, while a Kubernetes cluster uses Gateway API or an Ingress controller. **The developer contract should focus on exposure, host, protocol, auth, and routing semantics** without forcing everyone to learn specific controller names.

## 12. Gateway API Example for an HTTP Endpoint

Kubernetes Gateway API models Gateways, Routes, and listener-to-backend bindings. Below is an **HTTPRoute example** routing to `orders-api`. A prerequisite is that the cluster has Gateway API CRDs and a controller supporting the corresponding version/features installed.

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api
  namespace: checkout-prod
spec:
  parentRefs:
    - name: internal-gateway
      namespace: platform-gateways
  hostnames:
    - orders.prod.corp.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v1
      backendRefs:
        - name: orders-api
          port: 80
~~~

**This snippet does not create the Gateway, listener, DNS record, or TLS certificate.** The Gateway in `platform-gateways` must allow routes from `checkout-prod` via `allowedRoutes` and matching listeners; controllers may require separate resources for TLS or policies. Route attachment and status conditions must be verified on your specific controller/version.

### Live conditions to inspect

- `Accepted`: did the Gateway accept the route under namespace and listener rules?
- `ResolvedRefs`: do referenced backend Services exist and resolve properly?
- `Programmed` (or controller-equivalent condition): did the dataplane receive the configuration?
- Hostname and TLS: which DNS records/resolvers point to the Gateway address?
- Authorization: what identity/credentials must clients present?
- Readiness: do backends have ready endpoints and pass smoke checks for the right version?

No single status condition proves end-to-end business SLOs. Combine Gateway/controller status, DNS/TLS checks, and test requests from appropriate network vantages.

## 13. Ingress Is Another Option, Not a Synonym for DNS

If the organization uses a Kubernetes Ingress controller, an Ingress can define hosts and paths:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-api
  namespace: checkout-prod
spec:
  ingressClassName: internal
  tls:
    - hosts:
        - orders.prod.corp.example.com
      secretName: orders-api-tls
  rules:
    - host: orders.prod.corp.example.com
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 80
~~~

**Prerequisites:** matching IngressClass/controller, an existing/valid certificate Secret, DNS pointing to the controller entrypoint, and policy permitting exposure. `tls.secretName` only tells the controller where to read a certificate; **it does not create certificates** without an issuance controller.

Avoid generating both an HTTPRoute and an Ingress for the same hostname by default without clear ownership/routing rules. Two controllers managing the same route or exposing dual paths can cause conflicts, hostname hijacking, or security holes.

### When is a specialized gateway needed?

Public APIs often need rate limiting, authn/authz, token validation, request limits, WAF, DDoS protection, caching, or traffic splitting. Some controllers offer these via policies/extensions. The IDP should expose a supported `exposureProfile` rather than letting users paste arbitrary annotations to unlock privileged features.

## 14. TLS: Domains, Certificates, and Trust Chains

For HTTP APIs, HTTPS is the common contract. The platform must solve **certificate issuance/renewal, hostname matching, trust chains, rotation, and TLS termination points**.

### Mandatory decisions

| Decision | What must be explicit |
| --- | --- |
| Certificate ownership | Issued by platform, security team, or service owner? |
| Issuer | Which internal CA, public CA, or managed cert service is permitted? |
| Domain validation | Who controls the zone and supplies validation proof? |
| Termination | Does TLS terminate at gateway/LB or run end-to-end to backend? |
| Backend transport | Internal HTTP, HTTPS, mTLS, or another protocol? |
| Key management | How are private keys stored, rotated, scoped, and audited? |
| Renewal | Auto-renewal, pre-expiry alerts, challenge/DNS checks? |
| Revocation/incidents | If keys leak or owners change, how is replacement and containment handled? |

**Valid DNS resolution does not prove valid TLS.** Clients validate certificates against hostnames and their own trust stores. An expired cert, a missing Subject Alternative Name, or an untrusted CA chain fails connections even when gateways and backends are healthy.

### Do not confuse TLS with application authorization

HTTPS encrypts traffic and authenticates the server endpoint (under the appropriate trust model), yet it does not prove **the client is authorized to read orders**. APIs still need caller authentication and authorization at the appropriate layer. mTLS can prove workload/client certificate identity in supporting setups, yet policies must still map that identity to business permissions.

### Managing wildcard certificates

Wildcard certificates reduce issuance churn across subdomains, yet broad private-key reuse enlarges blast radius. If used, enforce strict issuer/secret boundaries and clear delegation limits; never copy wildcard private keys across team repos so teams can publish arbitrary endpoints.

## 15. Automating DNS and Certificates While Protecting Admin Authority

An IDP may integrate a **DNS controller** (e.g., ExternalDNS in Kubernetes ecosystems) and a **certificate controller** (e.g., cert-manager) or equivalent services. Capabilities and configuration vary by version and provider. Naming them represents an **architectural pattern**, not a claim that a single YAML template works identically on every cluster.

### Ideal automation flow

~~~mermaid
sequenceDiagram
    participant U as Developer / Portal
    participant A as IDP API
    participant P as Policy + Hostname Registry
    participant G as Gateway / Runtime Controller
    participant N as DNS Provider
    participant T as Certificate Issuer
    participant V as Verifier
    U->>A: Request internal HTTPS endpoint
    A->>P: Owner, zone, collision, exposure authorization
    P-->>A: Reserved host + approved profile
    A->>G: Route + TLS desired state
    G-->>A: Gateway address/status
    A->>N: Ensure DNS record with scoped identity
    A->>T: Request certificate per issuer policy
    N-->>V: DNS observed via appropriate resolver
    T-->>V: Certificate issued/attached
    V->>G: HTTPS request + backend contract test
    V-->>A: Verified or partial/blocking reason
    A-->>U: Status + actual endpoint URL
~~~

Depending on controllers, creating routes, certificates, and DNS records may proceed concurrently with interdependencies; ordering must follow **provider-specific prerequisites**. For instance, an ACME DNS challenge may need a temporary TXT record to prove domain control before certificate issuance completes. Never build a rigid orchestrator that deadlocks on these steps.

### Controller security principles

- DNS controllers hold permissions scoped only to assigned zones/records, never full domain admin credentials.
- Certificate controllers may use only approved issuers and secret namespaces.
- Never allow untrusted manifests to name arbitrary hosts that could trigger certificate issuance for another team's domain.
- Record all DNS records, certificates, owners, and resource IDs in operation/audit inventories.
- Enforce revocation, rotation, rate limits, and caps preventing runaway record creation.
- If DNS record creation fails, never report the endpoint READY merely because an HTTPRoute exists.

## 16. Authorization: DNS Is Not Proof of Access Rights

A secure design separates these decisions:

1. **Who may request a hostname?** Verified via SSO/workload owner and zone policy.
2. **Who may create gateway routes?** Governed by Kubernetes RBAC/controller policies or provider IAM.
3. **Who may open network connections?** Governed by VPN/VPC/firewalls/NetworkPolicy/security groups.
4. **Which clients does the gateway accept?** Governed by mTLS/OIDC/API keys/identity policy per use case.
5. **Which clients may read/write data?** Decided by application/service authorization.
6. **Who may swap endpoints or certificates?** Requires explicit resource update/approval permissions.

An internal workload using TLS on a private network still needs authorization for sensitive data APIs; conversely, a public endpoint may serve approved public data while still protecting write operations.

### Network boundary example with NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-from-gateway
  namespace: checkout-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/network-zone: internal-gateway
          podSelector:
            matchLabels:
              app.kubernetes.io/component: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

This illustrates **Kubernetes ingress isolation**; it will not enforce if the CNI/provider does not support NetworkPolicy or if labels mismatch. A single item containing both `namespaceSelector` and `podSelector` requires matching pods **inside matching namespaces**; splitting them into two items widens selection to OR. This rule does not restrict egress; add separate egress policies when required by contract.

### Negative testing is mandatory

Requests from **unauthorized clients** must be blocked; testing only authorized clients is insufficient. Test alternate paths bypassing the gateway, direct pod/LB IPs if reachable, mismatched HTTP Host headers, and other namespaces to catch bypasses.

## 17. Service Discovery for Workloads That Are Not HTTP APIs

Not every workload needs a hostname or HTTP endpoint. If the IDP puts a "Create URL" button on every template, workers and batch jobs end up exposed inappropriately.

### Background workers

`payment-events-worker` needs to locate a **queue/broker binding**, not necessarily an inbound HTTP endpoint. The runtime can issue `bindingRef=checkout-payment-events`, resolving to broker endpoint, protocol, identity, topic/queue, and retry semantics. The broker address may use DNS, while consumption rights are enforced by the broker/IAM.

### Scheduled jobs

`daily-reconciliation` needs **schedule IDs, triggers, run history, output locations**, and dependency bindings. If the job exposes no HTTP endpoint, the catalog should display next run, last successful period, and logs—never invent a fake URL to satisfy a required endpoint field.

### Stateful dependencies

Databases/caches/queues typically expose internal hostnames or managed connection endpoints; they require owners, credential references, encryption, and access policies. Never put plaintext passwords into the service catalog or template-generated YAML.

| Workload | Appropriate discovery fields | Readiness criteria |
| --- | --- | --- |
| HTTP API | HTTPS URL, auth profile, contract docs | DNS/TLS/route/ready backends verified |
| gRPC service | Authority, scheme/TLS, port, health/reflection policy | Protocol handshake, status, and identity valid |
| Queue worker | Queue binding, consumer group, broker service ref | Consumer authorized and connected to target broker |
| Scheduled job | Schedule ref, execution profile, run history link | Schedule programmed; each run tracked separately |
| Database dependency | Managed endpoint/connection binding, TLS policy | Connectivity and authentication verified |
| VM app | Private host/LB route, service port, health | VM/process/LB route and policies pass |

## 18. Discovery and Load Balancing with Ephemeral Instances

Instances/pods come and go during autoscaling, rolling updates, and node failures. Clients must not update IPs manually whenever a pod is replaced.

### Patterns

- **Server-side load balancing:** clients call a Service VIP/gateway/LB, and the dataplane picks available backends.
- **Client-side discovery/load balancing:** clients fetch endpoints from DNS/registry and select targets; clients must handle caching, health, and re-resolution properly.
- **Service mesh / proxy:** sidecars or ambient/dataplanes provide configured routing/identity; control planes push discovery updates to proxies.
- **Managed service endpoints:** providers publish stable hostnames abstracting underlying instances per contract.

### Scenarios to test

| Scenario | Risk | Verification |
| --- | --- | --- |
| Pod replaced and old IP disappears | Clients pin IPs or hold stale connections | Trigger rollout; inspect retries/re-resolution |
| All backends unready | Gateway 503s, request timeouts | Alerts and error behavior; never route to wrong pods |
| Slow gateway backend cache updates | Traffic hits terminating instances | Drain tests and endpoint propagation checks |
| Long client DNS caching | Continues hitting replaced LB | Test resolver/client behavior and coexistence |
| Long-lived HTTP/gRPC streams | Connections severed on scale-down | Graceful drain and reconnect contract |
| Multi-zone failure | DNS resolves yet targets vanish | Health-aware LB/failover per provider SLO |

A stable Service name only solves **logical addressing**; it does not prevent dropped connections or make retries safe automatically. Clients still need timeouts, retry/backoff, and business-appropriate idempotency.

## 19. Multi-Cluster, Multi-Region, and Cross-Platform Connectivity

As an IDP grows from one cluster to multiple clusters, or spans VMs and managed services, discovery gets harder. `orders-api.checkout-prod.svc.cluster.local` **does not automatically mean anything in another cluster**.

### Architectural questions

1. Do clients call services in the **same cluster**, **different cluster**, **different VPC**, or **different region**?
2. Must a stable name span regions, and are there one or multiple active endpoints?
3. Which private zone/forwarder handles DNS resolution?
4. Does routing optimize for latency, residency, availability, or explicit failover?
5. What are failover targets and consistency guarantees, and are stateful dependencies involved?
6. Are TLS identities/certificates trusted across every runtime?
7. How are service owners and incident routing unified in the catalog?

### Model with stable identity and regional endpoints

~~~text
Catalog identity: component:default/orders-api
Consumer contract: HTTPS /v1, identity + data classification

Internal region A: orders.region-a.corp.example.com
Internal region B: orders.region-b.corp.example.com
Global alias (if supported): orders.prod.corp.example.com

Routing policy:
  - Only approved regions per data residency
  - Health-aware steering when provider supports it
  - Never fail over across regions if data/compliance forbids it
  - Appropriate client timeouts/retries and idempotency
~~~

Never promise "automatic zero-data-loss failover" merely because DNS has health checks. With stateful data, multi-region involves replication, consistency, RPO/RTO, and application architecture. Verify data locality and permissions before opening cross-region routes.

### Multi-cluster discovery does not mandate a service mesh

Some organizations use private DNS and internal gateways; others use meshes or managed service discovery. The choice depends on scale, topology, trust models, and operational capacity. The IDP should **hide unnecessary details** while surfacing limits and support conditions.

## 20. Upgrades, Canaries, and Swapping Backends Without Changing Identity

A key benefit of stable hostnames is swapping backends/revisions while consumers keep calling the same URL. Transitions still must be governed across routing, TLS, policies, and API contracts.

### Layered rollout

1. Build new image and verify consumer contracts.
2. Deploy new version alongside the old one; wait for readiness and valid permissions.
3. Where gateway/controller supports it, shift a fraction of traffic via approved weights/headers/routes.
4. Compare error rates, latency, traffic saturation, and business metrics.
5. Ramp traffic within guardrails; keep fast route rollback ready if incidents occur.
6. After old connections drain, retire old backends per ownership.
7. Update catalog observed revisions and release notes.

**You do not need to change DNS** simply to update an image or shift traffic splits on the same gateway. DNS changes carry cache delays and make poor precision canary switches.

### When a domain or hostname must change

For example, moving from `api.old.example.com` to `orders.api.example.com`: publish a support window, dual-home routes/certificates, redirect if protocol allows, schedule client migrations, and measure traffic remaining on the old name. HTTP redirects do not automatically help every gRPC client, webhook signer, or cert-pinning app; run compatibility tests.

### API versions do not have to live in DNS

APIs can version via `/v1` paths, headers/content negotiation, or subdomains per contract. Pick one strategy aligned with caching, auth, client SDKs, and lifecycles. Never mint a new DNS name per deploy revision when consumers expect stable endpoints, unless explicitly implementing ephemeral preview environments.

## 21. Endpoint Lifecycle: From Request to Decommission

Endpoints are resources with lifecycles, owners, and side effects. In particular, **public/private hostnames are long-lived assets** and must not be deleted recklessly when a project-creation workflow hits an error.

### Reference state machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> AUTHORIZED
    REQUESTED --> BLOCKED
    AUTHORIZED --> RESERVED
    RESERVED --> CONFIGURING
    CONFIGURING --> VERIFYING
    VERIFYING --> READY
    VERIFYING --> PARTIAL_FAILURE
    PARTIAL_FAILURE --> CONFIGURING: Reconcile/retry
    READY --> UPDATING
    UPDATING --> VERIFYING
    READY --> DECOMMISSION_REQUESTED
    DECOMMISSION_REQUESTED --> DRAINING
    DRAINING --> REMOVING
    REMOVING --> RETIRED
    BLOCKED --> [*]
    RETIRED --> [*]
~~~

A `READY` endpoint can continue serving while a new config is `UPDATING`; never report an endpoint as gone merely because an update is pending. Real state models must separate active revisions from pending revisions.

### Cancellation differs from decommission

If a developer cancels project creation before handoff, the IDP can release the hostname reservation and temporary resources **after proving no consumers or other teams adopted them**. Once an endpoint serves production, deletion must go through decommissioning with owners, consumer notices, cutover, certificate/DNS cleanup, and audit trails.

**Deleting a Kubernetes Service while leaving a public DNS alias pointing to a released LoadBalancer or external service creates dangling DNS risks.** Perform dependency-aware inventory and cleanup rather than deleting only the top-layer object.

## 22. Self-Service Endpoint Creation: Intent Schema and Policy

Instead of letting developers paste arbitrary resource YAML, the IDP can provide a declarative **desired endpoint contract**.

~~~yaml
# Illustrative internal schema; not a built-in CRD or Backstage API
apiVersion: idp.example/v1
kind: ServiceEndpointIntent
metadata:
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  environment: production
  workloadRef: runtime:checkout-prod/orders-api
  exposure:
    profileRef: org-private-http@2.1.0
    hostnameRequest: orders.prod.corp.example.com
    protocol: HTTPS
    port: 443
    route:
      pathPrefix: /v1
  backend:
    servicePort: 80
    readinessRequired: true
  security:
    tlsProfileRef: platform-managed-internal-ca
    authenticationProfileRef: internal-workload-identity
  observability:
    profileRef: standard-http-gateway
~~~

This illustrates **intent**, not a one-size-fits-all definition. User-supplied `ownerRef`, `hostnameRequest`, and `authenticationProfileRef` carry no inherent authority; the backend must resolve and authorize every reference.

### Fields callers should never supply arbitrarily

- DNS provider credentials and raw zone admin roles.
- TLS private keys or certificate authority admin secrets.
- Privileged gateway classes/listeners outside approved profiles.
- Caller-picked public IP/load balancer resource IDs outside ownership.
- Wildcard hostnames or hosts belonging to other services.
- Bypasses for authentication, rate limiting, security logs, or data policies.
- Unreviewed arbitrary gateway annotations/snippets/shell actions.

Special requests—such as partner domains or custom mTLS—can follow an **approval path** or dedicated capability with explicit owners and support terms.

## 23. API Workflow: Validate, Reserve, Provision, Verify, Publish

An effective self-service API returns clear status updates instead of blocking an HTTP request until every provider finishes.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant A as IDP API
    participant I as Identity/Policy
    participant H as Hostname Registry
    participant P as Provisioner
    participant R as DNS/Gateway/TLS Providers
    participant V as Endpoint Verifier
    participant C as Service Catalog
    D->>A: Request endpoint + idempotency key
    A->>I: Verify caller, owner, zone, exposure
    I-->>A: Decision + policy version
    A->>H: Reserve FQDN atomically
    H-->>A: Reservation + ownership token
    A->>P: Create operation plan
    P->>R: Ensure route, DNS, certificate
    R-->>P: Resource IDs + desired/observed status
    P->>V: Verify DNS, TLS, route, authorization
    V-->>P: Evidence PASS/FAIL
    P->>C: Publish verified endpoint metadata
    P-->>A: Final/partial operation status
    A-->>D: Endpoint URL + evidence or remediation
~~~

### Required backend contract behaviors

| Condition | Behavior |
| --- | --- |
| Caller unauthorized for hostname | Deny before side effects |
| Hostname owned by another service | Conflict; do not overwrite |
| Provider creates LB but DNS API times out | Keep resource ID, reconcile, do not create a second LB |
| Certificate not ready yet | Stay in verifying state; do not declare HTTPS READY |
| Backend unready | Do not mark route verified; return explicit reason code |
| Duplicate retry | Return same operation/result by idempotency key |
| Reused idempotency key with different payload | Conflict |
| Canceled during provisioning | Halt new steps; evaluate pre-handoff resources |
| Endpoint already used by consumers | Decommission instead of unconditional cleanup |

### Useful preview

Before Apply, display FQDN, zone/visibility, owner, gateway profile, TLS issuer, expected target, auth policy, rate limits, resources to be created, and cost impact. Previews must distinguish **estimated values** from provider-allocated facts.

## 24. Output Contract and Service Catalog Integration

The service catalog is where teams look up services and owners, so endpoints must appear here reflecting real state. Never synthesize fake URLs from service names and advertise them as callable.

### Sample output

~~~json
{
  "operationId": "op-endpoint-8127",
  "serviceRef": "component:default/orders-api",
  "environment": "production",
  "endpoint": {
    "url": "https://orders.prod.corp.example.com/v1",
    "hostname": "orders.prod.corp.example.com",
    "exposure": "org-private",
    "protocol": "HTTPS",
    "authenticationProfile": "internal-workload-identity"
  },
  "runtime": {
    "gatewayRef": "gateway:platform-gateways/internal-gateway",
    "backendRef": "service:checkout-prod/orders-api",
    "observedRevision": "runtime-rev-142"
  },
  "verification": {
    "dns": "PASS",
    "tls": "PASS",
    "route": "PASS",
    "authorizedConsumerTest": "PASS",
    "unauthorizedConsumerTest": "PASS"
  },
  "status": "READY"
}
~~~

This is **illustrative JSON, not live data**; every `PASS` may be recorded only after verification evidence exists. A real system should attach timestamps, profile/policy versions, resolver/network vantages, and test evidence references, while never storing credentials or tokens in outputs.

### Catalog fields to include

- **Service identity and owner**; API/consumer contract docs.
- Endpoints **by environment**, protocol, exposure type, and status.
- Auth requirements and authorized locations for obtaining credentials/bindings, **with zero secrets**.
- Gateway/DNS provider resource IDs or links visible only to authorized viewers.
- Source/desired/observed revisions and last verification timestamp.
- Logs/metrics/traces, SLOs, incident runbooks, and support channels.
- Lifecycle state: planned, ready, deprecated, retiring, unavailable.

One service may own multiple endpoints; the catalog must avoid a single environment-less `url` field that tempts developers into calling production from dev.

## 25. Common Failures and Layered Troubleshooting

Do not start by deleting or restarting workloads every time a client cannot reach a hostname. Walk systematically from client to backend.

| Symptom | Suspected layer | Appropriate checks |
| --- | --- | --- |
| `NXDOMAIN` | Zone/delegation/name/negative cache | Resolver from target network, record owner, authoritative zone |
| Resolves to stale target | TTL/cache or unreconciled record | Compare authoritative vs. recursive resolvers, connection pools |
| Connection timeout | Network, firewall, LB address, route | Reachability from source, security groups, egress |
| TLS hostname mismatch | Certificate/SNI/route host | SANs, SNI, gateway listeners, and certificate profile |
| TLS expired/untrusted | Issuer/renewal/trust | Certificate chain, trust store, automation events |
| HTTP 404 at gateway | Host/path route mismatch | Host header, path match, route status |
| HTTP 401/403 | Authentication/authorization | Identity, token audience, policies, backend auth |
| HTTP 502/503 | Gateway/backends/unready | Upstream addresses, ready endpoints, app logs |
| HTTP 504/timeout | Upstream latency, deadlines, network | Traces, gateway timeouts, dependency saturation |
| DNS works yet clients in another VPC fail | Private routing or zone association | Resolvers/route tables/peering/IAM |
| Fails only during rolling updates | Drain, endpoint propagation, connection reuse | Readiness timing, in-flight requests, LB health |
| Domain points wrongly post-decommission | Dangling record/certificate/alias | DNS inventory, ownership, target lifecycle |

5xx errors can originate in multiple layers; inspect correlation IDs, gateway logs, upstream metrics, and provider state rather than guessing root cause from status codes alone.

### Testing DNS from the right vantage point

Example commands **intended only for environments the operator is authorized to inspect**:

~~~bash
# Query the default resolver on the current machine.
nslookup orders.prod.corp.example.com

# On systems with dig: inspect returned records and TTLs.
dig orders.prod.corp.example.com A
dig orders.prod.corp.example.com AAAA
dig orders.prod.corp.example.com CNAME

# Verify HTTPS along the intended access path and hostname.
curl -v --connect-timeout 5 https://orders.prod.corp.example.com/v1/health
~~~

If the hostname belongs to a private zone, run these from the right pod/VPC/VPN. `curl` against an authenticated endpoint may legitimately return 401; that proves routing/TLS layers worked without confirming business success.

**Never use `-k`/`--insecure` as a "fix" for TLS in production.** It disables client certificate verification and hides critical trust failures.

## 26. Pre-Publish Testing for Golden Paths

A template generating Service/HTTPRoute and DNS config needs **multi-layer tests**. Parsing YAML and checking for a `host` field is nowhere near enough.

### Test matrix

| Check | What to prove |
| --- | --- |
| Naming schema | Valid hostname, clear environment, right zone |
| Collision/ownership | Never grants a host owned by another service |
| Authorization | Callers/other teams cannot hijack hostnames |
| Supported exposure | Workers receive no public ingress when profile forbids it |
| Service selector | Backend matches labels, ports, and namespace |
| Gateway route | Host/path matches listener and backend |
| TLS | Cert matches hostname, trusted issuer, renewal monitored |
| DNS | Record resolves from resolvers in target scopes |
| Negative access | Unauthorized clients blocked even if they know the FQDN |
| Egress | Authorized consumers have valid routes/identities |
| Health | Only ready backends receive traffic per provider semantics |
| Rollouts | No out-of-contract dropped traffic as instances churn |
| DNS cutover | Cache/TTL and coexistence managed |
| Cross-region policy | Data never accidentally routed to disallowed regions |
| Partial failure | DNS/TLS/gateway errors create no duplicates and never report READY |
| Decommission | No dangling DNS/aliases or lingering certificate exposure |

### BDD: self-provisioning an internal endpoint

~~~text
Given: orders-api belongs to team-checkout with a backend in checkout-prod
And:   requester is permitted to use the org-private-http profile
And:   hostname orders.prod.corp.example.com is unclaimed
When:  developer requests an HTTPS endpoint
Then:  the hostname is reserved under the right zone and owner
And:   route/gateway/TLS resources are created within permitted scope
And:   internal resolvers resolve DNS to the target
And:   requests with valid identity reach the backend
And:   unauthorized sources are blocked
And:   the catalog publishes READY only after all required checks PASS
~~~

### BDD: preventing hostname hijacking

~~~text
Given: orders.prod.corp.example.com currently belongs to component:default/orders-api
And:   the service is owned by team-checkout
When:  an unauthorized developer from another team requests that hostname
Then:  the API rejects before modifying DNS or Gateway
And:   original hostname ownership and target remain unchanged
And:   audit records the rule ID and denied operation
~~~

### BDD: swapping backends with active connections

~~~text
Given: orders-api revision R1 is serving requests
And:   HTTP/gRPC clients use the stable hostname
When:  the platform rolls out revision R2
Then:  the DNS hostname maintains its published contract
And:   traffic flows only to ready backends per routing policy
And:   in-flight/long-lived connections honor the drain deadline
And:   SLI degradation triggers clear rollback/roll-forward paths
~~~

Run end-to-end tests in scoped sandboxes/tenants with test zones, test issuers, and non-production credentials. Never try hijacking a live production hostname just to verify policy blocking.

## 27. Practical Walkthrough: Exposing `orders-api` in an IDP

**Context:** Checkout already runs the `orders-api` HTTP API, `payment-events-worker`, and `daily-reconciliation`. The platform provides a self-service portal, catalog, and runtime profiles. Internal consumers need to call the API over HTTPS without tracking pod IPs.

### Step 1 — Register identity and owner

The catalog confirms `component:default/orders-api` belongs to `group:default/team-checkout`. The runtime runs backend `service:checkout-prod/orders-api` mapping port 80 to container port 8080. Ownership is never inferred from DNS strings.

### Step 2 — Select exposure matching requirements

Developer selects `org-private-http@2.1.0`. The API checks team membership, confirms exposure matches data classification, verifies the profile supports production, and checks that `prod.corp.example.com` is a managed zone.

### Step 3 — Reserve hostname and build plan

The platform checks `orders.prod.corp.example.com` is unclaimed, creates an atomic reservation, and previews: private DNS record, internal gateway route, internal cert, authentication profile, network rules, and expected resources. No DNS admin rights are needed by the developer.

### Step 4 — Configure route and certificate

The provisioner creates the route via Gateway/Ingress or managed runtime. TLS certificate issuance runs against an approved issuer with access-controlled keys/secrets. The gateway binds hostname/path to the verified backend without letting developers target arbitrary backends.

### Step 5 — Sync DNS

The DNS controller creates a record pointing to the actual gateway/LB address. The backend saves the provider record ID and target, then verifies resolution across relevant internal resolvers. If public Internet resolvers cannot see a private name, that is **expected behavior**.

### Step 6 — End-to-end verification

The verifier performs DNS lookup, TLS handshake/hostname validation, authorized caller request, negative unauthorized caller check, backend smoke test, and metric observation. It refuses to mark READY while the certificate remains pending.

### Step 7 — Publish endpoint to catalog

The catalog displays `https://orders.prod.corp.example.com/v1` under production, alongside protocol, owner, auth requirements, docs links, dashboards, and observed revision. The worker keeps its queue binding and the job keeps its schedule/run history—neither receives an unnecessary public hostname.

### Step 8 — Operations and decommission

If the API moves clusters, the hostname stays stable while routes and backend targets update under verification. When the service retires, the owner starts decommissioning, notifies consumers, drains traffic, cleans up DNS/certs/routes, and checks for dangling references. Never delete underlying infrastructure first while leaving a public alias intact.

## 28. Operational and Developer Experience Metrics

The platform team should measure **real self-service usability and connection reliability**, not simply count DNS records created.

| Metric | How to measure | Product question |
| --- | --- | --- |
| Time to first verified endpoint | Valid request until DNS/TLS/route checks PASS | Can developers call APIs quickly? |
| Endpoint provisioning success rate | READY/requests by profile/provider | Is the golden path reliable? |
| DNS propagation/verification delay | By zone, resolver vantage, and operation | Where are the bottlenecks? |
| TLS issuance/renewal failures | By issuer/profile, near expiry | Is cert automation trustworthy? |
| Gateway route rejection rate | Host/path/parentRef/policy errors | Are schemas or controllers breaking? |
| Authentication denials by reason | Denials per rule, exposure | Do users understand how to get access? |
| Backend 5xx/latency at gateway | By service/profile and SLO | Misrouted or overloaded? |
| DNS target drift | Desired record differs from provider observed | Are reconcilers healthy? |
| Dangling DNS age/count | Records lacking valid endpoint/owner | Takeover risk / incomplete cleanup? |
| Cross-network verification coverage | Number of scopes/VPCs tested | Are private DNS views missed? |
| Endpoint change incident rate | Failures after cutovers/route rollouts | Does migration policy need work? |
| Support requests per endpoint | Tickets / successful endpoints | Can developers self-diagnose? |

Use cardinality-bounded metric labels like profile ID, environment, provider, and reason code. **Never put arbitrary full hostnames, user emails, request IDs, tokens, or business payloads into high-cardinality metric labels** or leak sensitive data; keep details in access-controlled audit/log stores with proper retention.

### Developer feedback

Clear error messages say: "Domain has no record in private zone," "Certificate awaiting DNS challenge verification," "Gateway route not accepted by listener," "Caller lacks permission for endpoint," or "Backend not ready." A generic "Service unavailable" forces developers to escalate every minor issue to platform engineers.

## 29. Common Anti-Patterns

| Anti-pattern | Why it is dangerous | Alternative design |
| --- | --- | --- |
| Treating catalog URLs as proof of live endpoints | Metadata can be stale or self-reported | Provider readback + `verifiedAt` |
| Hardcoding pod IPs in apps | IPs change during rollouts/scaling | Service identity and discovery |
| Letting developers edit any DNS zone | Hijacking and cross-team collisions | Scoped zone/hostname authorization |
| Creating public LBs just for HTTP ports | Data exposure and wider attack surface | Private/no ingress by default |
| "DNS works so the API is safe" | DNS does not authenticate callers | Identity, network policy, authz |
| Creating Ingress without checking TLS/DNS | Route remains unusable | End-to-end verification |
| Apex CNAME ignoring DNS standards | Violates standard DNS rules | A/AAAA or provider-supported ALIAS/ANAME |
| Low TTL means instant cutover | Client caches and open connections linger | Coexistence and controlled gateway routing |
| TLS eliminates the need for API auth | TLS does not grant business rights | Appropriate authn/authz |
| Sharing one hostname for dev and prod | Wrong-environment calls and mixed data | Naming/environment contract |
| Copying wildcard certs into every repo | Wide-blast-radius key leaks | Central certificate management |
| Confusing gateway 404 with backend 404 | Investigating the wrong component | Correlation, route/upstream logs |
| Reusing `cluster.local` across clusters | No global namespace discovery | Explicit cross-cluster routing |
| Forcing HTTP endpoints onto workers/crons | Needless ingress exposure | Queue/schedule discovery contracts |
| Deleting Service while leaving CNAME | Dangling DNS and takeover risk | Dependency-aware decommissioning |
| Reporting READY on DNS API 200 | Skips TLS/route/consumer checks | Observed state + smoke/access tests |

## 30. Checklist for Deploying Safe, Self-Service Access Endpoints

### Naming and authorization

- [ ] Conventions cover workloads, namespaces, environments, FQDNs, and stable service identities.
- [ ] Zones classified public/private with managed owners and DNS providers.
- [ ] Hostname requests enforce atomic reservations and ownership/collision checks.
- [ ] Caller/owner authorization never relies solely on names or client input.
- [ ] Records, gateway targets, and certificates track provider IDs/ownership evidence.

### Discovery, routing, and security

- [ ] Service catalog discovery separated from runtime DNS and endpoint routing.
- [ ] Workloads without inbound traffic receive no public URLs.
- [ ] Service/backend selectors, ports, ready endpoints, and network scopes verified.
- [ ] Gateway/Ingress routes verified for listener, hostname, path, backend, and controller status.
- [ ] DNS records verified from appropriate private/public resolvers with TTL/caching plans.
- [ ] TLS certs checked for hostname, issuer/trust, renewal, and secret access.
- [ ] Authn/authz, rate limits, network policies, and negative access tests match exposure.
- [ ] Multi-region/multi-cluster used only after verifying topology and data policies.

### Lifecycle and operations

- [ ] Self-service API supports validate, plan, idempotency, operation status, provider readback.
- [ ] Catalog displays endpoints per environment, owner, auth contract, and observed revision.
- [ ] Provisioning errors return distinct reason codes for DNS, certificates, gateways, or backends.
- [ ] Canaries/rollouts do not rely on DNS TTL for instant traffic steering.
- [ ] Decommissioning verifies consumers, routes, certificates, and dangling DNS per ownership.
- [ ] Tests cover both authorized and unauthorized sources, timeouts/partial failures, and stale caches.
- [ ] Track provisioning latency, TLS renewals, DNS drift, gateway errors, and DX feedback.
- [ ] Runbooks and escalation paths defined across DNS/network/platform/application teams.

### Self-study questions

1. Why is a `Running` service not yet ready for the portal to declare its endpoint `READY`?
2. How does the `orders-api` catalog entity differ from an internal Kubernetes Service FQDN?
3. Why does a correct DNS `A` record not prove HTTPS connectivity and authentication are working?
4. When `orders.prod.corp.example.com` exists only in a private zone, is seeing `NXDOMAIN` from a public resolver necessarily an error?
5. If an HTTPRoute is not accepted by a Gateway, which conditions and permissions should you check?
6. When swapping gateway targets, why does a low TTL not guarantee every client switches immediately?
7. Should a queue worker receive a public hostname solely so a scraper can pull metrics?
8. During API decommissioning, what happens if a CNAME remains pointed at a released target?
9. If a public API has valid TLS yet an unauthorized caller tries reading a resource, which layer must block it?
10. Why is multi-region DNS failover insufficient to prove business RPO/RTO?

**Conclusion:** setting up service discovery, domains, and access endpoints means designing the **connectivity contract** of the runtime platform, not merely creating DNS records. An Internal Developer Platform must maintain stable identity/ownership in the service catalog, deliver runtime discovery and routing, issue hostnames/TLS with least privilege, verify reachability from the right networks, and manage the full lifecycle through decommissioning. Packaged into project templates, self-service APIs, policies, and observability, this enables developers to connect services via golden paths without operating DNS/Gateways manually or compromising shared environments.
