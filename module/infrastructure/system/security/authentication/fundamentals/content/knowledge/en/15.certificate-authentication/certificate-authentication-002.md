# Client Certificate — Client Authentication with Digital Certificates

> **Chapter:** Certificate authentication  
> **Topic:** Client certificate

A **client certificate** is a digital certificate presented by a client to prove its identity to a server. In standard HTTPS, the client verifies the server's certificate; with **mutual TLS (mTLS)**, the server also requests and verifies the client's certificate. The client must prove that it controls the corresponding private key during the TLS handshake. Therefore, authenticating a client with a certificate is not a matter of uploading a certificate file to an API, but rather combining a **trusted certificate chain, expected identity, and proof of possession** within a security protocol.

A client may be an employee's browser, a desktop/mobile application, a managed device, a POS terminal, or a workload/microservice. Each type of subject requires a different provisioning and identity mapping workflow. A valid certificate only establishes identity according to the certificate issuance policy; it **does not by itself grant permission** to read data, call APIs, or execute transactions.

This lesson situates client certificates within **SECURITY_AUTHENTICATION_FUNDAMENTALS**: modeling trust boundaries, selecting identities, X.509 validation, operating mTLS, protecting private keys, handling proxies/TLS termination, revocation, and linking with sessions/tokens.

## 1. Learning outcomes

After this lesson, learners will be able to:

1. Distinguish server authentication via server certificates from client authentication via client certificates.
2. Describe the TLS/mTLS flow and explain how the client proves possession of the private key.
3. Validate certificate chains, trust anchors, SAN, Key Usage, EKU, validity periods, and revocation status.
4. Map a client certificate to an internal principal based on source, scope, and tenant.
5. Design issuance, installation, renewal, rotation, and revocation for client certificates.
6. Securely handle TLS termination at load balancers/API gateways and identity forwarding to backends.
7. Distinguish client authentication from authorization, certificate pinning, bearer tokens, and sessions.
8. Build a test plan for wrong certificates, mismatched keys, expired certificates, spoofed proxy headers, and out-of-scope access.

## 2. What are client certificates used for?

Client certificates are appropriate when a server needs to authenticate a device, application, or workload using public-key cryptography rather than relying solely on shared passwords or API keys.

| Client subject | Example | Goal |
| --- | --- | --- |
| **User** | Employee using a smart card or certificate on a managed device | Authenticate users in an enterprise environment |
| **Browser** | Browser selects a personal certificate when accessing an internal portal | Authenticate the client at the TLS layer |
| **Device** | Kiosk, medical device, IoT device | Prove the device is provisioned and managed |
| **Application** | Desktop/native application issued a certificate | Authenticate a specific client per policy |
| **Workload/service** | Microservice calling an internal API | Service-to-service authentication and identity scoping |
| **Integration partner** | Partner system connecting B2B | Authenticate the channel and client belonging to a registered partner |

A certificate may represent **a device**, **a workload**, or **a user**. These principal types must never be conflated. If a certificate authenticates a laptop device, the server must not automatically infer which specific employee is sitting in front of the laptop without a user identity linking step.

### 2.1. Server certificate and client certificate

| Attribute | Server certificate | Client certificate |
| --- | --- | --- |
| Who presents it? | Server | Client |
| Who verifies it? | Client | Server |
| Common purpose | Proves server identity, typically serverAuth | Proves client identity, typically clientAuth |
| Commonly checked identity | DNS SAN/hostname or expected server identity | URI SAN, DNS SAN, subject, or policy-based mapping |
| Proof of possession | Server proves holding private key in TLS handshake | Client proves holding private key in TLS handshake |
| Trust policy | Client's trust store | Server's trust store/client CA policy |

A client properly verifying a server certificate does not mean the server has also verified the client. **One-way HTTPS** still protects the channel but does not authenticate the client's identity at the certificate layer.

## 3. mTLS: how are client certificates used in TLS?

