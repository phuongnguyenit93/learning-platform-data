# Testing TLS and Certificate Endpoints: Verifying Identity, Trust Chains, and Transport Configuration

## 1. Why Can an HTTPS Endpoint Still Be Insecure?

An administrative UI showing a padlock icon does not guarantee network security requirements are met. A certificate may be **expired**, issued for **another hostname**, missing an intermediate CA, using **non-compliant keys/algorithms**, or served from a **misrouted proxy/CDN**. A server might negotiate TLS 1.3 cleanly over IPv4 while serving the wrong certificate over IPv6; the frontend may be hardened while backends or internal management paths accept weak configurations.

In the **Network Security Testing and Verification** chapter of the **SECURITY_NETWORK_SECURITY** module, TLS/certificate testing goes beyond checking expiration dates. It systematically answers:

1. **Right destination?** Did the client actually reach an authorized endpoint/network path with the right DNS/IP, port, and SNI?
2. **Right identity?** Does the server certificate match the expected service name via SAN rules?
3. **Trusted?** Does the certificate chain build to a valid trust anchor for the application, respecting CA constraints and policy?
4. **Currently valid?** Do validity dates, signatures, key usages, and revocation status satisfy policy?
5. **Proper transport channel?** Are TLS version, negotiated cipher, authentication, ALPN, and downgrade protections compliant?
6. **All segments covered?** Do CDNs, load balancers, WAFs, ingresses, service meshes, API gateways, VPNs, or mTLS create distinct TLS segments?
7. **Harmless testing?** Only perform bounded handshakes/requests against owned/authorized assets—never scan the Internet or overload production.

In practice, **TLS secures the transport channel**, while authorization, session management, data classification, and endpoint hardening must still be enforced independently. A valid certificate does not prove the application lacks vulnerabilities or that data is safe once decrypted at endpoints.

### Learning Objectives

After studying this lesson, learners can:

- Distinguish HTTPS, TLS, X.509 certificates, certificate chains, CA/root trust, public/private keys, and TLS session keys.
- Verify **subjectAltName (SAN), DNS name/IP address matching, SNI, and hostname verification**.
- Inspect **NotBefore/NotAfter, key usage, Extended Key Usage (EKU), Basic Constraints, signature algorithms**, path building, and certificate policies.
- Analyze TLS 1.2/1.3 handshakes, certificate authentication, ephemeral key exchange, cipher suites, ALPN, resumption, and mTLS.
- Use **OpenSSL, curl, Java keytool, and Wireshark/tshark** in a controlled manner while understanding tool limitations.
- Evaluate **OCSP/CRL, OCSP stapling, Certificate Transparency (CT), and certificate rotation** without confusing missing data with definitive conclusions.
- Design **positive tests, negative tests, IPv4/IPv6, multi-SNI, backend/mTLS, failover, and expiry monitoring**.
- Record evidence with source, UTC timestamp, certificate fingerprint, chain, and client trust context; write verifiable reports.

> **Safety rule:** names like `api.lab.example.test`, `admin.lab.example.test`, `192.0.2.10`, and `2001:db8::10` are strictly illustrative. Commands below that open live connections **must run only after replacing targets with owned or approved endpoints**, within permitted rates and windows. Never bypass TLS verification via `curl -k`, `--insecure`, or `verify=false` to turn a test into PASS. Never collect private keys, passwords, client tokens, or third-party packet payloads.

## 2. Testing Model: Certificate Validation Is Not an Open TCP Port

A successful `TCP connect` proves only that a listener or middlebox accepted the transport connection. To verify secure HTTPS, the client also needs:

~~~mermaid
flowchart LR
    A["Client and trust store"] --> B["DNS / IP / route"]
    B --> C["TCP or QUIC connect"]
    C --> D["TLS handshake and SNI"]
    D --> E["Certificate chain + hostname + policy"]
    E --> F["Authenticated encrypted channel"]
    F --> G["HTTP request and application authorization"]
    G --> H["Business outcome"]
~~~

| Check | Valid Conclusion | What Remains Unproven |
|---|---|---|
| DNS A/AAAA | Resolver returned addresses for that context | That the IP is a valid endpoint or TLS is right |
| TCP/443 connect | Transport path reaches host/port from test source | Correct TLS handshake or certificate validation |
| TLS handshake | Client/server negotiated protocol/keys for that flow | Hostname and CA trust verified if client checks are off |
| Certificate hostname + chain | Peer cert satisfies trust policy and target name | User app authorization or backend security behind proxy |
| ALPN `h2` / `http/1.1` | Application protocol negotiated on the session | Correct request handling or HTTP/3 support |
| HTTPS request with verification | Client verified peer and got HTTP response | Business logic correctness or lack of app bugs |
| Synthetic business transaction | One workflow succeeded from the chosen vantage | All users/regions/protocols succeed |

**Every conclusion must state “from where, to where, with which client/trust store, and when.”** A Windows browser may trust a corporate root CA installed via policy, while a Java container using a different truststore throws `PKIX path building failed`. There is no single “universal” trust store.

## 3. Components of a TLS Endpoint

### 3.1. How Does TLS Differ from HTTPS?

**TLS** protects the transport channel and authenticates peers when policies and credentials are verified properly. **HTTPS** is normally HTTP over TLS; HTTP/3 runs over QUIC using TLS 1.3 with distinct packet protection. Services can also use TLS for SMTP, LDAP, databases, MQTT, gRPC, or other protocols—not just HTTP.

**Never assume `port=443` guarantees HTTPS**: TCP/443 or UDP/443 may carry another protocol, and HTTPS may run on custom ports. Identify the protocol and **TLS termination point**.

### 3.2. Core Terminology

| Term | Role in Testing |
|---|---|
| **Leaf/end-entity certificate** | Attests the specific server or client identity |
| **Subject Alternative Name (SAN)** | Holds DNS names or IP addresses used to match service identity |
| **Issuer / CA certificate** | CA signing child certificates in the chain; intermediate or root |
| **Trust anchor/root CA** | Trust root managed by client/application; may not be sent in handshake |
| **Public key** | Public key bound to certificate; peer proves control of matching private key |
| **Private key** | Server/client secret for auth/signing; never export into reports |
| **Traffic/session secrets** | Keys protecting TLS records for one session; distinct from cert private key |
| **SNI** | Hostname sent by client to select virtual host/cert; does not replace hostname verification |
| **ALPN** | Extension negotiating application protocol like `h2`, `http/1.1` |
| **mTLS** | Mutual certificate authentication per policy; still requires identity authorization |
| **OCSP/CRL** | Mechanisms checking certificate revocation status within a trust system |
| **CT** | Public Certificate Transparency logs and issuance monitoring/proof policies |

### 3.3. A Certificate Is Not a TLS Session Key

A certificate holds **public key, names, issuer, usages, validity, and extensions**. TLS 1.3 uses ephemeral key agreement and a key schedule to derive traffic secrets, so **the server certificate's private key cannot decrypt previously captured TLS 1.3 PCAPs**. TLS 1.2 ECDHE likewise provides forward secrecy.

This is **intentional protection**, not a bug. Never downgrade servers to legacy static RSA key exchange or weak algorithms just to simplify packet inspection. Where authorized inspection is needed, design **application logs, proxy logs, or session key logging inside controlled labs**.

## 4. TLS 1.2 and TLS 1.3 Handshakes

### 4.1. Simplified TLS 1.3 Flow

~~~mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello + SNI + offered ALPN + key share
    S->>C: ServerHello + selected key share
    Note over C,S: Traffic secrets established
    S-->>C: EncryptedExtensions + Certificate + CertificateVerify + Finished
    C-->>S: Finished (+ client certificate if mTLS required)
    C->>S: Encrypted application data
    S->>C: Encrypted application data
~~~

The server proves control of its private key via **CertificateVerify** in TLS 1.3 certificate-based authentication; the client uses the certificate chain, SANs, usages, and trust policy to confirm it is **the right server**. In TLS 1.2, cipher suites and handshake messages differ; do not expect certificates to appear in plaintext in TLS 1.3 PCAPs.

### 4.2. TLS 1.2, 1.3, and Legacy Versions

- **TLS 1.3:** modern protocol with redesigned key schedule, AEAD suites, and streamlined handshake; requires compatible endpoints/clients/servers.
- **TLS 1.2:** acceptable in certain environments when strongly configured for compatibility; check **actual cipher suites/key exchange** rather than assuming all TLS 1.2 is weak.
- **TLS 1.0/1.1 and SSLv2/SSLv3:** deprecated and should not be enabled on modern Internet-facing configs; legacy exceptions require formal approval, isolation, retirement plans, and compensating controls.

**Do not merely check whether a server advertises TLS 1.3:** verify what **real clients actually negotiate** and whether valid endpoints connect. Middleboxes/proxies can terminate and originate separate TLS sessions toward backends.

### 4.3. Key Exchange, Ciphers, and Certificate Authentication

| Component | Example to Inspect | Note |
|---|---|---|
| TLS version | Negotiated 1.2/1.3 | A single session selects one version |
| Cipher suite | AEAD suites like AES-GCM/ChaCha20-Poly1305 | TLS 1.3 suite names **do not encode key exchange** unlike many TLS 1.2 names |
| Key exchange group | X25519, P-256, or approved groups | Policy must match supported client capabilities |
| Certificate public key | RSA/ECDSA/EdDSA per support and policy | Distinct from TLS record traffic encryption key |
| Signature algorithm | SHA-256/384-based or modern equivalent | Check deprecated/legacy algorithms against baseline |
| ALPN | `h2`, `http/1.1`, other protocol | Negotiates application protocol only; does not replace HTTP checks |

Never ignore **hostname mismatch, untrusted roots, or expired certificates** because of a “strong cipher name.” Conversely, a valid certificate cannot compensate for weak transport settings or broken app authorization.

## 5. X.509 Certificates: Which Fields Matter?

### 5.1. What Describes a Certificate?

~~~text
Version, serial number
Issuer Distinguished Name
Validity: Not Before / Not After
Subject Distinguished Name
SubjectPublicKeyInfo: algorithm, key size/curve
Extensions:
  subjectAltName (DNS / IP)
  basicConstraints
  keyUsage
  extendedKeyUsage
  subjectKeyIdentifier / authorityKeyIdentifier
  authorityInfoAccess (OCSP / CA issuers)
  cRLDistributionPoints
  certificatePolicies / nameConstraints (if applicable)
SignatureAlgorithm and SignatureValue
~~~

A certificate may be a leaf, intermediate CA, or root; **its role governs extension evaluation**. For example, CAs carry `basicConstraints CA:TRUE` and `keyCertSign` per profile; normal server leaves must not carry CA signing authority.

### 5.2. NotBefore and NotAfter

A certificate is temporally valid only within its **validity interval** against the verifier's clock:

\[
t_{\mathrm{NotBefore}} \leq t_{\mathrm{verification}} \leq t_{\mathrm{NotAfter}}
\]

In practice, expiry checks should compute **remaining UTC seconds**, trigger pre-expiry alerts, account for timezone/clock skew, and check **certificate rollout plans**. Replacing a certificate on disk without reloading/restarting the service properly leaves the server presenting the **old certificate**.

### 5.3. Leaf vs. Intermediate vs. Root

Servers normally send **leaf + required intermediate certificates**. Root CAs reside in client trust stores and **need not be sent by the server**. Some clients fetch missing intermediates via AIA or caches while others do not; hence **an incomplete server chain** can break applications even while a desktop browser still loads the page.

### 5.4. Fingerprint, Serial, and Issuer

A certificate's **SHA-256 fingerprint** identifies the **exact bytes of the certificate** presented. It is valuable for comparing endpoints/rollouts and evidence. However:

- Renewed certificates have different fingerprints even if reusing the same key or SAN.
- Subject/issuer names are not guaranteed unique; serial numbers are scoped to the issuer.
- **Never base trust solely on fingerprints** when client validation requires path, constraints, and policy checks.
- Record fingerprint/issuer/serial/NotAfter as report metadata; **never collect server private keys** to “verify.”

## 6. Hostname Verification: SAN, Wildcards, IPs, and IDNs

### 6.1. Why Is a CA-Signed Certificate Alone Insufficient?

A CA may legitimately sign a certificate for `files.example.test`, yet the client intends to reach `api.example.test`. Without **hostname verification**, the client would accept a valid certificate belonging to **another service**. That is a critical vulnerability, especially under misconfigured proxies/DNS or active network interception.

