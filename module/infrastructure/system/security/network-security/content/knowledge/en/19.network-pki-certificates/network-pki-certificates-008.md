# Certificates for Internal Servers: PKI Design, TLS Verification, and Lifecycle Management

## 1. Why Do Internal Servers Also Need Certificates?

In an enterprise, most traffic does not merely flow from external browsers to public websites. Employee laptops visit `https://portal.corp.example.com`; APIs inside private subnets call databases, message brokers, or gRPC services; VPN gateways route users to internal apps; monitoring systems exchange telemetry with network gear. All of this traffic still faces risks of **eavesdropping, endpoint spoofing, or path tampering** if security relies only on “being inside the LAN.”

A **digital certificate**, commonly an **X.509 certificate** in TLS, binds a public key to an **identity declared and verified under a Certificate Authority (CA) policy**. When a client properly validates the server certificate and completes TLS, it has grounds to trust it is communicating with an endpoint holding the corresponding private key and authorized for the **target service name**.

Internal server certificates are especially valuable for:

- Browsers or apps connecting to **intranets, APIs, admin dashboards, CI/CD, VPN portals, load balancers**.
- Services communicating over **TLS/mTLS** across private networks, VPCs/VNets, or Kubernetes.
- Devices crossing **branch offices, guest networks, DMZs, VPNs, proxies, SD-WAN, and cloud** boundaries.
- Enforcing **key rotation, revocation, expiration tracking, and issuance audits** instead of sprawling unmanaged self-signed certificates.
- Adopting **Zero Trust**: never trusting a connection merely because the source IP sits on an internal network.

> **Principle:** a “private” network reduces some exposure paths yet **never replaces server authentication or channel encryption**. Conversely, a valid TLS certificate **does not grant data-read privileges**: after server authentication, application authentication and authorization remain mandatory.

### Lesson Objectives

After this lesson, learners can explain internal PKI architecture, analyze **certificate chains, SANs, EKUs, key usages, trust stores, and revocation**, choose public vs. private CAs appropriately, structure issuance and automated renewal, inspect TLS via read-only tools, troubleshoot certificate failures, and design multi-layered network security.

## 2. Distinguishing Certificates, Private Keys, CAs, and TLS

| Component | Role | Secret? |
|---|---|---|
| **Private key** | Signs/proves key control or participates in cryptographic operations | **Yes**, must be strictly protected |
| **Public key** | Used to verify corresponding operations | No |
| **X.509 Certificate** | Holds public key, identity/attributes, and CA signature | Mostly public; **contains no private key** |
| **Root CA certificate** | Trust anchor trusted by systems/apps | Certificate is public, yet the **root private key** is highly sensitive |
| **Intermediate/issuing CA** | Issues end certificates under delegated policy | Issuing CA private key is highly sensitive |
| **CSR** (*Certificate Signing Request*) | Certificate request holding public key and proposed details | Typically not secret; request authorization must be verified |
| **Trust store** | Set of trust anchors and policies accepted by a client | Contents usually non-secret, yet modifications must be guarded |
| **TLS** | Handshake protocol authenticating peers and establishing secure channels | Derives session keys, checks certificates and supported algorithms |
| **DNS** | Maps service names to addresses/endpoints | Does not prove an endpoint owns a TLS identity |

**Certificates do not encrypt data on their own.** In modern TLS, the handshake verifies identity and derives **session keys**; symmetric cryptography protects data thereafter. A certificate carrying a valid CA signature while the client **skips hostname verification** still fails to authenticate the intended server.

### 2.1. Server Authentication vs. Application Access

For example, an employee opens the internal HR portal:

1. DNS returns the IP for `hr.corp.example.com`.
2. TLS verifies certificate chain, hostname, and other conditions.
3. The browser establishes a protected connection to the authenticated server.
4. The app still requires IdP/SSO, MFA, or user session authentication.
5. The backend enforces **RBAC/ABAC and per-record permissions**, not just “user reached HTTPS.”

**Server authentication (TLS) ≠ user authentication (SSO) ≠ authorization (permissions).**

## 3. What Information Does an X.509 Certificate Contain?

Certificates carry key fields governed by **RFC 5280** and related TLS/service identity profiles.

| Field | Meaning for Internal Servers | What to Verify |
|---|---|---|
| **Subject** | Declared entity name fields | Never rely on Subject/CN instead of SAN for modern DNS identity checks |
| **Subject Alternative Name (SAN)** | Issued DNS names, IPs, or other identity types per policy | Connection hostname must match exact type/value per rules |
| **Issuer** | Organization/CA that issued the certificate | Does the chain reach an approved trust anchor? |
| **Serial number** | Certificate identifier assigned by the issuer | Track issuance/revocation; serials are not globally unique across CAs |
| **Not Before / Not After** | Validity window | Are clocks synchronized? Is expiration near? |
| **Subject Public Key Info** | Algorithm and public key | Satisfies crypto baseline and client compatibility? |
| **Signature Algorithm** | Algorithm used by the CA to sign the certificate | Safely supported by policy/validator? |
| **Basic Constraints** | Identifies CA vs. end-entity and chain depth limits | Server leaves normally carry `CA:FALSE` |
| **Key Usage (KU)** | Permitted cryptographic key uses like digital signature | Compatible with actual TLS/certificate profile |
| **Extended Key Usage (EKU)** | Permitted app uses like `serverAuth` or `clientAuth` | TLS servers normally need `serverAuth` per policy/validator |
| **Authority Key Identifier / Subject Key Identifier** | Aids chain construction and CA key matching | Helpful when CAs rotate keys or have multiple intermediates |
| **AIA / CRL Distribution Points** | Hints for fetching CA certs or revocation status if present | Can clients actually reach those endpoints? |
| **Certificate Policies / Name Constraints** | Policy OIDs and namespace constraints on intermediates in some designs | Check client validation support and enforcement limits |

Not every certificate requires every extension, and validation rules depend on **expected identity, intended purpose, OS/TLS library, PKI profile, and trust policy**. Never infer a certificate “passes standards” merely from a green UI badge.

### 3.1. SAN Matters More Than Common Name

For **modern TLS server identity**, **DNS-ID in SAN** is the primary basis for client hostname validation. Never design new internal certificates around “just set `CN=server1` and hope every client trusts it.”

Example:

```text
Subject:
  CN = portal.corp.example.com

Subject Alternative Name:
  DNS:portal.corp.example.com
  DNS:portal.internal.example.com
```

When clients visit `https://portal.corp.example.com`, validators match that hostname against the **DNS SAN**. When connecting by **IP literal**, verify matching **IP SAN** rules; a DNS SAN holding IP-like text does not substitute for an IP address SAN.

### 3.2. EKU and KU Are Not Decorative

TLS server certificates need appropriate **Key Usage and Extended Key Usage**, such as **`digitalSignature`** and **`id-kp-serverAuth`** in many modern TLS setups. Never reuse a client-authentication certificate on a server and silence validator errors.

A certificate can cover multiple purposes under policy, yet **separating server and client certificates** clarifies privilege boundaries, lifecycles, and auditing—especially in mTLS.

## 4. PKI Trust Chain: Root, Intermediate, and Server Leaf

In internal PKI, a common hierarchy uses a **root CA** distributed as a client trust anchor; the root signs one or more **issuing intermediate CAs**; intermediates issue **end-entity/leaf certificates** to servers.

```mermaid
flowchart TB
  ROOT["Internal Root CA / Trust anchor<br/>Strictly protected private key"]
  INT["Issuing CA - Servers<br/>Verifies issuance authority"]
  APP["TLS certificate: portal.corp.example.com"]
  API["TLS certificate: api.corp.example.com"]
  ROOT -->|"CA signature"| INT
  INT -->|"Issue leaf"| APP
  INT -->|"Issue leaf"| API
  TRUST["Client trust store"] -. "Trusts root cert and validates path" .-> ROOT
  C["Browser / service client"] -->|"TLS hostname validation"| APP
```

