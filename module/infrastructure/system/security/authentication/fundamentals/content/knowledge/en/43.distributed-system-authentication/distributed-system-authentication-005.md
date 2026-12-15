# Service Discovery: Securely Locating Services in Distributed Systems

> **Chapter:** Authentication in Distributed Systems  
> **Scope:** Module **SECURITY_AUTHENTICATION_FUNDAMENTALS** explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on service discovery: how one service finds another service's endpoint in dynamic environments, how to keep service identity stable when addresses change, and how to prevent discovery from becoming an avenue for spoofing, redirection, or bypassing trust boundaries.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain service discovery and distinguish logical service identity from network endpoints.
2. Describe discovery models via DNS, registries, orchestrators, and service meshes.
3. Identify the control plane, data plane, registry, resolver, workload, and relying service within a trust model.
4. Design service-to-service authentication independent of the IP/hostname returned by discovery.
5. Properly use TLS/mTLS, certificate identities, workload identities, and token audiences.
6. Secure service registration, updates, health checks, caching, and deregistration.
7. Recognize DNS spoofing, poisoning, rebinding, registry tampering, endpoint substitution, and SSRF.
8. Design authorization after service authentication, including tenant, scope, action, and resource.
9. Implement client/service discovery in Java/Spring and build a test matrix.

## 2. What is Service Discovery?

**Service discovery** is the mechanism that helps a component find the network address and connection details of another service in a distributed system.

In modern environments, instances may be created, replaced, scaled, moved, or terminated continuously. Clients should not have to know individual instance IPs in advance. Instead, clients use a logical name such as:

- `identity-service`
- `payment-api`
- `inventory-service`
- `orders.internal`
- `spiffe://example.org/prod/ns/payments/sa/payment-api`

A discovery resolver maps a logical name or service identifier to connectable endpoints, such as hostname, IP, port, protocol, zone, and metadata.

Key point: discovery answers **where to connect**. It does not itself prove **who is answering**, nor does it decide **what that party is allowed to do**.

For example, the `orders` service discovers an endpoint with IP `10.20.4.18` for `payment-api`. That address is merely routing information. Before sending sensitive data, `orders` must still verify that the endpoint holds the `payment-api` identity within the expected trust domain, has a valid certificate, and that the request is authorized for the specific operation.

## 3. Three Concepts to Keep Separate

| Concept | Question | Example |
|---|---|---|
| **Service discovery** | Which endpoint can currently accept connections? | `payment-api` -> `10.20.4.18:8443` |
| **Service authentication** | Is the connected peer truly `payment-api`? | Valid mTLS certificate/SPIFFE ID |
| **Service authorization** | Which actions is `payment-api` or the caller permitted to perform? | `orders-service` may call `payment:authorize` for the identified tenant |

Identity must never be inferred from IP addresses, hostnames, DNS records, or an endpoint's presence in a registry. Permissions must never be inferred from a successful TLS handshake. Each layer has its own purpose and policy.

~~~mermaid
flowchart TD
    A["Logical service name / identity"] --> B["Service discovery"]
    B --> C["Candidate endpoint: address + port"]
    C --> D["Secure channel: TLS / mTLS"]
    D --> E{"Peer identity valid?"}
    E -->|"No"| X["Reject connection"]
    E -->|"Yes"| F["Build authenticated workload principal"]
    F --> G["Authorization: action + resource + tenant + scope"]
    G --> H{"Policy allows?"}
    H -->|"No"| Y["Deny request"]
    H -->|"Yes"| I["Process request"]
~~~

## 4. Logical Service Identity and Endpoints

A service may have many instances and endpoints that change over time. Logical identity must be more stable than network addresses.

Example:

~~~text
Logical identity:
  service = payment-api
  trust_domain = corp.example
  environment = production

Discovered endpoints:
  10.20.4.18:8443
  10.20.5.21:8443
  payment-7f8c.internal:8443
~~~

