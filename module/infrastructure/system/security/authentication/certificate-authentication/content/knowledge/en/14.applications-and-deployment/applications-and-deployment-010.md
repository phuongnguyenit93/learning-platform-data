# Re-Encrypting Connections Between Proxy and Backend Services

In many architectures, a proxy or gateway accepts client connections, handles TLS at the front end, and opens a new TLS connection to downstream backend services. This pattern is commonly called TLS termination with re-encryption. It establishes two distinct protection hops: client to proxy, and proxy to backend service.

Re-encryption protects data over internal networks, authenticates backend services, and limits spoofing between components. However, the second connection is a fresh TLS session. The proxy becomes the TLS client toward the backend and must verify the backend's server certificate; the backend may require the proxy to present a client certificate to authenticate the proxy. The original client's TLS identity does not automatically carry over as the TLS identity on the downstream hop. If the backend needs to know the original user or device, the proxy must forward that identity via an authenticated, protected application-layer mechanism.

This lesson presents security design principles for proxy-to-backend connections, independent of programming languages and deployment platforms.

## 1. Why Re-Encrypt Behind a Proxy?

A proxy often sits between clients and downstream services for routing, load balancing, access control, connection termination, or policy enforcement. If the proxy decrypts TLS at the front end and sends data to the backend over an unencrypted connection, traffic traverses the internal network segment in plaintext.

Internal networks are not inherently safe zones. Traffic may traverse multiple switches, routers, shared networks, cloud regions, overlays, or infrastructure managed by separate teams. A compromised appliance, misconfigured route, or entity with network visibility can read or alter data if the downstream hop is unprotected.

Re-encryption creates a dedicated TLS session from proxy to backend. This hop can provide:

- **Confidentiality:** data is encrypted in transit between proxy and backend.
- **Integrity:** unauthorized tampering in transit is detected by TLS protections.
- **Backend authentication:** the proxy verifies the backend is the exact service it intends to reach.
- **Proxy authentication:** the backend can require the proxy's client certificate using mutual TLS (mTLS).
- **Clear policy boundaries:** each hop maintains its own trust store, certificates, keys, and rules.

TLS protects data in transit between two TLS endpoints. It does not protect data while the proxy processes it in plaintext, nor does it decide which business actions a user is authorized to execute.

## 2. Distinguishing TLS Passthrough, Termination, and Re-Encryption

Three common models exhibit distinct properties:

| Model | Proxy Behavior | Proxy-to-Backend Protection |
|---|---|---|
| TLS passthrough | Forwards TLS stream without decrypting TLS contents. | End-to-end TLS session runs between client and backend; proxy creates no new TLS session. |
| TLS termination, unencrypted backend | Terminates client-facing TLS and sends plaintext data to backend. | No TLS on the downstream hop. |
| TLS termination and re-encryption | Terminates client-facing TLS, processes request, and opens new TLS session to backend. | Separate TLS session exists between proxy and backend. |

### 2.1. TLS Passthrough

In passthrough, the proxy primarily routes connections using observable metadata without decrypting TLS payloads. The client and backend maintain one end-to-end TLS session. The backend presents its certificate directly to the client and may authenticate the client per configuration.

This model preserves end-to-end TLS between the two parties, yet leaves the proxy with limited visibility to read content for application-layer policy enforcement. It is also unsuitable when the proxy must modify headers, inspect HTTP payloads, or perform functions requiring decryption.

### 2.2. TLS Termination

With termination, the proxy acts as the TLS server toward the client. The proxy presents its certificate and decrypts received data after session authentication. If the proxy forwards plaintext to the backend, the internal hop lacks TLS protection.

This model may be used inside tightly controlled networks or alongside thoroughly evaluated compensating controls, yet internal traffic must never be assumed safe merely because it stays inside the same data center or private network.

### 2.3. TLS Termination Combined with Re-Encryption

With re-encryption, the proxy maintains two independent TLS sessions:

1. Front-end session: client is TLS client, proxy is TLS server.
2. Back-end session: proxy is TLS client, backend is TLS server.

```text
         Hop 1: TLS                            Hop 2: TLS
Client ==================> Proxy ======================> Backend
       verifies proxy        decrypts, processes,        verifies backend
       and proxy cert        and routes request          and may verify
                                                         proxy certificate

        TLS session A                          TLS session B
```

The two sessions hold separate session keys, transcripts, peer certificates, and states. The proxy decrypts data from Session A and uses Session B to transmit requests to the backend. Consequently, the proxy is a trust point able to see payload contents and must be protected accordingly.

