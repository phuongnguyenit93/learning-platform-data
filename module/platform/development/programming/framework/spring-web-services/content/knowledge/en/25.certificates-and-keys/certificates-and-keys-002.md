# Key Storage Formats, Aliases, and Selecting Keys by Purpose

In an enterprise SOAP integration system, asking "which certificate does the application use?" is not precise enough. A single Java keystore can contain **multiple private keys**, **multiple public certificates**, and **aliases** serving very different purposes: a server TLS certificate, a client mTLS certificate, a WS-Security signing key, a partner certificate for encrypting SOAP messages, and a private key for decrypting responses. An alias that is syntactically valid yet points to the wrong entry or wrong purpose can still cause handshake failures, `FailedCheck` SOAP Faults, or decryption errors.

The lesson **"Key Storage Formats, Aliases, and Selecting Keys by Purpose"** belongs to the **Certificates and Keys** chapter of the `SPRING_WEB_SERVICES` module. The context is **contract-first** SOAP development with Spring Web Services: XSD/WSDL design, JAXB, `@Endpoint`, `WebServiceTemplate`, SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing with Java, .NET, and legacy systems.

**Learning objectives:** identify JKS, PKCS#12, PEM, and provider-dependent keystore formats; distinguish private keys, certificates, and trust anchors; understand that an alias is a **local entry identifier** rather than a global security identity; choose the right key material for TLS, mTLS, signing, signature verification, SOAP encryption, and decryption; inspect stores with `keytool`/OpenSSL/Java; establish key rotation policies and test both positive and negative cases.

The alias names, paths, passwords, and endpoints below are **dummy/lab data only**. Never put real private keys, passwords, or production PFX files into repositories, tickets, logs, or study materials. Spring-WS APIs are illustrated for the **4.1.x/WSS4J 2.x** line; always verify against the actual JARs, JDK, and security providers in your runtime before applying.

## 1. A Certificate Is Not the Same as a Private Key

Before discussing file formats, let's clarify what objects are actually stored:

| Object | What does it contain? | Can it be shared with a partner? | When is it used? |
| --- | --- | --- | --- |
| **Private key** | The secret part of an asymmetric key pair. | **No**; must be protected by keystore/HSM/secret controls. | Signing SOAP, decrypting session keys, TLS/mTLS authentication on the owner's side. |
| **Public key** | The public counterpart to a private key. | Yes, per policy. | Verifying signatures or encrypting data for the private key holder. |
| **X.509 certificate** | Public key + subject/issuer, validity period, extensions, CA signature. | Usually **shareable**; does not include the private key. | Binding a public key to an identity, validating trust chains/intended usage. |
| **Certificate chain** | Leaf certificate and intermediate CAs, optionally with root depending on packaging. | Public certificates can be shared. | Building/verifying a trust path to a trust anchor. |
| **Trust anchor** | A CA/key explicitly trusted by the relying party. | The public cert can be shared; deciding *whom to trust* is a local config. | Checking the certificate chain of a TLS peer or WS-Security signer. |
| **Secret/symmetric key** | Shared secret key such as an AES key. | Never share casually; only via approved key management. | Certain symmetric crypto mechanisms; does not replace an X.509 key pair. |

A standalone `.cer` or `.crt` file usually contains only a public certificate. Simply copying it to the client **does not grant signing capability**. To sign SOAP messages or serve as an mTLS identity, the signer needs the **corresponding private key** and matching certificate/chain, or a non-exportable key handle from an HSM.

### 1.1. Which Key Performs Each Operation?

~~~mermaid
flowchart LR
    A["Party A: Private Key A"] -->|"Sign XML"| S["SOAP Signature"]
    S -->|"Send with KeyInfo/Cert per policy"| B["Party B: Public Cert A + trust policy"]
    B -->|"Verify signature"| V["Valid signer + integrity, if trust/authorization pass"]

    C["Party A: Public Cert B"] -->|"Encrypt session key"| E["SOAP EncryptedData/EncryptedKey"]
    E -->|"Send"| D["Party B: Private Key B"]
    D -->|"Decrypt session key and payload"| P["Plaintext processed with controls"]
~~~

**Signing and encryption point in opposite directions:**

- **Outbound signing:** uses the **sender's private key**. **Inbound verification:** uses the sender's public certificate and checks trust/identity/policy.
- **Outbound encryption for B:** uses **B's public certificate**. **Inbound decryption at B:** uses **B's private key**.
- **TLS server authentication:** the server presents its certificate/chain and proves possession of its private key; the client uses trust policy to authenticate the server.
- **mTLS client authentication:** the client must also hold an identity private key/certificate; the server validates the certificate chain and client permissions.

From this, a SOAP application often needs **multiple independent keystores and truststores**. Putting everything into one file does not guarantee the right certificate gets selected.

## 2. Key Storage Formats: PKCS#12, JKS, PEM, JCEKS, BCFKS

In Java, `java.security.KeyStore` is an **abstract API**. `KeyStore` providers implement reading and writing per **type**. A file extension is merely a **convention**, whereas the actual type determines whether it can be parsed.

### 2.1. Format Comparison Table

| Format | Common Extensions | Can Contain | When to Use | Key Notes |
| --- | --- | --- | --- | --- |
| **PKCS#12** (`PKCS12`) | `.p12`, `.pfx` | Private key + certificate chain; certificate entries, depending on provider. | Preferred for Java/.NET/OpenSSL exchange and most modern Java runtimes. | Widely adopted standard; check alias/password/algorithm compatibility. |
| **JKS** (`JKS`) | `.jks` | Private keys + certificate chains and trusted certificates. | Compatibility with legacy Java systems. | Java-specific format; PKCS#12 is generally preferred for new apps. |
| **PEM** | `.pem`, `.crt`, `.key` | One or more `CERTIFICATE`/`PRIVATE KEY` blocks depending on file. | Exchange with OpenSSL, ingress, proxies, Kubernetes. | **Not** a standard Java `KeyStore` type; do not assume `KeyStore.getInstance("PEM")`. |
| **JCEKS** | `.jceks` | Private keys, trusted certs, and secret key entries per provider. | Some older Java systems managing secret keys. | Not recommended by default for new designs; review crypto/provider and protection algorithms. |
| **BCFKS** | `.bcfks` | Key/cert entries per Bouncy Castle provider. | Environments adopting Bouncy Castle/BC FIPS and matching policies. | Requires provider, configuration, compatibility tests; not built into every JDK. |
| **PKCS#11 token/HSM** | Not necessarily a file | Key handles, certificate objects depending on token. | Non-exportable keys; HSM/USB token/cloud HSM gateway. | `PKCS11` is a provider/token interface; not equivalent to a `.p12` on disk. |

Per the Java `KeyStore` API, **PKCS12** is a standard type supported by the Java platform; `JKS` depends on common JDK implementations. On modern JDKs, `KeyStore.getDefaultType()` is typically **`pkcs12`** (Java 9+), though the value can be configured in `java.security`. Do not infer from `file.p12` that you can omit `-storetype PKCS12` when working in legacy environments.

### 2.2. PEM Is an Encoding/Container Distinct from PKCS#12

PEM is a Base64 text representation with begin/end block markers, such as this shortened dummy example:

~~~text
-----BEGIN CERTIFICATE-----
...base64 certificate bytes...
-----END CERTIFICATE-----
~~~