In standard TLS, the server sends a certificate so the client can verify the server's name and trust chain. In mTLS, the server requests the client to present a certificate; the client sends the required chain and proves possession of the corresponding private key.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as TLS Server
    participant T as Trust policy
    C->>S: ClientHello
    S-->>C: ServerHello + Server Certificate + proof
    C->>T: Verify server chain and server identity
    T-->>C: Verification result
    S-->>C: CertificateRequest
    C->>S: Client Certificate (if selected)
    C->>S: CertificateVerify (proof of possession)
    C->>S: Finished
    S->>T: Verify client chain, purpose, SAN, status
    T-->>S: Result per trust policy
    S->>S: Map certificate -> principal
    S-->>C: Complete TLS and allow request to proceed
~~~

The diagram omits some TLS messages and version-specific details. In TLS 1.3, CertificateVerify signs data bound to the handshake transcript; the signature proves the client holds the private key during the **current handshake**. TLS 1.2 has a different sequence and details. Implementations must rely on standard TLS libraries, not hand-rolled handshakes based on conceptual diagrams.

### 3.1. Where does the server request the certificate?

The server sends a **CertificateRequest** message according to TLS policy. It can provide hints of accepted CAs and supported signature algorithms. The client can:

- Select a matching certificate from the OS certificate store, smart card, or device;
- Send the required certificate chain and proof of possession;
- Have no matching certificate or have the user cancel selection, causing the handshake to be rejected or continue as an unauthenticated client, depending on server configuration.

For endpoints requiring mandatory mTLS, the server must reject connections without a valid client identity. Do not configure certificates as optional and inadvertently allow sensitive access when a client presents no certificate.

### 3.2. Proving possession of the private key

The certificate contains the public key. The client uses the private key to sign handshake data per TLS; the server verifies the signature using the public key in the certificate. The private key is never sent over the network. Merely copying the public certificate is not enough to impersonate the client.

However, if the private key is extracted or a device is compromised to allow key usage, an attacker can establish new connections with that certificate. Proof of possession proves the ability to use the key; it does not prove that the device is secure or that the user is physically present.

## 4. Validating client certificates

The server needs to check both **cryptographic trust** and the **expected application identity**. A certificate signed by some CA does not mean it is authorized to represent any client.

### 4.1. Key verification steps

1. **Build the chain:** from the leaf certificate through intermediate CAs to a trust anchor configured for client authentication.
2. **Check signatures and constraints:** verify signatures on each link, Basic Constraints, path length, Key Usage, critical extensions, and Name Constraints.
3. **Check validity period:** notBefore/notAfter of the relevant certificates and the system clock.
4. **Check purpose:** does EKU permit client authentication; is Key Usage suitable for signatures?
5. **Check identity:** SAN or mapping must match the expected principal and the right trust domain/tenant.
6. **Check status:** apply CRL, OCSP, denylist, or short-lived certificate policy based on risk level.
7. **Check proof of possession:** the TLS handshake must prove the client holds the corresponding private key.
8. **Map principal:** translate the verified result into a clearly scoped internal identity.

TLS/PKIX libraries can perform most chain checks, but the application still needs to validate the **expected client identity** and its own policy. Never disable certificate verification just to make a connection "work."

### 4.2. Subject, SAN, and client identity

Commonly used fields:

| Field | Usage | Notes |
| --- | --- | --- |
| **Subject** | Identifying information inside the certificate | CN should not be the sole mechanism to identify a client |
| **DNS SAN** | DNS name of a host or workload | Verify the exact name type and trust domain |
| **URI SAN** | Workload/service or principal identifier by convention | Must have a governed namespace and issuance rules |
| **IP SAN** | IP address when architecture genuinely requires it | IPs can change; usually not a durable service identifier |
| **Issuer + Serial** | Identifies a specific certificate | Useful for inventory/revocation; not a long-term principal |
| **Fingerprint** | Certificate fingerprint | Suitable for pinning/inventory in a specific scope; changes when the certificate changes |

Mapping example for a workload:

~~~text
Verified certificate:
  issuer: Internal Workload CA
  SAN URI: spiffe://learning.example/workload/report-worker
  EKU: clientAuth

