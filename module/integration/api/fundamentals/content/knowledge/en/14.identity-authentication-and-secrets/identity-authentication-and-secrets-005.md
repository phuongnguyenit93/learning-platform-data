# mTLS and Conceptual Certificate-Based Service-to-Service Authentication

## 1. Why do internal API calls still need identity authentication?

A sales system has two services:

- **Orders Service** receives orders and must check inventory.
- **Inventory Service** exposes `GET /v1/stock/{sku}` to authorized systems.

Both services might run in the same Kubernetes cluster or private network. If Inventory only checks IP addresses or assumes "requests from the internal network are trustworthy," a compromised workload inside that network can impersonate Orders, call the API, and read unauthorized data. Conversely, Orders could accidentally connect to a rogue endpoint stood up to harvest data or tokens.

**Mutual TLS (mTLS)** solves a critical piece of this problem: in a TLS connection, **both sides prove their identity using certificates and possession of private keys**, rather than only the client verifying the server as in standard TLS. When properly configured and checked, both services gain an encrypted channel and a sound basis to trust that the connecting peer holds an identity trusted by the system.

However, **mTLS does not automatically decide which service may view inventory, create orders, or access customer data**. That is the **authorization** step under business logic, which must be designed separately.

This lesson belongs to the **Identity, Authentication, and Secrets** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The module aims to design APIs as communication contracts between systems: from request–response, HTTP, and data to errors, security, reliability, performance, and compatibility. Accordingly, this lesson goes beyond defining mTLS to explain **how mTLS impacts where identity checks live, API call flows, infrastructure setup, and certificate operations**.

After this lesson, you will be able to:

1. Distinguish server-authenticated TLS from mutually authenticated mTLS.
2. Explain the roles of X.509 certificates, CAs, trust anchors, private keys, SANs, and trust chains.
3. Describe the **conceptual** TLS handshake flow and where client certificate verification happens.
4. Design the boundary between **mTLS workload authentication** and **API authorization** plus end-user identity.
5. Evaluate direct mTLS, gateway/proxy mTLS, and service-mesh mTLS.
6. Plan provisioning, key storage, renewal, revocation, monitoring, and testing for common failure modes.

## 2. First, distinguish five concepts

| Concept | Question answered | Example |
|---|---|---|
| **Identity** | Which identity does the connecting peer claim or receive? | `orders-service` in the production environment. |
| **Authentication** | Is there valid proof for that identity? | Client proves possession of the private key matching a trusted certificate. |
| **Authorization** | Is the authenticated identity permitted to perform this operation? | Orders may GET available stock; Reporting may not modify inventory. |
| **Transport security** | Can bytes on the wire be eavesdropped on or tampered with? | TLS provides confidentiality and integrity for the connection session. |
| **Secret management** | How are private keys/certificates generated, stored, distributed, and rotated? | Workloads use private keys that are never baked into images or Git. |

A successful mTLS connection can prove **workload A possesses a private key bound to an identity accepted by party B**. It **does not prove an end user consented** to the operation or that input data belongs to an authorized tenant. Recognizing these boundaries prevents API designs from conflating network, workload, and business identities.

## 3. How do one-way TLS and mTLS differ?

When accessing a typical HTTPS website, the client verifies the **server's certificate**: is it valid, from a trusted source, and does the server identity match the intended target? The client usually does not provide its own certificate; the website may authenticate users later using session cookies or tokens once the channel is established.

With **mTLS**, in addition to the client verifying the server, **the server requests and verifies a client certificate** before allowing application communication per policy.

| Criterion | Server-authenticated TLS | mTLS |
|---|---|---|
| Server certificate | Yes, verified by client | Yes, verified by client |
| Client certificate | Not necessarily present | Present when required by policy, verified by server |
| What each side authenticates | Client authenticates server | Client authenticates server and server authenticates client |
| Connection encryption/integrity | Yes | Yes |
| Identifying the calling workload | Needs another mechanism at the application layer if desired | Evidenced via client certificate, if properly verified |
| Endpoint authorization | Still needed | Still needed |
| PKI management | Primarily server-side | Requires managing certificates/keys and trust for **both client and server** |
| Impact when certificate expires | Client cannot authenticate server | Either side may fail to authenticate the other |

**mTLS is not a new HTTP protocol.** GET, POST, PATCH, status codes, and JSON bodies retain their exact meanings; the difference lies in connection-layer security and the identity information available to infrastructure and APIs.

## 4. Components that make up mTLS

### 4.1. Digital certificate

In widespread systems, an **X.509** certificate binds a **public key** to identity information, usage constraints, and the issuer's signature. A certificate typically contains:

- **Subject** and/or **Subject Alternative Name (SAN)**: identity fields evaluated per profile/policy.
- **Public key**: public key used in corresponding cryptographic proofs.
- **Issuer**: organization/CA that issued the certificate.
- **Validity**: `notBefore`, `notAfter`.
- **Serial number** and issuer signature.
- Extensions such as **Key Usage**, **Extended Key Usage (EKU)**, Basic Constraints, and Authority Key Identifier.

**A certificate is not a private key.** Certificates can be published as needed, whereas **the matching private key must be strictly protected**. If an attacker obtains the private key alongside a valid certificate, they can attempt to impersonate the workload while those credentials remain accepted.

### 4.2. Private key and proof of possession