A PEM private key may be written with `-----BEGIN PRIVATE KEY-----` (PKCS#8) or `-----BEGIN ENCRYPTED PRIVATE KEY-----`; legacy forms such as `RSA PRIVATE KEY` also exist. **Do not mix up a certificate PEM and a private key PEM** and call both "certificate files". Someone holding a public `cert.pem` **does not** hold `key.pem`.

PKCS#12 is a binary keystore/container with passwords and entries. When a partner sends `client.pfx`, verify whether the file holds a private key entry or only a certificate. Do not run `keytool -importcert` on a certificate PEM expecting it to create a private key entry.

### 2.3. No Format Automatically Replaces Key Protection Policy

- A PKCS#12 file with a weak password or broad file permissions still risks leaking the private key.
- JKS/PKCS#12 use protection algorithms and password schemes depending on JDK/provider; never judge security by file extension alone.
- An encrypted PEM file can still be compromised if its password is hard-coded in the same repository.
- An HSM reduces the risk of **private key export**, yet still requires key-usage access controls, auditing, rotation, and approvals.
- A keystore containing public certificates does not mean every certificate inside is a trusted anchor.

### 2.4. Physical Format vs Keystore/Truststore Roles

**Keystore** usually refers to "the application's own identity/private key source". **Truststore** usually contains public certificates or CAs the application is configured to trust. However, these two terms denote **configuration roles**, not two separate file formats:

~~~text
client-identity.p12   [PKCS12] SOAP client's PrivateKeyEntry
partner-trust.p12     [PKCS12] Partner CA/cert trustedCertEntry
soap-signing.p12      [PKCS12] SOAP sender's PrivateKeyEntry
recipient-certs.p12   [PKCS12] Public cert used for outbound Encrypt
~~~

A single file can contain both private entries and trusted cert entries, yet separating them by **purpose, access permissions, and lifecycle** is usually safer and easier to audit. In particular, never copy a private key into every application just so everything shares "the same keystore".

## 3. Entries and Aliases: Local Names Must Match the **Entry Type**

Java `KeyStore` tracks entries using an **alias** string. An alias helps Java/WSS4J locate an entry; it is **not** universally equivalent to the certificate subject, TLS hostname, or `wsse:UsernameToken`.

### 3.1. Three Entry Types in Java

| Entry | Java API | Contains private/secret key? | Selected for |
| --- | --- | --- | --- |
| **PrivateKeyEntry** | `KeyStore.PrivateKeyEntry` | **Private key** + certificate chain. | Outbound XML Signature, inbound XML decryption, TLS/mTLS identity. |
| **TrustedCertificateEntry** | `KeyStore.TrustedCertificateEntry` | **No**, public certificate only. | Trusting certificates/CAs on verify or looking up recipient public cert on Encrypt. |
| **SecretKeyEntry** | `KeyStore.SecretKeyEntry` | **Secret/symmetric key**. | Certain symmetric crypto scenarios; verify type/provider and WSS4J callbacks. |

Do not assume every `isKeyEntry(alias) == true` is an RSA/ECDSA private key: `isKeyEntry` can also return true for a **SecretKeyEntry**. To sign XML with asymmetric keys, verify that the entry actually supplies a **PrivateKey + X.509 chain**.

### 3.2. Example Inventory of a Multi-Alias Keystore

~~~text
File: service-identity.p12          Type: PKCS12

Alias                         Entry type          Intended purpose
----------------------------  ------------------  ------------------------------
soap-signing-2026             PrivateKeyEntry     Outbound SOAP signing
tls-client-orders             PrivateKeyEntry     mTLS auth to Orders
soap-decrypt-2025             PrivateKeyEntry     Decrypting older data during rotation
partner-encryption-2026       trustedCertEntry    Encrypting SOAP sent to partner
partner-root-ca               trustedCertEntry    Partner trust anchor (if policy allows)
~~~

This is an **inventory illustration**, not fixed `keytool` output. An alias like `partner-root-ca` aids administration yet **does not make the certificate trustworthy**: operators must verify the fingerprint/chain/issuer and trust scope before importing.

### 3.3. Alias Properties to Keep in Mind

- An alias is an **internal lookup key** within a keystore. A name like `soap-signing-2026` does not appear in WSDL/XSD by default.
- An alias can **differ** from the certificate subject, Subject Alternative Name (SAN), serial number, and certificate fingerprint.
- **Case sensitivity** depends on the provider; the Java API recommends avoiding two aliases that differ only by case.
- An alias is **not a secret**, though it can leak infrastructure metadata if logged publicly.
- The same alias name in two different keystores **does not mean** the same private/public key.
- An alias may be reassigned or re-keyed during rotation; inspect the fingerprint/key identifiers of the selected certificate.
- When migrating from JKS to PKCS#12, **do not assume** tools preserve every alias, entry password, or attribute identically across all providers. Verify after conversion.

### 3.4. Select by Purpose, Not by "First Alias"

Real-world mistakes:

~~~text
securementUsername = "partner-encryption-2026"
securementActions  = Signature
~~~

In the inventory, that alias is a `trustedCertEntry` with **no private key**, so it cannot be used for outbound signing. Conversely:

~~~text
securementEncryptionUser = "soap-signing-2026"
~~~

might encrypt using the public cert from your own entry, making it **impossible for the partner to decrypt** without owning that private key. For outbound Encrypt to a partner, you must pick the **recipient's public certificate**.

## 4. Inventorying Keystores with keytool and OpenSSL Without Leaking Secrets

Before writing Spring-WS configuration, **verify what is actually inside the file**. Do not rely on a filename like `client.p12`, a vendor's description, or just an `alias` property in application config.

### 4.1. Listing All Entries

`keytool` ships with the JDK. The commands below are written to **prompt interactively for passwords**, without putting `-storepass` or `-keypass` on the command line:

~~~bash
# Inspect a PKCS#12 keystore. Run in an authorized environment.
keytool -list -v -keystore client-identity.p12 -storetype PKCS12

# Inspect a specific alias:
keytool -list -v -keystore client-identity.p12 -storetype PKCS12 -alias soap-signing-2026

# Legacy JKS:
keytool -list -v -keystore legacy-signing.jks -storetype JKS
~~~

Typical output includes:

~~~text
Alias name: soap-signing-2026
Entry type: PrivateKeyEntry
Certificate chain length: 2
Owner: CN=orders-signing.example.test, O=Example
Issuer: CN=Example Issuing CA, O=Example
Valid from: ... until: ...
SHA256: ... (fingerprint)
~~~

These lines are **illustrative**. `keytool -list -v` can print subject, serial, certificate extensions, and chain. Store output only in access-controlled administrative systems; never paste raw output containing internal details into public issues.

Inspect **entry type, alias, certificate chain, fingerprint, validity dates, key algorithm, and extensions**, not just whether the alias exists. `-list` cannot test every handshake/authentication policy; it proves what the keystore contains.

### 4.2. Why You Should Not Pass Passwords Directly on the CLI

Example to **avoid**:

~~~text
keytool -list -keystore production-identity.p12 -storepass DO_NOT_PUT_PASSWORD_HERE
~~~

Passwords can leak through shell history, process listings, CI logs, and terminal recordings. Run `keytool` interactively or use standardized secret integration in your environment; never copy raw credentials into documentation.

If CI requires non-interactive execution, use a secret manager/credential helper with proper cleanup and visibility controls. Some `keytool` versions offer options like `-storepass:env`/`-storepass:file`; these still require assessing read permissions, log masking, environment/file lifecycles, and internal policies. **Never store plaintext passwords alongside keystore files in a repository.**

### 4.3. Inspecting Public Certificates with OpenSSL

For an approved **public** certificate:

~~~bash
openssl x509 -in partner-public.pem -noout -subject -issuer -dates -fingerprint -sha256

# Inspect extensions as needed:
openssl x509 -in partner-public.pem -noout -text
~~~

Attributes to check:

- **Subject / SAN:** describes the certificate identity per profile; for modern TLS hostname verification, check DNS SAN rather than CN alone.
- **Issuer / chain:** which CA signed the certificate; check both the intermediate chain and trust anchor.
- **Validity:** `notBefore` and `notAfter` relative to system time.
- **KeyUsage / ExtendedKeyUsage (EKU):** appropriate for TLS server/client or signing/encryption per policy?
- **Public key algorithm/size:** e.g., RSA or EC; must match the signing/encryption mechanisms supported by the SOAP stack and partner.
- **SHA-256 fingerprint:** helps verify the exact certificate identity during import/rotation, though it is **not** standalone proof of authorization.

To check whether a PKCS#12 file is structurally readable by OpenSSL:

~~~bash
openssl pkcs12 -in client-identity.p12 -info -noout
~~~

This command may prompt for a password; depending on OpenSSL/provider version, some legacy algorithms may require special compatibility flags. Do not conclude the password is wrong just because a newer OpenSSL rejects an older PFX using disabled algorithms; equally, **do not downgrade production cryptography** to keep using obsolete material without review.

**Avoid exporting the private key as plaintext PEM** for a "quick check". Doing so creates an extra copy of the private key on the filesystem that can end up in backups, caches, clipboards, or logs. If you must move a private key between keystores, use approved tools, store temporarily in a protected location, and securely delete it per policy, or use non-exportable HSM keys where available.

### 4.4. Distinguishing Certificate Export from Private Key Export

`keytool -exportcert` **exports the public certificate**, not the private key:

~~~bash
keytool -exportcert -rfc -keystore client-identity.p12 -storetype PKCS12 -alias soap-signing-2026 -file soap-signer-public.pem
~~~

The resulting `soap-signer-public.pem` sent to a partner **should contain only the public certificate**. The partner must verify its fingerprint/chain over a trusted channel before deciding to trust it.

When adding a certificate to a truststore, `-importcert` creates a **TrustedCertificateEntry**:

~~~bash
keytool -importcert -keystore partner-trust.p12 -storetype PKCS12 -alias partner-signing-ca -file partner-ca-public.pem
~~~

Before importing a certificate into a truststore, **verify its fingerprint and trust scope** from an independent trusted channel. Never blindly run `-noprompt` on a certificate downloaded from the Internet; importing changes **whom you trust**. Import only the exact leaf/CA dictated by the trust model—never trust an unrelated public CA or root just to make a test pass.

### 4.5. Generating a Key Pair in a Lab Environment

To study `PrivateKeyEntry` structure, you can generate a **lab-only self-signed certificate**:

~~~bash
keytool -genkeypair -alias soap-sign-lab -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 30 -dname "CN=soap-sign-lab.example.test,O=Example Lab" -keystore soap-lab.p12 -storetype PKCS12
~~~

This is **not** how production certificates are issued. In production, keys/certificates should be provisioned via PKI/CSR/CA or HSM with proper policies, validity periods, EKU/KeyUsage, and key material protection. A lab key pair created for XML signing is **not automatically suitable** as a TLS server certificate; hostname SAN, EKU, and chain may be missing.

### 4.6. Converting JKS to PKCS#12

A common migration operation:

~~~bash
keytool -importkeystore -srckeystore legacy-signing.jks -srcstoretype JKS -destkeystore signing-migrated.p12 -deststoretype PKCS12
~~~

Run this in an authorized environment with backup/rollback plans and proper password prompts. For keystores with multiple aliases, consider `-srcalias` and `-destalias` to migrate only approved entries. After conversion, **always** compare:

~~~text
Before: alias, entry type, certificate chain, fingerprint
After:  alias, entry type, certificate chain, fingerprint
~~~

and verify the private key **actually works** in signing/decryption/TLS tests for its intended purpose. Separate key-password vs store-password behavior can vary by provider/PKCS#12 implementation. Avoid changing format, alias, passwords, algorithms, and SOAP policies all at once, which makes root-cause analysis hard.

## 5. Inspecting Aliases with the Java KeyStore API

Inventory checks at startup or in tests catch misconfiguration **before real requests arrive**. Code can inspect aliases, entry types, certificate algorithms/validity, and chains **without printing private keys**.

~~~java
import java.io.InputStream;
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.util.Enumeration;

public final class KeyStoreInspector {

    private KeyStoreInspector() {}

    public static void inspect(
            InputStream input,
            char[] storePassword) throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        store.load(input, storePassword);

        Enumeration<String> aliases = store.aliases();
        while (aliases.hasMoreElements()) {
            String alias = aliases.nextElement();

            String type;
            if (store.entryInstanceOf(
                    alias, KeyStore.PrivateKeyEntry.class)) {
                type = "PRIVATE_KEY";
            } else if (store.entryInstanceOf(
                    alias, KeyStore.SecretKeyEntry.class)) {
                type = "SECRET_KEY";
            } else if (store.entryInstanceOf(
                    alias, KeyStore.TrustedCertificateEntry.class)) {
                type = "TRUSTED_CERT";
            } else {
                type = "OTHER";
            }

            System.out.printf("alias=%s type=%s%n", alias, type);

            if (store.getCertificate(alias) instanceof X509Certificate x509) {
                x509.checkValidity();
                System.out.printf(
                    "  publicKeyAlg=%s chainLength=%d%n",
                    x509.getPublicKey().getAlgorithm(),
                    store.getCertificateChain(alias) == null
                        ? 0 : store.getCertificateChain(alias).length);
            }
        }
    }
}
~~~

