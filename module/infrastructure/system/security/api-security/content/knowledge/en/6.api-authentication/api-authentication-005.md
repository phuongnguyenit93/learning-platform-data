# mTLS and Certificate Authentication

## 1. What Problem Does mTLS Solve?

In standard HTTPS, TLS authenticates the server to the client: the client checks the server's certificate to verify it is connecting to the right service, after which both parties establish an encrypted, integrity-checked channel. The server typically does not require the client to prove its identity at the TLS layer; the application authenticates the client using sessions, passwords, API keys, or access tokens.

**Mutual TLS (mTLS)** extends TLS so that the server also requires the client to present a certificate and prove possession of the corresponding private key. If the certificate was issued by a CA trusted by the server and passes policy checks, the connection can be authenticated at the device, workload, or calling service level.

mTLS is useful for machine-to-machine communication, service-to-service calls, internal APIs, partner connections, and systems requiring client identification at the connection layer. It reduces reliance on shared API keys and protects credentials via public-key cryptography. However, mTLS only authenticates a technical identity at the TLS layer. It does not independently determine the end user's identity, permission to read a specific record, permission to invoke an operation, or business limits.

## 2. How Does TLS Client Authentication Work?

During an mTLS handshake, the server sends its server certificate as in standard HTTPS and requests that the client send a certificate. The client sends the required certificate chain along with a handshake signature proving it possesses the corresponding private key. The server verifies the certificate chain against its trust store and client authentication policy.

```mermaid
sequenceDiagram
    participant C as API Client
    participant S as API Server
    C->>S: ClientHello
    S-->>C: ServerHello + Server Certificate
    S-->>C: CertificateRequest (request client certificate)
    C->>S: Client Certificate + CertificateVerify
    Note over S: Verify signature, chain, validity, and policy against local trust store
    S-->>C: Handshake complete or connection rejected
    Note over C,S: If successful, both parties protect the connection using session keys
```

The diagram illustrates the high-level flow. Message ordering and protection differ between TLS 1.2 and TLS 1.3; in TLS 1.3, most of the handshake after `ServerHello` is encrypted. Verifying the `CertificateVerify` signature proves the connecting party possesses the private key, while verifying the certificate chain establishes which CA attested to the public key and certificate attributes.

Once mTLS succeeds, both sides have a TLS channel and the server has client certificate details accepted by the TLS stack. The application must still map that certificate to an internal principal and enforce authorization.

The client certificate is verified during TLS connection establishment. With HTTP/1.1 keep-alive or HTTP/2 multiplexing, multiple requests can traverse the same connection and share that certificate identity. Thus, mTLS identifies the workload or connection endpoint; it does not automatically create a separate identity per user or per request. If a gateway uses a shared connection to call downstream services, the service usually sees the gateway's identity unless a separate authenticated delegation mechanism is used.

## 3. Components of Certificate Authentication

An X.509 certificate contains a public key and identity attributes signed by a CA. The corresponding private key must be kept secret on the client. Important components include:

| Component | Meaning | How to Use When Protecting APIs |
|---|---|---|
| Subject | Subject name in the certificate. | May carry identity info; do not rely solely on legacy CN strings to grant permissions. |
| Subject Alternative Name (SAN) | DNS name, URI, IP, or other identifier of the subject. | Typically the right place to represent workload/service identity. |
| Issuer | CA that signed the certificate. | Determines the trust chain and policy of CAs authorized to issue identities. |
| Serial number | Serial number assigned by the issuer. | Used for lookup, revocation, and investigation together with the issuer. |
| Validity | Start and end timestamps of validity. | Server checks that current time falls within the validity period. |
| Key Usage / Extended Key Usage (EKU) | Intended purposes of the key/certificate. | Client certificates must match the `clientAuth` purpose per policy. |
| Basic Constraints | Indicates whether the certificate is a CA. | Prevents leaf certificates from being used as CAs when unauthorized. |
| Signature and certificate chain | Issuer's signature and intermediate certificates. | Builds a path from the leaf to a configured trust anchor. |

The **trust store** holds CAs or trust anchors the server accepts to verify client certificates. The **key store** on the client holds the client's certificate and private key; the key store on the server holds the server's certificate and private key. Do not confuse the trust store with private key storage: the server does not need the client's private key, and the client does not need the server's private key.

Certificates may be issued by an internal CA, an organization's private PKI, or a workload identity management system. Having a valid signature on a certificate does not mean every service should trust it; trust scope must be configured by purpose and target entity.

## 4. Certificate Verification and Identity Mapping

The server must not stop at "the certificate is signed by a trusted CA." A complete client authentication policy must verify:

1. **Chain of trust:** build the chain from the leaf certificate through intermediate CAs to a configured trust anchor; verify signatures and CA constraints.
2. **Validity period:** certificates not yet valid or already expired must be rejected.
3. **Usage purpose:** verify Key Usage and EKU are suitable for client authentication.
4. **Name and identity:** check SAN according to organizational conventions, such as URI `spiffe://example.org/ns/payments/sa/checkout` or the workload's DNS name.
5. **Revocation status:** apply CRL, OCSP, or a revocation/denylist mechanism aligned with the PKI and risk requirements.
6. **Issuer policy:** trust only CAs/intermediates authorized to issue the required identity type; restrictions on subject/SAN, policy OIDs, or CA paths may be needed.

After the TLS stack verifies the certificate, the application must map the verified identity to an internal principal. For example, a SAN URI representing `service:checkout` can be mapped to principal `checkout-service`. Do not take an arbitrary CN string and treat it as an admin role. The identifier must be unique within the trust domain and bound to the appropriate issuer/policy.

If multiple CAs are trusted, the same SAN could appear across different trust domains. Therefore, when distinction is needed, principal mapping should consider both issuer/trust domain and SAN, rather than a single name attribute alone.

## 5. Designing PKI for APIs

A secure mTLS deployment starts with a certificate issuance and key management model, not just flipping a TLS flag on the server.

### CA Hierarchy and Trust Scope

- Keep the root CA in a highly protected environment, typically offline or backed by an HSM; use intermediate CAs for day-to-day issuance.
- Separate CAs or intermediates by environment, trust domain, or workload group when blast-radius isolation is needed.
- Do not place a broad public Web PKI root into an internal API's client trust store unless policy intentionally accepts every client certificate from that CA.
- Issue certificates only to verified workload identities; control which users or systems can request issuance, renewal, and revocation.
- Issue leaf certificates for endpoints; never grant CA permissions to ordinary workloads.

### Workload Identification

A certificate should represent a single workload or a service identity with a clear lifecycle. Use SAN URIs/DNS names following a stable convention, for example:

```text
spiffe://example.org/prod/ns/orders/sa/order-api
```

This identifier can map to a principal in the authorization system. Avoid relying on volatile attributes like pod IPs or random hostnames as the sole identifier if orchestration platforms can reassign them. Likewise, avoid sharing one certificate across an entire application or team: when one client is compromised, revocation and investigation blast radius become massive.

### Protecting Private Keys

- Generate private keys where they are used whenever possible to avoid transmitting keys through provisioning pipelines.
- Store keys in protected keystores, secret managers, TPMs, or HSMs depending on environment and risk level.
- Restrict file/key read permissions; never commit keys to Git, container images, build artifacts, or logs.
- Use algorithms and key sizes supported by the platform and approved by organizational policy; prefer modern TLS configurations.
- Maintain rotation, replacement, and revocation procedures when a workload is compromised or a key is suspected exposed.

## 6. Configuring mTLS on the API Server and Client

On the server, configure the server's own certificate, the trust store for client CAs, and client certificate enforcement mode. Example Spring Boot configuration with a TLS-capable servlet container:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/api-server.p12"
    key-store-type: PKCS12
    key-store-password: ${SERVER_KEYSTORE_PASSWORD}
    trust-store: "file:/run/secrets/client-ca-trust.p12"
    trust-store-type: PKCS12
    trust-store-password: ${CLIENT_TRUSTSTORE_PASSWORD}
    client-auth: need
```

`client-auth: need` requires the client to present a certificate; connections without a valid client certificate fail during the TLS handshake. `want` typically allows clients not to send a certificate and requests one only if available; exact behavior depends on the server/container. For endpoints mandating mTLS, do not use optional mode unless the application has an explicit alternative authentication policy.

The client must trust the API server's certificate and present its own certificate/private key. Illustrative configuration for a Java HTTP client using an SSL context constructed from key store and trust store:

```java
KeyStore clientKeys = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(Path.of(clientKeyStorePath))) {
    clientKeys.load(in, clientKeyStorePassword);
}

KeyStore serverTrust = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(Path.of(serverTrustStorePath))) {
    serverTrust.load(in, serverTrustStorePassword);
}

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
    KeyManagerFactory.getDefaultAlgorithm());
kmf.init(clientKeys, clientKeyStorePassword);

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
    TrustManagerFactory.getDefaultAlgorithm());
tmf.init(serverTrust);

SSLContext sslContext = SSLContext.getInstance("TLS");
sslContext.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);

HttpClient client = HttpClient.newBuilder()
    .sslContext(sslContext)
    .build();
