# Certificate Pinning and Its Limits in Network PKI

A mobile banking app connects to `api.example.test` over HTTPS. The OS TLS library checks the server certificate, domain name, and trust chain up to a trusted CA. However, if a CA in the trust store mistakenly issues a valid certificate for that domain, or if the device gets configured with an extra CA controlled by another party, the app may encounter an endpoint presenting a certificate that **passes default PKI checks** despite not being the intended server. Should the app require the certificate to also match a public key the app already knows?

That is the idea behind **certificate pinning**: the client adds a constraint on the accepted certificates or public keys for a hostname/service alongside normal TLS validation. This technique can narrow the trust scope under certain threat models, yet creates **significant operational risk**: replacing certificates, rotating keys, switching CAs, or migrating CDNs can break app connectivity if pins are not updated in time.

This lesson belongs to the **PKI and Certificates for Networks** chapter of **SECURITY_NETWORK_SECURITY**, tying into TLS architecture, firewalls, VPNs, connection authentication, DNS, Wi-Fi, IDS/IPS, and cloud services. It focuses on answering **what to pin, why, where, how to verify, and when not to use it**, rather than merely offering a hash-comparison snippet.

> **Key principle:** pinning is a **supplement** to certificate and hostname verification, **not a replacement** for checking the CA, validity period, key usage, or application access controls. Poorly implemented pinning can both weaken security and cause service outages.

## 1. Background: How Does TLS Trust a Certificate?

When a client connects over HTTPS, standard server validation typically checks:

1. Can the presented certificate build a **certification path** to a client-permitted trust anchor?
2. Are signatures, CA constraints, key usage, extended key usage, algorithms, and certificate validity dates compliant with policy?
3. Does the target hostname match a **Subject Alternative Name (SAN)** under proper name-matching rules?
4. Are additional policies for revocation, Certificate Transparency (CT), enterprise, or application rules properly enforced?
5. Did the server prove possession of the corresponding private key during the **TLS handshake**, with handshake integrity protected?

These steps are performed by the TLS library, OS, or browser per platform and configuration. A certificate can be **signed by a valid CA yet mismatch the hostname**, or match the hostname yet **be expired**. Either case may still be rejected even if the certificate's public key matches a pinned value.

### 1.1. Entities to Distinguish

| Component | Role | Caution When Pinning |
|---|---|---|
| **Root CA / trust anchor** | Trust anchor selected by client/trust store | Pinning a ubiquitous public root CA may leave trust scope very broad |
| **Intermediate CA** | Intermediate CA signing subordinate certs | Can change when a CA switches providers or alters chain structure |
| **Leaf/server certificate** | Certificate holding the server's public key and SAN | Rotating leaf cert or key can break the pin |
| **SubjectPublicKeyInfo (SPKI)** | Standard structure describing the public key and algorithm/parameters | Commonly hashed for public-key pinning |
| **Private key** | Secret corresponding to the server's public key | Never put in apps, repos, logs, or pin configurations |
| **Hostname/SNI** | Name the client wants to reach and may send in handshake | Must bind pins strictly to the intended hostname/scope |
| **Trust store** | CAs accepted by the client/software | Pinning does not automatically make a tampered trust store safe in all scenarios |
| **TLS endpoint** | Server/proxy actually terminating the TLS session | When a CDN/WAF terminates TLS, pins must match the **TLS edge the client meets**, not the origin key behind it |

**SPKI is not a private key**, nor the entire certificate file. SPKI hashes can be treated as public data since they derive from the **public key**.

### 1.2. Trust Stores and Pinning Answer Two Different Questions

- **Default PKI verification:** is this certificate valid for the hostname under the client's trust anchors and policies?
- **Pinning:** among certificates/keys passing or evaluated under validation policy, does the endpoint present **an artifact pre-approved by the application**?

A sound general model is:

~~~text
TLS connection to target hostname
    |
    v
Verify chain/CA + SAN hostname + validity + policy
    |
    +-- FAIL ------------------------> Reject
    |
    +-- PASS
           |
           v
       Check pin within defined hostname scope
           |
           +-- NO MATCH ------------> Reject
           |
           +-- MATCH ----------------> Continue handshake/connection
                                        and app authentication
~~~

Callback ordering and chain-evaluation details depend on the TLS library, yet **the outcome must satisfy both normal peer validation and pin matching**. Never “fix” pin errors by enabling `trustAllCertificates` or skipping hostname verification.

## 2. What Pinning Is—and Is Not

**Certificate pinning** is an umbrella term for binding a client to one or more accepted certificates/public keys. Always state the **pin type** explicitly to avoid confusion.

| Concept | Meaning | Is It Pinning? |
|---|---|---|
| **Default trust anchors** | Trusting platform-supplied CAs | No; that is baseline PKI validation |
| **Custom trust store/private CA** | Trusting only or additionally org-selected CAs | Can narrow trust, but differs from pinning a specific public key |
| **Certificate fingerprint pin** | Matching hash of the entire DER certificate | Yes; sensitive to any change in certificate bytes |
| **SPKI/public-key pin** | Matching hash of the public-key structure in the cert | Yes; typically survives cert reissuance with the same key |
| **Intermediate CA public-key pin** | Accepting chains whose intermediate carries a matching public key | Yes; broader scope than leaf key pinning |
| **TOFU (Trust On First Use)** | Trusting the key seen on first connection and remembering it | Key-remembering scheme, distinct from pre-configured pins |
| **mTLS** | Mutual certificate authentication by both peers | Not automatically server certificate pinning |
| **HSTS** | Directs browsers to use HTTPS for a hostname per policy | Does not pin certificates or public keys |
| **Certificate Transparency** | Public issuance logging and monitoring ecosystem | Does not force a server to use one specific key |

Certificate pinning also **adds no extra payload encryption**. TLS still runs standard key agreement and AEAD ciphers; pinning changes **the conditions under which the client accepts the server's identity**.

