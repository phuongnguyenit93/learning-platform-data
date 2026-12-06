# Keystores, Truststores, Private Keys, and Public Certificates

## 1. Why Does SOAP Integration Require Understanding Certificates and Keys?

A Java application using **Spring Web Services (Spring-WS)** sends a `SubmitOrderRequest` to a partner system over HTTPS. Both sides agree on a **contract-first** XSD/WSDL, generate JAXB classes, and configure `WebServiceTemplate`, a SOAP endpoint, SOAP Faults, and interceptors. In the integration environment, one of the following errors occurs:

- The client fails to connect over HTTPS: `PKIX path building failed`.
- The partner requires mutual TLS (mTLS), but the client cannot present a client certificate.
- The SOAP request includes `wsse:Security`, yet the server returns a Fault because it cannot verify the XML Signature.
- The server encrypts the SOAP response with an old certificate, preventing the client from decrypting it.
- A team member suggests sending the `client.p12` file containing the **private key** to the partner so they "can verify the signature".

The last scenario is critical: **the partner needs our public certificate, not our private key**. The other errors usually stem from confusing **our own identity**, **identities we trust**, **TLS transport**, and **WS-Security message-level** security.

This lesson belongs to the **Certificates and Keys** chapter of the `SPRING_WEB_SERVICES` module. The goal is to apply PKI, Java keystore/truststore, and X.509 concepts to safely configure SOAP connectivity and XML security in a reliable enterprise system. The topic focuses on **private keys, public keys, certificates, keystores, truststores, and the relationships between them**; the Spring-WS implementation examples are only intended to connect these concepts to real-world projects.

### After this lesson, you will be able to

1. Explain the different roles of a private key, a public key, and an X.509 certificate.
2. Distinguish between a **keystore holding your own identity** and a **truststore defining the identities/certificates you accept**.
3. Distinguish between a certificate, a certificate chain, a CA/root trust anchor, and hostname identity verification.
4. Safely inspect and create PKCS#12/JKS examples using `keytool`; inspect public certificates with `openssl` without exporting the private key.
5. Understand one-way HTTPS, two-way mTLS, WS-Security Signature, and XML Encryption flows.
6. Use Java `KeyStore`, `KeyManagerFactory`, `TrustManagerFactory`, and `SSLContext` to represent identity and trust separately.
7. Diagnose errors related to aliases, passwords, chains, trust, certificate validity, hostnames, Extended Key Usage, and algorithms.
8. Plan issuance, public certificate distribution, rotation/revocation, testing, and private key protection in Spring-WS production systems.

## 2. Four Foundational Concepts: Private Key, Public Key, Certificate, Trust

### 2.1. Asymmetric Key Pair

A **key pair** consists of:

- **Private key**: kept secret and protected by the owner; can be used to create a digital signature or decrypt a session key wrapped for the recipient, depending on the algorithm and purpose.
- **Public key**: can be shared; used to verify a signature created by the corresponding private key, or to encrypt/establish a key for the holder of the private key, depending on the algorithm.

```mermaid
flowchart LR
    A["Private key: held only by the owner"] -->|"Sign data"| S["Digital signature"]
    P["Corresponding public key"] -->|"Verify"| V["Verify signature"]
    S --> V
    E["Recipient's public key"] -->|"Encrypt/wrap key appropriately"| C["Ciphertext / wrapped key"]
    C -->|"Decrypt with recipient's private key"| D["Recovered data/key"]
```

**Important note:** Not every asymmetric algorithm supports both signing and encryption. For example, ECDSA is used for **signing/verification**, not directly for RSA-style public-key encryption. In XML Encryption, content is typically encrypted using a **symmetric content key**, and the content key is then protected/wrapped using an appropriate mechanism for the recipient's certificate.

### 2.2. An X.509 Certificate Is Not a Private Key

An **X.509 certificate** is a data structure digitally signed by an issuer, binding a public key to a subject/identity and specific usage constraints.

```text
X.509 Certificate
  Subject / SAN (certified identity)
  Issuer (who issued it)
  Serial Number
  Validity (notBefore, notAfter)
  Subject Public Key Info (public key + algorithm)
  Key Usage / Extended Key Usage
  Basic Constraints / SKI / AKI ...
  Signature Algorithm
  Issuer's digital signature

Does not contain the subject's private key.
```

A `.cer`/`.crt`/`.pem` file containing only a certificate can be sent to a partner following standard procedures. Conversely, a `.p12`/`.pfx` file can contain both the **private key** and the certificate chain; it must never be shared casually with a partner.

### 2.3. The Difference Between Knowing a Public Key and Trusting a Public Key

Anyone can generate a key pair and a self-signed certificate:

```text
Attacker generates a key pair
  -> creates certificate Subject=CN=partner.example.org
  -> sends this certificate to the client
```

A certificate carrying the right name is **not enough** to prove it belongs to the partner. The client must validate the chain/trust anchor, certificate validity, key usages, endpoint identity (e.g., SAN matching the hostname), and relevant policies.

**A certificate merely claims an identity; a trust decision determines whether that certificate is accepted for a specific role.**

### 2.4. Two Operations You Must Not Confuse

| Operation | Key used to perform | Key used to verify/read |
| --- | --- | --- |
| Create a digital signature | **Signer's private key** | Signer's public key to **verify** |
| Encrypt data for a partner | **Recipient's** public key / key agreement mechanism | Recipient's private key to decrypt/recover the key |
| TLS server authentication | Server proves possession of private key during handshake | Client uses public certificate + trust/hostname checks |
| mTLS client authentication | Client proves possession of private key during handshake | Server verifies client certificate/chain per policy |
| WS-Security SOAP signature | Sender's private key | Recipient has matching public certificate/trust |
| WS-Security SOAP encryption | Sender uses recipient's public certificate to protect content key | Recipient's private key to decrypt |

**Do not send a private key so a partner can "verify" a signature.** Only the public certificate or public key per contract, along with trust validation, is needed.

## 3. What Is a Keystore? What Is a Truststore?

In Java, `java.security.KeyStore` is an **abstract API and container format** for holding keys and certificates. The terms "keystore" and "truststore" usually describe **usage roles**, not two magical file types.

### 3.1. Keystore: The Identity Owned by the System

An **identity keystore** used by a SOAP client or server might contain:

```text
orders-client.p12     (PKCS12)
└── alias: orders-client
    ├── PrivateKeyEntry
    │   └── private key (secret, protected)
    └── certificate chain
        ├── client leaf certificate
        └── intermediate CA certificates
```

The application loads the private key via a **key manager** or crypto provider when it needs to:

- Prove client identity in mTLS.
- Sign a SOAP request with WS-Security XML Signature.
- Decrypt a SOAP message encrypted for the client.

The server also has its own keystore for HTTPS/mTLS or signing SOAP responses. Never confuse **client** and **server** identities just because both use PKCS12.

### 3.2. Truststore: The Set of Accepted Certificates/CAs

Example:

```text
partner-trust.p12     (PKCS12)
├── alias: partner-root-ca
│   └── trustedCertEntry: root CA certificate
└── alias: partner-intermediate-or-pin
    └── trustedCertEntry (when policy permits)
```

A truststore typically holds **CA certificates acting as trust anchors** or specific certificates that the system is configured to trust. It is used for:

- Client verification of a partner's HTTPS server certificate.
- Server verification of client certificates in mTLS.
- A WS-Security verifier looking up configured trust anchors or known recipient-signer certificates.

**A truststore is not for "storing a partner's private key".** The verifier only needs the public certificate/CA and trust policy; the private key must remain with the identity owner.

### 3.3. Direct Comparison

| Question | Identity keystore | Truststore |
| --- | --- | --- |
| Purpose | Who am I, which private keys do I have? | Which CAs/certificates do I trust? |
| Typical contents | `PrivateKeyEntry` + certificate chain | `trustedCertEntry` of CAs/certificates |
| Consumer | `KeyManagerFactory`; WS-Security signer/decryptor | `TrustManagerFactory`; signature verifier/trust provider |
| Private key required? | Yes, for signing, mTLS client/server, or decryption | No |
| Owner | The identity holder | The party making the trust decision |
| Can both use PKCS12? | Yes | Yes |
| What is the alias used for? | Selecting an identity/key entry | Naming a certificate/trust anchor |
| Common misconfiguration | No suitable client certificate; cannot recover key | PKIX path building failed; untrusted issuer |

### 3.4. Keystore and Truststore Are Roles, Not Mandatory Physical Boundaries

A single PKCS12 file can hold multiple entry types and technically can be used for both identity and trust. However, for enterprise applications, you should **separate the two roles** in order to:

- Maintain separate read/write permissions and rotation procedures.
- Reduce the risk of misusing a private key or granting unintended trust.
- Provision only the certificates required under the principle of least privilege.
- Isolate secrets per integration, tenant, or environment.

Do not rely on `.jks`/`.p12` file extensions to conclude whether a file contains a private key; inspect the actual entry types.

### 3.5. Do Not Equate Password with Trust

A store password can protect store integrity and/or key material depending on the format/provider. A key password can protect a private-key entry. However, **knowing the password does not mean the certificates inside are trustworthy**, and **a valid certificate does not keep a private key safe if the file is leaked**.

## 4. In HTTPS, mTLS, and WS-Security, Who Holds What?

### 4.1. Standard HTTPS (Server Authentication)

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as HTTPS SOAP server
    C->>S: TLS ClientHello
    S-->>C: Certificate chain + TLS handshake proof
    Note over C: Truststore/TrustManager verifies chain + identity
    C->>S: TLS handshake complete
    C->>S: HTTP POST SOAP Envelope (TLS channel)
    S-->>C: SOAP response/Fault (TLS channel)
```

The server uses its **private key + server certificate chain** to prove its TLS identity. The client needs **trust anchors and hostname verification** to verify the server. In one-way HTTPS, the client does not necessarily need a client-certificate keystore.

### 4.2. Mutual TLS (Both Sides Have Identities)

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as HTTPS SOAP server
    C->>S: TLS ClientHello
    S-->>C: Server certificate chain
    Note over C: Validate server chain + hostname
    S-->>C: Client certificate request
    C-->>S: Client certificate chain + proof of private key
    Note over S: Validate client chain + policy
    C->>S: SOAP request over authenticated TLS channel
    S-->>C: SOAP response/Fault
```

At this point:

- The SOAP **client** has an identity keystore containing its private key and client certificate.
- The SOAP **client** has a truststore to verify the server certificate.
- The SOAP **server** has a server keystore containing its private key and server certificate.
- The SOAP **server** has a truststore/validation policy to verify client certificates.

**mTLS does not automatically authorize** an identity to invoke `CancelOrder` on a specific resource. The server still needs to map the certificate identity to a principal and enforce authorization independently.

### 4.3. WS-Security SOAP Signature

At the message layer, the sender can sign XML (typically the SOAP Body, Timestamp, and headers specified by policy). Example:

```text
Sender's private key
  -> creates XML Signature over designated parts
  -> SOAP Header <wsse:Security>...
  -> sends SOAP over HTTP(S)

Recipient:
  -> retrieves signer public certificate / key identifier
  -> verifies cryptographic signature
  -> verifies trust + identity + signed parts + timestamps/replay policy
  -> only then dispatches to business endpoint
```

A mathematically valid signature only proves the message matches the corresponding private key; **trust, authorization, signed-parts coverage, and replay protection still need to be checked**.

### 4.4. WS-Security SOAP Encryption