TLS server identity verification compares the **reference identity** (the normalized target hostname) against the **presented identity** in the certificate—typically SAN `dNSName`—following rules like RFC 9525. Never substitute reverse DNS of an IP, `Common Name (CN)`, or observed SNI if SAN verification fails.

### 6.2. SAN Matching Matrix

| Certificate SAN | Client Reference Identity | Expectation |
|---|---|---|
| `DNS:api.example.test` | `api.example.test` | **MATCH** |
| `DNS:files.example.test` | `api.example.test` | **MISMATCH** |
| `DNS:*.example.test` | `api.example.test` | Typically **MATCH** within permitted wildcard scope |
| `DNS:*.example.test` | `a.b.example.test` | **MISMATCH**: wildcard does not span multiple labels |
| `DNS:*.example.test` | `example.test` | **MISMATCH**: does not cover apex |
| `DNS:api.example.test` | `api.other.test` | **MISMATCH** |
| `IP:192.0.2.10` | URL `https://192.0.2.10/` | **MATCH** if IP SAN matches and policy supports it |
| `DNS:192.0.2.10` | Literal IP URL `192.0.2.10` | Does not substitute for `iPAddress` SAN in modern clients |
| `DNS:api.example.test` | Literal IP URL `192.0.2.10` | **MISMATCH** without matching IP SAN |
| `DNS:api.example.test` | `API.EXAMPLE.TEST` | DNS matching is generally case-insensitive after normalization |

`*.example.test` illustrates a wildcard in the **leftmost single label**; implementations/policies may further constrain wildcards. For internationalized domain names, clients and certificates must follow **IDNA/A-label/Punycode** rules rather than naive Unicode byte comparisons. Public suffixes and internationalized labels may face additional CA/browser policies.

### 6.3. IP SANs and IPv6

When connecting via an IP literal, reference identity is the IP, not a DNS name guessed from PTR. X.509 IP SANs use `iPAddress`. Dual-stack services may reach **different addresses, load balancers, or backends** over IPv4 vs. IPv6. Test both stacks using the **same hostname and SNI/validation intent** rather than calling `https://IP` and misdiagnosing a hostname failure.

### 6.4. Do Not Design Around CN Fallback

Modern hostname validation relies on **SAN** as the authoritative identity source. Never issue `CN=api.example.test`-only certificates expecting modern clients to accept them. Legacy runtimes may behave differently; if encountered, record **client/runtime version** and remediate rather than relying on fragile fallbacks.

### 6.5. SNI Is Not Hostname Verification

**SNI** is sent by the client in ClientHello so the server picks the right virtual host/certificate; it does not prove the client validated the cert. Consider:

~~~text
TCP destination:    192.0.2.10:443
SNI supplied:       api.example.test
Certificate SAN:    DNS:wrong.example.test
Expected identity:  api.example.test
Result:             hostname validation FAIL
~~~

Even if a lax tool finishes the TLS handshake, applications enforcing **strict validation** must reject the misnamed certificate. With TLS 1.3 ECH, inner SNI may be encrypted; passive PCAP inspection cannot replace authorized client validation.

## 7. Certificate Chains: Path Building and Trust Anchors

### 7.1. Chain Model

~~~mermaid
flowchart TD
    L["Leaf: api.example.test"] --> I["Intermediate CA"]
    I --> R["Root / trusted anchor in client trust store"]
    L -. "Hostname, validity, EKU, keyUsage" .-> CHECK["Client path and identity validation"]
    I -. "CA:TRUE, path length, policy" .-> CHECK
    R -. "Explicit local trust decision" .-> CHECK
~~~

Chain validation is more than matching `Issuer == Subject` strings. Path validation checks **digital signatures, CA basicConstraints, keyUsage, allowed algorithms, path length, name constraints, critical extensions, and trust anchor** per policy/implementation.

### 7.2. Missing Intermediates

Suppose a server sends the right leaf but **omits an intermediate**. A browser may succeed via cached intermediates or AIA fetching, while an Alpine/Java container or embedded client fails. In that case:

1. Record the leaf **fingerprint/SAN/issuer** from the live connection.
2. Record the exact certificates **sent by the server**, not just locally reconstructed paths.
3. Determine whether the needed intermediate arrived in the handshake or was fetched elsewhere.
4. Test across **multiple client trust stores** per design.
5. Fix the **full-chain bundle at the TLS termination point** via change control; never install arbitrary roots on clients just to hide errors.

### 7.3. Trusted Root CAs Are a Client Decision

For public HTTPS, browsers/OSes rely on public trust programs; for private PKI/mTLS, organizations manage **custom trust anchors** and policies. A private CA certificate may be **completely valid internally** while untrusted by public browsers. Conversely, a public CA trusted by browsers might be absent from an outdated Java truststore.

**Never install an unfamiliar self-signed root into a global trust store** just to make tests “PASS”; doing so expands impersonation risk across hosts. In labs, supply an explicit CA bundle scoped to **the single test run** or approved app.

### 7.4. Cross-Signing and Alternate Paths

The same intermediate/public key can exist under multiple cross-signed chains. Different client versions can construct **alternate certification paths**, causing divergent outcomes when a root expires, is distrusted, or policy changes.

Record both the **server-sent chain** and the **client-constructed trust chain** where tools expose them. Never assume every device evaluates one `Issuer` identically.

### 7.5. Name Constraints and Policies

Private CAs can enforce `nameConstraints` restricting DNS namespaces/IP ranges or **certificatePolicies** for specialized purposes. A cryptographically valid chain will still fail client validation if it violates **critical name constraints**, path length, or application policies. Check against the actual trust profile rather than treating “self-signed” as the only PKI failure mode.

## 8. KeyUsage, ExtendedKeyUsage, BasicConstraints, and Algorithms

### 8.1. What Is a Server Certificate Permitted to Do?

| Extension/Attribute | What to Check |
|---|---|
| `basicConstraints` | Leaf must not have CA capability; valid intermediate CAs carry `CA:TRUE` as needed |
| `keyUsage` | Permitted public-key operations, e.g., `digitalSignature` for modern TLS |
| `extendedKeyUsage` | Server TLS profile usage, normally `serverAuth` |
| `subjectAltName` | DNS/IP identity matched against client reference identity |
| `signatureAlgorithm` | CA signature algorithm compliant with security policy |
| `SubjectPublicKeyInfo` | Public-key algorithm/size/curve compliant with baseline |
| `nameConstraints` | CA issued only within permitted subtrees/identities |
| `authorityInfoAccess` | CA issuer/OCSP URLs; presence does not prove revocation was checked |

Exact rules follow **RFC 5280, TLS version, client policy, and trust programs**. For instance, TLS 1.3 certificate authentication relies on **digital signatures**; a leaf restricted solely to key encipherment is invalid for general handshakes.

### 8.2. Certificate Signatures Differ from TLS Cipher Suites

`sha256WithRSAEncryption` is the certificate's signature algorithm; `TLS_AES_128_GCM_SHA256` is the TLS 1.3 cipher suite protecting record traffic. **Never substitute one field for the other** when reporting “encryption strength.”

A server can hold an **RSA 3072-bit certificate** while negotiating TLS 1.3 with a supported ephemeral key-exchange group. The long-term key handles authentication, whereas traffic secrets derive per TLS protocol. With ECDSA/EdDSA certificates, verify client compatibility and signature schemes too.

### 8.3. Avoid Hardcoding One Threshold for Every System

Security baselines must follow approved standards, assets, and risk models: RSA minimums, EC curves, SHA-1 deprecation, banned algorithms, legacy client constraints, FIPS profiles, and crypto agility. Standards and defaults evolve over time. In reports, state **algorithm, key size/curve, signature, client verification outcome, and policy revision** rather than vague labels like “strong encryption.”

### 8.4. Public and Private Keys Must Match

If an operator deploys a **new certificate** with a mismatched old private key, the TLS server may fail to reload, abort handshakes, or keep serving the old certificate. Verify via **post-deployment handshakes using the real hostname**—never ask operators to attach private keys to tickets. Any server-side key-pair checks must be executed by system owners under approved access without exporting secrets.

## 9. Revocation: OCSP, CRL, and Stapling

### 9.1. Unexpired Certificates Can Still Be Revoked

A certificate can be revoked before `NotAfter` due to key compromise, misissuance, or administrative change. In X.509, **CRLs** and **OCSP** publish revocation status; how clients query them and behave when responders are unreachable **varies by product and policy**.

| Mechanism | Role | Limitations |
|---|---|---|
| **CRL** | CA publishes list of revoked serials | Cache/size/nextUpdate; no guarantee clients fetch/check |
| **OCSP** | Responder returns certificate status | Network/privacy/freshness/availability issues; prone to soft-fail |
| **OCSP stapling** | Server embeds OCSP response in TLS handshake when supported | Not all servers/clients require or handle identically |
| **Browser-specific revocation** | Browsers may use CRLite/CRLSets or proprietary lists | Differs from testing with `openssl s_client -status` |
| **Short-lived certificates** | Shrinks exposure window on key compromise | Does not replace key custody, rotation, or client trust policy |

### 9.2. What Does `No OCSP response sent` Mean?

Running `openssl s_client -status` may report **no stapled OCSP response was sent**. That is an observation about **stapling in that handshake**, not proof the certificate is revoked or that browsers will reject it. Evaluate client/browser policy, CA infrastructure, and product requirements.

### 9.3. A `good` OCSP Status Does Not Prove Everything

A `good` OCSP response (with verified signature/timestamps) only supports that the cert is **not listed as revoked** by that responder under its semantics; it does not prove hostname match, trusted chain, or endpoint integrity.

Do not hammer CRL/OCSP endpoints outside permitted rates. Often an **unreachable OCSP responder** causes `unknown`/soft-fail rather than `revoked`. Report responder status and client behavior separately.

## 10. Certificate Transparency and Issuance Monitoring

### 10.1. What Question Does CT Answer?

**Certificate Transparency (CT)** provides auditable logs of public TLS certificate issuance, helping detect **unintended certificates** for corporate domains and investigate issuance anomalies. Public browsers/trust programs may impose specific **SCT/CT requirements**.

CT **does not replace** hostname/path validation or revocation. Appearing in a CT log neither proves proper issuance authorization nor proves clients reach the right endpoint; private PKIs generally operate outside public CT obligations.

### 10.2. Issuance Inventory vs. Deployment Inventory

| Inventory | Purpose |
|---|---|
| **Issued certificate inventory** | Which certs did CAs issue for our domains, and what are their keys/owners/expiry/CT status? |
| **Deployed certificate inventory** | Which certs are actually **served** at each LB/CDN/ingress/API/region? |
| **Trusted CA inventory** | Which trust anchors exist across browsers, OSes, Java, containers, and IoT? |
| **Revoked/retired inventory** | Which certs/keys were revoked, rolled back, or retired? |

A wildcard cert renewed by the CA yet missed on a DR load balancer is **deployment drift**, not an issuance error. Always **probe handshakes from key vantages/routes** and reconcile served fingerprints against desired state.

### 10.3. DNS CAA and Ownership

DNS **CAA** restricts which CAs may issue certificates for a domain per CA validation workflows. It is an **issuance policy control**, not a client check during TLS handshakes. **DNSSEC, CAA, CT, and certificate path validation** address distinct problems; never substitute one for another.

## 11. Preparing Controlled Testing

### 11.1. Scope and Authority

Before sending any TLS probe, document:

~~~yaml
# PLANNING SAMPLE; uses lab/reserved names and IPs only.
assessment_id: TLS-LAB-008
owner: network-security-team
authorized_assets:
  - api.lab.example.test
  - admin.lab.example.test
allowed_ports: [443]
allowed_vantage_points:
  - managed-test-workstation
  - authorized-private-network-probe
expected_identity:
  hostname: api.lab.example.test
  certificate_trust: approved-test-ca
  tls_versions: [TLSv1.2, TLSv1.3]
rate_limit: one-controlled-check-per-test-case
evidence_destination: restricted-evidence-repository
credential_handling: never-export-private-keys-or-client-tokens
change_approval: pending-if-production
status: planned-not-executed
~~~

**This illustrates intent, not an applied config or executed result.** Never sweep IP/port ranges, brute-force virtual hostnames, or fire high-rate handshakes to “load-test TLS” in production. CT or passive inventories help define scope but **never authorize active scanning**.

### 11.2. Choosing Reliable Clients and Recording Versions

Record:

- OS/architecture and exact version of **OpenSSL, curl, Java/JDK, browser, or platform TLS stack**.
- Active trust store: system roots, app bundle, `cacerts`, or explicit `CAfile`.
- UTC timestamp, client clock/NTP sync, and origin point (Internet, VPN, VPC, Pod).
- DNS resolver/path and A/AAAA/route results.
- SNI/reference hostname, actual IP/port, proxy settings, ALPN, and address family.
- Security policies: root trust, mTLS expected, TLS 1.2 allowed, revocation hard/soft fail.

Never assume two tools behave identically: `curl` may use OpenSSL, Schannel, Secure Transport, or another TLS backend depending on build; Java JSSE uses its own providers and truststore.

### 11.3. Risk-Minimized Test Sequence

~~~mermaid
flowchart TD
    A["Approved endpoint and client vantage"] --> B["DNS + routing + TCP/UDP connectivity"]
    B --> C["TLS with explicit SNI and strict validation"]
    C --> D["SAN, CA chain, expiry and key usages"]
    D --> E["Negotiated protocol, cipher and ALPN"]
    E --> F["HTTP/application verification"]
    F --> G["Negative cases, alternate routes and monitoring"]
    G --> H["Evidence/report and approved remediation"]
~~~

If the endpoint is an OT/control system or legacy appliance sensitive to handshakes, prefer **read-only config review, owner coordination, and vendor-approved checks**; even “read-only” probes establish live connections.

## 12. OpenSSL: Inspecting a TLS Endpoint with Strict Verification

### 12.1. Checking Tool Version

~~~bash
# Run on lab/managed test workstation.
openssl version -a
~~~

`s_client` flags, `verify` behavior, and algorithm names vary between OpenSSL 1.1.1, 3.x, and other libraries. **Never copy one machine's output as proof for every client.**

### 12.2. TLS Handshake, SNI, and Hostname Verification

~~~bash
# Run ONLY after replacing hostname with an authorized lab endpoint.
# Opens a real TCP/TLS connection; does not alter server configuration.
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -showcerts \
  < /dev/null
~~~

Explanation:

- `-connect` sets TCP target host/port.
- `-servername` sends SNI hostname to select the right virtual-host certificate.
- `-verify_hostname` enforces server identity verification against the reference name.
- `-verify_return_error` aborts on certificate verification errors so handshake completion is not mistaken for PKI success.
- `-showcerts` prints the certificate chain **sent by the server**, which may differ from the chain the client builds to a trust anchor.
- Redirecting `/dev/null` prevents accidental interactive input, though the command still **initiates a live connection**.

**Seeing `Verify return code: 0 (ok)` without hostname verification configured does not prove hostname match.** Record exact commands/options, trust anchor/CAfile, timestamp, and verification output. OpenSSL's default trust store can differ from browsers or Java.

### 12.3. Requiring TLS 1.3

~~~bash
# Single handshake against lab endpoint.
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -tls1_3 \
  -brief \
  < /dev/null
~~~

`-tls1_3` **constrains the probe** to TLS 1.3. Failure may stem from server support, policy, middleboxes, cipher/signature incompatibility, or CA/hostname errors; read the error type before concluding “TLS 1.3 is disabled.”

### 12.4. Evaluating TLS 1.2 Against Policy

~~~bash
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -tls1_2 \
  -brief \
  < /dev/null
~~~

If the baseline allows TLS 1.2 with compliant settings, a passing handshake aligns with policy. If the baseline mandates TLS 1.3-only, a **succeeding TLS 1.2 handshake is a policy violation** even if the certificate is valid. Never temporarily enable SSLv3/TLS 1.0 on servers just to test them; evaluate legacy protocols via **read-only config/inventory** or owner-approved controlled negative tests without excessive probing.

### 12.5. ALPN and HTTP/2

~~~bash
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -alpn "h2,http/1.1" \
  -brief \
  < /dev/null
~~~

ALPN output shows the protocol selected for the TLS/TCP session. **HTTP/3 over QUIC cannot be tested merely by passing `-alpn h3` on a TCP connection.** Use a QUIC/HTTP3-capable client over UDP with proper protocol tests.

### 12.6. OCSP Stapling

~~~bash
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -status \
  < /dev/null
~~~

`-status` requests any stapled OCSP response **the server chooses to send**. Absent stapling warrants policy review, **not a conclusion of revocation**. When present, check signature/issuer/freshness and live client revocation behavior.

## 13. OpenSSL: Offline Inspection of Certificate Files and CA Chains

### 13.1. Reading a Leaf Certificate Without Private Keys

Suppose operations provided an authorized **public leaf certificate** file `leaf-lab.pem`:

~~~bash
# Requires no network access; does not modify files.
openssl x509 -in leaf-lab.pem -noout -subject -issuer -serial -dates
openssl x509 -in leaf-lab.pem -noout -fingerprint -sha256
openssl x509 -in leaf-lab.pem -noout -ext subjectAltName
openssl x509 -in leaf-lab.pem -noout -text
~~~

`-text` reveals key usages, EKU, basic constraints, AIA, CRL distribution points, and public-key/signature algorithms. `openssl x509` **parses a static file**, which does not prove the endpoint serves that exact certificate today. Compare its SHA-256 fingerprint against the certificate **fetched live from the endpoint** during testing.

### 13.2. Checking Remaining Validity

~~~bash
# 2592000 seconds = 30 days; exits 0 if valid beyond threshold.
openssl x509 -in leaf-lab.pem -noout -checkend 2592000
~~~

`Certificate will expire` or a non-zero exit code indicates remaining validity **falls below the test threshold**, not necessarily that it is expired right now. Record `NotAfter`, UTC timestamp, and the **certificate rotation plan**.

### 13.3. Verifying Against an Approved CA Bundle

~~~bash
# Root/intermediate files supplied by the lab owner.
# Never pass private keys to these commands.
openssl verify \
  -purpose sslserver \
  -verify_hostname api.lab.example.test \
  -CAfile trusted-root-lab.pem \
  -untrusted intermediates-lab.pem \
  leaf-lab.pem
~~~

`-CAfile` supplies trust anchors chosen for this test; `-untrusted` supplies intermediates for **path building** without marking them trusted roots. `-purpose sslserver` enforces TLS server purpose per OpenSSL semantics. For private PKIs, **never install trust anchors globally to hide errors**; pass the exact root CA per test profile.

### 13.4. On-Disk Files vs. Live Served Certificates May Differ

A pipeline may write `leaf-new.pem` to disk while the proxy never reloaded, a secret volume failed to sync, or one LB region serves an old cert. Therefore:

1. Check the cert file at the source of truth with its fingerprint/hash.
2. Check the cert **actually served** with SNI from each endpoint/vantage.
3. Compare fingerprint, NotAfter, SAN, issuer, and chain; record UTC.
4. Confirm LB/CDN/ingress secret mappings and rollout revisions.
5. Test **failover/DR/alternate hostnames**, not just a single instance.

## 14. curl: Verifying TLS and HTTPS from the Client Perspective

### 14.1. Client Request with Hostname Validation

~~~bash
# Run ONLY against an authorized lab HTTPS endpoint.
# Single HTTP GET with bounded connect/total timeouts and default TLS verification.
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 5 \
  --max-time 12 \
  --write-out 'http=%{http_code} verify=%{ssl_verify_result} remote=%{remote_ip} tls_total=%{time_appconnect}s total=%{time_total}s\n' \
  https://api.lab.example.test/health
~~~

By default `curl` generally **validates certificate chain and hostname**, though trust backends/bundles depend on build and config. Interpret `ssl_verify_result=0` alongside **curl exit status, TLS backend, SNI/hostname, HTTP response, and test source**; never treat exit code `0` alone as blanket proof.

`time_appconnect` measures elapsed time up to handshake completion per libcurl, **not strictly isolated TLS time**; proxies, connection reuse, and other protocols change measurement semantics.

### 14.2. Private CA Scoped to One Test

~~~bash
# Public root CA certificate for the authorized lab, never a private key.
curl --silent --show-error \
  --cacert trusted-root-lab.pem \
  --connect-timeout 5 \
  --max-time 12 \
  --output /dev/null \
  https://api.lab.example.test/health
~~~

Passing `--cacert` to trust a **specific private environment CA** differs fundamentally from `-k/--insecure`. Never blindly trust an unverified `trusted-root-lab.pem`; govern trust anchor origin per policy.

### 14.3. Pinning an IP While Preserving Hostname/SNI

~~~bash
# Use only an approved lab IP; keep URL hostname for TLS verification.
curl --silent --show-error \
  --resolve api.lab.example.test:443:192.0.2.10 \
  --connect-timeout 5 \
  --max-time 12 \
  --output /dev/null \
  https://api.lab.example.test/health
~~~

`--resolve` overrides name resolution for a **specific test host:port**, useful for checking individual ingress/LB nodes during rollouts. TLS SNI and reference hostname still come from the URL. Calling `https://192.0.2.10/` instead requires an **IP SAN**, which is a **different test**.

Behind HTTP proxies, VPNs, DNS overrides, or connection reuse, `--resolve` may not target the backend directly as assumed; confirm the **actual route** and client proxy settings.

### 14.4. IPv4 and IPv6

~~~bash
# Run only if the lab has both A/AAAA and authorized IPv4/IPv6 paths.
curl -4 --silent --show-error --max-time 12 \
  --output /dev/null https://api.lab.example.test/health

curl -6 --silent --show-error --max-time 12 \
  --output /dev/null https://api.lab.example.test/health
~~~

An IPv6 test failure could mean no client IPv6 route, missing AAAA DNS, firewall block, no IPv6 listener, or wrong certificate; pinpoint the **failure stage**. If a service is intentionally IPv4-only, IPv6 failure is not a security SLO breach, though you should still verify IPv6 does not expose an **out-of-policy management path**.

### 14.5. Never Use `-k` to Fix Failing Results

The following **must never serve as security PASS criteria**:

~~~text
curl -k https://api.lab.example.test/
curl --insecure https://api.lab.example.test/
Application option: verify_tls = false
~~~

These options skip TLS certificate validation steps and **allow requests to succeed against spoofed or misconfigured servers**. While inspecting errors in a lab using approved tools is fine for root-cause analysis, **strict client validation** remains the pass standard.

## 15. Java/JSSE: Why Do Browsers PASS While Java Apps FAIL?

### 15.1. Divergent Truststores and Runtimes

Java apps use JSSE/security providers and configured trust material—from `cacerts`, a custom `javax.net.ssl.trustStore`, container images, or specialized providers. OS browsers may use different trust anchors, fetch intermediates automatically, or enforce different certificate policies.

**“Opens in Chrome” does not prove a production Java client can connect.** Verify with the **exact JDK vendor/version, truststore, URL hostname, SNI, and proxy** used by the application.

### 15.2. Inspecting Server Certificates with `keytool`

~~~bash
# Connect only to an authorized lab host; never export private keys.
keytool -printcert \
  -sslserver api.lab.example.test:443 \
  -rfc
~~~

`keytool -printcert -sslserver` is useful for **printing certificates presented by the endpoint** as seen by that JDK/tool, yet **does not replace an end-to-end JSSE application handshake with hostname and path validation**. Correlate with `openssl s_client` and real application runtime tests.

### 15.3. Common Java TLS Errors

| Error/Message | Hypotheses to Test |
|---|---|
| `PKIX path building failed` | Missing trust anchor/intermediate, or policy/path validation failure |
| `unable to find valid certification path` | Root CA untrusted, incomplete chain, or policy mismatch |
| `No subject alternative DNS name matching ... found` | SAN hostname mismatch |
| `CertificateExpiredException` | `NotAfter` passed relative to client clock |
| `CertificateNotYetValidException` | Clock skew or `NotBefore` in the future |
| `handshake_failure` | TLS protocol/cipher/signature/client-cert/SNI mismatch |
| `bad_certificate` / `certificate_required` | mTLS client auth failure or invalid certificate |
| `Received fatal alert: protocol_version` | No compatible TLS version permitted by policy |

Error names only **hint at the problem class**, not the definitive root cause. Inspect full exception chains, server/client logs, and trust policies before changing settings. Specifically, `handshake_failure` does not mean an expired certificate.

### 15.4. Appropriately Scoped Debugging

Java offers TLS/JSSE debug flags (e.g., `javax.net.debug`), which **emit verbose logs of handshakes, names, certs, and security-sensitive context**. Enable them only in labs/canaries under approved retention/access controls; never paste raw debug dumps into public tickets. In production, rely on **structured error codes, certificate fingerprints, truststore revisions, and correlation IDs**.

### 15.5. Responsible Remediation