**Example assumptions:** `inspect` takes an `InputStream` closed by the caller and a `char[]` password sourced from a managed secret provider. It does **not** open file paths derived from SOAP request data. `checkValidity()` only checks date validity, **not trust paths or EKU purposes**; validate chains and policies separately when making trust decisions.

In real runtimes:

- Do not dump every alias and certificate subject into public logs.
- Alias names should come from application-whitelisted configuration, never chosen from SOAP requests.
- For private keys, verify entry type and capability/permissions at startup; never log `PrivateKey#getEncoded()` or key material.
- When an alias is missing, points to the wrong entry type, or its certificate is expired, **fail readiness/startup** per severity rather than waiting for the first live transaction.
- With PKCS#11/HSM keystores, reading/selecting aliases may depend on provider/session behavior and **keys may be non-exportable**; do not treat that as an error.

### 5.1. Retrieving a Private Key vs Retrieving a Certificate

~~~java
// Snippet inside an existing method:
// KeyStore store = ...;  (safely loaded)
String alias = "soap-signing-2026";

if (!store.entryInstanceOf(alias, KeyStore.PrivateKeyEntry.class)) {
    throw new IllegalStateException(
        "Selected alias has no private key entry");
}

X509Certificate certificate =
    (X509Certificate) store.getCertificate(alias);

// certificate.getPublicKey() is only the public key.
// The private key requires permissions and its key-entry password.
~~~

This is an illustrative snippet without passwords or private keys. If the application calls `getKey(alias, keyPassword)` or `getEntry(...)`, protect the `char[]` password, limit its scope, and never log it. Avoid calling `getKey` merely to inspect a truststore certificate: a trusted certificate entry **has no key**.

### 5.2. Why an Alias Name Cannot Verify Identity

An alias like `partner-signing` is an **operator-assigned label in a keystore**. If someone swaps the certificate under that same alias in an uncontrolled keystore, the label looks identical.

To verify a sender, combine:

1. Verifying the **cryptographic signature** over the exact signed SOAP parts.
2. Building and validating the **certificate chain/trust anchor** per policy.
3. Checking validity period, KeyUsage/EKU, and revocation checks where policy applies.
4. Mapping the **certificate identity** to a principal/partner authorized for the operation.
5. Enforcing SOAP security policy: timestamp/replay checks, signed parts, token references, and protected headers.

An alias selects a local key/cert entry; **it is not proof of identity or authorization**.

## 6. Selecting Keys by Purpose — The Most Important Decision Table

Before writing XML config or Java beans, map out **who owns the private key** and **which party performs the operation**.

| Purpose | Sender/Receiver | Required Key Material | Suitable Entry/Alias | Configuration Location |
| --- | --- | --- | --- | --- |
| **Outbound SOAP signing** | Sender A | **Private key A** and certificate chain A. | `PrivateKeyEntry`, e.g., `soap-signing-2026`. | WSS4J `securementSignatureCrypto` + `securementUsername` + private key password. |
| **Inbound SOAP verification** | Receiver B | Public certificate A and **trust/authorization policy**. | Trusted cert/CA or trust Crypto per policy. | WSS4J `validationSignatureCrypto`. |
| **Outbound SOAP encryption for B** | Sender A | **Public certificate B**. | B's certificate entry, e.g., `partner-encryption-2026`. | WSS4J `securementEncryptionCrypto` + `securementEncryptionUser`. |
| **Inbound SOAP decryption at B** | Receiver B | **Private key B** and password/key handle. | `PrivateKeyEntry`, e.g., `soap-decrypt-2026`. | WSS4J `validationDecryptionCrypto` + password callback. |
| **TLS server identity** | SOAP HTTPS server | Server private key, leaf certificate, chain. | `PrivateKeyEntry`, cert valid for hostname. | HTTPS container/`SSLContext`, not WSS4J signature alias. |
| **Verify TLS server** | HTTPS client | Trust anchors/CA and hostname validation. | `TrustedCertificateEntry`/OS/JDK truststore per policy. | JSSE `TrustManager`/HTTP sender `SSLContext`. |
| **mTLS client identity** | SOAP HTTPS client A | **Client A** private key/certificate. | `PrivateKeyEntry`, with `clientAuth` EKU when policy requires. | JSSE `KeyManager`/HTTP sender `SSLContext`. |
| **Verify mTLS client** | HTTPS server | Trusted client CA/cert and identity mapping. | Truststore/CA for mTLS clients. | TLS connector `TrustManager`/authorization. |
| **XML symmetric secret** | Per SOAP security policy | Secret key and matching callback/algorithm. | `SecretKeyEntry` if provider supports it. | WSS4J symmetric key callback, not defaulted like X.509. |

### 6.1. Two-Way Sequence Between Two SOAP Services

~~~mermaid
sequenceDiagram
    participant A as Orders SOAP Client A
    participant B as Payments SOAP Server B

    Note over A: Private signing key A
    Note over A: Public encryption cert B
    Note over B: Trusted signing cert/CA A
    Note over B: Private decryption key B

    A->>A: Sign request with private key A
    A->>A: Encrypt Body for public key B
    A->>B: HTTPS + WS-Security SOAP Envelope
    B->>B: Decrypt with private key B
    B->>B: Verify A's signature/trust
    B->>B: Validate XSD/authorization
    B-->>A: SOAP response/Fault per contract and policy
~~~

This diagram illustrates responsibilities, **not a fixed Encrypt/Signature order**: a WS-Security policy may require *sign-then-encrypt* or *encrypt-then-sign* and different signed/encrypted parts. Depending on the stack, outbound serialization order may differ from inbound verification order. Align with partners via policy and interoperability tests.

### 6.2. Can One Certificate Be Used for All Purposes?

Technically, a certificate/key pair can be issued with multiple purposes, yet **this is not recommended by default**. Reusing one private key for TLS client auth, SOAP signing, and decryption widens the blast radius if compromised and complicates rotation and access control.

Separate by **purpose** whenever feasible:

~~~text
tls-client-orders-2026       <- private key for mTLS
soap-sign-orders-2026        <- private key for WS-Security Signature
soap-decrypt-payments-2026   <- private key for inbound WS-Encryption
partner-encrypt-payments-v2  <- recipient's public certificate
partner-sign-ca-2026         <- trust anchor / signer trust per policy
~~~

Some systems or partners may mandate a shared certificate. In that case, evaluate KeyUsage/EKU, issuer, algorithm capabilities, rotation schedule, and access boundaries before approving the exception.

### 6.3. Matching Aliases Alone Does Not Guarantee Compatibility

Suppose A and B both have alias `payments` in PKCS#12:

~~~text
A: payments -> B's 2025 public certificate
B: payments -> B's 2026 private key
~~~

If B rotated to a new key pair while A still encrypts with the 2025 cert, B can decrypt only **if it retained the old private key and policy allows it**. Matching alias strings never guarantee matching public/private keys.

**Compare certificate fingerprints/public keys and lifecycles** rather than relying solely on alias names.

### 6.4. Certificate KeyUsage and EKU Must Be Checked

An X.509 certificate can carry extensions:

| Extension | What to Understand |
| --- | --- |
| `KeyUsage: digitalSignature` | Relevant to signing; verify alongside algorithm and certificate policy. |
| `KeyUsage: keyEncipherment` | Typically relevant for RSA key transport in matching profiles; do not assume EC keys work identically. |
| `KeyUsage: keyAgreement` | Relevant to certain key-agreement models, not equivalent to RSA key transport. |
| `ExtendedKeyUsage: serverAuth` | TLS server authentication when the verifier requires this EKU. |
| `ExtendedKeyUsage: clientAuth` | TLS client authentication (mTLS) when policy requires it. |
| `BasicConstraints: CA` | Distinguishes a CA certificate able to sign subordinate certs from a leaf cert. |