### 2.1. Do Not Confuse Pinning with HPKP

**HTTP Public Key Pinning (HPKP)** was a historical mechanism allowing websites to push pin policies via HTTP headers for browsers to remember. It was **deprecated and removed by major browsers** due to self-lockout risks, abuse potential, and operational fragility.

Therefore:

- **Do not deploy HPKP headers** on modern public websites.
- Native apps **can implement application-managed pinning** using proper APIs/libraries; this differs entirely from expecting browsers to learn HPKP.
- HSTS and CT strengthen HTTPS reliability, yet **are not a “drop-in replacement” for every function of app pinning**.
- Never assume browsers support a “pin server cert” feature for public sites just because mobile apps have pinning libraries.

## 3. What to Pin? Comparing Certificate Pins and SPKI Pins

### 3.1. Pinning the Entire Leaf Certificate

Suppose leaf certificate A is issued for `api.example.test`. The client stores the SHA-256 fingerprint of the **entire DER-encoded certificate A**. When the server moves to certificate B—even with the **exact same public/private key**—fields such as serial number, validity, issuer, and signature change, changing the whole-certificate hash.

**Advantage:** tightly bound to a specific approved certificate.

**Major drawback:** certificate renewal, reissuance, or CA migration easily triggers outages. Unsuitable when app release cycles are slower than automated certificate renewals.

### 3.2. Pinning SubjectPublicKeyInfo (SPKI)

The client stores:

\[
\operatorname{pin}=\operatorname{Base64}\bigl(\operatorname{SHA256}(\operatorname{DER}(\operatorname{SPKI}))\bigr).
\]

Where:

- **SPKI** contains the public key and algorithm/parameters in ASN.1 structure.
- **DER** is canonical binary encoding, not PEM text with `BEGIN PUBLIC KEY` headers.
- **SHA-256** yields a 32-byte digest.
- **Base64** encodes the digest for configuration; Base64 itself **is neither a hash nor security encryption**.

If the server **reissues a certificate using the same key pair**, the SPKI fingerprint stays the same even if issuer/serial/validity change. If **rotated to a new key pair**, the fingerprint changes and a new pin is required.

**Trade-off:** keeping a key pair longer just to preserve pins increases exposure from long-lived private keys. Never let pinning become an excuse to postpone key rotation indefinitely.

### 3.3. Pinning an Intermediate CA or Root CA

Some stacks allow pinning the public key of **any matching certificate in the validated chain**, not only the leaf. This alters the scope:

- **Leaf SPKI pin:** very narrow, tightly controls the endpoint key, hardest to rotate.
- **Intermediate SPKI pin:** allows any leaf from that intermediate; eases leaf key rotation, yet **increases the set of qualifying certificates** and creates CA dependency.
- **Root CA SPKI pin:** usually too broad for binding a single API; many unrelated sites may chain to that root, offering limited extra protection.

Never pin a CA solely because it is “easier to manage” without reviewing the threat model. If you are defending against **a trusted CA misissuing a leaf**, pinning that CA may **fail to narrow scope** compared to a dedicated leaf key pin.

### 3.4. Comparison Across Rotation Scenarios

| Server Change | Whole Leaf Cert Pin | Leaf SPKI Pin | Intermediate SPKI Pin |
|---|---|---|---|
| Renew cert, **same key** | Usually breaks pin | Usually unchanged | Unchanged if chain keeps pinned intermediate |
| Renew cert and **rotate key** | Must update pin | Must update pin | Survives if intermediate stays in pin set |
| Change intermediate CA | Likely breaks pin | Survives if leaf key unchanged | Likely breaks pin |
| Switch CDN/TLS endpoint with different key | Usually breaks | Breaks unless new key already pinned | Depends on resulting chain |
| Key stolen | Pin offers no defense against holder of that key | Pin offers no defense against holder of that key | Depends on attack; usually does not remove risk |

This table assumes **PKI/hostname checks still succeed**. If a cert expires, is revoked, or mismatches the hostname, the connection must be rejected per policy even if the pin matches.

## 4. Threat Model: Who Does Pinning Defend Against?

Any pinning decision must define: **who the adversary is, what they control, where clients run, how certificates are issued, and what failure mode is acceptable**.

### 4.1. Example: Adversary with a Misissued Trusted-CA Certificate

Suppose:

1. A client connects to `api.example.test`.
2. An attacker controls the network path and holds a certificate **matching the hostname with a valid chain**, yet using a **public key outside the pin set**.
3. The client validates PKI against its trust store and would accept the certificate **without an extra pin check**.
4. With pinning enforced properly, the client detects the SPKI is absent from the pin set and **rejects the connection**.

~~~mermaid
flowchart TD
    C["App: connect to api.example.test"] --> T["TLS handshake and chain/SAN check"]
    T --> D{"Valid certificate per PKI?"}
    D -->|"No"| F["Reject connection"]
    D -->|"Yes"| P{"SPKI in validated chain matches valid pin?"}
    P -->|"No"| F
    P -->|"Yes"| A["Proceed with TLS connection"]
    A --> Z["App continues AuthN/AuthZ"]
~~~

This scenario holds only when pinning runs **in the app actually making the connection**, pin data is protected, and no configuration bypass exists.

### 4.2. Scenarios Pinning Does Not Solve

- **Compromised endpoint:** an attacker can read data before TLS encryption, steal tokens, hook the app, or patch binaries/runtime with sufficient privileges.
- **Compromised pinned server private key:** an attacker can wield that exact pinned cryptographic identity under suitable conditions; pinning does not replace revocation/rotation and investigation.
- **Broken user authentication/AuthZ:** a TLS connection to the real server still permits unauthorized access if API authorization is flawed.
- **Manipulated DNS with valid cert/key:** pinning does not replace hostname checks, DNS policy, routing, or domain ownership controls.
- **DDoS/bandwidth exhaustion:** pinning provides no traffic absorption or availability protection.
- **XSS, SQL injection, SSRF, malware:** pinning does not fix business logic or application vulnerabilities.
- **Insider controlling pin policy/CI:** they can modify accepted pins if the software supply chain lacks protection.
- **Wrong endpoint/cert on managed server:** if pins point to an old key, legitimate traffic is rejected.

