# Differences Between Server and Client Certificates

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** PKI and Certificates for Networks  
> **Focus:** Distinguishing X.509 certificates used to **authenticate the service provider (server certificate)** from those used to **authenticate the connecting peer (client certificate)**; understanding TLS, mTLS, PKI, identity verification, and authorization; implementing secure certificate lifecycles across HTTPS, APIs, Enterprise Wi-Fi, VPNs, and cloud infrastructure.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the nature of **certificates, public/private keys, CAs, trust anchors, intermediate certificates, and trust chains**.
2. Contrast **server certificates** and **client certificates** across authentication roles, presenting party, verifying party, identifiers, **SAN**, **Key Usage**, **Extended Key Usage (EKU)**, and private-key custody.
3. Diagram **TLS server authentication** and **mutual TLS (mTLS)** in TLS 1.3, noting key differences in TLS 1.2.
4. Perform proper checks: certificate chain, validity, expected name/identity, intended purpose, CA policy, and revocation status where applicable.
5. Distinguish **device/workload authentication** via client certificates from **human authentication** and **authorization** in APIs, apps, and networks.
6. Choose issuance, distribution, revocation, and rotation models for server/client certificates internally, with partners, and across Enterprise Wi-Fi, VPNs, and service meshes.
7. Establish TLS/mTLS policies, diagnostic guides, and controlled tests without exposing private keys.

## 1. The Core Difference

A **server certificate** is presented by a **TLS server** to connecting clients to prove service identity—such as the server behind `https://api.example.test`. A **client certificate** is presented by a **TLS client** when the server demands certificate-based client authentication—such as a managed device calling an mTLS API or a laptop joining Enterprise Wi-Fi via EAP-TLS.

Crucially, both are typically **X.509 certificates** carrying a public key and issuer-signed identity details. The difference lies in **intended purpose, protocol role, verified identity, and trust policy**—not that one “encrypts” while the other “does not.”

### Quick Comparison

| Perspective | Server Certificate | Client Certificate |
|---|---|---|
| **Who usually presents it?** | TLS server (website, API, DB, reverse proxy) | TLS client (app, device, service, browser if configured) |
| **Who verifies it?** | Client verifies server | Server verifies client |
| **Question answered** | “Am I connecting to **the right service**?” | “Who/which device or workload **is connecting to me**?” |
| **Common identifiers** | DNS hostname or IP in SAN | Device ID, user ID, workload ID, URI/email/DN/SAN per PKI |
| **Typical EKU** | `id-kp-serverAuth` | `id-kp-clientAuth` |
| **Where does private key live?** | TLS server, LB, proxy, HSM/key manager | Client device, TPM/secure element, workload/secret store |
| **Verifier trust store** | Client trusts CAs authorized to issue server certs per policy | Server trusts CAs/issuers authorized to issue client certs per policy |
| **Mandatory on public web TLS?** | Normally yes for cert-authenticated HTTPS servers | No; only when endpoint enforces client certificate auth |
| **Direct effect** | Authenticates server peer; participates in handshake to secure channel | Authenticates client peer; server binds to a principal |
| **Does not replace** | Login, MFA, API authorization | API authorization, user sessions, MFA, device posture |

**Real-world example:** A browser visiting a banking site over HTTPS **authenticates the server** via its server certificate, and the user then logs in via credentials/MFA. A B2B mTLS integration may require partners both to validate the server certificate and to present a dedicated **client certificate** so the API authenticates the partner application.

## 2. PKI: How a Certificate Differs from a Private Key

**Public Key Infrastructure (PKI)** comprises roles, policies, processes, and technology for issuing and managing public-key certificates. A certificate is not a private key; it carries a **public key**, subject attributes, issuing CA info, usage constraints, validity period, and the issuer's digital signature.

```mermaid
flowchart TD
    ROOT["Root CA / Trust anchor"]
    INT["Intermediate / Issuing CA"]
    SC["Server certificate + public key"]
    CC["Client certificate + public key"]
    SERVER["Server holds separate private key"]
    CLIENT["Client holds separate private key"]
    V1["Client verifies server certificate"]
    V2["Server verifies client certificate"]

    ROOT -->|"Signs / delegates"| INT
    INT -->|"Signs end-entity"| SC
    INT -->|"Signs end-entity"| CC
    SC -. "Matching public key" .-> SERVER
    CC -. "Matching public key" .-> CLIENT
    ROOT -. "Trusted per policy" .-> V1
    ROOT -. "Trusted per policy" .-> V2
    SC --> V1
    CC --> V2
```

Simplified diagram: trust stores may contain roots, dedicated CAs, or appropriate trust anchors; **not every deployment shares one CA** across servers and clients. Good designs often separate **issuing CAs, policies, and trust domains** to contain blast radius.

### Four Components Never to Confuse

- **Certificate:** signed public data binding an identity to a public key and usage constraints.
- **Private key:** secret matching the public key, used to prove key possession in signing/auth protocols; must be protected.
- **Certificate Authority (CA):** authority/system permitted to issue certificates per policy.
- **Trust anchor / trust store:** set of CAs or keys trusted by a verifier for a specific purpose.

**A CA-signed certificate is not automatically trusted by every system.** The verifier must accept that CA and check chain, identity, usage, and policy. Public HTTPS CAs and corporate device-management CAs are often **two separate trust domains**.

## 3. What Fields Does a Certificate Hold?

Both server and client TLS certificates normally use **X.509**, governed by RFC 5280 and related profiles/protocols.

| Field / Extension | Function | What to Verify |
|---|---|---|
| **Subject** | Subject details; may include CN/O/OU per profile | Do not equate Subject CN with full hostname validation rules |
| **Issuer** | Signing CA identifier | Can a chain reach a permitted trust anchor? |
| **Serial Number** | Issuer-scoped certificate ID | Essential for revocation and auditing |
| **Validity (Not Before/After)** | Permitted validity window | Clocks and rotation schedules valid? |
| **Subject Public Key Info** | Public key and algorithm | Key size/curve/algorithm compliant with policy? |
| **Signature Algorithm** | Algorithm used by CA to sign cert | Not deprecated by policy; compatible? |
| **Subject Alternative Name (SAN)** | Identifiers like DNS, IP, URI, email, and other forms | Expected identifier present with exact type and value? |
| **Key Usage (KU)** | Permitted crypto operations like `digitalSignature`, `keyEncipherment`, `keyCertSign` | Used consistently with TLS profile? |
| **Extended Key Usage (EKU)** | Application constraints like `serverAuth`/`clientAuth` | Verifier checks matching usage? |
| **Basic Constraints** | Distinguishes CA from end-entity and optional path length | Issuing CAs hold `CA:TRUE`; leaves usually `CA:FALSE` |
| **Authority/Subject Key Identifier** | Links cert to CA keys in chains | Chain resolves to right CA and key? |
| **CRL Distribution Points / AIA** | Hints for CRL/issuer/OCSP locations if present | Revocation policy and reachability align? |
| **Certificate Policies / Name Constraints** | Policy and identity-scope limits where used | Actually enforced by verifier? |

**Presence of an extension does not prove enforcement.** A certificate with the right SAN fails security goals if the client turns off hostname verification; a client cert with the right EKU fails security if the server grants admin privileges to every trusted cert.

## 4. EKU and Key Usage: Clear Distinction

**Extended Key Usage (EKU)** constrains intended application contexts for a key/certificate. Two OIDs matter most here:

| EKU | OID | Typical Purpose |
|---|---|---|
| `id-kp-serverAuth` | `1.3.6.1.5.5.7.3.1` | TLS Web Server Authentication |
| `id-kp-clientAuth` | `1.3.6.1.5.5.7.3.2` | TLS Web Client Authentication |

**Key Usage** defines permitted **cryptographic operations** for the key. For example, in TLS 1.3 certificate authentication, the private key creates handshake signatures, so profiles must support `digitalSignature`. Legacy TLS 1.2 RSA key-exchange suites had `keyEncipherment` needs, yet **legacy requirements should not dictate modern baselines**.

