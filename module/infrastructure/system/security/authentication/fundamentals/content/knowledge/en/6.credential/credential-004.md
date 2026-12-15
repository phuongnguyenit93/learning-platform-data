# Certificate Credential — Authentication with Digital Certificates

> **Chapter:** Credential  
> **Topic:** Certificate credential

A **certificate credential** is a mechanism that uses a digital certificate, typically following the **X.509** standard, combined with proving control of the corresponding **private key** to authenticate a subject. The subject may be a server, an internal service, a device, or a user. The public key in the certificate is signed by a *Certificate Authority* (CA) according to policy; the verifier only accepts the identity when the trust chain, attributes, validity period, and proof of key possession all meet requirements.

Key takeaway: **the certificate itself is public data, not a secret used to log in**. Simply uploading a `.crt` file or knowing a certificate's serial number does not prove that the requester possesses the credential. The system requires a *proof of possession* protocol, such as **mutual TLS (mTLS)**, in which the authenticating party signs data bound to the TLS handshake session. Conversely, holding a private key whose certificate does not belong to a trusted source or does not carry the expected identity is also insufficient for acceptance.

This lesson places certificates within **SECURITY_AUTHENTICATION_FUNDAMENTALS**: understanding trust boundaries and operating credentials from issuance, authentication, and renewal to revocation; distinguishing authentication from authorization; and preventing identity spoofing, replay, phishing, and access abuse.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the relationship among **digital certificate**, **public key**, **private key**, **CA**, and proof-of-possession mechanisms.
2. Read key X.509 fields: Subject, SAN, Issuer, validity period, Key Usage, Extended Key Usage, and Basic Constraints.
3. Describe building and validating a **certificate chain** across trust boundaries.
4. Explain an **mTLS** flow and how a certificate is mapped to an internal identity without confusing it with authorization.
5. Design provisioning, key storage, rotation, renewal, revocation, and deprovisioning for certificate credentials.
6. Spot flaws such as skipping SAN verification, trusting arbitrary CAs, trusting unprotected client-certificate headers, or using tokens without proper identity binding.

## 2. What Does a Certificate Credential Consist Of?

An X.509 certificate binds a **public key** to one or more identifying attributes under the signature of a CA or corresponding issuer. The private key is generated and managed by the subject and is never embedded into the public certificate.

| Component | Role | Secrecy Level |
| --- | --- | --- |
| **Private key** | Signs evidence to prove current control of the credential | **Critically sensitive secret**; prefer hardware key protection |
| **Public key** | Allows the verifier to check the subject's signatures | Public |
| **Certificate (leaf/end-entity)** | Binds the public key to identifiers and conditions signed by the issuer | Public; validity must be verified |
| **Intermediate CA certificate** | Enables building a path from the leaf to a trusted root | Typically public |
| **Trust anchor / root CA** | Trust root explicitly configured by the verifying system | Public certificate, though the trust decision itself must be protected |
| **Identity mapping / policy** | Determines which principal a valid certificate maps to and what rights it has | Internal configuration/software that must be protected |

A **PKCS#12/PFX** file can bundle both the certificate and the private key, sometimes password-encrypted. Therefore, never assume every file with "certificate" in its name is safe to share. Conversely, `.cer`/`.crt` files typically hold public certificates; inspect the **actual contents** before issuing or storing them.

### 2.1. Certificate, Credential, Assertion, and Access Rights

Separate four questions:

- **Is the certificate valid?** Do the signature and chain lead to an accepted trust anchor, within validity dates, allowed purpose, and constraints?
- **Does the connecting party hold the private key?** Can it complete proof of possession via a secure protocol?
- **Which principal is it?** Do the SAN/identifying attributes match the expected identity and mapping rules?
- **What is the principal permitted to do?** Does policy allow the principal to call the API, view the resource, or perform the specific action?

For example, a valid certificate for a reporting service does not mean the service is permitted to transfer funds. **Authentication** establishes identity at a given trust level; **authorization** checks permissions on actions and resources. The two steps must remain separate.

## 3. Inside an X.509 Certificate

An X.509 certificate has a DER-encoded data structure, commonly represented in PEM format as base64 content framed by BEGIN CERTIFICATE / END CERTIFICATE markers. Important fields include:

| Field / Extension | Meaning | Verification Point |
| --- | --- | --- |
| **Subject** | Name or identifying info stated in the certificate | Do not blindly trust CN as the identity if the system requires SAN |
| **Subject Alternative Name (SAN)** | DNS name, IP, URI, email, or supported name types | Verify both **name type and value** match expected identity |
| **Issuer** | Party that issued/signed the certificate | Issuer name alone is insufficient; verify signature and chain |
| **Serial Number** | Certificate identifier within the issuer's scope | Useful for tracing/revocation; not proof of possession |
| **Validity: notBefore/notAfter** | Intended validity interval of the certificate | System clock must be trustworthy; expired certificates must be rejected |
| **Subject Public Key Info** | Subject's algorithm and public key | Verify algorithm/key size meets policy |
| **Signature Algorithm/Value** | How the CA signed the certificate and the signature itself | Verify with the issuer's key along a valid trust chain |
| **Key Usage** | Permitted cryptographic purposes, such as digitalSignature | Prevent misuse of keys outside intended purpose |
| **Extended Key Usage (EKU)** | Higher-level purposes such as serverAuth/clientAuth | Must match server/client authentication purpose per policy |
| **Basic Constraints** | Whether the certificate can act as a CA, path length limits | A leaf must never arbitrarily act as an issuer |
| **SKI/AKI** | Subject/Authority Key Identifiers assisting chain building | Assists key lookup; does not replace signature verification |
| **AIA/CDP** | References to issuer/OCSP/CRL in some systems | Do not blindly fetch and trust arbitrary URLs embedded in a certificate |

A certificate may also carry **Name Constraints**, **Certificate Policies**, and other extensions. The validator must follow critical-extension handling rules: if it encounters an unrecognized or unsatisfied critical extension, it must reject the certificate according to standard validation rules.

### 3.1. Subject and SAN: Which Name Is Actually Trusted?

For public HTTPS, domain names must be matched against **DNS SAN** entries under hostname verification rules; never accept solely because a Common Name (CN) looks "right." For workload certificates, organizations may use **URI SAN** to carry a service identity or **DNS SAN** per provisioning contracts. The verifier must validate the **name type**, exact name, trust domain/tenant scope, and list of CAs permitted to issue that name.

Example:

~~~text
Leaf certificate:
  Issuer: Example Internal Workload CA
  Subject: CN=report-worker
  SAN: URI:spiffe://campus.example/workload/report-worker
  EKU: TLS Web Client Authentication

Application mapping:
  trusted_ca: internal-workload-ca
  expected_san_uri: spiffe://campus.example/workload/report-worker
  internal_principal: svc_report_worker
~~~

The names above are illustrative only. **CN** is not grounds for granting admin rights; a **URI SAN** is only meaningful when issued by the proper CA/trust domain and verified accurately. Do not assume two certificates bearing the same name represent the same subject if their issuer and scope differ.

## 4. PKI and the Chain of Trust

A **Public Key Infrastructure (PKI)** encompasses the roles, processes, keys, CAs, certificates, and operational mechanisms used to establish and verify bindings between public keys and identities. A common model consists of a root CA, intermediate CAs, and leaf certificates.

~~~mermaid
flowchart TD
    T["Trust Store: Configured trusted Root CA"] --> I["Intermediate CA"]
    I --> L["Leaf certificate of report-worker"]
    L --> P["Private key of report-worker<br/>kept private, never distributed"]
    V["Verifier / mTLS endpoint"] -->|"Verify certificate path"| T
    V -->|"Verify SAN, EKU, validity, policy"| L
    V -->|"Require proof of possession"| P
~~~

The diagram illustrates trust relationships; **the private key is never transmitted to the verifier**. In the actual protocol, the client uses the private key to sign required data, and the verifier uses the public key to verify the signature.

### 4.1. Chain Verification Procedure

A verifying component typically needs to:

1. **Build the path** from the leaf through intermediate CAs to a configured trust anchor. A root is never trusted merely because it was sent in the handshake.
2. **Verify signatures** at every link using approved algorithms and keys; block weak or disallowed algorithms.
3. **Check Basic Constraints, Key Usage, path length, critical extensions, and Name Constraints** per certificate rules.
4. **Check validity periods** of all involved certificates and trustworthiness of the system clock.
5. **Check intended purpose** of the certificate, including EKU/policy required for server or client roles.
6. **Match the expected identity** via a SAN of the proper type and scope. This distinguishes "a certificate issued by a trusted CA" from "a certificate belonging to the exact service I intend to connect to."
7. **Apply status policies** such as revocation/OCSP/CRL or suitably short-lived certificates, while also checking application-level subject status when needed.