## 3. The Proxy Must Verify Backend Certificates

When opening a new TLS connection, the proxy must act as a responsible TLS client verifying backend server identity. Enabling encryption without verifying the backend certificate produces encryption to a peer that could be an imposter.

The proxy must check at least:

- Certificate chain terminates at a configured and accepted trust anchor.
- Certificate signatures and CA constraints are valid.
- Certificate is within its validity period.
- SAN matches the backend identity the proxy intends to reach.
- Key Usage and Extended Key Usage match server authentication per profile.
- Algorithms, key types, and parameters satisfy policy.
- Revocation status is checked per CRL/OCSP or equivalent policy.

### 3.1. Verifying the Exact Backend Name

The proxy needs a stable reference identity for the backend. If the proxy intends to connect to `orders.internal.example`, the backend certificate must represent that name in SAN under DNS verification rules. The IP address resolved by DNS does not replace the original hostname.

Example:

```text
Configured backend: orders.internal.example
Certificate SAN:    DNS:orders.internal.example
Outcome:            name matches
```

If the certificate contains only `inventory.internal.example`, the proxy must reject it even if both services share a server cluster or the same CA. Never disable hostname verification to work around certificate configuration errors.

### 3.2. SNI and Reference Identity

The proxy may send Server Name Indication (SNI) so the backend selects the right certificate when serving multiple hostnames. SNI assists certificate selection, yet does not replace the proxy verifying SAN after receiving the certificate.

The SNI value, verification hostname, and connected network address must be configured consistently. Never take a value returned by the backend to alter the reference identity predetermined by the proxy.

### 3.3. Internal Trust Stores

Internal backends may use certificates issued by an organization's private CA. The proxy must be configured with trust anchors matching that backend domain. Never automatically trust arbitrary certificates sent by the backend or add unknown roots into the trust store just to make a connection succeed.

When multiple service groups operate separate CAs, segment trust stores or bind CAs to service namespaces. This prevents one group's certificate from automatically being accepted to impersonate another group's service.

## 4. Backends Authenticating Proxies via mTLS

Downstream TLS may authenticate only the backend server, or use mTLS so the backend also authenticates the proxy. With mTLS, the proxy presents a client certificate and proves control of the corresponding private key during the TLS handshake.

The backend must verify:

- The proxy certificate chain leads to an allowed CA or trust anchor.
- The certificate is valid and unrevoked per policy.
- EKU fits client authentication if the profile uses EKU, typically `clientAuth`.
- Key Usage allows signature operations required by TLS.
- SAN or certificate identifier maps to the registered proxy, gateway, or workload.
- The proxy is authorized to connect to the specific service, not merely any backend.

The proxy certificate establishes the proxy's identity on the second hop. It does not prove who the original user is. If multiple proxies or tenants share one certificate, the backend may be unable to distinguish request sources; issue separate identities or partition cleanly by required scope.

### 4.1. Proxy Identity and Backend Access Permissions

The backend should map the proxy certificate to a clearly scoped principal, such as `edge-proxy-prod` or a specific workload identifier. The backend then enforces policies allowing that principal to call designated APIs and operations.

Never grant full backend administrative privileges merely because a connection arrives from an authenticated proxy. Permissions can be scoped by service, endpoint, method, tenant, or job type. When one proxy serves multiple application groups, control each request flow and forwarded user identity separately.

## 5. Original Client Identity Does Not Automatically Cross the Second TLS Hop

This is the most critical point when designing re-encryption. In the first TLS session, the proxy can authenticate the client certificate and learn the client's identity. When the proxy opens a new TLS session to the backend, the client peer of that new session is the proxy itself. The backend sees the proxy's certificate if mTLS is enabled; it does not automatically see the original client certificate.

If the backend requires the original user or device identity, the proxy must forward that information via an application-layer mechanism. The mechanism must ensure the backend can trust that the information originated from an authenticated proxy and was not forged by the client.

Options may include:

- Signed tokens or assertions carrying subject, issuer, audience, lifetime, and scope.
- Identity headers where client-supplied values are stripped by the proxy and newly set post-authentication.
- A signed or integrity-protected delegation mechanism verified by the backend against a trust domain.
- An identity-propagation protocol explicitly designed for multi-proxy architectures.

### 5.1. Do Not Trust Self-Sent Client Identity Headers

Clients can send headers like `X-User`, `X-Client-Cert`, `X-Forwarded-Client-Cert`, or `X-Tenant`. If the proxy forwards these headers verbatim to the backend, a client can declare another identity and the backend may mistake that data for verified facts.

