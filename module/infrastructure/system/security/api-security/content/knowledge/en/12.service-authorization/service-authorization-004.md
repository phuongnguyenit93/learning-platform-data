# mTLS, Workload Identity, and Policy Binding

In a multi-service system, requests do not come solely from users. `orders-api` may call `payment-api`, `report-worker` may read data from `storage-api`, and a Kubernetes workload may call a secrets management service. Services need to know exactly which workload is connecting, and then decide what that workload is allowed to do.

**mTLS authenticates identity at the connection layer; workload identity represents the stable identity of a workload; policy binding links that verified identity to permitted actions and resources.** These three parts work together to protect service-to-service communication. Merely enabling mTLS is not enough to grant access to every endpoint.

For example, `invoice-worker` needs to read payment status from `billing-api`. The system can issue the workload a certificate with the identity `spiffe://prod.example/ns/finance/sa/invoice-worker`. Upon connecting over mTLS, `billing-api` verifies the certificate and identifies the workload. Policy then permits that identity to call `payment:read` within the needed scope while denying actions like `payment:refund` or `user:disable`.

## 1. Why Do Services Need Distinct Identities?

In distributed architectures, a service often calls many other services. If all services share a single API key or technical account, the system struggles to tell which component actually originated a request. When one workload is compromised, an attacker can use that shared credential to access other services broadly.

Each workload should have its own identity, issued by a trusted source and with a clearly managed lifecycle. This identity lets the system:

- Identify the calling workload without relying on hostnames or self-declared headers.
- Apply least privilege by service, namespace, environment, and purpose.
- Revoke or rotate credentials for one workload without replacing credentials for every service.
- Record audit trails per specific calling source and detect anomalous workload behavior.
- Bind access to deployment state or attributes verified by the platform.

### 1.1. Distinguishing User Identity and Workload Identity

User identity represents an end user. Workload identity represents a running application or process, such as a service, pod, virtual machine, job, or function.

| Identity | Example | Question Answered |
|---|---|---|
| User identity | `user-42` | Who is using the application? |
| Client identity | `mobile-app` | Which client application is sending the request? |
| Workload identity | `spiffe://prod.example/ns/payments/sa/settlement-worker` | Which workload is making the connection? |
| Host identity | `vm-183` or machine certificate | Which host or node is connecting? |

A request can carry both a workload identity and a user context. For instance, `orders-api` receives Alice's request and calls `payment-api` to create a transaction. `payment-api` needs to know the direct caller is `orders-api`; if business logic requires checking the initiator, it also needs an authorized and verified user context. Do not replace workload identity with an `X-User-Id` header added by the calling service.

### 1.2. Authentication and Authorization Remain Two Separate Decisions

mTLS proves that the peer possesses the private key corresponding to a certificate issued by a trusted CA. It does not by itself answer which database tables the peer may read, which actions it may invoke, or which tenants it may access.

```text
TLS Connection
    |
    v
Verify peer certificate
    |
    v
Principal = verified workload identity
    |
    v
Policy binding: principal + action + resource + context
    |
    +---- ALLOW: process request
    |
    +---- DENY: reject request
```

If every certificate issued by an internal CA is permitted to call every API, the system has turned connection authentication into global authorization. That approach creates an overly broad trust scope and undermines the value of workload identity.

## 2. How Does mTLS Work?

Standard TLS lets the client verify the server via the server's certificate. With mutual TLS (mTLS), the server also requires the client to present a certificate to verify client identity during the handshake.

In an mTLS connection:

1. The client connects to the server and initiates the TLS handshake.
2. The server presents its certificate; the client checks the certificate chain, hostname/SAN, expiration, and trust anchor.
3. The server requests a client certificate according to configuration.
4. The client presents its certificate and proves possession of the private key via a signature in the handshake.
5. The server verifies the certificate chain, expiration, intended key usage, identity, and trust conditions.
6. Once the handshake succeeds, both sides have an encrypted TLS channel and the server can map the verified certificate to a workload principal.

