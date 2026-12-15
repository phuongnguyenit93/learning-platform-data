# Trusted service

A trusted service is a service that another system permits to communicate or perform specific actions based on verified identity, permissions, and security conditions. In distributed architectures, services routinely call other services to read data, process transactions, emit events, access storage, or control workloads. Every connection establishes a trust relationship: the caller must prove its identity; the callee must decide which actions are permitted; and both must protect the data and request evidence.

A service does not become trustworthy simply because it runs inside the same VPC, cluster, subnet, or organization. Internal networks can harbor compromised workloads, misconfigurations, shared service accounts, or spoofed endpoints. Similarly, holding a valid certificate only proves a service possesses the private key corresponding to an issued identity; it does not automatically authorize calling every API or reading all data.

Trust must be established per service-to-service relationship with explicit scope, purpose, lifetime, and ownership. You need to know which service calls which, using what identity, what data traverses the link, which actions are allowed, which endpoints are authoritative, and how to revoke trust when a workload is compromised. Trust should also not propagate automatically across multiple hops: allowing service A to call B does not mean B should pass A's full privileges onward to C.

This lesson explains how to build a service trust inventory and data flow; verify workload identity using mTLS, certificates, or tokens; restrict audience, scope, and resources; design authorization at the target service; govern service meshes, gateways, brokers, and third-party integrations; protect credentials, endpoints, and egress; detect trust abuse; and test identity, authorization, replay, and trust boundaries within approved scope.

## Learning Objectives

After this lesson, you will be able to:

- Explain what a trusted service is and distinguish network reachability from service identity.
- Build a service-to-service inventory covering caller, callee, purpose, data, and owner.
- Map data flows and identify trust boundaries across multiple services.
- Design workload identities and verify service principals.
- Use mTLS, certificates, token audiences, and scopes appropriately.
- Distinguish authentication, authorization, and delegation between services.
- Restrict privileges of service accounts and workload identities.
- Protect message brokers, event buses, queues, and asynchronous consumers.
- Control third-party services, webhooks, and external APIs.
- Detect confused deputy, token forwarding, identity spoofing, and trust transitivity.
- Manage certificate, token, and secret rotation and revocation.
- Test service trust, direct access, replay, and authorization in approved environments.

## 1. Service Trust in Distributed Architectures

A service is a software component exposing functionality via APIs, RPC, message queues, or other protocols. A service may run inside a VM, container, Kubernetes, serverless platform, appliance, or vendor-managed environment.

Examples of service relationships:

- Web frontend calling a backend API.
- Order service calling inventory and payment services.
- Application calling an identity provider.
- Worker consuming messages from a broker and writing data.
- Service calling cloud storage or a managed database.
- CI/CD deployment service calling a cloud control plane.
- Internal application calling a SaaS or external API.

### 1.1. Trusted Service Is Not a Trusted Network

Network policies determine whether a connection path can be established. Service identity determines which workload or principal is connecting. Authorization determines what that principal is allowed to do.

| Layer | Question | Example Mechanisms |
|---|---|---|
| Network reachability | Can it connect to the endpoint? | Firewall, security group, NetworkPolicy |
| Service identity | Which workload is the caller? | mTLS, workload identity, signed token |
| Authentication | Is the identity proof valid? | Certificate/token verification |
| Authorization | Which actions/resources is the caller allowed? | RBAC, ABAC, policy engine |
| Data protection | Is the data protected? | TLS, encryption, minimization |
| Audit | Who called what, when, and with what outcome? | Structured logs, traces, audit events |

A successful connection proves only that the network path works. It does not prove the caller holds a valid identity or has permission to access resources.

### 1.2. Service Trust Graph

~~~mermaid
flowchart LR
    U[User or client] --> F[Frontend service]
    F --> A[API service]
    A --> O[Order service]
    O --> I[Inventory service]
    O --> P[Payment service]
    O --> Q[Message broker]
    Q --> W[Worker service]
    W --> D[Data store]
    A --> ID[Identity provider]
    P --> X[External payment provider]
    T[Trust policy and identity] -.-> A
    T -.-> O
    T -.-> I
    T -.-> P
    L[Audit and telemetry] <-->|Events| A
    L <-->|Events| O
    L <-->|Events| W