### 4.1. Why Not Use the Root CA to Sign Every Server Directly?

If the root CA private key sits online on daily issuance systems, compromising that host breaks the **trust anchor** for countless services. Sound design typically:

1. Keeps the **root CA** in a hardened zone, offline or strictly protected with HSMs as required.
2. Uses **issuing intermediates** for policy-enforced automated issuance.
3. Separates issuing CAs by **environment, purpose, or trust tier** when warranted.
4. Enforces **Basic Constraints, Key Usage, Name Constraints**, and request-authorization policies.
5. Maintains tested rotation, backup/recovery, and **root migration** procedures.

Intermediates are still CAs: their private keys **must never** be placed in containers or repositories like ordinary config files.

### 4.2. What Is Chain Validation?

The client finds a verifiable certificate path from the leaf through issuing CAs to a **trust anchor it trusts**. It validates signatures, validity, purpose, CA constraints, and policies; verifying server identity by hostname/name type is a **related yet distinct step**.

A “mathematically valid signature” alone is never enough: an attacker can create a self-signed root CA and sign server certificates. Unless the client **trusts** that root, the chain is rejected. Conversely, adding an **untrusted third-party root CA** to system trust stores expands trust to unintended hostnames.

### 4.3. Which Certificates Should the Server Send?

During TLS, servers normally send the **leaf** plus required **intermediate certificates** so clients can build the path. The Root CA already resides in client trust stores and **does not need** to be sent by the server. Never rely on clients auto-fetching intermediates over AIA, since internal/air-gapped networks may block outbound access.

Chain ordering, `fullchain.pem` formatting, and config syntax vary by product. Inspect **the live chain actually served**, not merely files placed on disk.

## 5. When to Use a Private CA vs. a Public CA

### 5.1. Private CA

A **private/internal CA** fits when:

- Servers target **managed laptops, server-to-server traffic, or private/air-gapped environments**.
- The enterprise can distribute trust anchors and manage clients.
- Custom **certificate profiles, lifetimes, EKUs, namespaces, and identity policies** are needed internally.
- Systems use workload identities or name constraints inside a controlled trust domain.

The benefit is full policy control; the trade-off is running **CAs, enrollment, trust distribution, revocation, and monitoring**. If an external user lacks the corporate root, their browser warns the certificate is **untrusted**—which is proper behavior.

### 5.2. Public CA for Internally Resolved Hostnames

A service **not exposed to the public Internet** can still use a **public CA certificate** if its hostname lies under a **real domain controlled by the organization** and the CA can verify domain control via a supported method (e.g., ACME DNS-01 where appropriate).

Example:

```text
app.corp.example.com
   Internal DNS → application private IP
   Certificate → public CA, if org controls real domain and validation passes
```

Using a public CA does not require opening inbound HTTPS from the Internet; **DNS-based domain validation** works per CA rules. However, public issuance typically triggers **Certificate Transparency (CT)** logging, exposing hostnames via public certificate metadata.

**Never seek public CA certs for arbitrary internal-only labels** lacking valid domain control, such as private unregistered names, or expect public CAs to certify arbitrary private IPs.

### 5.3. Decision Comparison

| Criterion | Private CA | Public CA |
|---|---|---|
| Trusted by default on clients | No; must distribute trust anchors | Many OSes/browsers already trust CAs in root programs |
| Naming scope | Custom internal namespace/policy | Subject to domain validation and public CA rules |
| Fit for purely internal servers | Strong if client fleet is managed | Strong when using real registered domains with clean validation |
| Root/issuing CA protection | Organization bears full responsibility | Public CA operates CA; org guards accounts/validation |
| Public CT/logging | Not required in private PKI model | Public TLS issuance normally entails transparency obligations |
| Enrollment/renewal | Self-built or PKI platform | ACME or CA-supported methods |
| Key limitations | Trust store and lifecycle complexity | Name/policy restrictions, metadata exposure, CA dependency |

You do not need a single CA for everything: a **browser-facing intranet** and **short-lived workload identities** have different trust requirements.

## 6. Naming Internal Servers and Configuring SANs

Certificates must reflect **how clients actually access the service**. If users visit `https://git.corp.example.com`, a certificate for `server-17.local` fails hostname verification for that URL.

### 6.1. Prefer Stable DNS Names

In multi-VM setups, avoid forcing clients onto instance hostnames/IPs that shift during scaling or failover. Use **managed FQDNs** representing the service, mapped to load balancers or virtual IPs:

```text
git.corp.example.com       → internal load balancer
registry.corp.example.com  → internal service endpoint
grafana.corp.example.com   → monitoring gateway
```

`example.com` is a documentation domain; names here **do not represent real infrastructure**. In production, use namespaces your organization genuinely owns and administers.

### 6.2. DNS SAN, IP SAN, and Other Identity Types

| Client Accesses Via | Appropriate Identifier | Note |
|---|---|---|
| `https://git.corp.example.com` | DNS SAN: `git.corp.example.com` | Checked per DNS-ID rules |
| `https://192.0.2.10` | IP SAN: `192.0.2.10` | RFC 5737 documentation IP in example; requires proper IP-ID |
| `https://[2001:db8::10]` | Matching IPv6 IP SAN | URL syntax has brackets; SAN holds binary address without brackets |
| gRPC to service name | Endpoint DNS SAN or URI/service identity per validator | Confirm which identifier type clients verify |
| SPIFFE workload identity | URI SAN e.g., `spiffe://corp.example/ns/prod/sa/api` | Requires SPIFFE-aware verifier; not a browser DNS hostname |

**Never dump every possible DNS, IP, and URI into every certificate.** Each added identifier expands what that private key can impersonate; issue strictly per **service ownership and genuine need**.

### 6.3. Wildcard Certificates

A `*.corp.example.com` certificate covers a set of hostnames per accepted wildcard rules, yet:

- Usually does not match multi-level names like `api.dev.corp.example.com`.
- Does not cover the apex `corp.example.com` automatically.
- Sharing one private key across many hosts means one host key leak compromises **many names**.
- Issuance and renewal need clear ownership; avoid pushing wildcard keys across an entire fleet.

**Prefer per-service/endpoint leaf certificates** whenever automation scales. Use wildcards only with risk assessment and proper key management.

### 6.4. SNI and Split-Horizon DNS

**Server Name Indication (SNI)** lets servers/proxies pick TLS configs and certificates by the ClientHello hostname where supported. **Split-horizon DNS** can resolve the same FQDN to internal IPs inside the office and another address for authorized external clients.

Neither SNI nor DNS suffices to trust an endpoint:

- DNS provides only the **network path**.
- SNI states **the name the client intends to reach**.
- Certificates must still pass **chain + hostname validation**.
- Servers may host multiple virtual hosts and certificates; test every hostname.

## 7. Designing Internal PKI with Separation of Duties and Trust Boundaries

Reference architecture:

```mermaid
flowchart TB
  SEC["Security / PKI governance"]
  ROOT["Offline/strongly protected Root CA"]
  ISS["Internal Issuing CA"]
  RA["Registration Authority / Enrollment policy"]
  INV["Service inventory / owner / workload identity"]
  HOST["Web / API / VPN / device server"]
  TRUST["Managed trust distribution"]
  CL["Browsers / service clients"]
  SEC --> ROOT
  ROOT -->|"delegates via intermediate cert"| ISS
  INV --> RA
  RA -->|"validates name, owner, and issuance rights"| ISS
  ISS -->|"signed leaf"| HOST
  ROOT -->|"public root certificate"| TRUST
  TRUST --> CL
  CL -->|"TLS validation"| HOST
```

### 7.1. Separation of Roles

| Role | Appropriate Privileges | Should Not Have |
|---|---|---|
| **PKI owner** | CA policies, root/intermediate control, issuance oversight | Arbitrary unverified cert issuance |
| **RA/enrollment authority** | Verify owner and naming rights | Direct admin over root private key by default |
| **Application/service owner** | Request/deploy certs for approved names | Requesting certs for other domains/tenants |
| **Infrastructure automation** | Issue/renew/deploy certs within policy | Modifying global CA or trust stores |
| **Endpoint management** | Distribute root trust and client policies | Trusting arbitrary private CAs |
| **SOC/audit** | Read logs, investigate incidents and drift | Accessing private keys needlessly |

