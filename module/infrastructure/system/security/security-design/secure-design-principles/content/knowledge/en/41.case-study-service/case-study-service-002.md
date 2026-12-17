# Mutual TLS Between Services

## Learning objectives

After this lesson, learners will be able to:

- Explain **mutual TLS (mTLS)**: both caller and callee present certificate-based proof of identity during TLS connection establishment, rather than only the client verifying the server as in typical HTTPS.
- Distinguish **channel encryption**, **workload authentication**, **API call authorization**, and **end-user business permissions**; never confuse "mTLS handshake succeeded" with "every operation is permitted."
- Analyze trust boundaries, certificate issuers, trust anchors, SAN identities, private key lifecycles, and peer acceptance policies of a service-to-service architecture.
- Design mTLS deployment directly or via proxy/service mesh, clearly identifying which hops genuinely have TLS protection and which hops remain plaintext.
- Build **deny-by-default**, least privilege, and defense-in-depth mechanisms when workloads lack certificates, present wrong identities, expire, lack authorization, or the control plane fails.
- Evaluate certificate rotation, environment separation, migration from legacy connections, incident observability, performance, and rollback capability without reopening unauthenticated paths.
- Practice testing certificates, policies, bypass paths, direct connections, and business APIs, then document evidence for an architectural decision before release.

**Module context:** This lesson belongs to the *Case study service* chapter in the *Secure Design Principles* module. The module emphasizes applying **least privilege, secure defaults, defense in depth, and fail secure**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment. mTLS is a useful control for internal communication, yet it protects only the specific connections and policies designed, configured, and verified.

## 1. Case study context: three order-processing services

A multi-tenant SaaS platform has three core workloads:

- **Order Service** receives order creation requests from the API Gateway, validates the actor, and orchestrates business logic.
- **Inventory Service** checks stock and reserves items.
- **Payment Service** issues payment or refund requests to an external provider.

The services run on container infrastructure. Initially, the development team used plain HTTP between services because all resided in the same internal network. A few endpoints accepted the `X-Service-Name` header to distinguish callers, while network policies allowed nearly any workload to connect to service ports.

```mermaid
flowchart LR
    U["Client / tenant user"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    I --> D1[("Inventory DB")]
    P --> D2[("Payment DB")]
    X["Unrelated workload"] -. "Can call directly?" .-> P
    O -. "HTTP, X-Service-Name" .-> P
```

The team was tasked with hardening service-to-service connections. The proposal was "enable mutual TLS between services."

Design review questions go beyond "is TLS turned on or not":

1. Who issues certificates for each service, and who is trusted to issue and verify them?
2. Within the certificate, where does the **exact workload identity** reside?
3. Can Payment Service distinguish Order Service from another unauthorized workload?
4. If a legitimate workload is compromised, does mTLS stop it from calling an unauthorized refund API?
5. When a certificate expires or issuance policy fails, does the system fall back to HTTP to preserve uptime?
6. If TLS terminates at a sidecar, what risks remain on the sidecar → application hop?
7. During a partial rollout, what bypass paths can old and new services create?
8. Can we test with real certificates/identities and prove no unauthorized side effects occur?

The goal of the case study is to **make mTLS a verifiable part of the security contract**, rather than treating it as a switch that makes the entire network "trusted."

## 2. What is mTLS and what does it protect?

### 2.1. One-way TLS and mutual TLS

In standard HTTPS, the client checks the server certificate to gain confidence it is connecting to the intended destination. The client may authenticate the user at the application layer via cookies, tokens, or other means. **mTLS adds the server requesting and verifying the client certificate during the TLS handshake.**

```mermaid
sequenceDiagram
    participant A as Order Service - TLS client
    participant B as Payment Service - TLS server
    A->>B: Initiate TLS connection, session parameters
    B-->>A: Server certificate and proof of key possession
    A->>A: Verify trust chain, target name/identity, validity
    B-->>A: Request client certificate
    A->>B: Client certificate and proof of key possession
    B->>B: Verify trust chain, client identity, acceptance policy
    Note over A,B: Application data sent only after successful handshake
    A->>B: Business request over protected channel
    B->>B: Authorization on workload + action + resource
    B-->>A: Permitted response
```

The diagram above is conceptual and does not depict exact message sequencing for TLS 1.2/1.3. Handshake details, key exchange, and certificate requirements vary by TLS version and deployment mode.

### 2.2. Guarantees achievable

When properly configured and operated, mTLS helps provide:

- **Channel confidentiality:** restricts unauthorized parties from reading data on the TLS hop.
- **In-transit data integrity:** detects message tampering during transmission over the TLS session.
- **Mutual peer authentication:** verifies each party possesses the private key matching a certificate issued by a trusted authority, per configured identity policies.
- **Reduced caller spoofing:** a process lacking valid credentials cannot easily pose as a certificated workload.
- **Stronger input for policies:** services can use the connection-verified workload identity to decide which methods are permitted.

**mTLS does not automatically guarantee:**

- That the end user is logged in or permitted to purchase/refund.
- That every certificated service is allowed to call every endpoint.
- That data remains encrypted after TLS termination or at rest in a database.
- That services are free of compromise, leaked private keys, or logic bugs.
- That authorized business operations cannot be replayed, or protection against all application-layer abuse.
- That a valid certificate implies the right **tenant**, action, or resource.

### 2.3. A service holds two roles when communicating

When Order Service calls Payment Service:

- Order Service is the **TLS client** on the connection to Payment Service.
- Payment Service is the **TLS server** on that connection.
- On another connection, Payment Service may act as TLS client to another service.

Every endpoint must have explicit policies for **expected target identity** and **allowed caller identities**. Not every service must act as both client and open a server port, but every connection requiring mTLS must verify both sides properly.

## 3. Identity model: who does a certificate prove?

### 3.1. Certificate, public key, and private key