### Illustrative Table

| Certificate Profile | BasicConstraints | Typical KU | Typical EKU |
|---|---|---|---|
| **TLS server leaf** | `CA:FALSE` | `digitalSignature` (per key/handshake) | `serverAuth` |
| **TLS client leaf** | `CA:FALSE` | `digitalSignature` (per method) | `clientAuth` |
| **Issuing CA** | `CA:TRUE` | `keyCertSign`, `cRLSign` if issuing CRLs | Not a TLS leaf; CA EKU constraints depend on design |
| **Dual-use leaf** | `CA:FALSE` | Depends on usage | May carry both EKUs, yet **avoid as a default** |

**Standards accuracy note:** Under RFC 5280, EKU may be **omitted** in some profiles, and constraint semantics vary with application purpose and CA policy. Hence **never claim “missing EKU always fails everywhere”** nor “carrying both EKUs is universally safe to share.” Specify target EKUs explicitly and enforce them in verifiers.

### Why Avoid Merging Server and Client Certificates Arbitrarily?

If one private key/certificate serves as both server and client identity:

- Compromising one end enables impersonating the other.
- Hard to separate privileges between service hosts and calling workloads.
- Rotation, revocation, and logging blur distinct functions.
- Broad EKUs or issuer policies invite unintended credential reuse.

Design **distinct credentials per principal and purpose**. Intentional dual-use certs exist in specific architectures, yet require formal risk assessment and strict policies rather than default adoption.

## 5. Server Certificate: Verifying the Right Service

Server certificates provide **proof of server identity** in a TLS handshake. When reaching `api.partner.example.test`, the client must confirm the server's certificate is valid **for that exact destination**.

### Client-Side Verification Steps

1. **Chain of trust:** leaf through intermediates to a client-trusted trust anchor.
2. **Validity:** current time aligns with `NotBefore`/`NotAfter`.
3. **Expected hostname/identity:** matches target hostname via appropriate DNS SAN.
4. **Certificate usage:** EKU/KU and algorithms satisfy server-auth policy.
5. **Signature/path validation:** signatures, constraints, and CA paths pass.
6. **Revocation status:** evaluated per app/PKI CRL/OCSP or alternative policy.
7. **Security policy:** no prohibited certificates, CAs, keys, or signature algorithms.

### Valid vs. Invalid Examples

```text
Client target URL: https://billing.example.test

Server presents:
  SAN: DNS:billing.example.test
  EKU: serverAuth
  Basic Constraints: CA:FALSE
  Chain: Issuing CA -> Client-trusted Root CA

With matching policy:
  [OK] Server identity can be verified.

If server presents:
  SAN: DNS:reporting.example.test

Outcome:
  [FAIL] Does not match hostname billing.example.test,
         even if signed by the same CA and unexpired.
```

**Remember:** For modern DNS hostnames, base verification on **SAN `dNSName`** per application rules and standards rather than relying on **CN fallback**. For **IP literal** connections, require matching **`iPAddress` SAN**; `DNS:192.0.2.10` is not an IP-type SAN.

### SNI Differs from Hostname Verification

**Server Name Indication (SNI)** lets the server select the virtual host and certificate matching the client's hint. SNI never authenticates the server: the client must still verify the returned certificate matches the **expected hostname**.

## 6. Client Certificate: Verifying Who Connects

A client certificate is **requested by a TLS server** to authenticate **client identity**. In managed environments, clients may be:

- Services calling internal or B2B APIs;
- Corporate laptops carrying device certificates;
- Apps running on servers, containers, or VMs;
- Admins/operators using browsers with client certificates;
- IoT gateways, controllers, or secure-element devices;
- Sidecars/service mesh proxies representing workloads.

**Client identity is not always a human username.** A certificate might state “workload `orders-api` in trust domain X,” while human end-users log in and get authorized **independently**.

### What Does the Server Verify?

1. Whether the client sent a certificate **when policy requires it**.
2. Chain to a **CA authorized to issue client certificates** for that endpoint.
3. EKU/KU and certificate policy suitable for client authentication.
4. Client proved private-key possession via the TLS handshake.
5. Identity in SAN/Subject/URI or agreed field **matches an allowed principal**.
6. Certificate is unexpired/unrevoked per policy, and device/workload is unblocked in inventory.
7. Principal's role and **authorization** permit the requested endpoint/action.

A valid client certificate proves only the **certified credential/principal**. It **never guarantees** the device is malware-free, a human passed MFA, the machine wasn't hijacked, or the principal may access all resources.

## 7. Why Are Server Certificates More Common Than Client Certificates?

Most public websites must assure browsers of the **server's identity** before transmitting passwords, tokens, or PII. Issuing managed client certificates to millions of casual visitors is rarely practical.

Thus the prevailing pattern is:

- **TLS server authentication:** server certificate required under PKI; client presents no cert.
- **Application authentication:** users authenticate via passwords/SSO/MFA, sessions, or OAuth/OIDC tokens.
- **Application authorization:** API checks user/role/scope/ownership post-auth.

**mTLS** shines where the organization controls both sides or holds formal trust/issuance agreements: service-to-service, enterprise devices, B2B integrations, and administrative interfaces.

**Never equate client certificates with “double encryption.”** In mTLS, both peers authenticate via certificates within **one TLS session** using the protocol's key schedule.

## 8. TLS Server Authentication: Conceptual Sequence

In TLS 1.3, peers negotiate version, key share, and server authentication. After ServerHello, subsequent handshake messages are encrypted under handshake keys.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Browser
    participant S as Server / HTTPS API
    C->>S: ClientHello (TLS versions, key share, SNI)
    S-->>C: ServerHello (selected version/key share)
    Note over C,S: Derive handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: Certificate (server chain)
    S-->>C: CertificateVerify + Finished
    C->>C: Verify chain, serverAuth policy, SAN/hostname
    C->>S: Finished (only if validation passes)
    Note over C,S: Application traffic keys protect data
    C->>S: API request over TLS
    S-->>C: Response (separate authorization)
```

This diagram covers only a **full TLS 1.3 handshake with server certificate**, not all cases. **PSK resumption** may omit Certificate exchanges; **HelloRetryRequest** and extensions can add steps.

### Which Part Proves the Private Key?

The certificate holds only the **public key and CA signature**. The server uses its private key to create a **handshake proof** (`CertificateVerify` in TLS 1.3), letting the client verify the server controls the matching private key. This binding also covers the handshake transcript and TLS key establishment.

**You cannot authenticate a server merely by receiving a certificate file** without validating handshake proof, chain, and hostname.

## 9. Mutual TLS (mTLS): Both Sides Authenticate

**mTLS** adds server requests for and validation of **client certificates**. In TLS 1.3, the server sends `CertificateRequest` during the handshake when authenticating clients.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client service / device
    participant S as API gateway / server
    C->>S: ClientHello (version, key_share)
    S-->>C: ServerHello
    Note over C,S: Derive handshake keys
    S-->>C: EncryptedExtensions + CertificateRequest
    S-->>C: Server Certificate + CertificateVerify + Finished
    C->>C: Verify server CA/hostname/EKU
    C->>S: Client Certificate + CertificateVerify + Finished
    S->>S: Verify client CA/EKU/identity, proof of key
    Note over C,S: TLS handshake completes if both pass policy
    C->>S: API request over mTLS channel
    S->>S: Map client principal -> role/scope/authorization
    S-->>C: API response or deny
```

This diagram is a **simplified happy path**, not a complete packet trace. Exact ordering, optional messages, certificate selection, post-handshake auth, and resumption depend on version/config. In **TLS 1.2**, `CertificateRequest` and client certificate messages sit differently in the handshake. The core idea remains **mutual presentation and verification of identity proofs**.

### Distinguishing Three Decisions