- Fix the server's **full chain** before altering truststores across thousands of clients.
- For genuine private CAs, distribute **approved root/intermediate trust material** through lifecycle tooling.
- Fix SANs/hostnames/URLs properly; never disable endpoint identification in `HttpsURLConnection`, OkHttp, or custom `TrustManager`s.
- Check that JDK crypto policies/providers are not rejecting deprecated signatures/ciphers in use.
- Retest with the **live application runtime** post-fix and run negative certificate cases.

## 16. Mutual TLS: Checking Both Server and Client Certificates

### 16.1. Server-Auth TLS vs. mTLS

In standard server-authenticated TLS, the **client validates the server certificate**; user/app auth may follow via OAuth, cookies, or tokens. With **mutual TLS (mTLS)**, the server also requests and validates a **client certificate**, establishing bidirectional cryptographic authentication—common in API-to-API traffic, service meshes, device fleets, and network management.

~~~mermaid
sequenceDiagram
    participant C as Managed Client
    participant S as Protected Server
    C->>S: ClientHello (SNI/ALPN)
    S-->>C: Server certificate
    S-->>C: CertificateRequest (if client auth required)
    C->>S: Client certificate + proof of private key
    Note over C,S: Each side validates peer per its own policy
    C->>S: Encrypted application request
    S->>C: Response / authorization decision
~~~

**mTLS verifies only the client's cryptographic identity under trust policy.** It does not determine whether “service A may edit IAM or read database B”; pair it with **authorization** by certificate identity/SPIFFE ID/role/resource/action and auditing.

### 16.2. Required Checks in mTLS

| Client Checking Server | Server Checking Client |
|---|---|
| Correct server hostname/SAN, trusted CA, and validity | Client certificate chains to an allowed CA |
| Valid server key usages/EKU | Client certificate usage/EKU valid, typically `clientAuth` |
| Permitted TLS protocol/cipher | Client proves possession of private key |
| Revocation/policy per trust profile | Identity mapping/authorization/expiry/revocation per policy |
| Smooth server certificate rotation | Client certificate rotation/revocation and session behavior |

**Never equate sharing a CA with sharing permissions**: many client certificates from one CA belong to distinct principals; authorize by **service identity**, not merely “signed by org CA.”

### 16.3. Lab Request with a Client Certificate

~~~bash
# Authorized lab only, using lab-owned client cert/key.
# Never paste private keys into chat, tickets, or repos.
curl --silent --show-error \
  --cacert trusted-server-ca-lab.pem \
  --cert client-lab.pem \
  --key client-lab.key \
  --connect-timeout 5 \
  --max-time 12 \
  --output /dev/null \
  https://mtls.lab.example.test/health
~~~

With an invalid or unauthorized client cert/key, the server may abort at the TLS handshake or return **HTTP 401/403** afterward, depending on architecture. Record the exact rejection point. Never conclude “mTLS is enabled” merely from `client_auth` in a config file; test **with and without a client certificate** on the actual listener.

### 16.4. Negative Tests for mTLS

In a lab environment:

1. **No client certificate:** rejected as designed if the listener enforces mTLS.
2. **Client certificate from untrusted CA:** rejected at the appropriate layer.
3. **Expired/not-yet-valid client certificate:** rejected per policy.
4. **Valid CA, insufficient role:** TLS may PASS, application authorization must DENY.
5. **Valid client certificate with right identity:** permitted request returns ALLOW with logs recording certificate identity.
6. **Revoked client credential:** behaves per revocation/session policy, including **open sessions** where required.

Never forge or share certificates impersonating production identities. Use **organization-owned test CAs and test identities**; inspect runtime policies for certificate rotation and CRL/OCSP handling.

### 16.5. Service Mesh mTLS

In a Kubernetes service mesh, sidecars/ambient proxies authenticate **workload identities** for pod-to-pod traffic. A pod may send plaintext HTTP to its local sidecar, which uses mTLS to the peer sidecar, which may deliver plaintext or re-encrypted TLS to the target service depending on setup.

Testing should cover:

- **Strict vs. permissive mTLS** mode and whether plaintext fallback exists.
- Which trust domain/CA issues identities, plus lifetimes/rotation.
- Whether authorization policies restrict exact **source identity → destination/port/action**.
- Whether CNI NetworkPolicies, ingress/egress gateways, or `hostNetwork` bypass the mesh.
- Whether metrics/audits prove **live traffic uses mTLS** rather than YAML intent alone.

A service mesh reporting “mTLS enabled” does not verify public ingress certificates seen by browsers—that is a **separate TLS segment**.

## 17. Multiple TLS Segments: CDN, WAF, Reverse Proxy, Ingress, and Backend

### 17.1. Real-World Topology

~~~mermaid
flowchart LR
    U["Browser / external client"] -->|"TLS A"| CDN["CDN / WAF"]
    CDN -->|"TLS B"| LB["Cloud load balancer"]
    LB -->|"TLS C"| ING["Ingress / API gateway"]
    ING -->|"mTLS D"| APP["Backend service"]
    U -. "Client validates CDN cert" .-> CDN
    CDN -. "CDN validates origin cert per policy" .-> LB
    ING -. "Mesh identity and policy" .-> APP
~~~

For each segment, map:

| Segment | Validating Client | Reference Identity | Trust Policy |
|---|---|---|---|
| A: Browser → CDN | Browser/OS | Public hostname | Browser/public CA program |
| B: CDN → origin/LB | CDN provider/origin connector | Configured origin hostname/SNI | Public CA/private origin CA/pinning per product |
| C: LB → ingress | LB client stack | Internal service hostname | Managed CA/private trust bundle |
| D: Mesh → service | Workload proxy | Service/workload identity, often URI SAN | Mesh trust domain, identity & authz policy |

**Running OpenSSL from a laptop tests only segment A**, unless you have authorized access inside each downstream segment. Never claim “end-to-end TLS” if plaintext hops exist between segments.

### 17.2. Unvalidated Origins Are Hidden Vulnerabilities

A CDN can present a spotless public certificate to browsers yet connect to its origin without verifying hostname/trust, or even fall back to plaintext HTTP. Inspect **origin TLS mode, hostname verification, CA pinning/approved trust profiles, fallback behavior, and logs**.

Never enable `ignore certificate errors` on edge-to-origin links because the origin uses a private CA; deploy **approved origin CAs/certificates** with strict verification per provider guidance.

### 17.3. SNI and Multi-Tenant Load Balancers

One IP/port can serve multiple certificates by SNI. Without exact SNI, `openssl s_client` may fetch a default certificate unrepresentative of the service. Conversely, testing `api.example.test` alone may miss `admin.example.test` on the same LB serving a different certificate.

Test a scoped, rate-limited matrix of **hostname × endpoint/IP × region × protocol × trust profile**. In multi-tenant systems, never probe other tenants' hostnames without authorization.

### 17.4. IPv4, IPv6, and Failover Drift

An FQDN with multiple A/AAAA records balances across nodes. One lookup hits node A; the next hits node B. During certificate rotation:

- Node A serves the new certificate.
- Node B serves the old (still valid) certificate.
- The DR site serves an expired certificate.
- The IPv6 frontend mounts a secret missing an intermediate.

An aggregate service dashboard may stay “green” if probes only hit node A. Place **measurement points covering each critical route/vantage**, tracking per-endpoint fingerprints and expiry.

### 17.5. Private Endpoints and VPNs

A VPN tunnel showing `UP` does not guarantee TLS inside works properly. Split-horizon DNS may return private IPs on-site and public IPs externally. Test from **each supported network context** with proper hostname, SNI, trust store, and firewall access. If a private endpoint is reachable only via ZTNA, **never open a public port just to scan TLS**.

## 18. STARTTLS and Non-HTTPS Services

### 18.1. Explicit TLS Upgrades

SMTP, IMAP, POP3, LDAP, and other protocols can begin in application plaintext and **upgrade to TLS** via STARTTLS or similar commands. Direct TLS probes like `s_client -connect host:25` fail because **the server does not expect ClientHello initially**; that does not mean TLS is unsupported.

### 18.2. Authorized SMTP STARTTLS Example

~~~bash
# Only against an organization-controlled lab SMTP relay; send no emails.
openssl s_client \
  -connect mail.lab.example.test:587 \
  -starttls smtp \
  -servername mail.lab.example.test \
  -verify_hostname mail.lab.example.test \
  -verify_return_error \
  < /dev/null
~~~

In SMTP, **opportunistic STARTTLS** may permit plaintext fallback depending on policy. A passing TLS handshake **does not prove** encryption is mandatory or downgrade-resistant. For mail, policies like MTA-STS/DANE (when properly deployed) affect enforcement, so test **policy and negative downgrade paths** rather than only checking “STARTTLS advertised.”

### 18.3. Protocol-Aware Checks

- **LDAP StartTLS:** distinguish `ldap://` + StartTLS from implicit `ldaps://`, and verify server hostname/cert properly.
- **IMAP/POP3:** verify implicit TLS or mandatory STARTTLS per client policy.
- **Databases:** PostgreSQL/MySQL/SQL Server have distinct SSL/TLS modes, hostname verification, and driver settings.
- **MQTT/gRPC:** verify TLS identity, client auth, ALPN, and app authorization.
- **Service meshes:** certificate identity may be a `URI SAN`/SPIFFE ID rather than a traditional DNS server hostname; use the appropriate verifier.

Never blindly copy an HTTPS OpenSSL command onto another protocol and blame any handshake error on “weak server config.”

## 19. HTTP/3, QUIC, and Certificate Validation

HTTP/3 uses **QUIC over UDP** with integrated TLS 1.3 handshakes. The same FQDN may route TCP/443 and UDP/443 listeners through different LB/firewall/CDN paths.

### 19.1. What Needs Testing?

| Question | Method |
|---|---|
| Is HTTP/3 supported and actually used by clients? | HTTP/3-capable client build/runtime, negotiation/response info |
| Is UDP/443 reachable? | Approved QUIC client request and network policy logs |
| Is certificate identity valid? | QUIC client's TLS 1.3 identity check against hostname |
| Does HTTP/3 path differ from HTTP/2? | Compare results from same client vantage and FQDN |
| How does fallback behave? | Client behavior when UDP is blocked, without altering prod firewalls |
| Do ECH/HTTPS DNS records affect behavior? | Client DNS/HTTPS record policy, visible vs. protected names |

### 19.2. HTTP/3-Capable Client Example

~~~bash
# Only when curl build supports HTTP/3 and endpoint is authorized.
# If curl lacks HTTP/3 support, do not conclude the server lacks HTTP/3.
curl --http3-only \
  --silent --show-error \
  --connect-timeout 5 \
  --max-time 12 \
  --output /dev/null \
  https://api.lab.example.test/health
~~~

`curl --http3-only` enforces HTTP/3 (if built in) and does not substitute for strict certificate validation. `openssl s_client` over TCP cannot test QUIC/HTTP3 certificate paths, as transport and protocol differ. HTTP/3 failures can also stem from **UDP firewall/NAT/MTU issues**, not just certificates.

### 19.3. Do Not Conflate Transport Upgrades with Identity

HTTP/3 improves performance in certain scenarios without changing core security rules: **clients must still authenticate exact server identity**. A QUIC Connection ID is neither a certificate nor a user ID, and does not replace SAN/trust validation.

## 20. Common Errors and Layer-by-Layer Isolation

