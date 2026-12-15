# mTLS Authentication — Mutual TLS Authentication

## Learning objectives

In standard HTTPS, the client verifies the server's certificate to know it is connecting to the right website or API. With **mutual TLS (mTLS)**, the server also requests and verifies the client's certificate. Both ends of the connection prove control of the private key corresponding to their accepted certificate within the TLS session.

mTLS is commonly used to authenticate service-to-service traffic, workloads in internal infrastructure, partner APIs, devices, and certain enterprise applications using user certificates. However, **a valid certificate only verifies identity at a protocol boundary**. It does not by itself decide which endpoints a principal may call, which tenant's data it may read, or what actions it may perform on behalf of an end user.

This lesson belongs to the **Certificate authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module examines credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery.

After this lesson, you will be able to:

- Explain how TLS authenticates both server and client in mTLS.
- Distinguish certificates, private keys, CAs, trust stores, certificate chains, and workload identities.
- Describe how verifiers check certificate paths, intended usage, SAN, validity periods, and revocation status.
- Design identity mapping from certificates to stable principals without confusing authentication with authorization.
- Analyze risks when TLS terminates at proxies, service meshes, or gateways and how to protect forwarded context.
- Manage certificate lifecycles: issuance, distribution, rotation, revocation, and handling compromised private keys.
- Combine mTLS with access tokens, scopes, audiences, and permission checks at the target service.
- Test forged certificates, wrong CAs, wrong SAN/EKU, expired certificates, revoked certificates, and unauthorized access.

## 1. What is mTLS and what does it protect?

**TLS (Transport Layer Security)** establishes a protected communication channel between two endpoints: authenticating peers per configuration, negotiating session keys, and protecting confidentiality/integrity of data in transit.

In everyday HTTPS, certificate authentication occurs primarily on the client side: the browser verifies the server certificate and hostname. The server typically does not require a client certificate. With **mTLS**, both ends participate in certificate-based authentication:

- The client verifies the server certificate, trust chain, and hostname.
- The server asks the client to present a certificate, checks the trust chain and purpose, and verifies the client proves control of the private key.
- After a successful handshake, both sides use session keys to protect data on the connection.

mTLS fits when parties need to authenticate machines or workloads at the connection layer. For example, an order-processing service accepts TLS connections only from a payment workload whose identity was issued by a CA dedicated to the production environment.

### One-way HTTPS and mTLS

| Attribute | Standard TLS server authentication | mTLS |
| --- | --- | --- |
| Client verifies server certificate | Yes | Yes |
| Server requests client certificate | Usually no | Yes |
| Client proves control of client certificate's private key | Not required | Yes |
| Encryption/integrity of data in TLS | Yes | Yes |
| Automatically grants API permissions | No | No |
| Automatically identifies end user behind service | No | No |

mTLS is neither a separate encryption algorithm nor "a password sent as a certificate." It is a way of using TLS with **certificate authentication on both sides**.

### mTLS does not replace other security layers

A successful mTLS connection indicates that the peer presented a suitable certificate and proved control of the private key during the handshake. It does not by itself prove:

- Who the end user is if the connection is made by an intermediate service.
- That the service is allowed to call every API or every tenant.
- That the user account is still ACTIVE.
- That the current request is not abusive.
- That a token in the HTTP request has the right audience/scope or has not been revoked.
- That the certificate was not copied along with its private key elsewhere, if the key lacks extraction protection.

Thus, mTLS is usually **one peer authentication layer** in an architecture, combined with authorization, tokens, or identity delegation when needed.

## 2. Components of PKI and X.509 certificates

mTLS relies on public key infrastructure (PKI) and digital certificates, typically in X.509 format.

### Core components