TLS/PKIX libraries handle most path validation, yet default settings do not automatically know your expected **service identity** or business permissions. Disabling hostname/SAN verification to "fix a certificate error" usually breaks the authentication boundary.

### 4.2. Trusting a Root CA Is a Security Decision

A server can send a client an entire certificate chain, yet **cannot self-declare its root as trusted**. Trust anchors must be configured via system administration, device trust stores, enterprise policy, or an equivalent trusted distribution mechanism.

If an internal API is configured to trust all OS root CAs without restricting which issuers are allowed to mint workload certificates, it may accept identities from unintended sources. Conversely, a self-signed certificate can be used inside a properly implemented trust-pinning model, though "being self-signed" by itself creates no trust.

## 5. Proof of Possession: Proving Control of the Private Key

In certificate-based authentication, an attacker can copy a public certificate. Therefore, a challenge is needed that only the party holding the **private key** can complete. This evidence must be bound to the **current session/transaction** and include replay protection.

**In mTLS**, proof of key possession is built into the TLS handshake. In TLS 1.3, the party presenting a certificate signs structured data derived from the *handshake transcript* in the `CertificateVerify` message. Because the transcript depends on the handshake messages of that specific session, a signature copied from another session cannot simply be replayed to log into a new session. The `Finished` message further confirms handshake integrity.

Note: the transcript signature protects the **TLS handshake**; it does not prevent a device whose private key was stolen from establishing new TLS sessions. Nor does it solve replay of a bearer access token stolen at the application layer.

### 5.1. Why "Sending a Signature" Alone Is Not Enough

A homemade design like "client signs the string `login` with its private key and the server accepts it forever" is vulnerable to replay. If forced to design a challenge–response protocol outside TLS, the challenge must be random, fresh, single-use, time-limited, bound to principal/purpose/transaction, and verified using reviewed secure standards. In most cases, prefer **TLS/mTLS and standard protocol libraries**, avoiding custom signed-message formats.

## 6. mTLS: Mutual Authentication Over TLS

In ordinary HTTPS, **the client authenticates the server** via the server certificate. With **mutual TLS**, the server also requests and verifies a **client certificate**, enabling both parties to authenticate each other at the transport layer.

~~~mermaid
sequenceDiagram
    participant C as Client / report-worker
    participant S as Server / billing-api
    participant CA as Trust configuration
    C->>S: ClientHello
    S-->>C: ServerHello, server Certificate, proof
    C->>CA: Verify chain and server identity
    CA-->>C: Result per trust policy
    S-->>C: CertificateRequest (request client cert)
    C->>S: Client Certificate, CertificateVerify
    S->>CA: Verify client chain, SAN, purpose
    CA-->>S: Result per trust policy
    S->>S: Map cert -> service principal
    C-->>S: Complete TLS handshake
    C->>S: Call API over protected channel
    S->>S: Authorization on principal + resource
    S-->>C: Result per permissions
~~~

The diagram omits messages and ordering differences across TLS versions to convey the core idea. **Actual sequencing must adhere to the TLS protocol of the library in use**; never treat the diagram as a handshake implementation spec.

An mTLS endpoint requires **two decision layers**:

1. **TLS/PKI layer:** do the client certificate and proof of possession satisfy policies for CA, SAN, EKU, validity time, and status?
2. **Application layer:** is the mapped identity allowed to invoke the current method and resource?

A successful mTLS connection does not mean requests to any endpoint are permitted. The API must still verify permissions on every operation.

### 6.1. When TLS Is Terminated at a Gateway

Many systems use a load balancer, ingress, or API gateway as the TLS termination point. In that setup, the **gateway** directly verifies the client certificate; backend services do not observe the original handshake directly.

If the gateway forwards identity data to the backend via headers, such as the client SAN value, this boundary must be protected:

- The gateway must **strip/overwrite any identity headers sent by the client**.
- The backend must accept requests only from gateways authenticated via internal mTLS or another trusted mechanism.
- Forwarded headers or assertions must have a well-defined field contract, scope, and integrity guarantees; the backend must never trust headers from the Internet or unauthorized services.
- The gateway must perform full chain and identity validation before issuing the authentication context; the backend still enforces authorization per policy.