| Symptom | Possibilities to Check | Signals/Evidence |
|---|---|---|
| TCP connect timeout | DNS/route/ACL/VPN/LB/network issue | Routes/firewall, client vantage, target IP |
| TCP connection refused | No listener, policy reject, wrong node | Host listener/LB health, network logs |
| TLS handshake succeeds, hostname FAIL | SAN lacks reference name, wrong SNI | Leaf SAN, target hostname, SNI, client validator |
| `unable to get local issuer certificate` | Incomplete chain or insufficient truststore | `-showcerts`, root/intermediate mapping |
| `self-signed certificate` | Untrusted private CA or out-of-policy self-signed leaf | Trust anchor, PKI ownership |
| `certificate has expired` | `NotAfter` past client clock | UTC clock, served cert fingerprint |
| `certificate is not yet valid` | `NotBefore` in future or skewed client clock | Cert validity and time sync |
| `hostname mismatch` | Wrong SAN, URL hostname, proxy cert | SAN `dNSName`/`iPAddress`, reference identity |
| `unsupported protocol` / `protocol_version` | TLS version policy/client mismatch | Negotiated/forced version, middleboxes |
| `no shared cipher` / `handshake_failure` | Cipher/signature/group mismatch, client cert, SNI | Authorized client/server TLS debug |
| `certificate_required` | mTLS requires client certificate | Listener policy, cert issuer/identity |
| mTLS handshake PASS, HTTP 403 | Authentication succeeded, authorization denied | Service policy/RBAC, identity mapping |
| TLS 1.3 PASS, TLS 1.2 FAIL | Server 1.3-only or policy/stack difference | Actual config vs. expected baseline |
| IPv4 PASS, IPv6 cert FAIL | IPv6 LB has different cert/chain/route | Per-address/region test, served fingerprint |
| Browser PASS, Java PKIX FAIL | Different truststores, AIA, runtime policies | Java JDK/truststore/chain, live JSSE test |
| Node A PASS, Node B FAIL | Rotation/config drift | Per-node fingerprints, deployment revision |
| Disk cert right, endpoint serves old | Missing reload/secret mount/ingress sync | Served cert fingerprint, reload logs |
| OCSP stapling missing | Server does not staple, different option/policy | `-status`, client revocation policy |
| TLS OK, HTTP 502/503 | Gateway/backend outage | HTTP status, LB/ingress upstream logs |
| HSTS warning/browser block | Security policy/history, cert failure | Browser behavior, HSTS config |
| QUIC fail, TCP HTTPS OK | UDP blocked, QUIC stack/MTU/policy | UDP path, HTTP/3 support, server logs |
| TLS alert `unknown_ca` | CA untrusted by validating peer | mTLS direction, CA bundle |
| Generic reset mid-TLS | Middlebox/IDS/IPS, server reject, app close | Captures/firewall and TLS logs |
| New cert causes pinning FAIL | Client pins old key/cert, bad rotation plan | Pin policy, app release, approved rollout |

### 20.1. Diagnose in Order—Never Relax Controls Blindly

1. Capture **client, hostname, port, IP/protocol, UTC time, and exact failure stage**.
2. Check DNS/routing/transport before blaming the CA.
3. Check **SNI and hostname verification**.
4. Record leaf fingerprint, SAN, issuer, validity, and served chain.
5. Check the trust anchor/truststore **of the failing client**, not just the analyst's laptop.
6. Inspect negotiated TLS version/cipher/signature/ALPN/mTLS settings.
7. Check for TLS termination/re-encryption, IPv6/DR/alternate nodes.
8. Inspect revocation/CT/policy if relevant to the case.
9. If TLS succeeds and the app fails, move to HTTP/application/authorization.
10. Apply reviewed fixes with rollback ready, and retest **both ALLOW and DENY**.

**Never fix errors by disabling certificate verification or downgrading to legacy TLS protocols.** That hides the symptom while tearing down the security boundary.

## 21. Security Evaluation Mindset: TLS Is One Boundary, Not the Whole Architecture

### 21.1. Endpoint Certificate Threat Modeling

~~~mermaid
flowchart TD
    C["Authorized client"] --> DNS["Resolver / network"]
    DNS --> EDGE["TLS frontend: CDN/LB/ingress"]
    EDGE --> BACK["TLS/mTLS backend"]
    ATT["Misrouting / MITM / compromised trust"] -. "Can change peer" .-> DNS
    ROT["Certificate rotation drift"] -. "Expired / wrong certificate" .-> EDGE
    CA["CA / key custody / policy"] -. "Trust and issuance" .-> EDGE
    AUTH["Application authorization"] -. "Role/identity enforcement" .-> BACK
    OBS["Telemetry and verification"] -. "Detect path + trust deviations" .-> EDGE
~~~

| Risk | Concerning Outcome | Controls to Evaluate |
|---|---|---|
| Hostname verification disabled | Client may accept a cert for another host | Strict SAN/reference identity validation |
| Unfamiliar root CA added globally | CA trust scope expanded unintentionally | Truststore governance, least privilege, root inventory |
| Server private key exposed | Attacker can impersonate server under suitable conditions | HSM/KMS/key custody, rotation/revocation, IR |
| Missing intermediate certificate | Some clients/regions fail to connect | Full-chain deployment, real-client testing |
| Expired certificate | Outage/TLS warnings or client fail-closed | Monitoring, automation, rotation drills |
| TLS 1.0/legacy ciphers left open | Downgrade/legacy crypto exposure per policy | Protocol/cipher baseline and client compatibility |
| Wrong SNI default certificate | Virtual hosts or failover receive wrong identity | Per-SNI route/region verification |
| CDN→origin skips CA/SAN checks | Frontend valid while upstream has trust gap | Strict origin validation and private CA profile |
| mTLS checks CA only, not role | Any client with org-CA cert bypasses access | Service-identity authorization per action |
| IPv6 or DR cert drift | Subset of users lose access/get wrong cert | IPv4/IPv6/DR coverage, dynamic inventory |
| Anomalous CT issuance | Unintended certificate issued | Issuance monitoring and CA response |
| OCSP unavailable/misread | False failures or revocation blind spots | Client policy, cached responses, HA |
| Session reuse/long-lived conns | Rollout does not affect open sessions | Client reconnection/restart/TTL testing |
| Endpoint malware | TLS still carries unauthorized exfiltration | EDR, egress controls, app authz, DLP per scope |

**Never conclude “valid certificate means immune to all MITM.”** An attacker able to alter truststores, access private keys, compromise endpoints, or abuse a client-trusted proxy changes the threat model. TLS protects strongly only when **identity and trust decisions are strictly enforced**.

### 21.2. Network Layers Supporting TLS

- **Segmentation/firewalls:** restrict who can reach services and on which ports/protocols; do not replace TLS identity checks.
- **VPN/ZTNA:** enforce network access policy; allowed paths still need TLS verification and app authorization.
- **IDS/IPS/WAF:** inspect handshakes/metadata or plaintext at authorized termination points; never claim passive sensors inspect encrypted HTTPS bodies.
- **DNS security:** reduces DNS redirection risk, yet clients must still verify certificate hostnames.
- **Cloud security groups/ingress policies:** block direct-to-origin bypass over both IPv4 and IPv6.
- **Endpoint hardening:** protect truststores and prevent malware from adding CAs or stealing private keys.

### 21.3. Policy Verification Without Crossing Into Exploitation

TLS checks should prioritize **verifiable security contracts and lab negative tests**. Never brute-force ciphers/cert keys, mass-scan public hosts, or run downgrade/renegotiation stress attacks against production. Tests generating abnormal traffic require an **isolated environment and explicit approval**.

## 22. Certificate Monitoring, Rotation, and Anti-Regression

### 22.1. Monitor from Client Perspectives, Not Disk Files Alone

Automation (ACME/CA) may renew a certificate on disk while an un-reloaded proxy keeps serving the expired one. Monitoring therefore needs **active TLS probes** from representative user/network vantages to critical hostnames/LB paths.

### 22.2. Essential Metrics and Alerts

| Group | Signal | Condition to Watch |
|---|---|---|
| **Expiry** | Served leaf `NotAfter` / seconds remaining | Below warning/critical thresholds per rotation SLO |
| **Hostname** | SAN match against FQDN/IP | Any mismatch on production endpoints |
| **Chain** | Trusted path per client profile | Any failure across supported clients |
| **Fingerprint** | Served leaf fingerprint per route | Unplanned change outside change window, or node drift |
| **TLS config** | Negotiated TLS version/cipher/ALPN | Out-of-baseline versions, client compatibility failures |
| **mTLS** | Client cert handshake/authorization errors | Unexpected denies, expired workloads, wrong trust domain |
| **Revocation** | OCSP/CRL status/freshness when required | Stale/missing/unknown per policy (do not infer revoked) |
| **Availability** | Strict HTTPS synthetic success/latency | User-visible failures or handshake error spikes |
| **Coverage** | Expected probes vs. actual probes, zones/IP stacks | Telemetry gaps or unmonitored routes |

**A silent/stopped probe does not mean TLS is healthy.** Surface `UNKNOWN/NO DATA` and monitor probe coverage separately—never turn absent data into PASS.

### 22.3. Rotation Lifecycle

~~~mermaid
flowchart TD
    I["Inventory and ownership"] --> C["Issue valid new certificate"]
    C --> V["Validate SAN/chain/EKU/key/expiry"]
    V --> ST["Stage to canary endpoint"]
    ST --> P{"Strict client validation succeeds?"}
    P -- "No" --> FIX["Fix chain/name/trust/config"]
    FIX --> ST
    P -- "Yes" --> DEP["Deploy to all TLS termination points"]
    DEP --> POST["Verify served fingerprint per region/SNI/IP"]
    POST --> N{"Drift or failure?"}
    N -- "Yes" --> R["Rollback within security policy and investigate"]
    N -- "No" --> MON["Monitor expiry and retire old credential"]
~~~

Notes:

1. New certificates must carry **reference names/SANs** covering every supported endpoint.
2. Intermediate/CA chains must satisfy key **client trust stores**.
3. Backend mTLS client certificates and root rotations may need an **overlapping trust window** to prevent outages.
4. Key rotation and private-key storage require HSM/KMS/ACLs aligned to risk; never print private keys in logs.
5. Run **canary + negative tests** before full rollout; never test only one endpoint from the deployer's laptop.
6. Ensure recovery if failover nodes/DR routes serve old certificates.
7. On certificate/key compromise, execute **revocation, rotation, and incident escalation** per policy—never wait for expiry.

### 22.4. Remaining-Validity Alerting

An organization might set warning at **30 days** and critical at **7 days**, though these are **not universal mandatory thresholds**. For short-lived certificates, align alerts to automated renewal cadences; a few days remaining can be **normal** when certificates rotate every few hours. Track **renewal success, served cert transitions, and time to expiry** together.

### 22.5. Rechecking After CA and Truststore Changes

Rotating a root CA or retiring an old root can leave browsers passing while Java/embedded clients fail. Staged rollouts help:

~~~text
Before:
  Test known client versions/truststores
  Confirm issuer path and expiry
  Stage new server certificate and intermediate chain

During:
  Observe client verification errors and mTLS failures
  Compare served leaf and path per endpoint
  Maintain approved overlap trust only as necessary

After:
  Remove retired trust anchors when safe
  Confirm only intended identities/CA paths accepted
  Preserve validation and change evidence
~~~

**Keeping a distrusted root forever to spare old clients is unsustainable.** Track un-upgraded runtimes and drive retirement plans.

## 23. Matrix of 45 TLS/Certificate Endpoint Test Cases

This matrix defines **tests to perform** and **verifiable criteria**, not assertions that they have run. Negative tests for wrong/untrusted/expired certs or mTLS assume **lab test CAs/test certificates**; never break production or impersonate real users/tenants.