Typically, TLS identity is expressed via an X.509 certificate binding a public key to identifying attributes with a trusted issuer's signature. The workload holds the corresponding **private key** to prove key possession during the handshake.

Relevant components:

| Component | Meaning | Risks to verify |
| --- | --- | --- |
| Private key | Secret proving identity possession | Leaked, copied to another workload, or baked into images/logs |
| Leaf certificate | Certificate presented to peer | Wrong identity, wrong purpose, expired |
| Intermediate CA | Intermediate issuer in trust chain | Mis-issuance or abuse |
| Trust anchor/root | Trust point configured on verifier | Overly broad trust or wrong environment |
| SAN | Field holding identity/target names per profile | Relying only on CN or loose matching |
| Validity window | Certificate validity interval | Clock drift, failure to rotate before expiry |
| Key usage/EKU | Permitted key/certificate uses when profile requires | Using a cert disallowed for TLS client/server |
| Revocation/expiry | Mechanism to stop accepting credentials | Revoked cert remains valid via live sessions/caches |

**A trust anchor is not an allowlist of every service permitted to call an API.** It indicates whether a certificate chain stems from a trusted source; API call policies must still check the **specific identity** and corresponding privileges.

### 3.2. Stable workload identities are needed

An identity like `order-service` is more useful than an ever-changing pod IP address. A system may use DNS or URI SANs according to a workload identity profile. Example **illustrative SPIFFE-style URIs**:

```text
spiffe://prod.example.test/ns/commerce/sa/order-api
spiffe://prod.example.test/ns/commerce/sa/inventory-api
spiffe://prod.example.test/ns/payments/sa/payment-api
```

These are **simulated values**. Having a URI in the SAN is useful only when the issuance, verification, and identity-mapping system genuinely trusts that URI. One cannot write a `spiffe://...` string into a request header and treat it as proof of identity.

A critical point: **workload identity is not end-user identity**. When Payment Service receives a request from `order-api`, mTLS can prove the peer workload is Order API per policy. It does not prove user `alice` is authorized to refund order `ord_123`. Authorization by actor, action, resource, and tenant is required.

### 3.3. Never rely solely on IP addresses or headers for identity

IP/port is merely routing information. Addresses can be reused; reverse proxies alter source addresses; workloads migrate.

Headers like:

```http
X-Service-Name: order-api
X-User-Role: administrator
X-Tenant-Id: tenant_B
```

can all be forged by the caller unless a mechanism authenticates and protects their origin. If a service relies on these headers for authorization, turning on TLS channel encryption **does not prevent application-layer spoofing**.

## 4. Designing trust boundaries for the case study

To accurately evaluate mTLS effectiveness, do not lump every cluster component into a single trust zone.

```mermaid
flowchart LR
    C["External client"] --> G["Gateway public TLS"]
    G --> O["Order Service / sidecar"]
    O <-->|"Internal mTLS"| I["Inventory Service / sidecar"]
    O <-->|"Internal mTLS"| P["Payment Service / sidecar"]
    P --> D[("Payment DB")]
    P --> V["Payment Provider"]
    U["Unrelated workload"] -. "Unauthorized" .-> P
    CP["Identity control plane"] -. "Issues certs / trust bundle" .-> O
    CP -.-> I
    CP -.-> P
```

Key boundaries:

1. **Client → Gateway:** public server authentication and API user authentication; end-user client certificates are not assumed by default.
2. **Gateway → Order Service:** the gateway is the caller workload; clarify whether mTLS or one-way TLS/HTTP exists between gateway and backend, and why.
3. **Order → Inventory:** Order's identity is verified by Inventory; reservation operations require per-method policies.
4. **Order → Payment:** requests can impact funds, requiring caller identity, application authorization, and transaction limits.
5. **Service → DB/Provider:** may involve different protocols/boundaries needing separate controls; mTLS between Order and Payment does not automatically protect Payment → Database.
6. **Identity control plane → Workload:** certificate and trust bundle issuance is an **extremely sensitive** boundary. If abused, an attacker can mint identities trusted across many services.
7. **Observability/control plane:** telemetry and administration must not inherently inherit business execution privileges.

A complete DFD should include DNS/service discovery, direct ingress, worker call flows, admin paths, and asynchronous data if present. Never omit a connection merely because it is "inside the cluster."

## 5. Security invariants before enabling mTLS

The design team agrees on conditions that **must always hold**:

| ID | Security invariant | Scope |
| --- | --- | --- |
| **INV-MTLS-01** | Channels requiring mTLS reject peers lacking a certificate or failing verification | Inbound/outbound connections |
| **INV-MTLS-02** | Calling services verify the exact expected target identity, not merely "cert signed by some CA" | Order → Payment/Inventory |
| **INV-MTLS-03** | Payment/Inventory accept only **caller workloads** within the allowed set per operation | Service authorization |
| **INV-MTLS-04** | Even with a valid caller workload, business actions still require matching actor, resource, tenant, and conditions | Business authorization |
| **INV-MTLS-05** | No plaintext paths, direct ports, or legacy routes allow bypassing mandatory policies | Mesh/ingress/network |
| **INV-MTLS-06** | On expired/wrong cert or trust bundle failure, the system never falls back to allow or unprotected HTTP | Fail securely |
| **INV-MTLS-07** | Private keys never leak outside issued workloads; dev identities are unusable in prod | Issuance, runtime, environment |
| **INV-MTLS-08** | Rotation, rolling deployments, reconnections, and rollbacks preserve the invariants above | Lifecycle/rollout |
| **INV-MTLS-09** | Sensitive actions audit real actor and workload without logging private keys or raw tokens | Observability |

Each invariant should have **an owner, enforcement point, negative tests, failure behavior, and runtime evidence**. A padlock icon in a dashboard is insufficient proof that INV-MTLS-01 through INV-MTLS-09 are satisfied.

### 5.1. Linking principles to decisions