| Step | Check | Who Decides? |
|---|---|---|
| **TLS server authentication** | Right hostname/server and trusted CA? | Client |
| **TLS client authentication** | Valid client certificate and accepted principal? | Server or TLS termination proxy |
| **Application authorization** | May this principal call this route, read this object, or edit this resource? | Gateway/app/IAM per policy |

**Containment relationship:** Certificate authentication **establishes connection identity**. It is **not** full authorization. If a server accepts a valid cert and opens every endpoint, authorization remains broken.

## 10. Client and Server Trust Stores Usually Differ

In server-only TLS:

- **Client trust store** holds trust anchors to verify **server certificates**.
- The server uses its own **certificate/private key**, typically from a **key store** or secret manager.
- The server **does not need** a list of client CAs if it does not run mTLS.

In mTLS:

- The client must **trust the server's issuer** and validate server identity.
- The server must **trust the client's issuer** and validate client identity.
- Both trust stores **can differ**, and separating them is usually desirable.

```mermaid
flowchart LR
    subgraph CLIENT["Client / workload A"]
       CT["Trust store A: CAs issuing server certs"]
       CK["Client cert + private key"]
    end
    subgraph SERVER["Server / API B"]
       ST["Trust store B: CAs issuing client certs"]
       SK["Server cert + private key"]
    end
    CK -->|"Client identity in mTLS"| ST
    SK -->|"Server identity"| CT
    CLIENT <-->|"1 mutually authenticated TLS channel"| SERVER
```

**Never treat “all certs under one Root CA” as authorization for everything.** One corporate CA can serve many departments across diverse SANs/Subjects. Servers need **issuer scoping and identity-to-authorization mapping**, not just “signed by InternalRoot.”

### Trust Store vs. Key Store

| Component | Contents | Risks |
|---|---|---|
| **Trust store** | CAs/trust anchors or pinned/approved certs for peer verification | Overly broad trust; skipping expected identity checks |
| **Key store / private-key store** | Entity's own private key and certificate chain | Key compromise; overly broad secret read permissions |
| **CA signing system** | CA signing private key, issuance config, policies | Compromise allows forging certs within scope |
| **Revocation / inventory service** | Issued certificate registry, status, and owners | Un-updated or unchecked status allows revoked credentials |

**Apply distinct permissions to each store.** Trust stores should not become private-key repositories, even though formats like PKCS#12 can hold certificates, chains, and private keys together.

## 11. Chain Validation and Common Failures

Typical certificate hierarchy:

```text
Root CA (verifier's trust anchor)
  └── Intermediate / Issuing CA
       └── End-entity certificate (server or client)
```

Verifiers check signatures, validity, CA BasicConstraints/KeyUsage, constraints, and applicable policies—plus **identity checks** for the peer.

### Diagnostic Scenarios

| Symptom | Possible Cause | Verification Method |
|---|---|---|
| `unknown_ca` | Trust store missing CA or invalid chain | Check root/intermediate/cert path and trust domain |
| `certificate_expired` | Leaf/issuer expired, clock skew | Check `NotBefore`/`NotAfter` and system clocks |
| `bad_certificate` | Cert fails policy/format/identity | Check KU/EKU, signature, SAN, chain |
| `certificate_required` or equivalent | Server demands client cert; client sends none | Check TLS profile, cert selection, issuer list |
| `unsupported_certificate` | Unsupported key algorithm/EKU/format | Check client/server TLS library and policies |
| Hostname mismatch | SAN DNS/IP misses target | Check URL/SNI/expected hostname and SAN type |
| Valid client cert yet API `403` | Auth succeeded; authorization denied | Check identity mapping, role/scope, object owner |
| Proxied mTLS failure | Client cert checked at wrong hop; proxy fails forwarding principal safely | Check termination topology, trusted headers, upstream mTLS |
| Wi-Fi devices fail 802.1X | Wrong CA/RADIUS name, missing or expired client cert | Check EAP-TLS profile, MDM/PKI, RADIUS logs |

**TLS library error codes do not always pinpoint root causes.** Many stacks emit a generic `handshake_failure`. Collect redacted logs from both sides rather than guessing from one alert code.

## 12. Subjects and SANs: Server Hostnames vs. Client Principals

### Server Identity

HTTPS server certificates typically carry:

- `dNSName` for service names like `billing.example.test`;
- `iPAddress` when clients genuinely connect by IP literal and policy allows;
- multiple SANs when one endpoint serves multiple owned hostnames;
- domain/CA constraints appropriate to the trust system.

A certificate covering one domain's SAN **does not prove** the server may serve unrelated domains in the organization.

### Client Identity

An enterprise may represent client principals via:

- `rfc822Name` or email identity for users, **if** PKI and verifiers are designed for it;
- `uniformResourceIdentifier` (URI SAN) for workload/service identities;
- `otherName` per enterprise profiles;
- Subject DN/serial or certificate policy mapped in asset inventory.

**No single client SAN type spans all protocols and vendors.** Exact SAN choice must be specified by **certificate profile, verifier implementation, and identity source**, never trusting user roles derived from an arbitrary CN.

### Identity Policy Example

```yaml
serverIdentity:
  expectedDNSName: "api.partner.example.test"
  trustedIssuers:
    - "PartnerServerIssuingCA"
  requireEku: "serverAuth"
clientIdentity:
  trustedIssuers:
    - "CorpWorkloadClientCA"
  requireEku: "clientAuth"
  acceptedUriSanPrefixes:
    - "spiffe://corp.example.test/ns/orders/"
  mapToPrincipal: "workload-identity"
authorization:
  allowedOperations:
    - "POST /v1/orders"
  denyByDefault: true
```

This YAML **illustrates policy intent**, not a universal gateway config format. `spiffe://...` prefixes represent valid security identities only when backed by properly configured **SPIFFE trust domains, issuers, and verifiers**—never trust self-asserted URIs blindly.

## 13. Issuance: CSR, CA, and Certificate Profiles

A standard PKI flow:

1. Subject generates a **private/public key pair** in a protected location, or uses an approved key-provisioning service.
2. Creates a **Certificate Signing Request (CSR)** carrying the public key and proposed attributes.
3. CA/registration authority verifies entitlement to the identity per **profile**.
4. CA issues a certificate with policy-enforced **SAN/KU/EKU/validity**, never blindly honoring every CSR extension.
5. Subject receives leaf certificate and chain while **private keys stay secure**.
6. Deploy to server/client, verify handshakes, and record inventory/owner/expiry.
7. Renew/rotate, revoke, replace, and retire credentials throughout the lifecycle.

### Recommended Profile Comparison

| Attribute | Server Certificate Profile | Client Certificate Profile |
|---|---|---|
| **Pre-issuance proof** | Domain/service/server ownership validation | User/device/workload identity and owner validation |
| **SAN** | Service DNS/IP per CA policy | URI/`otherName`/email/DN or ID per enterprise PKI |
| **EKU** | `serverAuth` | `clientAuth` |
| **Private key placement** | HSM/secret store or server key manager | TPM/secure element, host/workload key store |
| **Appropriate CA** | Public WebPKI or private CA per audience | Typically private/workload/device PKI trusted by server |
| **Rotation** | Tied to service name, cert expiry, deployment | Tied to device/user/workload lifecycle; revoke on offboarding |
| **Revocation trigger** | Key compromise, hostname/control-plane incident, CA fault | Lost device, departing employee, compromised workload |
| **Authorization** | Which hostnames may this server represent? | Which routes, subnets, and actions may this client invoke? |

**Public CAs issuing HTTPS certs** and **private CAs issuing client identities** are not interchangeable by default. Public WebPKI obeys domain-validation and server-auth policies; internal client certificates usually need **dedicated CAs and verifier policies**.

## 14. Lab Examples: Creating Server and Client CSRs