~~~

Each arrow represents a relationship that must be documented. Record the protocol, identity, token/certificate, actions, data classification, endpoint, owner, and revocation method.

### 1.3. Trust Boundaries

A trust boundary is where trust levels, permissions, or protection responsibilities change. Examples:

- Public client to frontend.
- Frontend to internal API.
- Application to payment provider.
- Service to message broker.
- Workload to cloud metadata or control plane.
- Service account to database.
- Organization to SaaS provider.
- Production workload to shared platform service.

When a request crosses a boundary, the callee must verify identity and authorization according to its own policy. Never assume a request was adequately checked by an upstream service.

## 2. Service Inventory and Trust Contracts

Trust cannot be controlled if an organization does not know which services are communicating and why.

### 2.1. Inventory Fields

| Category | Information |
|---|---|
| Service identity | Service ID, workload identity, namespace |
| Ownership | Owning team, on-call, business owner |
| Runtime | VM, container, Kubernetes, serverless, SaaS |
| Environment | Dev, test, staging, production |
| Caller/callee | Source service and destination service |
| Purpose | Business action and use case |
| Protocol | HTTPS, gRPC, AMQP, Kafka, database protocol |
| Endpoint | DNS, service name, port, region |
| Authentication | mTLS, OIDC token, signed request, API key |
| Authorization | Action, resource, scope, tenant |
| Data flow | Data category, direction, volume, retention |
| Trust boundary | Internal, external, privileged, regulated |
| Credential | Certificate/key/secret reference, expiry |
| Network | Egress/ingress policy, private endpoint |
| Resilience | Timeout, retry, circuit breaker |
| Observability | Trace, audit event, alert |
| Lifecycle | Created, reviewed, deprecated, revoked |

Never store raw secrets, tokens, or private keys in the inventory. Use references to a secret manager, certificate identifier, or principal ID.

### 2.2. Trust Contract

A trust contract is the technical and operational agreement between caller and callee. It should answer:

- Which caller identities are accepted?
- Which issuer or authority issues those identities?
- Which actions is the caller permitted to invoke?
- What are the resource and tenant scopes?
- What data is sent or received?
- Is user delegation or approval required?
- What is the lifetime of tokens/certificates?
- Which endpoints and protocols are allowed?
- How are timeouts, retries, and idempotency designed?
- Which audit events and owners are accountable?
- How is trust revoked if a service is compromised?

Contracts must be versioned and reviewed whenever services, APIs, data classifications, or permissions change.

### 2.3. Service Registry

A service registry or catalog can store service IDs, owners, endpoints, and metadata. Protect registration and update permissions so attackers cannot register rogue services or hijack names. DNS/service discovery must authenticate configuration sources and restrict who can modify endpoints.

Never treat DNS names or service labels alone as proof of identity. Names locate endpoints; certificates or tokens provide verifiable identity proof.

## 3. Workload Identity

A workload identity is an identity bound to a service, process, or workload rather than a human user. It enables services to authenticate to other services without human credentials or shared passwords.

### 3.1. Identity Attributes

A workload identity may include:

- Subject/service principal ID.
- Issuer or trust domain.
- Audience/destination.
- Namespace, workload, or runtime identity.
- Environment and deployment context.
- Expiry and key/certificate version.
- Policy-bound scopes or roles.
- Attestation or device/workload attributes where available.

Identities should be stable enough for policy management without being tightly coupled to mutable IPs or hostnames.

### 3.2. Identity Issuance

- Issue identities only to verified workloads.
- Use a hardened control plane or identity provider.
- Separate identities per service and environment.
- Never reuse private keys across workloads.
- Prefer short-lived tokens/certificates whenever possible.
- Record owner and purpose.
- Revoke identity immediately when a workload is deleted or compromised.
- Monitor principal creation and trust relationship changes.