A secure workflow must:

1. Strip or overwrite sensitive identity headers received from the client side.
2. Verify the client certificate and map identity using an authoritative source.
3. Generate headers/assertions solely from verified data.
4. Protect the proxy-backend hop with TLS and prefer mTLS so the backend authenticates the proxy.
5. Bind assertions to audience, lifetime, and target service scope.
6. Have the backend accept identity information only from trusted proxies or issuers.

When multiple proxies are chained, specify which proxy is permitted to set or forward each field. Do not trust every header prefixed with `X-Forwarded-` solely because of its name.

### 5.2. Binding Identity to the Right Backend

An assertion generated for Service A must not be reusable at Service B. Audience or target fields must identify the exact backend receiving the information. Short lifetimes, transaction identifiers, and scope constraints help reduce replay or out-of-context abuse.

The backend must verify the signature or integrity mechanism, issuer, audience, expiration, and mandatory attributes before using the subject for authorization. A successful mTLS connection authenticates only the proxy at the transport layer; it does not verify arbitrary application claims sent by the proxy.

## 6. Two TLS Hops Are Two Trust Boundaries

Each hop has its own peers, keys, and policies:

| Attribute | Client to Proxy | Proxy to Backend |
|---|---|---|
| TLS server | Proxy | Backend |
| TLS client | Original client | Proxy |
| Server identity to verify | Proxy/gateway | Backend/service |
| Client cert (if mTLS) | Original client | Proxy |
| Trust store verifying client | Proxy | Backend |
| Trust store verifying server | Client | Proxy |
| Application identity | May be original user/device | Proxy, plus delegated identity if present |
| Session keys | Dedicated to front session | Dedicated to back session |

Do not share all trust anchors or keys merely to simplify configuration. Each side needs to trust only the CAs and identities required for its role. If a proxy can reach every backend with an overly broad client certificate, compromising the proxy yields a massive blast radius.

## 7. Protecting Private Keys at the Proxy

A proxy typically holds at least one private key to present its server certificate on the client-proxy hop. If the backend requires mTLS, the proxy also needs a private key for the proxy-backend client certificate. The two keys may differ in purpose, profile, and trust scope; manage them distinctly to avoid misuse.

Protection principles:

- Only the proxy process or authorized security component may use the key.
- Restrict read, write, replace, and backup permissions if keys are stored as files.
- Prefer key stores or hardware security modules when impact demands.
- Never embed private keys into deployment images, configuration bundles, or source repositories.
- Do not share one key across multiple independent proxies when separate revocation and auditing are required.
- Monitor signing operations, permission changes, and anomalous key access.
- Maintain procedures for issuance, rotation, revocation, and compromised-key handling.

Non-exportable keys can still be abused if the proxy process is compromised and allowed to request arbitrary signatures. Therefore, constrain key-calling permissions, proxy admin rights, and configuration control paths.

## 8. Secure Backend Connection Configuration

Each backend or backend group should have a connection profile explicitly defining:

- Service name or reference identity for certificate validation.
- Network address and SNI if required.
- Permitted trust anchors or trust domains.
- Accepted TLS versions, cipher suites, and algorithms per policy.
- Whether mTLS is required and the corresponding proxy certificate profile.
- Rules for checking validity periods, revocation status, and caching.
- Timeouts, connection limits, and retry policies.
- Application identities permitted to be forwarded and how assertions/headers are protected.

Never use a global "skip certificate verification" setting for backends. If backends use private CAs, install the right trust anchors and certificates. If a service spans multiple endpoints, every endpoint must satisfy the configured reference identity.

### 8.1. TLS Versions and Algorithms

Proxies and backends must negotiate TLS versions and cipher suites compliant with current policy. Never downgrade to weak versions or algorithms merely for compatibility with a legacy backend without a risk assessment, scope limit, and remediation plan.

The two hops may enforce different TLS policies due to differing capabilities and roles. However, the internal hop must never be treated as so unimportant that obsolete algorithms or disabled peer authentication become acceptable.

### 8.2. ALPN and Application Protocols

When using HTTP/2 or a protocol negotiated via ALPN, the proxy and backend must align on the application protocol for the second TLS session. Do not assume the protocol negotiated on the client-proxy hop automatically applies to the proxy-backend hop. Each session negotiates and maintains its own state.

The proxy must ensure request contents are forwarded according to proper application semantics without dropping or altering critical security data. Hop-by-hop headers, routing metadata, and identity metadata must be handled per protocol rules.

## 9. Connection Pooling, Reuse, and Identity Isolation