Endpoints may change after deployments or autoscaling, yet the workload identity a client accepts must continue adhering to policy. Clients should not alter the expected identity simply because DNS returns a new IP.

A strong identity typically has an explicit namespace and authority:

- Trust domain or issuer.
- Environment/cluster.
- Namespace/team.
- Service account or workload name.
- Purpose or audience when differentiation is needed.

Generic service names such as `api` or `worker` can collide across dev, staging, and production. Namespaces prevent confusion and reduce the risk of a service in a lower environment impersonating a production service.

## 5. Service Discovery Models

### 5.1. DNS-Based Discovery

Clients query DNS names to retrieve A/AAAA, SRV, or appropriate records. DNS is simple, ubiquitous, and integrates with load balancers, container platforms, and service catalogs.

Advantages:

- Built on standard infrastructure.
- Compatible with many runtimes and clients.
- Caching and TTLs reduce resolver load.
- Supports logical names instead of fixed IPs.

Limitations:

- DNS answers routing, not service identity verification.
- Caches may retain stale endpoints after instances are replaced.
- A compromised resolver or DNS zone can redirect clients to fake endpoints.
- Search suffixes and hostname normalization can cause name confusion.
- DNSSEC protects authenticity/integrity of DNS data within the chain of trust, but does not replace mTLS or application-layer authorization.

### 5.2. Service Registry

Service instances register with a registry; clients or load balancers query the instance list.

Information may include:

- Service name and instance ID.
- Endpoint, port, and protocol.
- Zone/region/cluster.
- Health/readiness status.
- Version or deployment metadata.
- Workload identity reference.
- Lease/heartbeat timestamps.

The registry is a sensitive control plane component. If an attacker can register fake instances, alter endpoints, or modify metadata, clients can be routed to malicious services.

### 5.3. Orchestrator-Based Discovery

Container orchestrators can provide service names, virtual IPs, internal DNS, or endpoint slices. The platform manages instance lifecycles and updates endpoints when pods/containers change.

Do not assume every workload in the same cluster is trustworthy by default. Namespaces, service accounts, network policies, admission policies, and workload identities still must be configured.

### 5.4. Service Mesh

A service mesh can provide a control plane to distribute identities/certificates and data plane proxies to enforce mTLS, routing, retries, and telemetry.

A mesh helps standardize certain controls, but does not automatically guarantee correct application authorization. If mesh policies only verify source/destination services while omitting tenants, user delegation, or business actions, services can still access overly broad data.

### Quick Comparison

| Model | Endpoint Source | Components to Protect |
|---|---|---|
| DNS | DNS records/resolver | DNS zones, resolvers, caches, trust anchors |
| Registry | Service catalog | Registration API, registry database, ACLs, leases |
| Orchestrator | Cluster control plane | API server, service accounts, namespaces, endpoint controllers |
| Service mesh | Mesh control plane/data plane | CA, workload identity, proxy config, policy distribution |

A system may combine multiple models — for instance, DNS directs to a gateway, the gateway uses a registry to pick instances, and mesh proxies authenticate peers via mTLS.

## 6. Trust Model: Control Plane and Data Plane

The **control plane** manages desired state and metadata: service registration, endpoints, identity issuance, certificate distribution, routes, and policies.

The **data plane** handles live connections and requests: DNS resolution, load balancing, TLS handshakes, token validation, and API calls.

~~~mermaid
flowchart LR
    subgraph CP["Control plane"]
        REG["Service registry"]
        ID["Workload identity / CA"]
        POL["Routing and authorization policy"]
    end
    subgraph DP["Data plane"]
        C["Caller workload"]
        R["Resolver / load balancer"]
        P["Peer workload"]
        M["mTLS / sidecar proxy"]
    end
    REG --> R
    ID --> M
    POL --> M
    C --> R
    R --> M
    M <--> P
~~~

Principles:

1. Only authenticated workloads or controllers may register/update service records.
2. Registry write permissions must be segregated by namespace/service ownership.
3. The CA issues identities only to verified workloads.
4. The data plane verifies peer identity even when endpoints come from a trusted registry.
5. Policies are distributed with integrity, versioning, and rollback controls.
6. Control plane compromise is treated as a critical incident because it can impact many workloads.

Do not use cluster or registry administrative privileges as runtime credentials for arbitrary applications.

## 7. Secure Registration and Deregistration

A registration flow should check:

- Does the requesting workload hold a valid identity?
- Is the workload authorized to register that service name/namespace?
- Does the endpoint belong to an allowed network/cluster/zone?
- Are the port and protocol within the allowed profile?
- Could metadata be abused to escalate privileges or alter trust domains?
- Does registration include lease/expiry and heartbeats?
- When the workload terminates, is the record deregistered or automatically expired?

Never allow a requester to register the service identity of another workload. For example, the `inventory` service must not be able to register endpoints under `payment-api`.

### Leases and Heartbeats

A registry can use time-limited leases. Instances must renew periodically; if heartbeats expire, the endpoint is removed from discovery lists.

Leases do not replace health checks. A process may still send heartbeats while the application is not ready to handle requests. Distinguish:

- Liveness: the process is alive.
- Readiness: the instance can receive traffic.
- Health: required dependencies and functions are in an acceptable state.

Never allow unauthenticated health checks to become administrative APIs capable of mutating state.

## 8. Service Identity with TLS and mTLS

TLS provides an encrypted channel and verifies server identity via certificate validation. In mTLS, both client and server present certificates and prove possession of their private keys.

For service-to-service communication:

- The client verifies the certificate chain up to a configured trust anchor.
- The client checks the expected SAN/identity, not merely that the certificate is signed by a CA.
- The server verifies the client certificate and maps it to a workload principal.
- Both sides check validity, key usage/EKU, and policy.
- Private keys are protected in appropriate keystores/HSMs/secret providers.
- Certificates are rotated before expiry and revoked upon compromise.

### Hostname Verification and Workload Identity

TLS hostname verification typically checks whether the host the client connects to matches a certificate SAN. With workload identities, systems may need to check a URI SAN or identity identifier per profile rather than solely a hostname.

Example:

~~~text
Expected peer identity:
  spiffe://corp.example/prod/ns/payments/sa/payment-api

Discovered endpoint:
  10.20.4.18:8443

Connection acceptance:
  trusted certificate chain
  AND expected workload identity matches SAN
  AND certificate is currently valid
  AND key usage permits client/server authentication
~~~

An IP address or DNS record only locates an endpoint. Identity is verified via certificates and trust policy.

## 9. Workload Identity and SPIFFE/SPIRE

A workload identity framework can issue identities to services/processes without hard-coding long-lived secrets in applications.

SPIFFE defines workload identities as SPIFFE IDs, typically represented as URIs. SPIRE can attest workloads based on node/runtime attributes and issue SVIDs, such as X.509-SVIDs or JWT-SVIDs.

Identity examples:

~~~text
spiffe://corp.example/prod/ns/orders/sa/orders-api
spiffe://corp.example/prod/ns/payments/sa/payment-api
~~~

An X.509-SVID can be used for mTLS; verifiers check the trust bundle and SPIFFE ID against policy. A JWT-SVID is a token carrying workload identity, requiring issuer, audience, expiry, and signature checks per profile.

Benefits:

- Identity is bound to the workload rather than an IP.
- Credentials have bounded lifetimes.
- Rotation can be automated.
- Trust domains and namespaces support environment isolation.
- Permissions can be granted per specific workload identity.

Limitations:

- Node/runtime attestation must be trustworthy.
- A compromised workload can use its credential while it remains valid.
- Trust bundle and CA distribution are critical components.
- A valid SPIFFE ID does not automatically grant business permissions on arbitrary resources.

## 10. DNS Security and Endpoint Substitution

If clients trust endpoint discovery without verifying peer identity, attackers may try to alter lookup answers or register fake endpoints.