Identity mapping:
  trust_domain: learning.example
  workload_id: report-worker
  internal_principal: svc_report_worker
  tenant_scope: platform-internal
~~~

This is illustrative data. Do not grant permissions solely from a CN or SAN string if the certificate did not come from an authorized CA and was not validated against the proper profile. For human clients, mapping may require an internal subject ID and a user enrollment process; for workloads, the principal typically represents a service rather than an operations engineer.

### 4.3. EKU and Key Usage

Client certificates typically require an **Extended Key Usage** suited for client authentication (OID clientAuth) and Key Usage permitting signing according to the algorithm/policy. A certificate issued solely for server authentication should not be accepted as a client credential if policy requires purpose separation.

If EKU is absent or contains multiple purposes, handling depends on the PKI profile and policy. The system should explicitly define which certificate types are allowed on each endpoint; do not assume every certificate from a CA can act as both server and client.

## 5. Trust store and restricting allowed CAs

The server needs a **trust store** or trust anchor configuration for client authentication. This is a governance decision: which CAs the organization trusts to issue client identities and within what scope.

Principles:

- Separate the client certificate trust store from the trust policy used for server certificates if business requirements differ.
- Restrict which issuers/intermediates/profiles can issue client identities, rather than unconditionally trusting the entire OS CA store.
- Manage root/intermediate certificates and trust bundle changes through a controlled, audited process.
- Use Name Constraints or policy mapping when identity namespaces need to be restricted.
- Never trust a root solely because the client sends it in the chain; trust anchors must come from trusted configuration.
- Enforce signature algorithms, key sizes, and profiles per current policy.

An internal CA may issue certificates for many purposes. If the same CA issues certificates for servers, clients, code signing, and devices, client authentication endpoints must restrict profile/issuer/EKU/SAN so certificates for other purposes are not mistakenly accepted.

## 6. Mapping a certificate to an internal principal

After TLS verifies the certificate, the application must determine the **principal** that the certificate represents. This step must never let the client self-declare its identity.

### 6.1. Mapping approaches

| Approach | Advantages | Risks/limitations |
| --- | --- | --- |
| **SAN URI/DNS → principal** | Clear identity, can be stable per namespace | Requires namespace issuance and revocation rules |
| **Issuer + Subject** | Uses standard X.509 attributes | Subject may not be unique or may change |
| **Issuer + Serial** | Uniquely identifies a specific certificate | Renewal creates a new serial; mapping must be updated |
| **Fingerprint → principal** | Tightly bound to a specific certificate | Rotation requires updates; hard to operate at scale |
| **Certificate → inventory/device record** | Suitable for managed devices | Requires authoritative inventory and status sync |

No single mapping fits every subject. For workloads, a URI SAN with a clear namespace is often useful; for devices, mapping to a device record works well; for users, an enrollment workflow is needed to link the certificate to an internal user ID.

### 6.2. Do not confuse devices with users

A laptop with a valid device certificate only proves the device was provisioned/registered per policy. Multiple people may use the same machine. If business logic requires identifying a specific employee, additional user authentication or a suitable login mechanism is required; do not assign a user identity solely from a device certificate.

Conversely, a user certificate on a smart card requires an identity verification workflow and PIN/key protection. A certificate issued to an employee does not by itself prove that the person currently using the card is that employee if the card/PIN is lent out or the device is compromised.

### 6.3. Tenants and namespaces

In multi-tenant SaaS, mapping must bind the tenant or trust domain. Never allow a client with a certificate from tenant A to send a SAN matching a service name in tenant B and receive B's permissions. Uniqueness rules must be explicitly defined: within issuer, trust domain, tenant, or system-wide.

## 7. TLS termination at load balancers and API gateways

Many architectures terminate TLS at an ingress, load balancer, or API gateway. In that setup, the gateway is the component that actually sees and verifies the client certificate. Backend services behind it receive only the forwarded result.