Never treat an arbitrary HTTP header as proof that a user holds a certificate if any client can set that header itself. If the application requires end-to-end proof of key possession, design an explicit forwarding and verification mechanism rather than assuming mTLS persists past TLS termination.

## 7. Common Uses of Certificate Credentials

| Use Case | Subject | Example | Critical Checks |
| --- | --- | --- | --- |
| **TLS server certificate** | Web/API server | Browser connecting to learning portal | DNS SAN/hostname, chain, expiry, serverAuth |
| **mTLS client certificate** | Service calling API | Worker sending data to billing API | Client identity/SAN, allowed CA, clientAuth, policy |
| **Device certificate** | Managed device | Kiosk device connecting to school server | Enrollment, whether device remains managed, revocation status |
| **User certificate / smart card** | User | Employee logging in with smart card | Proof of possession, card issuance process, user mapping and PIN/biometric per policy |
| **Workload identity** | Pod/job/service | Service mesh with internal CA | Workload identity, trust domain, short lifetime, API permissions |

A **code signing** certificate is used to verify the origin/integrity of software during release signing. It also uses PKI, but **is not inherently a credential for interactive login**; its purpose and verification policy differ.

### 7.1. How Certificates Differ from Passwords, Passkeys, and Tokens

| Method | Primary Evidence | Prominent Lifecycle Issues |
| --- | --- | --- |
| **Password** | Secret known by the user | Leaks/reuse, phishing, password hashing, MFA |
| **Passkey/WebAuthn** | Signature with private key bound to RP ID/origin and challenge | Adding/removing authenticators, syncing, recovery, phishing resistance |
| **Certificate credential** | Trusted certificate chain + private key proof of possession | CA, SAN/policy, issuance/renewal/revocation, private key protection |
| **Bearer token** | Possession of a valid token string | Token theft/replay, TTL, audience, scope, revocation |

Passkeys also use public-key cryptography, yet their RP identity binding model, WebAuthn protocol, and registration workflow differ from traditional X.509 PKI. Certificate credentials excel in machine-to-machine and managed-device authentication; using them for human users requires carefully designing key provisioning, device loss, and recovery experiences.

## 8. Certificate Credential Provisioning Lifecycle

A certificate is only as secure as how **identity is vetted before signing**. If an attacker can obtain a certificate carrying another service's SAN, the CA signature may be valid, yet the system failed at enrollment.

### 8.1. Enrollment and Issuance Flow

1. **Define subject and policy:** which user/device/workload subject, which trust domain, which SAN type, which EKU, and what lifetime.
2. **Generate key pair:** generate keys where they will be used, preferring TPM/HSM/secure enclave where feasible; restrict private key export.
3. **Submit Certificate Signing Request (CSR):** contains the public key and requested attributes; a CSR's signature proves possession of the corresponding key, yet **does not prove the requester is authorized to hold the SAN name**.
4. **Authenticate the requester:** the CA or registration authority must verify ownership/authorization for the requested identity.
5. **CA signs and issues:** apply certificate profile, EKU, SAN, validity, constraints, and serial per policy.
6. **Install certificate chain and configure verification:** the receiving side accepts only the expected trust anchors and identities.
7. **Track inventory:** record issuer/serial/fingerprint/expiry metadata, issuance source, and mapped subject; alert before expiration and manage key rotation.

~~~mermaid
flowchart LR
    A["Identity / Enrollment authority"] -->|"Prove eligibility"| B["Registration / Issuance"]
    C["Client generates private key"] -->|"CSR: public key + request"| B
    B -->|"CA signs valid profile"| D["Leaf Certificate"]
    D -->|"Installed with private key on subject"| E["Client / Device / Workload"]
    E -->|"mTLS proof of possession"| F["Verifier"]
    G["Trust store & identity policy"] -->|"Specifies trusted issuers and SANs"| F
~~~

The workflow does not require splitting the Registration Authority into a separate microservice. What matters is that the identity authorization step **is never bypassed** when automating CSRs.

### 8.2. Automation and Short Lifetimes

With large fleets of workloads, manual provisioning and multi-year certificates easily cause outages or prolonged exposure if a key leaks. Systems can automate issuance via appropriate enrollment/certificate-management protocols, using workload identities and short-lived certificates.