These commands demonstrate **CSR structure and reading certificates** on authorized test hosts only. They do **not** create a production PKI; real issuance requires policy-enforcing CAs/management tools.

### Creating a Server Private Key and CSR

```bash
# Run in lab with OpenSSL supporting EC P-256 and -addext.
# openssl genpkey prompts for passphrase when encrypting the private key.
openssl genpkey -algorithm EC \
  -pkeyopt ec_paramgen_curve:P-256 \
  -aes-256-cbc -out server.key

openssl req -new \
  -key server.key \
  -out server.csr \
  -subj "/CN=api.example.test" \
  -addext "subjectAltName=DNS:api.example.test"

# Read-only CSR inspection; issues no certificate.
openssl req -in server.csr -noout -text
```

### Creating a Client Private Key and CSR

```bash
openssl genpkey -algorithm EC \
  -pkeyopt ec_paramgen_curve:P-256 \
  -aes-256-cbc -out client.key

openssl req -new \
  -key client.key \
  -out client.csr \
  -subj "/CN=orders-client-demo" \
  -addext "subjectAltName=URI:spiffe://corp.example.test/ns/orders/sa/caller"

openssl req -in client.csr -noout -text
```

**Key distinction:** Both CSRs carry only **public keys and requested fields**; neither establishes CA approval for `serverAuth` or `clientAuth`. The CA applies its **issuing profile** to set/check KU/EKU and verify identity entitlement. **Never assume setting `CN=server` or `CN=client` grants the corresponding certificate purpose.**

### Lab Security Rules

- `server.key` / `client.key` hold **private keys**; never commit to Git, send in chat/tickets, or log them.
- Protect test accounts and hosts; dispose of lab keys per policy afterward.
- Never use ad-hoc self-rolled CAs to sign production certificates.
- Never include others' domains in CSRs to seek unauthorized privileges.
- Encrypted keys at rest still require safe **passphrase and runtime decryption** management.

## 15. Inspecting Certificates and Checking Purpose

Assume the lab CA issued `server.pem` and `client.pem`, paired with `issuing-ca.pem` and `root-ca.pem`.

```bash
# Inspect certificate metadata, SAN, KU/EKU, validity.
openssl x509 -in server.pem -noout -text
openssl x509 -in client.pem -noout -text

# Inspect validity dates, issuer, and subject.
openssl x509 -in server.pem -noout -dates -issuer -subject
openssl x509 -in client.pem -noout -dates -issuer -subject

# Verify server certificate against CA and expected hostname.
openssl verify -CAfile root-ca.pem \
  -untrusted issuing-ca.pem \
  -purpose sslserver \
  -verify_hostname api.example.test \
  server.pem

# Verify client certificate chain and client-auth purpose.
openssl verify -CAfile root-ca.pem \
  -untrusted issuing-ca.pem \
  -purpose sslclient \
  client.pem
```

**These commands illustrate** select OpenSSL checks against certificate files; outcomes vary by **OpenSSL version, trust store, revocation setup, and real policies**. A certificate passing `openssl verify` is not guaranteed **accepted by peers in a live TLS handshake**, nor granted app permissions.

### Common Misunderstanding

`openssl verify -purpose sslclient` does not know an API expects principal `orders-client`; it primarily verifies chain and OpenSSL-defined purpose. **Authorization**—such as “only `orders` workload may invoke `/v1/orders`”—must be enforced independently at the API gateway or service.

## 16. Controlled Server-Only TLS and mTLS Testing

### Server-Authenticated HTTPS Connection

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile root-ca.pem \
  -brief
```

This tests **server authentication** for a lab/private CA. For public-CA endpoints, CA bundle selection depends on OS/OpenSSL configuration.

### mTLS Connection

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile root-ca.pem \
  -cert client.pem \
  -key client.key \
  -brief
```

**Never conclude “mTLS works” just because passing `-cert`/`-key` exited cleanly.** The server might not require client certs, might skip checking identity, or might allow optional client certs. Inspect the **server-side authentication decision**, mapped principal, and run **negative tests omitting or presenting invalid client certificates**.

### Negative Test Matrix

| Case | Expected Result |
|---|---|
| Client matches server CA, hostname, and TLS policy | TLS connection succeeds |
| Server cert valid CA yet mismatched SAN hostname | Client rejects |
| Server certificate expired | Client rejects per policy |
| Endpoint requires mTLS yet client omits cert | Server rejects authentication/access |
| Client cert has wrong EKU/policy | Verifier rejects per policy |
| Client cert from CA outside allowlist | Server rejects |
| Valid client cert lacking API permissions | TLS auth passes; API returns `403`/deny per policy |
| Client private key mismatches cert | Fails proof-of-possession |
| Revoked certificate | Rejected per active revocation mechanism |
| Client certificate rotated | Old credential rejected after controlled overlap |

**Never pass `-k`, `--insecure`, or install trust-all managers** just to pass tests. Those strip identity protection.

## 17. NGINX: Server-Only TLS vs. mTLS

Snippets below are **educational examples**, not complete production configs.

### Server Certificate for HTTPS

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/pki/server/fullchain.pem;
    ssl_certificate_key /etc/pki/server/private.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        return 200 "Server TLS only (demo)\n";
    }
}
```

Here the **server presents a certificate** to clients without **requiring** a client certificate. A real app may still use tokens/cookies/OIDC for user auth. Server hostname validation happens **on the client** and cannot be inferred from a 200 response.

### Enabling mTLS on a Controlled Listener

```nginx
server {
    listen 8443 ssl;
    server_name partner-api.example.test;

    ssl_certificate     /etc/pki/server/fullchain.pem;
    ssl_certificate_key /etc/pki/server/private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Dedicated CA authorized to verify client certificates.
    ssl_client_certificate /etc/pki/client-ca/trusted-issuers.pem;
    ssl_verify_client on;
    ssl_verify_depth 3;

    location /v1/ {
        # Demo does not proxy to backend;
        # real apps must map identity -> authorization.
        return 200 "Client certificate verified at TLS proxy (demo)\n";
    }
}
```

### Mandatory Additional Checks

- `ssl_verify_client on` mandates a client cert at the **TLS listener**; `optional` permits uncertified clients and requires app-level enforcement.
- `ssl_client_certificate` points to CAs NGINX trusts for client verification, **not to a client private key**.
- Keep allowed client CAs **narrow**; never configure a root CA issuing broad unrelated identities and grant blanket access.
- When proxying to backends, enforce **identity mapping and authorization** rather than returning 200 merely for a valid cert.
- NGINX/OpenSSL versions differ on TLS 1.3 ciphers, CRL/OCSP handling, logging, and client cert validation; test against your exact runtime.
- Avoid logging full raw client certs or private keys when fingerprints/serials and verified identities suffice.

**TLS termination creates a new trust boundary**: client-to-NGINX mTLS does not ensure NGINX-to-backend uses mTLS; design internal hops and trusted identity propagation explicitly.

## 18. Java/JSSE: Server and Client Certs in Applications

Java provides **KeyStores**, **TrustStores**, and JSSE APIs aligning cleanly with both roles.

| Java Application | Own Private Key/Cert | Trust Store to Verify Peer |
|---|---|---|
| **HTTPS server** | Server key + server certificate chain | No client trust needed without mTLS |
| **HTTPS server enforcing mTLS** | Server key + chain | CAs/trust domains permitted to issue client certs |
| **TLS client calling ordinary API** | May omit client key/cert | API server's CA/trust domain |
| **TLS client calling mTLS API** | Client key + client certificate chain | API server's CA/trust domain |

### API Example Enforcing Client Certificates

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLServerSocket;

public final class MtlsServerSocketDemo {
    public static SSLServerSocket create(
            SSLContext configuredContext,
            int port) throws Exception {

        // SSLContext must be configured with server key/cert,
        // and trust managers trusting only approved client issuers.
        SSLServerSocket socket =
            (SSLServerSocket) configuredContext
                .getServerSocketFactory().createServerSocket(port);

        socket.setEnabledProtocols(
            new String[] {"TLSv1.3", "TLSv1.2"}
        );
        socket.setNeedClientAuth(true);
        return socket;
    }
}
```