Risks:

- DNS spoofing or cache poisoning.
- DNS zone/registrar compromise.
- Misconfigured or attacker-controlled resolvers.
- Search suffixes causing short names to resolve to unintended domains.
- DNS rebinding pointing a hostname to different addresses over time.
- Stale endpoint records remaining cached after an instance is retired.
- Service registry written by unauthorized workloads.

Controls:

- Use managed DNS resolvers/zones with restricted write permissions.
- Use explicit FQDNs/namespaces instead of ambiguous short names.
- Configure TTLs and caches aligned with instance lifecycles.
- Verify peer certificate identity after connecting.
- Never disable hostname verification when using TLS.
- Never let discovery metadata override trust anchors or expected identities.
- Monitor anomalous changes to records, owners, and endpoints.
- Use DNSSEC where appropriate, while maintaining TLS/mTLS identity validation.

### DNS Rebinding and SSRF

Service discovery can be abused when an API accepts a user-supplied hostname/URL, resolves it, and connects to it. An attacker can point a hostname to an internal IP or change the resolution answer between check time and connection time.

Mitigations:

- Do not let users arbitrarily specify upstream service URLs unless necessary.
- Use an allowlist of logical service IDs instead of free-form URLs.
- Block loopback, link-local, private metadata, and disallowed internal addresses via egress policy.
- Inspect every address after resolution and after redirects.
- Pin expected service identity at the TLS layer.
- Restrict redirects, schemes, ports, and protocols.
- Enforce checks in network egress policies as defense in depth.

Resolving once and checking the IP is insufficient if the HTTP client resolves again on connect or the hostname changes between steps. Controls must bind to the actual endpoint connected and the peer identity.

## 11. Registry Poisoning and Service Impersonation

Registry poisoning occurs when an attacker adds or modifies service records so callers select attacker-controlled endpoints.

Avenues:

- Leaked registry credentials.
- Workloads permitted to register arbitrary service names.
- Registration APIs lacking namespace-based authorization.
- Metadata or health status modifiable by untrusted callers.
- Overly privileged controllers/agents.
- Compromised node bootstrap secrets.

Controls:

- Authenticate workloads prior to registration.
- Authorize registration rights by service identity and namespace.
- Use owner-bound registration and leases.
- Audit record creation/updates/deletions.
- Separate read/write/admin privileges.
- Never allow registry metadata to dictate certificate identity or trust anchors.
- Alert when endpoints/service owners change outside deployment workflows.

Even if a registry is poisoned, mTLS peer identity validation can block fake endpoints if the attacker lacks valid credentials for the target service. This is why discovery and authentication must remain independent.

## 12. Service Discovery and OAuth Token Audience

A service client may obtain an access token before calling a target service. The token must be issued for the exact resource/audience per the authorization server contract.

Avoid:

- Using a single shared token audience across all microservices when services require separate trust boundaries.
- Accepting a token merely because its signature is valid without checking issuer/audience.
- Deriving the audience from an arbitrary DNS endpoint returned by discovery.
- Forwarding user access tokens to every downstream service without justification.

Design:

1. The client identifies the configured logical target service.
2. The authorization server issues a token for the corresponding audience/resource.
3. Discovery selects an endpoint instance belonging to that logical target.
4. TLS/mTLS verifies the endpoint holds the identity matching the logical target.
5. The resource server validates the token's issuer, audience, expiry, scope, and client/subject.
6. Authorization checks action, tenant, and resource.

Endpoints may change, yet the audience/service identity remains stable per contract. Never treat a dynamic IP or hostname as the sole identity of a token.

## 13. Service Mesh: Benefits and Limits

A service mesh typically deploys sidecar or node proxies to handle:

- Service discovery/load balancing.
- mTLS and certificate rotation.
- Retries, timeouts, and circuit breaking.
- Telemetry and tracing.
- Service/workload-level authorization policies.

A mesh removes the burden of each application implementing TLS and credential rotation individually. However:

- Applications still must authenticate end-user tokens when requests represent users.
- Mesh identity typically identifies the workload peer, not the end user.
- Mesh policies must coordinate with business policies.
- Sidecar/proxy compromise can impact broad traffic.
- Traffic bypassing the mesh can evade policies if the network is not locked down.
- Egress traffic needs dedicated policies and is not trusted by default.

Do not confuse mTLS between two sidecars with end-user authorization. Both workload identity and end-user identity may be needed within the same request.

## 14. Identity Propagation Across Services

In microservices, a request may traverse an API gateway, orders, payment, and ledger. Each hop must clarify which identities are being propagated.

There are two common identity types:

- **Workload identity:** which service is connecting to the next service.
- **End-user/delegated identity:** which user is the represented subject and which permissions are delegated.

Do not forward raw user tokens to every downstream service by default. Token exchange/on-behalf-of with an authorization server can be used, with audience and scope narrowed for downstream.

A context might include:

~~~text
transport_peer:
  workload_id = spiffe://corp.example/prod/ns/orders/sa/orders-api

delegated_subject:
  issuer = https://id.corp.example
  subject = user-104
  audience = payment-api
  scope = payment:authorize

request:
  tenant = tenant-9
  operation = authorize-payment
  correlation_id = internal-correlation-id
~~~

The receiving service must verify each piece according to its issuing authority. Never trust `X-User-Id` or `X-Role` headers over unauthenticated connections. If the gateway generates internal headers, it must strip client-sent headers first and trust headers only over protected channels/identities.

## 15. Health Checks, Readiness, and Trust

Health checks inform load balancers/registries whether an instance should receive traffic. However, health is not proof of identity.

Distinguish:

- Liveness: is the process still running?
- Readiness: is the instance ready to accept requests?
- Dependency health: are databases, queues, or dependencies responsive?
- Security posture: is the certificate valid, workload identity valid, and policy/config accurate?

Public health endpoints should not leak version details, dependencies, topology, or secrets. Health endpoints must not hold permissions to alter registration or issue credentials.

A healthy instance can still be a rogue workload if the registry was tampered with. Conversely, a valid certificate does not mean an instance is healthy. Combine discovery state, health, and cryptographic identity.

## 16. Caching, TTL, and Stale Endpoints

Discovery typically uses caching to reduce latency and registry/DNS load. However, caching creates a window during which retired endpoints may still be used after an instance is revoked.

Questions to answer:

- How long is the TTL?
- Does the resolver refresh when a connection fails?
- How long can a revoked endpoint still be used?
- Do client connection pools hold connections to deregistered instances?
- Are expired certificates or revoked identities detected on open connections?
- Must connections be closed when policies or trust bundles change?

Controls:

- TTLs aligned with rate of change and SLAs.
- Bounded stale windows.
- Evict caches on invalidation events.
- Connection pools with max lifetimes and health validation.
- TLS session resumption/connection reuse must align with certificate rotation and revocation policies.
- Never use a stale endpoint if identity validation fails.
- Track time from revocation until all callers stop using the endpoint.

A DNS TTL of 0 or a very short TTL does not automatically guarantee instant revocation; resolvers, OSes, runtimes, and connection pools may maintain their own caches.

## 17. Load Balancing and Retries Must Not Lose Identity

Clients may pick an endpoint from a list or use a load balancer/gateway. When retrying another instance:

- Expected service identity must still remain the same logical service.
- mTLS must verify each peer.
- Token audience and scope must still match the target service.
- Retries must not turn non-idempotent POSTs into duplicate side effects.
- Do not automatically retry when identity/certificate validation fails.
- Do not send credentials to endpoints outside the allowlist.

If an endpoint presents the wrong certificate, the client should reject that endpoint and emit security telemetry. Never downgrade TLS verification to retry another endpoint.

## 18. Service Discovery and Authorization

After connecting and authenticating the peer successfully, the service still needs authorization:

- Is the calling workload allowed to invoke this operation?
- For which tenants is the caller authorized?
- Does the token have the right audience and scope?
- Does the request carry valid end-user delegation?
- Does the resource belong to the subject's tenant/owner?
- Is step-up authentication or transaction approval required?

Example:

~~~text
Authenticated workload:
  orders-api

Delegated user:
  user-104

Requested action:
  payment:authorize

Resource:
  account-A104 / tenant-9

Policy:
  orders-api may call payment-api
  AND token audience is payment-api
  AND token scope includes payment:authorize
  AND user-104 may initiate payment for account-A104
  AND transaction limits and state are valid

Decision:
  ALLOW only when every required condition passes
~~~

mTLS proves only that the peer possesses the private key corresponding to the certificate identity. It does not automatically grant permission to transfer funds, read customer data, or administer the service.

## 19. Java/Spring: Calling Services via Logical Identity

The example below illustrates a client calling a logical service name instead of hard-coding an IP. TLS/mTLS configuration and hostname/peer identity verification must be configured in the HTTP client/mesh per system trust policy.

~~~java
@Service
class PaymentClient {
    private final WebClient webClient;

    PaymentClient(WebClient.Builder builder) {
        this.webClient = builder
            .baseUrl("https://payment-api.internal")
            .build();
    }

    Mono<PaymentResult> authorize(
            AuthorizePaymentRequest request,
            String accessToken) {
        return webClient.post()
            .uri("/v1/payments/authorize")
            .headers(headers -> {
                headers.setBearerAuth(accessToken);
            })
            .bodyValue(request)
            .retrieve()
            .bodyToMono(PaymentResult.class);
    }
}
~~~

The base URL is a logical DNS/service name in this example. Production requires:

- Resolvers using only approved DNS/registries.
- TLS certificate chain verification.
- Hostname or workload identity/SAN verification per profile.
- When using mTLS, client certificates issued for the exact workload.
- Access tokens with `payment-api` audience and minimal scope.
- Never logging bearer tokens.
- Bounded timeouts/retries; POSTs retried only with an idempotency contract.

Never disable certificate validation or hostname verification to "fix" service discovery errors.

### Mapping Peer Identity to a Principal

~~~java
record WorkloadPrincipal(
    String trustDomain,
    String serviceIdentity,
    String environment
) {}

WorkloadPrincipal authenticatePeer(PeerCertificate certificate) {
    certificate.verifyTrustedChain();
    certificate.verifyValidity();
    certificate.requireClientOrServerAuthUsage();

    String serviceId = certificate.requireExpectedUriSan();
    WorkloadIdentity identity = identityRegistry.requireActive(serviceId);

    return new WorkloadPrincipal(
        identity.trustDomain(),
        identity.serviceId(),
        identity.environment()
    );
}
~~~

This is illustrative pseudocode. `PeerCertificate` must come from a TLS stack that verified the chain and proof-of-possession; never parse a SAN from a caller-sent header. Registry lookups require an authoritative source, active status, and policy namespace.

## 20. Java/Spring: Restricting Outbound Destinations

When a service needs to call upstream dynamically, prefer selecting from a configured list of logical services. Never accept an arbitrary URL from a user and call it directly.

~~~java
enum InternalService {
    PAYMENT_API,
    INVENTORY_API
}

URI resolveAllowedService(InternalService service) {
    return switch (service) {
        case PAYMENT_API ->
            URI.create("https://payment-api.internal");
        case INVENTORY_API ->
            URI.create("https://inventory-api.internal");
    };
}
~~~