| ID | Scenario / Objective | Verification Within Scope | PASS When |
|---|---|---|---|
| **ID-01** | Correct hostname/port/asset inventory | Match requested FQDN, IP, owner, and TLS listener | Endpoint in scope, target unambiguous |
| **ID-02** | Clear client, truststore, and time context | Record tool/runtime version, UTC, CA source | Results are reproducible |
| **ID-03** | Valid DNS A/AAAA mapping | Resolver/route/approved endpoint records | DNS result not confused with cert identity |
| **ID-04** | Correct SNI sent | Explicit `-servername`, served leaf | Virtual host matches reference name |
| **ID-05** | No verification bypasses | Review commands/client config | No `-k`, trust-all, or disabled verifier |
| **SAN-01** | SAN DNS matches exact hostname | Strict client/`verify_hostname` | Valid name accepted |
| **SAN-02** | SAN DNS mismatches name | Controlled wrong-cert lab endpoint | Strict client DENY |
| **SAN-03** | Single-label wildcard | `*.example.test` with `api.example.test` in lab | Matches policy behavior |
| **SAN-04** | Wildcard excludes apex/multi-label | Test apex/sub-subdomain in lab | Mismatch rejected |
| **SAN-05** | Literal IP URL uses IP SAN | Test cert with `iPAddress` SAN | Matches IP validation policy |
| **SAN-06** | DNS SAN does not substitute IP SAN | Literal IP URL, cert with DNS SAN only | DENY without valid IP identity |
| **SAN-07** | CN-only certificate | Modern client with strict SAN checking | No reliance on out-of-policy CN fallback |
| **SAN-08** | IPv4/IPv6 match same FQDN | Dual-stack vantage, strict client | Both paths serve valid cert |
| **PKI-01** | Server sends full intermediate chain | `-showcerts`, chain inventory | Supported clients validate cleanly |
| **PKI-02** | Correct root CA/trust anchor | Public/private trust profile | Out-of-policy roots untrusted |
| **PKI-03** | Valid leaf/intermediate constraints | `openssl verify` + extensions review | CA/leaf roles and path constraints valid |
| **PKI-04** | Appropriate EKU/keyUsage | Certificate parse + client TLS validation | `serverAuth`/`clientAuth` per role/policy |
| **PKI-05** | Certificate within validity window | UTC, `NotBefore/NotAfter`, strict client | Inside validity interval |
| **PKI-06** | Expired/not-yet-valid cert rejected | Test-only cert/time context | Rejected at TLS layer; prod clock untouched |
| **PKI-07** | Algorithms/key sizes meet baseline | Leaf/chain signature/public-key inspection | Compliant with approved crypto policy |
| **PKI-08** | Revocation/OCSP/CRL properly interpreted | Stapling/policy/response validity | Missing staple ≠ revoked; GOOD ≠ full trust |
| **TLS-01** | TLS 1.3 handshake and validation | `s_client -tls1_3` with strict verification | TLS 1.3 negotiated per baseline |
| **TLS-02** | TLS 1.2 compatibility where allowed | `s_client -tls1_2` with strict verification | Accepted/rejected per approved policy |
| **TLS-03** | TLS 1.0/1.1/SSL restricted | Read-only config review/lab negative test | Deprecated versions not open against policy |
| **TLS-04** | Negotiated cipher/signature/group | Handshake details, policy review | No prohibited cryptography |
| **TLS-05** | Application-appropriate ALPN | TLS negotiation + HTTP client check | `h2`/`http/1.1` per design |
| **TLS-06** | HTTP/3/QUIC tested on right transport | H3-capable client, UDP path | Cert trust and user request succeed per design |
| **TLS-07** | TLS 1.3 PFS understood accurately | Protocol/key agreement review | Server RSA key not treated as universal decrypt |
| **TLS-08** | TLS success separate from app authz | HTTPS request and app response | TLS PASS not conflated with business PASS |
| **MTLS-01** | Valid client certificate | Lab client cert and matching server trust | Mutual auth succeeds per policy |
| **MTLS-02** | Missing client certificate | Controlled lab client with no cert | DENY if listener enforces mTLS |
| **MTLS-03** | Client cert from untrusted CA | Lab untrusted client cert | DENY per server trust policy |
| **MTLS-04** | Valid CA cert, insufficient role | Authorized lab identity with narrow scope | TLS may PASS; app access DENY |
| **MTLS-05** | Client cert rotation/revocation | Test-only cert lifecycle | Behavior and sessions follow policy |
| **EDGE-01** | Valid public edge certificate | Browser-like strict client from Internet vantage | Full SAN/chain/TLS compliance |
| **EDGE-02** | CDN→origin uses strict verification | Origin connector config/logs + controlled test | Origin CA/hostname checks enabled |
| **EDGE-03** | Ingress→backend mTLS right identity | Service mesh/proxy TLS + authz audit | Unapproved workloads blocked |
| **EDGE-04** | Each SNI virtual host serves right cert | Approved host matrix, exact SNI | No default/wrong cert served |
| **EDGE-05** | Multi-region/DR rotation consistency | Fingerprint/expiry per region/route | No node serves stale/non-compliant cert |
| **EDGE-06** | STARTTLS vs. implicit TLS distinguished | Lab SMTP/LDAP/client tests | Encryption enforced per protocol contract |
| **OBS-01** | Served cert matches desired inventory | Fingerprint + deployment metadata | Disk/config and served cert match |
| **OBS-02** | Expiry monitor alerts before deadline | Synthetic check, alert window | Alerts align with rotation SLA/SLO |
| **OBS-03** | No-data condition detected | Simulate missed probes in lab | UNKNOWN/monitoring alert, no false PASS |
| **OBS-04** | Audits never leak private keys | Evidence/report review | Only public cert metadata and approved logs |
| **OBS-05** | Remediation/rollback regression tested | Canary, positive/negative clients, DR | Fixes do not weaken trust/TLS policy |

### 23.1. PASS, FAIL, INCONCLUSIVE

- **PASS** when evidence verifies every test condition: **right endpoint + right truststore/client + expected outcome**. A negative test PASS means a strict client **properly rejected an invalid certificate or unauthorized identity**.
- **FAIL** when an allowed path fails due to wrong cert/missing chain, a client accepts an out-of-policy cert, mTLS admits an unauthorized identity, or TLS settings violate baseline.
- **INCONCLUSIVE** when DNS fails, backend is down, a firewall blocks prior to TLS, the client lacks the tested protocol, OCSP/stapling policy is unknown, the cert came from another IP/route, or logs/coverage are insufficient.

**Never score a timeout from a blocked IP as TLS validation PASS**: if no handshake occurred, no certificate was validated. To prove hostname rejection, use a **healthy lab endpoint** and show the **certificate verifier rejected it**.

### 23.2. Sample Evidence Record

~~~yaml
test_id: SAN-02
environment: isolated-authorized-tls-lab
time_utc: pending
source:
  client_runtime: openssl-or-application-runtime
  runtime_version: pending
  truststore_profile: approved-test-ca
target:
  hostname: api.lab.example.test
  port: 443
  address_family: IPv4
  resolved_ip: pending
  sni: api.lab.example.test
certificate:
  observed_leaf_fingerprint_sha256: pending
  observed_san: pending
  observed_chain_fingerprints: pending
expected:
  wrong_certificate_hostname: reject
  matching_certificate_hostname: accept
evidence:
  - strict-client-command-and-exit-status
  - certificate-chain-and-name
  - server-side-lab-configuration
  - timestamp-and-authorization
result: pending-execution
~~~

Never populate `result: PASS` before running and analyzing the test. Never attach or store **server/client private keys** in tickets.

## 24. Case Study 1 — Browser Connects, Java Service Fails PKIX After Rotation

### 24.1. Hypothetical Context

A Platform team rotates the certificate for `api.lab.example.test` via a public CA. They open Chrome on a workstation, see HTTPS working, and declare success. However, a containerized Java microservice begins failing:

~~~text
SSLHandshakeException
  PKIX path building failed
  unable to find valid certification path to requested target
~~~

Meanwhile:

~~~text
Browser on managed workstation: HTTPS PASS
Java service in container A: handshake FAIL
Java service in container B: handshake PASS
Leaf SAN: DNS:api.lab.example.test
Leaf NotAfter: future, not expired
CDN/WAF status: healthy
Server-sent intermediates: one expected intermediate missing
~~~

This is a **hypothetical training scenario**, not output from a real system.

### 24.2. Why Inspecting Only the Leaf Is Not Enough

~~~mermaid
flowchart LR
    B["Browser workstation"] --> LB["TLS endpoint: leaf only"]
    J1["Java container A"] --> LB
    J2["Java container B"] --> LB
    B -. "Intermediate cached/fetched" .-> PASS["PKI path success"]
    J1 -. "No cached intermediate" .-> FAIL["PKIX path failure"]
    J2 -. "Different trust/cache state" .-> PASS
~~~

The browser may have **cached the intermediate** or fetched it via AIA, whereas a Java runtime lacks the complete chain. Container B passing also does not prove the server bundle is right; it may have a different truststore or connection cache state.

### 24.3. Investigation Steps

1. Record **exact UTC window**, Java JDK vendor/version, and container image revision.
2. Run strict TLS tests from the **same network/trust context** as the failing client.
3. Capture the server-sent leaf/chain via `s_client -servername ... -showcerts` on an authorized endpoint.
4. Check SAN, issuer, AKI/SKI, and the intermediate CA bundle from the source of truth.
5. Compare **root CAs in the Java truststore** and path-building behavior.
6. Test `openssl verify -CAfile ... -untrusted ...` against controlled public certs, noting it as offline validation.
7. Deploy the **full-chain bundle on the right frontend**, reload/redeploy under change control.
8. Retest the **real Java app** plus browser/synthetic probes across zones; keep hostname verification active.
9. Reconcile fingerprints, NotAfter, and OCSP/expiry monitoring; add a regression check for chain completeness.

### 24.4. Before and After

| Condition | Hypothetical Before | Post-Fix Target |
|---|---|---|
| Browser strict HTTPS | PASS | PASS |
| Java container A | FAIL | PASS |
| Java container B | PASS | PASS |
| Server sends required intermediate | Missing | Present |
| Public/private trust anchor | Not arbitrarily modified | Maintained per profile |
| Java trust-all disabled | Not used | Not used |
| Rotation inventory | Unknown which nodes updated | Served fingerprints verified per node |

**Lesson:** the certificate chain is part of **client compatibility and security**. Fix the endpoint rather than turning Java into a trust-all client.

## 25. Case Study 2 — SNI and IPv6 DR Endpoint Serving the Wrong Certificate

### 25.1. Hypothetical Context

A public app serves `api.lab.example.test` over IPv4 and IPv6. The certificate rotates on the primary IPv4 load balancer, while the disaster recovery site's IPv6 frontend retains an old secret with a **SAN for a different hostname**. Monitoring probes only IPv4 and reports “TLS green.”

~~~text
Client A / IPv4 / primary route:
  SAN api.lab.example.test: MATCH
  Chain: trusted
  TLS1.3: OK
  HTTP: 200

Client B / IPv6 / DR route:
  SAN old-api.lab.example.test: MISMATCH
  Chain: trusted
  TLS1.3 handshake may complete before hostname rejection
  Strict HTTPS client: FAIL
~~~

A trusted chain **does not rescue** a wrong SAN. Running OpenSSL without `-verify_hostname` can look successful even though real strict clients reject it.

### 25.2. Test Design

~~~mermaid
flowchart TD
    DNS["FQDN api.lab.example.test"] --> A["IPv4 A records"]
    DNS --> AAAA["IPv6 AAAA records"]
    A --> P["Primary LB: new cert"]
    AAAA --> DR["DR LB: old cert"]
    P --> V1["Strict TLS: PASS"]
    DR --> V2["Strict TLS: SAN mismatch"]
    MON["IPv4-only health monitor"] -. "Misses IPv6" .-> V2
~~~

Verification steps:

1. Inventory A/AAAA records, regions, ports, SNI routes, and proxy termination points.
2. Compare `curl -4` and `curl -6` from a vantage with real IPv6 routing (do not confuse missing IPv6 connectivity with cert errors).
3. Use `curl --resolve` to hit **exact frontend IPs** while keeping hostname/reference identity.
4. Collect served leaf fingerprint, SAN, chain, NotAfter, TLS protocol, and response per route.
5. Identify config/secret sync failure or stale deployment on the DR LB.
6. Deploy the corrected certificate/chain without exposing private keys in tickets.
7. Retest IPv4/IPv6, default SNI, and authorized hostnames.
8. Add monitoring **per region + IP family + relevant SNI** with `NO DATA` alerting.

### 25.3. Test Objectives

| Case | Expectation |
|---|---|
| IPv4 primary, right hostname | ALLOW / strict TLS PASS |
| IPv6 DR, right hostname | ALLOW / strict TLS PASS |
| Hostname absent from SAN | DENY by validator |
| CA outside trust profile | DENY |
| Direct backend access (unauthorized) | DENY at network boundary |
| DR expiry/fingerprint monitor | Captures valid data and alerts on drift |

**Lesson:** **“TLS green” applies only to the exact vantage and route measured.** An FQDN spanning multiple addresses/termination points needs matching multi-route coverage.

## 26. Case Study 3 — mTLS Authenticated, Yet Service Authorizes Too Broadly

### 26.1. Hypothetical Context

A company enforces mTLS between two microservices: `inventory` and `billing`. Both workloads hold certificates from an internal CA. Gateway policy requires only a **certificate signed by the internal CA**, without restricting **which service may call the admin endpoint `/admin/reconcile`**.

A valid `inventory` workload lacking administrative privilege can complete the mTLS handshake to `billing`, and the app processes the request because it lacks authorization checks.

> This is a design-review scenario, not privilege-escalation instructions. Tests apply only to authorized test identities/services.

### 26.2. Boundary Between mTLS and Authorization

~~~mermaid
flowchart LR
    INV["Workload: inventory"] --> TLS["mTLS gateway"]
    TLS --> AUTH["Application authorization"]
    AUTH --> ADMIN["Sensitive API"]
    CA["Internal CA"] -. "Verifies certificate trust" .-> TLS
    POL["Role / identity policy"] -. "Should enforce resource/action" .-> AUTH
~~~

**Question one:** does `inventory`'s certificate match the trust profile and `clientAuth` EKU? **Question two:** does `inventory` hold business permission `admin:reconcile`? Checking only the first leaves an authorization gap.

### 26.3. Evaluation Matrix