The sender uses the **recipient's public certificate** to encrypt/wrap a symmetric content key according to the profile. The recipient uses **its own private key** to decrypt. The signer certificate and the encryption recipient certificate may differ; never assume they are always the same certificate.

### 4.5. Layers Do Not Replace Each Other

| Mechanism | Primary protection | Does not automatically guarantee |
| --- | --- | --- |
| TLS | Transport channel, endpoint identity per trust | SOAP Body unchanged after TLS termination, WS-A signed parts |
| mTLS | Both peers prove identity at TLS | Business authorization or SOAP XML Signature |
| WS-Security Signature | Integrity/authenticity of signed XML parts | HTTPS hostname, unsigned headers |
| WS-Security Encryption | Confidentiality of encrypted XML parts | Sender authentication from encrypted content alone |
| XSD validation | Valid XML contract | Signature/trust/certificate validity |
| Keystore/truststore | Key material and anchors for the above mechanisms | Application policies being automatically secure |

Do not "put the partner's private key into your truststore for convenience"; and do not assume HTTPS satisfies a WS-Security policy if the partner requires message signing/encryption.

## 5. X.509 Certificate: Fields You Must Read Before Trusting

A public X.509 certificate is not merely a file containing a public key. Key fields govern **identity, key usage permissions, validity period, and chain**.

| Attribute | Meaning | Common checks |
| --- | --- | --- |
| `Subject` | Certified identity | Matches the right entity per policy, not just CN |
| `Subject Alternative Name (SAN)` | Bound DNS names/IP addresses/URIs | HTTPS hostname matches SAN per verification rules |
| `Issuer` | CA/issuer that signed the certificate | Chains to a trusted anchor? |
| `Not Before / Not After` | Validity period | Machine clock, expired/not-yet-valid |
| `Serial Number` | Certificate identifier scoped to the issuer | Look up revocation events, manage rotation |
| `Public Key / Algorithm` | Algorithm and public key | Supported by policy/TLS/WS-Security profile? |
| `Key Usage (KU)` | Cryptographic purpose | E.g., digitalSignature appropriate for signing |
| `Extended Key Usage (EKU)` | Application role | `serverAuth`, `clientAuth` per profile |
| `Basic Constraints` | CA vs end-entity, path length | Do not treat a regular leaf as a CA |
| `Subject Key Identifier (SKI)` | Helps link keys/issuers | Useful for chain building and key identifiers |
| `Authority Key Identifier (AKI)` | Reference to the issuer key | Assists chain building |
| Signature Algorithm | How the issuer signed the certificate | Does not use policy-forbidden algorithms |
| SHA-256 fingerprint | Digest of the certificate bytes | Cross-checked **out-of-band** when exchanging certificates |

### 5.1. SAN Matters More Than Display CN During HTTPS Verification

Suppose a SOAP client connects to:

```text
https://soap.partner.example.org/integration/orders
```

The server presents a certificate:

```text
Subject: CN=old-host.partner.example.org
Subject Alternative Name:
  DNS:api.partner.example.org
```

The certificate **does not automatically become valid for `soap.partner.example.org`** simply because it was issued by the same company or a trusted CA. HTTPS hostname verification checks endpoint identity against SAN/policy; you need a certificate with the right identity or must fix the URI to an approved endpoint.

Do not "quick-fix" this with a `HostnameVerifier` that always returns `true`. Doing so bypasses server identity verification and opens the door to man-in-the-middle attacks.

### 5.2. Certificate Time Validity and Clock Skew

A certificate with `Not Before` set to tomorrow is not yet valid today, even with a valid chain. A certificate that expired yesterday is also untrusted under default validation. Check UTC/time synchronization across client, proxy, and server; do not fix this by disabling certificate expiration checks.

### 5.3. Key Usage and Extended Key Usage

A CA can issue certificates for different purposes:

- TLS server: typically involves `serverAuth`.
- TLS client authentication: typically involves `clientAuth`.
- XML Signature: requires appropriate key algorithm/usage (e.g., `digitalSignature`) along with WS-Security/WSS4J policy.
- XML Encryption: requires a certificate/key algorithm compatible with the agreed key transport/agreement mechanism.

Do not assume a certificate with `clientAuth` is automatically accepted by a partner as a SOAP message-signing identity or vice versa. **Accepted purposes depend on the profile and validator.**

### 5.4. Serial, Fingerprint, and Alias Are Different

```text
alias       = orders-client           (entry name inside a KeyStore)
subject     = CN=orders-client.dev... (identity inside the certificate)
serial      = 49A03...               (issuer-scoped identifier)
fingerprint = SHA-256 of certificate bytes
messageId   = WS-Addressing ID of an individual SOAP message
```

These values **do not substitute for one another**:

- An alias does not go on the wire as a TLS identity.
- A fingerprint changes when a certificate is re-issued, even with the same private/public key in some workflows.
- A WS-Addressing MessageID is not a certificate identity.
- Subject/SAN does not prove a certificate is trusted until the chain is validated.

## 6. Certificate Chain: Leaf, Intermediate CA, and Trust Anchor

A simple PKI chain:

```mermaid
flowchart TD
    R["Root CA certificate\nTrust anchor in truststore"] --> I["Intermediate CA certificate"]
    I --> L["Leaf certificate\nSOAP server / client / SOAP signer"]
    L --> K["Leaf public key"]
    L -.->|"Corresponding private key held privately by subject"| P["Identity keystore / HSM"]
```

In essence, each certificate is signed by its issuer. The verifier builds and validates a **certification path** from the leaf through intermediate(s) to a configured **trust anchor**.

### 6.1. Which Certificate Chain Does the Server Usually Send?

In TLS, the server typically sends the **leaf certificate** and the intermediate certificates needed for the client to build the chain. The Root CA certificate is usually already in the client's truststore, so it is **not required** to be sent in the handshake.

A common issue:

```text
Client truststore:
  Root CA: present

Server sends:
  Leaf certificate: present
  Intermediate CA: missing

Result:
  PKIX path building failed
```

Do not resolve this by trusting all certificates. Fix the chain on the server side or supply the intermediate from a valid, policy-verified source.

### 6.2. What Does Trusting a Root CA Mean?

Trusting a root CA can cause the validator to accept many valid certificates issued by that root and its qualifying subordinate CAs, **not just a single partner's certificate**. Therefore:

- For public WebPKI, many systems use the runtime/platform standard truststore.
- For private PKI, add **only the exact CA** approved by your organization.
- For a partner-specific truststore, consider CA scope and additional peer identity constraints.
- Do not import an unverified root/intermediate just to make a PKIX error disappear.

### 6.3. Trusting a Leaf Directly and Certificate Pinning

A truststore can treat a specific leaf certificate as a trust anchor, or an application can enforce its own pinning policy. This **narrows the trust scope in some cases**, but makes rotation fragile:

```text
Old partner leaf certificate -> trusted directly
Partner renews new leaf      -> fingerprint/public key changes
Client does not trust new    -> connection fails
```

If using pinning, plan for **backup pins and overlapping rotation**. Importing a leaf into a truststore does not mean full pinning per threat model is implemented, because how the trust manager builds paths and verifies peer identity still matters.

### 6.4. Certificate Revocation: CRL and OCSP

An unexpired certificate can still be revoked due to key compromise or status changes. Depending on policy:

- CRL: a list of revoked certificates.
- OCSP: querying the status of a certificate.
- Stapling/caching/soft-fail/hard-fail: depends on the TLS implementation and environment.

**Do not assume Java TLS or WS-Security always checks revocation according to policy just because a truststore is present.** You must configure and test revocation behavior for the JDK, trust manager, and WSS4J/Crypto provider in use.

### 6.5. Certificate Chain and Truststore Are Not a Business Permission List

A client cert issued by a trusted CA only proves identity under PKI. It does not automatically grant permission:

```text
CN=partner-A -> CancelOrder across all tenants
```

The application still needs to map the certificate identity to a principal, tenant, roles, and permissions per business policy. **Authentication and authorization are two independent steps.**

## 7. Common Formats: PKCS12, JKS, PEM, DER, PKCS11

| Format/Mechanism | Typically contains | Characteristics |
| --- | --- | --- |
| **PKCS#12** (`.p12`, `.pfx`) | Private key + certificate chain, sometimes trusted certificates | Common container for identity material; widely used in modern Java |
| **JKS** (`.jks`) | Java keystore entries | Traditional format, many legacy systems |
| **PEM** (`.pem`, `.crt`, `.key`) | Certificate, CSR, or private key depending on the `BEGIN...` label | Base64 text encoding with header/footer |
| **DER** (`.der`, `.cer`) | Binary-encoded X.509 certificate or key structure | Binary file; must inspect actual contents |
| **PKCS#8** | Private key structure | Can hold an encrypted or unencrypted private key |
| **PKCS#10 CSR** | Certificate Signing Request, public key + requested identity and proof-of-possession signature | Sent to CA to request a certificate; contains no private key |
| **PKCS#11** | Interface/token provider to an HSM or smart card | Keys may be non-exportable and signing occurs inside the HSM |

### 7.1. File Extensions Do Not Determine Secrecy

A PEM file can be a public certificate:

```text
-----BEGIN CERTIFICATE-----
... Base64 ...
-----END CERTIFICATE-----
```

But it can also be a private key:

```text
PEM header label: BEGIN PRIVATE KEY
... contents are secret private key material ...
PEM footer label: END PRIVATE KEY
```

Or an encrypted private key:

```text
PEM header label: BEGIN ENCRYPTED PRIVATE KEY
... encrypted private key material; still a secret ...
PEM footer label: END ENCRYPTED PRIVATE KEY
```

**Do not** rely on a filename like `partner.pem` to decide whether it can be emailed or committed to Git. Inspect the file contents, classify them, and handle them according to policy.

### 7.2. PKCS12 Is a Practical Choice for Many Java Applications

In modern JDKs, `PKCS12` is widely used as the default keystore type. It can hold both private keys and chains and supports convenient import/export between Java and standard tools.

However:

- Not every PKCS12 created by older tools uses protection algorithms compatible with every JDK.
- Some legacy systems use JKS and require a planned migration.
- Even a password-protected file still requires file permissions, secret management, and backup controls.
- Identity stores and truststores across different environments should not be mixed up.

### 7.3. How HSM/KMS Differs from a Regular Keystore File

In high-security systems, private keys can reside inside a **Hardware Security Module** or managed key service; Java connects via PKCS#11 or an appropriate provider. The goal is to **sign/decrypt without the private key ever leaving the protected boundary**, depending on the system.

Do not assume "every PKCS11 keystore has exportable private keys". In many deployments, **the private key is intentionally non-exportable**. Rotation, backups, and key access permissions depend on the HSM/KMS.

### 7.4. Keystore Password vs Key Entry Password

A keystore can use separate store passwords and private-key passwords, though support varies by format and provider. Do not assume:

```text
store password = key password
```

in every file. When `KeyManagerFactory.init(keyStore, keyPassword)` fails with `UnrecoverableKeyException`, verify the store type, alias, key entry password, and provider—**do not turn off password protection**.

## 8. Generating Key Pairs and Certificates for Lab Environments with `keytool`

The commands here are **for lab/sandbox use only**; they do not replace production certificate issuance through an organization- or partner-approved CA.

### 8.1. Creating a PKCS12 Identity Store with keytool

Example generating an RSA key pair in `orders-client-dev.p12`:

```bash
keytool -genkeypair \
  -alias orders-client-dev \
  -keyalg RSA \
  -keysize 3072 \
  -sigalg SHA256withRSA \
  -validity 90 \
  -storetype PKCS12 \
  -keystore ./orders-client-dev.p12 \
  -dname "CN=orders-client.dev.example, OU=Integration, O=Example, C=VN" \
  -ext "SAN=dns:orders-client.dev.example" \
  -ext "EKU=clientAuth"
```

The command uses **Bash** syntax. On PowerShell/Windows, run `keytool.exe` with the appropriate line continuation and quoting rules. `keytool` prompts for a password if none is passed on the command line.

Main result:

```text
orders-client-dev.p12
  alias orders-client-dev
  PrivateKeyEntry
    private key
    self-signed demo certificate
```

A self-signed certificate from `-genkeypair` is a **first step for a lab**, not something a production partner will trust by default. Never send the private key or store file to a partner; for production, follow the approved CA and key provisioning policy.

**The RSA 3072 value is just an example.** Algorithm/key size/curve, Key Usage/EKU, and validity period must follow security standards plus SOAP partner and WS-Security algorithm compatibility. ECC can be used if the stack and profile support it; do not choose an algorithm solely because of a code sample.

### 8.2. Generating a CSR (Certificate Signing Request)

When a CA needs to issue a certificate from a key entry's public key:

```bash
keytool -certreq \
  -alias orders-client-dev \
  -keystore ./orders-client-dev.p12 \
  -storetype PKCS12 \
  -file ./orders-client-dev.csr \
  -ext "SAN=dns:orders-client.dev.example" \
  -ext "EKU=clientAuth"
```

The CSR file contains the public key, subject, and requested extensions, and is signed by the corresponding private key to prove possession. **It does not contain the private key.** The CA may ignore or alter extensions; always inspect the actual certificate after issuance.

### 8.3. Importing a CA-Signed Certificate

General workflow:

1. The CA verifies identity per procedure.
2. The CA issues the leaf certificate with the requested subject/public key.
3. Receive the leaf certificate and intermediate CA certificates.
4. Verify fingerprint/issuer/SAN/EKU/validity over a trusted channel.
5. Import the certificate chain into the **exact key-pair alias** in PKCS12.
6. Verify the entry remains a `PrivateKeyEntry` and contains the proper certificate chain.

Example (assuming `client-issued-chain.pem` contains the chain in a format/order supported by the tool):

```bash
keytool -importcert \
  -alias orders-client-dev \
  -file ./client-issued-chain.pem \
  -keystore ./orders-client-dev.p12 \
  -storetype PKCS12
```

**If keytool cannot build the chain** because trust for the required CA is missing, import/configure the verified CA certificates through the proper procedure and retry. Do not use `-noprompt` or randomly import a CA downloaded from the Internet just to make it "succeed".

### 8.4. Verifying the Identity Store

```bash
keytool -list -v \
  -keystore ./orders-client-dev.p12 \
  -storetype PKCS12 \
  -alias orders-client-dev
```

What to look for:

- Entry type is `PrivateKeyEntry`.
- Certificate chain length matches policy; the leaf is in the right position.
- Public certificate subject/SAN/issuer match expectations.
- Certificate validity, fingerprint, and KU/EKU are correct.
- Algorithm/key size are compatible with the partner.

Do not print/export `PrivateKey` to stdout or share screenshots containing secret prompts.

### 8.5. Exporting **Only the Public Certificate** to Share with a Partner

```bash
keytool -exportcert -rfc \
  -alias orders-client-dev \
  -keystore ./orders-client-dev.p12 \
  -storetype PKCS12 \
  -file ./orders-client-public.pem
```

The `-exportcert` command exports the public certificate at the alias; it **does not export the private key**. If the partner also needs the certificate chain, provide a public chain prepared per policy—never send the `.p12` containing the `PrivateKeyEntry`.

A public certificate file is not a secret like a private key, but the **authenticity** of the exchanged certificate must still be verified (fingerprint/out-of-band check, CA validation, trust policy).

## 9. Creating a Truststore to Verify Partner Certificates

Suppose a partner's HTTPS endpoint uses a private PKI and the PKI team provides the root CA certificate `partner-root-ca.pem`. The Java client needs to **trust this CA per policy**.

### 9.1. Verifying the CA Certificate Before Importing

Before placing a certificate into a truststore, check:

- Is the source of the certificate trustworthy and approved?
- Does the SHA-256 fingerprint match the value obtained via an **independent channel**?
- Does the certificate's `Basic Constraints` allow CA usage, and is key usage valid?
- Are subject/issuer/validity appropriate for the purpose?
- Do you truly need to trust **this root**, or should you only trust a specific partner identity?

Do not broaden trust merely because importing a certificate makes a connection error go away. A trust decision is a security change affecting every certificate chaining to that anchor.

### 9.2. Importing the CA into a Dedicated Truststore

```bash
keytool -importcert \
  -alias partner-root-ca \
  -file ./partner-root-ca.pem \
  -keystore ./partner-trust.p12 \
  -storetype PKCS12
```

`keytool` may prompt for trust confirmation and a password. Do not use `-noprompt` in manual workflows before verifying the fingerprint; in automation, only import **verified and versioned certificates** under a proper approval workflow.

Expected result:

```text
partner-trust.p12
  alias: partner-root-ca
  entry type: trustedCertEntry
  public CA certificate
```

**There should be no partner private keys in this truststore.**

### 9.3. Inspecting the Truststore

```bash
keytool -list -v \
  -keystore ./partner-trust.p12 \
  -storetype PKCS12
```

Verify `trustedCertEntry`, subject/issuer, fingerprint, validity, basic constraints, and CA scope. The alias `partner-root-ca` is just an operator-assigned entry name; **it is not a TLS identity automatically sent to the server**.

### 9.4. Both Overly Broad and Overly Narrow Truststores Cause Problems

**Too broad:** importing every CA from miscellaneous unverified files just to eliminate `PKIX path building failed`. This expands the set of trusted certificates far beyond what is necessary.

**Too narrow:** trusting only a single leaf certificate without a rotation plan. When the leaf renews or re-keys, the integration breaks even though the CA/partner remains valid.

Choose a strategy:

- Trust organizational CAs + always verify hostname/identity.
- Trust a partner's private CA when using a private PKI.
- Use leaf/public-key pinning if the threat model mandates it and a rotation plan is in place.
- Maintain separate truststores per partner/environment when needed to limit blast radius.

**There is no single choice for every system.** Weigh trust scope, operational overhead, and partner requirements.

### 9.5. JDK Default Truststore vs Custom Truststore

Java TLS typically relies on trust material configured by the runtime/platform and JSSE. Many applications can connect to public HTTPS endpoints using built-in trust anchors.

When replacing it with a **custom truststore**, do not assume Java automatically merges the default public CA store. Depending on configuration, you can **accidentally lose** the ability to call other public services. For multi-partner applications:

1. Explicitly identify the trust set needed for each connection.
2. Configure trust managers per sender/client rather than applying an uncontrolled global override.
3. If you must combine default CAs with a private CA, design and test an intentional **composite trust policy**; never trust-all.
4. Avoid putting test environment CAs into production.

### 9.6. A Truststore Password Is Not a Client Identity

A truststore password is not a client certificate, is not sent during the TLS certificate handshake, and does not replace mTLS. When the server requires **client authentication**, you must supply an identity keystore/key manager, not merely create another truststore.

## 10. Inspecting Public Certificates with `openssl`

`openssl` is useful for inspecting public certificates/chains and investigating TLS. You do not need to export private keys for these steps.

### 10.1. Viewing Subject, Issuer, Validity, and Fingerprint

```bash
openssl x509 \
  -in ./partner-root-ca.pem \
  -noout \
  -subject \
  -issuer \
  -dates \
  -fingerprint \
  -sha256
```

The output is used for **verification**, not as automatic proof of trust:

```text
subject=...
issuer=...
notBefore=...
notAfter=...
sha256 Fingerprint=...
```

Reading a fingerprint from a file received in the same potentially spoofed email **does not make the file trustworthy**; the fingerprint must be verified via an independent source/channel.

### 10.2. Viewing SAN and EKU

```bash
openssl x509 \
  -in ./partner-server.pem \
  -noout \
  -text
```

In the output, inspect `X509v3 Subject Alternative Name`, `Key Usage`, `Extended Key Usage`, `Basic Constraints`, and `Signature Algorithm`. Avoid printing full output into production logs; certificate metadata can reveal internal infrastructure names.

### 10.3. Inspecting a TLS Server in an Authorized Sandbox

```bash
openssl s_client \
  -connect soap.partner.example.org:443 \
  -servername soap.partner.example.org \
  -showcerts \
  -verify_return_error
```

This is an **example address**; only use it against endpoints you are authorized to test. `-servername` sets SNI so the server selects the matching certificate in virtual-hosted environments.

What to inspect:

- The certificate chain the server actually sends.
- Negotiated TLS protocol/cipher.
- Verify return code and path-building errors in OpenSSL's trust context.
- Leaf SAN/issuer/expiration.

**Warning:** OpenSSL and Java's `TrustManager` may use **different trust anchors**. A successful `openssl s_client` run **does not prove** the Java SOAP client uses the right truststore, and vice versa. Always test with the **actual Java application**.

### 10.4. Do Not Export Private Keys When You Only Need to View a Certificate

Avoid extracting raw unencrypted private-key contents from PKCS12 to PEM just for debugging. If you only need to inspect a key entry's certificate, use:

```bash
keytool -exportcert -rfc \
  -keystore ./orders-client-dev.p12 \
  -storetype PKCS12 \
  -alias orders-client-dev \
  -file ./client-public-only.pem
```

For PKCS12 files from other sources, you can inspect the certificate portion **without exporting the key** using appropriate OpenSSL options; any format conversion that risks exposing a private key requires a dedicated operational procedure.

## 11. Java `KeyStore`: Inspecting Aliases and Entries Without Extracting Private Keys

The Java `KeyStore` API lets you open a store by type, read metadata, and supply material to providers.

### 11.1. Reading PKCS12 and Listing Entries

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.util.Enumeration;

public final class StoreInspector {