### 4.3. Pinning and Corporate TLS Inspection

Some organizations perform legitimate HTTPS inspection via proxies whose private CA is installed in device trust stores. The proxy **terminates TLS from the client and opens a separate TLS session to the destination site**. For a client pinning the origin endpoint's SPKI, the proxy-generated certificate **will not match the pin**, causing connections to fail.

This can be either:

- **Desired protective behavior** when an app intentionally forbids TLS interception for sensitive APIs.
- **An operational conflict** if the organization mandates inspection for web security/DLP on other traffic.

Never fix this by **disabling all certificate validation** or “skipping pins whenever a proxy is seen” without an approved security design. Instead, establish domain bypass policies, endpoint compliance, egress controls, and clear split responsibilities.

## 5. Designing Pinning Boundaries in Network Architecture

### 5.1. Client Pinning Targets the TLS Termination Point

~~~mermaid
flowchart LR
    APP["Mobile app: pins for api.example.test"] -->|"TLS session A"| W["CDN / WAF / LB"]
    W -->|"TLS session B, different identity"| O["Origin API"]
    O -->|"mTLS/service identity if any"| S["Backend"]
    APP -.->|"Checks pin"| W
~~~

If client TLS terminates at a **CDN/WAF**, client pins must match the certificate/public key **actually presented by that edge**. Pinning the origin certificate breaks connections because the client never sees the origin in its handshake.

The **edge → origin** path is a separate connection: the edge must verify the origin certificate/identity and restrict ingress. App pinning never proves the WAF properly validates the origin certificate.

### 5.2. One FQDN with Multiple PoPs and Certificates

Behind a global CDN, the same hostname may be served from:

- PoPs across multiple regions.
- Distinct certificate managers/regions.
- IPv4 and IPv6 infrastructure.
- Canary or disaster recovery clusters.
- TLS over TCP and QUIC/HTTP/3.

If **TLS termination points use multiple valid keys**, the pin set must account for all of them prior to rollout. **A single handshake from a developer laptop in one region does not prove every PoP uses the same SPKI.**

### 5.3. Which Domains Belong in Pinning Scope?

Never enable pinning across an entire domain blindly. For example:

| Hostname | Purpose | Considerations |
|---|---|---|
| `api.example.test` | Organization-managed sensitive API | Candidate for pinning when key/rollout control is strong |
| `login.example.test` | IdP or SSO | Evaluate who controls cert/key, redirects, and rotation |
| `assets.example.test` | Static files on multi-tenant CDN | Rigid pinning may add more fragility than benefit |
| `payments.vendor.test` | Third-party SDK/API | Do not pin vendor keys without a key-lifecycle agreement |
| `telemetry.vendor.test` | Logging/analytics | Ensure key updates, proxy support, and avoid bricking the app |

`.test` domains are illustrative only. Real configs need exact **hostname policy**, accounting for wildcards and subdomain inheritance per API/platform; never assume pinning `api.example.test` applies cleanly to all `*.example.test`.

## 6. When to Use—and When to Avoid—Certificate Pinning

### 6.1. Conditions Where Pinning May Fit

Pinning can be suitable when **all** of these hold:

1. Data/channel risk exceeds what **default PKI + other defenses** mitigate under the threat model.
2. Developers **control both the client and release cycle**, or possess a secure pin-update channel.
3. The organization **controls or has strict SLAs over the key lifecycle** of the TLS endpoint.
4. **Backup pins/keys**, rollout/rollback capability, monitoring, and recovery mechanisms exist.
5. Every pin binds strictly to the right hostname, with chain/hostname validation **remaining enabled**.
6. Impacts on offline users, legacy app versions, or un-updated devices over months are evaluated.

Examples include managed-device mobile apps, financial apps, or closed-environment clients calling sensitive APIs **where identity-control gains are measurable and operable**.

### 6.2. Cases to Avoid or Reconsider

- **Public websites in browsers:** do not revive HPKP; rely on standard PKI, HSTS, CT, certificate monitoring, and CA/DNS governance.
- **Long-lived apps lacking an update channel:** hard pins easily lock out users permanently upon key/cert changes.
- **Third-party APIs/CDNs whose keys you do not own:** vendors may rotate keys unannounced, causing uncontrolled outages.
- **Large fleets of legacy clients/devices:** hard to retire old pins or coordinate rotation.
- **Environments mandating corporate TLS inspection:** reconcile scope and risk model; hard pins may conflict.
- **Goal is merely “boosting a security score”:** without a threat model and runbook, operational risk often outweighs gains.
- **Pinning an overly broad public root CA:** rarely shrinks the trust surface meaningfully for one service.

**Decision summary:** there is no universal rule that “every HTTPS API must pin.” Pinning is a **risk and operations trade-off** tied to endpoint control, not an unconditional mandatory checkbox.

## 7. Key Rotation: The Hardest Problem in Pinning

### 7.1. Why a Single Pin Easily Causes Outages

Suppose app version 1.0 ships with a **single pin for public key K1**. Everything works until:

- A new cert deploys with **key K2** for routine rotation or suspected K1 compromise.
- A CA/CDN renews the certificate and generates a fresh key pair.
- A DR region serves K2 while the primary region still serves K1.

Old apps knowing only K1 reject K2 even though K2's certificate is valid. Users may be **unable to log in even to fetch an update notice**, causing self-inflicted denial of service.

### 7.2. Active + Backup Pins

A design can ship a **pin set**:

~~~text
Released application:
  accepted SPKI pins:
    - K1 (currently active key)
    - K2 (pre-generated standby backup key, not yet serving)