| Client/Test Identity | mTLS Expectation | App Authorization Expectation |
|---|---|---|
| Valid `billing-admin-lab` | PASS | ALLOW authorized action |
| Valid `inventory-lab` without admin role | PASS | DENY sensitive action |
| No client certificate | DENY at TLS if listener strict mTLS | Never reaches app |
| Client cert from untrusted CA | DENY at TLS | Never reaches app |
| Expired client cert | DENY per trust validation | Never reaches app |
| Valid client cert, revoked credential | DENY/session handled per policy | No unintended leftover access |

### 26.4. Defense-in-Depth Remediation

1. Inventory **service identities**, CA trust domains, cert SAN URI/DNS values, and rotations.
2. Enforce strict mTLS on intended listeners and close unapproved plaintext fallbacks.
3. Verify `serverAuth`/`clientAuth` EKU/usages against certificate profiles.
4. Enforce authorization by **source identity → destination/resource/action**, not CA trust alone.
5. Restrict network paths with CNI/NetworkPolicy/firewalls and check bypass routes.
6. Audit request decisions with workload identity and policy revision.
7. Run negative tests proving `inventory-lab` cannot call admin APIs while `billing-admin-lab` still works.
8. Test trust/key rotation, session expiry, and revoked credential handling per requirements.

### 26.5. Lesson

**mTLS authenticates workloads** and encrypts transport, yet **does not implicitly authorize every request**. Proper testing verifies identity, transport, and service authorization together.

## 27. Runbook for Testing and Verifying TLS/Certificate Endpoints

This runbook is an **approved testing procedure**, not a replacement for product manuals or organizational certificate issuance SOPs. Run only against in-scope services, bound request rates, and avoid altering production to induce artificial errors.

### Step 1 — Define Target and Security Contract

Document:

~~~yaml
# Sample policy-as-intent, not an applicable configuration file.
service: api.lab.example.test
environment: isolated-authorized-lab
owner: platform-security
allowed_endpoint:
  scheme: https
  hostname: api.lab.example.test
  port: 443
supported_clients:
  - managed-browser
  - approved-java-runtime
identity_verification:
  dns_san_required: true
  trust_profile: approved-test-ca
  private_key_export_forbidden: true
transport:
  tls_1_3: required
  tls_1_2: allowed_if_meets-approved-policy
  disabled_versions: older-than-tls1.2
  alpn: [h2, http/1.1]
authorization:
  public_health_check: allowed
  admin_actions: authenticated-and-authorized
coverage:
  - IPv4-primary
  - IPv6-if-supported
  - disaster-recovery
  - edge-and-origin
evidence:
  store: restricted-security-test-repository
  time_basis: UTC
  do_not_collect: [private-keys, client-secrets, bearer-tokens]
execution_status: not-yet-run
~~~

Note `tls_1_2: allowed_if_meets-approved-policy` describes **intended policy**, not an API boolean/syntax. Actual policy must be confirmed by the owner.

### Step 2 — Inventory TLS Termination Points

For each FQDN/service:

| Attribute | What to Record |
|---|---|
| Service/owner | Hostname, criticality, port, application owner |
| Name resolution | A/AAAA, split DNS, CDN/LB, VPN/private endpoint |
| TLS termination | CDN, WAF, L4/L7 LB, ingress, proxy, sidecar, backend |
| Expected certificate | SAN names, issuer/CA profile, desired fingerprint, NotAfter |
| Expected trust | Browser/OS, Java, container, custom private CA/mTLS |
| Network path | IPv4/IPv6, region/AZ, failover, VPN, direct-origin access |
| Change policy | Rotation owner, on-call, rollback/canary, exception expiry |

Never test out-of-scope SNIs/tenants. Inspect proxy/backend legs only when holding **authorized network/application access** to those segments.

### Step 3 — Select Vantages and Tools

1. **Browser/user vantage:** strict HTTPS from user regions/networks.
2. **Application runtime vantage:** Java/Go/.NET clients with real truststores/configs.
3. **Inside-VPC/cluster vantage:** check origin/backend/mTLS where authorized.
4. **IPv4/IPv6 vantages:** confirm clients have valid routes and use the right hostname.
5. **DR/failover vantages:** check frontends serving traffic on regional failover.

If a private path is closed to your workstation, **never temporarily open a firewall to scan it**; use an approved agent inside the private network or read-only config/audits.

### Step 4 — Execute Strict Client Baseline

~~~text
For each approved hostname and vantage:
  Resolve/record actual destination IP(s)
  Attempt bounded TCP/QUIC connect
  Send correct SNI/reference hostname
  Validate certificate hostname and chain
  Record TLS version, negotiated cipher and ALPN
  Perform one benign application request if approved
  Record exit status and whether response met contract
~~~

Before checking performance, prove **identity/trust PASS**. A TLS handshake failing before the server sends a certificate may indicate a **route/protocol mismatch**; do not blame SAN mismatch before seeing the certificate.

### Step 5 — Inspect Certificate Properties and Chain

- Record served leaf fingerprint, SAN, validity, issuer/serial, and key/cert signature algorithms.
- Identify **server-sent chain** separately from client trust roots.
- Check EKU/keyUsage/basicConstraints/nameConstraints per certificate role.
- Verify revocation behavior per client policy, recording `OCSP stapled / absent / unknown` accurately.
- Compare deployed certificates against desired PKI/ACME inventory across key regions/nodes.
- Check **NotAfter** and pre-expiry alerting.

### Step 6 — Check Transport and Protocol

- Verify TLS 1.3/1.2 per baseline, plus compliant cipher suites/signatures/key agreement groups.
- Verify HTTP/2/1.1 ALPN, and HTTP/3/QUIC with a **dedicated supporting client**.
- Confirm no deprecated TLS fallback outside signed exceptions.
- Check mail/LDAP/database STARTTLS vs. implicit TLS **per protocol**.
- For mTLS, separate **TLS server auth, client certificate auth, and application authorization**.

### Step 7 — Positive and Negative Cases

~~~text
Positive examples:
  Correct hostname + trusted chain + valid time -> strict TLS success
  Supported Java client + approved truststore -> service request success
  Approved mTLS identity -> authorized operation success
  IPv4 and IPv6 documented routes -> equivalent identity validation

Negative examples (isolated lab):
  Wrong SAN -> strict TLS client rejection
  Untrusted root -> rejection
  Expired/test invalid certificate -> rejection
  Missing mTLS client certificate -> TLS denial where required
  Valid cert but insufficient application role -> HTTP authorization DENY
  Legacy TLS version -> rejected if baseline forbids
~~~

Record **at which layer** rejection occurred: DNS, connect, TLS protocol, certificate path, hostname, mTLS, or application role. Never count a down server/port as a passing negative SAN test.

### Step 8 — Remediation and Canary Rollout

~~~mermaid
flowchart TD
    R["Find verified certificate/TLS defect"] --> D["Review owner, scope, impact and rollback"]
    D --> S["Stage corrected cert/chain/config"]
    S --> T["Run strict positive and negative lab tests"]
    T --> G{"Expected verification results?"}
    G -- "No" --> FIX["Fix candidate, do not disable validation"]
    FIX --> T
    G -- "Yes" --> C["Canary by route/client/region"]
    C --> O["Observe served fingerprints and handshake errors"]
    O --> P{"Regression or trust drift?"}
    P -- "Yes" --> RB["Rollback through approved process"]
    P -- "No" --> F["Full rollout and monitor"]
~~~

Rolling back to a prior certificate **is valid only if the old certificate and private key still satisfy security policy**. If the old certificate was revoked or compromised, never roll back to an insecure state; issue/reroute via approved procedures.

### Step 9 — Post-Deployment Verification

1. Compare served leaf fingerprint/expiry/chain against expected state **per endpoint**.
2. Verify strict Browser/Java/SDK clients within supported scope.
3. Test IPv4/IPv6, public/private, primary/DR, and every in-scope SNI.
4. For mTLS, confirm authorized clients work and unauthorized clients are denied.
5. Confirm upstream origin/backend strict verification stays enabled.
6. Monitor TLS handshake failures, client errors, expiry, and telemetry coverage.
7. Close temporary exceptions; record change ID, accountable owner, and next review date.

### Step 10 — Handoff and Continuous Operations

~~~yaml
assessment_id: TLS-LAB-008
status: pending-execution
time_utc: pending
service: api.lab.example.test
vantage: test-client-01
client_runtime: pending
tls_termination_point: pending
dns_resolution: pending
sni: api.lab.example.test
reference_identity: api.lab.example.test
truststore_profile: approved-test-ca
certificate:
  leaf_sha256: pending
  san: pending
  issuer: pending
  not_after_utc: pending
  chain_validation: pending
protocol:
  tls_version: pending
  cipher_suite: pending
  alpn: pending
http_outcome: pending
negative_tests: pending
evidence:
  command_and_exit_status: pending
  tls_handshake_log_reference: pending
  change_and_rollback_reference: pending
result: INCONCLUSIVE_UNTIL_EXECUTED
~~~

**Template is not real output.** Never populate fingerprints, TLS versions, or `PASS` from guesses, and never store private keys, session cookies, or bearer tokens in reports.

## 28. Practice Exercises and Self-Check Questions

### Exercise 1 — TCP 443 and TLS

TCP/443 succeeds, yet `curl` fails certificate verification. Can we mark the TLS endpoint “passed” because the port is open?

*Answer:* no. TCP connect confirms transport only; TLS chain/hostname validation is an independent requirement.

### Exercise 2 — SAN vs. CN

A certificate has `CN=api.lab.example.test` without a matching DNS SAN. Should it be accepted because CN looks right?

*Hint:* never rely on CN fallback for new configs. Issue a certificate with valid SANs and verify with a strict client.

### Exercise 3 — Wildcards

A certificate carries `DNS:*.lab.example.test`. Does it match `lab.example.test` and `a.b.lab.example.test`?

*Answer:* no. Standard wildcards cover neither the apex nor two nested sub-labels.

### Exercise 4 — IP Addresses

An app calls `https://192.0.2.10/` while the certificate contains only `DNS:api.lab.example.test`. Fix with `verify=false`?

*Answer:* no. Use the proper hostname with valid DNS/routing, or issue an appropriate IP SAN if IP reference identity is truly required.

### Exercise 5 — SNI

One LB IP serves two services by SNI. Why is running `s_client -connect IP:443` alone insufficient to test service A?

*Hint:* it may return a default certificate. Send the right SNI and verify service A's reference hostname identity.

### Exercise 6 — Missing Intermediates

Browsers connect, yet a Java service throws PKIX. Name the first three evidence sources to collect.

*Hint:* server-sent chain with SNI, Java JDK/truststore profile, leaf/issuer/SAN cert fields, and full client exception stack.

### Exercise 7 — Self-Signed Roots

A company-approved private CA root signs server certs inside the VPN. Public browsers distrust it. Is the server cert necessarily forged?

*Answer:* no. It may be valid private PKI; evaluate against approved trust policy on authorized clients without installing unknown roots broadly for all users.

### Exercise 8 — Expiry Thresholds

A certificate expires in 20 days; the monitoring warning threshold is 30 days. Is the certificate expired?

*Answer:* no. It is **still temporally valid** while requiring warning/rotation before expiration.

### Exercise 9 — EKU

A leaf certificate carries only client-authentication usage, lacking `serverAuth` required by profile. Can it serve as a TLS server cert because a CA signed it?

*Hint:* no. Client/server usages and EKUs must match protocol and policy.

### Exercise 10 — Ciphers vs. Signatures

A server uses an RSA certificate while its TLS 1.3 session shows `TLS_AES_128_GCM_SHA256`. Does RSA encrypt every packet directly?

*Answer:* no. The certificate public key handles peer authentication; TLS records use negotiated session secrets/AEAD.

### Exercise 11 — Forward Secrecy

Does knowing the server certificate's private key suffice to decrypt a past TLS 1.3 PCAP?

*Answer:* no. TLS 1.3 full handshakes use ephemeral key agreement/schedules; traffic secrets do not derive from the cert private key.

### Exercise 12 — OCSP Stapling

`openssl s_client -status` outputs `no response sent`. Can you conclude the certificate is revoked?

*Answer:* no. It shows only no OCSP staple was sent in that session; check trust/revocation policy and appropriate sources.

### Exercise 13 — Certificate Transparency

Does appearing in a CT log prove a certificate is actively deployed in production and always trustworthy?

*Answer:* no. CT supports issuance auditing/transparency; it does not replace checking deployments, trust chains, SANs, or endpoint identity.

### Exercise 14 — DNS CAA