Proxies often maintain TLS connection pools to backends to lower latency and handshake overhead. Reusing connections can be safe if requests sharing a pool share trust scope and policy. However, if a proxy serves multiple tenants or identities, prevent context from an earlier request from affecting a later request.

Points to control:

- Pools must be partitioned by backend, trust domain, client certificate, and relevant security scope.
- Never reuse a connection authenticated for one backend to send data to another backend merely because they share an IP address or cluster.
- Never retain headers, assertions, or identity metadata from a prior request in shared connection state.
- User identity must be bound to each individual request, never inferred solely from the proxy identity on the TLS connection.
- When proxy or backend certificates change, maintain policies to drain old connections and establish new ones.
- Bound connection lifetimes, request counts, or reuse conditions per risk and policy.

If the backend authenticates only the proxy via mTLS, every request over the same connection arrives under the same proxy principal at the TLS layer. The backend must still validate per-request assertions or identity metadata whenever users or tenants must be distinguished.

## 10. Timeouts, Retries, and Verification Error Handling

If a proxy fails to verify a backend certificate, it must refuse to establish the secure connection. Never automatically switch to plaintext HTTP or disable hostname checks to retry.

Common errors:

- Unable to build chain due to missing intermediate or trust anchor.
- SAN mismatches backend hostname.
- Certificate is expired or not yet valid.
- Certificate is revoked or status source fails policy.
- Backend requires mTLS yet proxy omits an appropriate certificate.
- Backend rejects proxy certificate due to invalid CA, EKU, KU, or identity.
- Incompatible TLS algorithm or version.
- SNI or ALPN mismatches backend configuration.
- Backend unreachable or handshake times out.

Retry policies must avoid amplifying load while backends are failing. Bounded retries, backoff, and circuit breakers may be used, yet must never alter security decisions. Timeouts do not mean a certificate is valid; verification failures are not transient errors to ignore.

## 11. Certificate Lifecycle and Key Rotation

Re-encryption introduces certificate management requirements on both sides of the proxy:

1. The proxy's server certificate facing clients.
2. The proxy's client certificate facing backends when using mTLS.
3. Each backend's server certificate verified by the proxy.

Each group has separate owners, CAs, profiles, validity periods, and replacement schedules. A safe rotation workflow should:

- Issue the new certificate and verify SAN, KU, EKU, algorithms, and chain.
- Install the new key into protected storage.
- Verify key-access permissions for the exact proxy process.
- Update configuration and test handshakes before shifting full traffic.
- Permit a controlled overlap window if needed to avoid outages.
- Retire old certificates, keys, and connections after successful cutover.
- Revoke certificates when keys leak or identities are no longer permitted.
- Update trust stores and inventories across proxies/backends on schedule.

When rotating a CA, sequence trust-store updates to prevent outages without creating overly wide trust windows. You can deploy the new trust anchor first, issue new certificates, shift traffic, and then remove the old trust anchor once no dependencies remain.

## 12. Observability and Auditing Across Both Hops

To investigate incidents, separate the front-end TLS session from the back-end TLS session. One application request may traverse both sessions, yet each session has distinct peers, certificates, and errors.

Useful information includes:

| Event Group | Data to Record |
|---|---|
| Client-proxy TLS | TLS version, client cert verification outcome (if mTLS), fingerprint, issuer, and mapped identity. |
| Proxy-backend TLS | Target backend, reference identity, SNI, TLS version, backend verification result, proxy client cert, and mTLS result. |
| Application request | Request/trace ID, verified user principal or assertion, tenant, action, and resource. |
| Policy decision | Allow/deny, policy ID/version, reason code, and evaluation timestamp. |
| Connection errors | Failure stage, error code, timeout, trust/name/EKU error, or backend status. |

Do not log private keys, TLS traffic secrets, session keys, secret tokens, or unnecessary sensitive payloads. Logs must be tamper-protected and correlate both hops via controlled request IDs or trace IDs.

### 12.1. Distinguishing Front-Hop and Back-Hop Failures

If the client does not trust the proxy certificate, the fault lies on the client-proxy hop. If the proxy does not trust the backend certificate, the fault lies on the proxy-backend hop. If both TLS sessions succeed yet the backend denies access, the issue lies in identity mapping or application authorization.

Do not collapse all failures into "TLS failed". Hop-specific error codes and logs pinpoint the exact component needing fixes without loosening overall policies.

## 13. Example: Internal Proxy Calling Backend Service via mTLS