| Component | Role |
| --- | --- |
| **Private key** | Secret used to sign/prove control; must be protected and never sent to peers |
| **Public key** | Corresponding public key, distributable via the certificate |
| **Certificate** | Binds a public key to a CA-verified identity/attributes, with validity period and intended usage |
| **Subject** | Identifying field inside the certificate; CN should not be assumed to always be a unique identity key |
| **SAN (Subject Alternative Name)** | Holds DNS names, URIs, IPs, or alternative identities by SAN type |
| **CA (Certificate Authority)** | Organization/service signing certificates and governing issuance policies |
| **Root CA** | Trust anchor configured as directly trusted |
| **Intermediate CA** | Intermediate CA signing end-entity or subordinate CA certificates |
| **Certificate chain** | Signature path from leaf certificate through intermediate CAs to a trust anchor |
| **Trust store** | Set of trust anchors/certificates configured for a verifier |
| **CRL/OCSP** | Mechanisms for distributing/querying certificate revocation status, depending on PKI and policy |

A certificate does not contain the private key. When issuing a certificate, the subject typically generates a key pair and submits a Certificate Signing Request (CSR) containing the public key and attributes to attest. The CA verifies identity/delegation per policy and signs the certificate. The private key must stay in a protected location.

### Key fields and extensions

- **Subject:** subject details, possibly including Common Name (CN).
- **Subject Alternative Name (SAN):** DNS, URI, IP, or other name types.
- **Issuer:** the CA that signed the certificate.
- **Validity:** Not Before and Not After.
- **Subject Public Key Info:** algorithm and public key.
- **Basic Constraints:** whether the certificate is a CA; path length limits if any.
- **Key Usage:** cryptographic purposes such as digitalSignature, keyCertSign, keyEncipherment per algorithm/profile.
- **Extended Key Usage (EKU):** purposes such as clientAuth or serverAuth.
- **Serial Number:** unique serial number scoped to the CA.
- **Signature Algorithm:** algorithm used by the CA to sign the certificate.
- **Policy, Name Constraints, CRL Distribution Points, AIA:** additional extensions per PKI policy.

A certificate with a valid CA signature can still be rejected if expired, wrong EKU, wrong name, wrong trust anchor, wrong policy, or failing required revocation checks.

### Certificate chain

```mermaid
flowchart TD
    R["Root CA — trust anchor configured on verifier"] --> I["Intermediate CA"]
    I --> L["Client certificate — public key and workload identity"]
    L --> P["TLS peer proves private key in handshake"]
    P --> V["Verifier validates chain, purpose, SAN, validity, and policy"]
    V --> A["Principal mapped per policy"]
```

The verifier must not trust a certificate merely because the client sent it along. It must build and validate the path to a configured trust anchor. Intermediate certificates can be sent by the peer during the handshake, while root trust anchors are normally sourced from the verifier's trust store.

## 3. How does an mTLS handshake work?

Handshake details depend on TLS version, cipher suite, and configuration. With TLS 1.3, a typical flow when the server requests client authentication can be summarized as:

1. Client sends ClientHello, including version parameters, cipher suites, and key share.
2. Server replies with ServerHello, selecting parameters and key share.
3. Server sends EncryptedExtensions; if client authentication is required, the server sends CertificateRequest at this stage.
4. Server sends Certificate, CertificateVerify, and Finished so the client verifies server identity and session keys.
5. Client checks server chain, purpose, and name per policy.
6. Client sends Certificate containing the appropriate chain, then sends CertificateVerify to prove control of the private key via a signature over the handshake transcript.
7. Client sends Finished; server verifies the client and completes the handshake.

The flow above omits details such as extensions and optional messages, while preserving the main TLS 1.3 order when the server requires client authentication. In TLS 1.2, messages and handshake mechanics differ.

### Simplified TLS 1.3 mTLS diagram

```mermaid
sequenceDiagram
    participant C as Client workload
    participant S as Server workload
    C->>S: ClientHello + key share
    S-->>C: ServerHello + key share
    S-->>C: EncryptedExtensions
    S-->>C: CertificateRequest
    S-->>C: Server Certificate chain
    S-->>C: CertificateVerify + Finished
    C->>C: Verify server chain and server name
    C->>S: Client Certificate chain
    C->>S: CertificateVerify (transcript signature)
    C->>S: Finished
    S->>S: Verify client chain and signature
    S-->>C: Handshake complete
```