    public static void inspect(Path path, char[] password)
            throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }

        Enumeration<String> aliases = store.aliases();
        while (aliases.hasMoreElements()) {
            String alias = aliases.nextElement();

            String type = store.isKeyEntry(alias)
                ? "KeyEntry"
                : store.isCertificateEntry(alias)
                    ? "TrustedCertificateEntry"
                    : "Other";

            Certificate certificate = store.getCertificate(alias);
            System.out.println("Alias: " + alias);
            System.out.println("Entry type: " + type);

            if (certificate instanceof X509Certificate x509) {
                System.out.println("Subject: " +
                    x509.getSubjectX500Principal());
                System.out.println("Issuer: " +
                    x509.getIssuerX500Principal());
                System.out.println("Not after: " +
                    x509.getNotAfter());
            }

            Certificate[] chain = store.getCertificateChain(alias);
            if (chain != null) {
                System.out.println("Chain length: " + chain.length);
            }
        }
    }
}
```

This code uses a Java version supporting `instanceof` pattern matching, and `password` must come from a controlled **secret source**. Never hard-code passwords or print them to logs. `getCertificate()` and `getCertificateChain()` only retrieve public certificate objects; the code never exports private keys.

**Note:** `isKeyEntry(alias)` can include `SecretKeyEntry`, not always `PrivateKeyEntry`. When you need to verify the exact entry type, use `entryInstanceOf(alias, KeyStore.PrivateKeyEntry.class)` as appropriate for your policy/format.

### 11.2. Alias Selection Is an Application Configuration Responsibility

An identity store might contain:

```text
orders-client-2026    PrivateKeyEntry
orders-client-2027    PrivateKeyEntry
test-signing          PrivateKeyEntry
```

Key managers/crypto providers may choose an identity based on key type, issuer constraints, alias configuration, and handshake parameters. If the application must use a **specific certificate**, configure an explicit selection policy (such as an alias in WS-Security, or a custom `X509KeyManager` for TLS if the provider does not pick the right one).

Do not assume "the store contains the right certificate" means **that certificate will be sent/signed with**. Verify the peer certificate during the mTLS handshake and the signer key identifier in actual WS-Security requests/responses.

### 11.3. Store Password and Key Password

When loading a store:

```java
store.load(input, storePassword);
```

When a key manager accesses the private key:

```java
keyManagerFactory.init(store, keyPassword);
```

The two passwords may differ, and must be supplied accurately per provider/format. Do not convert them to `String` just for logging. Use `char[]` where APIs support it, clear memory copies per policy, and load them from a secret manager/container secret mount rather than hard-coding.

## 12. Creating an `SSLContext` with Separate Identity and Trust

For HTTPS/mTLS, Java JSSE provides two primary factories:

- `KeyManagerFactory` loads **your own identity private key + certificate chain** so TLS can present the certificate and prove key possession.
- `TrustManagerFactory` loads **trusted certificate anchors** to verify the peer's certificate.

`SSLContext` then combines the key managers, trust managers, and a secure random source for TLS connections.

### 12.1. Java Code Illustrating a Dedicated SSLContext

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerTlsContextFactory {

    private PartnerTlsContextFactory() {}

    public static SSLContext build(
            Path identityStorePath,
            char[] identityStorePassword,
            char[] keyPassword,
            Path trustStorePath,
            char[] trustStorePassword) throws Exception {

        // Client identity: PrivateKeyEntry + chain.
        KeyStore identity = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(identityStorePath)) {
            identity.load(in, identityStorePassword);
        }

        KeyManagerFactory keyManagers =
            KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm()
            );
        keyManagers.init(identity, keyPassword);

        // Whom the client trusts as a TLS peer.
        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(trustStorePath)) {
            trust.load(in, trustStorePassword);
        }

        TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm()
            );
        trustManagers.init(trust);

        SSLContext ssl = SSLContext.getInstance("TLS");
        ssl.init(
            keyManagers.getKeyManagers(),
            trustManagers.getTrustManagers(),
            new SecureRandom()
        );
        return ssl;
    }
}
```

This is a **context factory**, not yet wired into an HTTP sender. To actually use it, you must configure the `WebServiceMessageSender`/HTTP client to use this `SSLContext` while keeping **hostname verification** enabled at the HTTPS client layer.

**Do not call `SSLContext.setDefault(...)`** for the entire JVM just because one partner needs a private truststore; doing so can unexpectedly alter trust/identity for other outbound integrations.

### 12.2. When Using One-Way HTTPS Only

A client does not need a private-key identity in TLS when the server does not request a client certificate. A one-way HTTPS context can be initialized with `ssl.init(null, trustManagers.getTrustManagers(), random)`, or use the default trusted JSSE context when policy permits.

Conversely, an **mTLS client requires key managers** holding a matching certificate chain/`PrivateKeyEntry`, and still requires **trust managers** to verify the server.

### 12.3. Never Configure an "Accept All" TrustManager

Anti-pattern:

```java
// Anti-pattern: DO NOT deploy in production.
// Leaving X509TrustManager.checkServerTrusted(...) empty
// or a HostnameVerifier that always returns true.
```

If you trust all certificates and disable hostname verification, any spoofing peer meeting network conditions can be accepted by the client, exposing SOAP payloads, WS-Security tokens, or transport-layer credentials.

The right fix is correcting the certificate chain, trust anchor, SAN/hostname, SNI, mTLS identity, and policy.

### 12.4. SSLContext Does Not Automatically Verify Hostnames

`SSLContext`/`TrustManagerFactory` sets up the TLS trust path and cryptographic context. **HTTPS hostname verification** is typically performed by the HTTP client or `SSLSocket` endpoint identification algorithm; ensure this is enabled in the **actual message sender**. A custom raw TLS socket using `SSLContext` without configuring endpoint identification might skip hostname checks unlike an HTTPS client.

### 12.5. Context Caching and Rotation

Many HTTP clients and SSLContexts are configured **once** at startup. When a `.p12` file is replaced on disk, an active context does not necessarily reload automatically.

During rotation:

1. Update secrets/material through the approved procedure.
2. Reload/rebuild key managers, trust managers, and `SSLContext`, or restart/redeploy as appropriate.
3. Check existing pooled TLS connections that might still hold the old identity/session.
4. Verify new handshakes use the new certificate.
5. Document the rollback/overlap strategy.

## 13. Spring-WS SOAP Server: Where Does the TLS Certificate Live?

A SOAP endpoint in Spring Boot may receive HTTPS directly or via a **reverse proxy, API gateway, load balancer, or service mesh**. Where TLS terminates determines **which component holds the server private key** and **which component verifies client certificates**.

### 13.1. When Spring Boot Terminates HTTPS Directly

Example `application.yml` configuration (assuming the server/JDK/Spring Boot version supports these properties):

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/orders-server.p12"
    key-store-type: PKCS12
    key-store-password: "${SERVER_KEYSTORE_PASSWORD}"
    key-alias: orders-server
```

`${SERVER_KEYSTORE_PASSWORD}` is a **Spring property placeholder** resolved from environment/secret sources, not a hard-coded password. Paths and aliases are illustrative only. Some Spring Boot versions use SSL/TLS bundles and different property structures; verify against your actual runtime and secret mounting setup.

The server holds the **private key + certificate chain**. The SOAP client verifies the server certificate chain **and hostname** per trust policy; `WSDL GET` succeeding does not by itself prove security is properly configured.

### 13.2. Enabling Client Certificate Authentication on the Server

For mTLS, the server also needs trust material to verify client certificates:

```yaml
server:
  ssl:
    client-auth: need
    trust-store: "file:/run/secrets/approved-client-ca.p12"
    trust-store-type: PKCS12
    trust-store-password: "${SERVER_TRUSTSTORE_PASSWORD}"
```

This is an **additional YAML snippet**, not a replacement for the entire `server.ssl` configuration above. `client-auth=need` illustrates requiring a client certificate during TLS.

After TLS authentication, the application must still map the certificate identity to a principal/tenant and enforce **authorization** at the SOAP operation/resource level. Do not assume every certificate issued by a trusted CA is allowed to invoke `CancelOrder`.

### 13.3. When TLS Terminates at a Gateway

```mermaid
flowchart LR
    C["External SOAP client"] -->|"HTTPS/mTLS"| G["Gateway\nTLS private key + trust validation"]
    G -->|"Private trusted channel / mTLS per policy"| S["Spring-WS @Endpoint"]
    S --> G
    G --> C
```

The gateway may hold the public TLS server key while the Spring-WS app does not hold it directly. However, you must secure the gateway → app leg and **never trust spoofable certificate/identity headers** if external clients could reach the app directly.

### 13.4. TLS and SOAP Message Security Can Use Different Certificates

```text
api-server-tls.p12     -> HTTPS server private key/certificate
api-soap-signer.p12    -> WS-Security SOAP signing key/certificate
api-soap-recipient.p12 -> WS-Security decryption private key
```

Separating identities by purpose is a policy choice; not every system must use three distinct certificates. If reusing one key across multiple purposes, verify KU/EKU, algorithms, and partner requirements.

## 14. Spring-WS SOAP Client: Which Component Holds the Keystore/Truststore?

`WebServiceTemplate` builds and orchestrates SOAP messages and JAXB; **`WebServiceMessageSender`/the HTTP client** handles the HTTPS/mTLS connection. `Wss4jSecurityInterceptor` or the equivalent crypto provider handles **message-level WS-Security**.

```text
JAXB request
  -> WebServiceTemplate
     -> SOAP MessageFactory + ClientInterceptor
     -> WS-Security Signature/Encryption (if any)
     -> HTTPS MessageSender
        -> SSLContext
           -> KeyManagers (client mTLS identity)
           -> TrustManagers (HTTPS server trust)
  -> SOAP response / Fault
```

### 14.1. Key Material Matrix by Component

| Client component | Identity/trust material | When needed |
| --- | --- | --- |
| HTTPS KeyManager | Client TLS private key + certificate chain | Server requires mTLS |
| HTTPS TrustManager | Trusted server CA/cert + identity validation | HTTPS server authentication |
| WSS4J securement signer | Client SOAP signing private key + signer certificate | SOAP request XML Signature |
| WSS4J encryption | SOAP server **recipient public certificate** | Client encrypts SOAP request |
| WSS4J signature validator | Trusted server signer public cert/CA | Server signs SOAP response/Fault |
| WSS4J decryption | Client recipient private key | Server encrypts SOAP response for client |
| JAXB marshaller | XSD-generated classes | Java ↔ SOAP Body XML |

### 14.2. Attaching `SSLContext` to the Right HTTP Sender

`PartnerTlsContextFactory.build(...)` in section 12 creates a context. The application must **wire this context into the actual HTTP client and WebServiceMessageSender**:

```text
PartnerTlsContextFactory.build(...)
  -> SSLContext
  -> HTTP client's TLS socket factory / TLS strategy
  -> Spring-WS WebServiceMessageSender
  -> WebServiceTemplate.setMessageSender(...)
```

Exact code differs across the URLConnection sender, Apache HttpClient 4, HttpClient 5, and different Spring-WS versions. Do not copy `HttpComponentsMessageSender` code from an older version into a newer stack without checking the actual sender and TLS connection manager APIs.

When testing:

- Verify the right **client leaf certificate** is selected during the mTLS handshake.
- Verify server hostname/SAN checking (do not use trust-all).
- Verify the truststore has the right CA and no intermediate is missing from the chain.
- Verify connect/read timeouts and connection pooling do not retain old identities across rotations.

### 14.3. JSSE Global System Properties

```text
javax.net.ssl.keyStore
javax.net.ssl.keyStoreType
javax.net.ssl.keyStorePassword

javax.net.ssl.trustStore
javax.net.ssl.trustStoreType
javax.net.ssl.trustStorePassword
```

These can affect the **default JSSE context**, though they do not automatically apply to an HTTP client given a custom context. Using global properties in a JVM calling multiple partners can easily alter the identity/trust of unrelated integrations.

Prefer per-partner TLS configuration, or Spring Boot SSL/TLS bundles and sender-specific adapters if your stack supports them. Never set a global `SSLContext` just because one partner uses a private CA.

### 14.4. Having Only a Truststore Is Not Enough for mTLS

A client may trust the server CA so TLS server verification succeeds, yet the server still rejects the connection because **the client presented no certificate**. In that case, configure an **identity KeyStore + KeyManager** on the sender, and verify the alias, `clientAuth` EKU, certificate chain, issuer constraints, and server-side trust policy.

**Do not send a PKCS12 file containing a private key to a partner** to "set up mTLS". The partner needs your public certificate/CA per onboarding policy. The private key must remain on the client/HSM.

## 15. WS-Security and WSS4J: Certificates at the SOAP Message Level

Spring-WS integrates with **WSS4J**, such as configurations using `Wss4jSecurityInterceptor` in versions supporting WSS4J 2.x. This mechanism handles SOAP XML Signature, XML Encryption, Timestamp, or token profiles. **Do not equate WS-Security with HTTPS/mTLS.**

### 15.1. Signed SOAP Request

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as SOAP server
    Note over C: Signer private key sits in client keystore/HSM
    C->>C: Canonicalize + sign Body/headers per policy
    C->>S: SOAP Envelope + wsse:Security/ds:Signature
    Note over S: Trust signer public certificate/CA
    S->>S: Verify signature, signed-parts, trust, timestamp/replay
    S-->>C: SOAP response or security Fault
```