An organization has external clients calling `api.example.org`. The proxy accepts TLS, verifies client certificates against an allowed CA, maps client identity, and checks API call authorization. Then the proxy opens a new TLS session to `orders.internal.example`.

Workflow:

1. Client verifies the proxy's server certificate and establishes the first TLS session.
2. Proxy verifies the client certificate, checks status, and verifies proof of possession if mTLS is required.
3. Proxy maps the client certificate to a principal and determines whether the request may be forwarded.
4. Proxy connects to `orders.internal.example`, sends matching SNI, and verifies the backend's chain and SAN.
5. Backend requests mTLS; proxy presents its dedicated client certificate and proves control of its private key.
6. Backend verifies the proxy certificate and maps the proxy to an authorized service principal.
7. Proxy forwards the original client identity via a protected assertion carrying the orders service as audience and an appropriate lifetime.
8. Backend verifies the assertion, authorizes the request by client/tenant, and processes business logic.
9. Proxy and backend log separate events for TLS sessions and application decisions, correlated via trace ID.

In this example, the backend authenticates the proxy at the TLS layer and authenticates the original client identity at the application layer. The two identities serve different roles. If the proxy forwarded a client-supplied `X-User` header without stripping or verifying, the backend could be deceived even though downstream mTLS was completely valid.

## 14. Common Design Mistakes

| Mistake | Risk | Control |
|---|---|---|
| Encrypting client-proxy while sending plaintext proxy-backend | Data exposed on internal networks. | Establish a separate TLS session to backend. |
| Enabling encryption without verifying backend certs | Proxy may connect to rogue backends. | Verify chain, SAN, validity, EKU, and status. |
| Trusting SNI instead of hostname verification | Backend may present certificate for wrong identity. | Use independent reference identity and match SAN. |
| Assuming original client cert crosses into second session | Backend mistakes proxy identity for user. | Separate TLS proxy identity from delegated caller identity. |
| Forwarding client identity headers verbatim | Client can spoof user, tenant, or certificate identity. | Strip untrusted headers and mint assertions from verified data. |
| Backend accepts any cert from a broad CA | Unrelated proxies or workloads can call backend. | Scope trust, principals, and permissions per service. |
| Using one proxy certificate across all services/tenants | Enlarges blast radius if key leaks. | Separate certificates by role or trust domain. |
| Unpartitioned connection pools | May mix security contexts or identities across backends/tenants. | Partition pools and track application identity per request. |
| Retrying with plaintext HTTP when TLS fails | Drops protection right during errors. | Fail closed when peer verification fails. |
| Not cycling connections after cert rotation | Stale connections retain old auth state. | Enforce pool drain/close policies and establish fresh sessions. |
| Logging keys or session secrets | Creates secret leakage points. | Log only required metadata and error codes. |

## 15. Re-Encryption Design Checklist

Before placing proxy-to-backend TLS into production, verify:

1. It is explicitly defined that the proxy terminates TLS and establishes a new TLS session to backends.
2. Client-proxy and proxy-backend hops have independent trust stores, peer identities, and policies.
3. Proxy verifies backend certificate chain, SAN, validity, purpose, and status.
4. SNI and reference identity are configured consistently; SNI never replaces SAN checks.
5. Backend requires mTLS when needed and verifies proxy certificates against allowed CAs/profiles.
6. Proxy certificates map to least-privilege principals scoped to specific backends.
7. Original client identity is forwarded via assertions/headers set by the proxy from verified data.
8. Client-sent identity headers are stripped or overwritten prior to forwarding.
9. Assertions are bound to appropriate issuer, audience, expiration, and scope.
10. Proxy private keys are protected, excluded from deployment packages, and usable only by authorized processes.
11. Connection pools are partitioned by backend and trust context; application identity is handled per request.
12. No fallback to plaintext connections or skipping verification occurs on TLS failure.
13. Issuance, rotation, revocation, and old-connection draining procedures exist.
14. Certificate status and policy checks cover active sessions.
15. Logs distinguish the two TLS hops, identity mappings, and authorization decisions without containing secrets.
16. Tested spoofed backends, wrong SANs, untrusted CAs, revoked proxy certs, fake headers, wrong-audience assertions, and pool errors.

Re-encrypting connections between proxy and backend creates a new TLS hop with the proxy's own identity and private key. The proxy must verify the exact backend; the backend should authenticate the proxy via mTLS when required; original client identity must be forwarded via a verifiable application-layer mechanism. By separating the two TLS sessions, protecting proxy keys, constraining backend permissions, isolating connection pools, and logging each hop, the system both protects internal network data and prevents confusion between proxy identity and original user or device identity.