| Principle | Corresponding decision | Required evidence |
| --- | --- | --- |
| Least privilege | Dedicated workload identities; Payment allows only `order-api` to call `payment:create` | Other callers with valid certs are rejected |
| Secure defaults | Inbound Payment requires peer cert; unconfigured state does not open HTTP | Missing client cert and bad config never reach handler |
| Defense in depth | mTLS + service authorization + narrow DB credentials | Valid caller with unauthorized user creates no transaction |
| Minimize attack surface | Close unnecessary direct public ports and plaintext listeners | Reachability tests across all boundaries |
| Fail securely | Untrusted cert, trust, or policy → no execution | Fault injection into identity/policy plane |
| Complete mediation | Check all gRPC/HTTP/worker paths to sensitive operations | Route/method matrix and side-effect tests |
| Accountability | Audit records verified workload identity and business decision | Audit logs match actual actions/outcomes |

## 6. PKI and trust policy: who has authority to issue identities?

### 6.1. Separating issuance from authorization

An appropriate CA can sign certificates for many services. Yet **sharing trust in one CA** does not mean Inventory Service may issue refunds or a staging workload may call production Payment.

A PKI design must answer:

- Who issues certificates, and how does the workload prove it is requesting the right identity?
- Can a workload self-request a certificate bearing another service's name?
- How is identity bound to namespace/service account/workload attestation?
- How are **development, staging, and production** trust domains and privileges separated?
- Where are trust bundles distributed from, and how are integrity and rotation verified?
- How should a compromised or mis-issuing CA/intermediate be handled?
- Are certificates and private keys stored in a secret store, proxy memory, or filesystem; who can read them?
- When a certificate expires or is revoked, what is the maximum window the system might still accept old sessions?

**A CA is high-privilege identity infrastructure.** The threat model must account for the fact that anyone authorized to issue arbitrary certificates can impersonate any workload within that trust domain.

### 6.2. Chain verification is not the entirety of checks

At minimum, the design must ensure, **per profile and library used**:

1. The certificate chain validates up to the properly configured trust anchor.
2. The certificate is within its validity period, with matching key usage/EKU where required.
3. The verifier checks the peer's identity from SAN per policy, rather than accepting any cert from the CA.
4. The caller verifies the expected **server identity**, never disabling hostname/identity verification.
5. The callee requires and verifies the **client certificate** when mTLS is mandatory.
6. The verified identity is mapped to endpoint authorization policies.
7. Processes exist for revoked/compromised credentials, including active connection lifecycles.

Revocation mechanisms like CRL/OCSP or short-lived cert distribution vary across PKIs and platforms; **never assume all mTLS stacks check revocation the same way**. Short-lived certificates shrink the exposure window but do not replace compromise response procedures.

### 6.3. Avoiding overly broad trust

An anti-pattern is "any company-issued certificate can call any service." That turns mTLS into a broad corporate badge. Specify:

- Which **trust domain** is accepted.
- Specific **peer identities** or justified identity sets.
- Corresponding **destination services**.
- **Operations** permitted for that peer.
- Additional task **context** if required.

Example policy: `order-api` may call `inventory:reserve`; `order-api` may call `payment:create`; `analytics-worker` may not call `payment:refund` despite holding a certificate from the same infrastructure.

## 7. Choosing where TLS terminates: directly or via proxy/service mesh?

### 7.1. Direct mTLS in the application

Each service configures its own TLS listener and client connections. Advantages:

- The application directly sees verified connection details.
- Behavior can be controlled relatively clearly when the service count is small.
- No need to trust an intermediate proxy to forward peer identity to the app.

Challenges:

- Every runtime must consistently handle certificates, trust bundles, rotation, retries, and telemetry.
- Configuration drift easily occurs across languages and frameworks.
- Changing trust anchors or upgrading TLS versions can impact deployments.

### 7.2. mTLS via sidecar or service mesh

A service mesh typically offloads TLS handshakes to a workload proxy, reducing the need for each app to implement mTLS itself.

```mermaid
flowchart LR
    subgraph A["Order Pod"]
        OA["Order App"] --> OS["Outbound Proxy"]
    end
    subgraph B["Payment Pod"]
        IS["Inbound Proxy"] --> PA["Payment App"]
    end
    OS <-->|"mTLS between proxies"| IS
    SP["Workload identity control plane"] -. "Certificates + policy" .-> OS
    SP -. "Certificates + policy" .-> IS
```

**Hazard to identify:** the `Order App → outbound proxy` and `inbound proxy → Payment App` hops may be local plaintext connections depending on the model. That can be acceptable within a tight trust boundary if the proxy/app cannot be accessed unlawfully, yet **it must not be marketed as end-to-end TLS between application processes if mTLS only spans proxies**.

Verify:

- Are sidecars/proxies mandatory on every pod?
- Can the app port be called directly, bypassing the inbound proxy?
- Can egress bypass the proxy or reach uncontrolled destinations?
- Does the proxy verify peer identity and enforce authorization at an appropriate level?
- Over what channel is peer identity passed to the app, and who could spoof the header?
- Is local traffic within the same pod/node and between proxy–app inside a protected boundary?
- If the proxy or control plane fails, does the system fall back to plaintext?

### 7.3. Decision points differing by architecture

| Factor | In-app mTLS | Proxy/mesh mTLS |
| --- | --- | --- |
| Where TLS handshake runs | Application | Proxy |
| Where private key is held | Runtime/app or authorized component | Proxy/agent per design |
| How app learns caller | From verified TLS session | From trusted proxy, protected metadata/assertion |
| Configuration drift risk | Across services/frameworks | Across proxy policies, injection, workload configs |
| Additional hops to review | Service → DB/vendor | App ↔ proxy and direct pod ports |
| Rotation management | SDK/app/infrastructure | Mesh/identity agent |
| Business authorization | Still mandatory in app | Still mandatory in app |
| Sensible choice | Depends on control/ops capacity | Depends on mesh maturity and boundaries |