**Not production-complete**: `SSLContext` needs proper KeyManagers/TrustManagers, certificate profiles/policies, app authorization, and socket error handling. `setNeedClientAuth(true)` tells JSSE to require client certificates during handshakes; it **does not assign users or roles**.

### Java Clients Using mTLS

A TLS client needs a KeyManager supplying the matching client cert when requested, plus a TrustManager verifying the **server**. For HTTPS, ensure **hostname verification** is active at the HTTPS/endpoint-identification layer rather than checking chain only.

**Never swap trust stores and key stores to “fix handshakes.”** Arbitrarily adding a `clientAuth` CA to a server-verification trust store widens trust unexpectedly.

## 19. Is a Client Certificate Machine, Human, or Workload Identity?

A certificate does not mean “this is definitely human A” unless the issuing system binds and attests that identity.

### Three Common Models

| Model | Identity on Cert | What Is Still Required |
|---|---|---|
| **Device certificate** | Managed device ID, serial/asset principal | Device compliance, owner, user login, NAC policy |
| **User certificate** | User principal per enterprise PKI | User lifecycle, MFA/sessions per risk, revoke on departure |
| **Workload/service certificate** | Service account, URI SAN, workload principal | Service authorization, workload attestation, rotation, trust domain |

**Device certificate ≠ user authentication.** A managed laptop can be a shared workstation or host multiple logins. A device cert proves machine credential possession; APIs still need user/role authentication when required by business logic.

**Workload certificate ≠ automatically safe instance.** If a host/container is compromised, attackers can **wield the active credential** even with non-exportable private keys if malware can invoke the key provider. Runtime defense, host hardening, least privilege, and behavioral detection remain essential.

### Layering Multiple Identities

For example, a B2B API may require:

1. mTLS authenticating the partner company's **client application**;
2. An OAuth access token specifying **scope and actor/business context**;
3. API authorization checking resource owner and contract;
4. Audit logs recording both client cert principal and app/user identity.

OAuth and mTLS are complementary, not rivals. **Client certs bind the transport connection**, while tokens express app-layer permissions—using standard certificate-bound access tokens where supported.

## 20. In Enterprise Wi-Fi, Who Is the Server and Who Is the Client?

In **802.1X/EAP-TLS**, “server certificate” and “client certificate” still refer to **authentication roles**, though the flow is not a standard HTTPS call.

Roles:

- **Supplicant:** laptop/phone/device requesting WLAN access.
- **Authenticator:** AP or WLAN controller enforcing port/network access.
- **Authentication server:** RADIUS/EAP server handling authentication per configuration.

```mermaid
sequenceDiagram
    autonumber
    participant D as Managed device / Supplicant
    participant AP as AP / Authenticator
    participant R as RADIUS / EAP server
    D->>AP: Request Enterprise WLAN access
    AP->>R: Forward EAP per AAA architecture
    R-->>D: Server certificate in EAP-TLS relayed via AP
    D->>D: Verify CA, expected server name, EAP policy
    D->>R: Client/device certificate and proof of key in EAP-TLS
    R->>R: Verify chain, client identity, and policy
    R-->>AP: Authentication result / role per policy
    AP-->>D: Network access allowed or denied
```

This diagram **simplifies EAP-TLS** rather than listing exact EAP frames. Critically, **the device must verify the right EAP/RADIUS server identity** before trusting the exchange; the AP acts merely as a relay/controller and **never becomes a trusted CA**.

### Connection to Rogue AP / Evil Twin

An AP spoofing an SSID can attract device association attempts. If the client **skips verifying server certificate/CA/name**, it may enter untrusted authentication exchanges depending on EAP method. Properly managed EAP-TLS checks server identity and uses strong client credentials to mitigate this risk.

**Never install a client cert and allow any RADIUS server.** MDM/supplicant profiles must pin expected CA and server identity, forbidding users from clicking past cert errors just to get online.

## 21. In VPNs, Where Do Server and Client Certificates Sit?

### TLS-Based Remote-Access VPN

Some VPNs use TLS for control and/or data planes. In those deployments:

- The VPN gateway holds a **server certificate**;
- The VPN client verifies **VPN gateway identity**;
- The gateway may request a **client certificate** from the device/user;
- VPN policy still governs subnet/application authorization post-auth.

### IKEv2/IPsec Using Certificates

**IKEv2 is not a TLS handshake**; it uses **`IKE_SA_INIT`/`IKE_AUTH`** and certificate/private-key authentication tailored to IKEv2. Colloquially, gateway certs are often called “server certs” and remote device certs “client certs,” yet **roles and certificate policies must follow IKEv2/device specs** rather than copying TLS EKU/hostname rules blindly.

| Technology | Authentication Path | Key Takeaway |
|---|---|---|
| **HTTPS server-only** | Server TLS cert | Client validates hostname/server |
| **HTTPS mTLS** | Both server and client TLS certs | Bidirectional trust, then authorization |
| **EAP-TLS Wi-Fi** | TLS inside EAP between supplicant and EAP server | Device checks server; server checks client |
| **TLS-based VPN** | Vendor VPN TLS profile | TLS identities plus VPN authorization |
| **IKEv2/IPsec** | IKE authentication per standards and config | Do not equate IKE with TLS or EAP-TLS |

An established VPN tunnel **never grants automatic access** to management VLANs or data zones. Routing, firewalls, NAC, IAM, and app authorization continue to govern traffic.

## 22. PKI in Cloud, Kubernetes, and Service Mesh

In microservices/cloud, clients and servers are typically **workloads**, not humans.

### Service-to-Service mTLS Model

```mermaid
flowchart LR
    A["Service A / caller"]
    AM["Client cert + key for A"]
    B["Service B / receiver"]
    BM["Server cert + key for B"]
    CA["Workload issuing CA"]
    AUTH["Service authorization"]
    LOG["Security telemetry"]

    CA -->|"Issue"| AM
    CA -->|"Issue"| BM
    A --> AM
    B --> BM
    AM <-->|"mTLS; peer identity validated"| BM
    BM --> AUTH
    AUTH -. "Allow/deny + principal" .-> LOG
```

Many service meshes manage workload identities, auto-issued certs, and short-lived rotations. Certificates may encode **service identities** via **SPIFFE X.509-SVIDs**, typically using a **URI SAN** like `spiffe://trust-domain/ns/payments/sa/processor`.

### Key Points

- Workload identity cannot be just an IP or pod name, as both churn rapidly.
- When a mesh proxy terminates/originates TLS for an app, confirm **which point validates peers**, who sees plaintext, and whether the app receives verified identity context safely.
- **CA trust domains** define accepted identities; avoid sharing broad root/issuing CAs unnecessarily.
- Short-lived rotation cuts credential abuse windows, yet never replaces private key controls and authorization.
- Sidecar ingress/egress, databases, third-party APIs, and paths **outside the mesh** require explicit policies.
- Cloud IAM, NetworkPolicies, VPC security groups/NACLs, and egress restrictions add orthogonal defense layers.

**Never equate “mTLS enabled = complete Zero Trust.”** Zero Trust requires continuous identity verification, resource-level authorization, device/workload context, and telemetry; mTLS supplies connection-level attestation.

## 23. TLS Termination, Reverse Proxies, and Identity Header Spoofing

Often, client certificates are checked at **NGINX, Envoy, an API gateway, WAF, or cloud load balancer** rather than inside the app process itself.

```mermaid
flowchart LR
    C["Partner client + client cert"]
    G["Gateway verifies mTLS"]
    H["Verified principal / metadata"]
    A["Application authorization"]
    DB["Business data"]
    BAD["Internet client sends forged header"]

    C <-->|"mTLS handshake"| G
    G -->|"Trusted metadata only"| H
    H --> A
    A -->|"If authorized"| DB
    BAD -. "Self-asserted header" .-> G
    G -. "Strip/rewrite untrusted headers" .-> X["Never trust identity headers from Internet"]
```