Short-lived certificates narrow the window of credential misuse after compromise, yet **do not fully replace** revocation capability or principal-blocking mechanisms in the application. If a service is deprovisioned while still holding an unexpired certificate, receivers must decide how much residual validity is acceptable and can enforce blocks via policy.

## 9. Protecting Private Keys and Trust Anchors

The **private key** is the most sensitive part of a certificate credential. If copied, an attacker can use the valid certificate to establish new authenticated sessions for as long as the certificate remains accepted.

Practical measures:

- **Prefer non-exportable keys** where the platform supports them: HSM, TPM, smart card, or suitable key management systems.
- **Minimize read scope:** processes/services only have access to their own keys; never store private keys in repositories, container images, logs, or public config files.
- **Protect at rest and in backups:** enforce OS permissions, encryption where needed, and control copies, backups, and key escrow per policy.
- **Separate environments:** never share a key pair across development, staging, and production; never share keys across services merely for convenience.
- **Rotate private keys:** renewing a certificate can keep the same key if policy permits, yet periodic **rekeying** or rekeying upon suspected leak reduces prolonged exposure.
- **Control CA privileges:** CA private keys require heightened protection; issuance rights and SAN/profile rules need change control, auditing, and monitoring.

A PFX file password only protects the file at rest/in transit under specific conditions. Once a process decrypts and loads the private key, protection depends on runtime/host security as well. Do not treat a password-protected PFX as equivalent to a non-exportable HSM key.

### 9.1. CA Compromise Differs from Leaf Private Key Compromise

**Leaf private key compromise:** issue a new credential, revoke or stop accepting the old credential per policy, investigate signs of unauthorized access, assess blast radius, and update applications/devices.

**Intermediate/root CA key compromise:** far broader impact because an attacker can mint forged certificates. Requires emergency procedures to replace trust anchors, withdraw the CA/trust path, reissue all affected certificates, and notify dependent systems. Revoking a single leaf certificate does not resolve a CA incident.

## 10. Renewal, Rotation, Revocation, and Deprovisioning

A credential has its own lifecycle that does not align 1:1 with the principal's lifecycle. A single service may go through many certificate issuances; an expired certificate does not mean the service was deleted; a disabled service does not automatically cause every unexpired certificate to be rejected by all receivers.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Enrollment/CSR
    Requested --> Issued: Vetted and signed
    Issued --> Active: Installed, identity mapped
    Active --> Renewing: Approaching expiry
    Renewing --> Active: New certificate verified and switched over
    Active --> Revoked: Key compromised or trust terminated
    Active --> Expired: Past notAfter
    Active --> Deprovisioned: Subject decommissioned
    Revoked --> [*]
    Expired --> [*]
    Deprovisioned --> [*]
~~~

Simplified diagram: a system may hold multiple concurrent certificates for zero-downtime rotation; a revoked certificate already backing an active session may also require application-level session closure or permission revocation policies.

### 10.1. Renewal and Rotation

**Renewal** issues a new certificate as the old one nears expiration. **Rotation** replaces the active credential; it may involve replacing the certificate, the key pair, or the entire CA chain. Best practices:

1. Monitor expiration dates and alert before certificates become unusable.
2. Automatically request and install new certificates via a secure enrollment workflow.
3. Test the chain, names, EKU, proof of possession, and real connectivity.
4. Gradually transition clients/servers and trust stores when needed; maintain a controlled overlap period.
5. Stop accepting the old credential, clean up old key copies, and record audit logs.

**CA rotation** is harder than leaf rotation: verifiers may need to trust both the old and new CAs simultaneously during a controlled window, then remove the old CA on schedule. Keeping two CAs indefinitely expands the trust surface.

### 10.2. Revocation: More Than Flipping a Database Flag

Common mechanisms include **CRL** (Certificate Revocation List), **OCSP** (Online Certificate Status Protocol), and short-lived certificate policies. Support and behavior when the network or OCSP fails depend on libraries, systems, and risk level; never assume every client will immediately reject a newly revoked certificate.

Design decisions must answer:

- Who is authorized to request revocation? Which events trigger revocation: key compromise, lost device, contract termination, CA change?
- Does the verifier actually perform revocation checks? How frequently is revocation data refreshed?
- If the status-check channel is unreachable, what is the **fail-open / fail-closed** policy for each type of action?
- How long do established mTLS sessions remain active after the credential is revoked?
- Is an additional **principal/credential denylist** or application-level account status check needed to cut off access rapidly?