A `wsse:BinarySecurityToken` can carry the signer's public certificate, but **having a certificate embedded in the Header does not mean that certificate is trusted**. The server must verify the signature, trust path/identity, scope of signed elements, and policy. An attacker can generate a self-signed certificate and sign with their own private key; the math checks out, yet the identity is untrusted.

### 15.2. Encrypted SOAP Request

```text
Client:
  holds the SOAP server's public encryption certificate
  generates a symmetric content key
  encrypts designated SOAP XML parts per profile
  protects/wraps the content key for the server recipient
  sends XML Encryption metadata + ciphertext

Server:
  holds the recipient private key
  decrypts/unwraps the content key
  decrypts the SOAP XML
  validates security/contract/authorization
```

Do not use the **client signer's private key** to "encrypt for the server". **Recipient public certificate** and **sender signing private key** serve two distinct purposes.

### 15.3. Request and Response Matrix

| Message | Who signs? | Who verifies? | Whose public certificate is used to encrypt? |
| --- | --- | --- | --- |
| SOAP request C → S | Client private signing key | Server trusts client signer cert/CA | **Server recipient public cert** |
| SOAP response S → C | Server private signing key | Client trusts server signer cert/CA | **Client recipient public cert** |
| SOAP Fault S → C | Per fault signing policy | Client verifies if policy requires | Per fault encryption policy |

If a SOAP response is signed using a certificate different from the TLS server certificate, the verifier must trust the **actual SOAP signer** per WS-Security policy. Do not reuse the TLS-validated chain and assume every SOAP signature is automatically valid.

### 15.4. Parameters That Must Be Agreed with the Partner

1. WS-Security actions (Signature, Encryption, Timestamp, UsernameToken, etc.), per request and response direction.
2. Allowed signing/hashing, key transport/agreement, and symmetric encryption algorithms.
3. Signer certificate identities and **trust chains** in each direction.
4. Encryption recipient certificate, key usage, key identifier, and certificate rollover.
5. Which SOAP Body/Header parts are signed, especially WS-Addressing `Action`/`To`/`MessageID` if they affect routing.
6. Sign/encrypt order per profile and post-decryption verification policy.
7. Timestamp/replay window, duplicate XML IDs, and XPath/reference transforms.
8. Whether SOAP Faults are signed/encrypted and how the client handles them.
9. Certificate rotation, overlap windows, multiple aliases, and key compromise response.

### 15.5. WSS4J Configuration Outline

A client-side configuration typically covers these responsibilities:

```text
Wss4jSecurityInterceptor
  outbound securement:
    Signature (if required by contract)
    signer Crypto -> client signing keystore / HSM
    signer alias -> client private key entry
    private-key password -> secure CallbackHandler
    Encrypt (if required by contract)
    recipient public certificate -> server encryption identity

  inbound validation:
    Signature/TimeStamp/Encrypt per partner policy
    trusted signer certificates/CA
    client private key when response decryption is needed
    verify signed parts + identity + replay/timestamp
```

This is a **role outline**, not a complete bean definition. Setter names, `Crypto` types, callback handlers, and security actions vary across **Spring-WS/WSS4J versions**; consult the API for your exact stack and run interoperability tests with the partner.

Configuring `Signature` alone without supplying signer crypto/alias/password—or merely accepting a public certificate inside the XML—is **not enough** for secure signing/verification.

### 15.6. Protecting XML Processing at the Message Layer Too

WS-Security signature verification involves canonicalization, XML References/XPath, and certificate parsing—all of which consume resources. Alongside keys and trust:

- Enforce limits on XML byte size, depth, element count, entity expansion, and external resources (XXE).
- Limit the number of signature references/transforms per provider policy.
- Detect duplicate IDs and XML Signature wrapping.
- Accept only approved algorithms and security profiles.
- Verify the exact parts actually consumed by business logic.

A mathematically valid signature **does not prove every SOAP Header/Body was signed**, and TLS/mTLS **does not replace** these checks.

## 16. Aliases, Certificate Chains, and Selecting the Right Key Among Multiple Identities

An identity keystore may hold multiple entries:

```text
partner-integration.p12
  orders-mtls-2026       -> PrivateKeyEntry / clientAuth
  orders-soap-sign-2026  -> PrivateKeyEntry / XML Signature
  orders-decrypt-2026    -> PrivateKeyEntry / XML Encryption
  orders-mtls-2027       -> PrivateKeyEntry / prepared for rotation
```

### 16.1. An Alias Is Not a Subject/CN/SAN

`orders-mtls-2026` is an **internal entry name**. Partners verify certificate identity/trust according to TLS/WS-Security policy; aliases are not sent on the wire as certificate identities during the handshake.

Never base authorization rules on a local client keystore alias; the server cannot trust that alias, and TLS has no "Java KeyStore alias" field.

### 16.2. A TLS Key Manager May Select a Different Certificate Than Intended

If a `KeyManagerFactory` is initialized from a store with multiple `PrivateKeyEntry` entries, the key manager picks one based on key type, issuer hints, TLS algorithm constraints, and implementation behavior.

Example:

```text
Partner A requires a client certificate issued by CA-A
Partner B requires a client certificate issued by CA-B

The client holds both cert A and cert B in one store.
```

Having "cert A in the store" does not prove **cert A is presented to Partner A**. You need:

- Per-partner identity stores/contexts where appropriate.
- Or a tested custom `X509KeyManager` alias-selection policy.
- Verification of the actual mTLS handshake and the peer identity seen by the server.
- Never force an alias via private hacks that bypass key type or issuer policies.

### 16.3. WS-Security Signer Alias Must Be Chosen Deliberately

A SOAP signer can configure a specific alias/key identifier. If the alias points to the encryption recipient certificate instead of the signing key, the server may fail to verify the XML Signature or reject the key usage.

Checklist:

1. The alias exists and is a `PrivateKeyEntry`.
2. The private key algorithm is compatible with the signature algorithm/policy.
3. The alias's certificate chain has the right signer identity.
4. The password handler supplies the right password for that entry without logging it.
5. The server trusts the signer's certificate/CA.
6. Signed parts cover the Body and required headers.

### 16.4. Two Certificates Can Share a Subject Yet Have Different Keys/Serials

During rotation, the old and new certificates can have the same `Subject`/SAN while differing in public key or serial number. Clients should not use the Subject string as the sole lookup key. Track issuer, serial, fingerprint, validity, purpose, and version in an inventory.

### 16.5. A Certificate Valid for TLS Is Not Automatically Valid for SOAP Signing

A certificate with `serverAuth` and a server SAN matching the HTTPS hostname may be trusted for TLS, whereas the SOAP signer policy may require a **client SOAP signing certificate** with distinct key usage/identity and trust. Do not conflate trust decisions simply because both use X.509.

## 17. Protecting Private Keys and Passwords in Production

### 17.1. Minimum Rules

- **Never commit** `.p12`/`.pfx` files containing private keys, `.key` files, PEM private keys, store passwords, or secret snapshots to source control.
- Never send private keys over email/chat/tickets to partners or colleagues who only need to verify a public certificate.
- Use a secret manager, protected mounts, restricted file permissions, and identity-based access.
- Never print passwords or private key bytes in stack traces, CI logs, debug dumps, or screenshots.
- Never bake production key material into container images.
- Do not share the same certificate/key across dev, staging, and production when security policy requires environment isolation.
- Check backups and artifact retention: a file deleted from a working directory may still persist in backups or build caches.

### 17.2. Different Sensitivity Levels

| Material | Can share with partner? | Protection required |
| --- | --- | --- |
| Public leaf certificate `.crt/.pem` | Yes, over a verified channel | Authenticity/integrity, inventory |
| Public CA certificate | Yes, when approved | Fingerprint/trust policy verification |
| CSR `.csr` | Yes, sent to CA/issuer | No private key, though contains identity/public metadata |
| Private key `.key` | **No** | Strict secret, HSM/secret manager |
| PKCS12 containing `PrivateKeyEntry` | **No** | File + password + access control |
| Store/key password | **No** | Secret manager/rotation |
| Certificate fingerprint | Yes, for verification context | Should be cross-checked over an independent channel |
| SOAP message signature | Sent on the wire per contract | Does not reveal the private key |

### 17.3. Password Protection Does Not Replace Access Control

A password-protected PKCS12 published openly still carries major risk (brute-force, offline analysis, password reuse). File permissions alone are insufficient if the private key was copied into a CI artifact.

Apply **defense in depth**: permissions, encryption, secret distribution, workload identity, backup policy, audit logs, and an incident response plan.

### 17.4. Avoid Creating Unnecessary Strings from Passwords

Java's `KeyStore.load(...)` accepts `char[]`. Do not print passwords, and zero out temporary arrays when done:

```java
char[] password = secretSupplier.getPassword();
try {
    // Use password only to open the keystore / key manager.
    // Do not log or include in exception text.
} finally {
    java.util.Arrays.fill(password, '\0');
}
```

`secretSupplier` is an illustrative abstraction. Clearing `char[]` reduces the lifetime of that memory copy, **though it does not guarantee the JVM or provider erases every internal copy**. Do not treat it as a substitute for an HSM or secret manager.

### 17.5. Private Keys May Be Non-Exportable

With an HSM/PKCS11, cryptographic operations can run inside the key-protecting device/service. Being "unable to retrieve `PrivateKey.getEncoded()`" can be intentional security behavior, not a bug. Applications should use provider APIs rather than trying to export keys into PEM files.

## 18. Certificate Lifecycle: Issuance, Renewal, Re-Keying, and Revocation

A SOAP integration working today can stop working when a certificate expires or changes. Certificate management must be an **ongoing operational process**, not a one-time `keytool` command at initial deployment.

### 18.1. Different Types of Changes

| Change | Public key changes? | Truststore usually changes? | Impact |
| --- | --- | --- | --- |
| Renew leaf, same key, same CA | No | Usually no if CA is trusted and identity unchanged | New leaf serial/validity/fingerprint; cert-based pinning may need updating |
| Re-key leaf, same CA | Yes | Usually no if CA is trusted | WS-Security recipient/signer cert may need updating |
| Change intermediate CA | Possibly | Depends on chain/trust anchors | Peer must send the right new chain |
| Change root CA/trust anchor | Not necessarily | **May require** updating | Must overlap old/new trust with a plan |
| Change TLS hostname | Not necessarily | Trust fix alone is insufficient | Requires updated certificate SAN and matching endpoint URL |
| Change WS-Security signer identity | Possibly | May need trust/cert registration | Partner must trust new signer per policy |
| Change encryption recipient certificate | Possibly | Sender needs new public cert | In-flight messages may still need the old private key |
| Private key compromised | Yes, must re-key | Must revoke/distrust per policy | Incident response, invalidate credentials/certs |

### 18.2. Zero-Downtime Rotation with an Overlapping Window

A typical plan:

```mermaid
flowchart TD
    A["1. Inventory certs/keys/aliases/consumers"] --> B["2. Generate new key pair inside protected boundary"]
    B --> C["3. CA issues certificate + chain"]
    C --> D["4. Distribute public certificate/CA to verifiers"]
    D --> E["5. Verifiers trust both old/new per policy"]
    E --> F["6. Cut over signer/TLS identity to new cert"]
    F --> G["7. Test handshake + signed/encrypted SOAP messages"]
    G --> H["8. End of overlap: revoke/remove old material"]
```

For a **server TLS certificate** issued by the same CA, many clients only need the new chain without importing a new leaf, provided CA trust and SAN remain valid. For **WS-Security** using pinning or certificate-configured encryption recipients, partners typically must update the public certificate before traffic cutover.

### 18.3. Signing Responses During Rotation

Suppose a SOAP server rotates from signer `server-sign-2026` to `server-sign-2027`. If the client only trusts the old public signer, it may reject the new signature even while HTTPS remains completely valid.

Procedure:

1. Distribute the **new public signer certificate** and any required chain/cert identifiers.
2. Allow the client to verify both old/new signers during the overlap window per policy.
3. Switch the server's signer alias in a controlled cutover.
4. Client tests both normal SOAP responses **and Fault responses**.
5. Deprecate/remove trust for the old certificate once the overlap period ends.

### 18.4. Decrypting In-Flight Messages

If a client or server rotates its **encryption private key**, SOAP messages already encrypted with the **old public certificate** may still need the old private key for decryption for some time. Therefore **do not delete the old decryption key immediately** while valid in-flight/enqueued encrypted messages remain.

How long to retain old decryption capability depends on queue retention, replay controls, transaction SLAs, and security policy. In a key compromise, security priority may require discarding/quarantining messages under incident procedures rather than continuing to decrypt all traffic.

### 18.5. Expiration Monitoring

An inventory should record:

```text
partner / environment / operation
certificate purpose: tls-server / tls-client / soap-sign / soap-encrypt
alias / store reference (never store passwords)
issuer / subject / SAN / serial / fingerprint
notBefore / notAfter
key algorithm / KU / EKU
CA chain / trust anchor source
owner / renewal contact / rotation procedure
current + next certificate status
```

Set expiration alerts aligned with organizational SLAs (e.g., 30/14/7 days are **illustrative**, not mandatory rules). With short-lived certificates or automation, thresholds must match the issuance cycle and monitoring system.

### 18.6. When a Private Key Is Compromised

A private key compromise cannot be remediated simply by changing the store password. Anyone holding a copy of the key can continue impersonating the identity as long as the certificate remains trusted.

Steps to consider:

- Trigger security incident response and investigate exposure scope.
- Stop using the old key and generate a **new key pair** in a clean environment.
- Revoke the certificate where supported by the ecosystem/policy; update CRL/OCSP or explicit deny lists.
- Distribute new trust/certificates and cut over traffic in a controlled manner.
- Audit logs for suspicious signatures/transactions and related credentials.
- Purge the old key from runtimes, backups, CI artifacts, and storage as feasible.

**Do not merely renew the certificate with the same compromised private key.**

## 19. Diagnosing Certificate, Keystore, and Truststore Errors

### 19.1. Common Scenarios

| Symptom/Log | Possible Cause | Where to Check |
| --- | --- | --- |
| `PKIX path building failed` | Client cannot build a chain to a trusted anchor | Server certificate chain, intermediate CA, client truststore |
| `unable to find valid certification path` | Untrusted CA / incomplete chain | Trust anchor source, certificate chain |
| `No subject alternative names matching ...` | Hostname/SAN mismatch | Actual target URI, SNI, SAN, and proxy |
| `CertificateExpiredException` | Leaf/CA certificate expired | Validity, current time, rotation |
| `CertificateNotYetValidException` | Certificate `Not Before` is in the future or clock skew | Time sync, certificate validity |
| `UnrecoverableKeyException` | Wrong key password or provider/entry mismatch | Store password vs key password, alias, store type |
| `Keystore was tampered with, or password was incorrect` | Store cannot be opened | Right file? Store format/password/provider? |
| `No such algorithm` / `algorithm constraints` | Algorithm/key size unsupported or blocked by policy | JDK/provider, TLS/WS-Security profiles |
| `handshake_failure` | Client/server could not negotiate protocol/cipher/cert | TLS versions, client cert, issuer constraints, auth policy |
| `bad_certificate` | Peer rejected the certificate | Chain, KU/EKU, identity, revocation, policy |
| `certificate_unknown` | Peer does not trust certificate or considers it unsuitable | Peer logs, issuer/truststore, hostname/policy |
| `No available authentication scheme` | Client could not present a suitable cert in TLS handshake | KeyManager, aliases, EKU, algorithm, issuer request |
| mTLS fails even though `partner-trust.p12` is right | Client has no identity KeyManager | Client `PrivateKeyEntry` + sender `SSLContext` |
| HTTPS succeeds but SOAP Signature is invalid | WS-Security is an independent layer | Signer crypto, alias, signed parts, trust, canonicalization |
| SOAP Decryption failure | Wrong recipient private key/cipher profile | Encryption cert ID, private key alias, algorithms, old/new key |
| `Cannot find key for alias ...` | Alias missing or wrong store | `keytool -list`, runtime config, key entry type |
| SOAP Fault `FailedCheck` (profile-dependent) | Signature/trust/security policy error | WSS4J validation config, trusted signer, timestamps |
| Only one partner breaks after changing truststore | Global JSSE trust replaced | Per-partner `SSLContext`s, default roots dropped |
| PKCS12 rotated on disk yet old cert still sent | Context/pool not reloaded | Recreate/reload HTTP sender, TLS sessions, restart policy |
| WSDL loads fine yet SOAP POST fails TLS | Different metadata endpoint/transport | HTTPS endpoint URI, redirects, SNI, client cert |

Exact exceptions/error text depend on JDK, HTTP sender, OS, reverse proxy, and WSS4J version; **do not diagnose from a single substring alone**. Inspect nested causes, TLS handshake direction, any HTTP response, and the SOAP Fault if processing reached the SOAP layer.

### 19.2. Layered Diagnostic Workflow

```text
1. Is there a TCP/HTTPS connection to the right host/port?
     no  -> DNS / firewall / connect timeout
     yes
2. Did the TLS handshake complete?
     no  -> server chain / trust / hostname / client cert /
            algorithm / revocation / SNI
     yes
3. Did the HTTP request reach the right SOAP endpoint/path?
     no  -> proxy/URL/context path/HTTP auth
     yes
4. Do the SOAP Envelope and WS-Security Header match the contract?
     no  -> JAXB/WSDL/WS-Security format
     yes
5. Did XML Signature/decryption/trust succeed?
     no  -> signer/recipient key, alias, certificate trust,
            signed parts, algorithms, timestamps
     yes
6. How did XSD/endpoint/business logic handle it?
     -> SOAP response or business Fault
```

### 19.3. When to Enable TLS Debugging

In a sandbox or authorized investigation session, Java JSSE offers:

```text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
```

Enable it selectively, disable it once investigation ends, and protect the logs: debug output can expose TLS/certificate session metadata, endpoints, and configuration details. Never leave verbose SSL debugging enabled permanently in production or share raw logs publicly.

### 19.4. `openssl s_client` Does Not Replace Java Testing

`openssl s_client` can reveal the chain/SNI at an endpoint, but Java's `TrustManager` and HTTP sender have their own truststore, TLS policy, and certificate selection logic. If OpenSSL succeeds while Java fails, inspect the **actual runtime keystore/truststore** rather than jumping to "it's a Java bug".

### 19.5. Distinguishing TLS Handshake Errors from SOAP Faults

If TLS fails, the server SOAP application may never have read the request. The client receives an I/O or handshake error, **not a `SoapFaultClientException`**.

If HTTPS completes and the server receives the SOAP request, yet WSS4J rejects the signature, the client may receive a **SOAP security Fault** per profile—the two failures require entirely different remediation.

## 20. Testing Certificate and Key Configuration

### 20.1. What Can Be Unit-Tested

A unit test can open a PKCS12 test fixture (containing only keys/certs generated for tests) and assert:

- The alias exists.
- The entry is `PrivateKeyEntry` or `trustedCertEntry` as expected.
- Certificate validity/issuer/SAN/EKU match the test profile.
- Chain length and key algorithm are correct.
- Test aliases and prod aliases are not mixed.

Example JUnit 5 metadata test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import org.junit.jupiter.api.Test;

class IdentityStoreTest {

    @Test
    void hasExpectedClientIdentity() throws Exception {
        // Use an isolated sandbox fixture, NOT a prod store.
        Path path = Path.of("test-data/orders-client-test.p12");
        char[] password = TestSecrets.clientStorePassword();

        try {
            KeyStore store = KeyStore.getInstance("PKCS12");
            try (InputStream in = Files.newInputStream(path)) {
                store.load(in, password);
            }

            String alias = "orders-client-test";
            assertTrue(
                store.entryInstanceOf(
                    alias, KeyStore.PrivateKeyEntry.class
                )
            );

            X509Certificate leaf =
                (X509Certificate) store.getCertificate(alias);
            assertNotNull(leaf);
            leaf.checkValidity();

            assertTrue(
                store.getCertificateChain(alias).length >= 1
            );
        } finally {
            java.util.Arrays.fill(password, '\0');
        }
    }
}
```

`TestSecrets` and `test-data/orders-client-test.p12` are **test fixtures you generate yourself** using dummy key material. This snippet does not test the full PKIX trust path/hostname/EKU; a separate integration test is required. Never copy production private keys into a test repository.

### 20.2. Mandatory HTTPS/mTLS Integration Tests

A test server/sandbox configured with:

1. Server key/cert chain issued by a test CA.
2. Client trusting the test CA with a matching SAN hostname.
3. Server requiring mTLS; client holding a test `PrivateKeyEntry`.
4. Sending a real SOAP request through the real `WebServiceTemplate`/HTTP sender.
5. Asserting the server sees the **right client cert identity**.
6. Testing both normal SOAP responses and SOAP Faults.

### 20.3. Negative Tests Proving Policies Are Enforced

| Test ID | Scenario | Expected |
| --- | --- | --- |
| TLS-01 | Valid server chain + SAN | HTTPS succeeds |
| TLS-02 | Server certificate from untrusted CA | Handshake fails |
| TLS-03 | Server SAN does not match URL | HTTPS rejected |
| TLS-04 | Expired or not-yet-valid leaf | Rejected per validity policy |
| TLS-05 | Missing intermediate chain | Fails or cannot build chain without an alternate trusted path |
| TLS-06 | Client cert not configured, server requires mTLS | Authentication fails |
| TLS-07 | Client cert from CA not trusted by server | Authentication fails |
| TLS-08 | Wrong client alias / missing private-key entry | Cannot present right cert |
| TLS-09 | Wrong store/key password | Config or key-loading failure |
| TLS-10 | Valid cert yet caller lacks `CancelOrder` permission | TLS passes, business authorization denies |
| SOAP-01 | TLS passes, WS-Security signer untrusted | SOAP security validation fails |
| SOAP-02 | TLS passes, SOAP Body tampered after signing | Signature validation fails |
| SOAP-03 | SOAP response encrypted for old public cert | Decrypts only if matching old private key is still allowed |
| SOAP-04 | SOAP Signature omits Body from signed parts | Rejected per security policy |
| ROT-01 | Old/new signer overlap | Both verify during overlap window if policy permits |
| ROT-02 | Remove old trust after overlap ends | Old signer is no longer accepted |

### 20.4. `MockWebServiceServer` Does Not Test TLS Handshakes

Spring-WS `MockWebServiceServer` is useful for JAXB, callbacks, SOAP Faults, and interceptor behavior, but it **does not open a real TLS network socket**. Likewise, `MockWebServiceClient` does not replace HTTPS web-server configuration tests.

To validate mTLS, you need an **HTTP/TLS integration test** exercising a real sender/server/proxy or equivalent sandbox. To verify SOAP XML Signature, test the **WSS4J signer/verifier and the exact signed XML parts**, not merely asserting the presence of a `wsse:Security` header.

### 20.5. Verify Outcomes, Not Just Logs

A proper test must prove:

- The client **rejects** an untrusted server instead of trusting all.
- The server **rejects** an unknown client certificate when mTLS is required.
- A signed SOAP message is **not** processed by business logic when signature/trust/signed parts fail.
- Response encryption requires the matching recipient private key.
- No side effects occur when authentication/authorization is rejected.
- During rotation, **new** connections use the right version of key material.

## 21. Case Study: Order Integration Requiring mTLS and SOAP Message Signing

### 21.1. Context

Company A builds a Spring-WS SOAP client calling `https://soap.partner-b.example.org/orders`. B requires:

1. B's HTTPS server certificate must be verified by client A.
2. A must prove its identity using an **mTLS client certificate**.
3. A must **sign the SOAP Body** with a certificate registered with B.
4. B signs the SOAP response; A must verify the signer per trust policy.
5. B may return a SOAP Fault when a signature is invalid; the SOAP client must distinguish security Faults from TLS handshake errors.

The system also uses XSD/WSDL to generate JAXB `SubmitOrderRequest`/`SubmitOrderResponse`, with `WebServiceTemplate` and `Wss4jSecurityInterceptor`.

### 21.2. Key and Certificate Inventory

| Material | Owner | Where it lives | Purpose |
| --- | --- | --- | --- |
| A client TLS private key | A | A mTLS identity store/HSM | A proves identity in mTLS |
| A client TLS public certificate/chain | Issued for A/CA | A store + B trust/policy | B verifies mTLS client identity |
| B server TLS private key | B | B server identity store/HSM | B proves HTTPS server identity |
| B server TLS public certificate/chain | B | B TLS handshake + A trust anchors | A verifies server chain/hostname |
| A SOAP signing private key | A | A WS-Security signer store/HSM | A signs SOAP request |
| A SOAP signing public certificate | A | B WS-Security trusted signer config | B verifies request signature |
| B SOAP signing private key | B | B WS-Security signer store/HSM | B signs SOAP response/Fault |
| B SOAP signer public certificate | B | A WS-Security validation config | A verifies SOAP signature |

In some deployments, A's TLS client identity and A's SOAP signer may be the same certificate **if both parties agree and policy permits**. The table separates purposes so learners do not confuse responsibilities.

### 21.3. End-to-End Flow

```mermaid
sequenceDiagram
    participant A as A / Spring-WS Client
    participant B as B / TLS + SOAP Server
    Note over A: Trust B TLS CA + hostname
    Note over B: Trust A TLS client CA
    A->>B: TLS handshake
    B-->>A: B TLS server certificate chain
    A-->>B: A TLS client certificate + proof of private key
    Note over A: A private SOAP signing key
    A->>A: JAXB marshal + sign SOAP Body
    A->>B: HTTP POST SOAP + wsse:Security
    Note over B: Trust A SOAP signer certificate
    B->>B: Verify SOAP XML Signature + authorization + XSD
    B->>B: Process business logic
    Note over B: B private SOAP signing key
    B-->>A: SOAP response + B XML Signature
    Note over A: Trust B SOAP signer certificate
    A->>A: Verify signature + JAXB unmarshal
```

**There are two distinct verification steps** on A:

- During the TLS handshake: A trusts B's HTTPS server certificate/CA and hostname.
- On the SOAP response: A trusts **B's SOAP signer** and an XML Signature with the right signed-parts policy.

Similarly, B verifies A in mTLS **and** verifies A's SOAP signing identity. Success at one step never substitutes for the other.

### 21.4. Configuration Stores the Application Must Prepare

Client A side:

```text
orders-tls-client.p12
  PrivateKeyEntry: a-orders-mtls

partner-b-tls-trust.p12
  trustedCertEntry: b-tls-approved-ca

orders-soap-signer.p12
  PrivateKeyEntry: a-orders-soap-signer

partner-b-soap-trust.p12
  trustedCertEntry(s): b-soap-approved-signer/CA
```

This is one **way of separating stores by purpose**, not a mandatory format for all deployments. Server B must hold its corresponding set of material. Passwords are stored in a secret manager, never inside WSDL or source code.

### 21.5. Three Errors and How to Diagnose Them

**Error A — TLS did not complete:**

```text
SSLHandshakeException: PKIX path building failed
```

Check A's **truststore for HTTPS server B** along with chain/SAN/issuer; there is no evidence the SOAP request ever reached `@Endpoint`.

**Error B — TLS passed, yet SOAP security Fault returned:**

```text
SOAP Fault: message signature verification failed
```

Check A's SOAP signer private key alias, certificate chain/trust at B, signed parts, timestamp/canonicalization, and WSS4J profile. Do not edit the TLS truststore just because the Fault mentions "certificate".

**Error C — SOAP response failed to unmarshal:**

```text
JAXB unexpected element {urn:example:orders:v2}SubmitOrderResponse
```

Both TLS and WS-Security may have passed; the error lies in the **contract/XSD/JAXB version**. Do not import another CA to fix a root QName mismatch.

### 21.6. Acceptance Criteria

A passing test suite should prove:

- A rejects a forged/untrusted TLS server certificate or mismatched SAN.
- B rejects A when the client certificate is missing, from the wrong CA, or lacks authorization.
- B rejects a SOAP Body tampered with after signing, even if mTLS passed.
- A rejects a SOAP response from an untrusted signer, even if HTTPS passed.
- A and B use the expected aliases/chains in safe metadata logs.
- Both successful SOAP responses and SOAP Faults adhere to the security policy.
- No private keys or passwords appear in shared files, CI logs, or XML payloads.

## 22. Practice Exercises with Answers

### Exercise 1. Can a Private Key Be Sent to a Partner?

A partner wants to verify client A's SOAP signature and asks to "send the `orders-client.p12` file and password".

**Answer:** Never send a file containing a `PrivateKeyEntry`/password. The partner needs the **public signer certificate/CA and trust policy** to verify the SOAP Signature. If they ask for a keystore containing a private key, clarify and correct the sharing process.

### Exercise 2. Is a Certificate a Private Key?

You have a file:

```text
-----BEGIN CERTIFICATE-----
...
-----END CERTIFICATE-----
```

**Answer:** This is a PEM-encoded certificate containing a public key and X.509 metadata; **it does not contain a private key**. Still, verify its fingerprint/issuer/trust before using it; "public" does not mean "trusted".

### Exercise 3. Is a `.pem` File Always Safe to Publish?

Another PEM file starts with `-----BEGIN PRIVATE KEY-----`.

**Answer:** No. PEM is just a text encoding/container; this file contains a **secret private key**. Do not share it, commit it to Git, or log it. Inspect the `BEGIN...` label and purpose before handling.

### Exercise 4. How Do a Keystore and Truststore Differ?

Client A calls B over HTTPS. A has `a-identity.p12` with a `PrivateKeyEntry` and `b-trust.p12` with a `trustedCertEntry`.

**Answer:** `a-identity.p12` supplies the identity/private key **owned by A** (needed for mTLS or configured roles). `b-trust.p12` holds the certificates/CAs **accepted by A** to verify B. Both stores can share the PKCS12 format while serving different functions.

### Exercise 5. Does One-Way HTTPS Require a Client Private Key?

Server B only requires HTTPS server authentication, without mTLS.

**Answer:** Not necessarily. A must verify B's certificate chain/hostname; an mTLS client key is not required. However, A might still need a separate SOAP signing key if WS-Security requires message signing.

### Exercise 6. Partner CA Is Trusted Yet mTLS Still Fails

Client A configured only `TrustManagerFactory`, without a `KeyManagerFactory`.

**Answer:** A can verify server B, yet cannot present a **client certificate/private key** for mTLS. You need A's identity keystore with a `PrivateKeyEntry`, a key manager, the right alias/certificate, and server B trusting the CA that issued A's certificate.

### Exercise 7. SAN and Hostname

The client connects to `https://soap.partner.example.org`; the server cert has SAN `DNS:api.partner.example.org` without a matching SAN for `soap.partner.example.org`.

**Answer:** HTTPS hostname verification must reject it if there is no matching SAN per policy. Fix the URL or the endpoint certificate through an approved process; never disable hostname verification.

### Exercise 8. Why Is Knowing the CA Insufficient for Authorization?

A client cert was issued by a trusted CA, yet its owner is not allowed to cancel orders belonging to another tenant.

**Answer:** CA trust proves PKI identity, not permissions on business resources. The server must map the certificate identity to a principal/tenant and enforce operation/resource permissions.

### Exercise 9. Root CA and Intermediate CA

Client A trusts B's root CA, yet B only sends its leaf certificate and omits the required intermediate.

**Answer:** PKIX chain building may fail. B should present the full leaf + intermediate certificates, or the client should obtain intermediates from an approved source—never import random CAs or trust-all.

### Exercise 10. Is `PKIX path building failed` a SOAP Fault?

The client receives an `SSLHandshakeException` before any HTTP POST.

**Answer:** No. This is a TLS certificate validation/transport failure occurring **before SOAP processing**. There is no reason to conclude `@Endpoint` threw a SOAP Fault. Check the truststore, issuer/chain/hostname, and TLS logs.

### Exercise 11. Is Importing a Partner's Root CA into the Identity Store Enough?

The client imports the root CA into `client-identity.p12` without configuring a trust manager.

**Answer:** That does not ensure TLS server verification uses the certificate. You must place approved CAs into the trust material **actually used by the TrustManager/HTTPS sender**; the identity store serves own keys and does not replace proper trust configuration.

### Exercise 12. Is an Alias Sent on the TLS Wire?

The client has alias `orders-mtls-2027`.

**Answer:** An alias is an entry name inside a Java `KeyStore`. The peer sees the certificate chain and proof of private-key possession, not the alias name. Peer authorization must rely on the validated certificate identity, never on the client's local alias.

### Exercise 13. Store Password vs Key Password

`KeyStore.load(...)` succeeds, yet `KeyManagerFactory.init(...)` throws `UnrecoverableKeyException`.

**Answer:** The store password may be right while the **private-key entry password is wrong**, the entry/provider mismatches, or the key protection algorithm is incompatible. Verify the alias, type, provider, and key password loaded from the secret manager. Do not disable passwords or switch to trust-all.

### Exercise 14. Signer Certificate Differs from TLS Server Certificate

The SOAP response arrives over valid HTTPS, yet WSS4J reports the signer certificate is untrusted.

**Answer:** HTTPS TLS trust and WS-Security signer trust are **two independent validation decisions**. Inspect the signer certificate in `wsse:Security`, the XML Signature, WSS4J validation crypto/truststore, key identifier, and partner policy. Never assume TLS passing implies SOAP signatures pass.

### Exercise 15. Which Key Signs a SOAP Request?