**Risk:** If backends trust headers like `X-Client-Cert`, `X-Client-DN`, or `X-Authenticated-User` that Internet clients can inject or send directly around the gateway, attackers can spoof authenticated identities.

### Conditions for Safe Identity Forwarding

1. Gateway **genuinely verifies the client certificate**, rather than reading a certificate string from an HTTP header.
2. Untrusted client-supplied identity headers are **stripped and overwritten** at the boundary.
3. Backends accept traffic strictly from trusted gateways per network policy, ideally with internal hop authentication.
4. Forwarded metadata is signed/wrapped or sent over a controlled architecture channel.
5. Verified identities **map to least-privilege principals**, never defaulting to admin.
6. Block **direct-to-origin bypasses** across IPv4/IPv6 and alternate routes.
7. Audit header encodings, duplicate headers, and proxy/framework normalization quirks.

**Certificate forwarding ≠ certificate authentication.** An app reading a PEM string from an HTTP header cannot treat it as proof the client holds the private key on **the app's own TLS hop** unless the gateway provides trusted authentication guarantees.

## 24. Lifecycle: Issuance, Renewal, Rotation, and Offboarding

Certificates expire. Manage lifecycles for **both servers and clients** continuously beyond initial setup.

### Server Certificate Workflow

1. Verify owner/domain/service identity.
2. Generate key pair in an approved key store/HSM or controlled workflow.
3. Issue cert from appropriate CA; install full chain on server/LB/CDN.
4. Automate expiry tracking and renewal, e.g., via ACME where appropriate.
5. Re-verify SNI/SAN and client trust post-rotation.
6. Revoke on key compromise or domain/service ownership changes.
7. Purge old certs/keys across nodes and DR instances after cutover.

### Client Certificate Workflow

1. Verify device/user/workload in identity inventory.
2. Issue cert from `clientAuth`-scoped issuing CA/profile.
3. Provision keys via TPM/secure element/MDM/workload identity manager where supported.
4. Bind cert identity to roles/scopes/resource policies.
5. Rotate periodically or auto-issue short-lived certs.
6. Revoke/block identity on lost devices, disabled accounts, deleted workloads, or suspected compromise.
7. Handle existing sessions and cached auth state post-revocation.

### Common Issuance Protocols/Tools

| Mechanism | Typical Target | Governance Focus |
|---|---|---|
| **ACME** | Automated server certs and supported profiles | DNS/HTTP challenges, account keys, domain authorization |
| **EST** | Device/enterprise certificate enrollment | Bootstrap identity, trust anchors, renewal |
| **SCEP** | Certain MDM/network-device workflows | Profiles, enrollment authentication, deployment limits |
| **MDM + enterprise CA** | Laptops/phones/devices | Owners, managed device status, revocation, compliance |
| **SPIFFE/SPIRE or workload PKI** | Short-lived workload identities | Attestation, trust domains, automated rotation |
| **Cloud certificate manager** | Public/internal certs on LBs, gateways, cloud services | Key export rules, scope, backend TLS checks |

**An enrollment protocol alone does not guarantee identity integrity.** Client certificate trust holds only when **enrollment/attestation** rigorously verifies eligibility and key custody.

## 25. Certificate Revocation: CRL, OCSP, and Short-Lived Certificates

**Revocation** invalidates trust in a certificate prior to expiration. Traditional mechanisms include:

- **CRL (Certificate Revocation List):** CA publishes lists of revoked serials periodically.
- **OCSP:** verifiers query (or receive stapled) status for specific certs where supported.

### Limitations Not to Overlook

- TLS clients and servers do not all check CRL/OCSP identically or under the same policies.
- OCSP responders/CRL endpoints can go down; **fail-open/fail-closed** trade security against availability and require explicit sign-off.
- Revocation propagation incurs lag, caches, and validity windows; “revoked” does not instantly kill active sessions.
- With **short-lived certificates**, aggressive rotation lowers reliance on revocation, yet **never replaces** killing identities/tunnels/sessions during incidents.
- OCSP stapling is primarily common in **server certificate** flows; for **internal client certificates**, server-side revocation checks vary by PKI and gateway.
- On private key compromise, address secondary credentials, sessions/tokens, and usage investigation.

### Offboarding Scenario

A departing employee retains an unexpired client certificate on a laptop. If the mTLS server checks only chain/expiry without **revocation/identity denial**, the credential still passes. Thus you must:

1. Revoke or disable the credential in PKI;
2. update identity/authorization directories;
3. enforce policies on active sessions and session-bound tokens;
4. monitor telemetry for post-offboarding credential use.

**Revoking a server certificate** likewise does not guarantee every client blocks it if client revocation checks are non-mandatory or disabled; replace the certificate and verify from representative clients.

## 26. Private Key Protection and Blast Radius

Certificates are largely public; **private keys demand strict protection**.

### Server Private Keys

- Store in HSMs, key managers, or encrypted/least-privilege secret stores where appropriate.
- Avoid spreading one private key broadly across unrelated services.
- Guard backups, restores, and distribution to load-balancer nodes.
- Monitor certificate/key/listener config changes.
- Maintain **key compromise response** and rotate/replace workflows.

### Client Private Keys

- Use TPMs, secure enclaves/elements, or workload secret managers where feasible.
- Keep client keys out of container images, repos, CI logs, or shared config files.
- Separate credentials per device/user/workload so **principals revoke individually**.
- Restrict keystore access so unrelated apps/services cannot read keys.
- Even for non-exportable keys, guard **signing access** against compromised processes; prevent unauthorized usage, not just byte extraction.

### Blast Radius of Shared Keys

| Mistake | Potential Impact |
|---|---|
| One shared client cert/key across 100 devices | Devices indistinguishable; revoking breaks all 100 |
| One server key copied across environments | Collapses dev/staging/prod isolation; widens blast radius |
| Overly broad client CA trust root | Unrelated purpose certs accepted as valid principals if identity policy lacks |
| Logging private keys in CI pipelines | Keys exposed for impersonation |
| Reissuing compromised cert with same key | Fails to remediate key compromise |
| Relying on expiry without offboarding | Former users/devices retain valid credentials until expiry |

## 27. Observability and Logging: Who Was Verified?

An mTLS architecture needs clear telemetry showing **where authentication happened** and **which principal was verified**, not merely “TLS success.”

### Suggested Event Schema

```json
{
  "event_time": "2026-11-28T12:00:00Z",
  "service": "partner-api-lab",
  "tls_termination": "gateway-demo-01",
  "protocol": "TLSv1.3",
  "server_identity": "api.partner.example.test",
  "client_certificate_requested": true,
  "client_certificate_verified": true,
  "client_issuer": "CorpWorkloadClientCA",
  "client_serial": "DEMO-0010",
  "client_identity": "workload:orders-client",
  "authorization_action": "deny",
  "authorization_reason": "scope-not-granted",
  "route": "POST /v1/admin/delete",
  "request_id": "mtls-demo-010"
}
```

**Hypothetical schema only, not a live log.** `client_certificate_verified=true` is valid only when the logging component itself **performed verification**—never mark verified based on a client-supplied header.

### Useful Telemetry Fields

| Category | Fields | Notes |
|---|---|---|
| **TLS handshake** | Version, cipher, SNI/ALPN, success/failure | A TCP connection is not TLS success |
| **Server identity** | Expected SAN, issuer, serial, expiry, client validation result | Server cannot blindly know whether every client checked hostname |
| **Client identity** | Subject/SAN principal, issuer, serial/fingerprint, verify result | Log only verifier-authenticated identities |
| **Authorization** | Principal, requested resource, allow/deny, reason | TLS auth differs from authorization |
| **PKI operations** | Cert issued/renewed/revoked, rotation failures, owners | Minimize PII; guard CA events |
| **Detection** | Cert mismatch, unknown issuer, expired cert, unusual source | Correlate context before declaring an attack |