**There is no default "service mesh is always better."** Choose based on risk, operational capacity, verifiability, and cost rather than technology count.

## 8. Securing Order → Payment connections in the case study

### 8.1. Explicit connection contract

Illustrative simulated contract:

| Field | Expected value |
| --- | --- |
| Caller workload identity | `spiffe://prod.example.test/ns/commerce/sa/order-api` |
| Destination workload identity | `spiffe://prod.example.test/ns/payments/sa/payment-api` |
| Connection security | Mandatory TLS, authenticating both client and server |
| Accepted trust domain | Approved production trust domain and trust anchor |
| Permitted operation | `payment:create` for in-scope transactions |
| Denied operation | `payment:refund` if caller lacks dedicated grant |
| User/delegation | Proof of corresponding user/task required per business rules |
| Resource scope | Verified order, tenant, amount, payment reference |
| Failure behavior | Missing verified identity/policy → no transaction created |
| Audit | Verified caller, actor, action, resource ref, policy version, and outcome |

### 8.2. Post-handshake authorization

Library-agnostic pseudocode:

```typescript
type VerifiedTransportPeer = {
  workloadIdentity: string;
  trustDomain: string;
};

type VerifiedBusinessContext = {
  actorId: string;
  tenantId: string;
  delegatedScopes: ReadonlySet<string>;
};

async function createPayment(
  peer: VerifiedTransportPeer,
  ctx: VerifiedBusinessContext,
  request: CreatePaymentRequest
) {
  // peer must come only from TLS session / trusted proxy assertion.
  if (peer.workloadIdentity !== EXPECTED_ORDER_WORKLOAD) {
    throw new ForbiddenServiceCallerError();
  }

  // ctx must originate from verified user/delegation,
  // not self-claimed X-User-ID or X-Tenant-ID from the caller.
  const order = await orders.loadWithinTenant({
    orderId: request.orderId,
    tenantId: ctx.tenantId
  });
  if (!order) throw new PublicNotFoundError();

  const decision = await policy.authorize({
    callerWorkload: peer.workloadIdentity,
    actorId: ctx.actorId,
    action: "payment:create",
    resourceId: order.id,
    resourceTenantId: order.tenantId,
    scopes: [...ctx.delegatedScopes],
    amount: request.amount
  });

  if (!decision.valid || !decision.allowed) {
    throw new ForbiddenError();
  }

  // Additionally protect amount/order state and idempotency.
  return payments.createWithinApprovedScope({
    order,
    amount: decision.approvedAmount,
    idempotencyKey: request.idempotencyKey
  });
}
```

In real code, `VerifiedTransportPeer` cannot be constructed from the request body and trusted. With a proxy, protect the identity-forwarding path and **strip impersonation headers from callers**. `VerifiedBusinessContext` also needs a trusted delegation source, expiration, and matching audience.

**mTLS authenticates the service; business authorization decides the operation.** Payment Service must not permit refunds simply because the peer is Order Service.

### 8.3. Confused deputy risk

If Payment Service holds a provider credential allowing refunds, a compromised Order Service could attempt to call `/refund`. mTLS proves the caller is genuinely the Order workload, **not that the refund request came from an authorized person**.

Mitigations:

- Method-level authorization: `payment:create` and `payment:refund` have separate permissions.
- Check actor, order, tenant, status, amount limits, and approval conditions.
- Do not grant workload tokens refund permission if the service does not need it.
- Constrain Payment Service's provider credentials within contractual scope.
- Use idempotency and transaction audits; never treat transport security as duplicate-processing protection.

## 9. Illustrative configuration policy: require mTLS and allow by identity

The snippet below is **policy pseudocode**, not a standard schema for a specific service mesh or gateway.

```yaml
service: payment-api
environment: production

inbound_transport:
  require_tls: true
  require_client_certificate: true
  verify_certificate_chain: true
  trusted_workload_domain: prod.example.test
  plaintext_fallback: false

allowed_peer_operations:
  - peer_identity: spiffe://prod.example.test/ns/commerce/sa/order-api
    methods:
      - payment.create
  - peer_identity: spiffe://prod.example.test/ns/payments/sa/refund-approver
    methods:
      - payment.refund

default: deny

business_authorization:
  actor_required: true
  resource_tenant_check: true
  denied_if_policy_unavailable: true

observability:
  record_verified_peer_identity: true
  record_policy_version: true
  do_not_log_private_key_or_tokens: true
```

When translating to real configuration, verify:

- How the platform interprets URI/SAN identities and trust domains.
- Whether deny rules apply at ingress, proxy, or app; are there bypass paths?
- Whether policies operate at L4, L7, or both; a rule "allowing connection" may be unaware of business methods.
- When trust bundles fail to load or the control plane fails, how listeners actually behave.
- Whether conflicts or overly broad rules admit additional peers.
- Whether actual enforcement is tested with real workload identities.

**A sample policy cannot be considered production-safe merely because it states `default: deny`.**

## 10. Preventing plaintext downgrade and bypass paths

### 10.1. HTTP fallback is a critical anti-pattern

A dangerous pattern:

```text
Attempt 1: HTTPS/mTLS Payment Service
TLS failure: certificate validation failed
Fallback: HTTP http://payment.internal:8080
Outcome: request is forwarded without mutual authentication
```

If TLS fails because a certificate is invalid, switching to HTTP can route data and business privileges over a channel violating invariants. Proper handling:

- Never auto-retry over an unprotected protocol when mTLS is required.
- Distinguish configuration/trust errors from application errors for operational handling.
- Pause or move sensitive tasks to a waiting state per runbook, **never** expand privileges.
- Test HTTP client libraries, service discovery, fallback hosts, and proxy routing alike.
- Block plaintext paths at network/ingress once no legitimate purpose remains.

### 10.2. Permissive and strict modes during migration