A workload holds a **private key**. During the TLS handshake, it proves possession of the private key matching the certificate's public key through TLS cryptographic steps. The private key **is never sent over the network to prove identity**.

This differs from two services sharing an API key and sending that secret string in an HTTP header. With public-key certificates, verification relies on the public key, the certificate signature, and cryptographic proof of private key possession.

### 4.3. Certificate Authority (CA) and trust anchor

A CA issues or signs certificates under policy. A chain may look like:

```text
Root CA (trust anchor)
    └── Intermediate CA
          └── Leaf certificate of orders-service
```

When Inventory verifies Orders' certificate, it must construct a **valid trust path** to a configured trust anchor and check validity period, signatures, key usage, identity, and policy.

**Trusting the CA is not enough to allow access.** One CA may issue certificates for hundreds of services. If Inventory accepts every certificate issued by that CA without checking identity and permissions, every workload in that trust domain effectively becomes "Orders" when calling the API.

### 4.4. Both server and client certificates have usage policies

Typically, TLS server certificates carry **EKU `serverAuth`**, while TLS client certificates carry **EKU `clientAuth`** when required by profile. Exact checks depend on the X.509 profile and TLS implementation.

Never issue an overly broad certificate solely for operational convenience. Certificate policies should specify **purpose, lifetime, workload name, namespace/tenant, environment, and issuing authority** to reduce role-confusion risks.

## 5. Verifying identity from SAN: do not merely check "valid signature"

Suppose Inventory is reached via internal/public name `inventory.svc.example.test`. With DNS-based server identity, the client must check that the server certificate contains the matching DNS identity in **SAN**, following service-identity validation rules and the active profile.

For a client certificate, the server can extract a workload identifier from SAN, for example:

```text
URI SAN:
spiffe://prod.example.test/ns/orders/sa/orders-api
```

This is an example of a **SPIFFE ID**: `spiffe://...` identifies a workload inside a trust domain under the SPIFFE model. Standard TLS libraries **do not automatically understand or authorize SPIFFE IDs** simply because the string appears in a certificate. You need workload identity issuance, trust bundle verification, and policy allowing specific identities.

A policy for Inventory might look like:

```text
Trusted TLS peer:
  Approved CA / trust domain
  Unexpired certificate with valid usage
  SAN identity = spiffe://prod.example.test/ns/orders/sa/orders-api

API permissions:
  GET /v1/stock/{sku}: allowed per role/policy
  POST /v1/stock-adjustments: disallowed for Orders per example policy
```

Key reminders:

- **Server hostname/SAN:** verifies the client connected to the intended server.
- **Client SAN or identity:** verifies which workload was issued the certificate.
- **Authorization policy:** decides whether that workload may perform a specific action.
- **Environment/trust domain:** never accidentally treat a `dev` identity as equivalent to `prod`.

Do not rely on **Common Name (CN)** as a universal shortcut instead of modern SAN validation rules. Certificate fields must be interpreted according to the exact profile and protocol.

## 6. Conceptual mTLS handshake

A connection from Orders to Inventory can be described as follows:

```mermaid
sequenceDiagram
    participant O as Orders / TLS client
    participant I as Inventory / TLS server
    O->>I: Start TLS, propose version/ciphers
    I-->>O: TLS parameters + server certificate
    O->>O: Verify chain, server identity, usage, validity
    I-->>O: Request client certificate per policy
    O->>I: Client certificate + proof of private key possession
    I->>I: Verify chain, client identity, usage, validity
    O-->>I: Complete handshake confirmation
    Note over O,I: TLS channel established if both checks pass
    O->>I: GET /v1/stock/p_204
    I->>I: Apply authorization by workload and operation
    I-->>O: 200 OK or appropriate HTTP error
```

This is a **conceptual diagram**; it does not depict the exact message ordering or names of TLS 1.2 vs. TLS 1.3 handshake messages. TLS versions differ in message sequence and structure, yet the core idea remains unchanged: both sides negotiate a secure channel and perform configured identity checks **before processing application requests**.

### What must each side verify?

**Orders verifies Inventory:**

1. Server certificate has a valid trust path to an allowed trust anchor.
2. Validity period, algorithms, and key usage meet policy.
3. Server identity/SAN exactly matches the intended target service.
4. Certificate and trust path are not rejected by active revocation/risk policies.
5. Never accept an invalid certificate just because the service is on an internal network.

**Inventory verifies Orders:**

1. Client provided a certificate if the endpoint requires mTLS.
2. Client certificate belongs to an accepted CA/trust domain and has proper usage.
3. Client proved possession of the private key.
4. Identity in the certificate is among the workloads permitted to connect.
5. Post-authentication authorization checks Orders' permissions per API, tenant, and operation.

**Never enable `insecureSkipVerify` or equivalent in production** to work around certificate errors. Skipping server certificate validation can let the client connect to an imposter, undermining the core purpose of TLS.

## 7. Workload identity differs from end-user identity

A request may flow through:

```mermaid
flowchart LR
    U[User] --> G[API Gateway]
    G --> O[Orders Service]
    O --> I[Inventory Service]
    O --> P[Payments Service]
```

At least two identity groups exist here:

- **End-user identity:** the logged-in user, roles, tenant, or operation permissions.
- **Workload/service identity:** which process or service is making the inter-component call.