Never log **private keys, passphrases, full credentials/tokens, PII payloads, or needless raw certs** in SIEM. Serials/fingerprints can correlate devices/users; enforce retention and access controls.

## 28. STRIDE Threat Modeling

| STRIDE Category | Scenario | Control |
|---|---|---|
| **Spoofing** | Client skips server hostname check; API accepts client cert from wrong CA/identity | SAN/chain/identity validation, mTLS trust policy |
| **Tampering** | Modifying trust stores, CA policies, proxy headers, or enrollment profiles | RBAC/PAM, signed configs, change audits |
| **Repudiation** | Untraceable who issued client cert or altered principal rights | CA audits, inventory, issuance tickets, app request IDs |
| **Information Disclosure** | Server private key leaked, shared client certs, plaintext post-termination hops | HSM/TPM, key isolation, backend TLS, segmentation |
| **Denial of Service** | Broken CA/cert rotation, CRL/OCSP outages, mTLS handshake floods | HA PKI, rotation canaries, caching/failover policies |
| **Elevation of Privilege** | Accepting any valid client CA cert and granting admin access | Identity-to-role mapping, per-route authz, deny by default |

### Sample Threat Statement

> A partner mTLS API trusts all certificates signed by an internal CA without inspecting URI SANs or partner scoping. A valid workload in another department holding a client certificate from that same CA can authenticate as a client and invoke out-of-scope APIs if application authorization is absent. Mitigate via dedicated issuing CAs/trust domains or strict issuer–SAN binding, principal mapping, per-route scopes, and allow/deny audit logging.

**Bottom line:** “Valid certificate” does not mean “permitted every action.” A CA **attests identity** within its domain, while the service enforces **authorization**.

## 29. Case Study: HTTPS Works Yet Client Reaches the Wrong Server

**Hypothetical scenario:** An enterprise app calls `https://payments.partner.example.test` over TLS 1.3. The server returns a certificate signed by a trusted CA whose SAN is `reports.partner.example.test`. A developer proposes disabling hostname verification to restore the integration.

### Analysis

- **TLS 1.3 protocol:** negotiated cleanly, yet insufficient to prove the intended peer.
- **CA chain:** valid; however, it authenticates the issuer, **not** the target destination.
- **SAN mismatch:** client cannot confirm the certificate belongs to the requested hostname.
- **If hostname verification is disabled:** creates risk of accepting another server carrying any trusted CA cert, crippling TLS authentication.

### Remediation

1. Verify target hostname/port, SNI, DNS, and CDN/LB path.
2. Check if server cert deployment hit the wrong virtual host or omitted a SAN.
3. Coordinate with the partner to fix certificate/SNI/endpoint config.
4. Never deploy trust-all or skip hostname verification in production.
5. Re-test chain, SAN, expiry, TLS version, API functionality, and authorization.

**Conclusion:** This is a **server certificate identity failure**. Issuing a new **client certificate** cannot solve it; the two sides verify distinct targets.

## 30. Case Study: B2B mTLS API Grants Every Partner Admin Access

**Hypothetical scenario:** An API gateway demands client certificates from a partner CA. Any cert with a valid chain passes, and the gateway injects `X-Partner-Authenticated: true`. Backends check only this header—allowing even administrative routes.

### Problems

- mTLS proves a client credential came from a trusted CA, **not administrative authority**.
- Lacks identity → partner → resource → scope mapping.
- Boolean header omits principal specificity and enables spoofing if backends are reachable directly.
- If the CA serves multiple partners, cross-tenant privilege escalation grows severe.

### Redesign

1. Gateway verifies client cert chain/EKU and **specific allowed client identifiers**, not just the CA.
2. Map SAN/issuer or partner-dedicated CA to a distinct **principal**.
3. Pass trusted principal metadata to backends over authenticated channels; strip/rewrite client-supplied headers.
4. Backends enforce authorization per route, tenant, scope, and object owner.
5. Negative test: a genuine client cert **lacking admin route scope** must be denied.
6. Log certificate issuer/serial and authorization decisions for investigations.

**Expected result:** Authorized clients retain contract functionality; other clients or under-scoped certs cannot escalate privileges.

## 31. Case Study: Enterprise Wi-Fi EAP-TLS and Revoked Client Certs

**Hypothetical scenario:** A corporate laptop uses EAP-TLS with a device client certificate. The laptop is lost; IT disables the user account, yet the device cert stays unexpired. WLAN still trusts the issuing CA without checking revocation or identity denial.

### Triage Questions

- Does the cert represent the **device** or the **user**?
- Has CA/identity inventory flagged the device as lost?
- Does the RADIUS/EAP server check revocation or device status?
- Does disabling the user account block the device in NAC?
- What policy terminates existing Wi-Fi/VPN sessions?

### Remediation

1. Revoke/disable the device certificate per policy and confirm RADIUS enforces it.
2. Block the corresponding identity/NAC role immediately if required.
3. Audit active sessions and anomalous activity post-loss.
4. Ensure managed EAP-TLS profiles still validate the **server certificate**, avoiding new gaps during remediation.
5. Automate offboarding integration across MDM, PKI, IAM, and WLAN controllers.

**Lesson:** **Client certificate** lifecycles bind to devices/principals and access rights; disabling a user account does not automatically revoke a machine certificate.

## 32. Gherkin Test Suite

This test suite fits **authorized labs** with synthetic CAs/certs, staging environments, or integration suites; never probe unauthorized targets.

```gherkin
Feature: Distinguish server and client certificates in secure network access

  Scenario: TLS client validates the intended server
    Given an HTTPS client expects api.example.test
    And the server presents an unexpired serverAuth certificate
    And the certificate chain terminates at an approved server CA
    And the SAN contains DNS:api.example.test
    When the TLS handshake completes
    Then the client accepts the server identity under its policy
    And the selected protocol and cipher are recorded

  Scenario: A wrong server SAN is rejected
    Given the client expects api.example.test
    And the server certificate SAN is DNS:other.example.test
    When certificate verification occurs
    Then the client rejects the server identity
    And hostname validation is not disabled to bypass the failure

  Scenario: mTLS endpoint rejects a missing client certificate
    Given a protected API requires client certificate authentication
    When a client does not present the required certificate
    Then the server does not accept the client as an authenticated principal
    And the protected API action is denied

  Scenario: Client cert without the approved issuing trust is rejected
    Given the API trusts only CorpWorkloadClientCA for client authentication
    And an otherwise valid client cert chains to an unrelated CA
    When client certificate verification occurs
    Then the API gateway rejects the client certificate
    And no privileged principal is created

  Scenario: A server certificate is not automatically a client credential
    Given the client certificate policy requires the clientAuth purpose
    And an end-entity certificate is restricted to serverAuth
    When the certificate is presented as a client certificate
    Then the client-authentication policy rejects its usage

  Scenario: Valid client certificate does not imply all API permissions
    Given a partner has a valid clientAuth certificate
    And its principal has permission only for POST /v1/orders
    When the partner calls DELETE /v1/admin/accounts
    Then TLS client authentication may succeed
    And application authorization denies the requested operation

  Scenario: A forwarded identity header cannot be spoofed
    Given the API gateway verifies client certificates
    And the backend accepts identity only from the authenticated gateway
    When an external client supplies a forged X-Client-Identity header
    Then the gateway removes or replaces the untrusted header
    And the backend does not elevate the forged identity

  Scenario: A revoked device certificate loses network access
    Given a device credential is revoked under organizational policy
    And the EAP-TLS or mTLS verifier enforces that status
    When the device attempts a new protected authentication
    Then it is denied by the appropriate verifier or access policy
    And the decision is auditable without logging private keys

  Scenario: Certificate rotation preserves service identity
    Given a server has a new certificate with the approved hostname and CA chain
    And the old certificate will expire soon
    When the deployment rotates the server certificate
    Then representative clients still validate the expected server identity
    And the old key is retired according to policy
```