Key point: sending a certificate only supplies the public key and identity metadata. **CertificateVerify** proves the peer controls the corresponding private key during the handshake. An attacker who merely copies a certificate file without the private key cannot complete a valid signature proof.

### TLS session resumption

TLS session resumption can use PSKs/session tickets to reduce handshake overhead. In some configurations, the client does not re-send its certificate on every resumption; client authentication assurance rests on the previously authenticated session context and how tickets are managed.

Therefore consider:

- Are tickets/sessions bound to the original client identity?
- Do tickets have lifetimes and can they be revoked if a certificate/key is compromised?
- When policies change or a certificate is revoked, must tickets be invalidated or resumption restricted?
- Is a valid resumed session clearly distinguished from a new unauthenticated connection?

Never assume every handshake/resumption re-runs full client certificate validation like a brand-new connection. Verify the behavior of your deployed TLS stack, proxy, and service mesh.

## 4. Validating client certificates properly

When a server receives a client certificate, verification does not stop at "the certificate signature is valid." The verifier must enforce a complete validation policy.

### 4.1. Certificate path validation

Steps typically include:

1. Build the chain from the leaf certificate to a configured trust anchor.
2. Verify each certificate's signature and CA constraints.
3. Check Basic Constraints, Key Usage, path length, and relevant policies.
4. Check validity period across the entire chain.
5. Verify EKU matches client authentication purpose.
6. Check name constraints and policies if required by the PKI profile.
7. Handle revocation status via CRL/OCSP or other managed mechanisms per policy.
8. Apply identity rules: SAN/URI/DNS or subject must match the expected workload/client.

### 4.2. EKU and Key Usage

A certificate issued for a TLS server must not automatically be accepted as a client certificate. EKU restricts intended usage:

- clientAuth: TLS Web Client Authentication.
- serverAuth: TLS Web Server Authentication.

Key Usage must align with the certificate's algorithm and profile. For example, handshake signatures require appropriate signing capability; never infer that any certificate with a public key can be used for every purpose.

The verifier must enforce exact PKI policies. If a trust store accepts a shared CA for multiple certificate types, additionally restrict EKU, name constraints, or use specialized CAs so certificates from other purposes cannot be used as client identities.

### 4.3. Identity verification with SAN

For servers, the client must verify that the server name (typically via SAN DNS/IP) matches the hostname it intends to connect to.

For clients, the server must map identity under an explicit convention, such as a SAN URI containing a workload identity. Do not use CN solely as an arbitrary string or email as a stable identifier if emails can change or be recycled.

Example SAN URI in a workload model:

```text
URI:spiffe://prod.example/ns/payments/sa/ledger
```

The verifier can map this URI to principal payments-ledger after the chain is validated and the CA trust domain is configured. A URI has no meaning on its own if the issuer is untrusted or policy lets anyone self-assert that SAN.

### 4.4. Validity period and revocation

Certificates with Not After are not eternal. Verifiers must check validity at handshake time with synchronized clocks and appropriate clock-skew policies.

Revoked certificates may not be detected instantaneously if verifiers skip CRL/OCSP checks, use stale caches, or fail-open when status services are unavailable. Explicitly decide:

- Use CRL, OCSP, OCSP stapling, or an internal registry?
- How long to cache revocation information?
- When status cannot be queried, fail closed for sensitive workloads?
- How to propagate revocation events to gateways, service meshes, and connection pools?
- Are open TLS connections terminated when a certificate is revoked?

Revoking a certificate does not necessarily close all established connections automatically. If immediate blocking is needed, the system requires mechanisms to close connections/sessions, update policies, and invalidate related tickets/tokens.

## 5. Mapping certificate identity to a principal

After validating the certificate, the application must convert the proven identity into an internal principal. This is the **identity mapping** step.

Good mapping needs:

- Stable, unique identifiers within a trust domain, such as SAN URI or a CA-managed subject identifier.
- Binding the identity to issuer/trust domain and environment (dev, staging, production).
- Never relying on display names, non-unique CNs, or IP addresses as principal keys.
- Procedures when a service changes name, namespace, or owner.
- Preventing the same certificate identity from mapping to multiple principals with incompatible permissions.
- Auditing certificate serial, issuer, SAN identity, and mapping results without logging private keys or secrets.

### Certificate authentication is not authorization

For example, mTLS verifies a connection originates from a workload with a SAN URI representing payments/ledger. That does not automatically mean this workload is permitted to:

- Read all banking data.
- Call admin endpoints.
- Act on behalf of any arbitrary user.
- Access another tenant.
- Call every service in the cluster.

Authorization must be checked separately by principal, action, resource, tenant, and policy.

| Layer | Question | Example |
| --- | --- | --- |
| TLS peer authentication | Does the peer control the accepted certificate's private key? | Valid certificate chain and valid CertificateVerify |
| Identity mapping | Which principal does the certificate represent? | SAN URI maps to payments-ledger |
| Service authorization | Which services/actions may the principal call? | payments-ledger may call ledger:post |
| End-user authorization | Which resources may the end user act on? | User has permission to transfer funds in their own account |
| Tenant isolation | In which tenants does the principal/user hold membership and rights? | Access only granted tenants |

### Service identity and end-user identity

In multi-tier architectures, one service may call another on behalf of a user. mTLS proves which workload is the **calling service**; it does not prove who the **end user** is.

If delegation is needed, requests must carry a controlled, issued/delegated token or context with explicit user subject, actor/service, audience, scope, and lifetime. The target service must check both the workload identity from mTLS and the delegated user context. Never trust an X-User-Id header set arbitrarily by an intermediate service without integrity-protected channels and contracts.

## 6. TLS termination at proxies and service meshes

mTLS only authenticates the two ends of a **specific TLS connection**. In architectures with load balancers, API gateways, or service meshes, you must know exactly where TLS terminates.

### Case A: TLS passthrough

The proxy forwards the TLS stream without decrypting it. Client and backend are the two TLS endpoints; the backend can directly request and verify the client certificate. The proxy itself does not see the HTTP payload.

### Case B: TLS termination at proxy

The client establishes mTLS with the proxy. The proxy verifies the client certificate and opens a new connection to the backend. The backend only sees the proxy as the TLS peer of the second connection, rather than directly verifying the original client certificate.

If the proxy forwards client identity via headers, the backend may trust those headers only when:

- The backend accepts connections only from authenticated proxies, ideally with dedicated proxy–backend mTLS.
- The proxy strips client-sent identity headers and generates the header itself only after verification.
- Context is integrity-protected and cannot be forged by another service.
- An explicit contract defines certificate fields, trust domains, verification timing, and revocation status.
- The backend still enforces authorization by resource/action and never treats certificate mapping as global privileges.

### Case C: mTLS between workloads in a service mesh

Sidecars/proxies can automatically issue workload certificates, authenticate peers, and encrypt connections. This reduces the burden of implementing TLS in each application, yet does not remove responsibilities:

- Managing CAs and trust domains.
- Workload-to-workload authorization.
- Separating environments and namespaces.
- Handling certificate rotation/revocation.
- Protecting the certificate-issuing control plane.
- Never trusting a workload solely because it resides in the same cluster.
- Checking end-user identity and authorization in the application.

### Proxy termination diagram

```mermaid
flowchart LR
    C["Client workload"] -->|"mTLS: client certificate verified"| P["Gateway / reverse proxy"]
    P -->|"Dedicated mTLS: gateway identity"| B["Backend API"]
    P -.->|"Protected principal context, if any"| B
    B --> A["Authorization by principal, action, resource"]
```

In this diagram, the backend authenticates the gateway over the second connection. If the backend must trust the original client identity, a protected context-forwarding mechanism and gateway controls are required. You cannot infer the original client certificate solely from a valid backend–gateway TLS connection.