For workloads, short-lived certificates combined with halting new issuance are very effective, though risk during the remaining lifetime must still be evaluated. **Never confuse certificate revocation with revoking access tokens or business permissions**; those states may be independent.

## 11. Certificate Credentials and Tokens: How Do They Coexist?

Systems often use mTLS to authenticate a client to an authorization server, gateway, or resource server, and then obtain an **access token** for APIs. You must distinguish whether the token is a **bearer** token or **bound to the credential**.

- **Bearer access token:** anyone obtaining an unexpired token can typically use it within its audience/scope; using mTLS during token issuance does not automatically make the token sender-constrained.
- **mTLS certificate-bound access token:** the token is tied to a specific client certificate; the resource server validates the token and checks that the certificate used on the mTLS connection matches the token's binding.

Conceptual example of a confirmation claim:

~~~json
{
  "iss": "https://auth.example.org",
  "aud": "billing-api",
  "sub": "svc_report_worker",
  "exp": 1790000300,
  "cnf": {
    "x5t#S256": "base64url-sha256-thumbprint-of-client-certificate"
  }
}
~~~

This is purely an **illustrative payload**: the thumbprint string above is a placeholder, not a real hash. In an mTLS-bound token model per relevant standards, the receiver validates both token validity/audience/scope **and** the certificate binding authenticated on the transport channel. If the resource sits behind a reverse proxy, forwarding proof of the client certificate must be secured as discussed in the gateway section. Never blindly trust a `cnf` field self-asserted by the client in a request.

### 11.1. Relationship with User Sessions

An application might authenticate a user via smart card/certificate and then issue a session cookie to the browser. Thereafter, the cookie serves as session continuity evidence under its own model. If the cookie is stolen, initial certificate login **does not automatically protect the cookie** against session hijacking. Appropriate `Secure`/`HttpOnly`/`SameSite` flags, CSRF protection, TTL, reauthentication when needed, and session revocation remain required.

Similarly, a valid certificate does not automatically mean MFA can be bypassed. Some deployments use a smart card with a PIN or user gesture; actual assurance depends on key protection, user verification, card issuance processes, and recovery policy—not merely the label "certificate."

## 12. Preventing Phishing, Replay, and Authentication Abuse

### 12.1. Phishing

mTLS with protected private keys enables the verifier to require **proof of possession**, reducing the risk of a "shared password" being stolen. However, certificates **do not guarantee phishing protection in every user scenario**:

- A compromised machine/device can allow unauthorized use of the key even if it cannot be exported.
- A misconfigured CA/trust anchor or disabled SAN checks can cause a client to connect to the wrong server.
- A user can still be tricked into approving an action or leaking an application session/token after the mTLS step.
- Weak recovery/enrollment flows can allow an attacker to obtain a valid new credential.

For standardized phishing-resistant human web login, **passkeys/WebAuthn** are usually a better fit because the protocol binds evidence to RP ID/origin. mTLS shines for managed devices and workloads.

### 12.2. Replay

Proof of possession bound to the TLS handshake transcript prevents copying an old signature to open a new session. However:

- Anyone holding the real private key can open new sessions; keys must be protected and credentials revocable.
- Someone stealing a bearer access token can replay it at the application layer if there is no sender constraint.
- An already-authenticated client can still re-send a money-transfer or sensitive-action request; the application needs **idempotency keys**, transaction nonces, or business controls depending on the use case.

Do not lump **TLS-layer replay**, **token replay**, and **business-transaction replay** into a single issue; each requires distinct defenses.

### 12.3. Enrollment and Authentication Abuse

Rate-limit certificate issuance requests, restrict registration authority privileges, detect anomalous SAN requests, alert on authentication failure spikes, maintain an active credential inventory, and isolate each workload's permissions. "Having a certificate" is never sufficient justification for broad API access; policies must follow **least privilege**.

## 13. Practical Example: Service Calling an Internal API

Suppose a learning platform has a **report-worker** service generating reports for instructors and a **billing-api** service managing invoices. The two services communicate over internal mTLS.

**Requirement:** `report-worker` may only read payment status for assigned courses; it must not modify amounts or issue refunds.

~~~text
Trusted issuer:
  Internal Workload CA of learning-platform

Expected client certificate:
  SAN URI = spiffe://learning.example/workload/report-worker
  EKU     = clientAuth