mTLS between Orders and Inventory lets Inventory verify that **the caller is the `orders` workload issued that identity**, yet it does not prove which user initiated the request or whether that user is allowed to purchase items.

A system may also use an **access token** at the HTTP layer to carry permission scopes or appropriate delegation context. Inventory must validate the token per design rather than trusting client-supplied fields like `X-User-Id` as valid user proof.

Example:

```http
GET /v1/stock/p_204 HTTP/1.1
Host: inventory.svc.example.test
Authorization: Bearer <access_token>
Accept: application/json
X-Request-Id: req_901
```

mTLS and `Authorization` are not mutually exclusive; they provide distinct forms of evidence when implemented properly.

### Avoid confusing "trusted service" with "every action permitted"

Orders might be allowed to **GET available stock**, yet forbidden from **modifying actual inventory counts**. Authorization should evaluate the authenticated identity, operation, resource, and business context—not just `subject=Orders` granting blanket access.

## 8. Can a client certificate represent one instance or an entire workload?

Depending on the design, replicas of Orders may:

- Each hold a **unique private key and certificate**, all carrying the same granted workload identity.
- Carry per-instance identities for finer-grained auditing/control.
- Use short-lived certificates automatically issued by an identity platform at workload startup.

Never share **a single long-lived static private key** across all replicas solely for setup convenience: a key leak in one place compromises the whole group. At the same time, avoid coupling application business logic to a leaf certificate's serial number when the check actually concerns the workload's logical identity.

**Distinguish:**

- **Certificate instance:** the specific certificate/key currently presented.
- **Workload identity:** the logical name trusted by the system, e.g., `orders-service` in a defined namespace.
- **Authorized role:** the set of operations that identity is permitted to perform on Inventory.

These three values are related, not identical.

## 9. Where is mTLS deployed in an API architecture?

### 9.1. Direct mTLS between two applications

The Orders application owns the TLS client and Inventory owns the TLS server. Each side directly manages its trust store, certificates, and policies.

```text
Orders application  ==mTLS==>  Inventory application
```

Pros: clear protection boundary; connection identity ties directly to the application. Trade-offs: each application must configure TLS, keys, trust stores, and rotation accurately across potentially different libraries/runtimes.

### 9.2. Gateway or load balancer terminating TLS

```text
Orders  ==mTLS==>  API Gateway  ==TLS/mTLS?==>  Inventory
```

If the gateway **terminates TLS**, Inventory does not directly see Orders' certificate on the new connection from the gateway unless infrastructure forwards the identity securely under a contract. The second connection requires its own protection per policy.

**Never call this "end-to-end mTLS" just because the first hop uses mTLS.** Describe each hop explicitly:

- Who is the TLS client/server on each connection?
- Which CA and certificate identity are checked?
- By what trusted mechanism is the original caller's identity propagated?
- Is Inventory authenticating the **gateway** or **Orders**?
- Does the downstream hop run plaintext, and what risks are accepted?

### 9.3. Service mesh using sidecars or proxies

Some meshes manage mTLS connections **between proxies/sidecars**, rather than requiring applications to hold certificates directly.

```text
Orders app --local--> Orders proxy ==mTLS==> Inventory proxy --local--> Inventory app
```

Pros: certificates, rotation, workload authentication, and transport policies can be operated uniformly. However:

- The **app → proxy** and **proxy → app** segments form separate boundaries, using local sockets, plaintext, or platform-specific protections.
- The Inventory app may see only a connection from its local proxy, never directly performing a TLS handshake with Orders.
- If the app needs the calling workload's identity, the mesh must supply identity info via a trusted channel and matching policy.
- **Permissive mode**, bypasses, or unprotected ports can leave connections without mandatory mTLS.

Having a mesh does not automatically mean every connection is secure. Test actual traffic paths, including out-of-mesh traffic and exception routes.

### 9.4. Internet-facing API Gateway with internal mTLS

An external user may connect to the API Gateway over standard HTTPS with a token/session, while the gateway connects internally to Orders over mTLS. These are two distinct contracts:

- **User ↔ Gateway:** user authentication and API-level authorization.
- **Gateway ↔ Orders:** workload identity and internal authorization.
- **Orders ↔ Inventory:** Orders' workload identity and service permissions.

Do not force every user's browser to present a client certificate just because internal services use mTLS. Conversely, mTLS from gateway to service does not replace authenticating the end user at the application layer.

## 10. Who issues certificates and how is trust managed?

An mTLS system requires a **PKI (Public Key Infrastructure)** or equivalent workload identity mechanism to manage issuance and trust.

Conceptual issuance lifecycle:

```mermaid
flowchart TD
    A[Workload starts with verified bootstrap identity] --> B[Requests certificate or submits CSR]
    B --> C[Control plane/CA verifies authorization for identity]
    C --> D[Issues short-lived leaf certificate per policy]
    D --> E[Workload/proxy loads cert, key, and trust bundle]
    E --> F[Establishes mTLS and verifies peer identity]
    F --> G[Monitors expiration and renews automatically]
    G --> H[Swaps cert/key safely, preserving connections]
    H --> I[Revokes/removes identity when workload is retired]
```

**The hardest part is not signing the CSR, but verifying authority to hold the identity.** If an arbitrary workload can ask the CA for a certificate bearing Orders' SAN, the system loses trustworthy authentication even though the cryptography remains mathematically sound.

### 10.1. Bootstrap identity