**There is no simple rule that "every certificate has one fixed EKU for all WS-Security cases"**: WS-Security signing/encryption eligibility depends on the profile, PKI policy, and WSS4J validation. However, when KeyUsage/EKU restrictions are present, **respect them**. A `serverAuth` certificate is not automatically valid for signing every SOAP operation.

## 7. WS-Security with Spring-WS: Crypto, Aliases, and Callbacks

In Spring-WS 4.1.x, **`org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor`** integrates Apache WSS4J 2.x into the client/server SOAP pipeline. Signing, verification, encryption, and decryption rely on `org.apache.wss4j.common.crypto.Crypto`. Spring-WS provides **`CryptoFactoryBean`** to build and configure `Crypto` from a keystore.

Separate **three levels of selection**:

~~~text
1. Choose key source:
     CryptoFactoryBean
       ├── keyStoreLocation = path/resource
       ├── keyStoreType = PKCS12/JKS/...
       └── keyStorePassword = store-level protection

2. Choose entry or certificate lookup criteria:
     securementUsername (signing)
     securementEncryptionUser (encrypting for recipient)
     KeyInfo/X509 identifiers + trust policy (verify/decrypt)

3. Authorize private key access:
     securementPassword or callback handler
       -> private key entry password / HSM PIN per provider
~~~

**Store password, private key password, and alias are not the same value.** Some PKCS#12 providers have constraints around per-entry passwords; do not randomly alter one of the three and assume failures happen at the SOAP layer.

### 7.1. Configuring CryptoFactoryBean with the Right Format

Spring-WS 4.1.4 Javadoc documents these setters:

| Setter | Role | Pitfall to Avoid |
| --- | --- | --- |
| `setKeyStoreLocation(Resource)` | Keystore source for Crypto. | Do not pass a standalone PEM certificate expecting a private key. |
| `setKeyStoreType(String)` | Physical format, e.g., `PKCS12`. | `KeyStore.getDefaultType()` is not always JKS. |
| `setKeyStorePassword(String)` | Password to open/verify the store. | Does not automatically replace the private-key entry password across all providers. |
| `setKeyStoreProvider(String)` | Keystore provider when required. | BCFKS/PKCS#11 introduce extra constraints/providers. |
| `setDefaultX509Alias(String)` | **Default** certificate alias in Crypto when KeyInfo omits info per WSS4J semantics. | **Does not replace** `securementUsername` for choosing the outbound signing key. |
| `setConfiguration(Properties)` | Advanced WSS4J Crypto properties. | Can override typed properties; avoid setting the same property in two places. |

**Never use library-documented default password values** in production deployments. Always load passwords from a managed secret manager/injection mechanism and verify the keystore path. Putting a keystore on the `classpath` can bake it into the JAR/container image: **never embed production private keys into shared images**.

### 7.2. Configuring Outbound SOAP Signing by Private Key Alias

The following Spring configuration uses `CryptoFactoryBean` and `Wss4jSecurityInterceptor` in Spring-WS 4.1.x. Passwords are read from **environment-supplied protected configuration**, with no secret literals in source code:

~~~java
package com.example.orders.security;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.core.io.FileSystemResource;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;

@Configuration
public class SoapSigningConfig {

    @Bean
    public Crypto signingCrypto(Environment env) throws Exception {
        CryptoFactoryBean factory = new CryptoFactoryBean();
        factory.setKeyStoreLocation(
            new FileSystemResource("/run/secrets/soap-signing.p12"));
        factory.setKeyStoreType("PKCS12");
        factory.setKeyStorePassword(
            env.getRequiredProperty("soap.signing.storePassword"));
        factory.afterPropertiesSet();
        return factory.getObject();
    }

    @Bean
    public Wss4jSecurityInterceptor outboundSigner(
            @Qualifier("signingCrypto") Crypto crypto,
            Environment env) {

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setSecurementActions("Signature");
        interceptor.setSecurementUsername("soap-signing-2026");
        interceptor.setSecurementPassword(
            env.getRequiredProperty("soap.signing.keyPassword"));
        interceptor.setSecurementSignatureCrypto(crypto);
        interceptor.setSecurementSignatureKeyIdentifier(
            "DirectReference");
        return interceptor;
    }
}
~~~

**Assumptions:** secrets `soap.signing.storePassword` and `soap.signing.keyPassword` are injected via secure deployment mechanisms; only the application has read access to `/run/secrets/soap-signing.p12`; alias `soap-signing-2026` is genuinely a `PrivateKeyEntry`. The example path suits a Linux container runtime and must be adjusted for other environments. `factory.afterPropertiesSet()` is needed here because `CryptoFactoryBean` is instantiated manually inside the method before calling `getObject()`; a `CryptoFactoryBean` declared directly as a Spring bean has its lifecycle managed automatically.

**This configures a signing interceptor, not yet attached to `WebServiceTemplate`.** On a client, register it as a `ClientInterceptor` on the template per your Spring-WS API; on a server endpoint, register it in the appropriate interceptor chain. Do not leave the bean unused.

`DirectReference` embeds/references the X.509 certificate per WS-Security policy; it **does not** turn an untrusted certificate into a trusted one. The partner must still validate the signer, signed parts, chain, and operation permissions. When policy specifies `IssuerSerial` or another key identifier, configure per agreement; do not apply `DirectReference` arbitrarily.

### 7.3. Wiring the Interceptor to a Client WebServiceTemplate

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

// Inside a @Bean method that already has template, marshaller, and sender:
void attachSecurity(
        WebServiceTemplate template,
        Wss4jSecurityInterceptor signer) {

    template.setInterceptors(new ClientInterceptor[]{signer});
}
~~~

`Wss4jSecurityInterceptor` is supported by Spring-WS for both client and server security pipelines. This method snippet is **not a complete client configuration**; JAXB/WSDL/SOAPAction/TLS sender and exception handling must still be configured separately.

For requests requiring both signing and encryption, configure the **right order of WS-Security actions within the policy**, rather than blindly registering two interceptors and assuming the output matches the partner's WS-Security standard. Test the full SOAP Header, signed/encrypted parts, and response decryption/verification on both sides.

### 7.4. Verifying Inbound Signatures: Crypto Trust and Signer Identity

When receiving signed SOAP messages, the server uses `validationActions=Signature` and `validationSignatureCrypto` to verify:

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

// crypto is built from approved trust stores/material.
Wss4jSecurityInterceptor verifier =
    new Wss4jSecurityInterceptor();
verifier.setValidationActions("Signature");
verifier.setValidationSignatureCrypto(trustedSignerCrypto);
~~~

`trustedSignerCrypto` is an application-managed `Crypto` configured with approved trust anchors/certificates; this is an **illustrative snippet** without full variable declarations. Depending on the WSS4J Crypto/provider, trust checking may rely on a keystore/truststore holding certificates/CAs; verify **proper chain policy, issuer constraints, and identity mapping**.

**Do not merely check that the signature is structurally valid.** If an outsider signs XML with their own certificate, the signature math succeeds, yet that sender is not an authorized Orders partner. Validate the trusted CA/issuer/chain, validity/revocation per policy, and map the certificate identity to an authorized principal/tenant/operation.

For a `wsse:BinarySecurityToken` embedded in a request, the token carries a **public certificate** and does not prove that certificate is trusted. Never "auto-trust whatever certificate arrives in the SOAP Header" just to make tests pass.

### 7.5. Outbound Encryption: Using the Recipient's Public Certificate

When A sends encrypted SOAP messages to B:

~~~java
Wss4jSecurityInterceptor encryptor =
    new Wss4jSecurityInterceptor();

encryptor.setSecurementActions("Encrypt");
encryptor.setSecurementEncryptionUser(
    "partner-encryption-2026");
encryptor.setSecurementEncryptionCrypto(
    recipientPublicCertificateCrypto);
~~~

`recipientPublicCertificateCrypto` must contain **B's vetted public certificate** (right recipient, algorithm, validity, policy); alias `partner-encryption-2026` is A's local entry name for B's certificate.

**Encryption does not require B's private key on A**, and encryption alone **does not authenticate sender A**. If the contract requires authentication, add `Signature` per policy.

Conversely, if the alias points to **A's** public certificate, the message is encrypted for A and **B will be unable to decrypt it**. That is an alias selection error, not an XSD/JAXB error.

### 7.6. Inbound Decryption: Recipient's Own Private Key + Password Callback

Per the Spring-WS 4.1.4 reference, a SOAP message containing `xenc:EncryptedKey` is typically handled using `validationActions=Encrypt`, `validationDecryptionCrypto` holding the recipient's private key, and a callback supplying the password to unlock the private key:

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
import org.springframework.ws.soap.security.wss4j2.callback.KeyStoreCallbackHandler;

// Inside a @Bean method so Spring manages lifecycle:
KeyStoreCallbackHandler callback =
    new KeyStoreCallbackHandler();
callback.setPrivateKeyPassword(
    env.getRequiredProperty("soap.decrypt.keyPassword"));

Wss4jSecurityInterceptor decryptor =
    new Wss4jSecurityInterceptor();