~~~mermaid
flowchart LR
    C["Client + certificate/private key"] -->|"mTLS"| G["Gateway / TLS terminator"]
    G -->|"Verify chain, SAN, EKU, proof"| I["Identity mapping"]
    I -->|"Trusted principal context"| B["Backend API"]
    B -->|"Authorization by resource"| P["Policy engine"]
    X["Internet client"] -.->|"Spoofed header X-Client-Cert"| G
    G -.->|"Must strip/overwrite client-sent headers"| B
~~~

If the gateway forwards identity via headers such as X-Client-Cert, X-Forwarded-Client-Cert, or an equivalent internal header, controls are required:

1. The gateway **strips all headers with the same name** from external requests before creating the trusted header.
2. The backend accepts connections only from authenticated gateways, ideally over a protected internal network/channel with clear service identity.
3. The backend must not be directly reachable from the Internet via a path bypassing the gateway.
4. Headers must have a fixed format and semantics; never accept an arbitrary certificate from a header and treat it as having passed TLS verification.
5. The gateway must forward the accurate principal/assurance required and protect the integrity of forwarded data.
6. The backend still enforces authorization by action, resource, tenant, and account status.

**Never trust headers sent by the client.** If the backend can receive requests directly from a client, an attacker can set X-Client-Cert: admin or a forged certificate string. Internal TLS between the gateway and backend authenticates the gateway, but the backend must still be configured to trust those headers only from that gateway.

### 7.1. End-to-end mTLS and re-encryption

Some gateway architectures terminate external mTLS and open a new TLS/mTLS connection to the backend. In that case, the backend authenticates the **gateway**, not directly the client's original certificate. If client identity must be passed through, there must be a gateway-verified assertion/header signed or protected under a trust contract.

If the backend is required to verify the original client certificate itself, TLS passthrough or true end-to-end mTLS is needed. Do not claim "end-to-end mTLS" when there are actually two independent TLS sessions and the backend only sees the gateway.

## 8. Client certificates on browsers and user devices

With browsers, the server can request a client certificate during the TLS handshake. The browser or OS may display a certificate selection dialog if multiple matching certificates exist. The experience depends on the OS, browser, certificate store, and how CAs are configured.

### 8.1. Design considerations

- **Enrollment:** certificates are issued after verifying the user/device and eligibility to receive the certificate.
- **Installation:** private keys should be kept in a smart card, TPM, secure enclave, or OS keystore when feasible.
- **Certificate selection:** CA hints and certificate profiles help the browser choose the right certificate; users should not have to guess among unclear certificates.
- **PIN/biometric:** can be used to unlock the private key on the device; the server does not receive the PIN as an account password.
- **Shared devices:** a certificate on a shared machine does not prove who is using it; additional user login or an appropriate session policy is needed.
- **Lost device/card:** there must be a process to revoke the certificate and block access; merely deleting the certificate in the browser is insufficient if the private key was copied.

### 8.2. Certificates and user identity

If a certificate is tied to an employee, the server can map it to an internal user ID after checking the issuer, SAN/subject, and enrollment status. Policies must cover what happens when an employee changes departments, leaves the company, replaces a card, or is reissued a certificate. Email or display name in a certificate should not serve as the sole internal key.

### 8.3. Limitations of browser client certificates

Client certificates can fit internal portals or managed corporate devices, but broad deployment to public users can be complex: provisioning, installation, multi-device support, device replacement, recovery, and revocation. Compare the user experience with passkeys/WebAuthn and other methods before choosing.

## 9. Client certificates for APIs and service-to-service

mTLS is commonly used between microservices, workloads, and API gateways. Each service has its own certificate, helping servers distinguish callers and avoiding a single shared API key across the entire system.

### 9.1. Principles for issuing workload certificates

- Issue a distinct identity per workload/service or group that genuinely shares the same trust boundary.
- Never bundle production private keys into source repositories or shared container images.
- Generate keys inside the workload environment or key management system; prefer non-exportable keys if infrastructure supports them.
- Issue certificates through enrollment with controlled authority over SAN/URI, tenant, and EKU.
- Use appropriate lifetimes, automated renewal/rotation, and monitoring for expiring certificates.
- Revoke or block the principal when a workload is deprovisioned or key compromise is suspected.
- Restrict API permissions by principal and resource; never grant broad permissions simply because mTLS succeeded.