Before obtaining a certificate, the system needs a trustworthy way to know which workload is requesting issuance. For instance, the platform may verify a service account, node identity, attestation, or configured identity mechanism. The design must stop a tenant A application from requesting a certificate for tenant B.

### 10.2. A CSR is not a self-issued permission slip

A CSR (Certificate Signing Request) typically holds a public key and requested identity fields. **The CSR itself does not prove the caller is authorized to hold the requested identity.** The CA/control plane must verify entitlement against a trusted source and enforce SAN, lifetime, EKU, and per-workload policies.

### 10.3. Trust bundles and environment separation

Clients and servers need a **trust store/bundle** holding valid trust anchors. Clearly separate trust domains across production, staging, development, or sensitive tenants. If sharing a CA across environments, policies must still prevent low-trust environment identities from being accepted in higher-trust environments.

Never import every root CA you can find "just to stop errors." Widening the trust store increases the set of acceptable certificates and can create vulnerabilities when identity policies are overly broad.

## 11. Managing private keys as critical secrets

A private key is a secret that enables impersonating a workload. Core principles:

- Generate and protect keys suitably for the environment; consider HSM/TPM/KMS or non-exportable key stores for higher risk profiles.
- Never commit `client.key`/`server.key` files to Git, Docker images, tests, or public configuration files.
- Never print private keys, bearer tokens, signed URLs, or secret data into logs or traces.
- Restrict which processes, OS users, filesystem permissions, and runtimes can read keys.
- Use bounded certificate/key lifetimes and rotate them rather than relying on a static multi-year key.
- Revoke/remove access when a workload is decommissioned or suspected of compromise.
- Define backup and recovery carefully: backing up keys expands exposure; for re-issuable keys, issuing fresh ones is often safer than ad-hoc backups.

A certificate file **is not a private key**, though it may still reveal hostnames/organizations and require controlled distribution per policy. Always guard the private key while also preventing unauthorized certificate substitution.

## 12. Renewing and rotating certificates without service disruption

A certificate has a `notAfter` timestamp; after that, peers enforcing checks will reject it. Certificate issuance is therefore not a one-time task.

A practical strategy:

1. Issue certificates with policy-aligned lifetimes; prefer **short-lived certificates** when solid automation exists.
2. Workloads/proxies track expiration and start renewal **well before expiry**.
3. New certs/keys are validated, loaded, and tested against appropriate peers/trust bundles.
4. During transition windows, distribute required trust anchors/intermediates with a **controlled overlap period**.
5. New connections begin using the new certificate; assess impact on long-lived existing connections.
6. Retire old certificates and keys per procedure; monitor handshake failures, unupdated nodes, and access errors.
7. Maintain a rollback plan that **never re-enables a certificate revoked due to key compromise**.

### Difference between leaf rotation and CA rotation

- **Leaf rotation:** replacing a workload's certificate; usually done independently while peers still trust the same CA.
- **Intermediate/root rotation:** changing the trust path; requires distributing trust bundles, validating chains, managing overlap, and avoiding one-sided trust mismatches.
- **Identity migration:** changing the identity granted in the SAN; this may be an authorization contract change, not merely swapping certificate bytes.

Automated renewal reduces manual work, but **must not be assumed infallible**. Alert on remaining validity, renewal success rates, key-load failures, CA unavailability, and trust bundle sync latency.

## 13. Certificate revocation and key compromise

If a private key is stolen, waiting for natural expiration may be too slow. Mechanisms like CRL and OCSP exist in the X.509 ecosystem, yet **whether and how revocation is checked depends on the TLS stack, architecture, and deployment policy**. Never assume every proxy/service mesh checks OCSP/CRL like a browser.

Layered defenses can combine:

- Short-lived certificates to bound how long a stolen key stays valid.
- Revocation mechanisms when supported by the platform and reliably enforced.
- **Removing or narrowing authorization policies** for the suspected identity without waiting for expiration.
- Rotating certificates, keys, trust bundles, or CAs as warranted by blast radius.
- Isolating the workload and auditing which APIs the attacker called with that credential.
- Audits, correlation IDs, and metrics to detect anomalous behavior.

**Never equate certificate validity with eternal trustworthiness.** An unexpired certificate may still need rejection because it was revoked, belongs to a deauthorized identity, or comes from a distrusted CA.

## 14. Error handling: not every mTLS failure produces an HTTP status

This is a vital distinction in API design. A certificate verification failure can occur **before a valid HTTP request/response exists on the TLS connection**.

Example:

```text
Orders → Inventory: initiate TLS handshake
Inventory: rejects untrusted client certificate
Result: TLS connection fails; there may be no HTTP/1.1 status at all
```

**Never write in a contract that every client-certificate error must return `401 Unauthorized`.** If the TLS handshake fails, many stacks return only a connection error or TLS alert with no HTTP JSON Problem Details.

### Distinguishing error layers

| Layer | Scenario | What the client may receive |
|---|---|---|
| **Transport/TLS** | Server cert wrong SAN, untrusted CA, expired cert, missing mandatory client cert | TLS handshake/connection error; usually **no HTTP response**. |
| **Proxy/gateway** | Proxy fails upstream mTLS connection | Gateway may return `502`/`503` to downstream client per policy. |
| **Application authorization** | mTLS succeeded, yet workload lacks permission for the operation | `403 Forbidden` once request reaches HTTP and contract picks that response. |
| **Application authentication** | API also requires a token and token is missing/invalid | `401 Unauthorized` or appropriate auth error per active scheme. |
| **Business validation** | Caller authorized, yet SKU code is invalid | `400`/`422` per contract. |
| **Resource conflict** | Stock modification conflicts with state or version | `409`/`412` per design. |