```

The snippet assumes the key store contains the client's private key and certificate, and the trust store contains the CA used to verify the server. In real applications, load passwords from a secret manager, close streams properly, manage `SSLContext` lifecycle, and never disable hostname verification. Never use a trust manager that accepts all certificates or a configuration that skips hostname verification just to "get mTLS working."

Property names and detailed behavior may vary across Spring Boot versions, servlet containers, and Java runtimes; verify against your deployment version. Test TLS configuration at runtime because gateways, ingresses, or service meshes may terminate TLS before the application.

## 7. mTLS at API Gateways, Ingresses, and Service Meshes

In production architectures, TLS may terminate at a load balancer, API gateway, ingress controller, or sidecar proxy. Precisely identify which component verifies the client certificate and which component receives the verified identity.

Three common patterns:

| Pattern | Flow | What Needs Protection |
|---|---|---|
| mTLS terminates at gateway | Client mTLS with gateway; gateway calls downstream service. | Gateway must verify certificate and pass identity over a protected internal channel. |
| End-to-end mTLS to service | TLS is passed through or service terminates mTLS itself. | Service must verify client certificate and trust policy itself. |
| Two-hop mTLS | Client mTLS with gateway; gateway performs mTLS to service. | Original client identity and gateway identity must be distinguished; do not assume they are the same principal. |

If the gateway forwards identity via headers such as `X-Client-Cert` or `X-Authenticated-Principal`, the service may trust that header only when:

- Only the trusted gateway can connect to the service; no direct access paths bypass the gateway.
- The gateway strips any client-supplied headers with the same name and generates values itself after verifying the certificate.
- The gateway-to-service channel is protected, ideally using internal mTLS when appropriate.
- The service authenticates the proxy source and accepts headers only from explicitly configured proxies.
- Header formatting is standardized, avoiding passing raw certificates unnecessarily or unsafe string handling.

If clients can send principal headers themselves and the service trusts them, an attacker can spoof identities without possessing a certificate. This is a common trust-boundary flaw when deploying mTLS at gateways.

## 8. Certificate Authentication Does Not Replace Authorization

mTLS answers the question "which workload is establishing this connection?". The API must still answer "what is that workload allowed to do, on which objects, and under what conditions?".

For example, `order-api`'s certificate may permit calling `inventory:reserve` on the inventory service. It does not implicitly permit `admin:delete-user`, reading every tenant's data, or modifying payment amounts.

A processing pipeline should include:

1. TLS stack verifies the client certificate and private-key possession.
2. Application extracts the principal from the verified certificate or trusted proxy.
3. Authorization engine checks functional, object, tenant, and business conditions.
4. API validates payloads, enforces resource limits, and logs audit events per policy.

Do not equate workload identity with user identity. When a service calls another service on behalf of a user, transmit the user context in an authenticated and bounded manner, such as an access token with proper audience/scopes or an internal delegation mechanism. The certificate identifies the calling service; the token/delegation can identify the represented user. Both must be verified and properly linked to the request.

With OAuth 2.0, mTLS can also be used to authenticate confidential clients at the authorization server or bind access tokens to certificates (certificate-bound access tokens). When tokens are certificate-bound, the resource server must verify that the connection's certificate matches the thumbprint embedded in the token. Enabling mTLS only at transport without checking the token binding does not provide sender-constrained access tokens.

## 9. Certificate Lifecycle: Issuance, Rotation, and Revocation

Certificates have finite lifetimes. Lifecycle management must be automated to prevent outages from expired certificates and to respond rapidly when a private key is compromised.

### Issuance and Renewal

- Authenticate the workload before issuing a certificate; restrict allowed identities and SANs that may be requested.
- Issue certificates with lifetimes matched to automated renewal capabilities and risk levels. Short-lived certificates shrink the exposure window upon key compromise but require reliable issuance infrastructure.
- Renew automatically ahead of expiration; monitor issuance failures and alert on remaining validity time.
- During rotation, support a controlled overlap period so the new certificate works before the old certificate is retired.
- Do not share private keys across replicas if each workload instance can hold its own key.

### Revocation

When a certificate or private key is exposed, block the associated identity and replace the credential. Depending on PKI, status checks may use:

- **CRL (Certificate Revocation List):** list of revoked serial numbers published by the CA. Systems must refresh and check CRLs per policy.
- **OCSP (Online Certificate Status Protocol):** queries certificate status from a responder. Account for availability, timeouts, caching, and fail-open/fail-closed policies.
- **Internal denylist or policy engine:** blocks disabled fingerprints, serials, issuers, or SANs when rapid response is needed.

Not all TLS stacks or load balancers check CRL/OCSP identically; simply configuring a trust store does not mean revocation checking is active. Verify actual runtime behavior. For high-risk APIs, explicitly decide whether connections are rejected or allowed when revocation status cannot be checked, balancing availability against security impact.

When a key leaks, revoking the certificate is necessary but insufficient if a proxy or cache still accepts already-established sessions. Closing active connections, expiring sessions, updating trust/denylists, and revoking related tokens may be required. Know the propagation time of policy updates across the entire system.

## 10. Common Configuration Mistakes and Security Limitations

| Mistake | Consequence | Prevention |
|---|---|---|
| Trusting every certificate from an overly broad CA | Any client with a matching certificate from that CA can connect. | Use dedicated private CAs/intermediates and constrain SAN/issuer/policy. |
| Unintentionally accepting optional certificates | Requests without certificates still reach the application. | Use mandatory mode on mTLS endpoints; verify gateway and service configs. |
| Checking only CN or arbitrary name strings | Identities collide, map wrongly, or ignore trust domains. | Use standardized SANs, issuer/trust domains, and explicit mapping. |
| Sharing one private key across multiple services | One compromised service can impersonate multiple workloads. | Issue separate certificates/keys per workload or identity. |
| Disabling server hostname verification | Clients can connect to the wrong server or suffer MITM attacks. | Always verify server SAN/hostname and trust chain. |
| Trusting identity headers from clients | Clients spoof principals without any certificate. | Gateway strips incoming headers and sets them after verification; block direct access. |
| Lacking rotation/revocation processes | Exposed keys or expired certificates prolong risk or cause outages. | Automate renewal, alerting, revocation, and incident drills. |
| Treating certificates as admin privileges | Workload authentication is confused with authorization. | Enforce policies by function, object, tenant, and business rules. |
| Logging full private keys or secrets | Credentials leak into logs and analytics systems. | Never log private keys; log fingerprint/serial/issuer and principal as needed. |

mTLS also does not protect against a compromised workload whose private key is still being used legitimately. An attacker controlling the process can instruct the TLS stack to sign handshakes or send requests under that workload's identity. Combine mTLS with runtime hardening, least-privilege workload permissions, anomaly detection, quotas, and API authorization.

## 11. Testing and Monitoring mTLS

Testing must cover handshakes, identity mapping, and application-layer authorization:

| Test Case | Action | Expected Result |
|---|---|---|
| Valid certificate | Client presents certificate from trusted CA with valid SAN/EKU and validity. | TLS handshake succeeds; principal mapped accurately. |
| Missing certificate | Call mTLS-required endpoint without presenting a certificate. | Handshake rejected. |
| Untrusted CA | Use self-signed certificate or chain from CA outside trust store. | Rejected. |
| Expired/not yet valid | Use certificate outside validity period. | Rejected. |
| Wrong purpose | Certificate lacks EKU suitable for client authentication. | Rejected per policy. |
| Wrong SAN or issuer | Valid signature, but does not represent an allowed workload. | Principal not mapped or rejected. |
| Revoked | Use certificate listed in CRL/OCSP/denylist. | Rejected per configured revocation policy. |
| Wrong private key | Client fails to prove possession of the matching key. | Handshake fails. |
| Certificate rotation | Switch from old certificate to new one during overlap window. | No unplanned outage; old certificate retired on schedule. |
| Header spoofing | Send fake `X-Authenticated-Principal` through gateway or directly to service. | Header stripped/rejected; identity cannot be spoofed. |
| Unauthorized action | Workload has valid certificate but calls out-of-scope function or object. | TLS may succeed, but API returns permission denied. |

Monitoring should record the mapped principal, issuer, serial or fingerprint, remaining validity, handshake/authentication outcome, authorization decisions, endpoint, request ID, and connection source as appropriate. Do not log private keys, keystore passwords, tokens, or full certificates without clear need. Monitor expiring certificates, renewal errors, unusual issuer/SAN changes, handshake failure rates, access from unfamiliar workloads, and privilege escalation attempts.

## 12. Implementation Checklist

- [ ] Identified which endpoints require mTLS and which trust domains are accepted?
- [ ] Server enforces client certificates at the exact TLS termination point?
- [ ] Trust store contains only CAs/intermediates necessary for client authentication?
- [ ] Certificate chain, validity, EKU, SAN, and issuer/policy are verified?
- [ ] Principal mapping is unique and never relies on client-supplied headers?
- [ ] Private keys are protected and never packaged into source code or images?
- [ ] Automated certificate issuance, renewal, rotation, and revocation exist?
- [ ] Verified CRL/OCSP or denylist behavior when certificates are revoked?
- [ ] If TLS terminates at a gateway, downstream services trust identity only from authenticated proxies over protected internal channels?
- [ ] Authorization still checks function, object, property, tenant, and business conditions?
- [ ] Tests cover invalid/expired/revoked certificates, key mismatch, header spoofing, and unauthorized access?
- [ ] Logs/metrics/alerts support investigation without leaking private keys or secrets?

mTLS provides a strong connection-layer client authentication mechanism via certificates and proof of private-key possession. Its security value relies on tightly scoped trust stores, accurate identity mapping, protected private keys, and managed certificate lifecycles. Combined with per-endpoint authorization, data access controls, and monitoring, mTLS lets APIs reliably identify calling workloads while preserving the rule that every action must be authorized separately.