Initial state:
  TLS endpoint serves K1 -> PASS.

After K2 rollout:
  TLS endpoint serves K2 -> PASS (if cert/hostname valid).

Once client fleet has updated and K1 is retired:
  Ship new config/app removing K1 per process.
~~~

**Backup pins must be prepared before key rotation is needed**, never after users are locked out. If K2 pins are delivered via **remote configuration**, the update channel must enforce authentication, integrity, anti-rollback protection, and must not bypass baseline TLS checks.

### 7.3. Safe Rollout Sequence

~~~mermaid
flowchart TD
    I["Inventory TLS endpoints and client versions"] --> K["Generate backup key, secure private key"]
    K --> P["Release client/policy accepting K1 + K2"]
    P --> M["Measure adoption, check legacy/offline clients"]
    M --> D{"Ready to rotate endpoint?"}
    D -->|"Not yet"| P
    D -->|"Yes"| R["Canary endpoint using K2"]
    R --> T["Test all PoPs, IPv4/IPv6, TCP/QUIC"]
    T --> S{"Pin errors / business SLO healthy?"}
    S -->|"No"| B["Rollback endpoint per runbook"]
    S -->|"Yes"| F["Expand K2 rollout and keep observing"]
    F --> C["Retire K1 once safe/client coverage verified"]
~~~

This is a conceptual approval flow; it does not mean you should roll back to K1 merely for availability if **K1's private key was compromised**. During a key compromise, balance **immediate removal of the dangerous key** against safe recovery using dedicated communications and incident plans.

### 7.4. Pin Expiration: Not a Silver Bullet

Some frameworks support an *expiration* date on pin sets. Once expired, pin enforcement may cease according to platform behavior—trading **availability against pinning goals**.

Never set an expiration date assuming clients will magically switch keys. Know precisely:

- When pins expire, does the framework skip pin checks or block connections?
- How does the client get device time? What happens with clock skew?
- Is there telemetry on outdated/expired app builds?
- If a CA/leaf rotates unexpectedly early, how do un-updated clients cope?

**Never use pin expiration as a substitute for backup pins, rotation plans, or app update delivery.** A “fail-open after date X” setting can silently disable protections your security team assumes are active.

## 8. Pinning in Android Applications

Android offers **Network Security Configuration** for applicable use cases, supporting host SPKI pins and environment-specific trust policies. Exact behavior depends on Android version, networking stack, and whether the app uses the platform configuration.

### 8.1. Illustrative XML Structure Only

~~~xml
<!-- ILLUSTRATIVE ONLY, NOT A DEPLOYABLE CONFIG FILE.
     Replace placeholders with valid Base64(SHA256(DER(SPKI))) after review. -->
<network-security-config>
  <domain-config cleartextTrafficPermitted="false">
    <domain includeSubdomains="false">api.example.test</domain>
    <pin-set>
      <pin digest="SHA-256">PRIMARY_SPKI_SHA256_BASE64</pin>
      <pin digest="SHA-256">BACKUP_SPKI_SHA256_BASE64</pin>
    </pin-set>
  </domain-config>
</network-security-config>
~~~

**Placeholders are not valid Base64 deployment values.** In real projects, integrate properly with the app and manifest, populate pins from verified public-key data, combine with approved default/custom trust anchors, and test thoroughly. Never copy this XML into production.

Notes:

- `includeSubdomains="false"` states intent not to propagate pins across subdomains; verify exact framework semantics.
- Some **debug trust anchor** configurations alter pinning enforcement; never equate debug behavior with release builds.
- Android apps may use third-party HTTP libraries or native stacks that do not honor XML settings automatically.
- Pinning may also exist in **OkHttp/HTTP clients or SDKs**; avoid conflicting pin sets and unpinned bypass connections.
- Never implement a `HostnameVerifier` returning `true` for all hosts or a `TrustManager` trusting all certificates to “fix” pin errors.

### 8.2. Environment and Build Considerations

Release, debug, staging, and production builds may hit different endpoints/certs. Recommended practices:

1. Use separate staging domains/PKI or explicit build-variant configs.
2. Never ship production private keys or secrets in repos or clients.
3. Test actual release binaries with production-like trust policies, not only debug emulators.
4. Cover Android versions, HTTP stacks, IPv4/IPv6, and Wi-Fi/cellular proxies in your test matrix.
5. Ensure app updates can roll out **before** backend key rotations.

## 9. Pinning on iOS, Desktop, and Managed Devices

On iOS/macOS, apps can use system security/trust evaluation APIs and framework pinning features. When implementing networking delegates, it is critical to **preserve full platform peer validation** and then add host-scoped pin verification.

### 9.1. Avoid Writing Custom Trust Handlers Incorrectly

A common anti-pattern:

~~~text
If SHA256(cert) == EXPECTED_PIN:
    accept server
Else:
    reject
~~~

This logic is **insufficient**: it omits checking whether the certificate matches the hostname, is unexpired, chains to a trusted CA, permits server authentication, and whether the server proved private-key possession. Proper platform trust APIs must also handle redirects, SNI, host changes, and session reuse.

Conceptually sound design:

~~~text
1. Determine target hostname the app intends to connect to.
2. Invoke standard platform trust/hostname evaluation.
3. If trust evaluation FAILS -> reject, no fallback.
4. If hostname is within pinning scope:
     - extract public-key data/SPKI of the relevant certificate in
       the evaluated chain per library semantics;
     - compare fingerprint against active pin set for that hostname;
     - mismatch -> reject.
5. If both PASS -> proceed with TLS connection; API enforces AuthN/AuthZ.
~~~

**Do not roll your own X.509 path validation or TLS handshake** when the platform provides vetted APIs. Review framework usage and write automated negative tests.

### 9.2. IoT and Non-Updatable Clients

IoT devices or appliances with hard-to-update firmware risk fleet-wide lockouts on key/cert rotation. If considering pinning for long-lived devices:

- Define firmware lifecycles and an update recovery path even if the primary API fails.
- Include pre-planned backup pins, secure boot, and signed updates if supported.
- Distinguish root trust store, vendor CA, and leaf pin; avoid hardcoding a soon-expiring leaf cert with no recovery mechanism.
- Test certificate renewal, real-time clocks, CA expiration, and recovery after long offline periods.
- Never use pinning to mask a device **skipping certificate validation**.

## 10. Verifying SPKI Fingerprints in a Lab

The commands below inspect **public certificates approved for testing by the organization/lab**, never reading private keys. Never run tools against unauthorized systems.

### 10.1. Inspecting a Certificate Before Computing Pins

~~~bash
# Read an existing lab PEM certificate file.
openssl x509 -in /path/to/lab-server-cert.pem -noout -text

# Print SHA-256 fingerprint of the ENTIRE certificate; this is NOT an SPKI pin.
openssl x509 -in /path/to/lab-server-cert.pem -noout -fingerprint -sha256
~~~

Review SAN, issuer, validity, public-key algorithm, and expected chain. **Never use whole-cert fingerprints in place of SPKI hashes** when the design specifies public-key pinning.

### 10.2. Generating a SHA-256 Fingerprint of DER-Encoded SPKI

~~~bash
# Bash/OpenSSL example for a lab certificate:
# x509 -pubkey: extracts PUBLIC KEY (PEM SPKI) from the certificate.
# pkey -pubin -outform DER: converts public key/SPKI to DER.
# dgst -sha256 -binary: computes 32-byte binary SHA-256 digest.
# base64 -A: encodes those 32 bytes as single-line Base64.
openssl x509 -in /path/to/lab-server-cert.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256 -binary \
  | openssl base64 -A
~~~