If Orders only sees a gateway returning `503`, it cannot tell from that status alone whether Inventory rejected its certificate, ran out of capacity, or suffered a network split. **Per-hop observability** is needed to diagnose issues instead of guessing from a single HTTP status.

### Do not retry endlessly when certificates are invalid

Errors like `certificate expired`, `unknown CA`, or SAN mismatch are **rarely fixed by retrying thousands of times**. Clients need categorized errors, backoff/circuit breaking, and operational alerts. Connection retries can help after trust bundles/rotations are repaired, but never turn a config error into a traffic storm.

## 15. Combining mTLS with token-based API authentication

Service-to-service systems typically evaluate one or more options:

| Mechanism | What it typically proves | Strengths | Limitations |
|---|---|---|---|
| **mTLS client certificate** | Workload/connection holds key matching an accepted cert | Channel protection, mutual auth per identity/policy | Requires PKI and lifecycle; does not inherently carry business permissions or user context. |
| **Bearer access token** | Holder has an issuer-signed token meeting verified claims/conditions | Carries audience, scope, subject, expiry | Stolen tokens can be misused unless sender-constrained. |
| **API key** | Request presents a system-issued secret string | Simple deployment in some cases | Poor at representing full user/workload identity; leaked keys are replayable. |
| **Network allowlist** | Connection originates from an allowed network | Defense-in-depth layer | IP/network does not equal workload identity; brittle behind NAT/proxies. |

For instance, Inventory might require:

1. An mTLS channel from the **Orders workload**.
2. A token matching **Inventory API** audience, published scopes, and valid subject/user context per policy.
3. SKU, tenant, and method permissions verified at the application layer.

Not every system needs all layers simultaneously; design depends on the threat model. Still, **a valid client certificate** never justifies skipping token audience/scope checks when the API contract requires them.

### Token binding and mTLS

OAuth includes mechanisms binding an access token to a client certificate (e.g., *certificate-bound access tokens*). This is **a separate contract** requiring both sides to implement and validate the binding; not every access token is automatically bound to mTLS merely because the request travels over HTTPS.

## 16. Identity-forwarding headers: never trust arbitrary "authenticated" strings

A proxy or service mesh sometimes passes caller identity to the application via internal headers or metadata, such as `X-Forwarded-Client-Cert` or similar fields.

If the application lets an external caller send:

```http
GET /v1/stock/p_204 HTTP/1.1
Host: inventory.svc.example.test
X-Forwarded-Client-Cert: "pretend-to-be-orders-service"
```

and trusts that header as mTLS proof, an attacker can spoof identities simply by editing an HTTP header.

**Safety rules:**

- Proxies at the trust boundary must **strip or overwrite** identity headers clients are not allowed to set.
- Identity headers/metadata must be accepted only from **trusted hops** over protected channels and policies.
- Applications must know whether the identity represents the **direct TLS peer** or the original caller forwarded by an authorized proxy.
- Across multiple proxies, define explicitly who is allowed to verify and who is allowed to propagate identity.
- Never parse certificate/string headers freely without a schema, validation, and trust model.

**mTLS on one hop does not make self-declared headers on another hop trustworthy.** This security boundary is easily overlooked when migrating from direct connections to gateways or service meshes.

## 17. Security in zero-trust models and network segmentation

"Zero trust" does not mean abandoning private networks; it means **never granting privileges solely based on network location**. mTLS helps authenticate workloads and protect connections, yet you still need:

- Identities issued from trusted sources and properly verified at every boundary.
- Least-privilege authorization by service, method, resource, tenant, and environment.
- Network segmentation, ingress/egress policies, and blocking unnecessary paths.
- Secret controls, software patching, and detection of compromised workloads.
- Monitoring, auditing, and rapid permission revocation workflows.
- Strict isolation separating production from development and differing sensitivity zones.

If a workload is genuinely compromised and an attacker controls a process **holding a valid certificate**, mTLS cannot distinguish "legitimate software requests" from attacker-initiated requests originating from that workload. That is why fine-grained authorization, rate limiting, anomaly detection, and least privilege remain essential.

### Never treat a broad CA as an authorization system

A CA only attests that it signed a certificate under its issuance policy. If a server allows **every certificate from the same CA** to call sensitive APIs, the effective security perimeter becomes "any workload issued a cert by this CA." Always check specific identities and allowlists, not just signature chains.

## 18. Performance and reliability of mTLS

mTLS adds handshake and client-certificate verification overhead. However, with connection reuse, HTTP/2, or proper connection pooling, that cost amortizes across many requests.

Factors to evaluate:

- **Connection reuse / keep-alive:** avoid running a full handshake for every tiny request.
- **Pooling:** connection counts, idle limits, max lifetime, cert updates, and load-balancing behavior.
- **TLS versions / cipher suites:** use modern configurations and patched libraries; TLS 1.3 or securely configured TLS 1.2 as supported.
- **Certificate renewal:** reload new certificates and test fresh connections; never assume open sessions are fully re-evaluated like new handshakes at all times.
- **Session resumption:** can alter handshake paths and checks; ensure identity/revocation policies remain enforced per deployment requirements.
- **Clock synchronization:** skewed clocks can mark valid certificates as not yet valid or expired.
- **CA / control-plane availability:** if issuance stalls, new workloads or expiring certs may fail to connect.
- **Proxy hop count:** extra proxies add latency and failure points; measure against actual topology.