### 3.3. SPIFFE/SPIRE and Equivalent Systems

SPIFFE defines a workload identity model typically expressed using SPIFFE IDs and SVIDs. SPIRE is an implementation that attests workloads and issues SVIDs. Equivalent systems may provide workload identities via certificates or tokens.

When adopting them, manage trust domains, registration entries, selectors, attestation, rotation, and trust bundles. Avoid issuing a broad shared identity to all workloads in a namespace when each service has distinct responsibilities.

## 4. Mutual TLS and Certificate Trust

Mutual TLS (mTLS) allows both client and server to verify each other's certificates during the TLS handshake. It protects the transport channel and authenticates peer identity at the transport layer.

### 4.1. mTLS Flow

~~~mermaid
sequenceDiagram
    participant A as Caller service
    participant B as Callee service
    participant CA as Trust authority
    A->>CA: Request workload certificate
    CA-->>A: Short-lived client certificate
    B->>CA: Obtain server certificate
    CA-->>B: Server certificate
    A->>B: TLS ClientHello
    B-->>A: Server certificate and proof
    A->>B: Client certificate and proof
    Note over A,B: Both parties verify peer certificates and identity
    A->>B: Authenticated application request
    B->>B: Apply authorization policy
~~~

mTLS secures the channel and verifies peer identity. The service still requires application-layer authorization.

### 4.2. Certificate Validation

Verify:

- Certificate chain up to an approved trust anchor.
- SAN/URI identity matching the expected service.
- Certificate validity period.
- Appropriate Key Usage and Extended Key Usage.
- Handling of revocations or trust bundle updates.
- Rejection of certificates from untrusted CAs by both server and client.
- Non-disruptive rotation across services.
- Storage of private keys in appropriate secure storage or HSMs.

Do not check only whether a certificate has a valid signature. Verify that the identity and intended usage match the service relationship.

### 4.3. Trust Bundles and CA Lifecycle

Organizations may maintain separate trust domains or CAs for different environments. Segregate trust bundles by environment and purpose. If a CA is compromised, have a procedure to revoke, re-issue certificates, and distribute updated trust bundles. Avoid letting a single root CA issue every identity across the entire organization unnecessarily.

## 5. Token-Based Service Authentication

OAuth 2.0 client credentials or workload identity federation are commonly used to issue access tokens for service-to-service requests. Tokens must be scoped to specific destinations and actions.

### 5.1. Token Validation

The callee must verify:

- Signature or introspection result.
- Issuer.
- Audience.
- Expiry and `not-before` claims.
- Scope/role.
- Subject/client identity.
- Token type and intended use.
- Tenant/resource binding where applicable.
- Revocation or policy version where supported.

Never decode a JWT and trust its claims without verifying the signature. Decoding does not verify authenticity. Never accept tokens whose audience targets another service.

### 5.2. Audience Restriction

Audience restricts a token to a specific resource server. If a token issued for the inventory service is accepted by the payment service, token substitution or confused deputy attacks can occur. Each service should require its own audience and reject tokens issued for other APIs.

### 5.3. Scopes and Permissions

Scopes should reflect specific actions, such as:

- `inventory.read`
- `order.status.update`
- `payment.authorize`
- `document.metadata.read`

Scopes must align with resource and tenant policies. Broad scopes such as `admin:*` expand the blast radius. Never grant system-wide read and write permissions to a service that needs only a single narrow action.

### 5.4. Token Exchange and Delegation

When service A calls B on behalf of a user, distinguish:

- A calling B with A's own identity.
- A calling B with delegated user context.
- A forwarding an original user token.
- A exchanging a token via token exchange to mint a token intended for B.

Avoid forwarding raw user tokens across multiple services unnecessarily. Token exchange should preserve the actor chain, subject, audience, scope, and expiration. The callee must know both the calling service and the user subject when policies depend on both.

## 6. Authentication vs. Authorization

Authentication verifies which service is calling. Authorization determines what that service is allowed to do.