Identity mapping:
  SAN URI -> principal svc_report_worker

Authorization:
  principal = svc_report_worker
  action    = read_billing_summary
  resource  = course under authorized tenant
  result    = PERMIT if assignment and tenant policy match

Not authorized:
  action    = issue_refund
  result    = DENY
~~~

Flow:

1. `report-worker` receives a certificate from an authorized CA after the system verifies workload identity and securely generates/provisions keys.
2. `report-worker` connects to `billing-api`; verifies the **server certificate** matches server identity, trust chain, and policy.
3. `billing-api` requests the **client certificate**, verifies allowed CA, SAN, EKU, validity period, appropriate status, and proof of possession.
4. `billing-api` maps the URI SAN to internal principal **svc_report_worker** from trusted configuration.
5. Every API request uses the principal and tenant/resource context to check permissions. Even with a valid certificate, the refund endpoint returns **403 Forbidden** if not authorized.
6. When the workload stops running or compromise is detected, the system halts credential issuance, revokes/blocks old credentials per policy, and reviews active sessions.

### 13.1. Three Common Misconfigurations

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Only checking whether the certificate is signed by any CA | May accept certificates from sources unauthorized to mint service identities | Restrict trust anchors and issuers per domain; verify expected SAN |
| Using CN directly as a role, e.g., `CN=admin` | A certificate name becomes an unapproved business privilege | Map to explicit internal principals and separate policies; control SAN registration |
| Trusting `X-Client-Cert` headers from the Internet | Clients can spoof a gateway-verified certificate | Strip client headers; backend trusts only authenticated gateways |

## 14. Observing and Diagnosing Certificates

The following commands help **inspect metadata** of a certificate and perform preliminary chain checks in a test environment. Never print or copy private keys onto public systems.

### 14.1. Inspecting Certificate Fields

~~~bash
# View Subject, Issuer, validity, and extensions
openssl x509 -in client.crt -noout -text

# View compact validity dates, subject, and issuer
openssl x509 -in client.crt -noout -dates -subject -issuer

# View SHA-256 fingerprint for inventory/comparison
openssl x509 -in client.crt -noout -fingerprint -sha256
~~~

Carefully read **X509v3 Subject Alternative Name**, **Key Usage**, **Extended Key Usage**, and **Basic Constraints**. A fingerprint only identifies a specific certificate artifact; **it does not prove the party presenting the fingerprint holds the private key**, nor does it prove the certificate was signed by a trusted CA.

### 14.2. Verifying a Chain Against a Specified CA

~~~bash
# Illustration: check a leaf meant for TLS client against provided chain and trust anchor
openssl verify \
  -purpose sslclient \
  -CAfile root-ca.crt \
  -untrusted intermediate-ca.crt \
  client.crt
~~~

An "OK" result only reflects the checks actually performed by that command and library version. **It does not replace checking expected principal/SAN, private key ownership, account status, or API authorization**, and does not automatically perform online revocation checks per deployment policy.

### 14.3. Inspecting a Remote Server Certificate

~~~bash
openssl s_client \
  -connect api.example.org:443 \
  -servername api.example.org \
  -verify_hostname api.example.org \
  -verify_return_error \
  -showcerts
~~~

The command uses OpenSSL's default environment trust store; for systems using a private CA, specify the appropriate trusted CA explicitly. **SNI** helps the server select the right certificate; **hostname verification** checks the expected server identity. Printing the chain and seeing valid signatures is insufficient if the server name is wrong or the trust store is overly permissive.

## 15. Production Operations Considerations

### 15.1. What Must the System Observe?

Track events: newly issued certificates, linked principals, issuer/serial/fingerprint, expiration dates, certificate renewal/rotation, revocation requests, trust chain failures, SAN/EKU mismatches, proof-of-possession errors, and API calls denied by policy.

Never log private keys, sensitive CSR data, or raw tokens. Public certificates can generally have metadata logged, though **SANs may reveal device names, internal org structure, or users**, so log access and retention must still be restricted.

Useful operational metrics:

- Certificates nearing expiration by environment/service/issuer.
- Issuance volume, renewal success/failure rates, issuance latency.
- Handshake failure rates caused by expired certs, unknown CA, SAN mismatch, or unsupported purpose.
- Principals or workloads retaining active certificates after deprovisioning.
- Trust bundle propagation speed during CA rotation and percentage of clients switched over.