Some meshes support a transition phase accepting both mTLS and plaintext for gradual upgrades. This mode helps **controlled observation/migration**, yet does not satisfy INV-MTLS-01 for paths still accepting plaintext.

Distinguish:

- **Shadow/observe:** measure who still uses plaintext; do not declare all traffic protected.
- **Permissive migration:** use only under approved risk within a defined scope and timeframe; apply other layers to constrain impact.
- **Strict enforcement:** require mTLS at target boundaries with no unauthenticated fallback.
- **Post-migration:** delete unnecessary legacy listeners, rules, ports, and credentials.

In a system handling sensitive payment data, never prolong permissive mode without an owner and sunset date.

### 10.3. Direct-to-pod and out-of-proxy paths

An attacker compromising a workload in the same cluster may try calling Payment's app port directly, bypassing the sidecar, even while the mesh dashboard displays main traffic as mTLS.

Verify:

1. Network policies block unauthorized callers from reaching the app port.
2. Application listeners accept traffic only via proxy/sidecar per defined boundaries, or enforce equivalent controls themselves.
3. No host ports, NodePorts, debug listeners, or secondary services bypass policies.
4. Authorization never trusts externally spoofable peer identity headers.
5. Co-located components on the same node/pod are included in the threat model.

**A chart showing 100% TLS traffic does not prove no unmonitored bypass path exists.**

## 11. Short-lived certificates, provisioning, and key rotation

### 11.1. Identity lifecycle

```mermaid
flowchart TD
    A["Workload verified by scheduler/identity plane"] --> B["Issue keypair + certificate per identity"]
    B --> C["Securely distribute cert/trust bundle"]
    C --> D["Establish mTLS, verify both peers"]
    D --> E["Monitor expiry and identity health"]
    E --> F{"Expiring soon or needs rotation?"}
    F -->|Yes| G["Issue new cert and swap safely"]
    G --> H["Check sessions/connection pools"]
    H --> D
    F -->|No| E
    E --> I["Revoke/shut down workload, handle key exposure"]
```

Operational requirements:

- Private keys must be generated, stored, and distributed within approved boundaries. Avoid embedding them in source code, container images, or multi-service shared secrets.
- Short-lived certificates limit how long a leaked credential remains useful, yet require a reliable control plane and renewal mechanism.
- Rotation must maintain a **controlled overlap window** between old and new certificates/trust anchors when needed, avoiding simultaneous connection failures.
- Long-lived connections are held in connection pools; swapping certs on disk does not force open sessions to re-authenticate. Define connection cycling and session lifetime limits.
- When changing CAs, sequence trust bundle distribution and leaf certificate re-issuance to avoid downtime or overly broad trust.

### 11.2. Changing trust anchors safely

For example, when rotating an intermediate or root CA:

1. Prepare the new trust bundle and verify distribution permissions.
2. Distribute the bundle to verifiers in a planned order.
3. Issue new certificates to workloads, confirming correct SAN/identity and EKU.
4. Test cross-version connections: old/new certs against old/new verifiers within the support window.
5. Update clients/servers in monitored cohorts.
6. Narrow trust once all valid workloads have migrated.
7. Verify old trust anchors are not retained indefinitely or shared unnecessarily.

**Temporarily trusting two CAs** may be necessary for migration, yet simultaneously expands trusted issuers. Enforce time bounds and strict identity checks across both phases.

### 11.3. When a certificate is compromised

No single revocation mechanism solves every environment. A response plan may include:

- Isolate the suspected compromised workload.
- Halt new issuance from a suspected compromised source as appropriate.
- Invalidate credentials per system capabilities or wait out the shortest configured policy TTL.
- Issue new identities/keypairs to legitimate workloads.
- Review trust bundles and policies if the CA or attestation layer was impacted.
- Close/re-establish connections that might still use old credentials.
- Inspect audits by verified peer identity, timestamp, and operation; never paste private keys into investigation tickets.

Rotating certificates **does not undo business privileges already executed** prior to detection. Investigate data/impact and remediate consequences accordingly.

## 12. Migrating from internal HTTP to mTLS without breaking functionality

### 12.1. Do not flip the whole system in one unverified step

A practical plan for the case study:

| Phase | Action | Security gate |
| --- | --- | --- |
| **0. Inventory** | List service-to-service connections, ports, protocols, callers, identities | Miss no batch, worker, admin, or legacy path |
| **1. PKI foundation** | Design issuance, trust domain, SAN, private key storage, renewal | Workloads cannot request another service's identity |
| **2. Observe** | Measure plaintext/mTLS, map caller→callee and network paths | Representative data, no credentials logged |
| **3. Configure peers** | Provision certs and verify server identity on clients | Never disable certificate verification |
| **4. Enforce inbound** | Require client certs at target services for canary group | Invalid/missing certs truly rejected |
| **5. Enforce caller authz** | Rules per specific workload and sensitive method | Certificated caller from wrong service still denied |
| **6. Close bypass** | Block direct ports, plaintext listeners, and legacy routes | Reachability tests confirm |
| **7. Full rollout** | Expand per region/service with guardrails | Mixed-version never violates invariants |
| **8. Cleanup** | Revoke old certs/grants, remove exceptions, test rotation | No ownerless permissive rules remain |

Be especially careful migrating Payment Service. If only Order Service is upgraded while a background refund worker still speaks HTTP, flipping strict mode can break refunds. Still, do not leave the HTTP listener open indefinitely as a result.

### 12.2. Handling incompatible clients

For callers not yet supporting mTLS:

- Confirm whether it is truly a legitimate caller that still needs to operate.
- Upgrade SDK/runtime, place a managed proxy at the right boundary, or migrate to a new channel with equivalent controls for an approved temporary window.
- Never hand Order Service's private key to all legacy callers to "avoid code changes."
- Never leave `allow_unauthenticated=true` active without an expiration and owner.
- If a caller cannot upgrade and data is highly sensitive, consider pausing or restricting the feature until an invariant-compliant option exists.