For example, the inventory service may authenticate the order service via mTLS. That does not automatically authorize the order service to delete all inventory items. Policy should permit specific actions, such as reading stock status for SKUs belonging to an active order.

### 6.1. Authorization Dimensions

- Principal: service identity and delegated user if present.
- Action: read, write, approve, publish, delete.
- Resource: object, collection, tenant, topic, database.
- Context: environment, request purpose, time, risk.
- Relationship: service owner, workload group, tenant membership.
- Data classification: public, internal, confidential, restricted.

### 6.2. Policy Enforcement Point

Enforce authorization at the destination service or a policy enforcement point trusted by it. A gateway may perform coarse-grained checks, but it should not replace object-level authorization at the callee.

### 6.3. Default-Deny

If identity is unclear, the token is invalid, policy lookup fails, or resource scope mismatches, deny the request. Never fall back to anonymous or implicit internal trust just to keep traffic flowing.

## 7. Service Mesh

A service mesh can provide mTLS, service identity, traffic policies, telemetry, and retries. It reduces the need to re-implement certain controls in every service, but it does not replace application authorization.

### 7.1. Mesh Controls

- Strict mTLS mode where appropriate.
- Workload-based service identity.
- AuthorizationPolicy by principal, namespace, method, and path.
- Egress gateways for external traffic.
- Automated certificate rotation.
- Telemetry and access logs.
- Tested policy rollouts.
- Hardened and audited control plane.

### 7.2. Mesh Bypass

Review:

- Can workloads reach the application port directly?
- Can sidecars be bypassed via `hostNetwork` or excluded ports?
- Can nodes or hosts call the service without traversing the mesh?
- Does an external load balancer route directly to pods?
- Are policies applied across all namespaces and workloads?
- Does the service expose secondary listeners unprotected by the mesh?

If a service relies on the mesh to authenticate callers, ensure every path to its listeners falls inside that trust model. Never assume the mere presence of a sidecar protects all traffic.

### 7.3. Application Authorization Remains Necessary

Mesh policies may allow the order service to call the inventory service, yet the application still must check SKUs, tenants, and business actions. A mesh rarely possesses full object-level context to make every authorization decision.

## 8. Service Trust Across Message Brokers and Event Buses

Asynchronous communication has different trust boundaries than synchronous request-response. A producer sends a message, the broker stores/forwards it, and a consumer processes it later. Both producer identity and message provenance must be protected.

### 8.1. Producer and Consumer Identity

- Authenticate producers to the broker.
- Authenticate consumers and restrict topics/queues.
- Separate publish and consume permissions.
- Scope topics by business domain.
- Use TLS/mTLS or broker-native identity mechanisms.
- Never embed shared broker admin credentials in applications.
- Audit ACLs and topic configurations.

### 8.2. Message Integrity and Provenance

Messages should carry schema/version, event ID, producer identity, or appropriate provenance metadata. If messages traverse multiple brokers or bridges, define trust boundaries and preserve origin metadata. Never trust headers self-asserted by unauthenticated producers.

### 8.3. Replay and Duplicates

Messages can be redelivered, consumers can retry, and events can be replayed. Apply event IDs, idempotency, timestamps/expiry, or sequence policies as appropriate. Never assume broker delivery is strictly once end-to-end across all systems.

### 8.4. Consumer Authorization

Consumers must verify that messages belong to authorized topics and producers. Never trigger sensitive side effects based solely on payload content. If an event alters permissions or transactions, verify provenance, schema, signatures if required, and business invariants.

## 9. Third-Party and External Services

External services do not reside within the same trust domain. A valid API key or TLS connection does not prove a vendor handles data according to your intended purpose.

### 9.1. Vendor Trust Review

- Vendor identity and security contact.
- API endpoints and domain ownership.
- Data processing purpose.
- Data classification and residency.
- Subprocessors and onward transfers.
- Authentication and authorization model.
- Credential rotation and revocation.
- Incident notification.
- Availability, retries, and rate limits.
- Logging, audit, and support access.
- Contract, retention, and deletion terms.

### 9.2. External API Controls