Sound automated issuance **binds requester identity, project/namespace, allowed SANs, EKU, validity, and approver** rather than treating any host-submitted CSR as valid for arbitrary names.

### 7.2. CA Policy and Namespace Boundaries

Possible designs:

- Issuing CA A for **internal servers** with `serverAuth`.
- Issuing CA B for **client device identities** with `clientAuth`.
- Issuing CA C for **workload mTLS** within a managed trust domain.

**Name Constraints**, CA path length, and policy OIDs add technical separation in some systems, yet demand **validator testing**. Name Constraints do not automatically govern every URI/service identity as designers might hope. Enforce CA limits through **enrollment/issuance policies** as well.

## 8. Managing Client Trust Stores: Whom to Trust, and Where?

Clients cannot verify a private CA without the matching **trust anchor** in the store their TLS stack uses. Inspect every client class:

- **Windows domain-joined/managed:** certificate stores and deployment policies via enterprise endpoint management.
- **macOS/iOS:** trust settings/MDM profiles, potentially requiring explicit trust steps by cert type and OS.
- **Linux:** distro system CA stores, package/update tools, or app-specific trust configs.
- **Java:** JVM truststore or app-configured trust managers, distinct from the OS store.
- **Container images:** bundled trust files inside images that do not inherit host updates automatically.
- **Kubernetes workloads:** CA bundles mounted via secrets/configs, init/bootstrap flows, or service mesh—guard update rights.
- **Browsers:** may use OS trust or standalone browser root stores depending on browser/platform/policy.
- **Network/IoT devices:** often maintain separate stores with limited update/revocation support.

### 8.1. Discourage “Import Any Root to Make Errors Disappear”

A trusted root CA can authorize certificates for **many hostnames or identities** checked by clients. Adding an unvetted root into a **system-wide trust store** opens excessive trust.

Design controls:

1. Verify root **provenance and fingerprint** over a trusted management channel.
2. Push via **MDM, GPO, configuration management**, or authorized mechanisms.
3. Scope trust by **application/function** where feasible and practical.
4. Track bundle versions, rollout dates, lagging hosts, and rollback plans.
5. Support **parallel old+new trust** during root migrations.

**A Java client inside a container may not trust the same roots as a browser on an admin laptop.** Test directly inside the **exact consumer runtime and container image**.

### 8.2. Trust Anchors Are Not Server Certificates

**Never add individual leaf server certificates to the OS Trusted Root store** to bypass chain errors. Leaf/certificate pinning in apps needs dedicated policy and rotation plans; it breaks on rekeys. For large private PKIs, the standard model is **trusting roots/intermediates per policy and checking hostname/service identity**.

## 9. Private Keys: Where Do They Live and Who Can Use Them?

**The private key is the server certificate's most critical asset.** If copied, an unauthorized party can impersonate the server whenever able to steer traffic or abuse related signing/auth capabilities.

### 9.1. Management Principles

- Generate private keys on the **approved host, HSM/KMS, or key provisioning system**; avoid unneeded exports.
- Tie keys to service owners, host/workload identities, environments, and exact certificates.
- Enforce **least-privilege** file permissions so only the required process reads or uses the key.
- Never commit keys to Git, container images, unencrypted backups, tickets, or screenshots.
- If distributed via a secret manager, enforce **encryption, minimal IAM, auditing, and rotation**.
- When rotating keys, deploy the matching certificate; never pair an old certificate with an unmatched new key.
- Execute compromise response upon suspected exposure rather than merely “renewing the cert” with the old key.

### 9.2. Key Algorithms

Choices suited to modern TLS include **RSA at policy-compliant bit lengths** and **elliptic-curve keys** such as P-256/P-384, depending on clients/CAs/TLS libraries. Never pick solely for speed or size; weigh **security margin, performance, hardware support, compatibility, and organizational standards**.

For instance, **RSA 3072-bit** or **ECDSA P-256** are common modern choices depending on environment; neither is an unconditional mandate across every compliance regime or TLS setup.

### 9.3. Key Rotation vs. Cert Renewal

**Certificate renewal** may reuse the same public/private key or generate a new key depending on workflow. **Key rotation** replaces the keypair. For high-assurance services, generating a fresh key during renewal and capping key age is often appropriate.

When private key compromise is suspected, **re-signing a new cert over the old key leaves the vulnerability open**.

## 10. CSR: Proves Key Possession, Not Naming Authority

A **Certificate Signing Request (CSR)** holds the public key, proposed identity fields, and a signature created with the matching private key proving the requester can use it.

A CSR **does not prove the requester owns the hostname**. Anyone can generate a CSR requesting `DNS:payments.corp.example.com`; CA/RA must verify **naming authority** before issuance.

### 10.1. Lab CSR Creation Example

This example uses documentation domains **never deployed to out-of-scope assets**. Commands run in Linux shell with OpenSSL; the private key stays local and is never sent to the CA.

```bash
# In authorized lab; restrict private key readability upon creation.
umask 077

# Generate illustrative RSA key.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out portal.key

# Create CSR from existing key requesting DNS SANs.
openssl req -new \
  -key portal.key \
  -subj "/CN=portal.corp.example.com" \
  -addext "subjectAltName=DNS:portal.corp.example.com,DNS:portal.internal.example.com" \
  -out portal.csr
```

**Limitations:**

- Depending on OpenSSL version, `-addext` may be unsupported; use a CSR config file per tool docs if needed.
- Generating keys via CLI **does not replace** production HSM/KMS or non-exportable key requirements.
- If **IP SANs** are needed, the CA must allow IP types and verify address ownership—never infer IP rights from DNS ownership.
- Never copy caller-supplied CSR SANs into certs **without RA verification**.
- Never send `portal.key` to the CA or attach it to tickets.

### 10.2. CSR and Certificate Are Distinct Artifacts

After policy review, the CA issues a **signed leaf certificate**, which may contain narrower or different SAN/EKU/validity than the CSR requested. Operators must inspect the **issued certificate**, not just the initial CSR.

```bash
# Inspect public fields in the CSR
openssl req -in portal.csr -noout -text

# After CA returns the certificate (illustrative filenames)
openssl x509 -in portal.crt -noout -text

# Check validity dates
openssl x509 -in portal.crt -noout -dates

# View SHA-256 certificate fingerprint
openssl x509 -in portal.crt -noout -fingerprint -sha256
```

Fingerprints support **exact certificate comparison**, not proving authorized issuance without verifying source and chain.

## 11. Internal Server Certificate Issuance Workflow

```mermaid
sequenceDiagram
    participant OWNER as Service owner
    participant RA as RA / Enrollment policy
    participant CA as Issuing CA
    participant HOST as Internal server
    participant CLIENT as Client / Trust store
    OWNER->>RA: Request hostname, purpose, environment, CSR
    RA->>RA: Verify ownership, SAN, policy, and permissions
    RA->>CA: Authorize scoped issuance
    CA-->>OWNER: Leaf certificate + chain, metadata
    OWNER->>HOST: Deploy leaf/chain with matching private key
    CLIENT->>HOST: TLS ClientHello + hostname
    HOST-->>CLIENT: Server certificate chain
    CLIENT->>CLIENT: Path + time + SAN + EKU + trust checks
    CLIENT->>HOST: Proceed if validation succeeds
```

A standard lifecycle:

1. **Inventory:** service name, owner, environment, entrypoint, client population, criticality.
2. **Profile:** define SAN, EKU, KU, algorithm, validity, issuer CA, required client trust.
3. **Key generation:** generate and guard private key in proper location/role.
4. **Request:** build CSR or invoke protected issuance API.
5. **Authorization:** RA/CA confirms requester is **authorized for the exact names and purpose**.
6. **Issue:** CA signs leaf per policy, recording serial and audit evidence.
7. **Deploy:** install key, leaf, and chain on the exact listener/virtual host.
8. **Verify:** validate TLS from real consumers, testing hostname, chain, and app health.
9. **Monitor/renew:** track expiration, automate renewal, maintain inventory, and verify post-rollout.
10. **Revoke/decommission:** revoke or distrust when needed, wipe keys from retired services, update inventory.

**Important:** issuance is **identity authorization**, not rubber-stamping every syntactically valid CSR.

## 12. Automated Issuance and Renewal via Internal ACME

**Automated Certificate Management Environment (ACME, RFC 8555)** automates requesting, proving identifier control per CA-supported mechanisms, issuing, and renewing certificates.

For an **internal CA**, teams can deploy a **private ACME endpoint** with custom policies for internal assets, automating certs across VMs, ingresses, or reverse proxies without manual CSR tickets every cycle.

### 12.1. ACME Does Not Imply Public Internet

A private ACME server can sit inside an internal network; conversely, private services can obtain certificates from a public ACME CA via **DNS validation** if hostnames qualify and the enterprise controls the real domain.

Common validation methods:

| ACME Challenge | Mechanism | Internal Server Notes |
|---|---|---|
| **HTTP-01** | CA checks token on HTTP path for requested name | Unsuitable if CA cannot reach private endpoint; never expose sensitive assets to the Internet just for HTTP-01 |
| **DNS-01** | CA checks TXT record for challenge name in DNS per rules | Fits many private services under owned domains; guard DNS API credentials |
| **TLS-ALPN-01** | Validates over TLS using ALPN/challenge cert per standard | Depends on CA reachability and listener/proxy cooperation |

Challenges follow strict specification rules; simply creating an arbitrary TXT record will not make a compliant CA sign. **CA policy, account authorization, domain control, reachability, and challenge lifecycle** must all align.

### 12.2. Securing Automated Issuance Privileges

Automation risks go beyond server TLS keys to **ACME account keys, DNS API tokens, CA enrollment tokens, and issuance permissions**.

Best practices:

- Bind automation identities to specific services/projects.
- Restrict requestable names; prevent dev pipelines from requesting Production names.
- Scope DNS challenge permissions **as narrowly as possible**.
- Audit issue/renew/revoke by requester, hostname, CA, serial, and timestamp.
- Apply sensible rate limits or quotas without breaking legitimate mass renewals.
- Design HA, secret protection, credential rotation, and anomalous-issuance alerts.

**Good automation prevents expirations, yet over-privileged automation turns PKI into a mass-impersonation vector.**

## 13. EST, SCEP, AD CS, and Choosing the Right Enrollment Protocol

Beyond ACME, enterprises may use:

| Mechanism/System | Typical Applications | Notes |
|---|---|---|
| **EST** (*Enrollment over Secure Transport*, RFC 7030) | Cert enrollment/renewal in device/network management | Design TLS trust, bootstrap, and requester authorization carefully |
| **SCEP** (RFC 8894) | Enrollment for network gear/MDM and legacy systems | Audit profile, policy, challenge/RA, and product limits |
| **Microsoft AD CS** | CAs/templates in Active Directory environments | Template ACLs, enrollment agents, NTAuth/trust, auditing, and CA hardening are critical |
| **Private ACME CA** | Web servers, reverse proxies, automated renewal | Control domain validation, tokens, and allowed names |
| **Cloud private CA services** | Issuance APIs integrated with cloud IAM | Evaluate trust boundaries, costs, logs, CA key custody |
| **`cert-manager`/Kubernetes issuers** | Automated ingress/workload certs in clusters | Control permissions on Certificate/Issuer/Secret, RBAC, SAN policy, CA ownership |
| **Service mesh / SPIFFE-SPIRE** | Short-lived workload identities and mTLS | Service identities may use URI SANs; needs trust domains and workload attestation |

No protocol delivers “secure PKI” if **issuance authorization is flawed**. In AD CS, overly permissive templates/enrollment ACLs allow privilege escalation; in Kubernetes, editing Issuers or Secrets impacts many workloads.

### 13.1. Evaluating Legacy Network Gear

Some switches, firewalls, IP cameras, storage arrays, or printers support only manual PKCS#12/PEM imports or legacy enrollment protocols. Prior to deployment:

- Check supported **RSA/ECDSA, TLS versions, SANs, EKUs, and fullchains**.
- Can certificates reload **without rebooting** or dropping traffic?
- Do trust stores and key storage offer adequate protection/backups?
- Are firmware updates and migration paths off deprecated crypto available?
- Can management planes be segmented and scoped certs issued during hardware replacement?

Never degrade the entire enterprise PKI baseline solely to keep one unpatched legacy device running.

## 14. Deploying Server Certificates at Reverse Proxies and Load Balancers

Many internal apps do not terminate TLS in the app process itself. A **reverse proxy/ingress gateway/load balancer** terminates client TLS, checks client certs if mTLS is active, and opens a fresh TLS leg to backends.

```mermaid
flowchart LR
  U["Employee browser / managed device"]
  LB["Internal reverse proxy / TLS termination"]
  API["Private API service"]
  DB["Database"]
  CA["Internal CA / trust distribution"]
  U -->|"TLS: portal.corp.example.com"| LB
  LB -->|"TLS/mTLS: api.service.corp.example.com"| API
  API -->|"TLS/mTLS: db.service.corp.example.com"| DB
  CA -. "Certificates + trust policies" .-> U
  CA -. "Certificates + trust policies" .-> LB
  CA -. "Certificates + trust policies" .-> API
```

**Each TLS arrow is an independent connection** with its own:

- Target name or service identity to verify.
- Server leaf/key/chain on **that hop's server**.
- Client trust anchor and validator on **that hop's client**.
- TLS version/ciphers/ALPN per compatibility.
- Logging, session policies, and backend app logic.

### 14.1. Do Not Confuse Edge and Origin Certificates

A browser receiving a valid certificate for `portal.corp.example.com` from the load balancer **does not prove** the load balancer → API hop is encrypted or verified origin hostnames.

To secure the origin hop:

1. Enable TLS/mTLS to the origin per threat model.
2. Configure exact **hostname/SNI/service identity** and validate the origin certificate.
3. Restrict firewall/security groups so the origin accepts traffic only from authorized proxies.
4. Inspect WAF/proxy logs and per-hop TLS errors.
5. Avoid deploying edge private keys onto every backend unnecessarily.

### 14.2. Certificate for IP or for VIP?

A load balancer has a virtual IP (VIP), yet users access it by **FQDN**. The certificate should match **the service name clients connect to**, not necessarily each IP/VIP. Where APIs/clients genuinely connect by IP literal, include IP SANs per policy; avoid making dynamic IPs the primary service identity.

## 15. Server-to-Server mTLS vs. One-Way Server TLS

**Mutual TLS (mTLS)** authenticates both peers using certificates when configured accordingly. In ordinary server-authenticated TLS, the client verifies the server; in mTLS, the server also requests and validates the **client certificate**.

### 15.1. Two Authentication Directions

```text
Service A (client)                    Service B (server)
     |                                      |
     |-- TLS handshake -------------------->|
     |<-- B's Certificate ------------------|
     |    A verifies B's identity           |
     |---- A's Certificate (if mTLS) ------>|
     |    B verifies A's identity           |
     |<========= TLS application data =====>|
```

TLS 1.3 and 1.2 differ in exact message ordering; this diagram highlights **identity evidence and verification direction**, not a full protocol trace.

Internally:

- **Server certs** typically need `serverAuth` EKU.
- **Client certs** typically need `clientAuth` EKU.
- Servers must verify **permitted client identities**, not just “signed by any CA in the trust store.”
- Apps must still enforce **role, operation, and data authorization**.

### 15.2. Trust Domains and Workload Identity

Systems can use URI identities, such as SPIFFE IDs:

```text
spiffe://corp.example/ns/prod/sa/payments-api
```

SVID/workload certificates must be issued only upon **workload attestation**, namespace/service-account policy, and trust-domain validation. A SPIFFE ID in a URI SAN **is not treated as a DNS hostname by browsers**, and must never be issued merely because a requester typed that URI into a CSR.

### 15.3. Trust Scope of Client CAs

If an mTLS server trusts a root CA allowed to issue **many client certificates** across unrelated apps, the server must verify **exact subject/URI/SAN/issuer and authorization mappings**. `VerifyPeerCertificate == true` alone never proves a caller may invoke a payments endpoint.

### 15.4. Non-Human Identities Also Have Lifecycles

Service accounts, mTLS certificates, and workload IDs require **short-lived identities/automated renewal**, least-privilege permissions, suspension, revocation/redeploy, and auditing. Using mTLS never removes the need to govern app secrets or DB privileges.

## 16. Certificates, TLS Version, ALPN, and Client Compatibility

Certificates participate in TLS handshakes yet **do not dictate the HTTP version**. ALPN negotiates `http/1.1`, `h2`, or `h3` per transport and peer support, whereas certificates perform **endpoint authentication**.

| Parameter | Impact | How It Can Fail |
|---|---|---|
| Server certificate + SAN | Verifies hostname | Cert mismatches hostname |
| Certificate chain | Connects to trusted CA | Missing intermediate or client lacks root |
| TLS version | Handshake/crypto capabilities | No overlapping version between peers |
| Key/cipher/signature algorithms | Crypto compatibility | Legacy devices reject modern choices |
| **ALPN** | Picks HTTP/1.1, HTTP/2, or HTTP/3 | Peers fail to agree on protocol |
| SNI | Picks right virtual host/cert | Client omits or sends wrong name |
| Client certificate (mTLS) | Authenticates client peer | Missing, wrong chain, or unsuitable EKU |
| Revocation/validity | Cert acceptable at check time? | Expired, revoked, or status unreachable per policy |

**HTTP/3** uses QUIC/TLS 1.3; certificate validation remains just as mandatory as over TCP HTTPS. Never assume an unexpired certificate means HTTP/3 listeners and UDP/443 are configured properly.

A TLS 1.3-compatible certificate **does not guarantee** TLS 1.3 is enforced if legacy versions remain enabled on the listener; verify TLS versions via live handshake tests.

## 17. Validity and Zero-Downtime Renewal Planning

Certificates have `NotBefore` and `NotAfter`. With proper client time checks, certificates outside their validity window fail. In an internal fleet of thousands of endpoints, expired certs can halt:

- Employee dashboards/websites.
- Microservice gRPC traffic.
- VPN/TLS portals and network-device APIs.
- Authentication servers used for EAP/TLS or protected AAA links.
- CI/CD, observability, or secret services.

### 17.1. How Often to Renew?

No single leaf lifetime fits every environment. **30/60/90 days** are common **short-lived certificate** examples with automation; other systems have governance, app, or CA constraints.

What matters more than the exact number:

- Automation acts **well ahead of expiry**, with retries/backoff and alerts.
- Renewal rotates keys per policy.
- Hosts/ingresses actually **reload the new certificate** rather than leaving it idle on disk.
- Both server fleets and client trust stores support the new chain.
- **HA-aware certificate refreshes** prevent downtime.

### 17.2. Rolling Renewal

Example three-node reverse proxy cluster:

1. CA issues new certificate and returns the proper chain.
2. Authorized deployment pipeline verifies certificate/key match.
3. Deploy to one canary node.
4. Measure TLS success, hostname checks, HTTP health, and client metrics.
5. Roll out to remaining nodes per policy.
6. Confirm all nodes **serve the new certificate**, not just updated files on disk.
7. Retire/remove old secrets per workflow and check expiry monitoring.

**Updating a file on disk does not mean the running process reloaded it.** Some web servers need explicit reloads; some proxies/meshes reload dynamically. Behavior depends on product and configuration.

## 18. Revocation: CRL, OCSP, and Short-Lived Certificates

**Revocation** invalidates a certificate **before `NotAfter`**: suspected private-key leak, decommissioned host, service owner change, or unauthorized CA issuance.

Primary mechanisms:

- **Certificate Revocation List (CRL):** CA-published list of revoked serials with update/expiry timestamps.
- **Online Certificate Status Protocol (OCSP):** clients/apps query status depending on configuration and support.
- **OCSP stapling:** server supplies signed OCSP data in TLS where supported; validator enforces freshness/validity.
- **Short-lived certificates:** cap potential misuse window by expiring quickly; requires solid automation and enforcement.
- **Trust removal / emergency blocks:** drop CA/identity or block at gateways/clients when standard revocation lags.

### 18.1. Never Assume Every Client Checks Revocation

CRL/OCSP handling varies across **Windows, Java, Linux TLS libraries, browsers, IoT devices, and service meshes**. Some clients **soft-fail** when status endpoints are unreachable; others enforce stricter rules.

Therefore, marking a cert “revoked” at the CA **does not ensure all clients stop accepting it immediately**. Verify:

1. Does the validator actually enable revocation checking?
2. Can clients reach CRL/OCSP endpoints, even during VPN/PKI incidents?
3. Do fail-open/fail-closed rules and caching match risk appetite?
4. Can **active sessions be terminated** or hosts isolated upon key compromise?
5. Must trust stores or application allowlists be updated?

### 18.2. Revocation Does Not Magically Drop Open TLS Sessions

An established TLS session can persist using existing session state per protocol/product rules. On cert/key compromise, execute **connection termination, key rotation, endpoint replacement, path blocking, or app token/credential revocation** as needed—never publish a CRL and assume the incident is over.

## 19. Inspecting Certificates and Chains with OpenSSL

These commands **read and verify** in authorized environments without generating disruptive traffic. `portal.crt`, `internal-root.pem`, `intermediate.pem`, and hostnames are illustrative; replace with managed assets.

### 19.1. Viewing Certificate Contents

```bash
openssl x509 -in portal.crt -noout -subject -issuer -dates

# View SAN, EKU, KU, Basic Constraints, and algorithms
openssl x509 -in portal.crt -noout -text

# SHA-256 fingerprint to match the exact certificate
openssl x509 -in portal.crt -noout -fingerprint -sha256
```

**Never print private keys**, password-protected P12 files, or secrets into issue logs. Public certs are inspectable per policy, yet internal hostnames can still reveal architecture metadata.

### 19.2. Verifying a Chain from Files

```bash
# Using root/intermediate files retrieved from a verified trusted source:
openssl verify \
  -CAfile internal-root.pem \
  -untrusted intermediate.pem \
  -purpose sslserver \
  -verify_hostname portal.corp.example.com \
  portal.crt
```

A pass is meaningful solely relative to **the flags and trust files supplied**. Never grab a CA file sent by a suspect endpoint and treat it as a trusted anchor. Syntax/checks and revocation options vary by OpenSSL version; verify against your application's actual runtime.

### 19.3. Testing TLS Against a Running Server

```bash
openssl s_client \
  -connect portal.corp.example.com:443 \
  -servername portal.corp.example.com \
  -verify_hostname portal.corp.example.com \
  -verify_return_error \
  -CAfile internal-root.pem \
  -showcerts
```

Flags explained:

- `-connect` specifies network target.
- `-servername` sends **SNI** for the virtual host.
- `-verify_hostname` enforces hostname matching.
- `-verify_return_error` causes verification failures to fail cleanly rather than merely printing warnings.
- `-CAfile` specifies the test trust anchor.
- `-showcerts` prints the server-sent certificate chain.

This command does not validate application authorization, performance, revocation across all client types, or mTLS without client cert options.

### 19.4. Testing with `curl`

```bash
# Never use -k or --insecure to hide errors.
curl --cacert internal-root.pem \
  -v https://portal.corp.example.com/health
```