decryptor.setValidationActions("Encrypt");
decryptor.setValidationDecryptionCrypto(
    recipientPrivateKeyCrypto);
decryptor.setValidationCallbackHandler(callback);
~~~

`env` and `recipientPrivateKeyCrypto` must be supplied via dependency injection. **In real configurations, declare the callback as a Spring-managed bean** so `afterPropertiesSet()` runs if required by its lifecycle; do not treat this snippet as a standalone program.

During decryption, WSS4J uses `KeyInfo`/`EncryptedKey` details and the crypto configuration to locate the matching private key. Never assume simply matching the sender's alias string is enough. **The recipient must hold the actual private key matching the public certificate the sender used to encrypt.**

### 7.7. SecretKeyEntry Does Not Replace an X.509 Private Key

Some WS-Security profiles use symmetric secret keys with `ds:KeyName` or custom mechanisms. `KeyStoreCallbackHandler` offers `setSymmetricKeyPassword` and `setKeyStore` to support those callbacks. However:

- Do not choose a `SecretKeyEntry` in place of a `PrivateKeyEntry` in X.509 RSA key transport flows.
- Never place a symmetric key into the SOAP Header in plaintext.
- Check whether `JCEKS`/`PKCS12`/your provider actually supports secret key entries as required by the profile.
- Choose encryption/signing modes per WS-Security policy and client/server capabilities, not by guessing from alias names.

### 7.8. Do Not Confuse defaultX509Alias with "Enforcing a Single Signer"

`CryptoFactoryBean#setDefaultX509Alias` sets the default certificate alias under WSS4J semantics—for example, when `KeyInfo` omits sufficient lookup details. It is **not an authorization mechanism** and does not automatically make an incoming signer trusted.

For outbound signing, the key-selection property is `securementUsername`; for outbound encryption, the recipient-certificate property is `securementEncryptionUser`. For inbound signatures, WSS4J can extract the signer cert from `KeyInfo`/tokens, yet trust and identity mapping must still be enforced. For inbound decryption, you need the private key/crypto and password callback, not merely a public certificate.

## 8. TLS and mTLS: Aliases Are Selected by JSSE KeyManager

TLS and WS-Security protect different layers:

~~~mermaid
flowchart TD
    A["WebServiceTemplate + JAXB"] --> B["WS-Security WSS4J"]
    B --> C["SOAP Envelope: Signature/Encrypt"]
    C --> D["HTTP sender: JDK HttpClient / Apache"]
    D --> E["JSSE SSLContext"]
    E --> F["KeyManager: selects local TLS identity"]
    E --> G["TrustManager: verifies remote certificate"]
    F --> H["TLS handshake"]
    G --> H
    H --> I["HTTPS SOAP endpoint"]
~~~

**There is no single "SOAP alias" automatically understood by JSSE.** When WSS4J signs XML, it uses `securementUsername` to pick a private key entry. When a TLS client performs mTLS, **JSSE `KeyManager`** selects a certificate/private key entry matching handshake constraints (key algorithm, accepted issuers, policy, sometimes SNI/peer info)—it **does not read `securementUsername`** from WSS4J.

### 8.1. SSLContext Model for an mTLS SOAP Client

The pure Java example below accepts **two separate sources**: an identity keystore for client authentication and a truststore to verify the server.

~~~java
import java.io.InputStream;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class TlsContextFactory {

    private TlsContextFactory() {}

    public static SSLContext createMtlsContext(
            InputStream clientIdentityP12,
            char[] identityStorePassword,
            char[] privateKeyPassword,
            InputStream trustedServersP12,
            char[] trustStorePassword) throws Exception {

        KeyStore identity = KeyStore.getInstance("PKCS12");
        identity.load(clientIdentityP12, identityStorePassword);

        KeyStore trust = KeyStore.getInstance("PKCS12");
        trust.load(trustedServersP12, trustStorePassword);

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(identity, privateKeyPassword);

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            kmf.getKeyManagers(),
            tmf.getTrustManagers(),
            new SecureRandom());

        return context;
    }
}
~~~

**Scope:** the caller manages closing the `InputStream`s and protecting/clearing the `char[]` passwords across their lifecycle. The example assumes **the PKCS#12 provider allows `KeyManagerFactory` to recover the private key using the supplied password**. With multiple entries having distinct passwords or with an HSM, use an explicit `KeyStore.Builder`/`KeyManager`/provider strategy rather than assuming one password unlocks every key. `trustedServersP12` must hold **approved trust anchors**, not unverified public certs.

To attach the `SSLContext` to the JDK sender:

~~~java
import java.net.http.HttpClient;
import org.springframework.ws.transport.http.JdkHttpClientMessageSender;

// sslContext built by the method above after loading secrets.
HttpClient httpClient = HttpClient.newBuilder()
        .sslContext(sslContext)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkHttpClientMessageSender sender =
        new JdkHttpClientMessageSender(httpClient);

// Attach sender to WebServiceTemplate via setMessageSender(sender).
~~~

**Applicable only when your Spring-WS version includes `JdkHttpClientMessageSender`.** Older Spring-WS releases require a different sender; how `SSLContext`/`KeyManager`/`TrustManager` are wired depends on the HTTP stack in use. Having a client private key in `SSLContext` **does not prove** the server requires or accepts mTLS: test the handshake against a server with client certificate authentication enabled.

### 8.2. How Does JSSE Choose a TLS Alias?

`X509KeyManager` and `X509ExtendedKeyManager` define methods:

~~~java
String chooseClientAlias(
    String[] keyType,
    java.security.Principal[] issuers,
    java.net.Socket socket);

String chooseServerAlias(
    String keyType,
    java.security.Principal[] issuers,
    java.net.Socket socket);

// When TLS client runs on SSLEngine:
String chooseEngineClientAlias(
    String[] keyType,
    java.security.Principal[] issuers,
    javax.net.ssl.SSLEngine engine);
~~~

These declarations are **illustrative signatures**, not a standalone compilable class. The key manager inspects supported key types, issuer constraints, and provider capabilities to select a local identity; for server identities, SNI can also participate. A keystore containing two `PrivateKeyEntry` items does not guarantee JSSE picks the same alias as WSS4J.

| Mechanism | Alias Controlled By | Key Difference |
| --- | --- | --- |
| TLS server private key | HTTPS connector/JSSE `KeyManager` and possibly container key-alias option. | Certificate must match DNS SAN/hostname and `serverAuth`/policy. |
| mTLS client private key | JSSE `KeyManager`, key type/issuer/handshake. | Not chosen from `Wss4jSecurityInterceptor#setSecurementUsername`. |
| SOAP outbound signature | WSS4J `securementUsername` + Crypto. | Signs SOAP parts per WS-Security policy. |
| SOAP outbound encryption | WSS4J `securementEncryptionUser` + Crypto public cert. | Selects recipient's certificate, not necessarily the TLS peer cert. |

When you must pin an mTLS alias, the simplest approach is usually a **dedicated identity keystore containing only the private key/cert authorized for that endpoint**. If a shared multi-alias keystore is unavoidable, use a **properly designed and tested `KeyManager` wrapper/provider covering both `Socket` and `SSLEngine`** instead of switching aliases post-handshake. Never return an alias incompatible with the requested issuer or key algorithm just to "force" a certificate.

### 8.3. Server SSL Certificate Differs from SOAP Signing Certificate

A server at `https://orders.example.test/ws` might:

- Use `tls-orders.example.test` `PrivateKeyEntry` as its TLS server identity.
- Use `soap-signing-orders-2026` `PrivateKeyEntry` to sign SOAP responses.
- Use `soap-decrypt-orders-2026` `PrivateKeyEntry` to decrypt SOAP requests.
- Use partner public certificates to verify request signatures.
- Use an mTLS trust policy to verify transport client certificates.

**They can overlap in a specific deployment, but never assume so by default.** Rotating a TLS server certificate does not force the SOAP Signature certificate to rotate, and vice versa. Rotation procedures must define the exact scope of each key.

In Spring Boot, embedded-server TLS properties such as `server.ssl.key-store`/`server.ssl.key-alias` (when supported by the version) configure the HTTPS connector. They **do not** override `securementUsername` in WSS4J. For a SOAP **client**, `server.ssl.*` on a server application does not automatically configure outbound `WebServiceTemplate`; configure an `SSLContext`/HTTP sender on the client instead.

### 8.4. TLS TrustManager Differs from WS-Security Crypto Trust

A Spring-WS client can complete an HTTPS connection because the partner's TLS certificate is trusted, yet still reject the **SOAP response signature** if the WS-Security signer uses a different certificate not trusted by WSS4J `Crypto`.

Conversely, WSS4J may trust the signer's certificate, yet if the TLS server certificate is expired or has a hostname mismatch, the connection **never establishes** so there is no SOAP message to verify.

~~~text
TLS trust:
  who owns the HTTPS endpoint on this connection?

WS-Security signature trust:
  who signed this SOAP message/parts, is the chain trusted,
  and is that identity authorized for this operation?
~~~

Never treat a **passing TLS handshake** as justification to omit `validationSignatureCrypto` when the WSDL/WS-Security policy requires signing. Likewise, never use an accept-all `TrustManager` to bypass errors; that removes a critical security boundary.

## 9. Protecting Private Keys and Passwords in Spring-WS Deployments

Selecting the right alias still leaves major security exposure if keys are distributed unsafely.

### 9.1. Preferred Storage Approaches