```mermaid
sequenceDiagram
    participant A as orders-api (client)
    participant B as payment-api (server)
    participant CA as Workload CA / Trust Bundle
    A->>B: ClientHello
    B-->>A: Server certificate + client certificate request
    A->>CA: Check chain, SAN, validity, and trust
    A-->>B: Client certificate + proof of private key
    B->>CA: Verify client chain and identity
    B-->>A: Handshake complete
    A->>B: HTTP request over TLS channel
    B->>B: Map identity and evaluate policy
    B-->>A: Response or rejection
```

A certificate is not just a file to send. The private key must remain secret and the client must prove possession of that key. A copied certificate without the corresponding private key is insufficient to complete an mTLS handshake.

### 2.1. Certificate Chains and Trust Anchors

Certificates are typically signed by an intermediate CA, which in turn is signed by a root CA. The server validates the chain up to a configured trust anchor. A validly signed certificate does not mean every system must trust it; a peer is trusted only when its chain leads to a CA in the trust bundle appropriate for the environment and connection purpose.

Separate trust domains or CAs for production, staging, and development. Avoid configuring one shared root CA across all environments if doing so would allow a dev certificate to be accepted in production.

### 2.2. Verifying Identity in Certificates

A certificate can hold identity in its Subject Alternative Name (SAN). For workload identity, a URI SAN is often well suited to represent a structured identifier. Example:

```text
spiffe://prod.example/ns/finance/sa/invoice-worker
```

This identifier can encode the trust domain, namespace, and service account. The server should match the exact URI SAN per configured policy, rather than only checking that the certificate was signed by an internal CA.

Do not rely on the Common Name (CN) as a modern workload identification mechanism. Modern clients/servers should verify identities via SANs and appropriate certificate profiles. Likewise, do not arbitrarily parse subject strings and derive permissions from a substring without clear canonicalization rules.

### 2.3. What Does mTLS Protect?

mTLS provides:

- Mutual authentication at the TLS layer between client and server.
- Encryption and data integrity protection on the connection.
- Proof that the peer holds the private key matching an accepted certificate.
- A foundation for mapping a certificate to a workload principal.

mTLS does not by itself provide:

- Permission to call every endpoint or every action.
- Permission to access every object or tenant.
- Authentication of the end user standing behind a service.
- Protection against a legitimate service that has been compromised.
- Request protection after TLS termination if data is handled or forwarded insecurely.

## 3. What Is Workload Identity?

Workload identity is the identity issued to a running application or workload so other systems can verify it without relying on shared static credentials. The identity should be bound to a specific workload, have a clear issuer or trust domain, and support issuance/revocation.

A workload may run on Kubernetes, VMs, container platforms, serverless runtimes, or cloud infrastructure. How the running workload is attested varies by platform, but the common goal is deriving identity from evidence trusted by the platform.

### 3.1. SPIFFE and SPIRE

SPIFFE (Secure Production Identity Framework For Everyone) defines an identity model for workloads. A SPIFFE ID typically takes a URI form:

```text
spiffe://trust-domain/workload-path
```

Examples:

```text
spiffe://prod.example/ns/orders/sa/orders-api
spiffe://prod.example/ns/payments/sa/payment-worker
spiffe://prod.example/ns/reports/sa/report-exporter
```

The trust domain identifies the identity-management domain. The path identifies the workload per organizational convention. A SPIFFE ID carries no inherent permissions; it is a verified principal name. Permissions must be granted in separate policies.

SPIRE is an implementation of SPIFFE that performs node/workload attestation and issues SVIDs. In a typical deployment:

- SPIRE Server manages the trust domain, registration entries, CA, and issuance of identity material.
- SPIRE Agent runs on each node, verifying nodes and workloads via attestation mechanisms.
- Workloads retrieve SVIDs and trust bundles via the Workload API.
- X.509-SVIDs can be used for mTLS; JWT-SVIDs can be used to authenticate workloads in certain protocols/token flows.

X.509-SVIDs are typically suited to mTLS because they carry a certificate and public key. A JWT-SVID is a signed token usable as a bearer credential; it must be verified for issuer, audience, expiration, and matching profile. The two types are not interchangeable in every protocol.

### 3.2. Workload Attestation

Before issuing an identity, the system must verify that the workload is genuinely authorized to receive that identity. This is workload attestation.

Depending on the platform, evidence may include:

- Node or VM belonging to a registered cloud account/project/subscription.
- Kubernetes workload running in an authorized cluster and namespace.
- Service account, pod attributes, or workload selectors matching registration policy.
- Image digest, runtime identity, or platform-provided verified metadata.
- A workload agent or platform identity proving execution on a trusted node.