**Never disable certificate verification to cut latency.** Evaluate p95/p99 latency, handshake rates, CPU usage, and connection reuse; optimize pooling and configuration before trading away security goals.

## 19. An mTLS integration contract for Inventory API

Suppose Inventory API is called by Orders and Shipping: Orders may read availability across authorized warehouses, while Shipping may only query warehouses tied to specific shipments.

Conceptual contract excerpt:

| Item | Example rule |
|---|---|
| **Client-facing service name** | `inventory.svc.example.test`; clients verify DNS SAN per policy. |
| **TLS** | Mandatory secure TLS channel and client certificate at the defined boundary. |
| **Certificate source** | Workload CA/trust bundle issued for production. |
| **Orders identity** | `spiffe://prod.example.test/ns/orders/sa/orders-api`. |
| **Shipping identity** | `spiffe://prod.example.test/ns/shipping/sa/shipping-api`. |
| **API** | `GET /v1/stock/{sku}` returning `application/json`. |
| **Authorization** | Identity and warehouse/tenant scope must be verified at the designated layer. |
| **Certificate lifecycle** | Automated issuance/renewal, pre-expiry alerts, revocation policy. |
| **Failure semantics** | Handshake failures may yield no HTTP status; post-handshake authorization failures return `403`. |
| **Observability** | Log verified identity, outcome, trace ID; never log private keys or tokens. |

### Example request after the mTLS channel is established

```http
GET /v1/stock/p_204?warehouseId=warehouse_9 HTTP/1.1
Host: inventory.svc.example.test
Accept: application/json
X-Request-Id: req_901
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "sku": "p_204",
  "warehouseId": "warehouse_9",
  "availableQuantity": 34,
  "asOf": "2026-11-27T08:00:00Z"
}
```

The presence of `warehouseId` in the query **does not grant permission** to view that warehouse. Inventory must verify workload identity/authorization and tenant context per policy. If Orders may view `warehouse_9` but not `warehouse_22`, requests for `warehouse_22` must be blocked even though mTLS succeeded.