| Storage Approach | Advantages | Risks / Controls Needed |
| --- | --- | --- |
| Secret manager + read-only mounted file | Keeps secrets out of source/images; supports rotation/access policies. | Enforce file permissions, lifecycle, audit, reload. |
| Encrypted PKCS#12/JKS file on protected volume | Easy JDK/WSS4J integration. | Keep password separate from file with strict permissions; encrypt backups. |
| HSM/PKCS#11 or cloud key service | Can keep private keys non-exportable and audit key operations. | Provider compatibility, latency, sessions, failover, WSS4J integration. |
| Certificate-only trust bundle | Contains no private key, easy to distribute. | Importing wrong CA or overly broad trust opens spoofing risk. |
| Classpath JAR containing production private key | Convenient to build, yet **should not be the default**. | Private key gets copied into images, artifacts, developer laptops, backups. |
| Environment variable holding password | Easy to inject into apps. | Can leak via process environment, diagnostics, or deployment logs; restrict runtime access. |

**Never store production private keys as plain PEM files in repositories**, even private ones. Keystore files must have least-privilege permissions, encryption in transit/at rest, and access audit trails.

### 9.2. Store Password vs Private Key Password

A keystore can involve:

~~~text
store password     -> load/verify container integrity
entry password     -> recover protected private key/secret key
HSM PIN/credential -> open session or authorize key handle usage
~~~

In the Spring-WS examples:

~~~text
CryptoFactoryBean.keyStorePassword         = store password
Wss4jSecurityInterceptor.securementPassword = signing key password
KeyStoreCallbackHandler.privateKeyPassword = decryption key password
~~~

Some PKCS#12 implementations require or conventionally use identical store and key passwords; behavior varies by JDK/provider, so do not assume passwords are always separate as in JKS. If `UnrecoverableKeyException` occurs, distinguish a valid store password with a **wrong entry password** from an entry that has no private key.

A password is only one file-protection layer; if the app process can read both the password and the private key, a compromised process account can use the key. Restrict application privileges, host/network boundaries, secret auditing, and key lifetimes.

### 9.3. Every Private Key Needs a Clear Owner and Purpose

Maintain an internal registry table:

| Field | Illustrative Example |
| --- | --- |
| Key purpose | Outbound SOAP signing |
| Owning application | orders-client |
| Environment | staging |
| Keystore type/location | PKCS12, secret-mounted path |
| Alias | `soap-sign-orders-2026` |
| Certificate SHA-256 fingerprint | Hash tracked in registry, never copied carelessly |
| Issuer/expiry | Approved CA, expiration date |
| Trusting parties | payments-partner |
| Rotation owner & contact | Designated Security/Platform team |
| Revocation plan | Trust/cert revocation and partner update procedure |
| Rollback/key retention | Allowed window to keep old key for historical payloads |

Avoid vague alias names like `prod-key`/`main` in multi-key, multi-purpose systems without a registry; ambiguous names make cutovers dangerous.

## 10. Rotating Keys and Certificates Without Breaking SOAP

In SOAP systems, rotation is more than swapping a `.p12` file on the server. Track **who needs the private key, who needs the public cert, and whether old keys are still required to decrypt in-flight data**.

### 10.1. SOAP Signing Rotation

~~~mermaid
sequenceDiagram
    participant A as Orders (sender)
    participant B as Payments (verifier)

    Note over A,B: Currently signing with cert A-old
    A->>B: Deliver public cert A-new over authenticated channel
    B->>B: Trust both A-old and A-new during transition window
    B-->>A: Confirm readiness
    A->>A: Switch securementUsername to A-new
    A->>B: SOAP signed by private key A-new
    B-->>A: Signature/trust OK
    Note over A,B: After approved window: remove trust for A-old
~~~

Rules:

1. Issue a **new key pair and certificate** with the right purpose and scope.
2. Distribute the **new public certificate/chain** to verifiers via a trusted channel.
3. Enable **overlapping trust** during a controlled transition window if policy permits.
4. Switch the sender's signing alias and verify live transactions and Fault behavior.
5. Remove old trust once old traffic drains and retention windows pass.
6. If the private key is suspected compromised, **do not** maintain normal overlap; follow incident response and emergency revocation.

Watch out for identity mapping: when a new certificate shares the subject yet has a different key/fingerprint, some receivers treat it as a different identity. Never assume "same CN = same partner".

### 10.2. SOAP Encryption/Decryption Rotation

When A encrypts for B:

~~~text
A: encrypts outbound with public cert B-new
B: decrypts inbound with private key B-new
B: may temporarily retain private key B-old for older/in-flight messages
~~~

**Safe sequence:** B prepares decryption with the new private key first, and only then does A switch to the new public certificate. If A switches too early, B lacks the matching key and returns Faults. If B deletes the old key too early, messages encrypted just before cutover fail to decrypt.

Retain old decryption keys **only as long as required by retention, queue depth, and policy**. Never keep them indefinitely "just in case". For long-term encrypted archives, establish separate key escrow/archival/re-encryption policies independent of SOAP transit.

### 10.3. TLS Certificate Rotation

TLS server rotation affects SAN/hostname, CA chains, SNI, and connector reloads. TLS client/mTLS rotation affects server trust and `KeyManager` alias selection. These steps are independent of SOAP WS-Security certificate rotation unless the system intentionally shares keys.

Replacing a file on a volume **does not guarantee** `SSLContext`, `CryptoFactoryBean`, or `Wss4jSecurityInterceptor` picks up the new material: many components **cache `KeyStore`/`Crypto`/`SSLContext`** in memory. You may need bean reload/reinitialization or a rolling restart. Check your exact framework/version to see whether hot reload is supported.

### 10.4. Rotation Must Include Negative Tests

Beyond verifying the new certificate **passes**, verify:

- The new alias is `PrivateKeyEntry` or `TrustedCertificateEntry` as required by its purpose.
- The old certificate is rejected **after** the overlap window ends.
- Public cert A cannot decrypt private key B; data encrypted with B-old decrypts only while B-old remains allowed.
- Expiry, revocation, and policy violations fail safely.
- Debug logs never print private keys, passwords, or full decrypted SOAP payloads.
- Timeouts/retries do not trigger duplicate side effects during cutover.

## 11. Testing Keystores, Aliases, and End-to-End Security

You cannot conclude "WS-Security works" just because a keystore loads. Verify **entry types, purpose alignment, and that both sides sign/encrypt/verify/decrypt per policy**.

### 11.1. Startup Checks Before SOAP Requests Arrive

A startup or liveness check might verify:

~~~text
[OK]   store loaded, type PKCS12
[OK]   alias soap-signing-2026 is PrivateKeyEntry
[OK]   signing cert is time-valid, algorithm compatible
[OK]   alias partner-encryption-2026 has public X.509 cert
[OK]   alias soap-decrypt-2026 is PrivateKeyEntry
[OK]   configured trust anchors match approved fingerprints
[WARN] soap-decrypt-2025 retained for bounded rotation window
~~~

This output is **illustrative**, not default Spring-WS logging. **Never print passwords, private keys, keystore bytes, or sensitive certificate subjects/serials in widely shared logs.**

Do not run startup tests that actually sign/decrypt with production keys if audit/HSM rules prohibit it; rely on test operations, permission checks, and key-provider metrics. For HSMs, classify and alert clearly on availability and permission failures.

### 11.2. SOAP Key Purpose Test Matrix

| Scenario | Setup | Expected |
| --- | --- | --- |
| Valid signing | `securementUsername` points to A's `PrivateKeyEntry`. | B verifies signature and certificate trust; endpoint processes request. |
| Missing signing alias | Wrong `securementUsername`. | Fails explicitly; never silently signs with another key. |
| Signing alias points to `trustedCertEntry` | Public cert present without private key. | Cannot sign; fails closed. |
| Wrong store password | Keystore load rejected. | Crypto not created / request not sent; secret not logged. |
| Wrong private key password | Store loads, yet private key cannot be recovered. | Sign/decrypt fails, classified as key-access error. |
| Signer cert untrusted | Signature mathematically valid, yet issuer/identity unapproved. | B rejects with appropriate security result. |
| Signer cert expired | Certificate outside validity period. | Rejected per validation policy; not bypassed because signature matches. |
| Signature tampered | XML Body or signed Header modified post-signing. | Signature validation fails; never reaches business service. |
| Wrong parts signed | Body valid, yet policy requires signing another Header. | Rejected for policy mismatch; inspect signed parts. |
| Encrypted for right recipient | A uses B's cert, B holds B's private key. | B decrypts and validates SOAP/XSD. |
| Encrypted for wrong recipient | A uses C's cert or retired B-old cert. | B cannot decrypt; no plaintext fallback. |
| Decryption missing private key | B holds only public cert. | Fails; public certificate cannot replace private key. |
| Decryption wrong password | B has private key, yet callback password is wrong. | Fails without dumping encrypted key/plaintext. |
| Valid TLS server certificate | Valid chain/hostname. | HTTP sender connects over HTTPS. |
| Wrong TLS hostname | Cert SAN mismatches endpoint. | TLS fails; no fake SOAP Fault generated. |
| Unsuitable mTLS alias | Keystore has private key, yet issuer/key type mismatched. | Handshake rejected; never "fix" via WSS4J alias. |
| Truststore improperly broadened | Unknown CA imported. | Security gate/test catches trust policy drift. |
| PKCS12/JKS migration | Store format and key password converted. | Entry count/type, alias, fingerprint, and operations remain intact. |
| Signer rotation | A switches to A-new, B already trusts A-new. | New accepted; old follows overlap policy. |
| Encryption rotation | A switches to B-new after B has private key B-new. | New messages decrypt; old follows retention policy. |
| Concurrent multi-partner traffic | Multiple tenants/partners, multiple aliases. | No cross-tenant private key/cert mix-ups. |