Never issue certificates just because a caller self-declares `namespace=payments` or sends `X-Service-Name: payment-api`. Those values can be spoofed. Attestation must rely on evidence the issuer can verify, such as a verified service account token, protected metadata service, or established node identity.

### 3.3. Workload Identity on Cloud Platforms

Cloud providers typically offer workload identity mechanisms, such as IAM roles/service accounts attached to VMs, Kubernetes workload identity federation, or identities for serverless functions. Workloads can use short-lived platform-issued credentials or exchange their identity for tokens targeting downstream services.

Key principles:

- Bind identities to specific workloads and grant only required roles.
- Prefer short-lived credentials over static access keys stored in images or environment files.
- Verify issuer, audience, and subject of federation tokens.
- Do not trust metadata or token endpoints if workloads are vulnerable to SSRF toward them; protect metadata services and restrict privileges of issued identities.
- Distinguish node identity from workload identity. If every pod shares a broad node role, compromising one pod can widen access.

Cloud workload identity and SPIFFE can coexist. For example, the cloud platform verifies the workload and then issues a SPIFFE SVID for service-to-service mTLS. What matters is that the trust chain from runtime evidence to the final identity is explicit.

## 4. Workload Certificate Provisioning and Lifecycle

Workload certificates should be automatically provisioned, appropriately short-lived, and rotated before expiration. The provisioning flow typically involves:

1. The workload starts in a managed environment.
2. An agent or workload identity provider verifies the node/workload via attestation.
3. The workload generates a private key in a controlled location; prefer keys that never leave the workload or protecting agent.
4. The workload sends a CSR or SVID request over an authenticated Workload API channel.
5. The CA checks registration/policy and signs a certificate with the specified SPIFFE ID or SAN.
6. The workload uses the certificate and private key for mTLS.
7. The agent automatically renews the certificate before expiration and distributes the new material securely.

```mermaid
flowchart TD
    W[Workload starts] --> AT[Node/workload attestation]
    AT -->|Valid| REG[Check registration and trust domain]
    AT -->|Invalid| DENY[Deny identity issuance]
    REG --> KEY[Generate or obtain private key securely]
    KEY --> CSR[CSR / SVID request]
    CSR --> CA[Workload CA signs certificate]
    CA --> SVID[Distribute X.509-SVID + trust bundle]
    SVID --> MTLS[Establish mTLS]
    MTLS --> ROT[Automatic renewal / rotation]
    ROT --> MTLS
```

### 4.1. Private Keys Must Be Protected

The private key is the most critical proof in mTLS. If multiple workloads share a single private key, the system loses the ability to distinguish individual workloads and struggles to revoke them individually.

Best practices:

- Generate distinct keys per workload or identity instance according to the chosen profile.
- Restrict key read permissions in filesystems, volumes, or process memory.
- Use hardware-backed keys or KMS/HSM when high assurance is required and supported by the platform.
- Never place private keys in container images, source code, repositories, or logs.
- Never share keys across dev, staging, and production.
- Destroy keys when a workload is retired or an identity is revoked.

### 4.2. Certificate Rotation and Lifetimes

Long-lived certificates widen the window during which copied credentials can be abused. Short-lived certificates shrink the risk window but require reliable issuance, refresh, and synchronization mechanisms.

Rotation should include an overlap window so workloads can switch to new certificates without dropping connections. Servers must trust the CA/trust bundle during transitions; old certificates should be retired only after workloads have rotated and existing connections are handled per policy.

Do not set a single lifetime for every system. Lifetimes should reflect renewal capability, CA load, risk level, network stability, and long-lived connection handling. Alert before certificates approach expiration and test rotation under realistic load.

### 4.3. Revocation and Compromise Handling

When a workload is compromised or a private key is exposed, there must be a way to prevent the identity from remaining accepted. Options include certificate revocation lists (CRL), OCSP, denylists by serial/SPIFFE ID, removing registration entries, rotating trust bundles, or shortening certificate lifetimes. Applicability depends on the PKI and service mesh.

Short-lived certificates bound credential lifetime but do not replace incident response. If a workload is actively compromised, isolate it, block its traffic, revoke its identity, and investigate already-accepted requests.