### 9.2. Do not share one certificate across unrelated services

If multiple services share a single private key/certificate, the server cannot accurately tell which service is calling. When one service is compromised, an attacker can impersonate all the others. Separating credentials per workload reduces blast radius and improves auditing.

### 9.3. Authorization example

~~~text
Verified client certificate:
  principal = svc_report_worker
  tenant = platform-internal

Request:
  action = read_billing_summary
  resource = course-101

Policy:
  allow if principal is svc_report_worker
        and tenant scope matches resource
        and course-101 is assigned to this workload

Result:
  PERMIT read_billing_summary
  DENY issue_refund
~~~

The example shows that the certificate identifies the caller; the policy decides what the caller can do. Do not embed roles into a certificate as permanent permissions if roles can change frequently and need fast revocation.

## 10. Client certificates and access tokens

An application may authenticate a client via mTLS and then use access tokens for APIs. It is important to understand whether the token is bound to the certificate or is just a bearer token.

| Type | Usage | Risk |
| --- | --- | --- |
| **Bearer token after mTLS** | Client uses mTLS when obtaining the token; API accepts the bearer token | A stolen token can be used from another client without sender constraint |
| **Certificate-bound access token** | Token has a confirmation claim bound to the client certificate; API checks both token and certificate over mTLS | Requires verifying the exact thumbprint and protecting proxy boundaries |
| **Session cookie after client certificate login** | Browser authenticates with certificate then uses cookie for subsequent requests | Cookie can still be stolen; initial certificate does not automatically protect the session |

In the certificate-bound token model, the resource server verifies the signature/issuer/audience/exp/scope and matches the certificate actually used on the connection against the token binding (for example, thumbprint per the applicable standard). Never simply trust a cnf claim sent by the client. If a gateway terminates mTLS, how the backend receives proof of the certificate must be protected and clearly designed.

**A JWT with a valid signature does not mean the token has not been stolen.** If the token is a bearer token, whoever possesses it can use it within its allowed scope. Sender-constrained tokens reduce this risk but do not replace private key protection, authorization checks, and revocation.

## 11. Client certificate lifecycle

Certificate credentials require a managed lifecycle as part of the identity lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> Enrollment: Verify subject and issuance authority
    Enrollment --> Issued: CA issues certificate
    Issued --> Active: Install and map principal
    Active --> Renewal: Approaching expiration
    Renewal --> Active: New certificate verified and cut over
    Active --> Revoked: Key compromised / device lost / trust terminated
    Active --> Expired: Past notAfter
    Active --> Deprovisioned: Subject/workload retired
    Revoked --> [*]
    Expired --> [*]
    Deprovisioned --> [*]
~~~

### 11.1. Enrollment

1. Identify the subject: user, device, partner, or workload.
2. Verify authority to receive the identity/SAN against an authoritative source.
3. Generate the key pair where it will be used; the private key does not need to leave the device when using CSRs.
4. Create a CSR and submit it to the registration/issuance service.
5. Verify issuance authority, profile, SAN, EKU, Key Usage, and validity period.
6. The CA signs and returns the leaf certificate/chain.
7. Install the certificate and configure trust; test a real connection before putting into service.
8. Record inventory metadata such as principal, issuer, serial, fingerprint, expiration date, and status.

A CSR proves that the requester controls the private key corresponding to the public key in the request, but **does not prove they are authorized to receive the SAN**. The enrollment authority must verify identity issuance authority separately.

### 11.2. Renewal and rotation

Renewal issues a new certificate before the old one expires. Rotation may also replace the key pair. The workflow needs:

- Pre-expiration alerts and buffer time for issuance failures;
- New key generation when policy requires rekeying or the old key carries risk;
- Validation of the new certificate: chain, SAN, EKU, validity period, and mapping;
- Phased client/server cutover with a controlled overlap window;
- Revocation/decommissioning of the old certificate after cutover;
- Updates to inventory, trust bundles, and operational alerts.