Paths are placeholders; the command **only works when given an actual certificate file** and an OpenSSL version supporting these flags. In PowerShell 5.1, Bash `\` line continuations differ; write pipelines on a single line if needed.

Notes:

- This generates only a **public-key fingerprint**, not a private key.
- A renewed certificate using the same key yields the **same SPKI pin**.
- Computing a pin from a certificate downloaded over an **unverified connection** and embedding it into an app can **pin an attacker's key**. Certificate/key provenance must be verified out-of-band or via secure PKI/CI workflows before release.
- Verify chain/hostname and check the cert matching **actual TLS termination**. Never compute pins from the origin cert if the app connects to a CDN edge.

### 10.3. Observing an Authorized TLS Endpoint

~~~bash
# Lab server on localhost must exist and serve an appropriate certificate.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-root-ca.pem \
  -showcerts
~~~

`-servername` sets SNI; `-verify_hostname` checks target name; `-verify_return_error` fails on validation errors; `-CAfile` points to the **lab-approved trust anchor**. Without a running lab server or valid cert/CA, this example naturally reports an error.

**`openssl s_client` alone does not prove app pinning is enabled:** it tests TLS/PKI as OpenSSL sees it, not the pinning logic inside your app. To prove pinning, test **the actual app binary and its TLS stack** against controlled keys/certs.

### 10.4. Lab Evidence to Record

| Field | Illustrative Example | Purpose |
|---|---|---|
| Hostname | `api.example.test` | Defines pin scope |
| TLS peer | Lab reverse proxy | Identifies TLS termination point |
| Certificate validation | PASS per lab trust store | Independent PKI requirement |
| Leaf SPKI SHA-256 | `<BASE64_32_BYTE_DIGEST>` | Verified primary pin |
| Backup SPKI SHA-256 | `<BASE64_32_BYTE_DIGEST_BACKUP>` | Verifies rotation path |
| Client build | `mobile-release-candidate` | Build enforcing pins |
| Pin check result | MATCH / MISMATCH | Separates pin faults from trust faults |
| Region / transport | Lab site, TCP/TLS or QUIC if supported | Catches TLS endpoints serving different keys |

Values above are placeholders, **not real fingerprints**. When sharing evidence, omit session secrets and private keys. Public-key fingerprints are less sensitive than private keys, yet infrastructure mappings and endpoint lists still require proper access controls.

## 11. How Does Certificate Pinning Relate to Other Controls?

### 11.1. PKI Trust, CT, HSTS, and Pinning

| Control | Mechanism | Does Pinning Replace It? |
|---|---|---|
| **TLS certificate validation** | Checks chain, hostname, validity, policy | **No**; must remain enabled |
| **Certificate Transparency** | Aids detection/monitoring of issued public certs | No; CT does not prove a key is in the app's pin set |
| **CAA DNS record** | Signals which CAs may issue for a domain per CA rules | No; does not enforce per-session TLS client checks |
| **HSTS** | Directs browsers to use HTTPS per policy | No; different enforcement layer |
| **DNSSEC** | Authenticates DNS records within signing/validation scope | No; DNSSEC does not authenticate TLS peers |
| **mTLS** | Server validates client cert and client validates server | Can complement server pinning, not equivalent |
| **WAF / API auth** | Validates requests, identities/authorization, and behavior | No; right TLS peer does not ensure data permissions |
| **Private networking / VPN** | Restricts and protects network paths per policy | No; private paths still require peer identity |
| **Endpoint security / MDM** | Protects clients, trust settings, and app lifecycle | No; pinning cannot save a compromised endpoint |

**CAA and CT** strengthen certificate governance but do not act as an “instant client block for every misissued certificate.” Upon detecting misissuance, investigate, contact the CA, rotate/revoke, and assess impact.

### 11.2. Certificate Pinning in 802.1X/EAP-TLS and Wi-Fi

In Enterprise Wi-Fi, clients must verify the **EAP/RADIUS server certificate** against profile, CA, and expected server name—vital against rogue APs/AAA servers. Some platforms support additional CA/server pinning in managed profiles.

Do not copy an **HTTP certificate pinning** pattern blindly onto 802.1X: supplicants, EAP methods, certificate trust, and profiles follow distinct rules. The common principle is **never trusting any certificate just for matching an SSID**, and never skipping server identity validation.

### 11.3. Pinning Does Not Protect the Entire VPN/Cloud Path

If a mobile app pins `api.example.test`, that applies solely to **connections from the app to that TLS endpoint**. Hops from VPN gateway to proxy, CDN to origin, or microservice A to B require separate **authentication/mTLS, firewalls, IAM, and service identities**.

When load balancers/ingress meshes swap keys, identify **which layer holds each pin**. One data flow may span three TLS sessions and three distinct certificate sets.

## 12. Common Implementation Risks and Pitfalls

| ID | Risk | Symptom | Prevention/Verification |
|---|---|---|---|
| P01 | **Pinning one leaf cert directly** | Cert renewal causes outage even with same key | Prefer SPKI and backup pins per threat model |
| P02 | **Pinning a broad public root** | Assumed misissuance defense yet accepted scope stays large | Assess trust surface vs. leaf/intermediate SPKI |
| P03 | **No backup key** | Emergency rotation locks out existing apps | Pre-provision backups; plan fleet rollout |
| P04 | **Skipping cert/hostname validation** | Pin matches yet connection lacks proper auth | Standard trust evaluation + pin as added check |
| P05 | **Fetching pins over untrusted link** | Pins attacker's key instead of real service | Key provenance, review/approval, independent source |
| P06 | **CDN/PoP shift without key inventory** | Uneven failures in one region/IPv6/QUIC | Test matrix covering PoP, SNI, IPv4/IPv6, transport |
| P07 | **Pinning third-party SDKs** | Vendor rotates keys unannounced | Clear SLAs/ownership; avoid pinning unmanaged lifecycles |
| P08 | **Unprotected remote pin updates** | Attacker modifies pin set from config endpoint | Signed config, anti-rollback, trust bootstrap, audit |
| P09 | **Unmonitored pin expiration** | Team thinks pinning is active after enforcement lapsed | Track pin status per build and expiration policy |
| P10 | **TLS inspection conflicts** | App breaks inside corporate networks | Policy domain exemptions/architecture review, not disabling validation |
| P11 | **Debug vs. release divergence** | Debug PASSES yet production FAILS | Test release binaries with production trust anchors |
| P12 | **Pinned cert/private key compromised** | Attacker holds pinned key; pin doesn't block | Incident response, rotate/revoke, fallback plan |
| P13 | **No client update path** | Offline apps locked out permanently on rotation | Signed update channel, supported-version policy |
| P14 | **Uncontrolled TOFU pinning** | First connection hijacked into malicious pin | Secure provisioning/bootstrap and provenance |
| P15 | **Using pins alone to auth API clients** | Valid client accesses wrong tenant | OAuth/mTLS where suitable; app-level AuthN/AuthZ |
| P16 | **Poorly categorized error logs** | Every TLS fault labeled “pinning failed” | Separate network, DNS, PKI, pin mismatch, app auth |
| P17 | **Rolling back to a compromised key** | Restores availability while reopening severe risk | Emergency key-compromise runbook; no blind rollback |
| P18 | **Overlapping pins across HTTP stacks** | Secondary SDK bypasses pins or two policies clash | Inventory all libraries and TLS connection paths |

### 12.1. Dreaded Failure Mode: “The App Cannot Heal Itself”

An app failing a pin check loses access to config or update APIs if they share the same host/pin. That creates a deadlock:

~~~mermaid
flowchart TD
    A["Server rotates key to K2"] --> B["Old client pins only K1"]
    B --> C["TLS to API fails"]
    C --> D["Client tries fetching new pin from same API"]
    D --> E["Cannot connect to download fix"]
    E --> F["Needs independent update channel or pre-staged recovery"]
~~~

Therefore **app/pin update channels must be designed upfront**, never relying on an HTTPS response from the very endpoint the client can no longer validate.

## 13. Monitoring, Errors, and Incident Response

### 13.1. Classifying Errors by Layer

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| DNS lookup fails | Resolver, split DNS, DNSSEC, connectivity | QNAME/RCODE, resolver path, network logs |
| TCP/TLS fails to connect | Firewall, routing, proxy, server down, QUIC vs. TCP | Connection errors, gateway/edge telemetry |
| Chain/SAN/time validation error | CA, hostname, expired/not-yet-valid cert | TLS library verify reason, cert metadata |
| **Pin mismatch** after PKI pass | Key/CDN/PoP changed, wrong pin policy, TLS endpoint tampering | Actual fingerprint, build pin set, endpoint identity |
| Failures limited to one region | PoP serving a different cert/key | Region, SNI, IPv4/IPv6, transport, edge changes |
| Failures limited to old app versions | Pin set outdated, missing backup pin | Client version/adoption and key rollout timeline |
| TLS PASSES yet API returns 401/403 | App authentication/authorization | App/API logs, token, role, resource policy |
| Corporate TLS inspection breaks app | Proxy presents certificate outside pin set | Approved trust/inspection policy and network path |

### 13.2. Essential Telemetry

- App version/build, platform/OS version, HTTP stack, **pin policy version**.
- Pinned hostname, pin type (leaf SPKI/intermediate/whole cert), with **PKI validation** and **pin match** results logged separately.
- Error type, timestamp, region/PoP if known, TCP/TLS vs. QUIC/HTTP3 transport.
- Certificate expiration/key rotation events from CA/CDN/edge.
- Connection success rate, latency, login/transaction completion, offline client counts, un-updated devices.
- Audit trail for pin config changes, code reviews, signed releases, and approved rollback lists.

Never log raw private keys, access tokens, or full TLS secrets in telemetry. Public-key fingerprints may be logged per policy, yet **internal hostnames, device details, and locations** can still be sensitive—control retention, access, and exports.

### 13.3. Runbook for Sudden Pin Mismatch Spikes

1. **Confirm scope:** which app builds, hostnames, regions/PoPs, failure rates, and business impact.
2. **Isolate cause:** is chain/SAN/expiry failing, or did PKI PASS before pin mismatch? Do not label all TLS errors as pin errors.
3. **Correlate changes:** cert deployments, rekeys, CA migrations, CDN configs, proxy inspection, app releases, and signed pin policies.
4. **Verify provenance of new key:** contact PKI/CDN owners and verify key identity over trusted out-of-band channels—never learn keys from suspected tampered traffic.
5. **Execute approved action:** rely on pre-shipped backup pins, roll back endpoint **only if old key is uncompromised**, or push client updates via an independent secure channel.
6. **Monitor recovery:** pin match rates, login/transaction SLOs, long-offline clients; document timeline, owners, and rollback choices.
7. **Post-incident review:** adjust rotation calendars, alerts, contingencies, and test any overlooked edge/TLS stacks.

If **private key compromise** is suspected, never default to rolling back to the old key just for availability; coordinate with security incident response for proper replacement and revocation.

## 14. Testing Pinning with a Positive/Negative Matrix

Run tests only in **labs or authorized environments**, using certificates and key pairs you manage. Never attack real users or intercept live traffic to validate pinning.

| ID | Scenario | Expectation | Evidence |
|---|---|---|---|
| T01 | Valid cert, pinned SPKI=K1 | PASS | PKI PASS, pin match, request succeeds |
| T02 | Valid cert, pinned backup SPKI=K2 | PASS | Matches backup pin, API works |
| T03 | Valid cert, unpinned SPKI=K3 | **FAIL pin** | PKI PASSES yet pin mismatches |
| T04 | Untrusted self-signed cert, SPKI=K1 | **FAIL PKI** | Pin does not bypass trust validation |
| T05 | Valid chain, hostname misses SAN, SPKI=K1 | **FAIL hostname** | Verification error |
| T06 | Expired cert, SPKI=K1 | **FAIL validity** | Certificate validation error |
| T07 | Renew leaf cert keeping K1 | SPKI pin still PASSES if chain/hostname valid | Compare old/new certs and SPKI |
| T08 | Renew and rekey K1→K2 | PASSES when backup pin pre-shipped | Release version, pin set, edge key |
| T09 | Switch intermediate CA, keep leaf key K1 | Leaf SPKI pin may PASS; review CA pins | Chain and pin semantics |
| T10 | Roll out K2 at PoP A, K1 at PoP B | Both PASS during migration window | PoP/client sampling, canary SLO |
| T11 | App uses IPv6/QUIC | Pin policy applies to actual TLS endpoint | HTTP stack and transport-specific tests |
| T12 | App uses secondary HTTP client/SDK | Does not route through unpinned bypass path | HTTP stack inventory + tests |
| T13 | TLS inspection proxy with private CA | Reject/allow behavior matches approved policy | Proxy routing, pin/PKI reason |
| T14 | Client offline 90 days returns | Not locked out if supported version and valid pin plan | Reconnect test, rotation timeline |
| T15 | SAN change/redirect to another host | Pin applies strictly per domain policy; hostname checks hold | Redirect + host/chain checks |
| T16 | Debug vs. release builds | Release enforces pins per policy | Release-like device test |
| T17 | Pin policy expiration | Behavior understood, monitored, approved | Platform-specific test + telemetry |
| T18 | Backend API returns 403 after TLS PASS | Not misclassified as pin failure | App AuthZ logs |
| T19 | Misissued cert passes PKI with key K3 | App rejects via pin | Controlled misissuance simulation in lab |
| T20 | Key K1 replaced due to compromise | Recovery avoids blind rollback to K1 | Incident runbook and recovery plan |

**Important:** cases T03/T04/T05/T06 isolate **pin checking** from **PKI/hostname checking**. If an implementation accepts an untrusted cert just because SPKI matches, pinning is being misused as an absolute trust bypass.

## 15. Design Exercise: Mobile App Behind a CDN

**Hypothetical scenario:** an enterprise deploys a mobile app calling `api.example.test` via a CDN. The company controls the origin API, while the CDN uses two TLS endpoints with distinct keys across two regions. Current state:

| Component | State |
|---|---|
| Mobile app v2.0 | Hardcodes a single leaf SPKI pin **K1** |
| CDN Region A | Valid cert, leaf SPKI **K1** |
| CDN Region B | Valid cert, leaf SPKI **K2** |
| Origin backend | Cert/key **K3**, never directly seen by mobile clients |
| CDN rotation schedule | Planned key change in Region A to **K4** |
| Users | Subset of devices stay offline for weeks/months |
| Enterprise customer proxy | Performs TLS inspection using a private CA |
| Release pipeline | App store delivery, signed app updates |

### Questions

1. Why can app 2.0 connect in Region A yet fail in Region B even though both certificates pass PKI?
2. Should you embed origin pin K3 in the mobile app to fix this?
3. Switching from whole-leaf cert fingerprint to leaf SPKI pin: which changes reduce outage risk, and which still break pins?
4. Propose a rotation roadmap for K1/K2/K4 ahead of the CDN key change.
5. If the app also embeds a telemetry SDK with a separate HTTP stack, what must be tested?
6. How does the customer's inspection proxy affect behavior, and how do you distinguish a **policy conflict** from a spoofed certificate?
7. If key K1 is leaked, should you roll back to K1 to save un-updated users?
8. Does valid cert + pin match prove the API enforces tenant authorization properly?

### Solution Hints

- App 2.0 **accepts only K1**, so hitting a TLS endpoint serving K2 yields a **pin mismatch** despite valid chain/hostname. Test every PoP/IPv4/IPv6/TCP/QUIC path matching real traffic distribution.
- The mobile app sees the **CDN edge certificate**, never origin K3 in the first TLS leg; pinning K3 will not help.
- SPKI pins survive cert renewals **keeping the same public key**; rekeys to K2/K4 still require new pins. Whole-certificate pins break even when reissuing with the old key.
- Before rotating: ship a client accepting **K1, K2, K4** within reviewed scope; track adoption and pin mismatches, canary, then expand key rollout. Revisit necessity of each pin, CDN lifecycle SLAs, and legacy client support policies.
- Different HTTP stacks/SDKs may bypass the main pinning policy; inventory and test each HTTPS flow independently. An inspection proxy swaps the client-visible cert and will be rejected per pin policy; never “fix” by disabling validation unconditionally.
- If K1 is compromised, **never roll back blindly**; follow the security incident runbook, secure update channel, user comms, and key replacement/revocation. Finally, **API AuthN/AuthZ remains independent** of TLS pinning.

## 16. Long-Term Operable Deployment Process

### Step 1 — Define Risk Level and Objective

Document assets, data, client types, adversaries, and path control points. Demonstrate why **standard PKI/hostname validation, HSTS/CT, CA controls, and current app security** are insufficient under your threat model. If you cannot justify the gain, consider **not pinning**.

### Step 2 — Inventory TLS Endpoints and Key Ownership

Record domains, CDNs/edges/LBs, regions, SNIs, IPv4/IPv6, QUIC/TCP, public certificate issuers, key custodians, and rotation authorities. Account for failover systems, disaster recovery, and third-party SDK hosts.

### Step 3 — Pick Pin Type Based on Risk

Choose leaf SPKI, intermediate SPKI, or an alternative based on **trust-surface reduction and key lifecycle**. Avoid broad root CA pins without clear value; avoid whole-cert pins on auto-renewing services without matching app update pipelines.

### Step 4 — Protect Pin Sources and Updates

Derive fingerprints from provenance-verified certs/keys; enforce code review, signed releases, and config diff checks. Backup pins must exist **before** rotation, with private keys secured. Remote updates, if used, must be **authenticated, tamper-resistant, and anti-rollback protected**.

### Step 5 — Preserve Normal Validation

Never override TLS trust/hostname checks to accept arbitrary certificates. On pin mismatch, fail closed per design—**never silently fall back to HTTP or unpinned mode**.

### Step 6 — Canary and Negative Tests

Run the full matrix: valid/unpinned cert, pinned/untrusted cert, wrong SAN, expired cert, backup key, CDN PoPs, release builds, offline clients, and proxy environments. Measure business SLO impact, not just “request was encrypted.”

### Step 7 — Monitor Fleet and Prepare for Incidents

Track app versions, un-updated client counts, pin check results, cert expirations, key rotation logs, and granular error classification. Establish emergency contacts across mobile, network/PKI, CDN vendor, and SOC. On key compromise, prioritize identity security and revocation over keeping the old key alive.

### Step 8 — Review Periodically and on Architecture Changes

Every CA change, cert automation change, CDN switch, API hostname edit, region addition, TLS stack upgrade, mobile runtime update, or vendor SDK addition requires reviewing pin policy. Retire obsolete pins and update runbooks; never leave **immutable years-old pins** unowned inside an app.

## 17. Certificate Pinning and Scope Limits Checklist

- [ ] Documented threat model proving why pinning is needed beyond standard TLS/PKI validation.
- [ ] Identified the real client-facing TLS termination point: CDN/WAF/LB vs. origin.
- [ ] Distinguished whole-certificate fingerprint, leaf SPKI, intermediate/root SPKI, and custom CA trust store.
- [ ] Prefer SPKI where renewals keep the same key while maintaining a key-rotation plan.
- [ ] Never equate overly broad root CA pinning with pinning the specific endpoint key.
- [ ] Preserve chain validation, SAN/hostname, validity, usage, and trust policies; pinning is an additive layer.
- [ ] Never enable HPKP headers on public websites as a new control.
- [ ] Never use pinning to replace HSTS, CT, CAA, DNSSEC, mTLS, firewalls, or AuthN/AuthZ.
- [ ] Verify pin provenance; never learn keys on first use over an untrusted connection without secure bootstrapping.
- [ ] Maintain primary and backup pins/keys, staging backups prior to rotation.
- [ ] Allow ample lead time for client update rollout and handling offline/un-updated fleets.
- [ ] Never reuse private keys excessively just to keep the same SPKI pin.
- [ ] Test rotation, CA/CDN migration, canary, rollback, and private-key compromise scenarios.
- [ ] Scope pin policies strictly by hostname, understanding wildcard/subdomain/redirect behavior.
- [ ] Test across all PoPs/regions, IPv4/IPv6, TCP/TLS, and QUIC/HTTP3 where applicable.
- [ ] Inspect all HTTP stacks, SDKs, proxies, and TLS libraries capable of opening separate connections.
- [ ] Clarify debug/staging vs. release trust/pin behavior; test real release binaries.
- [ ] Separate DNS/network, PKI, hostname, pin mismatch, and API AuthZ errors in logs.
- [ ] Define clear policy for corporate TLS inspection and proxies without unconditionally disabling validation.
- [ ] Ensure any remote pin update is authenticated, integrity-checked, tamper-resistant, and anti-rollback protected.
- [ ] Monitor client versions, pin expirations (if any), certificate expirations, and control coverage.
- [ ] Never log private keys, session secrets, or tokens in logs or app bundles.
- [ ] Maintain separate runbooks for routine pin outages and long-term key compromises.
- [ ] Be willing **not to pin** when operational outage risk outweighs proven security value.

**Takeaway:** **Certificate pinning adds no extra encryption and does not replace PKI.** It lets clients narrow **which certificates/public keys are accepted** for a hostname under specific threat models. Its protective value depends on **proper trust/hostname verification, tight pin scope, verified key provenance, and safe update/rotation execution**. Without backup pins and recovery plans, an identity-hardening mechanism can easily become **the cause of a total application outage**.