## 5. Policy Binding: Linking Workload Identity to Permissions

After mTLS verifies the peer, the server maps that identity to a principal and evaluates policy. Policy binding is the set of rules tying a verified identity to specific allowed actions, resources, and contexts.

Example:

```text
Principal:
  spiffe://prod.example/ns/finance/sa/invoice-worker

Allowed actions:
  payment:read

Resources:
  payment-status in tenant assigned to finance workflow

Conditions:
  environment = production
  certificate trust domain = prod.example
  request audience = billing-api
```

Bindings must not rely solely on a generic service name string like `worker` or `backend`. Identities must be fully qualified within their trust domain and environment. If staging and production both use the name `invoice-worker`, policies must distinguish the two principals.

### 5.1. The PEP, PDP, and PIP Model

A common way to structure authorization includes:

- **PEP (Policy Enforcement Point):** enforces policy, usually at an API gateway, middleware, or business service. The PEP blocks requests unless given an allow decision.
- **PDP (Policy Decision Point):** evaluates policy and returns `ALLOW` or `DENY`.
- **PIP (Policy Information Point):** supplies required attributes such as workload identity, tenant, resource metadata, business state, or relationships.

```mermaid
flowchart LR
    C[Service caller] -->|mTLS + request| PEP[PEP: API / middleware]
    PEP -->|principal, action, resource, context| PDP[PDP: Policy engine]
    PIP[PIP: Identity / resource / tenant data] --> PDP
    PDP -->|ALLOW / DENY| PEP
    PEP -->|ALLOW| S[Business service]
    PEP -->|DENY| R[403 / 404]
```

The PEP must apply decisions before side effects occur. If the PDP is unavailable, sensitive endpoints should fail closed; never allow requests automatically due to policy service timeouts. For high-availability systems, policy snapshots or short-TTL decision caches may be used, provided invalidation rules and revocation latency bounds are enforced.

### 5.2. Example Policy Binding by SPIFFE ID

Illustrative policy:

```yaml
principals:
  - id: "spiffe://prod.example/ns/finance/sa/invoice-worker"
    permissions:
      - action: "payment:read"
        resource: "billing/payment-status/*"
      - action: "invoice:status:update"
        resource: "finance/invoices/assigned"

  - id: "spiffe://prod.example/ns/reports/sa/report-exporter"
    permissions:
      - action: "report:read"
        resource: "reports/approved"
```

This is a descriptive example, not a standard schema of SPIFFE or a specific policy engine. In implementation, explicitly define principal matching, wildcards, resources, deny precedence, and context. Avoid broad wildcards like `spiffe://prod.example/*` that could grant access to every workload in a trust domain.

### 5.3. Bindings Must Constrain Actions and Resources

Never assign rules like:

```text
IF certificate is valid THEN allow all requests
```

Instead, policies should constrain:

```text
IF principal == invoice-worker
AND action == payment:read
AND resource belongs to assigned finance scope
AND environment == production
THEN ALLOW
ELSE DENY
```

A workload may need to call multiple APIs without needing every permission on those APIs. Grant permissions per action and resource. For example, `report-exporter` may read approved reports but must not alter payment statuses or create users.

## 6. Safely Mapping Certificates to Principals

When TLS terminates at the service, the framework can provide the verified peer certificate. When TLS terminates at a gateway or sidecar, the backing service may only receive metadata forwarded by the proxy. Both models require clear trust boundaries.

### 6.1. When the Service Terminates mTLS Itself

The service obtains the certificate from the TLS stack and uses the peer identity only after handshake and chain validation succeed. Never parse certificates submitted in request bodies or headers. Never use a certificate not verified by the TLS stack to construct a principal.

Conceptual flow:

```pseudo
peerCertificate = tlsConnection.verifiedPeerCertificate
if peerCertificate is missing:
    rejectConnection

identity = extractAndValidateWorkloadIdentity(peerCertificate.uriSan)
if identity.trustDomain not in configuredTrustDomains:
    rejectConnection

principal = WorkloadPrincipal(identity)
decision = policy.authorize(principal, request.action, request.resource, context)
if decision != ALLOW:
    rejectRequest
```