Do not keep old certificates indefinitely just to avoid disruption. Overlap periods must have a specific purpose and end date.

### 11.3. Revocation and deprovisioning

Common mechanisms:

- **CRL:** list of revoked certificates periodically downloaded/read by verifiers;
- **OCSP:** querying certificate status via a responder;
- **Short-lived certificates:** reduces the window during which a credential remains accepted after loss of control;
- **Application denylist/status check:** blocking specific principals or certificates at the application layer.

Support and behavior when OCSP/CRL is unreachable depend on the TLS stack and configuration. Fail-open/fail-closed behavior must be defined according to risk. A revoked certificate does not necessarily terminate already-established TLS connections or previously issued tokens immediately. When rapid revocation is needed, **TLS connection lifecycle, session/token revocation, and application authorization** must be coordinated.

Deprovisioning requires halting new certificate issuance, revoking/blocking active certificates, deleting or disabling the private key on the device if possible, updating principal mappings, and handling associated permissions/tokens/sessions. Merely marking a workload inactive in an inventory without blocking it at verifiers may not prevent access.

## 12. Protecting client private keys

The private key is a secret that must be protected; the public certificate can be sent over the TLS handshake, but the private key must never be sent.

Measures:

- Use a TPM, HSM, smart card, secure enclave, or OS keystore when feasible;
- Restrict process permissions allowed to use the key;
- Never store private keys in source code, container images, logs, tickets, or shared artifact repositories;
- Never share keys across dev/staging/production environments;
- Maintain backup/escrow procedures if business requires them, with strict access controls and auditing;
- Rotate/rekey when compromise is suspected; replacing only the certificate while keeping a compromised key is insufficient;
- Maintain controls for lost, jailbroken/rooted, or non-compliant devices.

A password-protected PFX/PKCS#12 file can still be copied and decrypted if the password is weak or the file is exposed. Do not treat putting a password on a key file as equivalent to hardware-backed non-exportable private key protection.

## 13. Session resumption and authentication boundaries

TLS session resumption reduces handshake overhead. However, the system must understand the client authentication policy when a connection resumes from an old session. Do not assume every resumption re-executes full client certificate validation and proof like a fresh handshake in the way the application expects.

Design considerations:

- How the TLS library/server handles client-auth state on resumption;
- Session ticket lifetime and how ticket keys are revoked/rotated;
- Whether a certificate can be revoked while a TLS session can still be resumed;
- Whether the backend checks current principal/session status for sensitive actions;
- How old sessions are invalidated when policies or memberships change.

Do not let session resumption extend the permissions of an invalidated certificate or deprovisioned principal. Exact behavior depends on TLS version, server implementation, and configuration; it must be tested against the actual stack.

## 14. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only that the certificate is signed by any CA | Unauthorized clients accepted | Restricted trust store and issuer policy |
| Not checking SAN/expected identity | Valid certificate of another client is accepted | Verify exact SAN type/value and namespace |
| Accepting inappropriate EKU | Server or other-purpose certificate used as client | Check clientAuth and Key Usage per profile |
| Using CN as a role | Name in certificate becomes business permission | Separate principal mapping and authorization |
| Sharing one private key across multiple services | One compromised service can impersonate others | Separate credentials per workload |
| Embedding private key in container image | Anyone with the image can extract the key | Runtime enrollment/secret manager/HSM |
| Trusting client certificate headers from the Internet | Attackers self-declare identity via headers | Gateway strips/overwrites headers and backend authenticates gateway |
| Backend directly reachable, bypassing gateway | Bypasses client authentication at proxy | Network policies and service authentication |
| Ignoring revocation or not tracking expiration | Invalidated credentials remain accepted | CRL/OCSP/short TTL/denylist and monitoring |
| Assuming mTLS automatically grants API permissions | Valid clients access out-of-scope resources | Authorization by action/resource/tenant |
| Retaining sessions/tokens after deprovisioning | Deactivated principals retain access | Session/token revocation and policy checks |
| Pinning fingerprints with no rotation plan | Certificate replacement causes outages or forces disabling checks | Pinning with overlap and trust update procedures |