`--cacert` verifies against an approved trust root, while `-v` logs request metadata. Avoid passing real bearer tokens or cookies when capturing shareable transcripts.

**Never use `curl -k` or `verify=False` as a production fix.** They disable critical certificate checks and expose endpoints to impersonation.

## 20. Common Issues and Classification

| Symptom | Possible Cause | Diagnostic Direction |
|---|---|---|
| **Unknown CA / untrusted issuer** | Client lacks trust anchor or CA disallowed | Check **actual runtime's** truststore, chain, and policy |
| **Unable to get local issuer** | Missing intermediate or broken path | `-showcerts`, issuer/AKI/SKI, server-sent chain |
| **Hostname mismatch** | SAN lacks client-requested hostname | Check URL, SNI, DNS/IP SAN, virtual host |
| **Expired certificate** | `NotAfter` passed; process still serves old cert | Check UTC time, served cert, renewal/reload logs |
| **Not yet valid** | `NotBefore` in future or client/server clock skew | Check NTP/time sync and issuance time |
| **Wrong EKU / key usage** | Cert issued for incompatible purpose | Check EKU/KU, CA profile, TLS role |
| **Key/certificate mismatch** | Deployed key and leaf are not a pair | Compare public keys with authorized tools |
| **TLS alert handshake failure** | Multiple possibilities: cert, version, cipher, client auth, policy | Handshake logs, client/server compatibility |
| **mTLS client rejected** | Missing client cert, untrusted CA, wrong identity, or revoked | Server verify logs, client chain, authz mapping |
| **Revocation check unavailable** | CRL/OCSP endpoint unreachable or stale cache | Network path, validator policy, logs |
| **Some nodes fail while others succeed** | Partial cert/chain rollout | Check each pod/node/PoP and LB logs |
| **Java fails while browsers work** | JVM truststore differs from OS, algorithm limits | Inspect exact JVM/image/truststore and TLS debug logs |
| **Kubernetes Pod fails after redeploy** | Broken Secret/cert mount, trust bundle, or reload | Check namespace, service account, cert controller, app |

### 20.1. Troubleshooting Sequence

1. Identify **client, URL/hostname, timestamp, network zone, and actual TLS endpoint**.
2. Confirm DNS/SNI and routing reach the intended listener.
3. Inspect the leaf **actively served by the server**, not just files on disk.
4. Verify SAN, issuer, intermediate chain, validity, and EKU.
5. Confirm the client holds the trust anchor from an **approved distribution channel**.
6. For mTLS, check **client certificate validation** and authorization too.
7. Check reachability to CRL/OCSP or status services per policy.
8. Diff working vs. failing nodes/clients; never disable TLS verification as a “quick fix.”

A `certificate verify failed` error may be an **operational bug** or a **signal of traffic steered to an untrusted endpoint**. Never dismiss warnings as “annoying self-signed cert noise.”

## 21. Root/Intermediate Rotation and Trust Anchor Changes

Root CAs require replacement on upcoming expiration, algorithm upgrades, governance shifts, CA compromise, or M&A/splits. This carries a **far larger blast radius than leaf renewal**.

### 21.1. Two-Phase Trust Migration Model

```mermaid
flowchart LR
  OLD["Old root CA"] --> OI["Old intermediate"]
  NEW["New root CA"] --> NI["New intermediate"]
  OI --> OLDLEAF["Old leaf certificates"]
  NI --> NEWLEAF["New leaf certificates"]
  CLIENT["Managed clients / workloads"] -. "Transition: trust old + new per policy" .-> OLD
  CLIENT -. "Transition: trust old + new per policy" .-> NEW
```

A prudent sequence:

1. Inventory all consumers: browsers, servers, JVMs, containers, network gear, IoT, partners, offline systems.
2. Generate and verify the **new root/intermediate**; secure private keys and audit policies.
3. Push the **new root trust anchor first** to consumers without removing the old root prematurely.
4. Test path validation from representative runtimes.
5. Begin issuing leaves under the new issuer and roll out across systems.
6. Track clients still relying on old intermediates/roots and unexpired certs.
7. Retire old trust only after validating dependencies, transition window, and risks; investigate failures.

**Never assume two roots are trusted identically just because they share a Subject CN.** Trust binds to certificates/keys and validator policies, not CA name strings.

### 21.2. When a Root or Issuing CA Key Leaks

CA key compromise requires emergency action: halt issuance, isolate infrastructure, publish/revoke appropriately, push replacement trust, and **re-evaluate all impacted certificates**. Legacy/offline clients difficult to patch need dedicated contingency plans.

**A compromised issuing CA** is fundamentally unlike **a compromised leaf key**: far more identities can be impersonated.

## 22. Monitoring, Inventory, and Alert Conditions

Internal PKI must not rely on manual calendar reminders. Inventory should track **issued certificates, actively served certificates, and key/service ownership**.

| Data | What It Enables | Authoritative Source |
|---|---|---|
| Hostname/SAN | Identifies names the leaf may represent | CA issuance + server deployment |
| Issuer/serial/fingerprint | Uniquely identifies specific certificates | CA database, authorized endpoint scans |
| `NotBefore`/`NotAfter` | Monitors validity window | Actual certificate |
| EKU/KU/algorithms | Enforces profile and compliance | CA policy + certificate |
| Key protection mode | HSM/TPM/secret store or protected file key | Key management system (never pull keys into SIEM) |
| Service/owner/team | Identifies who handles renewals and incidents | CMDB, IaC, service catalog |
| Environment/namespace | Separates dev/test/prod and trust boundaries | Inventory and control plane |
| Deployment location | Tracks nodes/pods/ingresses holding certs | Gateways/controllers/agents |
| Issuance automation | Tracks renewal jobs, challenges, CA health | ACME/EST controller logs |
| Trust bundle version | Catches clients lacking updated roots | MDM/config management, runtime logs |
| Revocation status | Responds to leaked certs/keys | CA/CRL/OCSP per policy |
| Last observed TLS check | Confirms what listeners actually serve | Synthetic monitors |

### 22.1. Recommended Alerts

- Production certificate nearing expiration with **no confirmed successful renewal**.
- Certificate renewed at CA yet endpoint still serves the **old leaf**.
- CA issues SAN/EKU outside allowlist/owner or from an anomalous requester.
- Intermediate/root nearing expiration or signing service breaching HA/SLO.
- Trust errors clustered by region, client runtime, or app version.
- Private key accessed/exported outside expected paths per supported audit logs.
- Service presenting a certificate **issued by an unapproved CA**.
- Revoked certificate still served by endpoints or accepted by clients along tested paths.
- Anomalous DNS/routing/SNI causing clients to receive mismatched certs.
- Trust bundle drift across containers/clients post-rollout.

### 22.2. Operational KPIs

- **Certificate inventory coverage:** percentage of endpoints mapped to leaf, owner, and expiry.
- **Automated renewal success rate:** renewals both issued and deployed cleanly, not just signed by CA.
- **Expiration risk:** count of certs below approved warning thresholds, segmented by criticality.
- **TLS handshake/verification failures:** errors broken down by cause, client, runtime, and leg.
- **Trust store adoption:** percentage of clients carrying required root/intermediate bundles.
- **Unauthorized issuance findings:** out-of-policy issuances or misused automation credentials.
- **Key rotation coverage:** progress on certs subject to key-rotation requirements.
- **Revocation response latency:** time from revocation decision to enforcement points rejecting per SLA.
- **Service SLO after renewal:** confirmation certificate swaps cause no functional regressions.

**Count of CA-issued certificates ≠ count of successfully updated listeners.** Measure outcomes from actual consumers.

## 23. Threat Modeling Internal Certificates with STRIDE

### 23.1. Assets and Trust Boundaries

Assets include **root/intermediate private keys, CA control planes, enrollment tokens, DNS namespaces, server private keys, client trust stores, secret distribution networks, workload identities, and data inside TLS**.

Key trust boundaries:

1. Users/services → DNS and network infrastructure.
2. Clients → TLS endpoint/hostname validation.
3. Service owners/automation → RA/issuing CA.
4. CA → secret manager/host processes.
5. TLS termination → backend TLS/mTLS and application.
6. Endpoint management → client trust distribution.

### 23.2. STRIDE Matrix

| STRIDE | Scenario | Conditions Enabling Risk | Controls |
|---|---|---|---|
| **Spoofing** | Rogue endpoint presents untrusted certificate | Client skips hostname/chain validation | Proper verifiers, managed trust, SNI/SAN checks |
| **Spoofing** | Server impersonated via unauthorized cert | CA/RA grants arbitrary SANs to requesters | Issuer policies, RBAC, audit, namespace constraints |
| **Tampering** | Unauthorized root injected into trust store | Endpoint/IaC/MDM tampered with | Signed/approved configs, least privilege, drift monitoring |
| **Tampering** | Leaf/key swapped at ingress | Over-broad deploy/secret access | Secret managers, RBAC, immutable pipelines, code review |
| **Repudiation** | Untraceable who issued/deployed certificate | Logs omit principal, serial, change ID | Issuance + deployment audits |
| **Information Disclosure** | TLS disabled or origin plaintext | Wrong termination boundary, weak ciphers/policy | TLS across all necessary hops, mTLS validation |
| **Denial of Service** | Cert/intermediate/root expires | Missing renewal/trust rotation | Automation, HA, synthetic checks, runbooks |
| **Elevation of Privilege** | Ordinary service client cert accepted as admin | Checking CA signature only without identity/role | mTLS identity mapping + per-action AuthZ |

### 23.3. Residual Risks

Even when every TLS certificate is valid:

- A host holding valid keys can still be compromised by malware.
- Applications can still harbor authorization bugs, SQL injection, or leaked tokens.
- Authorized admins making mistakes can still break services.
- Networks remain exposed to DDoS, DNS outages, or Wi-Fi interference.
- CAs with faulty policies can still issue unauthorized certs carrying valid cryptographic signatures.

Certificates provide **endpoint authentication**, not a comprehensive guarantee of system security.

## 24. Incident Response When Certificates or Private Keys Leak

### Phase A — Confirm and Scope

1. Identify **which key/cert**, servers, SANs, issuer/serial, and suspected exposure window.
2. Gather evidence in secret managers, Git history, CI/CD logs, filesystem ACLs, and audits (without copying keys further).
3. Determine whether the private key itself was accessed or only the public certificate was visible.
4. Identify services sharing the key/wildcard cert, trust domains, and related sessions.
5. Check for indicators of DNS/routing hijacks, spoofed endpoints, or anomalous app access.

### Phase B — Containment and Rotation

- Revoke key-read permissions; isolate suspected compromised hosts/pipelines/users.
- **Generate a new keypair** and obtain a new certificate with proper SAN/EKU.
- Deploy safely to minimize downtime, verifying both frontend and backend.
- **Revoke the old certificate** per CA policy and verify client validator enforcement.
- If risk hits a **CA private key**, initiate broader CA compromise/root migration workflows beyond leaf rotation.
- Check exposed tokens, credentials, app sessions, and resources per evidence; never assume rotating the TLS key alone suffices.

### Phase C — Recovery and Post-Mortem

- Run synthetic TLS checks across clients/runtimes, hostnames, and network zones.
- Match new served cert fingerprints/serials against live servers.
- Verify revocation enforcement meets SLA.
- Check mTLS clients/servers, trust bundles, and legacy devices.
- Review CI/CD permissions, secret-leak prevention, logs, and approvals.
- Document timeline, root cause, owners, and regression tests.

### 24.1. Never Fix by Disabling Verification

When users fail to reach a server due to revoked or expired certs, setting `verify=False` or `insecureSkipVerify` is a **dangerous shortcut**: clients accept impersonated endpoints under many conditions. Prioritize **restoring valid certificates/chains/trust** or approved emergency controls—never leave TLS verification disabled permanently.

## 25. Applied Scenario: HR Portal, gRPC API, and Kubernetes

### 25.1. Hypothetical Context

An enterprise runs:

- `hr.corp.example.com`: accessed by employees via browsers over VPN or managed Wi-Fi.
- `api.svc.corp.example.com`: private VPC gRPC service called by backends.
- `payroll-db.svc.corp.example.com`: dedicated backend database.
- A Kubernetes cluster with `cert-manager`/ingress controller and service mesh.
- Windows laptops and containerized Java services.
- An internal issuing CA whose root is deployed across managed endpoints and runtimes.

### 25.2. Per-Hop Certificate Design

| Hop | TLS Server Name/Identity | Issuer/Trust | Characteristics |
|---|---|---|---|
| Browser → HR ingress | `hr.corp.example.com` DNS SAN | Suitable public CA or trust-distributed private CA | HTTPS, browser hostname validation, app SSO |
| HR backend → API | `api.svc.corp.example.com` DNS SAN or client-supported workload URI | Internal workload/server issuer per policy | TLS/mTLS, client authorization checked |
| API → DB | `payroll-db.svc.corp.example.com` per driver/service | Internal CA properly trusted in app runtime | TLS/mTLS if designed, dedicated DB user/role |
| Kubernetes ingress controller | Cert for real client-facing name | CA suited to client population | Renew/reload secrets across all nodes |
| Java service client | Trust root/bundle of called services | JVM or app truststore | Does not use OS trust store automatically |

**Failure Scenario A:** browser HR portal works while Java client throws `PKIX path building failed`. Likely causes: Java container lacks the internal root CA, or the server omits an intermediate. Fix by **inspecting the JVM truststore and chain**, never by adding `trustAllCertificates`.

**Failure Scenario B:** ingress renewed yet one Pod still serves the old cert. Inspect **secret mount/reload mechanics, controller caches, workload rollouts**, and probe actual listeners.

**Failure Scenario C:** gRPC API enforces mTLS and rejects a caller service. Inspect **client certificate EKU/client identity**, server trust bundle, and authorization mapping. A certificate signed by the right CA carrying a different URI identity may legitimately be denied.

### 25.3. Verification Plan

1. Verify DNS/SNI matches endpoints and SANs.
2. Verify leaf → intermediate → root from browser, Java, and workload runtimes.
3. Verify live served certificates across all ingress nodes.
4. Check `serverAuth` and `clientAuth` in matching TLS/mTLS directions.
5. Verify wrong hostnames and wrong CAs are rejected.
6. Confirm API still enforces authorization even when mTLS passes.
7. Drill near-expiry and canary renewals in a lab.
8. Confirm workload key/identity revocation takes effect per policy.

## 26. Testing and Acceptance Matrix

| Test Case | Expectation | Evidence |
|---|---|---|
| Client has right root, valid server cert | TLS connection succeeds | Runtime TLS logs, cert path |
| Client distrusts CA | Connection rejected | Unknown CA/untrusted root error |
| Client connects to hostname outside SAN | Rejected | Hostname verification logs |
| Server omits intermediate | Client path check fails or depends on cache/trust | `s_client -showcerts` and client validation |
| Cert expired or not yet valid | Client rejects per policy | `NotBefore`/`NotAfter` and clocks |
| Cert lacks required EKU/KU | Rejected when validator/policy enforces | `x509 -text` and logs |
| Private key mismatches leaf | Listener fails startup or deploy rejected | Deployment validation logs |
| Different SNI virtual host requested | Different cert returned; hostname check holds | Per-hostname TLS handshakes |
| Successful renewal | All server nodes serve new cert; app meets SLO | CA issuance + listener fingerprints |
| Trust migration old+new | Target consumers accept new chain per policy | Pilot client/runtime matrix |
| Revoked cert | Client/enforcer handles per verified policy | CA status + revocation tests |
| Valid mTLS caller identity | Connects and accesses authorized resources | TLS verify + app auth logs |
| mTLS caller signed by CA yet wrong role | Rejected by app/policy | Identity mapping + AuthZ deny |
| Service decommissioned | DNS/ingress/secret/cert cleaned up; stops serving old name | Asset/CA/deployment inventory |
| CA/ACME request outside allowed SAN | Rejected before signing | RA/CA policy decision and audit |
| Legacy client lacks algorithm support | Fault isolated without enabling weak TLS globally | Compatibility test and risk acceptance |