### When TLS is valid but permissions are missing

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://inventory.example.test/problems/forbidden",
  "title": "Operation is not permitted",
  "status": 403,
  "detail": "The authenticated workload is not authorized for this resource."
}
```

This is an **application HTTP response** after the request cleared TLS. It differs from handshake failures, which occur earlier and produce no HTTP response.

### Watch out for health endpoints

Health probes, metrics, administrative endpoints, and debug ports may have different authentication rules. If exposed outside the network/mesh, callers could bypass the main API's mTLS. Every path needs an explicit access policy and scope—never assume "the service enabled mTLS" means every port is protected.

## 20. Operational observability and failure triage

When an mTLS outage strikes, logs showing only "connection refused" or "503" are rarely enough. Classify by hop and phase.

| Metric/log group | What to observe | Issues it reveals |
|---|---|---|
| Handshake success/failure | Success rate by service and destination | Cert/trust/config errors after deployments. |
| Certificate expiry | Time remaining until `notAfter` | Risk of fleet-wide expiration. |
| Issuance/renewal | Success counts, latency, and errors | CA/control plane outages. |
| Trust bundle distribution | Bundle version and rollout percentage across workloads | Out-of-sync CA transitions. |
| Verified peer identity | Authenticated identity and policy decision | Misissued identity or overly broad permissions. |
| TLS alert/error category | `unknown_ca`, expired cert, identity mismatch, etc. | Pinpoints the failing layer instead of guessing from 503. |
| Request authorization | Allows/denies by resource and operation | Valid identity lacking permissions. |
| Latency/connection | TLS handshake duration, connection reuse, p95/p99 | Excess handshakes / missing connection pooling. |

**Never log full certificates, private keys, bearer tokens, or personal data arbitrarily.** You may log a limited, policy-approved fingerprint/serial along with verified workload identity and trace ID to support investigation.

When a client gets `502` from a gateway, correlate traces/logs between the gateway and Inventory to distinguish a backend crash from the gateway failing to verify the upstream certificate. Depending on implementation, the request may never reach the Inventory app at all.

## 21. Common design and configuration pitfalls

| Anti-pattern | Risk | Improvement |
|---|---|---|
| Disabling cert checks "to fix errors" | Risk of connecting to an imposter server | Fix chain/SAN/trust bundle properly without weakening security. |
| Sharing one static cert/key across services | Single leak compromises multiple services | Issue unique workload identities/certs with automated rotation. |
| Using CN or cert filename as identity | Risks misidentification and bypassing SAN/profile checks | Verify exact identity per policy. |
| Trusting test/dev CAs in production | Unintentionally widens trust boundary | Isolate trust domains/bundles and policies. |
| Enabling mTLS at gateway while leaving upstream plaintext unchecked | Misleads teams about protection boundaries | Design and test every hop; enforce identity forwarding policies. |
| Trusting client-sent `X-Forwarded-Client-Cert` | Callers spoof workloads | Strip/overwrite at trusted proxy and protect metadata. |
| Treating successful mTLS as admin access | Confusing authentication with authorization | Enforce least privilege by resource/method/tenant. |
| Hardcoding private keys in images/repos | Long-lived secret leaks | Use key stores/secret managers, short-lived certs, strict read ACLs. |
| Failing to monitor cert expiration | Simultaneous expiration causes outages | Alerts, auto-renewal, clock and trust bundle monitoring. |
| Tight retry loops when certs are rejected | Connection storms, harder triage | Categorize errors and alert; use backoff/circuit breakers. |
| Assuming every mTLS failure returns `401` | Contracts/clients mishandle error types | Distinguish TLS handshake, gateway, and HTTP application authz errors. |
| Permissive mesh or untested bypasses | Traffic paths exist without mTLS enforcement | Test all ingress/egress, exception ports, and direct access. |
| Forwarding user tokens solely because mTLS passed | Conflating workload and end-user permissions | Validate issuer/audience/scope/tenant; handle user delegation separately. |

## 22. Integration-level mTLS contract testing

A passing test is not just "request returns 200 with TLS on." You must verify **right peer, right CA, right identity, right permissions, right boundaries, and right failure behavior**.

| Scenario | Expectation |
|---|---|
| Orders has valid cert with right workload identity | TLS succeeds; request proceeds to authorization checks. |
| Client omits cert when mTLS is mandatory | TLS rejected or blocked from application per policy; do not assume `401`. |
| Client presents cert signed by untrusted CA | Rejected at TLS layer. |
| Client cert from right CA, wrong workload SAN | Denied access under Orders' permissions. |
| Expired or not-yet-valid cert | Rejected by validity check; metrics/alerts emitted. |
| Client cert lacks proper usage/profile | Rejected per policy. |
| Client connects to wrong server hostname/SAN | Client aborts connection without disabling verification. |
| Valid Orders cert calls unauthorized operation | `403` possible after handshake; operation not executed. |
| Valid Orders cert requests warehouse outside granted tenant | Blocked by object/tenant authorization. |
| Self-declared identity headers sent through ingress | Stripped or ignored; cannot impersonate Orders. |
| Proxy terminates TLS and opens new upstream connection | Peer identity and policy explicit per hop; not falsely claimed end-to-end. |
| Mesh enabled in permissive mode on one route | Tests detect unencrypted/non-mTLS paths against policy. |
| Leaf cert renewed prior to expiry | New connections use new cert without disruption. |
| Root/intermediate CA rotation | During overlap window, chains validate without sudden trust loss. |
| Revoked key/cert or deauthorized identity | Access ceases once enforcement takes effect. |
| One node's clock skewed | Validity error detected; checks never bypassed. |
| Gateway returns 503 on upstream handshake failure | Logs/metrics pinpoint layer; client does not mistake it for business failure. |
| High volume of HTTP requests over persistent connections | Latency and handshake rates stay within acceptable bounds. |
| Dev workload calls production Inventory | Blocked by environment trust/policy isolation. |
| Probe health/admin endpoints outside mesh | No unauthorized bypass paths exist. |

### 22.1. Testing with curl in a test environment

With valid **test certificates** and trust bundle, you can call an mTLS-configured endpoint:

```bash
curl -v --max-time 10 \
  --cacert ./test-ca.pem \
  --cert ./test-orders-client.crt \
  --key ./test-orders-client.key \
  'https://inventory.svc.example.test/v1/stock/p_204'
```

These file paths illustrate test files only, not real production certificates. `--cacert` specifies the trusted CA so the client verifies the server; `--cert` and `--key` supply the client certificate and key as supported by curl.

Notes:

- Never pass `-k`/`--insecure` to make a test pass; doing so disables server certificate verification.
- Use **test** CAs and certificates instead of production private keys in documentation or shared terminals.
- `-v` can print connection metadata; store logs per policy to avoid leaking sensitive info.
- If run outside the internal network, test hostnames may not resolve or may hit firewalls; run tests from an authorized environment.
- Never treat `curl -v` alone as proof that the application enforces all identity and authorization policies.

### 22.2. Testing without a client certificate

```bash
curl -v --max-time 10 \
  --cacert ./test-ca.pem \
  'https://inventory.svc.example.test/v1/stock/p_204'