**Specifically:** tests must separate **TLS server cert verification** from **SOAP signature verification**. A Spring-WS test using a mock sender bypasses the HTTP network and cannot test `SSLContext` alias selection. Partner tests must check more than HTTP 200: verify SOAP Faults, Security Headers, JAXB responses, XSD validation, and correlation.

### 11.3. What Do MockWebServiceServer and MockWebServiceClient Test?

- `MockWebServiceServer` verifies that `WebServiceTemplate` marshals SOAP requests and handles responses/Faults; when testing WSS4J client interceptors, make sure the test context actually registers the interceptor. **Do not** rely on it to prove mTLS handshakes or `KeyManager` alias selection.
- `MockWebServiceClient` exercises server-side endpoint mappings/adapters/interceptors inside the `ApplicationContext`; it helps verify signature validation failures, yet **does not** prove container TLS certificates or gateway client-certificate authentication.
- For signing/encryption, add **integration tests between two SOAP stacks or two application contexts** using separate test keys: sign→verify, encrypt→decrypt, success and negative security Faults, signed parts, and trust mapping per policy.
- For TLS/mTLS, run **tests over a real HTTPS server** with test trust roots/lab certificates, not just raw SOAP XML tests.

### 11.4. Two-Sided Java and .NET End-to-End Tests

A .NET/WCF partner may use PKCS#12/Windows certificate stores and different WS-Security `KeyInfo` formats than Spring-WS. Minimum test suite:

1. Confirm WSDL/XSD, SOAP 1.1/1.2, `SOAPAction`, and WS-Addressing if required by contract.
2. Verify signer public certificate, chain, **local-only** alias selection, and wire `KeyInfo` format.
3. Verify signature, digest, canonicalization methods, signed parts, and security timestamp.
4. Verify XML Encryption: recipient cert, key transport, content encryption algorithms, and `EncryptedKey` `KeyInfo`.
5. Verify TLS server hostname/SAN and mTLS chain when required.
6. Verify signed/encrypted responses and Faults per contract, not just requests.
7. Test coordinated signer and recipient rotation cutover timing.
8. Use only approved test keys/certificates; never put production credentials in fixtures.

A certificate can be readable by both Java and .NET while **SOAP Signature still fails** due to differences in XML canonicalization, security header order, key identifiers, or signed parts. That is not automatically a PKCS#12 bug.

## 12. Troubleshooting: Identify the Right Error Category Before Changing Aliases

An exception mentioning "certificate" or "key" does not pinpoint whether the issue is **format**, **password**, **alias**, **trust**, **TLS**, or **WS-Security**. Start at the first failing step.

| Symptom | Possible Cause | First Checks |
| --- | --- | --- |
| `Invalid keystore format` | JKS chosen for a PKCS#12 file, corrupt file, or unsupported provider. | Verify `-storetype`, inspect file/format in test env; do not blindly rename extensions. |
| `Keystore password was incorrect` | Wrong store password, incompatible legacy encoding/provider/algorithm. | Check secret source password, type/provider/JDK, open with matching `keytool` version. |
| `UnrecoverableKeyException` | Wrong private key password, incompatible key protection. | Distinguish **store password** from **key password**; check `PrivateKeyEntry` alias. |
| `Alias not found` | Wrong name/case or alias changed during migration. | Run `keytool -list` on the actual store; verify config and deployed artifact version. |
| `Cannot find private key` | Alias points to `trustedCertEntry` or key absent from store. | Check entry type and key permissions, not merely certificate presence. |
| Outbound signing password error | WSS4J `securementPassword` mismatches key entry. | Cross-check `PrivateKeyEntry`/callback and secret source; do not debug-print passwords. |
| Outbound signing uses wrong certificate | Wrong `securementUsername` or `Crypto` points to wrong file. | Verify alias, fingerprint, and keystore location. |
| SOAP signature mathematically valid yet rejected | Signer untrusted/unauthorized or wrong signed parts. | Check `validationSignatureCrypto`, certificate chain, KeyUsage/policy, partner mapping. |
| `FailedCheck`/`InvalidSecurity` SOAP Fault | Wrong signature, trust, encryption, token, or action order. | Inspect WSS4J security events and sanitized Fault code/detail. |
| SOAP decryption fails after rotation | Sender uses new cert before receiver has key, or old key removed. | Compare recipient public cert fingerprint with B's private key inventory. |
| SOAP encrypted with sender's own public cert | `securementEncryptionUser` points to wrong recipient. | Verify recipient certificate per contract. |
| TLS `PKIX path building failed` | Cannot build chain to a trusted anchor. | Check TLS truststore, intermediate CAs, issuer, policy/hostname; never disable cert checks. |
| TLS hostname mismatch | SAN mismatches endpoint or proxy/SNI misconfigured. | Check DNS SAN, WSDL HTTPS address, SNI, and TLS connector. |
| mTLS handshake fails | Client lacks suitable private key/omits cert, or server rejects it. | Check `KeyManager` selection, `clientAuth` EKU, issuers, server trust and policy. |
| TLS OK yet SOAP Signature Fault | Two separate trust layers. | Check WSS4J Crypto/trust and signed parts; do not blindly edit TLS stores. |
| SOAP Signature OK yet TLS fails before send | TLS failed; no SOAP response exists. | Check JSSE truststore/identity/hostname and proxy connectivity. |
| `KeyStore.getDefaultType()` changed after JDK upgrade | Default format differs from legacy runtime. | Explicitly specify store type; check `java.security` and JDK runtime. |
| PKCS#12 readable in Java yet fails in another OpenSSL | Legacy protection algorithm/provider or incompatible import. | Check tool versions, algorithm profile, and approved migration plan. |
| Same alias yet different key fingerprint | File/certificate rotated or wrong environment targeted. | Check registry inventory, fingerprint, subject/issuer/validity. |
| Truststore has signer cert yet rejected | Mismatch in chain/trust/identity/revocation/policy/signed parts. | Don't just count entries; inspect the actual trust decision. |
| `.p12` replaced on disk yet service uses old cert | Cached Crypto/`SSLContext`/`KeyManager`. | Check lifecycle/reload/rolling restart and active presented certificate. |
| Multiple keys present yet JSSE picks unwanted alias | `KeyManager` selects automatically by algorithm/issuers/SNI. | Simplify identity store or test a custom `KeyManager` wrapper. |
| Mock tests pass, production mTLS fails | Mocks skip network/TLS. | Run real HTTPS/mTLS connector tests with lab certificates. |

### 12.1. Layered Investigation Workflow

~~~mermaid
flowchart TD
    A["SOAP client/server reports certificate or key error"] --> B{"Did KeyStore load?"}
    B -- "No" --> C["Format/provider/store password/location"]
    B -- "Yes" --> D{"Alias and entry type match?"}
    D -- "No" --> E["Alias/case/PrivateKeyEntry vs TrustedCert"]
    D -- "Yes" --> F{"TLS handshake error?"}
    F -- "Yes" --> G["SSLContext, KeyManager, TrustManager, SAN/chain"]
    F -- "No" --> H{"SOAP security Fault?"}
    H -- "Yes" --> I["Signature, Crypto, recipient key, KeyInfo, policy"]
    H -- "No" --> J["XSD/WSDL/JAXB/business, other transport"]
    I --> K["Check rotation, cert fingerprint, and partner tests"]
~~~

**Never swap production keystores by guesswork.** Collect the exception type, pipeline step, timestamp, configured alias (when permitted), approved SHA-256 fingerprint, and correlation ID; never collect raw private keys or passwords for debugging.

### 12.2. TLS/WS-Security Logging Can Leak Sensitive Data

JSSE supports TLS debugging via runtime options like `javax.net.debug`; WSS4J also offers detailed loggers. These tools are helpful in **isolated test environments**, yet can emit certificates, security headers, peer metadata, and sometimes more sensitive data than expected.

- Never enable full DEBUG/TRACE on production traffic just to "see which alias is used" without review and approval.
- Never log raw `wsse:Security`, `UsernameToken`, customer-bearing SOAP Bodies, or passwords.
- Prefer logging **error category, operation, correlationId, approved certificate fingerprint, key purpose, and version**, never key material.
- Monitor TLS handshake failures, SOAP Fault rates, certificate expiry alarms, and controlled rotation events.
- If a log leaks a secret, treat it as a data/credential incident—not just a log line to delete from a dashboard.

## 13. Scenario Exercises with Suggested Answers

### Scenario A — Has a Certificate, Yet Cannot Sign

`keytool -list -v` shows alias `orders-signing` is a `trustedCertEntry`. The application sets `securementUsername=orders-signing` and runs `securementActions=Signature`.

**Answer:** A `trustedCertEntry` holds no private key. You need the **sender's own `PrivateKeyEntry`** with its chain and key password, or a suitable HSM key handle. A public cert alone only supports verification or encryption for a recipient. You cannot export a private key from a PEM certificate because it is not there.

### Scenario B — Encrypting with Your Own Private Key