This is only a minimal allowlist. Real systems may use a registry/client-side load balancer, but logical service IDs must be mapped through a trusted resolver while keeping expected peer identity fixed. Never allow external input to arbitrarily construct service enums, hostnames, ports, or schemes.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating IP as service identity | Fake endpoints can be trusted | Verify certificate/workload identity |
| Treating DNS records as identity proof | DNS tampering leads to impersonation | TLS/mTLS and expected SAN validation |
| Disabling hostname verification | Connects to peer with wrong identity | Fix certificate/SAN/trust configuration |
| Any workload can register any service name | Registry poisoning | Owner-bound registration and namespace ACLs |
| Registry metadata dictates trust anchors | Attackers can alter trust policy | Separate registry data from CA/trust config |
| Sharing identities across dev and production | Lateral movement across environments | Separate trust domains/namespaces |
| mTLS alone without authorization | Valid service calls unauthorized actions | Policies by workload, user, resource, and action |
| Forwarding all user tokens downstream | Token exposure and audience confusion | Token exchange/audience-specific tokens |
| Trusting client `X-User-Id` headers | Impersonation | Trust only context verified via trusted proxies |
| Treating health checks as identity proof | Rogue instances bypass checks | Separate health from cryptographic authentication |
| Infinite endpoint caching | Continues using revoked instances | TTLs, invalidation, and connection lifetimes |
| Retrying all TLS errors | Sends credentials to untrusted endpoints | Fail closed on identity validation errors |
| User-supplied URLs fetched by internal resolver | SSRF to internal metadata/services | Logical service allowlists and egress controls |
| Treating service mesh as replacing all authorization | Business-level access bypassed | Enforce AuthZ in application/domain layer |
| Unnamespaced short DNS names | Resolves to wrong service in another domain | FQDNs and canonical service identities |

## 22. Service Discovery and Authentication Test Matrix

| Test | Expected Result |
|---|---|
| DNS returns valid endpoint and valid certificate identity | Connection permitted |
| DNS returns different IP with valid logical identity certificate | Acceptable if endpoint belongs to valid policy/discovery |
| DNS returns rogue endpoint, wrong certificate SAN | Connection rejected |
| Untrusted certificate chain | Rejected |
| Expired or revoked certificate per policy | Rejected |
| Valid certificate with wrong EKU | Rejected for that purpose |
| Workload registers service name outside its namespace | Registry rejects |
| Registration lease expires | Endpoint removed from discovery |
| Unhealthy/not-ready instance | Receives no traffic per policy |
| Registry endpoint altered outside deployment workflow | Audit/alert; peer identity still verified |
| Staging service impersonates production service | Trust domain/identity check rejects |
| Token audience mismatches target service | Resource server rejects |
| mTLS succeeds but token lacks scope | Authorization denies |
| mTLS succeeds but user lacks resource permission | Authorization denies |
| User sends fake `X-User-Id` | Header ignored/overwritten with trusted context |
| DNS rebinding to loopback/private metadata | Outbound policy blocks |
| Redirect points to hostname outside allowlist | Client rejects |
| Resolver returns stale revoked endpoint | Identity/policy check blocks; cache invalidated |
| Connection pool holds connection too long after revocation | Rotation/revocation policy closes or caps connections |
| Service registry unavailable | Bounded fallback behavior; never use unverified endpoints |
| Workload certificate rotation | New connections use new cert; old cert expires per overlap policy |
| Trust bundle updated | Clients receive new policy with integrity/versioning |
| Service mesh bypass path | Network policy blocks or audit detects |
| Discovery metadata contains malicious URL/port | Validation/allowlist rejects |
| Caller retries POST after endpoint failover | Same idempotency key; no duplicate side effects |

Test both positive and negative cases across DNS/registry, TLS handshakes, token validation, authorization, and application side effects. A successful connection does not prove the entire request is permitted.

## 23. Analysis Scenarios

### Scenario A: DNS Points to a Fake Endpoint

Orders looks up `payment-api` and receives the IP of a workload outside the payment team. The client sends a request containing payment data because it only checked that DNS resolution succeeded.

**Analysis:** discovery only returns an endpoint. The client must verify the TLS chain and expected workload identity. If the SAN does not match `payment-api` in the production trust domain, the connection is rejected.

### Scenario B: Workload Registers the Wrong Service Name