**Acceptance criteria must observe live connections.** Pretty CSRs, CA “issued” flags, or PEM files on disk do not prove servers serve TLS cleanly.

## 27. Common Misconceptions

1. **“Servers in the LAN don't need certificates.”** Internal networks still face spoofing, misconfigs, and lateral movement.
2. **“HTTPS is encryption; hostname checks aren't needed.”** Missing identity checks defeat anti-spoofing guarantees.
3. **“If a cert exists, clients should trust it.”** Clients must trust the anchor and verify chain/identity/policy.
4. **“Whatever SAN is in the CSR should be signed by the CA.”** Requesters must prove authority over each requested name.
5. **“Common Name still exists so SAN is optional.”** Modern TLS servers require SAN for DNS/IP identity.
6. **“Certificates hold the private key.”** X.509 leaves hold public keys; private keys must be protected separately.
7. **“Root public certificates must be secret.”** Root certificates can be distributed; the **root private key** is the critical secret.
8. **“Root CA should sign all servers directly for simplicity.”** Issuing intermediates contain risk and separate policy.
9. **“Self-signed certificates are always bad.”** Root trust anchors are typically self-signed; what matters is **authorized trust, verification, and governance**, not the label self-signed.
10. **“Importing leaves into the OS trust store is a good fix.”** Widens trust improperly and breaks renewals.
11. **“Public CAs cannot issue certs for internal services.”** Possible for org-controlled domains via valid challenges even if the service is private.
12. **“Public CAs sign arbitrary `.local` names or private IPs.”** Public CAs enforce strict naming and validation rules.
13. **“No need to check Java truststores since Windows browsers trust the root.”** Java/containers often use separate bundles.
14. **“Wildcard certificates are just as safe as per-host leaves.”** Shared private keys widen blast radius.
15. **“Renewed cert means servers serve the new cert.”** Processes may not have reloaded or stale nodes remain.
16. **“Marking revoked makes every client block immediately.”** Revocation checking and caching vary across validators.
17. **“mTLS passing means the service gets all permissions.”** Exact identity and authorization checks are still mandatory.
18. **“Source IP is workload identity.”** IPs change, traverse NAT, or get reassigned.
19. **“TLS 1.3 automatically means HTTP/3.”** ALPN/QUIC and transport are distinct settings.
20. **“Cert errors just need `-k`/`verify=False`.”** Skipping checks opens server-impersonation risks.
21. **“Long-lived certs prevent all outages.”** Expands key-exposure windows while still needing lifecycle/revocation.
22. **“Having a private CA removes the need for naming controls.”** Issuance policy is a vital security boundary.
23. **“Rotating a root doesn't affect clients.”** Every runtime/truststore may require updates.
24. **“DNSSEC replaces server certificates.”** DNSSEC and TLS endpoint authentication protect different properties.

## 28. Self-Check Questions and Exercises

**Q1.** Why should internal servers inside a private VPC still use TLS server certificates? What do TLS certificates protect—and not protect?

**Q2.** Distinguish private key, public key, CSR, leaf certificate, issuing CA, and root trust anchor. Which must stay secret?

**Q3.** A certificate has `CN=portal.corp.example.com` with no DNS SAN. Why is this unsuitable for modern TLS server identity?

**Q4.** Describe how a client checks **certificate path, validity, EKU, and hostname**. Why is a valid signature alone insufficient?

**Q5.** Compare a private CA vs. a public CA for a server resolved only in internal DNS yet using a hostname under a real registered corporate domain.

**Q6.** A client connects by IP literal while the server cert only has a DNS SAN. What can happen, and what is the better design?

**Q7.** Why does a wildcard private key across 30 servers carry a different blast radius than separate keys per server?

**Q8.** What differs when deploying root trust to Windows browsers, Java containers, and an IoT device?

**Q9.** A CSR claims a SAN for a sensitive asset. What must the Registration Authority check before issuance?

**Q10.** When using ACME DNS-01 for private services, which API tokens and DNS permissions must be protected?

**Q11.** Why does marking a certificate revoked not mean all clients block it immediately?

**Q12.** Browser to ingress uses a public CA; ingress to API uses an internal CA. What must be verified on both TLS hops?

**Q13.** mTLS verifies a client certificate, yet the service lacks the role to invoke a payment API. Should the request proceed?

**Q14.** Post-renewal, the CA issued a new cert yet browsers still see the old cert. Why, and how do you verify each node?

**Q15.** When a root CA nears expiration, why distribute new trust before switching issuers and deleting the old root?

**Exercise A — PKI design:** diagram a **root CA → issuing CA → server certificates** hierarchy for a network with a browser-facing intranet, VPN gateway, gRPC backend, and database. Specify trust anchors, SAN, EKU, CA policies, private-key custody, and owners.

**Exercise B — certificate issuance:** in an authorized lab, generate a private key and CSR with a DNS SAN, submit through an approved test internal CA workflow, and inspect the returned certificate with OpenSSL. Confirm **no private key enters the CSR or ticket**.

**Exercise C — TLS validation matrix:** test valid/wrong names, trusted/untrusted CAs, missing intermediates, expired certs, wrong SNI, and mTLS clients lacking `clientAuth`. Record expected outcomes, logs, and proper fixes without using `verify=False`.

**Exercise D — rollover:** plan rotating an issuing CA or root CA across 500 servers and diverse Java/container clients, covering trust rollout, canary, migration windows, ownership, monitoring, rollback, and offline devices.

**Exercise E — threat modeling:** apply STRIDE to a private ACME CA + Kubernetes ingress + secret manager setup. Assess unauthorized SAN requests, leaked ACME tokens, root compromise, cert expiry, rogue operator root installs, and post-mTLS authorization bugs.

## 29. Summary

**Internal server certificates** anchor endpoint authentication and channel protection even inside private networks, VPNs, VPCs, and Kubernetes. A sound PKI separates **root trust anchors, issuing CAs, server leaves, private keys, and client trust stores**. A certificate is trusted only when clients check **chain, SAN identity, validity, intended usage, and TLS/policy constraints**; never skip these checks just to make connections pass.

Enterprises must pick **private vs. public CAs** to match namespaces and client fleets, enforce **issuance authorization**, guard keys via IAM/secret managers/HSMs where warranted, automate issuance/renewal via **ACME, EST, or PKI platforms**, verify **TLS termination at every hop**, sync trust stores, and prepare **revocation/rotation/CA migrations**. With mTLS, **certificates prove identity per configured validation rules**; final access decisions still belong to application/network authorization.

PKI never stands alone: pair it with **DNS security, firewalls/segmentation, VPNs, NAC, TLS/mTLS, IDS/IPS, endpoint defense, and monitoring** to catch spoofing, bound key-exposure impact, and sustain **availability** across rotations. Well-run operations measure **which cert each listener actively serves, whether real clients accept it, and whether app SLOs hold**—never stopping at a CA dashboard showing “issued.”

**Further reading:** RFC 5280 (*Internet X.509 Public Key Infrastructure Certificate and CRL Profile*); RFC 9525 (*Service Identity in TLS*); RFC 8446 (*TLS 1.3*); RFC 8555 (*ACME*); RFC 8737 (*ACME TLS-ALPN-01*); RFC 7030 (*EST*); RFC 8894 (*SCEP*); RFC 6960 (*OCSP*); RFC 6125 (predecessor to RFC 9525 on service identity); RFC 7301 (*ALPN*); NIST SP 800-57 (*Key Management*); NIST SP 800-207 (*Zero Trust Architecture*); and official docs for OpenSSL, Microsoft AD CS, `cert-manager`, SPIFFE/SPIRE, and your deployed PKI/TLS stack.