- Egress allowlist or proxy.
- TLS certificate validation.
- Token scopes and quotas.
- Request signing if required by protocol.
- Timeouts and response size limits.
- Response schema validation.
- Disabling redirects to arbitrary hosts.
- Avoiding secrets or PII in URLs.
- Redacting request/response logs.
- Circuit breakers and retry budgets.

### 9.3. Webhook Trust

Inbound webhooks must verify signatures against the raw body using the vendor-specified algorithm, along with timestamps and replay protection. Never rely solely on source IP or `User-Agent`. Webhook secrets must be unique per endpoint/environment and rotated regularly.

## 10. Trust Transitivity and Confused Deputy

Trust transitivity occurs when a service trusted by another service passes that trust onward without independent verification. A confused deputy occurs when a privileged service is tricked by a caller into exercising its own authority for actions the caller is not permitted to perform.

### 10.1. Confused Deputy Example

A reporting service holds permissions to read data across multiple tenants. A user calls the reporting API and supplies a tenant ID in the request. If the service uses its own broad credentials without checking whether the user has access to that tenant, it becomes a confused deputy and exposes unauthorized data.

### 10.2. Delegation Controls

- Distinguish between the actor service and the user subject.
- Restrict token audience and scope.
- Never substitute service credentials for user permissions without explicit policy.
- Verify tenant/resource relationships at the callee.
- Record delegation chains and approvals.
- Never trust caller-supplied tenant IDs or roles.
- Scope service identities to required resources and actions.
- Avoid purposeless token forwarding.

### 10.3. Trust Chains

For a chain A → B → C, determine:

- Does B call C using B's identity or A's delegated identity?
- Does C need to know the original actor?
- Which scopes are preserved?
- Is the token's audience scoped to C?
- Can B escalate A's permissions?
- Can audits trace A → B → C?

Never automatically propagate all of A's permissions to C merely because A is permitted to call B.

## 11. Endpoint Discovery, DNS, and Network Trust

Service discovery locates endpoints for connections. Endpoints may shift due to autoscaling, failover, DNS, load balancers, or deployments. Both discovery and connection establishment must be protected.

### 11.1. DNS and Service Registry

- Restrict who can register or update services.
- Verify registry sources and authentication.
- Monitor DNS record changes and ownership.
- Never treat hostnames as identity.
- Match certificate identities to expected service names/trust domains.
- Detect endpoint changes occurring outside deployments.
- Protect internal DNS and split-horizon configurations.

### 11.2. Egress Control

Services should connect only to required dependencies. Restrict egress by domain/service, port, and protocol. Use egress gateways/proxies where appropriate. Monitor DNS lookups and new outbound destinations.

### 11.3. SSRF and Metadata Services

If a service accepts URLs from users or other services, it may be abused to call internal services, metadata endpoints, or management APIs. Validate destinations, block private/link-local/metadata ranges per policy, handle redirects safely, and enforce egress restrictions. Never give a service broader metadata credential permissions than its use case requires.

### 11.4. Network Segmentation

Separate management planes, data planes, and public ingress. Network segmentation reduces reachability but does not replace service authentication. Workloads inside the same subnet must still prove their identity.

## 12. Credential and Key Lifecycle

Service trust relies on certificates, tokens, API keys, or secrets. Issuance, storage, rotation, and revocation must all be managed.

### 12.1. Key Management

- Use approved CAs or identity providers.
- Never embed private keys in source code or container images.
- Store keys in secure storage/HSMs as required.
- Segregate keys by service and environment.
- Use short-lived certificates/tokens.
- Rotate according to policy and upon compromise.
- Revoke identities immediately when workloads are deleted or suspected of compromise.
- Audit issuance, renewal, and revocation.

### 12.2. Asynchronous Rotation

During certificate rotation, callers and callees may update at different times. Support a controlled overlap window, but do not keep old certificates active too long. Track active certificate versions and revoke outdated ones promptly.

### 12.3. Secret Bootstrapping