A pod in an experimental namespace has cluster-wide registry write permissions and registers under `identity-service`.

**Analysis:** control plane authorization flaw. Restrict registration by workload identity, namespace, and service ownership; audit all record changes.

### Scenario C: Valid mTLS Yet Unauthorized Request

`orders-api` holds a valid certificate and connects to `payment-api`. However, the token lacks the `payment:authorize` scope.

**Analysis:** mTLS authenticates the workload peer; it does not grant business permissions. `payment-api` must check token audience, scope, delegated user, and transaction policies.

### Scenario D: Stale Endpoint After Rollout

An old instance is terminated, yet a client retains the address in cache/connection pools. A new instance has deployed with a new certificate.

**Analysis:** design TTLs, leases, invalidation, max connection lifetimes, and certificate rotation. Clients must never skip identity validation to reconnect.

### Scenario E: User-Supplied URL

A preview endpoint accepts a URL from a user and uses an internal resolver to fetch content. An attacker submits a hostname resolving to the metadata service.

**Analysis:** this is SSRF combined with service discovery. Use logical destination allowlists, validate schemes/ports/addresses after resolution, block private/metadata ranges per policy, and verify peer identities.

## 24. Design and Operational Workflow

Before deploying service discovery into production, determine:

1. What are the logical service identities and namespaces/trust domains?
2. Is the discovery source DNS, a registry, an orchestrator, or a mesh?
3. Who has permissions to register, update, deregister, and read service records?
4. Do registrations have owners, leases, heartbeats, and audits?
5. How is expected peer identity kept stable when endpoints change?
6. Which authority issues TLS/mTLS certificates and how are SANs validated?
7. How do trust bundles, certificate rotation, and revocation propagation operate?
8. Are workload identities separated across dev/staging/production?
9. Do OAuth tokens have the exact service audience and scope?
10. By what mechanism are end-user/delegated identities propagated downstream?
11. Where does authorization check workload, subject, tenant, action, and resource?
12. How are DNS/registry caches, TTLs, connection pools, and stale endpoints managed?
13. How are SSRF, DNS rebinding, endpoint substitution, and registry poisoning prevented?
14. Are health/readiness separated from identity and authorization?
15. When the registry, DNS, CA, or mesh control plane fails, is fallback safe?
16. Is telemetry collected for registration changes, TLS identity failures, stale endpoints, and revocation delays?
17. Are control-plane compromises, cert rotations, endpoint failovers, and service impersonations rehearsed?

## 25. Key Takeaways

- **Service discovery locates endpoints; it does not verify identity.** IPs, DNS records, and registry entries never replace peer authentication.
- **Logical service identity is more stable than endpoints.** Instances may change IPs while still having to prove the same expected identity.
- **The control plane is a critical asset.** Registries, orchestrators, CAs, and policy distribution need independent authentication, authorization, and auditing.
- **TLS/mTLS verifies peers via certificates and trust policies.** Check chains, SAN/identity, validity, and key usage; never disable hostname verification.
- **Workload identity does not automatically grant business permissions.** After mTLS, authorization by scope, tenant, action, and resource is still required.
- **DNSSEC does not replace mTLS.** Protecting DNS data and authenticating peers are two distinct layers.
- **Service meshes do not replace application authorization.** Mesh identities are typically workload identities, not end-user permissions.
- **Discovery caches can retain stale endpoints.** Manage TTLs, leases, invalidation, and connection lifetimes.
- **Dynamic URLs create SSRF and DNS rebinding risks.** Prefer logical service allowlists and egress controls.
- **Identity propagation must keep actor and subject explicit.** Never trust self-asserted client headers or forward tokens with the wrong audience.

Secure service discovery combines dynamic routing with stable workload identities. Resolvers may locate new endpoints, yet callers still verify peers via trust policies; resource servers then check tokens, delegation, and permissions on actions/resources. When the control plane is protected and discovery is never confused with authentication, systems can scale and replace instances without unintentionally widening trust boundaries.