### 12.3. Mixed-version windows

During rolling deployments, test all combinations:

- New Order → old Payment.
- Old Order → new Payment.
- Worker without cert → Payment with strict mTLS enabled.
- Service in region A using new trust bundle → region B still on old bundle.
- Connections opened prior to rotation → subsequent requests over the connection pool.
- Rolling back to an older version after policy tightening.

**An older version lacking mTLS support cannot be rolled back verbatim if it reopens plaintext paths violating invariants.** Roll forward or disable a sensitive feature instead of dropping protection.

## 13. Per-service authorization: valid certificates can still be rejected

### 13.1. Decision table for mTLS and API permissions

| Connection / caller | TLS handshake | Workload authorization | Business authorization | Result |
| --- | --- | --- | --- | --- |
| Valid Order cert → Payment right identity | Succeeds | Permitted `payment:create` | Valid user/order | Create payment in scope |
| Valid Order cert → Payment right identity | Succeeds | Denied `payment:refund` | Not evaluated | Deny refund |
| Valid Analytics cert same CA → Payment | May succeed if trust policy accepts cert | Denied Payment API | Not evaluated | Deny |
| Client without cert → Payment requiring mTLS | Fails | Does not run | Does not run | No business request |
| Forged cert from untrusted CA | Fails | Does not run | Does not run | No business request |
| Valid cert but wrong target SAN/identity | Client must reject server | Does not run | Does not run | No business data sent |
| Valid Order caller, tenant A user requests tenant B order | Succeeds | Method permitted | Insufficient resource rights | Deny; do not leak B |
| Valid Order caller, policy service timeout | Succeeds | May pass | No trusted allow | No transaction created |
| Expired cert or outside validity window | Fails during handshake verification | Does not run | Does not run | Not executed |

The table underscores an often-forgotten point: **mTLS success only clears the transport authentication gate**. Subsequent layers can and should return deny.

### 13.2. Mutual TLS does not prove user intent

When a user places an order, Order Service can call Payment Service with a user token exchanged for the right audience or an authorized delegated grant. Distinguish:

- **Workload identity:** which service is calling?
- **End-user identity:** which user authenticated?
- **Delegated authority:** what scope/expiry governs acting for the user?
- **Business policy:** is the action valid for this order/tenant?

Do not copy the gateway access token across every service regardless of audience, and do not trust self-claimed `X-User-ID`/`X-Tenant-ID` headers as proof. mTLS protects the channel, **not authorization logic that trusts bad input sources**.

## 14. Negative testing at every layer

### 14.1. Certificate and trust test matrix

| Test | Input / test setup | Required outcome |
| --- | --- | --- |
| Client presents no cert | Connect to Payment requiring mTLS | No session accepted to process requests |
| Cert signed by unknown CA | Well-formed leaf, untrusted chain | Rejected |
| Expired cert | Appropriate test clock/time | Rejected per TLS profile |
| Not-yet-valid cert | `notBefore` in the future | Rejected |
| Wrong client purpose cert | Mismatched EKU/profile when policy requires | Rejected |
| Wrong SAN cert | Analytics identity presented to Payment | Not treated as Order |
| Staging cert in production | Staging trust/identity | Zero production privileges |
| Server cert wrong identity | Order connects to spoofed target | Client sends no business request |
| Valid CA, wrong caller role | Certificated caller lacking action | Authorization denies |
| Broken trust bundle | Verifier cannot validate chain | Never falls back to plaintext/allow |
| Private key mismatch with certificate | Misconfigured client/sidecar | Handshake fails |
| Cert revoked per chosen mechanism | Credential no longer accepted per policy | Within specified revocation window |
| Rotation mechanism failure | New cert not issued in time | Never open unauthenticated port for uptime |

TLS profiles, revocation, and open-session behavior depend on the platform. Tests must log **library/proxy version, verification mechanism, timestamp, trust bundle, and connection state** for meaningful results.

### 14.2. Authorization and side-effect test matrix

| Test | Expected |
| --- | --- |
| Order identity calls `payment:create` for valid order | Executes only within scope |
| Order identity calls `payment:refund` lacking grant | Deny, no provider call |
| Inventory identity calls unauthorized Payment endpoint | Deny despite valid TLS cert |
| Unrelated workload calls Payment port directly | Cannot bypass proxy/authz |
| Valid caller, user in wrong tenant | No payment created for other tenant |
| Header `X-Service-Name: order-api` from unrelated workload | Never becomes verified identity |
| mTLS enabled while policy engine times out | Sensitive action not executed |
| Message queue spoofs Order | Worker does not trust message as caller proof |
| Reconnect after cert rotation | Uses new valid identity; old connections handled per policy |
| Retry after handshake failure | No HTTP downgrade; no duplicate transaction |

**Verifying side effects:** An HTTP 403 is insufficient if Payment Service already sent a payment request to the provider before returning the error. Tests must inspect DB, mock/sandbox provider, queue, audit, and job state to confirm the action never occurred.

### 14.3. Failure modes often missed in unit tests

- Sidecar not injected into a workload.
- Mesh rule applied to one namespace while another remains permissive.
- A backend port left open via host networking.
- Proxy peer-identity header not stripped when supplied by the client.
- Proxy connects over mTLS while the app calls another service directly over HTTP.
- Client cert accepted, yet app mis-maps identity due to case/namespace mismatch.
- Client library disables hostname verification because test environments used mismatched certs.
- A new region lacks updated trust bundles/policies.

These flaws demand **integration tests, runtime inventory, reachability tests, and fault injection** alongside unit tests.

## 15. Fault injection: mTLS failures must fail securely

### 15.1. Scenarios to simulate