```

If the endpoint enforces mTLS at that hop, the connection must not reach application handlers under Orders' identity. The outcome may be a TLS error or another gateway response depending on topology. Observe **at the TLS termination point** rather than inferring everything from the client's displayed status.

## 23. Case-study exercise: protecting the Orders → Inventory path

An enterprise runs the following topology:

```text
Mobile App --HTTPS/token--> Public API Gateway
Public API Gateway --mTLS--> Orders Service
Orders Service --mTLS--> Inventory Service
Inventory Service --> Database
```

The infrastructure team issues workload certificates via a production CA. Orders presents SAN identity:

```text
spiffe://prod.example.test/ns/orders/sa/orders-api
```

Inventory is configured to "accept any client cert signed by the production CA" without checking specific identities. Meanwhile, an application proxy forwards `X-Forwarded-Client-Cert` without stripping caller-supplied values. Several Orders replicas have certs expiring in two days. A developer suggests adding `skipVerify=true` "to avoid errors during CA rollover."

**Questions:**

1. On which hops does mTLS prove identity? Is the Mobile App automatically protected by mTLS?
2. Why is accepting any cert from the same CA **not enough** for Inventory to know the caller is Orders?
3. Which client certificate attributes and policies must Inventory check?
4. Why is a caller-supplied `X-Forwarded-Client-Cert` dangerous? What must the proxy do?
5. If an order was created by user A, does mTLS between Orders and Inventory guarantee A may view tenant B's stock? Which checks are required?
6. If an Orders cert expires and is rejected before HTTP, will the client receive `401`?
7. Propose a zero-downtime automated renewal flow when both CA and leaf certificates rotate sequentially.
8. If an upstream certificate cannot be verified, what might the gateway report to the client? Distinguish from business errors.
9. Should `skipVerify` be enabled to maintain availability? What safer options exist?
10. Propose at least six contract tests covering trust, SAN, authZ, proxy headers, rotation, and tenants.

### Suggested answers

- **(1)** Mobile uses server-authenticated TLS and tokens/sessions per contract; it **does not automatically** present a client certificate. Subsequent hops can use mTLS when properly enforced at both ends of each hop.
- **(2)** A trusted CA may issue certificates for many services. You must verify the **client identity** and policy allowing Orders, not just the signature chain.
- **(3)** Verify trust path, validity, usage/EKU, proof of key possession, workload SAN identity, and endpoint/tenant authorization; never treat CN as a universal substitute.
- **(4)** If the proxy fails to strip the header, callers can claim to be Orders. Only trusted proxies may establish identity and pass it via protected channels/metadata.
- **(5)** No. mTLS authenticates the calling service, not individual user permissions; Inventory must enforce user/tenant policies or verified delegation context per design.
- **(6)** The handshake can fail prior to HTTP; typically there is no `401`, just a TLS/connection error. `401` only applies once a request reaches an HTTP layer running an authentication scheme.
- **(7)** Monitor expiry, issue new certs beforehand, overlap trust bundles, reload safely, and test new connections; design rollback without re-trusting compromised certs.
- **(8)** The gateway may return `502`/`503` or another error per policy, while the Orders/Inventory app may never have received the request. Per-hop observability is required.
- **(9)** Never disable verification. Fix SANs/hostnames, trust bundles, CA configs, and rollout ordering; monitor errors before retiring old trust anchors.
- **(10)** Test valid cert, missing cert, wrong-CA cert, right-CA wrong-SAN cert, lacking resource permission, cross-tenant request, spoofed header, expired cert, CA rotation, and route bypass.

**Extension exercise:** Draw the authentication diagram across all three hops and add a table with `TLS peer identity – trust anchor – authorization source – failure path on expired cert – observability method`. Then simulate a certificate rotation failure on one replica and describe how to isolate it without disabling TLS verification.

## 24. Checklist before rolling out service-to-service mTLS

- [ ] Identify **exact hops** requiring mTLS; do not conflate TLS termination segments.
- [ ] Choose clear, stable workload identities within the appropriate scope.
- [ ] Distribute trust anchors and trust bundles from trusted sources, separating environments/tenants where needed.
- [ ] Clients verify server certificates **and server identity/SAN**, never disabling verification.
- [ ] Servers verify client certificates **and client identity/SAN**, not just the CA.
- [ ] Configure certificate validity, usage/EKU, algorithms, and revocation policies properly.
- [ ] Enforce separate authorization by method/resource/tenant/user context where needed.
- [ ] Protect private keys; never store them in images, source code, or logs.
- [ ] Enforce bootstrap identity mechanisms preventing workloads from requesting certs for other names.
- [ ] Test leaf rotation, intermediate/root rotation, trust bundle overlap, and expiry alerts.
- [ ] Reverse proxies/meshes handle identity headers, direct traffic, and bypasses per policy.
- [ ] Health/admin/metrics endpoints have clear protection boundaries.
- [ ] Error handling distinguishes TLS handshakes, upstream gateways, and HTTP application errors.
- [ ] Measure connection pooling, TLS overhead, rate limits, and retry/backoff under load.
- [ ] Audits and traces log minimal verified identities without leaking private keys/tokens.
- [ ] Contract tests cover valid certs, wrong CAs, wrong SANs, expiration, rotation, and cross-tenant access.
- [ ] Prepare an incident response plan for key compromise, revoked identity, or CA failure.

## 25. Key Takeaways

**mTLS is TLS with mutual authentication:** the client verifies the server, and the server verifies the client's certificate and proof of private key possession. When configured properly, mTLS secures the channel and authenticates **workload/service identity** across systems. However, **a valid certificate does not mean a request is authorized**; the server must still check the operation, resource, tenant, and—where required—end-user identity.

Good mTLS design takes more than "flipping a TLS flag": it requires accurate CAs/trust bundles, clear SAN and identity policies, private key management, automated certificate issuance/renewal, proxy/mesh controls, clarity on TLS termination boundaries, and separating handshake errors from HTTP errors. These commitments belong in **integration contracts, operational runbooks, and end-to-end tests**, because even a certificate or gateway misconfiguration can break service-to-service request–response flows without changing a single line of business API code.

**References:** [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446) (TLS handshake and certificate authentication); [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280) (certificate chains, usage, validity); [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) (verifying service identity); [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325) (secure configurations); [SPIFFE](https://spiffe.io/) (workload identity and trust domains); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (status codes, HTTP authorization); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (application error representation).