Extracting URI SANs must follow a defined profile, properly handling multiple SANs, malformed formats, and exact trust domains. Avoid loose regexes for workload identification or treating arbitrary string segments as permissions.

### 6.2. When TLS Terminates at a Gateway or Service Mesh Proxy

If a gateway verifies the certificate and forwards `X-Workload-Identity` to the service, the service may trust that header only when:

- The connection between gateway and service is protected, such as via internal mTLS.
- The service cannot be called directly from untrusted sources to spoof the header.
- The gateway strips client-supplied headers with the same name before writing the verified identity.
- There is a mechanism to verify which gateways/proxies are trusted and which identity assertions are accepted.
- Service policy explicitly knows whether the identity represents the direct peer or an authorized remote caller.

Without these guarantees, a caller could send `X-Workload-Identity: spiffe://prod.example/ns/admin/sa/operator` and impersonate a privileged workload.

### 6.3. TLS Termination Must Not Erase Security Boundaries

In a service mesh, sidecars or proxies may establish mTLS between workloads. Applications behind a proxy must receive verified identities over a channel writable only by the trusted proxy. If a proxy terminates TLS and forwards requests over unprotected HTTP on a shared network, identity and data can be spoofed or eavesdropped downstream.

Use mTLS across all trust boundaries requiring protection, or protect proxy-to-service links with equivalent controls. Document which hops terminate TLS, which hops re-establish TLS, and where authorization is enforced.

## 7. Workload Identity in a Service Mesh

A service mesh can automatically provision certificates, rotate keys, and establish mTLS between workloads. This spares individual applications from implementing PKI plumbing, but does not automatically solve all business policies.

A service mesh typically includes:

- Control plane managing CAs, trust bundles, certificates, and proxy configurations.
- Data plane proxies or sidecars handling connections and mTLS.
- Workload identities assigned to workloads via platform metadata/attestation.
- Authorization policies defining which source identities can call which destination services, ports, or actions.

For example, mesh policy might allow `orders-api` to connect to `payment-api` only on its internal serving port. However, if `payment-api` exposes multiple actions such as reading status, issuing refunds, and updating payment methods, authorization checks at the HTTP method/route/action level or inside the application are still required to distinguish operations.

### 7.1. Network Policies and Authorization Policies Complement Each Other

Network policies restrict which workloads can open connections to which workloads. mTLS verifies peer identity when a connection is established. Authorization policies restrict which actions/resources a principal may use.

| Layer | Control | Example |
|---|---|---|
| Network policy | Network-layer reachability | Only namespace `orders` can connect to ports of `payments` |
| mTLS | Peer identity and channel protection | `orders-api` verifies `payment-api` and vice versa |
| Service authorization | Permitted actions/resources | `orders-api` may only call `payment:read` |
| Business authorization | Business rules | Only transactions belonging to verified orders may be read |

Each layer reduces attack surface for the next, but they should not be collapsed into a single decision. A pod in an allowed namespace does not necessarily hold permission to issue refunds.

## 8. Multi-Service Delegation and Avoiding Confused Deputy

In a call chain `frontend -> orders-api -> payment-api -> ledger-api`, each service needs to know its direct caller. If `payment-api` sees only the certificate of `orders-api`, it authenticates the directly calling service, not necessarily the originating user.

Two common patterns apply:

1. **Service identity:** the service performs actions using its own workload privileges. Policy depends strictly on the workload principal and verified resource context.
2. **Delegated user context:** the service calls on behalf of a user. A verifiable delegation mechanism is required, such as token exchange or access tokens carrying subject/delegation claims per contract; the receiving service must validate issuer, audience, actor, and scope.

Do not pass user IDs via arbitrary headers and trust them. When passing context, bind it to the calling workload or a token signed by a trusted issuer. Nor should an access token issued for `orders-api` be forwarded to `payment-api` if the audience does not permit it.

### 8.1. Confused Deputy

Confused deputy occurs when a service with broad privileges is tricked into exercising its own privileges to perform an action the caller is not allowed to perform. For instance, `report-api` can read all financial data to generate reports. Normal users lack permission to read raw data, yet might submit requests causing `report-api` to generate an arbitrary report and return sensitive data.

To mitigate risk:

- Bind actions and resources to the caller's authorized request, not just the service's broad privileges.
- Check user/delegation permissions when the service acts on behalf of a user.
- Allow only approved report templates, tenants, and data scopes.
- Avoid endpoints accepting arbitrary queries or filters that can expand the service's effective privileges.
- Audit both the workload principal and the verified user/delegation context.

## 9. Policy Binding in Multi-Tenant Environments

Workload identity usually identifies a service, not necessarily the target tenant a request may operate on. A single service can serve many tenants. Therefore, never grant access to all tenants simply because the caller is a legitimate workload.

For instance, `invoice-worker` may be permitted to read payment statuses for tenants included in a job's assignment. Policy must check:

- The verified workload principal holds `payment:read` permission.
- The tenant in the request belongs to the workload's assigned scope.
- The resource actually belongs to that tenant.
- The job or message is signed/verified and carries required context.
- The action fits the business state.

Do not read `tenantId` from a message queue or request body and trust it implicitly. Messages must have verified provenance and permissions; resources must be queried or bound to the tenant server-side.

## 10. Common Misconfigurations

| Mistake | Impact | Remediation |
|---|---|---|
| Allowing any internal certificate to call any API | A compromised workload can move laterally | Bind by exact identity, action, and resource |
| Sharing certificates/private keys across services | Cannot distinguish callers and hard to revoke individually | Issue separate identities/keys per workload or trust boundary |
| Checking CA only without checking SAN/identity | Certificates from other workloads are accepted | Verify URI SAN/trust domain per policy |
| Relying on CN or uncanonicalized name strings | Ambiguous or outdated identity matching | Use SANs and explicit profiles |
| Trusting identity headers from requests | Callers can spoof high-privilege workloads | Trust assertions only from verified proxies over protected channels |
| Granting wildcard permissions across a trust domain | Expands blast radius | Explicit bindings, deny by default |
| Long-lived certificates without rotation | Leaked credentials have a long exploitation window | Short-lived SVIDs/certificates with automated rotation |
| Failing to separate environments | Staging credentials can access production | Separate trust domains/CAs/bindings and resources |
| Mesh protects network only; app skips action checks | Connected callers can invoke sensitive business actions | Add authorization at the service/application layer |
| Allowing requests when PDP fails | Policy outage becomes an auth bypass | Fail closed or use policy cache with strict TTL/invalidation |

## 11. Testing mTLS, Workload Identity, and Policy Binding

Testing should cover handshake, identity mapping, and policy decisions. Verifying only that TLS connections succeed is insufficient.

| Scenario | Expected Result |
|---|---|
| Client presents no certificate when server requires mTLS | Handshake rejected |
| Self-signed certificate or chain outside trust bundle | Rejected |
| Expired or not-yet-valid certificate | Rejected |
| Valid certificate with URI SAN not matching registered workload | Rejected or principal has no permissions |
| Certificate from staging trust domain calling production | Rejected |
| Valid workload calls an action outside its permissions | Authorization denies |
| Valid workload requests an object belonging to another tenant | Object/tenant policy denies |
| Spoofed identity header sent directly | Stripped, rejected, or untrusted |
| Another workload's private key is used | Cannot complete proof-of-possession without matching key |
| Certificate rotation during overlap window | Workload keeps operating and old certificate retires on schedule |
| Revoked certificate | New connections/requests denied per revocation mechanism |
| PDP or identity provider unavailable | Sensitive endpoints fail closed per policy |
| Workload deleted while old certificate remains valid | Registration/revocation prevents identity from remaining accepted |

### 11.1. Negative Authorization Testing

Create two workloads:

```text
spiffe://prod.example/ns/orders/sa/orders-api
spiffe://prod.example/ns/reports/sa/report-exporter
```

Assume `orders-api` is allowed `payment:read`, while `report-exporter` is allowed only `report:read`. Test:

1. `orders-api` calls `payment:read`: allowed.
2. `orders-api` calls `payment:refund`: denied.
3. `report-exporter` calls `payment:read`: denied despite having a valid certificate.
4. `report-exporter` calls `report:read` on an approved report: allowed.
5. Staging workload attempts to impersonate a production identity: handshake or policy fails.

These tests prove that mTLS identifies the workload and policy binding restricts permissions. If every workload with a certificate can invoke every action, authorization is not properly designed.