| Fault | Risk | Safe behavior |
| --- | --- | --- |
| Certificate expired | Turn off TLS for fast recovery | Never send sensitive data over plaintext |
| Certificate authority stops issuing | Borrow secret/cert from another service | Never borrow broad identities and privileges |
| Trust bundle update missing | Client disables server verification | Reject untrusted connections, alert, and restore config |
| TLS handshake timeout | Infinite retries exhaust resources | Bounded retries, backoff, and appropriate circuit breaker |
| Sidecar restart | App direct-connects to backend | No unprotected bypass path exists |
| Mesh control plane disconnected | Policy runtime out of sync | Enforce approved operational policy; never open privileges |
| Workload identity spoofed | Unrelated service puts Order's name in header | Distrust headers; use verified identity only |
| PDP timeout after mTLS | Service falls back to default allow | Do not execute sensitive business operations |
| Payment provider error | Retries create multiple charges | Idempotency and audit; separate transport security from transaction logic |
| Audit sink failure | High-risk refunds leave no trail | Per mandatory policy: pause/hold or use approved durable audit mechanism |

**Fail securely does not require a single HTTP status code.** Returning a temporary error or holding a job per business logic is valid, so long as privileges are never elevated nor connections downgraded to maintain success rates.

### 15.2. Retry and circuit breaker rules

When handshakes fail:

- Distinguish transient errors (unstable network) from configuration errors (wrong SAN or CA).
- Identity/trust failures must never be "fixed" by trying arbitrary peers or disabling verification.
- Bound retries, backoff, and wait times; never hang workers indefinitely.
- For requests with financial side effects, use idempotency keys and check transaction status before retrying.
- Circuit breakers can halt traffic to failing dependencies, yet have no authority to bypass authorization.

A system can have strict mTLS and still suffer poor availability if certs expire simultaneously. **The right fix is certificate lifecycle management**, not weakening trust policies.

## 16. Monitoring mTLS without leaking secrets

### 16.1. Telemetry classification

Useful metrics:

- Connection success/failure rates by service and trust domain.
- `certificate_expired`, `unknown_authority`, `identity_mismatch` errors or stack equivalents.
- Time remaining until certificate expiration and renewal health.
- Count of workloads lacking proper proxy/identity configuration.
- Residual plaintext traffic at boundaries designated for strict mTLS.
- Denial rates due to wrong peer identity, missing workload permission, or business authorization.
- Policy/trust bundle discrepancies across regions or versions.
- Post-handshake sensitive actions: actor, workload, policy version, and outcome.

Never put private keys, raw access tokens, certificates containing sensitive attributes, payment payloads, or personal addresses into logs/metric labels. **Verified workload identities** and certificate serial/references may be used appropriately under access control.

### 16.2. Auditing a sample transaction

```json
{
  "event": "payment.create.authorization",
  "time": "2026-12-03T07:15:00Z",
  "request_ref": "req_opaque_52",
  "verified_peer_identity": "spiffe://prod.example.test/ns/commerce/sa/order-api",
  "actor_ref": "user_opaque_17",
  "tenant_ref": "tenant_opaque_A",
  "operation": "payment:create",
  "resource_ref": "order_opaque_91",
  "transport": "mtls",
  "policy_version": "v6",
  "decision": "allow",
  "outcome": "provider_request_accepted"
}
```

The event is simulated data. `provider_request_accepted` does not prove funds were captured or the final transaction succeeded. Audits should distinguish **authorization decisions** from **actual execution outcomes**, linking them via request/payment references without exposing sensitive data.

### 16.3. Do not infer peer identity from logged headers

If a service logs `caller=order-api` because the request had `X-Service-Name: order-api`, the audit can be spoofed. Distinguish:

- Identity verified from the TLS connection/trusted sidecar.
- Actor/end user verified from identity/delegation systems.
- Untrusted claims sent by the caller—if logged at all, label and control them.
- Route/method and action actually processed by the service.

An "mTLS success" event proves only the transport layer at that instant; it proves neither resource authorization nor the absence of bypasses elsewhere in the system.

## 17. Trade-offs: protection, latency, availability, and operations

### 17.1. Costs of mTLS

mTLS introduces credential management, handshake, certificate verification, and sometimes proxy-hop overhead. Real-world impact depends on connection reuse, TLS version, algorithms, hardware, traffic volume, proxy architecture, and lifecycle.

Operational techniques:

- Use appropriate connection pooling/keep-alive while properly handling cert lifecycles and long-lived sessions.
- Track handshake latency, error rates, and resource consumption under representative load.
- Manage certificate rotation proactively rather than extending lifetimes indefinitely to dodge errors.
- Use supported SDKs/proxies and secure TLS configs; avoid custom cryptographic protocols.
- Set timeouts and retries suited to financial/availability tasks.

Do not assume "mTLS is always too slow" or "a service mesh has zero cost." Measure **in the actual architecture and workload**.

### 17.2. Optimizations must not break invariants

| Pressure | Easy but dangerous shortcut | Optimization to consider |
| --- | --- | --- |
| Rising handshake latency | Disable certificate verification | Connection reuse, TLS profile tuning, scoped measurement |
| Mass certificate expiration | Reopen HTTP listener | Automated renewal, early alerts, controlled overlap |
| Sidecar failure | Allow direct access to app port | Restore proxy, limit blast radius |
| Adding a new service | Share Order Service's private key | Provision new identity, specific rules, and tests |
| Complex trust-domain federation | Trust every CA across environments | Narrow trust policies and specific peer identities |
| Policy outage | Default allow to protect SLO | Safe degraded mode; pause/hold sensitive operations |
| Multiple operators need debug | Grant permanent full CA/admin rights | Time-bound break-glass with audit |

Availability matters, yet a safe architectural decision must **design recovery without turning "unverifiable" into "permitted."**

## 18. Practical exercise: Payment Service accepts too many callers

### 18.1. Prompt

The engineering team enabled mTLS via a service mesh for a SaaS platform:

1. All production workloads share the same CA.
2. Payment Service sets `require_client_certificate=true`, yet policy allows **any valid cert** to call endpoints.
3. `POST /refund` only checks header `X-User-Role: finance`.
4. Several namespaces remain in permissive mode to support legacy HTTP.
5. Payment App exposes a direct HTTP port callable by other workloads in the cluster.
6. The proxy forwards peer identity via `X-Verified-Workload`, but fails to strip identically named headers from external requests.
7. Order Service client disables server identity verification because service DNS and certificate SAN mismatch.
8. All certificates have long lifetimes with no automated rotation.
9. When Payment is unreachable, the client retries to `http://payment.internal:8080`.
10. The dashboard reads "99.9% of traffic uses mTLS," so the team wants to ship immediately.

### 18.2. Questions

1. Identify at least **eight flaws** that could violate security invariants.
2. Is enabling mTLS enough to stop `analytics-worker` from calling the refund API? Why or why not?
3. What does a valid client certificate from a shared CA prove, and what else must be checked?
4. Which hops are genuinely encrypted when using sidecars, and which require separate threat modeling?
5. If peer identity is passed via header, how do you prevent client spoofing?
6. Write a policy allowing Order Service to create payments without refunding, restricting refunds to authorized workloads.
7. List the negative tests and fault injections that must pass before deployment.
8. When certificates expire or the control plane fails, how should the system behave?
9. Draft a migration plan from permissive to strict, covering legacy HTTP paths and rollback.
10. What evidence is missing from the "99.9% mTLS traffic" dashboard to conclude the system is secure?

### 18.3. Reference analysis

**Weaknesses:** shared CA without identity restrictions; refund method lacks business authorization; permissive namespaces; direct app port; spoofed headers; client skips server verification; unrotated certificates; HTTP fallback; metrics observe only routed requests, failing to prove bypass paths do not exist.

**Required policies:** verify exact server identity on clients, verify client certs at Payment, check specific workload peer identities at enforcement points, authorize per method/action, and require actor/resource/tenant/transaction scope. `order-api` gets only `payment:create`; refunds require dedicated grants, approvals, or matching business policies.

**Testing:** missing/wrong/expired certs, valid workload wrong identity, staging workload, client connecting to server cert with wrong SAN, calling app port directly, spoofing `X-Verified-Workload`, low-privilege caller invoking refund, policy timeout, cert rotation, mixed-version rollout, plaintext downgrade, and transaction replays. Each test must also verify **zero provider calls or unauthorized payment state mutations**.

**Migration:** inventory callers → design identity/issuance → test certs/trust bundles → observe traffic → enforce strict for controlled scope → close HTTP/direct access → enforce method-level authz → test cross-service/rollback → revoke legacy exemptions and monitor rotation. If older versions break invariants, roll forward or restrict functionality rather than rolling back to open HTTP.

**Dashboard gaps:** lacks visibility into direct ports, permissive namespaces, requests bypassing proxies, peer identities, per-API permissions, certificate errors, policy freshness, and retry/fallback paths. TLS success rate does not prove architectural security.

## 19. Pre-deployment checklist for service-to-service mTLS review

- [ ] Inventoried all service-to-service calls, workloads, ingress, ports, protocols, trust boundaries, owners, and legacy paths.
- [ ] Defined security invariants covering identity, privilege, tenancy, bypass paths, fail securely, and audit.
- [ ] Every relevant workload has a dedicated identity fitting its duty and environment.
- [ ] Issuance/attestation prevents one workload from requesting a certificate bearing another service's identity.
- [ ] Private keys are absent from images, source, logs, and out-of-scope shared secrets.
- [ ] Clients verify both certificate chains **and** expected server identity; verification is never disabled to work around DNS/SAN mismatches.
- [ ] Destination services require and verify client certs at all mTLS-mandatory inbound boundaries.
- [ ] Trust domains, SAN identities, key usage/EKUs, and validity windows match actual profiles.
- [ ] A valid cert does not permit all APIs; method-level workload authorization is enforced.
- [ ] End-user/delegation and resource/tenant policies remain enforced for business operations.
- [ ] TLS termination points are chosen explicitly, with app ↔ proxy hops and direct paths verified.
- [ ] No plaintext fallbacks, unbounded permissive modes, or direct port bypasses exist after strict enforcement.
- [ ] Network, gateway, mesh, service routers, and workers are inventoried/tested, not just aggregate dashboards.
- [ ] Misconfigurations, missing trust bundles, expired certs, and PDP timeouts never open privileges.
- [ ] Certificate rotation, trust anchor migration, expiry alerts, and key-compromise runbooks exist.
- [ ] Connection pooling, retries, and idempotency are accounted for on sensitive transactions.
- [ ] Negative tests cover wrong/missing/expired certs, wrong server identity, valid caller lacking permission, and cross-tenant.
- [ ] Fault injection covers sidecar/control-plane failure, mixed versions, HTTP retries, and direct paths.
- [ ] Audits distinguish verified workload, actor, action, resource, policy decision, and outcome without leaking keys/tokens.
- [ ] Canaries, stop conditions, and rollback/roll-forward preserve all invariants during transitional states.
- [ ] Residual risks, owners, acceptance criteria, and runtime evidence are recorded in the ADR/review.

## 20. Conclusion

**Mutual TLS between services** protects internal communication through **bidirectional authentication and channel encryption**, giving services stronger assurance of which workload they are talking to and reducing spoofing on protected hops. Yet **mTLS does not replace authorization**: a certificated service can still be an unauthorized caller, a transport-valid request can still target the wrong tenant, and a mTLS-enabled proxy can still be bypassed via plaintext paths or misconfigured internal apps.

To design securely following *Secure Design Principles*, start from **trust boundaries and security invariants**, establish narrow issuance/trust policies, verify both client and server identities, enforce workload and business authorization, close bypass paths, fail without elevating privileges, and govern certificate lifecycles. Only when negative tests, fault injection, runtime verification, rotation, and rollouts uphold these conditions does mTLS become **a genuine defense layer in service architecture**, rather than a configuration checkbox.