During an HTTPS handshake, do browsers require DNS CAA records to decide which certificate issuers are accepted?

*Hint:* CAA governs issuance authority in CA workflows, not standard browser path/hostname validation during TLS handshakes.

### Exercise 15 — TLS 1.2 Policy

A TLS 1.2 connection with a strong suite meets the approved baseline. Should it be marked FAIL solely for not being TLS 1.3?

*Hint:* not by default. Check the **approved policy**, compatibility needs, chosen cipher/key exchange, and service requirements.

### Exercise 16 — ALPN

A server negotiates `h2` over TCP/TLS; does that prove HTTP/3 works?

*Answer:* no. HTTP/3 runs over QUIC/UDP and needs dedicated testing.

### Exercise 17 — mTLS and Authorization

Workload A holds a valid internal-CA client cert without permission to call `/admin`. If the TLS handshake passes, should the app fulfill admin requests?

*Answer:* no. mTLS authentication and application authorization are independent layers.

### Exercise 18 — mTLS Without Client Cert

A listener requires strict mTLS, yet a client sends no cert and still reaches sensitive functions. Where is the FAIL?

*Hint:* check whether the listener/gateway actually enforces client certs, alternate routes/plaintext fallbacks, and native authorization; isolate the exact flaw.

### Exercise 19 — CDN→Origin

Browsers see a valid CDN cert; the CDN connects to the origin over unencrypted HTTP across the Internet. Is the full path “end-to-end TLS”?

*Answer:* no. Evaluate the CDN-to-origin segment, block direct-origin bypass, and enforce upstream TLS/trust validation.

### Exercise 20 — Java Truststore

A developer adds an unknown-origin root CA to the global Java truststore to fix PKIX. Why is this risky?

*Hint:* trust expansion lets that CA sign for unintended hosts. Investigate chain/CA policy and distribute approved trust material properly.

### Exercise 21 — Dual Stack

IPv4 strict HTTPS passes; IPv6 times out. Is that proof the IPv6 certificate has a bad SAN?

*Answer:* no. No TLS handshake occurred; separate IPv6 routing/DNS/listener/firewall issues from certificate validation.

### Exercise 22 — Monitoring No-Data

The certificate expiry probe stopped running for 24 hours; the dashboard shows “0 certificate errors.” Is that a security PASS?

*Answer:* no. Missing telemetry must surface UNKNOWN and trigger probe-coverage alerts.

### Exercise 23 — STARTTLS

An SMTP relay supports STARTTLS, yet the client silently falls back to plaintext when the server omits the extension. Does one passing handshake prove mail meets encryption policy?

*Hint:* no. Verify **client/domain transport policies** requiring TLS and preventing downgrade where needed.

### Exercise 24 — Properly Conditioned Negative Tests

A bad-SAN test hits a host not running HTTPS, times out, and is marked PASS because the client did not accept a cert. What is wrong?

*Answer:* no cert was presented; failure was network/listener level. Test a healthy lab endpoint presenting a misnamed cert so the strict validator actively rejects it.

### Exercise 25 — Comprehensive Design

Design a TLS testing plan for **a public CDN, an internal Java API, Kubernetes service mesh mTLS, and a VPN-only admin portal**. Propose:

- Four **ALLOW** tests and six **DENY** tests.
- Required vantage points (IPv4/IPv6/DR/private network).
- Evidence fields to record (SNI, SAN, chain, fingerprint, truststore, TLS version, HTTP outcome).
- Rotation/rollback plans and monitoring metrics.

*Hint:* ALLOW valid hostname/browser, valid Java truststore, authorized mesh workload mTLS, authorized VPN admin; DENY wrong SAN, untrusted root, expired test cert, missing mTLS client cert, wrong-role mTLS identity, deprecated TLS if banned. For private networks, **never expose public endpoints to test**; use approved test clients inside the right trust zones.

## 29. TLS and Certificate Endpoint Verification Checklist

### 29.1. Testing Authority and Scope

- [ ] **Asset owner, authorized hostnames/IPs/ports, time window, and approval** documented before active probing.
- [ ] Only bounded handshakes/benign requests executed; no out-of-scope IP sweeps, tenants, or hosts.
- [ ] **Client runtime, OS, truststore, proxy/VPN route, and UTC time** recorded for reproducibility.
- [ ] Public frontend, private origin, service mesh mTLS, and management-plane TLS separated.
- [ ] **TLS termination points**, SNI virtual hosts, and IPv4/IPv6/regions/DR inventoried.
- [ ] Wrong/expired/untrusted cert negative tests run on **lab CAs/test endpoints**, without harming production.
- [ ] No private keys, client cert secrets, authorization headers, or session tokens in reports.

### 29.2. Identity, SAN, and Trust Chain

- [ ] Strict **hostname verification** enabled and tested against actual reference identities.
- [ ] Leaf certificate contains accurate `subjectAltName` for **FQDN or IP literal** as connected by clients.
- [ ] Wildcards are not relied upon to cover apex or nested subdomains out of spec.
- [ ] No reliance on CN-only fallback or reverse DNS instead of SAN verification.
- [ ] SNI sends the right hostname, and default-SNI behavior is tested if in scope.
- [ ] Server sends **complete intermediate chain**; path validation and trust anchors match profile.
- [ ] No unfamiliar CA added to global truststores just to clear test failures.
- [ ] Certificate SHA-256 fingerprint, issuer, serial, SAN, `NotBefore`, `NotAfter`, and chain source recorded.
- [ ] CA `basicConstraints`, `keyUsage`, `pathLen`, and name constraints verified where applicable.
- [ ] Leaf usages/EKU and public-key/signature algorithms meet TLS client/PKI policy.
- [ ] Client clocks/time sync and expiry monitoring reliable; pre-expiry rotation plan in place.

### 29.3. TLS Transport and Protocol

- [ ] **TLS handshake results separated** from TCP connect and HTTP/app success.
- [ ] Negotiated TLS version matches approved baseline, not merely advertised versions.
- [ ] Permitted TLS 1.2 uses non-banned cipher suites/key exchange; TLS 1.3 evaluated separately.
- [ ] Deprecated versions/ciphers rejected or covered by documented exceptions/retirement plans.
- [ ] Certificate signature algorithms, public-key strengths, and key-agreement groups match baseline.
- [ ] RSA certificate private keys not treated as universal decryption keys for TLS 1.3/(EC)DHE.
- [ ] ALPN aligns with HTTP/1.1/2; HTTP/3/QUIC tested via UDP/QUIC-aware client where supported.
- [ ] STARTTLS tested per protocol; anti-downgrade policies verified where business requires.
- [ ] HTTP/app authorization tested **post-TLS** with valid identities.
- [ ] For mTLS: `serverAuth`/`clientAuth`, CA profile, client identity, role, and denied paths verified.
- [ ] For service meshes: **live traffic over proxy** verified, not just YAML mTLS config.

### 29.4. Revocation, CT, and Trust Lifecycle

- [ ] Revocation checking evaluated per **client/trust program policy**, never equating `no staple` with `revoked`.
- [ ] OCSP/CRL signatures, freshness, unknown, and offline handling checked when policy requires.
- [ ] Issuance/CT monitoring has an owner and anomaly response, without replacing client trust tests.
- [ ] DNS CAA treated as issuance policy, not proof of browser handshake validation.
- [ ] Client truststore/root/intermediate updates use canaries and plans for older runtimes.
- [ ] Certificate rotation checks **live served certs**, not only files on disk/config.
- [ ] Certificate/key compromise has incident response, revocation/rotation, and audit processes.
- [ ] All exceptions/legacy TLS paths have owners, TTL/expiry, and retirement plans.

### 29.5. Multiple Endpoints and Network Paths

- [ ] Public CDN/WAF/LB certificates valid from external client vantages.
- [ ] CDN→origin/ingress/backend verification checks **hostname/CA strictly**, never silently disabled.
- [ ] Internal service/mesh identities and trust domains verified independently of edge certs.
- [ ] Multi-A/AAAA FQDNs tested across **supported IPv4/IPv6 routes**.
- [ ] Failover/DR regions and alternate LB instances serve matching fingerprints/validity.
- [ ] Split-DNS/VPN/ZTNA/private endpoints tested from **authorized network identities** without opening public paths.
- [ ] CNI/NetworkPolicy/firewalls block direct-to-origin or management bypasses out of policy.
- [ ] Proxy/client CA interception has appropriate policy, notice, key custody, and privacy controls.

### 29.6. Test Evidence, Alerting, and Regression

- [ ] Every test records command/tool version/exit code, SNI/reference identity, truststore profile, UTC, and target IP.
- [ ] Includes **positive tests** with valid certs and **negative tests** (bad SAN, untrusted CA, expired test cert, unauthorized mTLS).
- [ ] PASS/FAIL/INCONCLUSIVE classified at the exact layer (network, TLS, trust, authz, app).
- [ ] Timeouts/network blocks never scored as certificate-verifier rejections.
- [ ] Monitoring tracks **served leaf**, expiry, fingerprint, chain/trust result, and handshake health.
- [ ] **No-data/probe coverage** alerts exist rather than showing 0 errors when collectors fail.
- [ ] Post-rollback/rotation retests cover strict Browser/Java/SDK clients and IPv4/IPv6/DR.
- [ ] If old cert/key was revoked/compromised, rollback never restores an unsafe state.
- [ ] Captured logs/traces follow data minimization, access control, and retention policies.
- [ ] Final report states **test limits, sources of truth, remediation owners, and next review date**.

**Conclusion:** a TLS endpoint meets requirements only when the **client connects to the right service, validates identity in SAN, builds a trusted chain to an approved CA, holds an unexpired valid certificate, and negotiates a compliant TLS session**. In modern environments, outcomes also hinge on **SNI, IPv4/IPv6, CDN–origin hops, Java truststores, mTLS, and multi-region rotation**. Thorough verification tests both **valid ALLOW paths and out-of-policy DENY paths**, safeguards private keys, and refuses to equate “handshake completed” or “browser padlock” with complete proof.

## 30. Standards and Further Reading

Use these references to inspect protocol mechanics, certificate validation, and testing details. Select **document versions matching your active clients/toolchains**, and reconcile with internal security policies.

### 30.1. TLS, X.509, and Certificate Identity Standards

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshakes, certificate authentication, traffic secrets, and record protection.
- [RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246): TLS 1.2 handshake and cipher suite model.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): modern secure TLS/DTLS design guidance.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): path validation, constraints, usages, validity, and revocation.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): verifying hostname/service identities via certificates.
- [RFC 6066 — Transport Layer Security Extensions](https://www.rfc-editor.org/rfc/rfc6066): SNI and TLS extensions.
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): ALPN.
- [RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol](https://www.rfc-editor.org/rfc/rfc6960): OCSP.
- [RFC 6962 — Certificate Transparency](https://www.rfc-editor.org/rfc/rfc6962): CT logs and issuance auditing concepts.
- [RFC 8659 — DNS Certification Authority Authorization (CAA) Resource Record](https://www.rfc-editor.org/rfc/rfc8659): DNS CAA in certificate issuance control.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001): QUIC TLS 1.3 handshake and key protection.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.

### 30.2. Tools and Operational Guides

- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): SNI, hostname verification, CA, protocol, OCSP, ALPN.
- [OpenSSL — verify manual](https://docs.openssl.org/master/man1/openssl-verify/): certificate path validation, CAfile, untrusted intermediates, and policy.
- [OpenSSL — x509 manual](https://docs.openssl.org/master/man1/openssl-x509/): certificate fields, SAN, fingerprints, validity, and extensions.
- [curl — SSL Certificates](https://curl.se/docs/sslcerts.html): CA trust backends, client-side verification, and `--cacert`.
- [curl — Command line options](https://curl.se/docs/manpage.html): `--resolve`, `--http3-only`, client cert/key, TLS verification, and timing.
- [Oracle Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): Java secure sockets, TLS trust/key managers, providers, and debugging.
- [Wireshark User's Guide](https://www.wireshark.org/docs/wsug_html_chunked/): TLS packet analysis, handshake visibility, and protocol dissection.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): pairing network segmentation with mTLS/service policy.

### 30.3. Security and Lifecycle Guidance

- [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): NIST TLS selection/configuration criteria; verify current baselines and applicability.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS config, certificates, and application security considerations.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): private key lifecycle, storage, and access controls.
- [CISA — Zero Trust Maturity Model](https://www.cisa.gov/zero-trust-maturity-model): identity/device/workload controls complementing TLS.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): investigating and handling key/certificate compromises in incident response.