Bootstrap secrets should be single-use or time-limited. Once a workload acquires its operational identity, revoke the bootstrap secret. Never leave bootstrap credentials with long-lived administrative rights.

## 13. Data Flows and Data Protection

Trusted services frequently exchange sensitive data. Each trust relationship must define data types and handling controls.

Record:

- Data source and destination.
- Data category/classification.
- Purpose and legal/business basis.
- Required fields.
- Encryption in transit and at rest.
- Retention and deletion.
- Redaction/tokenization.
- Region/residency.
- Downstream services and subprocessors.
- Error/log/trace exposure.

### 13.1. Data Minimization

Transmit only fields required for the use case. Do not pass full user objects, credentials, or internal metadata to services that do not need them. If a service only needs to know whether a user is eligible, send a boolean decision or minimal attribute rather than the full profile.

### 13.2. Response Trust

Responses from other services remain untrusted inputs to business logic. Validate schemas, ranges, enums, and invariants. Handle timeouts, malformed responses, duplicates, stale data, and unexpected statuses. Never use an external service's response to directly execute privileged commands without validation.

### 13.3. Logs and Traces

Distributed tracing can capture headers, user IDs, tokens, or payloads inside span attributes. Redact secrets, PII, and sensitive request bodies. Use correlation IDs free of credentials and control who can view traces.

## 14. Resilience and Trust Failures

An unavailable dependency can drive applications toward unsafe fallbacks.

Define:

- Timeouts and deadlines.
- Retry counts, backoff, and jitter.
- Circuit breakers.
- Idempotency keys.
- Queueing and dead-letter queues.
- Stale data policies.
- Fail-open vs. fail-closed decisions.
- Fallback identities and authorization behavior.
- Error responses and sensitive detail suppression.
- Dependency health checks and alerts.

For authorization, payment, identity, or secret services, never automatically fail-open when a policy service errors if doing so could permit privilege escalation. Define failure behavior based on risk and business continuity, backed by dedicated emergency procedures.

## 15. Logging, Audit, and Monitoring

Service-to-service audits must answer who called whom, using which identity, for which action, touching which data or resource, and with what outcome.

### 15.1. Event Fields

- Timestamp and event ID.
- Caller service principal.
- Callee service ID.
- Issuer, audience, and authentication method.
- Action, scope, and minimized/redacted resource identifier.
- Request/correlation/trace ID.
- Source workload/namespace/environment.
- Policy decision and reason.
- Token/certificate key ID (never log secrets).
- Response status, latency, and retry count.
- Delegated user/actor chain if present.
- Egress destination or broker topic where relevant.

### 15.2. Detection Signals

| Signal | What to Investigate |
|---|---|
| Unknown workload identity | New service or spoofed identity |
| Certificate from CA outside trust domain | Misconfigured trust settings |
| Token audience mismatch | Token substitution or client misconfiguration |
| Service calling out-of-scope action | Privilege misuse |
| New caller appearing in service graph | Dependency or endpoint drift |
| Direct backend traffic bypassing mesh/gateway | Trust boundary bypass |
| Egress to new domain | Endpoint substitution or exfiltration |
| Service account used outside baseline | Credential compromise |
| Message from unauthorized producer | Broker ACL or provenance failure |
| Abnormal spike in token exchanges | Delegation abuse |
| Old certificate still in use | Rotation/revocation gap |
| Authorization service failing open | Policy enforcement weakness |

### 15.3. Metrics

Track request volume by service ID, action, environment, and outcome. Never use tokens or raw user identifiers as metric labels. Use access-controlled logs/traces for investigation.

## 16. Testing Trusted Services Within Approved Scope

Testing must use designated test services, identities, and resources. Never spoof production services, test third-party certificates, or probe out-of-scope endpoints.

### 16.1. Identity Tests

- Services lacking certificates/tokens are rejected.
- Expired or revoked certificates are rejected.
- Certificates from untrusted CAs are rejected.
- Tokens with wrong issuer, audience, or signature are rejected.
- Workload identities belonging to other services are rejected.
- Revoked identities cannot establish new connections per policy.