The client wants to sign `SubmitOrderRequest` so the partner can verify it.

**Answer:** The client uses **its own private signing key** to create the XML Signature; the partner uses the client signer's **public certificate** and trust policy to verify it. Never use the server's private key or embed the private key inside the SOAP message.

### Exercise 16. Which Key Encrypts a SOAP Request?

The client wants to encrypt `SubmitOrderRequest` so only server B can read it.

**Answer:** The client uses **B's public encryption certificate** to protect the content key per the WS-Security XML Encryption profile. B uses **B's private key** to decrypt. The client's private signing key is not a recipient decryption key.

### Exercise 17. Does a Certificate Inside BinarySecurityToken Imply Trust?

The server receives `wsse:BinarySecurityToken` containing a client's self-signed certificate with a mathematically valid signature.

**Answer:** No. The server must check **trust/identity of the signer** per policy, chain, signed-parts, timestamps/replay, and authorization. A client can generate its own key/certificate; a valid signature only proves use of the matching private key.

### Exercise 18. Does MockWebServiceServer Test mTLS?

A test uses `MockWebServiceServer` and asserts the SOAP response matches JAXB.

**Answer:** No. Spring-WS's mock server does not perform an actual TLS handshake; you need an HTTP/mTLS integration test with real key manager/trust manager/server/sender components. Mock tests remain valuable for SOAP Faults and message processing.

### Exercise 19. Renewing a Leaf Under the Same CA

Server B renews its certificate; subject/SAN are unchanged and the CA chain remains trusted.

**Answer:** Clients that **trust the CA** typically do not need to import the new leaf if chain/hostname/validity/policy are valid. If a client **pins the certificate fingerprint or trusts the leaf directly**, it must have an update/overlap plan and regression tests.

### Exercise 20. Root CA Rollover

Partner B migrates from an old root CA to a new root CA, while A only trusts the old CA.

**Answer:** A may fail to build a chain for the new certificate. Verify the new CA through an independent procedure, import/approve trust before B's cutover, allow controlled overlap, and then remove trust for the old CA per plan.

### Exercise 21. Certificate Expired Yet Application Still Uses the Old Context

Operations replaces `orders-client.p12` on disk, yet the client continues presenting the old certificate.

**Answer:** An `SSLContext`/key manager/HTTP pool initialized from the old material may not auto-reload. Reload/rebuild the context/sender or restart, and verify new connections and TLS session/pooling behavior.

### Exercise 22. Private Key Compromised—Is Changing the Password Enough?

`client.p12` was leaked in a public CI artifact. The team changes the keystore password while keeping the old key pair and certificate.

**Answer:** Not enough. Someone may already have copied the private key. Trigger incident response, **re-key**, revoke/distrust the old certificate per policy, issue a new one, update trusting parties, audit logs, and secure artifacts/backups.

### Exercise 23. Calling Multiple Partners with One Global Truststore

The application changes `javax.net.ssl.trustStore` to Partner A's custom truststore; afterward, HTTPS calls to Partner B fail.

**Answer:** Global trust configuration may have replaced previous trust anchors. Check sender/JSSE configuration and prefer **per-partner `SSLContext`/trust policies**. If trust sources must be combined, implement a reviewed/tested composite policy, never trust-all.

### Exercise 24. HSM Disallows Exporting the Private Key

To integrate SOAP signing, a developer plans to call `PrivateKey.getEncoded()` from the HSM and write a PEM file.

**Answer:** With HSM/PKCS11, private keys may be intentionally **non-exportable**. The application must use the provider to sign inside the HSM or an appropriate Crypto abstraction; never turn a private key into a plaintext file just to fit an API.

## 23. Production Deployment Checklist

| Category | Questions to Confirm |
| --- | --- |
| Ownership | Who owns each private key? Is export permitted? |
| Role | Is the key for TLS server, TLS client, SOAP signer, or SOAP decryption? |
| Format | Is the file PKCS12/JKS/PEM/DER or HSM/PKCS11? Are entry types right? |
| Alias | Right `PrivateKeyEntry` alias and key type? Multiple aliases/rotation keys? |
| Password | Store/key passwords loaded from secret manager? Never logged or committed? |
| Public cert | Sharing **only public certificate/CSR/CA** with the right partner? |
| Authenticity | Fingerprint/issuer/chain verified out-of-band when receiving certificates? |
| X.509 | SAN, validity, KU/EKU, Basic Constraints, algorithm, and key size match policy? |
| Trust chain | Right CA trust anchor and complete intermediate chain? |
| Trust scope | Avoiding unnecessary root CAs, trust-all, or leaf pins without rotation? |
| Revocation | CRL/OCSP/deny-list policy defined and tested for the runtime? |
| HTTPS | Hostname verification enabled, SNI/URI right, TLS config meets standards? |
| mTLS client | Real HTTP sender has KeyManager/`PrivateKeyEntry` and presents right cert? |
| mTLS server | Gateway/web server trusts client CA and maps identity securely? |
| TLS termination | Know whether private key sits at gateway or embedded server? Backend leg secured? |
| SOAP signer | WSS4J uses right private key alias and signer public cert/CA? |
| SOAP encrypt | Right recipient public cert; recipient holds matching private key? |
| SOAP reply/Fault | Signer validation/encryption policy covers responses and Faults? |
| Signed parts | Signature covers Body/headers/WS-A fields per contract? |
| Replay/XXE | Timestamp/replay checks, XML parser limits, and signature-wrapping protection? |
| Authorization | TLS/WS-Security identity mapped to business permissions, not just CA trust? |
| Isolation | Dev/staging/prod, tenants/partners isolated with minimal access? |
| Rotation | Cert inventory, expiry alerts, overlapping windows, rollback/reload plan? |
| Compromise | Re-key/revoke/distrust procedure and incident response ready? |
| Tests | Unit alias/chain + real TLS/mTLS + WS-Security interoperability + negative tests? |
| Logs | No private keys, passwords, raw SOAP security headers, PII/credentials? |
| Dependencies | Tested against exact JDK, Spring-WS, WSS4J, JAXB, HTTP sender, gateway? |

### 23.1. Sample Record per Certificate

```text
Integration: Partner B / Orders SOAP
Environment: production
Purpose: TLS client authentication
Owner: Integration Operations
Keystore reference: secrets://orders/partner-b/tls-client
Store type: PKCS12 (or PKCS11/HSM per deployment)
Alias: orders-partner-b-tls
Private key export allowed: no/according to policy
Certificate subject/SAN: [approved identity]
Issuer / serial / SHA-256 fingerprint: [record]
NotBefore / NotAfter: [record]
KU / EKU / algorithms: [record]
Partner trust relationship: [CA/pinning policy]
Rotation owner / expected date: [record]
Overlap / rollback plan: [record]
Monitoring and expiry alerts: [record]
```

The record holds no private keys or passwords. `secrets://...` is merely a notation for a secret reference, not a real access URI.

### 23.2. Order of Implementing a New Connection

1. **Read WSDL and security profile:** SOAP 1.1/1.2, TLS/mTLS, WS-Security actions, cert roles, key algorithms.
2. **Establish identities:** who holds private keys for TLS and SOAP signer/decryption.
3. **Provision keys/certificates:** use an approved CA or HSM; isolate environments.
4. **Exchange public material:** CSR, public leaf/chain, CA/fingerprint over an authenticated channel.
5. **Build truststores:** include only approved anchors/signer certificates per policy.
6. **Configure HTTP sender:** dedicated `SSLContext`, trust+key managers, hostname verification.
7. **Configure WSS4J:** signer/decryptor keys and verifier trust per direction, signed parts/algorithms.
8. **Test TLS layer:** server cert validity, SAN, trust chain, client certificate for mTLS.
9. **Test SOAP layer:** JAXB, SOAP Faults, signature/encryption, tampering, wrong signer.
10. **Add observability and operations:** expiry alerts, cert inventory, rotation overlap, safe logs.

### 23.3. Quick Questionnaire When a Partner Says "Need a Certificate"

An ambiguous request like "send your certificate for integration" must be clarified by **purpose**, not merely file extension:

| What does the partner need to do? | Public material to exchange | Material that must stay with the owner |
| --- | --- | --- |
| Verify SOAP requests signed by A | A signer public certificate/chain | A signer private key |
| Verify A over mTLS | A TLS client public cert/CA per policy | A TLS client private key |
| A verifies HTTPS server B | B server chain/CA from verified source | B TLS server private key |
| A encrypts SOAP for B | B recipient encryption public cert | B recipient decryption private key |
| B encrypts SOAP response for A | A recipient encryption public cert | A recipient decryption private key |
| CA issues certificate for A | A's CSR | A private key |

If the recipient asks for a **private key/password**, stop and verify the process with the security team before sharing any artifact.

## 24. Summary

**Keystore, truststore, private key, and public certificate answer four distinct questions**:

- **Private key:** Which secret do I hold to sign, prove possession, or decrypt?
- **Public certificate:** Which identity and usage attributes is that public key bound to, and who certified it?
- **Identity keystore:** Which private keys and certificate chains belong to this system?
- **Truststore/policy:** Whose certificates/issuers do I accept and verify for which roles?

### 24.1. Verification Flow Model

```text
SOAP Client A                             SOAP Server B
-------------                             -------------
A identity keystore                       B identity keystore
  A private key                             B private key
  A public cert chain                       B public cert chain

A truststore                              B truststore
  CA/cert to trust B                        CA/cert to trust A

HTTPS:
  A verifies B chain + hostname
  B verifies A cert in mTLS

SOAP WS-Security:
  A signs request with A private signer key
  B verifies with A public signer cert + trust/policy
  B signs response with B private signer key
  A verifies with B public signer cert + trust/policy

SOAP Encryption:
  A encrypts for B with B recipient public cert
  B decrypts with B private recipient key
  B encrypts for A with A recipient public cert
  A decrypts with A private recipient key
```

### 24.2. Principles to Remember Long Term

1. **Never give a private key to a partner just so they can verify a signature or certificate.**
2. **A public certificate is not automatically trusted**: it requires a CA chain/trust anchor, identity, validity, key usage, and policy.
3. **An alias is not a certificate identity**, and PKCS12 can contain private keys, so classify files before sharing.
4. **HTTPS/mTLS differs from WS-Security**; they may use different certificates and truststores.
5. **TLS/WS-Security authentication differs from authorization** and does not automatically grant business permissions.
6. **Trust-all and disabling hostname verification are the wrong direction** when encountering PKIX/handshake errors.
7. **Rotation requires overlap and a reload plan**; upon key compromise, changing the password is not enough.
8. **Mock SOAP tests do not replace TLS/mTLS integration tests**; you must prove the right key/cert is presented on the wire.

With Spring-WS, continue applying proper XSD/WSDL, JAXB root QName, SOAP Fault, interceptor, XML processing limits, and WS-Security signed-parts policies. **Certificate and key material are only secure when trust configuration, usage, and operational lifecycle are all controlled.**

### References

- [Oracle — Java KeyStore API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html).
- [Oracle — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html).
- [Oracle — keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html).
- [Spring Boot — SSL/TLS configuration](https://docs.spring.io/spring-boot/reference/features/ssl.html).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [OpenSSL — x509 command](https://docs.openssl.org/3.5/man1/openssl-x509/).
- [OpenSSL — s_client command](https://docs.openssl.org/3.5/man1/openssl-s_client/).
- [IETF RFC 5280 — Internet X.509 PKI Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).