Client A has two aliases: `my-signing-key` holding A's private key and `partner-encrypt-cert` holding B's public cert. A developer sets `securementEncryptionUser=my-signing-key`.

**Answer:** In X.509 XML Encryption, A must encrypt for **recipient B's public certificate**. Encrypting with A's public cert means only the holder of A's private key can decrypt it—B cannot read it. Point `securementEncryptionUser` to `partner-encrypt-cert` and test B's decryption.

### Scenario C — TLS Handshake Passes Yet WSS4J Rejects the Signature

The Java client succeeds over HTTPS and receives a SOAP Fault about an invalid/untrusted signature. The team plans to edit `javax.net.ssl.trustStore` to "trust the SOAP certificate".

**Answer:** TLS and WS-Security maintain separate trust policies. Check `validationSignatureCrypto`, the signer certificate chain, signed parts, and identity mapping. The JVM TLS truststore is not automatically used as the WS-Security truststore unless WSS4J `Crypto` is explicitly bound to it and policy permits.

### Scenario D — Identical Aliases in Two Keystores

Both A and B have alias `mycert`. A encrypts using A's own certificate while B holds a completely different private key, yet the team believes "matching aliases" enables decryption.

**Answer:** An alias is a local label, **not a shared key pair**. Check the public-key/certificate fingerprint A actually used against B's matching private key. Renaming an alias string does not make two key pairs match.

### Scenario E — mTLS Selects the Wrong Certificate After Rotation

The client keystore contains `tls-client-2025` and `tls-client-2026`. WSS4J picks `soap-signing-2026` properly, yet the gateway rejects mTLS.

**Answer:** The WSS4J signing alias **does not control** TLS identity. Inspect which client cert JSSE `KeyManager` selects based on key types, issuers, and provider; ideally limit the endpoint's identity keystore or use a `KeyManager` with a tested alias policy. Also check gateway trust and authorization.

### Scenario F — Converting a JKS File to P12

After `keytool -importkeystore`, the service on a newer JDK loads the file yet fails to sign SOAP messages. Logs report the old alias does not exist.

**Answer:** Compare the alias list and entry types before and after conversion, along with key-password behavior and certificate fingerprints. `-destalias`/`-srcalias` or the provider may have changed metadata; verify and update the configuration mapping with tests rather than guessing at the receiver's alias.

### Scenario G — Partner Rotates Its Public Encryption Certificate

B announces it will use certificate `B-new` starting on a cutover date. A immediately updates `securementEncryptionUser` to encrypt for `B-new`, before B deploys the matching private key.

**Answer:** Coordinate so **B is ready to decrypt first, and A switches encryption afterward**. During the transition window B may keep the old key to decrypt in-flight messages; A must switch public certs per the agreed effective date and policy.

### Scenario H — Self-Signed Certificate for Production mTLS

The dev team uses the lab command `keytool -genkeypair` to create a 30-day self-signed cert without an appropriate SAN and deploys it to production to call a partner's HTTPS server.

**Answer:** A lab key pair only demonstrates creating a `PrivateKeyEntry`. Production mTLS requires agreed PKI/CA/trust and identity mapping, `clientAuth` EKU where required, lifecycle/rotation management, and private key protection. A partner server will not trust a self-signed cert just because the client gave it a nice alias.

### Scenario I — Verifying Signatures Using Only the Embedded SOAP Certificate

A server accepts any `wsse:BinarySecurityToken` certificate included in the SOAP Header as long as the signature matches the public key inside that token.

**Answer:** That checks only the **signature math**, not **signer trust or authorization**. An attacker can generate their own key pair/cert and sign arbitrary messages. Enforce trust anchors/cert pinning per policy, validity checks, and principal-to-operation authorization. Never blindly trust any certificate sent by a peer.

### Scenario J — Mock SOAP Tests Pass While Production TLS Fails

A `MockWebServiceServer` test shows WSS4J signs the request and parses the SOAP response. In production, the client throws `SSLHandshakeException` before receiving any HTTP status.

**Answer:** Mocks do not run TLS handshakes. Run integration tests against a real HTTPS/mTLS endpoint in a test environment, checking `SSLContext`/`KeyManager`/`TrustManager`, chain/SAN, and JDK/HTTP sender configuration. This is not necessarily a SOAP signature defect.

## 14. End-of-Lesson Checklist

| Check Question | Passing Condition |
| --- | --- |
| Know the actual format? | `PKCS12`/`JKS`/`BCFKS`/`PKCS11` type verified, not guessed from file extension. |
| Understand PEM? | Distinguish certificate PEM from private key PEM; never treat PEM as JKS/PKCS12 by default. |
| Maintain an alias inventory? | Alias name, entry type, purpose, owner, expiry, and fingerprint are tracked. |
| Right entry for signing? | `securementUsername` points to a `PrivateKeyEntry` with the sender's private key. |
| Right entry for Encrypt? | `securementEncryptionUser` points to the recipient's certificate, not the sender's. |
| Right source for verify? | `validationSignatureCrypto` holds trust material per signer policy; authorization enforced. |
| Right source for decrypt? | `validationDecryptionCrypto` holds the recipient's private key, callback supplies key password. |
| Passwords kept distinct? | Store password, key-entry password, and HSM PIN managed clearly. |
| Aliases not confused with names? | Alias differs from subject/SAN/fingerprint; never rely on identical labels across two stores. |
| Spring-WS version verified? | `wss4j2`/`CryptoFactoryBean` setters confirmed against actual JARs. |
| TLS aliases independent of SOAP? | JSSE `KeyManager` verified; WSS4J alias never expected to drive mTLS selection. |
| TLS trust independent of WS-Security trust? | `TrustManager`/hostname validation and signer trust follow explicit policies. |
| KeyUsage/EKU suitable? | TLS client/server or WS-Security uses profile-compliant algorithms/extensions. |
| Private keys protected? | Never committed to public repos/images; secrets/permissions/HSM audit enforced. |
| Key rotation plan ready? | Signer trust overlap, recipient decrypt key overlap, reload/rollback tested. |
| Full test coverage? | Signing, verification, encryption, decryption, TLS/mTLS, Faults, and negative cases. |
| Interoperability passing? | Java/.NET/partner stacks align on `KeyInfo`, algorithms, certificates, and signed parts. |
| Safe monitoring? | Expiry, failure codes, approved fingerprints logged; no private keys/passwords/raw WS-Security. |

## 15. References and How to Verify APIs

Official documentation should be checked against the **exact Java and Spring-WS versions in use**:

- **Oracle — [Java KeyStore API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/KeyStore.html)**: `PrivateKeyEntry`, `SecretKeyEntry`, `TrustedCertificateEntry`, aliases, `getCertificate`, and `getKey`.
- **Oracle — [keytool command reference (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html)**: `-list`, `-genkeypair`, `-exportcert`, `-importcert`, `-importkeystore`, store types, and passwords.
- **Oracle — [X509ExtendedKeyManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509ExtendedKeyManager.html)**: `chooseEngineClientAlias`/`chooseEngineServerAlias`.
- **Oracle — [X509KeyManager](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/X509KeyManager.html)**: key aliases and certificate chains in TLS.
- **Spring-WS — [Reference Documentation 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: `Wss4jSecurityInterceptor`, digital signatures, encryption/decryption, and certificate authentication.
- **Spring-WS — [CryptoFactoryBean API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/wss4j2/support/CryptoFactoryBean.html)**: `keyStoreLocation`/`type`/`password`/`defaultX509Alias`.
- **Spring-WS — [Wss4jSecurityInterceptor API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html)**: securement/validation action properties.
- **Spring-WS — [KeyStoreCallbackHandler API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/wss4j2/callback/KeyStoreCallbackHandler.html)**: private key password and symmetric key callbacks.

**Do not reuse legacy WSS4J class names** (`wss4j` package instead of `wss4j2` in certain Spring-WS versions), and do not assume default algorithms stay identical across WSS4J/Java releases. APIs, providers, JDK crypto policies, and PKI profiles must all be tested against the real runtime.

### Key Takeaways

- **Keystore format, entry type, and alias are three distinct concepts**. `PKCS12`/`JKS` is the format; `PrivateKeyEntry`/`TrustedCertificateEntry` is the entry type; an alias is the local name used to select an entry.
- **SOAP signing uses the sender's private key; verification uses the public certificate plus trust/authorization policy. Encrypting for a partner uses the recipient's public certificate; decryption requires the recipient's own private key.**
- In Spring-WS/WSS4J, `securementUsername` selects the outbound signing alias, `securementEncryptionUser` selects the recipient cert, `validationSignatureCrypto` supports verification, and `validationDecryptionCrypto` + password callback supports decryption.
- **TLS/mTLS selects local identity via JSSE `KeyManager`**, independently of WSS4J; TLS truststores and SOAP signature trust must not be conflated.
- **An alias does not prove certificate identity**. Verify entry type, certificate chain/fingerprint, validity, KeyUsage/EKU, trust, and business permissions.
- **PKCS#12 is preferred for most new integrations**, yet verify providers and migrations; never put real private keys or passwords into source code, logs, or test fixtures.
- **Rotation must be coordinated on both sides**: trust the new signer public cert before sending new signatures, have the recipient private key ready before the sender switches public encryption certificates, and keep old keys only for an approved bounded window.
- **Real SOAP and TLS testing, including negative tests**, is the only proof that keystores and aliases serve their intended purposes in an enterprise integration system.






