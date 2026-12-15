# Certificate Authentication Flow — Digital Certificate Authentication

## 1. What is certificate authentication?

**Certificate authentication** (digital certificate authentication) is an identity verification method based on a public-key certificate and proof that the connecting party controls the **corresponding private key**. The certificate is typically an X.509 certificate issued by a Certificate Authority (CA). It contains the public key, subject information or Subject Alternative Name (SAN), validity period, intended usage, and the issuer's signature.

For example, an internal service allows an application server to connect to the payment API only if the application server presents a valid client certificate and proves that it holds the corresponding private key. The API checks the trust chain, intended usage, identity in the certificate, and service policy before accepting the connection.

In the **Certificate authentication** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this flow connects to credentials, passwords, MFA, passkeys, tokens, sessions, identity linking, and account recovery. Learners need to understand PKI trust boundaries, how identity and key control are verified, and how to prevent spoofing, replay, certificate misuse, and login abuse.

**A valid certificate alone does not prove that the sender holds the private key.** A certificate is public data signed by a CA. In TLS client authentication, the client must also generate cryptographic proof during the handshake (for example, the \`CertificateVerify\` signature in TLS 1.3) to prove control of the private key. Simply uploading a certificate file without proof of possession does not let the server verify that the sender controls the credential.

### Core components

| Component | Role |
| --- | --- |
| **Private key** | Secret used to sign or perform cryptographic operations; must be protected and never sent to the server. |
| **Public key** | Corresponding public key; can be shared and used to verify signatures. |
| **X.509 certificate** | Binds a public key to an identity/attributes as attested by a CA. |
| **CA (Certificate Authority)** | Issues and signs certificates according to identity verification policy. |
| **Trust anchor** | Preconfigured point of trust, typically a root CA or trusted key. |
| **Relying party / verifier** | Party that verifies the certificate, proof of key possession, and maps the identity to an account/permissions. |
| **PKI** | Public key infrastructure: CAs, certificates, policies, issuance, renewal, revocation, and status distribution. |

## 2. Distinguishing server authentication, client authentication, and mTLS

TLS is commonly used to protect the channel and authenticate the server. In a standard HTTPS connection, the browser checks the server certificate to ensure it is connecting to the right website according to the domain name and trust chain. **Client certificate authentication** adds a requirement for the server to ask the client to prove its identity with a certificate.

| Type | Party presenting certificate | Verifying party | Example |
| --- | --- | --- | --- |
| **TLS server authentication** | Server | Client | Browser checks the website's certificate. |
| **TLS client authentication** | Client | Server | API requires the calling application's certificate. |
| **Mutual TLS (mTLS)** | Both server and client | Each party verifies the other | Two workloads authenticate each other before exchanging data. |

**mTLS** does not mean the two parties merely send certificates to each other. Each party must verify the certificate against its own trust store, expected name/identity, intended usage, and policy; at the same time, TLS proves control of the private key.

A website with valid HTTPS does not necessarily require a client certificate. Conversely, an internal system may use mTLS between services without user password interaction. You must determine whether the authenticated subject is a **user, device, workload, or application** before designing the policy.

## 3. PKI trust boundary model

A certificate authentication flow passes through multiple parties:

~~~mermaid
flowchart LR
    O["Subject / workload<br/>holds private key"]
    CA["CA / PKI<br/>verifies and issues"]
    C["X.509 certificate<br/>public key + identity + signature"]
    V["Verifier / API<br/>checks chain + proof"]
    T[("Trust store<br/>trust anchors / policy")]
    M[("Identity mapping<br/>subject/SAN → principal")]
    A["Authorization<br/>resource permissions"]
    O -->|"CSR / enrollment flow"| CA
    CA --> C
    C -->|"Presents certificate"| V
    O -->|"Proof of possession"| V
    T --> V
    V -->|"Verified identity"| M
    M --> A
~~~

The diagram is a conceptual model; in practice, a CA may be split into a root CA, intermediate CA, registration authority (RA), issuance service, and certificate repository. Key boundaries:

1. **What does the CA attest to?** The CA should only sign attributes permitted by its verification process and issuance policy.
2. **Whom does the verifier trust?** Trust anchors and policies must be configured from a trusted source, not taken arbitrarily from certificates sent by the client.
3. **Who holds the private key?** The TLS handshake or corresponding protocol requires proof of possession.
4. **How is the identity interpreted?** Subject/SAN is mapped to a principal according to specific rules; do not infer permissions from an arbitrary name string.
5. **What is the subject allowed to do?** Authorization is performed after authentication, scoped to tenant, API, and resource.

If a CA is compromised or mis-issues a certificate, the signature may still be cryptographically valid, but the identity binding is no longer trustworthy. Therefore, certificate authentication depends on both **cryptography and PKI governance**.

## 4. X.509 certificate structure to understand

An X.509 certificate typically has the following key fields and extensions:

| Field/extension | Meaning | How the verifier uses it |
| --- | --- | --- |
| **Subject** | Subject name in X.500 structure. | Identifying information; CN should not be assumed to be a unique identifier key. |
| **Subject Alternative Name (SAN)** | List of identifiers such as DNS name, URI, IP, or email depending on type. | Usually where the identity to match by subject type is stored. |
| **Issuer** | Issuing CA of the certificate. | Used to build the certificate chain and identify the signer. |
| **Serial Number** | Certificate identifier scoped to the CA. | Used to identify the certificate and look up revocation status together with the issuer. |
| **Validity (Not Before/Not After)** | Time range during which the certificate is valid. | Reject certificates not yet valid or expired, taking time policy into account. |
| **Basic Constraints** | Indicates CA or end-entity and path length limit. | Prevents a leaf certificate from being used as a CA. |
| **Key Usage** | Permitted cryptographic key usages. | Checks whether the key may be used for the required purpose. |
| **Extended Key Usage (EKU)** | Extended usage purposes, e.g., serverAuth/clientAuth. | Ensures the certificate is used in the right role. |
| **Certificate Policies** | CA policy/assurance statements, if present. | Enforces the system's trust policy requirements. |
| **Authority/Subject Key Identifier** | Key identifier hints within the chain. | Assists path building; does not establish trust on its own. |
| **CRL Distribution Points / AIA** | CRL distribution point or issuer/OCSP location information depending on extension. | Helps retrieve chain/status information; only trust sources that comply with policy. |

For website certificates, hostname verification typically relies on **SAN** following hostname verification rules. For client certificates, the system must define which SAN/Subject attribute represents the client or workload and bind it to the provisioned identity. Do not write logic like "if CN contains the word admin, grant administrative privileges."

## 5. TLS client certificate authentication flow

In TLS 1.3, the server can request a client certificate during the handshake using the \`CertificateRequest\` message. The client responds with an appropriate certificate chain and proves control of the private key via a signature in \`CertificateVerify\`. The server validates the chain, signature, and policy before treating the client as authenticated.

~~~mermaid
sequenceDiagram
    participant C as Client / workload
    participant S as TLS server / API
    participant P as PKI / trust store
    C->>S: ClientHello
    S-->>C: ServerHello + server certificate + CertificateRequest
    C->>C: Verify server certificate and expected identity
    C->>S: Client Certificate chain
    C->>S: CertificateVerify (sign transcript with private key)
    C->>S: Finished
    S->>P: Build/validate chain, policy, status
    S->>S: Verify CertificateVerify and map principal
    S-->>C: Finished / handshake complete if valid
    C->>S: Send API request over TLS channel
    S->>S: Authorization by principal and resource
~~~

The conceptual diagram may omit some TLS messages and transcript details. The exact sequence depends on the TLS version, configuration, and library. In TLS 1.3, client certificate authentication can occur during the initial handshake or via post-handshake authentication if both sides support and configure it appropriately.

### Server-side verification steps

1. Receive the certificate chain presented by the client.
2. Build a certification path to a configured trust anchor; verify signatures on every link.
3. Check validity period, Basic Constraints, Key Usage, EKU, name constraints, policy, and path validation conditions per standard/library.
4. Check revocation status per policy (CRL/OCSP or internal PKI mechanism).
5. Verify that the client proved control of the private key in the handshake; the signature must match the transcript and public key.
6. Map the verified SAN/Subject identity to an internal principal.
7. Check whether the principal is allowed to connect and perform the request.

**Do not merely check that the certificate was signed by some CA.** You must determine whether that CA is in the appropriate trust domain, whether the certificate is intended for the right role, has the right name/identity, and has not been revoked per policy.

## 6. PKI: certificate issuance, renewal, and management

### 6.1. Enrollment and Certificate Signing Request (CSR)

A certificate issuance workflow typically includes:

1. The subject generates a key pair in a protected location; the private key does not need to leave the device/HSM/TPM if supported by the mechanism.
2. The subject creates a **CSR** containing the public key and proposed attributes (e.g., SAN).
3. The RA/CA or enrollment service verifies the identity and authority to request the certificate per policy.
4. The CA validates the CSR, profile policy, Key Usage/EKU, and signs the certificate.
5. The subject receives the certificate and installs it on the appropriate workload/device; verifiers trust the CA via their own trust store.

A CSR is typically signed with the corresponding private key to prove the sender has the ability to create a request with that key. However, the CSR signature **does not by itself verify human identity or the right to be issued an arbitrary SAN**. The CA/RA must verify authority over the requested attributes before signing.

### 6.2. Renewal and rotation

Certificates have a finite lifetime. Systems need to:

- Track expiration dates and renew early enough before expiration to handle incidents.
- Have a key/certificate replacement workflow; decide whether to keep or generate a new key per policy.
- Update trust stores and chains in the proper order; test compatibility between client and server.
- Revoke the old certificate when the private key is suspected of compromise or the subject is no longer authorized.
- Have monitoring in place to prevent expired certificates from causing widespread service outages.

**Rotation does not equal revocation.** Normal renewal creates a new certificate and transitions services to use it; revocation declares that an old certificate is no longer acceptable before its expiration for a specific reason. The two operations require separate plans.

### 6.3. Protecting the private key

The private key is the most critical secret in this model. You can use:

- An HSM or TPM to hold keys and perform signing without exporting the private key.
- Access permissions scoped to service identity, process, and administrative role.
- Appropriate file permissions, secret stores, and encryption if the key must be stored in a form accessible to the workload.
- Controlled backup/restore procedures; never copy keys into logs, images, repositories, or support tickets.
- Auditing of key creation, usage, export, rotation, and deletion operations.

If the private key is copied, an attacker can prove control of the credential until the certificate is revoked or other controls block it. Protecting the key is therefore just as important as protecting a password verifier or TOTP secret.

## 7. Building and verifying the certificate chain

A common certificate chain:

~~~text
End-entity certificate (client/server)
            |
            v
Intermediate CA certificate
            |
            v
Root CA / configured trust anchor
~~~

The verifier must build and validate the **certification path** against a configured trust anchor. The certificate chain sent by the client may include intermediate certificates, but the client must not be allowed to choose its own root CA to force the verifier to trust it.

Key checks:

- The signature of each certificate in the path is valid.
- Issuer/subject and key relationships match to link the path.
- Basic Constraints identifies CAs; path length and name constraints are respected.
- Each certificate's validity period is current.
- Key Usage/EKU matches client authentication or server authentication.
- Certificate Policies and cryptographic algorithms satisfy the trust policy.
- The trust anchor belongs to the right environment/organization/tenant.
- Revocation status is handled according to policy.

### Why is a "signed certificate" not enough?

A certificate with a valid signature could still:

- Be issued by a CA not in the service's trust store.
- Be issued for a website server but used as a client certificate.
- Have a SAN that does not match the principal expected by the API.
- Be expired or revoked.
- Belong to a different tenant or environment.
- Have a valid trust chain but not be permitted by policy for the requested action.

Therefore, **path validation, purpose validation, and identity mapping** are three distinct steps, all of which are necessary.

## 8. Certificate revocation and status

A certificate may need to be revoked before its expiration date if the private key is compromised, a device is lost, a subject leaves the organization, identity attributes are wrong, or the CA discovers mis-issuance.

### CRL and OCSP

| Mechanism | How it works | Trade-offs |
| --- | --- | --- |
| **CRL (Certificate Revocation List)** | The CA publishes a list of revoked serial numbers; the verifier downloads and checks it. | Can be cached and checked offline, but the list can grow large or update slowly. |
| **OCSP (Online Certificate Status Protocol)** | The verifier queries a responder for the status of a specific certificate. | Can update faster, but depends on the network/responder and has privacy considerations. |
| **OCSP stapling** | The server attaches a signed OCSP response in a suitable handshake. | Reduces client queries and improves privacy; still requires checking response signature/validity. |
| **Internal PKI / workload status** | A service manages identity and certificate lifecycle, potentially supporting automated revocation/rotation. | Depends on the architecture and consistency of the management system. |

### Fail-open or fail-closed when revocation cannot be checked?

There is no single right choice for every system. The decision must come from the **risk policy**:

- For high-assurance systems, if revocation checking is mandatory and the responder is unavailable, it may be necessary to reject the connection or enter a temporarily unavailable state.
- For some systems with different operational constraints, using cached status that is still within its validity window may be allowed; data age limits and monitoring must be enforced.
- Never silently treat a certificate as "good" without evidence when policy does not allow it.

OCSP/CRL does not replace key lifecycle management. When a key is compromised, you must determine the scope, revoke related certificates, issue new keys/certificates, and review sessions/tokens issued from that identity.

## 9. Mapping identity from certificate to account

After verifying the certificate and proof of possession, the application needs to map the certified identity to an internal **principal**. Attributes that may be used include:

- SAN URI containing a workload identifier per organizational convention.
- SAN DNS for host or service identities with stable DNS names.
- SAN email in certain cases with a clear verification policy.
- Subject DN or serial/issuer pair according to a specific PKI profile.
- URI/SPIFFE ID in workload identity environments if the system implements that model.

Do not use CN alone as an account key if there is any chance of collision, change, or mis-issuance. A certificate identifier should be scoped within an **issuer/trust domain**. An issuer + serial pair can identify a specific certificate; the principal should typically rely on a stable SAN/subject identifier per a CA-verified profile.

Mapping example:

~~~text
Certificate identity:
  issuer:    CN=Company Workload Intermediate CA
  SAN URI:   spiffe://corp.example/ns/payments/sa/checkout
  EKU:       clientAuth

Internal principal:
  workload_id: payments/checkout
  tenant:      finance
  environment: production
~~~

The example above is conceptual data. Do not grant permissions simply because the SAN string contains the word \`payments\`; you must verify the issuer/trust domain, issuance profile, exact identity, and workload status in the management system.

### Authentication differs from Authorization

A certificate can prove that a workload is \`payments/checkout\`, but that does not mean the workload is allowed to read all payment data. The API must still check:

- Is the principal active and belonging to the right tenant?
- Which resource/action is the request targeting?
- Does the workload have the required scope/role?
- Have permissions been revoked or restricted by environment?

Do not turn "having a certificate from the internal CA" into system-wide administrative privileges.

## 10. Certificate authentication for users and for workloads

### Users

A client certificate can be installed in the operating system, a smart card, or a security device. The browser/OS can display a certificate selection dialog. The server verifies the chain and proof of possession, then maps the certificate to an internal user.

Issues to handle:

- Users having multiple certificates or expired certificates.
- Whether the certificate is issued for a shared device or an individual account.
- How to replace the certificate when changing machines or losing a smart card.
- Logging in through a reverse proxy/load balancer and how verified identity information is forwarded to the application.
- Additional step-up or MFA for privileged actions if a single certificate does not meet the required assurance level.

Do not assume a client certificate always proves that **a specific person is sitting in front of the machine**. If the certificate is bound to a device, it authenticates the device or device key; additional user verification is needed if policy requires human authentication.

### Workload/service-to-service

In microservices systems, mTLS can authenticate calling and receiving services. Certificates typically have automated lifecycles, short lifetimes, and identities scoped by namespace/service account. Workload identity platforms can issue dynamic certificates, perform automatic rotation, and maintain dedicated trust domains.

Benefits:

- Eliminates distributing a single long-lived static password/API key for all services.
- Enables service identity verification at the transport layer.
- Supports encryption and mutual authentication on the connection channel.
- Enables policies based on principal rather than IP address alone.

Limitations:

- A compromised private key or workload runtime can still use the valid identity.
- A certificate does not inherently limit business permissions; authorization is still required.
- Misconfigured trust stores, CAs, and issuance workflows can create overly broad trust.
- TLS termination at a proxy can change where the application sees the client identity.

## 11. TLS termination, proxies, and identity forwarding

In real-world architectures, TLS/mTLS may terminate at a load balancer, API gateway, or service mesh proxy instead of the final application. In that case, you must determine **which component verified the client certificate** and how the result is forwarded.

~~~mermaid
flowchart LR
    C["Client certificate + proof"]
    G["Gateway / ingress<br/>terminates mTLS"]
    H["Backend service"]
    P["Policy / identity mapping"]
    C -->|"TLS handshake"| G
    G -->|"Verified principal info<br/>over protected internal channel"| H
    H --> P
    X["Untrusted client"] -.->|"Spoofed identity header"| H
~~~

If the gateway verifies the certificate and sends a header such as \`X-Client-Cert-Subject\` to the backend, the backend may only trust that header when:

- The backend accepts connections only from trusted gateways over a protected internal channel.
- The gateway **strips any header of the same name sent by the client** before setting the verified value.
- Gateway-to-backend authentication is in place, such as internal mTLS or an equivalent mechanism.
- The header is formatted/escaped and mapped according to an explicit contract; never accept an arbitrary string as permissions.
- Auditing is in place for the original principal and verification point.

If the backend can be called directly from the external network or a client can inject headers itself, an attacker can spoof an identity by sending \`X-Client-Cert-Subject: admin\`. Do not let the application trust an identity header without a protective trust boundary.

## 12. Attack patterns and misconfigurations

| Risk | Scenario | Control |
| --- | --- | --- |
| **Private key theft** | Attacker copies the key and uses the valid certificate. | HSM/TPM, non-exportable keys, least privilege, rotation/revocation. |
| **Rogue/compromised CA** | Untrusted or compromised CA issues fraudulent certificates. | Trust anchor management, CA separation, RA controls, auditing, and incident response procedures. |
| **Wrong EKU/Key Usage** | A serverAuth certificate is used as clientAuth or vice versa. | Check purpose and extensions against policy. |
| **Hostname/SAN confusion** | Accepting a CN or SAN that does not match the expected identity. | Match the exact SAN type, hostname/service identity, and trust domain. |
| **Expired/revoked certificate** | Expired or revoked certificate is still accepted because checks are skipped. | Path validation, status checking, and cache/clock monitoring. |
| **Weak certificate mapping** | Mapping by non-unique CN/email string or client-supplied value. | Identity mapping by SAN/profile, issuer, and trusted provisioning data. |
| **Overly broad trust store** | Trusting all OS CAs for a sensitive internal API. | Dedicated trust store and restricting CAs by environment/tenant. |
| **TLS termination spoofing** | Backend trusts a client-supplied certificate header. | Only trust verified gateways, strip inbound headers, protect internal channels. |
| **Application-layer replay** | An authenticated request is replayed to repeat an operation. | Transport-level TLS replay protection does not replace idempotency, nonces, timestamps, or business replay protection. |
| **Downgrade/fallback** | When mTLS fails, the gateway falls back to HTTP or IP-only access. | No silent downgrades; fallback policies must maintain minimum assurance levels. |
| **Certificate mis-issuance** | Another service's SAN is issued wrongly or too broadly. | Verify authority over SANs, CA profiles, enrollment controls, and auditing. |

**TLS protects against eavesdropping and tampering on the channel, but does not automatically prevent replay at the business layer.** A payment request can be replayed over a new TLS connection if the API lacks an idempotency key or duplicate-execution protection. You must distinguish handshake/protocol replay from replaying an authenticated action.

## 13. Pseudocode: verifying a client certificate

The following snippet illustrates the decision layers; this is **pseudocode**, not a replacement for tested TLS/X.509 libraries.

~~~text
authenticateClientCertificate(tlsPeer, request):
    cert = tlsPeer.leafCertificate
    if cert is missing:
        return unauthenticated()

    pathResult = x509Library.validatePath(
        leaf = cert,
        intermediates = tlsPeer.presentedChain,
        trustAnchors = configuredTrustAnchors(),
        validationTime = trustedClock.now(),
        requiredPurpose = "clientAuth",
        policy = configuredPkIValidationPolicy()
    )
    if not pathResult.valid:
        audit("certificate_path_invalid", safeMetadata(pathResult.reason))
        return unauthenticated()

    if revocationPolicy.requiresStatusCheck:
        status = checkCertificateStatus(cert, pathResult)
        if status == "revoked":
            return unauthenticated()
        if status == "unknown" and not revocationPolicy.allowsCachedStatus():
            return controlledUnavailableOrDenied()

    if not tlsPeer.proofOfPrivateKeyVerified:
        return unauthenticated()

    identity = extractAllowedIdentityFromSan(cert)
    if identity is missing:
        return unauthenticated()

    principal = trustedIdentityDirectory.lookup(
        issuer = pathResult.trustedIssuer,
        identity = identity
    )
    if principal is missing or not principal.active:
        return unauthenticated()

    if not authorizationPolicy.allows(principal, request.resource, request.action):
        return forbidden()

    audit("certificate_authentication_succeeded", safeMetadata(principal))
    return authenticatedAs(principal)
~~~

In TLS, proof of private key is typically verified by the TLS library during the handshake, not by a flag set by the application itself. The application should only use peer certificate metadata from a properly configured and verified TLS connection. If TLS terminates at a proxy, you must verify the proxy and the identity forwarding contract as discussed earlier.

Do not implement X.509 path validation, signature verification, or TLS handshakes yourself in business code. Use standard, up-to-date libraries and properly configure trust stores, hostname/purpose checks, algorithms, validity periods, and revocation status.

## 14. Operations: rotation, revocation, and incident response

When a private key is suspected of compromise:

1. Identify the certificate, issuer, principal, device/workload, and scope of resources that could be accessed.
2. Revoke the certificate or disable the principal per PKI procedures; update CRL/OCSP or internal status.
3. Generate a new key pair in a protected environment; issue a new certificate after re-verifying identity/issuance authority.
4. Update the workload/client and trust configuration; confirm the old key is no longer used.
5. Revoke sessions/tokens/API credentials issued from that principal if policy requires.
6. Review connection logs, API activity, permission changes, and signs of lateral movement.
7. Notify relevant stakeholders and log audit records of detection, revocation, and replacement times.

### Certificate rotation should not cause system-wide outages

- Have a controlled overlap period between old and new certificates if policy allows.
- Update trust chains before switching workloads; test both sides of mTLS.
- Monitor expiration dates and alert early; do not wait until the last minute to reissue.
- Test CA/intermediate changes and compatibility with older clients.
- Revoke immediately when a key is compromised; never keep an old certificate merely for deployment convenience.

For workload identity, short-lived issuance/rotation can be automated. However, you must protect the certificate-issuing control plane and prevent workloads from requesting arbitrary SANs/identities.

## 15. Testing the certificate authentication flow

Cases to test before release:

| Scenario | Expected result |
| --- | --- |
| Valid certificate chain, correct clientAuth, valid proof of possession | TLS client authentication succeeds; principal is mapped properly. |
| No client certificate sent when endpoint requires mTLS | Handshake or request is rejected per configuration. |
| Certificate issued by a CA outside the trust store | Rejected. |
| Invalid intermediate/root or invalid chain signature | Rejected by path validation. |
| Expired certificate / before Not Before | Rejected based on validation time. |
| Revoked certificate | Rejected per status policy. |
| EKU missing clientAuth or unsuitable Key Usage | Rejected for wrong purpose. |
| SAN does not match principal or belongs to another tenant | Not mapped to another account/permissions. |
| Valid public certificate but client lacks private key | Proof of possession fails to complete. |
| Client sends spoofed Subject/Identity header through proxy | Backend ignores client-supplied header; trusts only metadata from verified gateway. |
| Private key revoked while old session/token remains alive | Handle session/token revocation per policy; do not assume certificate revocation automatically clears all sessions. |
| CA or OCSP responder temporarily unavailable | Behave according to defined revocation policy; never silently accept unverified status. |
| Valid certificate but principal lacks permission to call API | Authentication succeeds, but authorization denies. |

### Test the happy path too

Do not test only invalid certificates. Confirm that:

- Valid clients can renew and rotate without causing unnecessary disruption.
- Trust stores match the environment and do not mistakenly accept staging certificates in production.
- SAN identities map consistently after certificate replacement.
- Proxies/gateways forward principals accurately over protected internal channels.
- Logout/session revocation and principal deactivation take effect per policy.

## 16. Design checklist

- [ ] Clearly identify the subject to authenticate: user, device, or workload.
- [ ] Use appropriate TLS/mTLS and verify both the certificate and proof of possession.
- [ ] Private keys are generated/stored in a protected environment; never send or log private keys.
- [ ] Trust anchors are configured from trusted sources and scoped by environment/tenant.
- [ ] Build and validate certificate path, validity period, Basic Constraints, Key Usage, EKU, name constraints, and policy.
- [ ] Match identity using an explicit SAN/identity profile; do not rely on arbitrary CNs.
- [ ] Check revocation status per risk policy, with a clear decision when CRL/OCSP is unavailable.
- [ ] Have an enrollment process that verifies authority over SAN/Subject; do not trust a CSR solely because its signature is valid.
- [ ] Have rotation, renewal, revocation, backup, and private key compromise response procedures.
- [ ] Separate identity mapping and authorization; a certificate does not grant broad permissions on its own.
- [ ] If TLS terminates at a proxy, protect the backend channel and strip client-supplied identity headers.
- [ ] Sessions/tokens issued after certificate authentication have their own TTL and revocation mechanisms.
- [ ] Test certificates with wrong issuer, EKU, SAN, expired, revoked, missing private key, and dependency failures.
- [ ] Audit sufficiently for investigation without logging private keys, session IDs, or raw tokens.

## 17. Self-check questions

**Question 1.** Why is a valid X.509 certificate not enough to prove that the client controls that identity?

**Hint:** The certificate contains the public key and CA signature; the client must also prove possession of the corresponding private key, for example via TLS CertificateVerify.

**Question 2.** Why should you not check only the CN in a certificate to grant administrative privileges?

**Hint:** CN can collide, change, or not be a stable identifier; you need SAN/profile, issuer/trust domain, and controlled identity mapping before authorization.

**Question 3.** Does mTLS replace authorization at the API?

**Hint:** No. mTLS authenticates the peer and protects the channel; the API must still check which actions the principal is allowed to perform on which resources.

**Question 4.** If the OCSP responder does not respond, should the certificate always be treated as valid?

**Hint:** No. The decision depends on the revocation policy, risk level, and trusted cache status; unverified status must not be silently accepted.

**Question 5.** If a gateway verifies the client certificate, why cannot the backend trust a header of the same name sent by the client?

**Hint:** A client can spoof headers. The backend only trusts metadata from the gateway after verifying the gateway and internal channel, and the gateway must strip inbound headers.

**Question 6.** Does revoking a certificate automatically invalidate all previously issued JWTs/sessions?

**Hint:** Not necessarily. Certificate credentials and sessions/tokens have different lifecycles; appropriate revocation/TTL/introspection mechanisms are required.

## 18. Key takeaways

**Certificate authentication verifies identity through a trusted certificate and proof of control of the corresponding private key.** A secure flow must validate the certificate path to an appropriate trust anchor, check validity period, intended usage, SAN, revocation status, and proof of possession; then map the principal and perform authorization separately. PKI also requires enrollment processes, key protection, rotation, revocation, and monitoring. mTLS provides mutual authentication between client and server, but it does not automatically resolve business permissions or protect sessions/tokens after the handshake.