## 7. Managing certificate and private key lifecycles

mTLS is only secure when private keys and certificates are managed throughout their lifecycle. A valid certificate with a copied private key lets an attacker impersonate the workload until revoked or blocked by other policies.

### 7.1. Provisioning

Provisioning typically includes:

1. The workload or identity management system generates a key pair.
2. The private key is generated in a secure place; sensitive workloads can use HSMs, TPMs, or platform key-protection mechanisms.
3. Generate a Certificate Signing Request (CSR) containing the public key and requested identity.
4. The CA/issuer verifies the workload has authority to request that identity.
5. The CA issues the certificate with SAN, EKU, Key Usage, and validity period per policy.
6. The certificate is distributed to the right workload; the private key does not travel alongside the certificate over insecure channels.
7. Record owner, serial, issuer, expiration, environment, and status in inventory.

Never allow a client to pick an arbitrary SAN and have the CA sign it without verifying ownership of that identity. If a workload in the payments namespace can obtain a certificate for admin or identity-service, the CA's trust boundary is broken.

### 7.2. Key distribution and storage

- Restrict private key read permissions to only the necessary processes/identities.
- Never put private keys in source code, container images, Git, logs, or build artifacts.
- Use secret managers, HSM/TPM, or suitable workload identity integrations.
- Encrypt at rest and protect distribution channels.
- Maintain an inventory tracking which key belongs to which workload, environment, and owner.
- Separate production keys from dev/test; avoid reusing the same key across multiple services unnecessarily.
- Restrict private key exportability if the platform supports non-exportable keys.

### 7.3. Rotation

Rotating certificates before expiration reduces outages. A safe workflow:

1. Issue the new certificate and deploy alongside the old certificate.
2. Ensure verifiers trust the new CA/chain during a controlled transition window.
3. Update workloads to use the new certificate/key.
4. Check handshakes, identity mapping, authorization, and telemetry.
5. Confirm no active connections still depend on the old certificate.
6. Revoke or remove the old certificate per policy.
7. Remove the old trust anchor when no workload needs it anymore.

Rotation must avoid both extremes: an overly long broad trust overlap widens the attack surface; dropping the old CA too early causes widespread outages.

### 7.4. When a private key is compromised

If private key copying is suspected:

- Revoke the corresponding certificate and flag the workload identity as at-risk.
- Stop or isolate the affected workload.
- Issue a new key pair/certificate through a workload identity verification process.
- Close connections and purge related sessions/tickets if policy requires.
- Inspect connection logs and principal actions during the exposure window.
- Assess whether the CA or issuance system was abused; if so, rotating CAs/intermediates and trust stores may be needed.
- Update downstream authorization or deny policies during investigation.

Swapping only the certificate file while keeping a compromised private key does not remediate the incident. You must generate a **new key pair** and revoke the old identity.

## 8. Combining mTLS with OAuth access tokens

mTLS and OAuth access tokens answer different questions:

- mTLS authenticates the peer at the connection layer and can supply workload identity.
- Access tokens represent access rights issued by an authorization server to a client/principal by audience and scope.
- Resource servers check both when policy requires: which workload the connection originates from and which actions the token permits.

### Certificate-bound access tokens

Some OAuth profiles allow binding access tokens to client certificates, such as the certificate-bound access token mechanism in RFC 8705. The resource server validates the token and matches the certificate thumbprint inside the token against the certificate used on the TLS connection.

This makes stolen token strings harder to reuse from another client, because the calling client must prove control of the private key corresponding to the bound certificate.

However:

- Implement the exact profile with issuer and resource server support.
- Never merely decode the certificate thumbprint claim while skipping token signature verification.
- Proxy termination must ensure certificate binding is verified at the right boundary.
- Tokens still require valid issuer, audience, scope, expiry, and revocation checks.
- Certificate-bound tokens do not replace resource-level permission checks.

### Distinguishing mTLS, bearer tokens, and certificate-bound tokens