### Lab PASS Criteria

- Server-only HTTPS verifies CA, SAN, EKU/usage, and server private-key proof.
- mTLS endpoints reject clients missing certificates or with wrong CA/identity/usage.
- Valid client certs lacking route privileges cannot execute restricted actions.
- Revocation/offboarding tested against real verifier policy.
- Proxied/mesh systems ignore client-supplied identity headers.
- Zero keys/PSKs/passphrases appear in logs or reports.
- Logs distinguish **authentication failure** from **authorization deny**.
- Tests execute on the right TLS hop and protocol rather than inferring from cert filenames.

## 33. Common Misconceptions

**“Server certificates encrypt; client certificates just log in.”** No. Both are public-key credentials for TLS authentication; **session keys** derived during the handshake protect traffic. Roles differ by who presents and who verifies.

**“HTTPS means the user is authenticated.”** No. HTTPS usually authenticates the server; user login and authorization are separate layers.

**“mTLS is two independent encryption layers.”** No. mTLS is normally **one TLS connection with mutual authentication**, not stacked double encryption.

**“Any X.509 certificate works as a client certificate.”** No. Verifiers enforce EKU/`clientAuth`, KU, issuer, policy, and specific identity rules.

**“Missing EKU always fails in every verifier.”** Not universally; behavior depends on profiles, RFCs, and implementations. In managed PKI, set explicit usages and enforce them.

**“A CA-signed cert makes every server/client trustworthy.”** No. Trust anchors, peer identity, SAN, usage, and authorization must all be checked.

**“Server cert has right CN so SAN is optional.”** Modern HTTPS requires checking **appropriate SANs**, never relying on CN fallback as standard practice.

**“Putting both `serverAuth` and `clientAuth` in one cert is optimal.”** Not by default. Separate credentials limit blast radius and clarify lifecycles/revocation.

**“Client certificates always identify human users.”** No. They often identify machines, workloads, services, or devices.

**“Non-exportable private keys mean malware cannot use them.”** No. A compromised process permitted to **invoke signing** via the key provider can still abuse it; protect runtimes and privileges.

**“With a valid client certificate, API authorization isn't needed.”** False. TLS authentication and app authorization are separate decisions.

**“mTLS at the API gateway means the backend verifies client certs directly.”** Not necessarily. The app may receive gateway-verified principals, requiring trusted internal links and header-spoof defenses.

**“Reissuing the cert with the same private key fixes a key compromise.”** No. Compromised private keys must be rotated and affected credentials handled.

**“Revoking a cert drops all open sessions instantly.”** Not automatically. Inspect revocation mechanics, caches, session lifetimes, and active disconnect policies.

**“Wi-Fi EAP-TLS only needs a client certificate.”** No. The supplicant must also **verify the EAP/RADIUS server identity** and access policy.

**“IKEv2 certificate authentication is TLS/mTLS.”** No. IKEv2 runs its own authentication protocol and certificate rules per IKE specifications.

**“TLS 1.3 eliminates certificate management.”** No. Certificate-authenticated TLS 1.3 still demands valid chains, SANs/identities, KU/EKUs, key protection, and renewal.

## 34. Server and Client Certificate Design Checklist

- [ ] Map every **TLS hop** and identify server vs. client roles, including CDN→origin, LB→app, app→DB, mesh, and partner APIs.
- [ ] Distinguish **server-authenticated TLS** from **mTLS**; require client certs strictly where needed.
- [ ] Give server certs exact DNS/IP SANs, matching `serverAuth` profile, and protected private keys.
- [ ] Give client certs principal-specific identities, matching `clientAuth` profile, and unique keys per device/user/workload where feasible.
- [ ] Ensure clients verify **server trust anchors, chains, hostnames, and usages**; never use trust-all.
- [ ] Ensure mTLS servers verify **client issuers, chains, usages, identities, and policies**, not just “certificate present.”
- [ ] Separate CA/issuing profiles by trust domain and purpose where sensible; keep root trust narrow.
- [ ] Enforce KU/EKU/BasicConstraints and certificate policies per profile; never use CA certs as leaves.
- [ ] Implement identity-to-role mapping, deny-by-default, and per-route/resource authorization.
- [ ] Inventory CAs, issuers, serials, SAN principals, owners, expiries, and consuming systems.
- [ ] Guard private keys in HSMs/TPMs/secure elements/secret stores per platform; keep out of Git and logs.
- [ ] Have MDM/PKI issue and revoke device certificates; tie offboarding to NAC/VPN/app policy.
- [ ] Ensure EAP-TLS supplicants verify RADIUS server CA/name; forbid bypassing certificate warnings.
- [ ] Keep VPN TLS and IKEv2 certificate use cases cleanly aligned to their protocols.
- [ ] Scope trust domains clearly across service meshes, sidecars, and mTLS proxies with no unintended plaintext paths.
- [ ] Strip/rewrite untrusted identity headers at reverse proxies; block direct-to-origin bypasses.
- [ ] Run scheduled renewal/rotation, expiry alerting, and rollover drills.
- [ ] Configure CRL/OCSP/identity-deny revocation with reviewed fail-open/fail-closed policies.
- [ ] Maintain key-compromise playbooks: rotate keys/certs, revoke, audit sessions/tokens, and revoke privileges.
- [ ] Enforce baseline TLS versions/ciphers on both peers (prefer TLS 1.3 or strong TLS 1.2 where needed).
- [ ] Run negative tests: wrong SAN, wrong CA, wrong EKU, missing client cert, expired/revoked cert, key mismatch.
- [ ] Run positive tests proving valid principals receive **only authorized scopes**, never blanket access.
- [ ] Separate certificate verification outcomes from application authorization outcomes in logs.
- [ ] Log only needed fingerprints/serials and identities—never private keys or secrets.
- [ ] Track every certificate exception with owner, justification, scope, expiration, and audited approval.
- [ ] Maintain a triage runbook tracing **TLS version → peer cert → CA/chain → SAN/EKU → authentication → authorization**.

## Conclusion

**Server certificates** and **client certificates** share an **X.509/PKI** foundation yet serve **opposite authentication directions**. Server certificates help clients confirm “this is the exact service I intended to contact”; client certificates help servers confirm “this is the authorized device, user, or workload connecting.” Typical HTTPS uses only server certificates, whereas **mTLS** uses certificates on both sides and requires policy-compliant peer verification on both.

The distinction goes far beyond filenames. Security design must specify **issuers/trust domains, SANs/identities, EKUs/KUs, private-key placement, chain validation, lifecycles, and authorization**. Combined with **modern TLS, firewalls, segmentation, NAC, Wi-Fi EAP-TLS, VPNs, cloud IAM, service meshes, and IDS/IPS monitoring**, certificates form a reliable identity pillar—never an all-access pass across resources.

**Further reading:** RFC 5280 (*Internet X.509 Public Key Infrastructure Certificate and CRL Profile*); RFC 8446 (*TLS 1.3*); RFC 5246 (*TLS 1.2*); RFC 6125 and service-identity updates in TLS; RFC 9525 (*Service Identity in TLS*); RFC 9325 (*Recommendations for Secure Use of TLS and DTLS*); RFC 5216 and RFC 9190 (*EAP-TLS*); RFC 7296 (*IKEv2*); RFC 7030 (*Enrollment over Secure Transport – EST*); RFC 8555 (*ACME*); RFC 8705 (*OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*); SPIFFE X.509-SVID docs, NIST SP 800-52, and OWASP *Transport Layer Security Cheat Sheet*. Always verify exact features of your deployed CA, TLS library, proxy, JDK, RADIUS, VPN, cloud, and service mesh.