## 15. End-to-end example: workload calling an internal API

A learning platform has `report-worker` calling `billing-api` to read billing summaries. Both services run in internal infrastructure. The system uses an internal CA to issue distinct certificates for each workload.

### 15.1. Authentication flow

1. The workload identity service verifies `report-worker` is running in an authorized environment and issues a certificate with the corresponding URI SAN.
2. `report-worker` holds its private key in its runtime/keystore environment; the public certificate is installed with the required chain.
3. `report-worker` connects to `billing-api` over mTLS; first it verifies the server certificate and DNS SAN of `billing-api`.
4. `billing-api` requests a client certificate and validates the trust chain, `clientAuth` EKU, SAN URI, validity period, status, and proof of possession.
5. `billing-api` maps the SAN URI to principal `svc_report_worker`.
6. Authorization policy permits `read_billing_summary` within assigned tenants and courses; denies `issue_refund`.
7. When `report-worker` is deleted or key compromise is suspected, the system halts new issuance, revokes/blocks the old certificate, handles sessions/tokens, and audits related requests.

### 15.2. Questions to answer

- Who is authorized to request a certificate bearing the URI SAN of `report-worker`?
- Can another certificate with the same SAN be issued by another CA trusted by the server?
- Does the backend accept identity headers directly from clients?
- If a gateway terminates mTLS, how does the backend authenticate the gateway?
- If the certificate is revoked, how are existing connections and old access tokens handled?
- If a container image is copied, is the private key carried along with it?

These questions determine whether certificate authentication is genuinely tied to a managed workload or is merely a shared certificate file.

## 16. Testing client certificate authentication

Test in an authorized environment with dedicated test CAs and clients.

| Category | Case | Expected result |
| --- | --- | --- |
| No certificate | Client presents no certificate on mandatory mTLS endpoint | Handshake/request rejected |
| Unknown CA | Certificate chain does not lead to an allowed trust anchor | Rejected |
| Expired/not yet valid | Certificate outside validity window | Rejected |
| Wrong SAN | Valid chain, but SAN is not the expected identity | Rejected |
| Wrong EKU/Key Usage | Certificate unsuitable for client authentication | Rejected |
| Wrong private key | Client fails to prove control of the certificate's public key | Handshake fails |
| Revoked certificate | Certificate revoked per enabled mechanism/policy | Rejected per policy |
| Wrong tenant | Tenant A's certificate requests tenant B's resource | Authentication may succeed, but authorization must DENY |
| Shared certificate | Two services share an identity outside policy | Detected/disallowed per enrollment policy |
| Forged proxy header | Client sends X-Client-Cert or principal header | Gateway strips/overwrites; backend does not trust forged header |
| Direct backend access | Client bypasses gateway and calls backend | Blocked or requires valid service authentication |
| Deprovision | Workload deleted while certificate is not yet expired | Blocked by revocation/status/denylist as required |
| Resumption | TLS session resumed after principal is revoked | Behaves per policy; does not maintain unauthorized access |
| Authorization | Valid certificate calls unauthorized endpoint | Returns deny/403 |

### 16.1. Inspecting metadata with OpenSSL

The commands below only inspect metadata and perform preliminary chain checks in a test environment. Never print or share private keys.

~~~bash
# View Subject, Issuer, validity, and extensions
openssl x509 -in client.crt -noout -text

# View SAN and basic information
openssl x509 -in client.crt -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage

# Verify leaf for TLS client purpose with the specified CA
openssl verify -purpose sslclient -CAfile root-ca.crt -untrusted intermediate-ca.crt client.crt
~~~

An OK result does not prove that the client holds the private key, that the principal is authorized to access the API, or that the certificate has not been revoked via online checks. The remaining aspects must be verified against the actual TLS endpoint and policy.

### 16.2. Testing mTLS with a test endpoint

~~~bash
openssl s_client \
  -connect api.internal.example:443 \
  -servername api.internal.example \
  -cert client.crt \
  -key client.key \
  -CAfile server-ca.crt \
  -verify_return_error
~~~