| Mechanism | Proof | Primary risk |
| --- | --- | --- |
| Bearer access token | Anyone holding the token can present it | Stolen tokens can be replayed if unexpired/unrevoked |
| mTLS client certificate | Peer proves control of the certificate's private key | Private key exposure, CA mis-issuance, overly broad authorization |
| Certificate-bound access token | Valid token and TLS connection uses the exact bound certificate | Mapping/proxy errors or out-of-sync token/certificate lifecycles |

## 9. mTLS for end users and workloads

### Workload-to-workload

This is the common case: services, agents, gateways, devices, or workloads need to authenticate each other. SPIFFE/SPIRE or internal PKI platforms can issue short-lived workload identities. Even with automated platforms, trust domains, SANs, CAs, authorization, and lifecycles must still be checked.

### Client certificates for users

Some organizations issue certificates to employees, smart cards, or managed devices. Users may need a PIN to unlock the private key on a smart card. Here you must distinguish:

- The certificate identifies the public key and CA-attested identity.
- The handshake signature proves control of the private key.
- A PIN may unlock the key locally on the device, yet the remote verifier does not automatically know a PIN was entered unless the protocol/authenticator provides suitable evidence.
- A user holding a certificate does not mean they may access every application.
- Lost smart cards or suspected PIN/key compromise require revocation, reissuance, and recovery processes.

In browsers, client certificate prompts can cause friction, confuse selection among multiple certificates, and complicate personal device support. Design enrollment, UX, fallbacks, and accessibility; do not force client certificates onto every product if passkeys/OIDC serve the need better.

## 10. Example mTLS configuration in a Java application

Exact configuration depends on framework and version. The example below illustrates Spring Boot using an HTTPS listener and a trust store containing CAs permitted to issue client certificates.

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:server-keystore.p12
    key-store-type: PKCS12
    key-store-password: value-from-secret-manager
    trust-store: classpath:client-ca-truststore.p12
    trust-store-type: PKCS12
    trust-store-password: value-from-secret-manager
    client-auth: need
```

client-auth: need requires the client to supply a certificate during the handshake. want requests it but can allow clients without certificates to proceed; if using want, the application must clearly separate endpoints allowing anonymous access and avoid treating connections without certificates as authenticated.

Notes:

- The trust store must contain appropriate trust anchors/CAs for client certificates, not arbitrarily imported system CAs.
- The server key store contains the server's private key and certificate chain.
- Passwords in the example come from a secret manager or deployment environment; never commit real values into configuration.
- TLS configuration does not automatically map SANs to business principals; mapping and authorization are required in the application.
- When deployed behind a proxy, listener configuration and trust boundaries differ from when the application terminates TLS directly.

### Java example: policy after TLS verifies the peer

Applications should receive principals verified by the TLS stack/framework. Never manually read certificates from client-sent headers. The example below models workload authorization after identity mapping:

```java
import java.util.Set;

record WorkloadPrincipal(
        String trustDomain,
        String workloadId,
        Set<String> authorities
) {}

enum Operation {
    READ_LEDGER,
    POST_PAYMENT,
    ADMINISTER_CERTIFICATES
}

class WorkloadPolicy {
    static boolean isAllowed(
            WorkloadPrincipal principal,
            Operation operation) {

        if (principal == null
                || !"prod.example".equals(principal.trustDomain())) {
            return false;
        }

        return switch (principal.workloadId()) {
            case "payments/ledger" ->
                    operation == Operation.READ_LEDGER
                    || operation == Operation.POST_PAYMENT;
            case "identity/certificate-manager" ->
                    operation == Operation.ADMINISTER_CERTIFICATES;
            default -> false;
        };
    }
}
```

WorkloadPrincipal in the example must be constructed from a certificate that passed path validation and policy-compliant SAN mapping. Never construct it from request JSON. The operations list is illustrative; real systems must check resources, tenants, delegation, and workload status.

### Pseudocode checking a peer certificate

```java
// PSEUDOCODE: exact API depends on TLS framework.
X509Certificate[] peerChain = tlsSession.getPeerCertificates();