### 16.2. Authorization Tests

- Services can invoke only granted actions.
- Narrowly scoped tokens cannot call other actions.
- Services cannot access other tenants or resources.
- User delegation preserves the actor chain and scope.
- Callers cannot inject arbitrary roles or tenants.
- Policy lookup failures enforce the designed fail-safe behavior.

### 16.3. Network and Endpoint Tests

- Direct backend access bypassing approved entry points is blocked.
- Egress reaches only approved endpoints.
- DNS/service registry updates are audited.
- TLS validation fails on invalid certificates.
- Redirects cannot lead to hosts outside the allowlist.
- SSRF tests use simulated internal URLs in an isolated environment.

### 16.4. Broker Tests

- Unauthorized producers are denied publish access.
- Consumers can read only granted topics.
- Malformed messages or unsupported schema versions are quarantined.
- Duplicates/replays are handled per idempotency policy.
- Message provenance is preserved across bridges as designed.

### 16.5. Rotation and Incident Tests

- New certificates/tokens are issued and adopted.
- Old credentials are revoked after the overlap window.
- Deleting a workload revokes its identity.
- Anomalous egress or callers trigger alerts.
- Incident response can trace caller, callee, and downstream flows.

### 16.6. Stop Conditions

Halt testing if requests touch out-of-scope services or tenants, cause real side effects, expose unauthorized sensitive data, alter production trust policies, or disrupt brokers/control planes. Record service ID, test identity, audience, action, endpoint, correlation ID, and timestamp; never store secrets or private keys. Report to the designated contact per Rules of Engagement.

## 17. Responding to a Compromised Trusted Service

When a service identity or workload is compromised, identify all trust relationships that could be abused.

### 17.1. Containment

1. Identify the service principal, workload, environment, and credentials.
2. Isolate the workload or block traffic per incident policy.
3. Revoke certificates, tokens, keys, or service accounts.
4. Block related egress and sensitive actions.
5. Preserve audit, trace, broker, and network evidence.
6. Inspect token exchanges and delegated access.
7. Do not delete workloads or logs before preserving evidence.

### 17.2. Scope Analysis

- List all services the workload called.
- Identify accessed actions and resources.
- Find issued or exchanged tokens/certificates.
- Identify published messages and consumers that processed them.
- Check accessible secrets and data stores.
- Look for lateral movement or privilege expansion.
- Identify affected tenants/customers.
- Inspect trust policy, service registry, and DNS changes.

### 17.3. Recovery

- Rebuild workloads from clean images.
- Issue fresh identities and credentials.
- Revoke all potentially exposed credentials.
- Tighten scopes and update authorization policies.
- Revalidate trust relationships at both caller and callee.
- Replay/reconcile messages per idempotency policy if needed.
- Monitor egress, token usage, and the service graph.
- Update inventories, threat models, and incident records.

## 18. Example: Service-to-Service Trust Policy

An order service needs to read inventory and request payment authorization. It does not need permission to modify inventory or administer the payment provider.

~~~yaml
service_trust:
  caller:
    service_id: order-service
    environment: production
    identity:
      type: workload_certificate
      trust_domain: platform.example
  callee:
    service_id: inventory-service
    audience: inventory-api
    endpoint: inventory.internal.example
    protocol: https
    mtls: required
  authorization:
    allowed_actions:
      - inventory.availability.read
    resource_scope: order_items_only
    tenant_binding: required
    default: deny
  data:
    allowed_fields:
      - sku
      - quantity
    prohibited_fields:
      - payment_secret
      - customer_auth_token
  network:
    egress_destination: inventory-service
    direct_public_access: denied
  credential:
    lifetime: short_lived
    rotation: managed
    revocation: required
  observability:
    audit: required
    trace: enabled
    secret_redaction: required
  owner: commerce-platform
~~~

These fields are reference metadata rather than a standard schema for a service mesh or authorization engine. Map them to actual workload identity providers, certificate authorities, API policies, network controls, and telemetry.

### 18.1. Request Flow