The command illustrates a TLS connection with a client certificate. In practice, use test files, appropriate key access permissions, server hostname verification as supported by the tool, and verify policies at the API. Do not use production certificates/keys for ad-hoc testing.

## 17. Production checklist

1. **Who is the client?** User, device, application, workload, or partner; in which namespace is the identity issued?
2. **Who is authorized to issue?** How does enrollment verify the subject and authority to request SAN/EKU?
3. **Trust store:** Which CAs/profiles does the server trust? Are client and server purposes separated?
4. **Chain:** Are signatures, Basic Constraints, Key Usage, EKU, validity period, and critical extensions thoroughly checked?
5. **Identity mapping:** How are SAN/issuer/subject mapped to internal principals? Is tenant binding enforced?
6. **Proof of possession:** Is the mTLS handshake verified by a standard TLS stack; is the private key kept off the wire?
7. **Key protection:** Are keys held in TPM/HSM/keystore or an appropriate secret manager; kept out of images/repositories?
8. **TLS termination:** Does the gateway strip spoofed headers, does the backend authenticate the gateway, and are there no bypass paths?
9. **Authorization:** Does the principal have only necessary action/resource permissions; does a valid certificate never auto-grant roles?
10. **Lifecycle:** Do enrollment, renewal, rekeying, rotation, revocation, and deprovisioning have owners and operational schedules?
11. **Session/token:** How are resumption, session cookies, and refresh/access tokens handled when a certificate/principal is revoked?
12. **Monitoring:** Is there an inventory of issuer/serial/fingerprint/expiry and alerts for expiring certificates, chain errors, and SAN mismatches?
13. **Incident response:** Is there a playbook for lost devices, compromised private keys, CA compromise, or mis-issued certificates?
14. **Testing:** Have wrong certificates, spoofed headers, gateway bypass, cross-tenant access, and unauthorized permissions been tested?

## 18. Case study exercise

An internal API enables mTLS at the gateway. The gateway verifies client certificates issued by an internal CA, then sends X-Client-CN to the backend. The backend trusts every request containing this header. All workloads share a single certificate with CN internal-service. The certificate has a three-year lifetime, and the private key is baked into the container image. When a service is deleted, there is no process to revoke the certificate or issued tokens.

**Requirements:**

1. Identify at least **eight risks** in client authentication, principal mapping, and credential lifecycle.
2. Redesign the trust boundary between client, gateway, and backend.
3. Choose SAN/namespaces and mapping rules for each workload.
4. Propose private key protection and automated certificate issuance without embedding keys in images.
5. Design deprovisioning covering certificates, TLS sessions, sessions/tokens, and API permissions.
6. Write tests for spoofed headers, clients without certificates, wrong SANs, expired certificates, and valid workloads calling unauthorized endpoints.

**Review hints:** the backend trusts only an authenticated gateway; the gateway strips client-sent headers; each workload has its own identity/certificate; SANs are issued via an enrollment authority; private keys are kept in runtime/keystores; policy separates authentication and authorization; revocation/denylist/TTL and token revocation must have tested behaviors.

## 19. Key takeaways

- A **client certificate** is an X.509 certificate presented by a client for server authentication; the client must prove possession of the private key during the TLS handshake.
- mTLS provides mutual authentication at the transport layer. Validating the chain alone is not enough: **SAN/expected identity, EKU, validity period, status, and trust policy** must also be verified.
- A valid certificate only identifies a principal per issuance rules. **Authorization** must still check action, resource, tenant, and current status.
- When TLS terminates at a gateway, the backend trusts the forwarded identity only if the gateway is authenticated, spoofed headers are stripped, and no bypass paths exist.
- Private keys must be protected, separated per workload, and managed through enrollment, renewal, rotation, revocation, and deprovisioning lifecycles.
- Certificates, TLS sessions, access tokens, and session cookies have different lifecycles; revoking one component does not automatically revoke all others.

Client certificates become a trustworthy authentication mechanism when an organization controls **who is issued an identity, how private keys are protected, which clients the server verifies, what principals are allowed to do, and how access is terminated**.