### 15.2. Incident Response Scenario

**Scenario:** a copy of `report-worker`'s private key was accidentally included in a build artifact.

Risk-based response workflow:

1. Identify affected credentials/issuer/serial/fingerprint; remove the leak path and stop further distribution.
2. Revoke or proactively reject the old certificate according to system capabilities; stop/restrict suspicious requests.
3. **Generate a new key pair** and issue a new certificate after verifying the workload; do not merely extend dates on a certificate keeping the leaked private key.
4. Update the application with the new credential, close related sessions if needed, and update tokens bound to the old certificate.
5. Review access audits and actions the old certificate may have performed; fix the root cause that put the key into the build.

If the issuing CA itself is compromised, a broader plan for trust anchors and other certificates is required; leaf rekeying alone is insufficient.

## 16. Case Study Exercise

A system lets 100 microservices access an internal API. Each service has a client certificate issued by the same Internal CA; certificates are baked into container images. The backend trusts any client certificate from that CA and automatically assigns roles from the Common Name field. Certificates have a three-year validity without revocation tracking; when a service is deleted, container images containing its private key remain in the registry. A gateway checks the certificate and forwards an `X-Client-Cert` header to the backend without stripping client-supplied headers.

**Questions:**

1. Identify at least **six risks** in how certificate credentials are stored, issued, and used.
2. Propose a safer model for distributing private keys and certificates to workloads.
3. Design the **SAN → principal → permissions** mapping, distinguishing authentication and authorization at each step.
4. Explain how rotation and deprovisioning ensure a deleted service's permissions cease within required timeframes.
5. If the system uses bearer JWTs after mTLS, explain why tokens could still be replayed; propose suitable TTL/revocation or sender-constrained tokens.
6. Write test cases for expired certificates, wrong issuer, different SAN, missing `clientAuth`, mismatched private key, spoofed gateway header, and a valid service calling an unauthorized endpoint.

**Reference hints:** private keys never belong in shared images; enrollment restricts requested SANs; CA/trust bundles are scoped; clients prove key ownership via mTLS; the backend accepts assertions only from authenticated gateways; policies rely on internal principals and per-resource permissions; certificates require expiry monitoring/rotation/revocation; tokens and sessions have separate lifecycles.

## 17. Certificate Credential Design Checklist

Before deploying a certificate-based authentication flow, answer:

1. **Who is the subject?** Human, machine, workload, or server; which SAN and trust domain/tenant map the identity?
2. **Who can be issued a certificate?** Does enrollment enforce permissions over SAN, EKU, and certificate profiles?
3. **Where is the private key?** Is the key protected, non-exportable where possible, and isolated per service and environment?
4. **Who does the chain trust?** How are trust anchors managed; are signatures, constraints, algorithms, and validity verified?
5. **Right identity and purpose?** Are expected SAN or service identity, Key Usage, and EKU verified?
6. **Session-bound proof of possession?** Using mTLS or a standard replay-resistant protocol; is verification ever skipped simply because "a cert was provided"?
7. **Do proxies break boundaries?** Does the gateway strip client-supplied headers and does the backend authenticate the gateway?
8. **Are permissions separated?** Does each principal follow least privilege per action and resource?
9. **Is revocation effective?** Are expiry monitoring, rotation, revocation policy, principal blocking, and active-session handling in place?
10. **Incidents and recovery?** Are playbooks ready for private key leaks, lost devices, CA compromise, and trust store updates?

## 18. Key Takeaways

- **An X.509 certificate attests to a public key and identifying attributes; the private key is the secret over which control must be proven.**
- Certificate authentication requires **two parts**: a valid trust path and session-bound proof of possession; followed by mapping to the exact expected identity.
- **A valid CA does not mean the subject holds all permissions.** SAN, key purpose, issuer scope, and API policies all matter.
- **mTLS protects channel authentication**, while bearer tokens, web sessions, and business transactions carry their own risks of replay, theft, and authorization bypass.
- **Credential lifecycle does not stop at issuance**: key protection, renewal, rotation, revocation, monitoring, and deprovisioning determine real-world security.

Only when a system knows precisely **who may request a certificate**, **where private keys are kept**, **which CAs and SANs receivers trust**, **what an authenticated subject may do**, and **how to terminate credential usage** can certificate credentials serve as a secure, operable, and verifiable authentication foundation over the long term.