VerifiedCertificateIdentity identity =
        certificateVerifier.verify(
                peerChain,
                trustedClientCaSet,
                requiredEku = "clientAuth",
                requiredSanUriPrefix = "spiffe://prod.example/"
        );

WorkloadPrincipal principal =
        identityMapper.map(identity);

authorizationService.requireAllowed(
        principal,
        requestedOperation,
        requestedResource
);
```

This is pseudocode illustrating the steps. In Java applications, the TLS stack typically already executes certificate chain verification during the handshake; do not implement path validation yourself with a few expiration checks. The application retrieves the peer principal/certificate from the framework's security API, then applies mapping and authorization per policy. If the framework runs behind a proxy, clarify whether the principal comes from the current TLS peer or a gateway-protected context.

## 11. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting any certificate sent by client | Self-signed or untrusted-CA certificates accepted | Validate chain to a configured trust anchor |
| Trust store contains too many CAs | Unrelated CAs can issue unexpected identities | Use dedicated CAs and restrict EKU/SAN/policy |
| Checking only that certificate is unexpired | Ignores issuer, chain, EKU, SAN, revocation | Use full TLS path validation and identity policy |
| Using CN as unique identifier | CN can collide, change, or be unnormalized | Use stable SAN/URI and mapping by issuer/trust domain |
| Accepting serverAuth certificate as client | Wrong-purpose certificate used to authenticate client | Check EKU and Key Usage |
| Failing to protect private key | Attackers copying key can impersonate workload | HSM/TPM/secret manager, least privilege, and rotation |
| Terminating TLS at proxy then trusting arbitrary headers | Client spoofs principal or certificate identity | Protect proxy–backend, strip client headers, ensure context integrity |
| Treating successful mTLS as admin | Valid workload holds overly broad permissions | Authorization by action/resource/tenant |
| Not synchronizing revocation | Revoked certificates still work via existing connections/tickets/caches | Revocation policy, close connections, invalidate sessions/tickets |
| Replacing only the certificate on key compromise | Old private key remains usable | Generate new key pair, revoke old cert, investigate |
| Using dev certificates in production | Weak environment becomes an entry point to production | Separate CAs, trust stores, namespaces, and policies per environment |
| Ignoring TLS resumption | Resumed sessions retain stale context after policy changes | Manage ticket lifetimes, rotation, and invalidation |
| Substituting certificate identity for user identity | Service treated as the end user | Separate workload principal and delegated user context |
| Skipping server hostname verification | Client connects to wrong server despite valid chain | Verify SAN hostname per expected endpoint |

## 12. mTLS test matrix

| Case | Input/action | Expected result |
| --- | --- | --- |
| Valid client certificate | Trusted chain, right EKU/SAN, unexpired, valid proof-of-possession | Handshake succeeds; principal mapped |
| Missing client certificate when client-auth is need | Client sends no certificate | Handshake fails |
| Untrusted self-signed certificate | Chain does not reach trust anchor | Handshake rejected |
| Wrong CA/trust domain | Certificate from dev CA sent to production | Rejected |
| Expired | Not After has passed | Rejected |
| Not yet valid | Not Before is in the future | Rejected |
| Wrong EKU | Only serverAuth present, lacking appropriate client purpose | Rejected per policy |
| Wrong SAN | URI/DNS does not belong to an authorized workload | Principal not mapped; rejected |
| Revoked certificate | CRL/OCSP/registry reports revoked | Rejected per revocation policy |
| Mismatched private key | Certificate sent without proving corresponding private key | Handshake fails |
| Valid certificate without API permission | Peer authenticates successfully yet calls out-of-policy operation | 403 / deny |
| Tenant A service calls tenant B resource | Valid workload identity but lacks delegation/membership | Rejected |
| Proxy forwards client-set header | Client sends spoofed X-Client-Cert header | Header stripped/untrusted |
| Backend receives direct request bypassing gateway | Lacks valid service identity | Connection rejected |
| New certificate during rotation | Trust overlap matches policy | New connection succeeds with new identity |
| Old certificate after overlap ends | Old CA/cert removed or revoked | Rejected |
| Key compromised | Old cert revoked, new key issued | Old cert rejected; new cert works |
| TLS session resumption | Ticket created before policy change | Behaves per defined ticket lifetime/revocation policy |
| Client verifies server with wrong hostname | Valid chain, but SAN does not match host | Client rejects connection |
| Valid user certificate while account suspended | TLS handshake authenticates certificate successfully | Application denies access per account status |

Beyond unit/integration tests, test CA rotation, OCSP/CRL outages, clock skew, key compromise, multiple certificates in trust stores, long-lived keep-alive connections, proxy failover, and session resumption. Log rejection reasons safely without logging private keys, tokens, or secrets.

## 13. mTLS design checklist

Before deployment, answer:

1. **Peer:** Which clients/servers must prove identity? Is mTLS needed for all connections or specific workloads/APIs?
2. **Trust anchor:** Which CAs are trusted in this environment? Is the trust store overly broad?
3. **Path validation:** Are chain, Basic Constraints, Key Usage, EKU, validity, policy, and revocation checked as required?
4. **Identity mapping:** Using SAN DNS/URI or another identifier? Is it unique, stable, and bound to issuer/trust domain?
5. **Private key:** How is the key generated, stored, accessed, and rotated? Can it be exported or copied?
6. **Authorization:** After mTLS, which operations/resources/tenants can the principal call? Are workloads and end users separated?
7. **Proxy:** Where does TLS terminate? Does the backend verify the client directly or trust gateway-protected context?
8. **Lifecycle:** Are inventory, expiry alerts, rotation overlaps, revocation, and key compromise procedures in place?
9. **Resumption:** Do tickets/sessions retain stale identities too long after revocation or policy changes?
10. **Token binding:** Should OAuth access tokens be bound to certificates? Does the resource server validate thumbprints and tokens per profile?
11. **Failure modes:** When CA/OCSP/CRL/control plane is unavailable, does denial behavior match risk?
12. **Observability:** Can issuer, serial, SAN identity, principal, operation, and outcome be audited without exposing secrets?

## 14. Practice exercise

A company has three services: web-api, payment-service, and ledger-service. Currently all services communicate over an internal network using HTTP. Operations plans to enable mTLS at the API gateway, after which the gateway sends an X-Client-Cert-CN header to the services. The gateway's trust store contains both development and production CAs. payment-service is permitted to call every endpoint on ledger-service. Certificates are issued once with no rotation process; when a key is compromised, the team only deletes the certificate file from the machine.

**Requirements:**

1. Draw trust boundaries before and after enabling mTLS; identify which connections are genuinely mutually authenticated.
2. Analyze why a CN header after TLS termination is insufficient as a trusted principal.
3. Design environment-separated CAs/trust stores, SAN identities, EKU, and principal mapping.
4. Propose operation/resource-scoped authorization between payment and ledger, plus how to pass end-user context if needed.
5. Design provisioning, private key protection, rotation, revocation, and handling of old sessions/tickets/connections.
6. Write tests for wrong-CA certificates, wrong SAN/EKU, expired, revoked, spoofed proxy headers, over-privileged services, and key compromise.

**Self-assessment hints:** mTLS authenticates peers and protects the channel; CA/trust stores govern who can present accepted identities; SAN mapping determines the principal; authorization governs what the principal does; key/certificate lifecycle governs whether that identity remains trusted. No single layer completely replaces the others.

---

**Key takeaway:** mTLS is only valuable when **certificate chain, private-key proof, intended usage, identity, and policy** are all verified at the proper boundary. After the handshake, the application must still map the principal, enforce authorization, separate workload from end-user identity, and manage revocation/rotation. A valid certificate proves the peer controls a trusted key; it does not grant business access permissions on its own.