1. The order service receives an authenticated and user-authorized request.
2. Workload identity supplies a certificate/token for the inventory service.
3. The inventory service verifies issuer, audience, expiry, and identity.
4. Authorization checks the action and resource scope.
5. Inventory returns only the required fields.
6. The order service validates the response and continues the business flow.
7. Audit/trace logs record caller, callee, action, and outcome.
8. Payment calls use a distinct identity and audience with different permissions.

The order service must never reuse an inventory-scoped token to call the payment API. Nor should it forward full user privileges to inventory when the use case only requires checking availability.

## 19. Common Mistakes

**Trusting services because they sit on the internal network.** Internal workloads can be compromised. Verify identity and authorization at each service.

**Using mTLS alone and skipping authorization.** A valid certificate does not authorize every action. Enforce permissions and resource checks.

**Sharing one service account across multiple workloads.** Prevents per-service isolation or revocation. Separate identities per workload and purpose.

**Not restricting token audiences.** Tokens may be replayed against other services. Every resource server must validate audience.

**Forwarding user tokens across every hop.** Increases exposure and privilege creep. Use scoped token exchange/delegation where needed.

**Trusting DNS/service names as identity.** Endpoints can be altered. Verify certificate or token identities.

**Relying on the gateway as the sole barrier.** Direct backend paths can bypass it. Enforce policy at the callee and restrict network access.

**Treating a service mesh as a replacement for application authorization.** Meshes lack full object and business context. Enforce permissions inside the target service.

**Sharing API keys across environments.** One leaked key impacts multiple workloads. Separate credentials per service and environment.

**Leaving message brokers unprotected.** Rogue producers can inject malicious events. Authenticate producers, enforce topic ACLs, and check provenance.

**Trusting responses from other services.** Internal or vendor services can return malformed or malicious data. Validate schemas and business invariants.

**Retrying infinitely on dependency failures.** Can cause overload or duplicate side effects. Use timeouts, retry budgets, idempotency, and circuit breakers.

**Failing to revoke trust when workloads are deleted.** Certificates or tokens may remain valid. Automate identity revocation and ACL cleanup.

## 20. Trusted Service Review Process

A review cycle can follow this sequence:

1. List services, workloads, brokers, external APIs, and owners.
2. Draw the service graph and data flows by caller/callee.
3. Identify trust boundaries, data classifications, and business purposes.
4. Record identity issuers, certificates/tokens, audiences, and expirations.
5. Inspect mTLS/TLS, trust bundles, DNS, and service registries.
6. Review authorization across actions, resources, tenants, and delegation.
7. Check service accounts, secrets, JIT identities, and rotation.
8. Review gateways, service meshes, direct backend paths, egress, and SSRF controls.
9. Check broker producer/consumer ACLs, provenance, and replay handling.
10. Evaluate third-party services, webhooks, data processing, and subprocessors.
11. Verify audit logging, tracing, alerting, and incident containment.
12. Test invalid identities, wrong audiences, scope mismatches, direct paths, and replays in scope.
13. Narrow permissions, rotate/revoke credentials, and update trust contracts.
14. Update the service inventory whenever endpoints, identities, data flows, or owners change.

Every trust relationship should document caller, callee, purpose, identity, action, resource scope, data, endpoint, owner, and evidence. When the service graph is linked to identity providers, policies, network telemetry, and audits, organizations can detect rogue services, trust drift, and privilege escalation paths before incidents spread across systems.

## Conclusion

A trusted service is a scoped trust relationship between workloads established through verifiable identity and explicit authorization. Network location, hostnames, or valid certificates do not implicitly grant access to all resources. Defense requires a complete inventory, dedicated workload identities, mTLS or audience-restricted tokens, action- and resource-level permissions, delegation controls, broker ACLs, egress restrictions, credential lifecycle management, and independent auditing. Testing must verify both identity and permissions, direct backend paths, replay resistance, and trust transitivity. When each service-to-service relationship has clear ownership, purpose, and policy, organizations can contain lateral movement and limit the blast radius when any workload is compromised.