### 11.2. Rotation and Failure Testing

Test rotating certificates under continuous traffic, restarting pods, temporarily losing connectivity to the CA, and updating trust bundles. Verify that workloads do not stall with expiring certificates, do not keep using old certificates past allowed limits, and do not fail open when unable to renew identity.

Conduct private key compromise drills: isolate the workload, revoke the certificate, update policy/registration, verify new requests are blocked, and review audit logs to determine exposure prior to revocation.

## 12. Logging, Monitoring, and Operations

To investigate service-to-service requests, logs should capture:

- Verified workload principal, trust domain, and issuer/CA.
- Direct peer identity and user/delegation context if present.
- Action, resource type, tenant context, and `ALLOW`/`DENY` outcome.
- Certificate serial or fingerprint suitable for tracing, without logging private keys.
- Request ID, trace ID, destination service, timestamp, and reason code.
- Events for certificate issuance, refresh, rotation, expiration, and revocation.

Never log private keys, bearer tokens, full JWT-SVIDs, or secrets. URI SANs and principal IDs can be sensitive in some environments; restrict log read access and retention per policy.

Metrics to monitor:

- Successful/failed mTLS handshakes by service and trust domain.
- Certificates nearing expiration, rotation errors, and SVID issuance latency.
- Requests denied due to invalid trust domain, SAN, issuer, or policy binding.
- Frequency of workloads invoking out-of-permission actions or unusual tenants.
- PDP latency, timeouts, cache hits, and policy evaluation errors.
- Active identities/certificates lacking a corresponding workload owner or registration.

Alerts should focus on meaningful anomalies: a workload suddenly calling many new services, production certificates appearing from staging environments, a principal hitting repeated consecutive denies, or certificates nearing expiry while agents fail to refresh.

## 13. Implementation Checklist

- [ ] Every workload has a distinct identity, owner, and clear purpose.
- [ ] Trust domains/CAs are separated by environment and trust scope.
- [ ] Workload attestation relies on platform evidence, not self-declared headers.
- [ ] Private keys are generated and stored securely, never shared across workloads outside the same trust boundary.
- [ ] mTLS verifies chain, validity period, SAN/URI identity, and trust domain.
- [ ] CNs or ambiguous service names are never used as authorization criteria.
- [ ] Certificates/SVIDs have appropriate lifetimes, automated rotation, and tested revocation procedures.
- [ ] Verified certificates map to principals according to explicit rules.
- [ ] Policy bindings constrain action, resource, tenant, and environment; default deny.
- [ ] PEPs enforce policy before side effects; PDP failures never auto-allow requests.
- [ ] Gateways/mesh proxies propagate identity over trusted channels and strip spoofed headers.
- [ ] Each hop in a service chain identifies direct callers and user delegation if needed.
- [ ] Network policies, mTLS, and business authorization have distinct responsibilities and do not replace one another.
- [ ] Negative tests exist for valid certificates lacking permission, wrong tenant, or wrong trust domain.
- [ ] Logs/metrics/alerts support investigating identities, policy decisions, rotation, and compromise.
- [ ] Runbooks exist to isolate workloads, revoke identities, and verify containment effectiveness.

## 14. Principles to Remember

mTLS authenticates peers at the connection layer and protects the channel. Workload identity provides a verifiable principal name for a service, pod, VM, or job. Policy binding ties that principal to specific actions, resources, and contexts. All three must be designed together.

A valid certificate does not mean a workload may call every API. Even a workload in the production trust domain should hold only the permissions it needs. When a service calls on behalf of a user, a verified delegation mechanism is required; never trust self-declared user IDs or workload identities in requests. When TLS terminates at a gateway/mesh, protect the delivery of identity assertions to downstream services.

A practical test is using workload A's valid certificate to call an action meant only for workload B. The connection may authenticate successfully, but policy must deny the action. That demonstrates the system properly separates authentication from authorization and bounds service-to-service privileges by least privilege.

## References

- SPIFFE Specifications — SPIFFE ID, X.509-SVID, JWT-SVID, and Workload API.
- SPIRE Documentation — node/workload attestation, registration entries, and SVID issuance.
- RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens.
- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- OWASP Microservices Security Cheat Sheet — authentication, authorization, and securing service-to-service communication.
