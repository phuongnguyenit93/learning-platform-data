# Testing Expired, Untrusted, and Missing or Mismatched Keys

In enterprise SOAP integrations, a request can conform to **WSDL**, pass **XSD**, marshal into a valid JAXB payload, and hit the right URL—yet still be rejected because **a certificate is expired, outside the trusted set, or the party performing cryptography lacks the matching private key**. On the surface all three look alike—"certificate/security error"—yet they differ in root cause, failing layer, and testing strategy.

For instance, a SOAP client calls `https://partner.example.org/soap/orders`. If the server's HTTPS certificate is expired, the **TLS handshake** fails before any SOAP request is sent. If HTTPS succeeds yet the SOAP request is signed by an untrusted partner certificate, **Apache WSS4J** in Spring Web Services (Spring-WS) rejects the request with a security fault. If the client is configured to sign with an alias holding no private key, **outbound securement** fails locally on the client prior to HTTP POST. A generic log like `SOAP call failed` cannot distinguish these cases.

This lesson belongs to the **Certificates and Keys** chapter of the **SPRING_WEB_SERVICES** module: **contract-first** SOAP services with XSD/WSDL, JAXB/OXM, endpoints and clients, integrating SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. The focus here is building reliable **negative tests** for **expired / untrusted / missing or mismatched key** scenarios rather than disabling TLS checks or loosening WS-Security just to "make requests succeed".

## 1. Learning Outcomes and Scope

After this lesson, you should be able to:

1. Distinguish **X.509 certificates**, **public keys**, **private keys**, **certificate chains**, **truststores**, and **keystores**.
2. Pinpoint whether a failure belongs to **TLS/mTLS**, **WS-Security Signature**, **WS-Security Encryption**, or **key material management**, without blaming SOAP/JAXB indiscriminately.
3. Prepare certificate fixtures that are **valid, expired, not yet valid, untrusted, and wrong-purpose**.
4. Test **missing private keys, wrong aliases, wrong passwords, key/certificate mismatches, and wrong recipient keys**.
5. Verify **failures occur at the right layer**, **business logic never runs**, **secrets never leak**, and SOAP Faults are not confused with TLS/HTTP errors.
6. Test **both client ↔ server directions**, covering TLS, mTLS, and WS-Security signing/encryption certificates.
7. Design deterministic CI tests without mutating build-machine clocks, using production keys, or enabling trust-all.

### Criteria for a "Passing Test"

A **negative test passes** when an intentionally misconfigured setup is **rejected per security policy** with verifiable evidence:

- The connection or message stops at the expected layer.
- Zero business side effects occur; for state-mutating requests, verify the service/repository **is never invoked or the transaction never commits**.
- Zero fallback from HTTPS to HTTP, mTLS to unauthenticated, or signed SOAP to unsigned SOAP.
- Zero certificate-verification bypasses, `TrustAllStrategy`, or `NoopHostnameVerifier`.
- The client observes the right error category: **SSL/TLS error**, **WS-Security SOAP Fault**, or **local signing/decryption error**.
- Logs/metrics classify the failure **without leaking private keys, passwords, `UsernameToken`s, or sensitive SOAP Bodies**.

**Important:** a "passing negative test" means **rejection behavior is verified**, not that an HTTP request returned success.

## 2. Four Roles of Certificates and Keys

In a Spring-WS system, the same word "certificate" can refer to four distinct roles:

| Role | Material on Sender/Receiver | Used For | If Misconfigured |
| --- | --- | --- | --- |
| **TLS server identity** | HTTPS server holds private key + cert chain; client holds trust anchors | Client authenticates server and HTTPS channel | TLS handshake / hostname validation error |
| **mTLS client identity** | SOAP client holds private key + cert chain; server holds trust anchors | Server authenticates client at transport layer | TLS handshake / client-auth error |
| **WS-Security signer** | Signer holds private key; verifier holds public cert/trust chain | Signs SOAP Body/Headers and verifies signature | Local sign error or WSS4J signature validation fault |
| **WS-Security encryption recipient** | Sender encrypts with recipient's public key; receiver decrypts with matching private key | SOAP payload confidentiality | Fails to encrypt, or inbound decrypt/validation fault |

~~~mermaid
flowchart LR
    C["SOAP client"] -->|"HTTPS / TLS server certificate"| T["Spring-WS SOAP server"]
    C -->|"mTLS client certificate (if required)"| T
    C -->|"SOAP Header ds:Signature<br/>signed with client private key"| V["WSS4J on server<br/>verifies via trust Crypto"]
    V --> T
    T -->|"SOAP encrypted response<br/>encrypted with client public key"| D["WSS4J on client<br/>private key decrypts"]
~~~

### 2.1. Public Keys, Private Keys, and Certificates

- **Private key** is secret, used for signing or decryption per algorithm. Never send it to partners or commit it to Git.
- **Public key** is bound to an identity and attributes inside an **X.509 certificate** and is used to verify signatures or encrypt for the matching private key holder.
- **Certificate chain** leads from the leaf certificate through intermediate CAs to a **trust anchor**. The verifier must approve the trust anchor per policy—never trust a certificate merely because it names an issuer.
- **Truststore** holds certificates/anchors used to verify **peers**; it normally **needs no private keys**.
- **Keystore / identity store** for a signer, TLS server, or mTLS client must hold a **`PrivateKeyEntry`** and matching certificate chain; holding only a public certificate cannot perform operations requiring a private key.

One certificate may serve multiple purposes if policy permits, yet never assume a TLS certificate is automatically valid for WS-Security signing. Policies, key usages, rotation schedules, and trust scopes often differ.

### 2.2. Not Every Failure Produces a SOAP Fault

~~~mermaid
flowchart TD
    A["WebServiceTemplate invokes SOAP"] --> B{"TLS handshake succeeds?"}
    B -->|No| C["SSLHandshakeException / transport error<br/>no SOAP request processed yet"]
    B -->|Yes| D{"Client builds Signature/Encrypt?"}
    D -->|No| E["WSS4J outbound securement error<br/>may not send HTTP POST"]
    D -->|Yes| F["SOAP POST to server"]
    F --> G{"Server WSS4J validation succeeds?"}
    G -->|No| H["Security SOAP Fault or protocol error<br/>domain never runs"]
    G -->|Yes| I["XSD/JAXB + authorization"]
    I --> J["Domain endpoint + response/Fault"]
~~~

This is a **failure classification diagram**, not an exact Java callback order across every implementation. When client securement runs before transport, local signing errors occur before POST. On the server, endpoint mapping or XML parsing may occur before security interceptors; design so side effects **happen strictly after security validation**.

## 3. Distinguishing Failure Categories Before Choosing Fixtures

| Scenario | What Is Wrong | Common Clue | Expected Failure |
| --- | --- | --- | --- |
| **Expired leaf** | `notAfter` is before evaluation time | `CertificateExpiredException` in cause chain | TLS/WSS4J rejects |
| **Not yet valid leaf** | `notBefore` is after evaluation time | `CertificateNotYetValidException` | TLS/WSS4J rejects |
| **Untrusted signer/CA** | Cannot build trust path to a valid anchor | PKIX path/trust failure | TLS/WSS4J rejects |
| **Incomplete chain** | Intermediate missing from sent chain | Path building failure in isolated setups | Rejected unless chain obtained from another trusted source |
| **Hostname mismatch** | SAN mismatches HTTPS host | Endpoint identification failure | TLS client rejects |
| **Wrong EKU/KeyUsage** | Certificate disallowed for role | Invalid usage / policy failure | Rejected per provider/policy |
| **No private key** | Keystore has only `trustedCertEntry` | Cannot sign/decrypt/authenticate mTLS | Local crypto failure or TLS client-auth failure |
| **Wrong alias** | Configured alias missing or points to another key | No key/certificate found | Outbound sign / TLS init / decrypt fails |
| **Wrong key password** | Cannot unlock private-key entry | `UnrecoverableKeyException` or provider error | Local initialization/securement fails |
| **Key/certificate mismatch** | Cert's public key mismatches private key | Key/chain mismatch or signature verify fail | Rejected or initialization fails |
| **Wrong recipient** | SOAP encrypted for cert lacking private key on receiver | Decryption failure | WSS4J inbound fault |
| **Revoked certificate** | CA revoked the certificate | CRL/OCSP policy failure | Rejected **when revocation is enabled/applicable** |

**Never conflate "untrusted" with "expired":** a certificate can be unexpired yet untrusted, or chain-valid yet mismatched in hostname. Test each condition **independently**, changing one variable per test.

## 4. Fixture Design: Test CAs, Leaf Certificates, and Identity Stores

Build an **independent test PKI**, completely isolated from production. Rather than using real partner certificates, create clearly named, single-purpose fixtures:

~~~text
Test CA A (trusted)
 ├── test-server-valid       (HTTPS serverAuth, SAN soap.test.local)
 ├── test-server-expired     (HTTPS serverAuth, SAN soap.test.local, past NotAfter)
 ├── test-client-valid       (mTLS clientAuth)
 ├── test-client-expired     (mTLS clientAuth, past NotAfter)
 ├── test-soap-signer-valid  (SOAP signature, digitalSignature)
 ├── test-soap-signer-expired
 └── test-soap-recipient     (SOAP encryption recipient, with private key)

Test CA B (UNTRUSTED)
 ├── test-server-foreign
 └── test-soap-signer-foreign

Separate stores:
 ├── test-server-identity.p12   (private key + chain)
 ├── test-client-identity.p12   (private key + chain)
 ├── test-client-trust.p12      (trusts CA A only)
 ├── test-server-trust.p12      (trusts CA A only)
 ├── test-soap-signing.p12      (signer private key + chain)
 ├── test-soap-verify-trust.p12 (trusted signer/CA only)
 └── test-soap-decrypt.p12      (matching recipient private key)
~~~

This is a **target fixture layout**, not existing files in the workspace. This lesson **does not create these files**; you create them during your project's test setup as needed.

### 4.1. Minimum Fixture Matrix

| Fixture | Single Change | Kept Constant | Tests |
| --- | --- | --- | --- |
| `valid` | None | Valid SAN, issuer, EKU, key alg, chain | Positive baseline |
| `expired` | Leaf `notAfter` in the past | Right issuer/anchor/alias/usage | Certificate expiry |
| `future` | Leaf `notBefore` in the future | All other attributes valid | Not yet valid |
| `unknown-ca` | Leaf signed by CA B | Valid time, SAN, EKU | Untrusted path |
| `missing-intermediate` | Omit intermediate from sent chain | Valid leaf/time/anchor | Incomplete chain |
| `wrong-san` | Different host SAN | Valid CA/time/usage | TLS hostname mismatch |
| `wrong-eku` | Leaf has only `clientAuth` when `serverAuth` needed | All other attributes valid | Certificate purpose |
| `cert-only` | Keystore lacks `PrivateKeyEntry` | Same cert as positive fixture | Missing private key |
| `wrong-alias` | Different configured alias | Same keystore and cert | Wrong alias |
| `wrong-key-password` | Wrong password to unlock private key | Same alias and cert | Local key recovery |
| `wrong-recipient-key` | Encrypted for public cert B while receiver holds only private key A | Valid SOAP Body/algorithms | Decryption mismatch |

**For expiry tests, always expire the leaf certificate**, rather than relying on a root CA with a past `notAfter`: trust anchors are processed differently from leaves and may not trigger the same validity checks across all trust providers.

### 4.2. Rules for Keeping Fixtures Safe

- Use **test-only** keys and certificates issued by a dedicated test CA.
- Never copy production private keys, real client certificates, or partner passwords.
- If test keystores holding dummy private keys live in the repo, apply organizational controls and **never** reuse them outside tests.
- Never use test keys as certificates in real environments.
- Run CI tests in isolated networks with no production SOAP URLs or secrets.
- Track fixture versions with **clear metadata**: subject, issuer, serial, SAN, EKU, `NotBefore`/`NotAfter`, fingerprint, and use case.
- Positive fixtures must have long enough validity and alerts before expiry so "good" certs do not silently turn "bad" as time passes.

## 5. Inspecting Certificates and Keystores Without Exporting Private Keys

The commands below are for **lab tests** with dummy files; they do not create, overwrite, or export private keys:

~~~bash
# List keystore: inspect aliases, entry types, and certificate chains.
keytool -list -v -keystore fixtures/client-identity.p12 -storetype PKCS12

# Inspect validity, issuer/subject, and hostname SAN of a PEM certificate.
openssl x509 -in fixtures/server-valid.pem -noout -dates -issuer -subject
openssl x509 -in fixtures/server-valid.pem -noout -ext subjectAltName
openssl x509 -in fixtures/server-valid.pem -noout -ext extendedKeyUsage

# Verify chain at current time against chosen CA + intermediate.
openssl verify -purpose sslserver \
  -CAfile fixtures/test-ca-a.pem \
  -untrusted fixtures/test-intermediate-a.pem \
  fixtures/server-valid.pem
~~~

Adjust commands/flags for your environment's OpenSSL/keytool version. `keytool -list -v` may prompt for the store password; **never pass real passwords on the command line**, where they enter shell history or process listings. `openssl verify` helps diagnose chains yet **does not replace TLS hostname verification** unless hostname-checking flags are added.

### 5.1. Entry Type Matters More Than Alias Name

A keystore may hold:

~~~text
Alias: soap-client
Entry type: PrivateKeyEntry
Certificate chain length: 2

Alias: partner-trust-anchor
Entry type: trustedCertEntry
~~~

`PrivateKeyEntry` holds a private key for signing or proving client/server identity; `trustedCertEntry` holds only a trusted public certificate and cannot sign. Trying to sign with `partner-trust-anchor`, however nice the alias looks, fails because the sender **lacks a private key**.

**Never try to fix a missing private key by re-importing the public certificate into the truststore**; a private key can never be derived from a certificate.

### 5.2. Certificate Chains and SAN/EKU

A leaf certificate typically looks like:

~~~text
Subject: CN=soap.test.local
Issuer:  CN=Test Intermediate CA A
SAN:     DNS:soap.test.local
EKU:     TLS Web Server Authentication (serverAuth)
KeyUsage: Digital Signature ...
NotBefore: 2026-01-01T00:00:00Z
NotAfter:  2028-01-01T00:00:00Z
~~~

This metadata is **illustrative**, not a real certificate. Rely on **SAN** for HTTPS host checks; matching `CN` alone is insufficient under modern standards. mTLS client certificates typically require EKU `clientAuth`, while TLS servers require `serverAuth`. For SOAP Signature/Encryption, KeyUsage and algorithms must match the profile, and the verifier must bind the signer identity to an authorized partner.

## 6. Test 1 — Expired and Not-Yet-Valid Certificates

X.509 defines two bounds:

~~~text
NotBefore ------------------------------ NotAfter
           valid time window
~~~

- **Expired:** evaluation time is after `NotAfter`.
- **Not yet valid:** evaluation time is before `NotBefore`.
- Small clock skew can break boundary checks; keep clocks synchronized and test boundaries explicitly.

### 6.1. Java Unit Test Checking Validity at a Fixed Instant

Standard Java provides `java.security.cert.X509Certificate.checkValidity(Date)`. Illustrative JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateExpiredException;
import java.security.cert.CertificateFactory;
import java.security.cert.CertificateNotYetValidException;
import java.security.cert.X509Certificate;
import java.time.Instant;
import java.util.Date;
import org.junit.jupiter.api.Test;

class CertificateValidityTest {
    private static X509Certificate readX509(Path pem) throws Exception {
        CertificateFactory factory =
                CertificateFactory.getInstance("X.509");
        try (InputStream input = Files.newInputStream(pem)) {
            return (X509Certificate)
                    factory.generateCertificate(input);
        }
    }

    @Test
    void rejectsExpiredCertificateAtKnownInstant() throws Exception {
        X509Certificate cert = readX509(
                Path.of("fixtures/server-expired.pem"));
        Date when = Date.from(Instant.parse("2027-06-01T00:00:00Z"));

        assertThrows(CertificateExpiredException.class,
                () -> cert.checkValidity(when));
    }

    @Test
    void rejectsNotYetValidCertificateAtKnownInstant()
            throws Exception {
        X509Certificate cert = readX509(
                Path.of("fixtures/server-future.pem"));
        Date when = Date.from(Instant.parse("2026-01-01T00:00:00Z"));

        assertThrows(CertificateNotYetValidException.class,
                () -> cert.checkValidity(when));
    }
}
~~~

**Fixture preconditions:** `server-expired.pem` must have `NotAfter` before 2027-06-01; `server-future.pem` must have `NotBefore` after 2026-01-01. This snippet **will not run standalone until fixtures exist**. Use `java.security.cert.X509Certificate`, **never** the legacy `javax.security.cert.X509Certificate`.

### 6.2. Limits of `checkValidity`

`checkValidity(Date)` checks only **that certificate's dates**. It does **not**:

- Build and verify the certificate chain to a trust anchor.
- Check whether SAN matches an HTTPS hostname.
- Check which SOAP operations the signer certificate is permitted to invoke.
- Check whether the certificate has been revoked.
- Perform a TLS handshake or verify an XML Signature.

Thus this unit test proves **the expired/future fixture behaves as intended**, not that the full client/server rejects the certificate at runtime.

### 6.3. Testing Evaluation Time During PKIX Path Validation

Given a `CertPath` and trust anchors, Java's `PKIXParameters.setDate(Date)` pins the evaluation instant for `CertPathValidator` in a **unit/PKIX test**:

~~~java
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXParameters;
import java.security.KeyStore;
import java.time.Instant;
import java.util.Date;

void validatePathAt(CertPath path, KeyStore trustAnchors)
        throws Exception {
    PKIXParameters params = new PKIXParameters(trustAnchors);
    params.setDate(
            Date.from(Instant.parse("2027-06-01T00:00:00Z")));
    // Configure real revocation policy / CertStore fixtures for your test.
    CertPathValidator.getInstance("PKIX").validate(path, params);
}
~~~

This is an **API illustration helper**; real negative tests need `assertThrows(CertPathValidatorException.class, ...)`, checking the failure reason, and supplying an ordered `CertPath` with matching intermediates and trust anchors. **Never disable revocation by default in production**; in isolated tests lacking CRL/OCSP, explicitly state test scope and maintain a separate test suite for revocation.

### 6.4. Integration Testing Expiry at TLS

With an embedded HTTPS server presenting an **expired leaf certificate**:

1. Start the server with `test-server-expired` key/cert, valid CA/chain, and matching test-host SAN.
2. Client `WebServiceTemplate` uses a sender/`SSLContext` trusting CA A with hostname verification enabled.
3. Send a small, XSD-valid SOAP request over HTTPS.
4. Expect a **TLS/PKIX failure**, typically `SSLHandshakeException` wrapping `CertificateExpiredException` in the cause chain.
5. Assert the endpoint/service **was never invoked**, no SOAP success response arrived, and no HTTP fallback occurred.
6. Compare against `test-server-valid` on the exact same host/CA/keystore policy to prove the failure stems **solely from certificate expiry**.

**Note:** exception wrappers vary by sender, JDK, and TLS provider. Do not write tests asserting one exact string like `"PKIX path building failed"`; assert the **failing layer**, observable cause type, and zero-side-effect invariant.

### 6.5. Expired Client Certificate with mTLS

Flip roles: the HTTPS server requires `client-auth=need` and trusts CA A, while the client sends `test-client-expired`. When the server enforces PKIX/identity policies properly, the mTLS handshake must be rejected. Do not confuse this with a client presenting **no certificate at all**: both fail the handshake, yet for different reasons.

### 6.6. Expired WS-Security Signer Certificate

At the SOAP layer, HTTPS transport **may succeed** while WSS4J rejects the signature because the signer's certificate is expired or violates trust policy.

- Client signs the SOAP request with an expired test signer whose private key it still holds.
- Server enables `validationActions="Signature"` and `validationSignatureCrypto` with the right trust policy.
- Expect the signature to be **rejected**, the endpoint never runs business logic, and valid SOAP processing returns a security Fault.
- Run a positive signer under the exact same policy as a passing control.

**Do not assume every WSS4J configuration checks identically:** verify in your actual runtime that certificate validity/trust validation is active, not merely XML Signature digest math. Under WSS4J's default trust implementation, certificate validity is checked during trust verification, yet custom `Crypto`/validators can alter that behavior.

## 7. Test 2 — Untrusted Certificates

An "untrusted" certificate usually means **no trust path can be built to an allowed trust anchor**, though distinguish the subcases carefully:

| Scenario | Can Look Similar | How to Separate Root Cause |
| --- | --- | --- |
| CA B signed cert, truststore holds only CA A | `PKIX path building failed` | Inspect issuer and trust anchors |
| Server omitted intermediate | Path building failed | Inspect presented chain and intermediate store |
| Self-signed cert absent from allowlist | Unknown/self-signed CA | Check `trustedCertEntry`; never trust-all |
| Trusted chain yet wrong SAN | SSL peer verification failed | Check hostname/SAN separately |
| Trusted chain yet wrong EKU | Purpose check failed | Check `extendedKeyUsage` / provider policy |
| Trusted CA yet signer unauthorized for this partner | WS-Security may verify cryptographically | Check signer-to-partner authorization mapping |

### 7.1. CA A / CA B Test

Setup:

~~~text
Client truststore:  Test CA A only
Server certificate: signed by Test CA B
Server hostname:    soap.test.local (exact SAN)
Server leaf dates:  valid
TLS protocol:       compatible
~~~

When sending a request, the client **must reject** the server because the path does not terminate at CA A, even though everything else is valid. The positive control uses a server cert signed by CA A with the same hostname to confirm TLS passes.

**Never add CA B to the truststore just to make a test pass.** The negative test exists to prove trust-anchor filtering is enforced.

### 7.2. Incomplete Chain

If a server sends only the leaf without its intermediate, some clients may **still build a chain** if the intermediate was cached or installed in a store, or fetched automatically. For deterministic tests:

- Use an **isolated truststore** holding only the root CA, with no accidental intermediates.
- Do not rely on AIA/network fetching to "repair" chains in tests.
- Capture the chain actually sent on the wire, not just what sits in the keystore file.
- Assert failure with the incomplete chain and success when the right intermediate is added.

**Never conclude untrusted from chain length alone:** a long chain might still end at the wrong anchor, and the trust anchor **does not need** to be sent by the server.

### 7.3. Certificate Trust Is Not Hostname Verification

If the server leaf is trusted by CA A yet its SAN contains only `DNS:other.test.local` while the URL is `https://soap.test.local`, the right behavior is rejecting the **hostname mismatch**. Adding CAs, converting JKS to PKCS#12, or raising timeouts **will not fix** a hostname mismatch.

Never use `NoopHostnameVerifier` or connect by IP when SAN lists only DNS names. Issue SANs matching the allowed endpoint hosts; test DNS SANs and IP SANs separately if required.

### 7.4. Untrusted WS-Security Signer Over Trusted HTTPS

Setup:

~~~text
HTTPS server: valid certificate from CA A -> TLS passes.
SOAP signer:  certificate issued by Test CA B -> trust Crypto accepts A only.
SOAP Body:    XSD-valid; signature may be mathematically valid.
~~~

The server's `Wss4jSecurityInterceptor` must **reject SOAP signature/trust** when the signer certificate is unauthorized—never conflate passing TLS with SOAP signer trust. Per policy, also enforce certificate fingerprint/subject/issuer or partner identity binding **after trust checks**.

### 7.5. Revocation Is a Separate Condition

A certificate can be unexpired with a trusted chain yet still **revoked**. Spring-WS `Wss4jSecurityInterceptor#setEnableRevocation(true)` enables WSS4J revocation checking within supported providers/configs. JSSE TLS maintains its own PKIX/CRL/OCSP settings.

Never treat an expired/untrusted test as proof that revocation works. When contracts require revocation:

1. Issue a test leaf from the test CA and place it in a test CRL/OCSP fixture.
2. Enable the matching revocation mechanism for TLS/WS-Security.
3. Verify the revoked leaf is rejected while a valid leaf passes.
4. Test unreachable CRL/OCSP responders and verify **fail-open/fail-closed** matches approved policy.
5. Never enable arbitrary outbound fetching from attacker-supplied certificates in production.

## 8. Test 3 — Missing or Mismatched Private Keys

"Missing key" can happen in **three distinct places**:

1. **The signer** lacks the private key matching the signing certificate.
2. **The decryptor** lacks the private key matching the public key used to encrypt the message.
3. **The TLS/mTLS peer** lacks the private key/identity certificate needed to prove identity during the handshake.

**Public certificates never substitute for private keys.** A truststore full of partner public certificates still **cannot** sign requests as the client or decrypt ciphertexts encrypted for the client's private key.

### 8.1. Key Failure Distinction Table

| Failure Type | Scenario | When It Fails | How to Inspect |
| --- | --- | --- | --- |
| **Missing alias** | `securementSignatureUser="signing-a"` while store holds only `signing-b` | WSS4J outbound or crypto init | List aliases + check entry types |
| **Alias points to `trustedCertEntry`** | Public cert present without private key | SOAP signing / TLS identity fails | `KeyStore.isKeyEntry` and `getKey` |
| **Wrong password** | Private key present yet locked | `KeyManagerFactory.init` or WSS4J securement | `UnrecoverableKeyException` / provider cause |
| **Certificate/public key mismatches private key** | Identity store holds wrong chain | Store init, signing, or verification | Sign–verify pair check in tests |
| **Incompatible key algorithm** | EC key used when policy requires RSA or vice versa | Provider / handshake / WS-Security | `PrivateKey.getAlgorithm`, policy, signature alg |
| **Missing mTLS identity** | Client presents no certificate/private key | TLS handshake | Server `client-auth=need` |
| **Wrong recipient certificate** | Client encrypts with public key B; server holds only private key A | WSS4J inbound decryption | XML Encryption recipient/alias |
| **Missing server TLS key** | Server certificate present without private key | HTTPS connector startup/handshake | Server SSL identity config |
| **Wrong WS-Security signing trust** | Signed with right private key, yet verifier untrusts cert | WSS4J inbound | `validationSignatureCrypto` |

**Note:** lacking a private key to **verify** a signature is not a bug—verification uses the signer's **public key** and trust policy. A missing private key is an error only when that role must **sign, decrypt, or authenticate a TLS/mTLS identity**.

## 9. Keystore Unit Tests: Aliases, Entry Types, and Private Keys

JDK `java.security.KeyStore` supports verification without building a SOAP request. Example using a **PKCS#12 test store**:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;
import org.junit.jupiter.api.Test;

class PrivateKeyFixtureTest {

    static KeyStore loadP12(Path location, char[] storePassword)
            throws Exception {
        KeyStore keyStore = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(location)) {
            keyStore.load(input, storePassword);
        }
        return keyStore;
    }

    @Test
    void publicCertificateEntryCannotSign() throws Exception {
        KeyStore store = loadP12(
                Path.of("fixtures/public-cert-only.p12"),
                testStorePassword());

        String alias = "public-certificate";
        assertTrue(store.containsAlias(alias));
        assertTrue(store.isCertificateEntry(alias));
        assertFalse(store.isKeyEntry(alias));
    }

    @Test
    void signingIdentityHasPrivateKeyAndCertificate()
            throws Exception {
        KeyStore store = loadP12(
                Path.of("fixtures/soap-signing.p12"),
                testStorePassword());

        String alias = "signer-a";
        assertTrue(store.containsAlias(alias));
        assertTrue(store.isKeyEntry(alias));

        Key key = store.getKey(alias, testKeyPassword());
        assertInstanceOf(PrivateKey.class, key);
        assertInstanceOf(X509Certificate.class,
                store.getCertificate(alias));
        assertNotNull(store.getCertificateChain(alias));
    }

    private static char[] testStorePassword() {
        return "fixture-store-password".toCharArray();
    }

    private static char[] testKeyPassword() {
        return "fixture-key-password".toCharArray();
    }
}
~~~

**Use dummy fixture passwords in tests only.** This example does not create PKCS#12 files; the project supplies those fixtures. In production, load secrets from a secret manager/HSM rather than hard-coding strings. `getKey(alias, password)` throws `UnrecoverableKeyException` on wrong passwords; entry types and key algorithms depend on the provider/keystore.

### 9.1. Why Is `isKeyEntry` Insufficient?

`KeyStore.isKeyEntry(alias)` returns true for several key entry types; it does not prove the entry is an **asymmetric `PrivateKey`** needed for SOAP Signature or mTLS. Tests must also verify:

- `key instanceof PrivateKey`.
- `certificate instanceof X509Certificate`.
- Certificate chain has valid length/contents.
- Key and certificate algorithms comply with policy.
- **Public/private pair actually matches** (checked in the next section).

### 9.2. Verifying a Private Key Matches Its Public Certificate via Sign/Verify

One way to verify a fixture **without exporting the private key** is signing test bytes with the private key and verifying with the certificate's public key:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.PrivateKey;
import java.security.Signature;
import java.security.cert.X509Certificate;

static boolean privateKeyMatchesCertificate(
        PrivateKey privateKey,
        X509Certificate certificate) throws Exception {

    String keyAlgorithm = privateKey.getAlgorithm();
    String signatureAlgorithm = switch (keyAlgorithm) {
        case "RSA" -> "SHA256withRSA";
        case "EC" -> "SHA256withECDSA";
        default -> throw new IllegalArgumentException(
                "Test fixture supports only RSA or EC");
    };

    byte[] fixtureBytes =
            "certificate-key-pair-test".getBytes(
                    StandardCharsets.UTF_8);

    Signature signer = Signature.getInstance(signatureAlgorithm);
    signer.initSign(privateKey);
    signer.update(fixtureBytes);
    byte[] signature = signer.sign();

    Signature verifier = Signature.getInstance(signatureAlgorithm);
    verifier.initVerify(certificate.getPublicKey());
    verifier.update(fixtureBytes);
    return verifier.verify(signature);
}
~~~

This is a **fixture diagnostic test** using Java 17+ switch expressions. Never implement production XML Signatures via this helper: WSS4J handles SOAP canonicalization, XML references, key identifiers, and trust policies. If your key algorithm/provider differs from RSA/EC or policy requires RSA-PSS, use the matching test algorithm.

**Some PKCS#12 providers reject loading/importing a certificate chain that mismatches the private key up front.** In that case, test the mismatch by asserting **initialization fails**, or test raw `PrivateKey`/`X509Certificate` pairs in your harness rather than forcing an invalid keystore file.

### 9.3. Testing Aliases and Passwords

In JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.security.KeyStore;
import java.nio.file.Path;

KeyStore store = PrivateKeyFixtureTest.loadP12(
        Path.of("fixtures/soap-signing.p12"),
        "fixture-store-password".toCharArray());

assertFalse(store.containsAlias("nonexistent-signing-key"));

// When the alias exists yet the key password is wrong, unlocking the private key
// must fail per the active provider/keystore.
// Concrete tests should assert the runtime's exception type/cause.
~~~

Never send exception messages containing store paths or sensitive aliases inside SOAP Faults returned to partners. Redacted internal logs suffice for diagnosing misconfiguration.

## 10. HTTPS and mTLS: Testing Over Real Connections

To prove TLS/mTLS truly rejects invalid certificates, run an **embedded HTTPS test server** or controlled staging server; `KeyStore.getKey(...)` unit tests alone are not enough.

### 10.1. Test Topology

~~~mermaid
flowchart LR
    A["WebServiceTemplate<br/>HTTP(S) sender"] --> B["Client SSLContext<br/>truststore + optional mTLS key"]
    B --> C["Embedded HTTPS server<br/>server keypair"]
    C --> D["Server truststore<br/>clientAuth=need"]
    D --> E["MessageDispatcherServlet<br/>@Endpoint"]
    E --> F["Test domain service<br/>invocation counter"]
~~~

Run tests against a **hostname with a matching SAN**, such as `soap.test.local` mapped to loopback in the test environment, or `localhost` if the certificate SAN includes `DNS:localhost`. Never disable hostname verification. Issue test certs for the test host/port or use embedded DNS mapping without altering user machines outside CI scope.

### 10.2. Embedded Server Configuration in Spring Boot (Illustrative)

~~~yaml
server:
  port: 0
  ssl:
    enabled: true
    key-store: classpath:test-pki/server-valid.p12
    key-store-type: PKCS12
    key-store-password: "${TEST_SERVER_STORE_PASSWORD}"
    client-auth: need
    trust-store: classpath:test-pki/server-trust.p12
    trust-store-type: PKCS12
    trust-store-password: "${TEST_SERVER_TRUST_PASSWORD}"
~~~

This is an **illustrative test configuration**. In Spring Boot, `port: 0` binds an ephemeral port; tests read the actual local port from the embedded server. Environment variables holding passwords are **for test fixtures only**; never apply this verbatim to production or assume every servlet container/Boot version shares identical SSL properties.

When testing only **server HTTPS certificate** validation, set `client-auth: none` (if supported by your Boot/container) so mTLS requirements do not obscure server-cert errors. When testing **client certificates**, keep `client-auth: need` with an explicit server truststore.

### 10.3. Safely Building a Client `SSLContext` with the JDK

Java helper clarifying that **identity store differs from truststore**:

~~~java
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

static SSLContext clientTlsContext(
        KeyStore clientIdentity,
        char[] privateKeyPassword,
        KeyStore serverTrust) throws Exception {

    KeyManagerFactory keyManagers =
            KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
    keyManagers.init(clientIdentity, privateKeyPassword);

    TrustManagerFactory trustManagers =
            TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
    trustManagers.init(serverTrust);

    SSLContext context = SSLContext.getInstance("TLS");
    context.init(
            keyManagers.getKeyManagers(),
            trustManagers.getTrustManagers(),
            new SecureRandom());
    return context;
}
~~~

This is a **TLS helper**, not a full Spring-WS HTTP sender. Wire `SSLContext` into Apache HttpClient 5's TLS strategy/connection manager for your **exact HttpClient 5 version** or a compatible HTTP sender, keeping hostname verification enabled. Never use this `SSLContext` to create SOAP `ds:Signature`s: WSS4J uses its own `Crypto` and private signing key.

When a client **does not use mTLS**, omit `KeyManagerFactory` and call `SSLContext.init(null, trustedManagers, ...)` per JSSE semantics; tests must confirm the client does not silently pick up unintended certificates from JVM defaults.

### 10.4. Distinguishing Handshake Failures from SOAP Faults

| Failure | HTTP SOAP Response Exists? | What Tests Must Assert |
| --- | --- | --- |
| Expired server certificate | Typically **no** | Client SSL/cert validation fails; server endpoint never runs |
| Untrusted server CA | Typically **no** | Path/trust failure; endpoint never runs |
| Server SAN mismatches hostname | Typically **no** | Endpoint identification fails |
| Expired client mTLS certificate | Typically **no** | Server rejects client handshake |
| Client mTLS lacks key/cert | Typically **no** when `client-auth=need` | Client authentication is never bypassed |
| Untrusted client SOAP signature | **Possibly** a SOAP Fault | TLS passes; WSS4J rejects request |
| Client lacks private signing key | No valid request; usually local failure | Securement fails; nothing sent |
| Server lacks SOAP decryption private key | Possibly a SOAP security Fault | TLS passes; endpoint never processes Body |

Never assert that every TLS failure throws `SSLHandshakeException` directly: Spring-WS may wrap it in `WebServiceIOException` or another sender exception, and HTTP clients/versions vary their cause chains. **Assert the failing layer and side-effect invariants**, rather than tying tests to fragile error strings.

### 10.5. Avoiding False Positives from Keep-Alive and Connection Pooling

A test that swaps a server certificate and sends a second request over the same pooled HTTP connection **may skip a fresh TLS handshake** by reusing the existing socket. When testing rotation/expiry:

1. Use a fresh server/client instance or close the connection pool per lifecycle.
2. Ensure a **new handshake** runs for every certificate variant.
3. Never reuse `SSLSession`/`SSLContext` in ways that bypass the test objective.
4. Keep evaluation time, hostname, CA, cipher/protocol, endpoint, and request payload identical.
5. Verify the positive baseline passes before each group of negative tests.

Seeing a request succeed after swapping a certificate **does not prove the trust validator ignores expiry** if it rode an already established connection.

## 11. Spring-WS/WSS4J: Testing Certificates Used for SOAP Signatures

In Spring-WS 4.x, the integration class is:

~~~java
org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor
~~~

For the **request signer** and **server verifier**:

| Side | Action | Required Material |
| --- | --- | --- |
| **Sending client** | `securementActions="Timestamp Signature"` | Private signing key + certificate; alias/key password |
| **Receiving server** | `validationActions="Timestamp Signature"` | Signer public certificate/trust `Crypto`, validation policies |
| **Server returning signed response** | `securementActions="Timestamp Signature"` | Server private signing key |
| **Client receiving signed response** | `validationActions="Timestamp Signature"` | Server signer trust `Crypto` |

### 11.1. Client Securement (Client Owns Signing Key)

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

static Wss4jSecurityInterceptor signingClient(
        Crypto clientSigningCrypto,
        String signingAlias,
        String privateKeyPassword) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setSecurementActions("Timestamp Signature");
    interceptor.setSecurementSignatureCrypto(clientSigningCrypto);
    interceptor.setSecurementSignatureUser(signingAlias);
    interceptor.setSecurementPassword(privateKeyPassword);
    interceptor.setSecurementSignatureKeyIdentifier(
            "DirectReference");
    interceptor.setSecurementTimeToLive(300);
    return interceptor;
}
~~~

Here `Crypto` must access the **private key**. If the alias is missing, points to a `trustedCertEntry`, or has the wrong password, securement fails. This is the **"missing suitable signing key" negative test**: verify it never silently sends an unsigned request to the server.

**Never store `privateKeyPassword` in source code.** Passwords must come from test/production secret providers per lifecycle. Exact password/`CallbackHandler` wiring depends on security profile, HSM, and WSS4J provider.

### 11.2. Server Signature Validation (Client Private Key Not Needed)

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

static Wss4jSecurityInterceptor verifyClientSignature(
        Crypto trustedClientCertificates) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setValidationActions("Timestamp Signature");
    interceptor.setValidationSignatureCrypto(
            trustedClientCertificates);
    interceptor.setTimestampStrict(true);
    interceptor.setValidationTimeToLive(300);
    interceptor.setFutureTimeToLive(60);
    interceptor.setBspCompliant(true);
    interceptor.setStrictActionChecking(true);
    return interceptor;
}
~~~

**Validation `Crypto` needs only appropriate certificates/trust material**, never the partner's private key. If the client signs with an untrusted signer, the server must reject it. In multi-partner systems, a cryptographically trusted certificate **does not authorize** impersonating other partners: enforce identity mapping and authorization per signer, tenant, and operation.

### 11.3. `CryptoFactoryBean` and Material

Spring-WS provides `CryptoFactoryBean` to create `org.apache.wss4j.common.crypto.Crypto` from key/trust material:

~~~java
import java.io.IOException;
import org.springframework.core.io.Resource;
import org.springframework.ws.soap.security.wss4j2.support.CryptoFactoryBean;

static CryptoFactoryBean cryptoFromStore(
        Resource storeResource,
        String storePassword) throws IOException {

    CryptoFactoryBean crypto = new CryptoFactoryBean();
    crypto.setKeyStoreLocation(storeResource);
    crypto.setKeyStorePassword(storePassword);
    return crypto;
}
~~~

This illustrates **factory bean wiring**, without registering a `@Bean` or returning an uninitialized `Crypto`. Inside a Spring container, `FactoryBean` lifecycle handles initialization and creates the `Crypto` instance. If initialized manually, follow its full lifecycle and handle exceptions. Set `KeyStoreType`, provider, alias, and trust validation per version/PKI—never assume every store is JKS.

### 11.4. Testing a Missing Alias During Signing

Run a test at the **client boundary**:

~~~text
Given:
  Client SOAP template has WSS4J outbound Signature.
  clientSigningCrypto uses a valid PKCS#12.
  securementSignatureUser = "alias-does-not-exist".

When:
  marshalSendAndReceive(GetOrderRequest).

Then:
  Local securement fails to complete.
  HTTP test endpoint receives no improperly signed SOAP request.
  Zero fallback to unsigned or UsernameToken-only.
  Exception is categorized in internal logs
  without exposing keystore passwords.
~~~

Similarly, point the alias to a **certificate-only entry** and verify WSS4J refuses to sign. Never edit the server's truststore to "fix" a missing local signing key; the server has not even seen a request yet.

## 12. Spring-WS/WSS4J: Testing Missing Private Keys for Decryption

In XML Encryption:

- **Client encrypts** using the **server/recipient's public certificate**.
- **Server decrypts** using the **matching private key**.
- A public certificate is **insufficient** to decrypt a SOAP message encrypted for the recipient's private key.

### 12.1. Sender Side: Choosing the Recipient Public Key

~~~java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

static Wss4jSecurityInterceptor encryptForServer(
        Crypto serverPublicCrypto, String serverRecipientAlias) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setSecurementActions("Encrypt");
    interceptor.setSecurementEncryptionCrypto(serverPublicCrypto);
    interceptor.setSecurementEncryptionUser(serverRecipientAlias);
    interceptor.setSecurementEncryptionKeyTransportAlgorithm(
            "http://www.w3.org/2001/04/xmlenc#rsa-oaep-mgf1p");
    return interceptor;
}
~~~

This snippet illustrates **recipient key and key transport** only. Content encryption algorithms (e.g., AES) and encrypted parts must match policy/WS-Policy and undergo partner interop tests. Never enable RSA PKCS#1 v1.5 key transport just because an older client fails RSA-OAEP.

### 12.2. Receiver Side: Only the Matching Recipient Private Key Can Decrypt

~~~java
import javax.security.auth.callback.CallbackHandler;
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

static Wss4jSecurityInterceptor decryptAtServer(
        Crypto serverPrivateCrypto,
        CallbackHandler privateKeyPasswordCallbacks) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setValidationActions("Encrypt");
    interceptor.setValidationDecryptionCrypto(serverPrivateCrypto);
    interceptor.setValidationCallbackHandler(
            privateKeyPasswordCallbacks);
    return interceptor;
}
~~~

**Mandatory negative tests:**

| Test | Change | Expected |
| --- | --- | --- |
| `missing-private-key` | Server Crypto holds only public cert | Cannot decrypt; domain never runs |
| `wrong-decryption-alias` | Keystore holds private key A yet ciphertext targets B | No matching key found / decryption fails |
| `wrong-private-key-password` | Private key callback password wrong | Decryption fails; no plaintext returned |
| `wrong-recipient-certificate` | Client picks public cert B while server holds only private key A | Cannot decrypt |
| `wrong-key-transport` | Disallowed algorithm used | WSS4J validation rejects |
| `valid-control` | Encrypted for public cert A and server holds private key A | Decryption passes and payload matches XSD |

**Algorithm note:** "public/private key mismatch" does not always throw the exact same exception across JCE providers. Failure can occur while looking up the private key, unwrapping the content-encryption key, or decrypting XML. Assert **payload cannot be read and zero side effects occurred** rather than matching exact error text.

### 12.3. Signer and Recipient Key Pairs May Differ

A partner setup may use:

~~~text
client-signing-key:     signs SOAP request
server-verify-trust:    trusts client's public cert

server-encryption-cert: client encrypts request for this
server-decryption-key:  server's matching private key

server-signing-key:     signs SOAP response
client-verify-trust:    trusts server's public cert
~~~

Never confuse the alias of **`client-signing-key`** with **`server-encryption-cert`**, or put the sender's private key into a recipient truststore. Every test must explicitly specify **who holds the private key, who holds the public key, and who verifies**.

## 13. Server and Client: Registering Interceptors to Test the Real Flow

In Spring-WS 4.x, `Wss4jSecurityInterceptor` must be registered **in the right place**.

### 13.1. Server Endpoint Interceptor

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class WsSecurityTestConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor verifier;

    public WsSecurityTestConfiguration(
            Wss4jSecurityInterceptor verifier) {
        this.verifier = verifier;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(verifier);
    }
}
~~~

Tests must verify **requests actually match an `@Endpoint`** and the interceptor ran. If a request has the wrong Body QName from the start, the dispatcher may fail to resolve an endpoint—producing an error **not because the certificate was rejected**, which is a false positive.

### 13.2. Client `WebServiceTemplate` Interceptor

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

static void installSecurity(
        WebServiceTemplate template,
        Wss4jSecurityInterceptor security) {
    template.setInterceptors(new ClientInterceptor[] {security});
}
~~~

This is illustrative wiring; `template` still needs a message factory, JAXB marshaller/unmarshaller, HTTP sender, and endpoint URL. When testing two clients with different certificates, **create two independent template/interceptor setups**. Never mutate alias/`Crypto` on one shared singleton `Wss4jSecurityInterceptor` across parallel tests.

### 13.3. Response Validation Is Also Mandatory

When the server signs SOAP responses:

- Server `securementSignatureCrypto` needs the server's private signing key.
- Client `validationSignatureCrypto` must trust the server's signer/chain.
- Client must never unmarshal the response or pass data to domain logic before signature validation passes per policy.

Negative response tests need a SOAP response **actually signed** with an untrusted/expired signer; `withPayload(...)` mocks containing bare XML Body **do not test** certificate trust on signed responses.

## 14. Verifying the Right Failure Type: Where Did It Fail?

If a test asserts only `assertThrows(Exception.class, ...)`, a DNS error, malformed XML, or missing `SOAPAction` can turn the test "green" without certificate validation ever running.

### 14.1. Build a Positive Control Before Every Negative Test

In the exact same environment:

1. Request conforms to XSD, SOAP version, WSDL operation, and JAXB binding.
2. HTTPS hostname/SAN, CA, certificate validity, key usage, and TLS protocol are valid.
3. For mTLS: client key/certificate and server client-auth policy are valid.
4. For WS-Security: signer/decrypter/recipient `Crypto`/alias/passwords are valid.
5. Endpoint dispatches cleanly, domain service runs the expected number of times, and response matches contract.

Once the baseline passes, flip **one** piece of material or configuration (expired cert, CA B, missing alias) and run the negative test. Changing hostname, SOAP version, and truststore simultaneously prevents isolating root cause.

### 14.2. Inspect the Cause Chain Instead of Matching Exception Text

A test helper can walk wrapped framework exceptions:

~~~java
static boolean hasCause(
        Throwable error,
        Class<? extends Throwable> expectedType) {

    for (Throwable current = error;
            current != null;
            current = current.getCause()) {
        if (expectedType.isInstance(current)) {
            return true;
        }
    }
    return false;
}
~~~

Example assertion after a failed HTTPS test call:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import javax.net.ssl.SSLHandshakeException;

// Throwable failure = assertThrows(..., () -> soapClient.call(...));
assertTrue(hasCause(failure, SSLHandshakeException.class)
        || isOtherDocumentedTlsFailure(failure));
~~~

This is an **assertion pseudocode sketch**: `failure` and `isOtherDocumentedTlsFailure` belong to your test harness, not the Java SDK. Before marking the test PASS, verify the error originated in certificate/hostname/PKIX checks rather than DNS or connection refused.

### 14.3. Result States to Record

| Variable | Example Values | Meaning |
| --- | --- | --- |
| `phase` | `TLS_HANDSHAKE`, `SOAP_SECUREMENT`, `SOAP_VALIDATION` | Identifies failing layer |
| `certificateCase` | `EXPIRED_LEAF`, `UNTRUSTED_CA`, `MISSING_PRIVATE_KEY` | Fixture variant |
| `httpRequestObserved` | true/false | Did sender issue POST to test endpoint? |
| `soapFaultObserved` | true/false | Was a valid SOAP Fault returned? |
| `domainCalls` | 0 or 1 per test | Any side effects? |
| `tlsPeerVerified` | true/false/unknown | Did TLS peer trust/hostname pass? |
| `wss4jValidated` | true/false/not-reached | Did Signature/Encryption pass? |
| `noSecretExposure` | true/false | Did logs/Faults stay secret-free? |

**Never assume `httpRequestObserved=false` on a handshake failure** merely because the server endpoint never ran: the client still opened TCP and exchanged TLS bytes, yet **no HTTP SOAP POST reached processing**. Capture observations at the right layer and report accurately.

## 15. Complete Negative Test Matrix by Certificate Role

| ID | Layer | Faulty Side | Fixture / Variation | Primary Expectation | SOAP Fault? |
| --- | --- | --- | --- | --- | --- |
| **TLS-01** | HTTPS | Server | Expired leaf, valid CA/SAN/EKU | Client rejects TLS | Typically no |
| **TLS-02** | HTTPS | Server | Not-yet-valid leaf | Client rejects TLS | Typically no |
| **TLS-03** | HTTPS | Server | CA B, client trusts A only | PKIX path fails | Typically no |
| **TLS-04** | HTTPS | Server | Chain missing intermediate | Path fails in isolated test environment | Typically no |
| **TLS-05** | HTTPS | Server | Trusted leaf yet SAN mismatches host | Endpoint identity fails | Typically no |
| **TLS-06** | HTTPS | Server | `clientAuth`-only certificate | Rejected per TLS purpose policy | Typically no |
| **TLS-07** | HTTPS | Server | Keystore missing server private key | Connector fails to present valid identity | No |
| **MTLS-01** | mTLS | Client | Expired client leaf | Server rejects client authentication | Typically no |
| **MTLS-02** | mTLS | Client | Client cert signed by CA B, server trusts A only | Server rejects client | Typically no |
| **MTLS-03** | mTLS | Client | Missing client private key/certificate | `client-auth=need` never bypassed | Typically no |
| **MTLS-04** | mTLS | Client | Client cert lacks `clientAuth` EKU | Rejected per policy/provider | Typically no |
| **MTLS-05** | mTLS | Client | Wrong client private key alias/password | Client cannot present valid identity or init fails | Typically no |
| **WSS-01** | Signature | Client signer | Expired signer leaf, valid chain | WSS4J rejects signer | Possibly |
| **WSS-02** | Signature | Client signer | CA B, server trusts A | WSS4J rejects untrusted signature | Possibly |
| **WSS-03** | Signature | Client signer | Missing alias | Client fails to sign; sends nothing unsigned | Usually no |
| **WSS-04** | Signature | Client signer | Certificate-only entry | Cannot find signing private key | Usually no |
| **WSS-05** | Signature | Client signer | Wrong private key password | Local securement fails | Usually no |
| **WSS-06** | Signature | Client signer | Private key/certificate mismatch | Signing/verification fails or load fails | Depends where caught |
| **WSS-07** | Signature | Server signer | Server lacks private signing key for response | Must never return unsigned response if signed required | Depends |
| **WSS-08** | Signature | Server signer | Server signer cert expired/untrusted at client | Client rejects signed response | Client-side validation failure |
| **ENC-01** | XML Encryption | Server recipient | Missing decryption private key | Cannot decrypt; domain never runs | Possibly |
| **ENC-02** | XML Encryption | Server recipient | Client encrypts for different public key | Decryption fails | Possibly |
| **ENC-03** | XML Encryption | Server recipient | Wrong decryption key password/alias | Cannot unwrap/decrypt | Possibly |
| **ENC-04** | XML Encryption | Client recipient | Server encrypts response for wrong public key | Client cannot decrypt response | Client-side validation failure |
| **CERT-01** | PKIX policy | Receiver | Revoked certificate | Rejected **when revocation enforced** | Per TLS/WSS |
| **CERT-02** | Authorization | Receiver | Valid cert belonging to another partner | Denies operation/resource access | SOAP authorization fault or policy response |

### 15.1. Not Every Test Returns the Same HTTP Status

- **TLS/mTLS handshake failure:** usually no SOAP message exists to build a Fault. Client receives a transport/TLS exception.
- **WSS4J inbound validation failure:** if the SOAP Envelope parses and the interceptor runs, the server **may** return a SOAP 1.1 `Client` or SOAP 1.2 `Sender` Fault.
- **Outbound signer missing key:** client may fail **before sending**, with no HTTP response at all.
- **Outbound server response signing failure:** failure can occur after the domain service already executed, leaving the business outcome **ambiguous** to the caller.

Therefore **never** write every test as `assertSoapFault("InvalidSecurity")` and treat network errors as implementation bugs.

## 16. Testing SOAP Faults, Transport Errors, and Zero Side Effects

### 16.1. Server-Side Negative Test with `MockWebServiceClient`

`MockWebServiceClient` exercises SOAP through Spring-WS server infrastructure and verifies **the interceptor rejects requests lacking valid WS-Security**.

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

String validBusinessPayload = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

MockWebServiceClient mockServer =
        MockWebServiceClient.createClient(applicationContext);

// Missing wsse:Security: negative test confirming security is required.
mockServer.sendRequest(
        withPayload(new StringSource(validBusinessPayload)))
    .andExpect(clientOrSenderFault());

// Also assert verify(domainService, never()).findOrder(...).
~~~

**This is an abbreviated JUnit snippet**, requiring a Spring test context, matching `@Endpoint`, registered security interceptor, and mocked domain service. `clientOrSenderFault()` checks the SOAP Fault category; it **does not test expired/untrusted certificates**. For certificate tests, send a SOAP request **actually signed with a test private key** and vary the fixture accordingly.

### 16.2. Generating Actually Signed SOAP Requests

Suitable positive/negative setup:

~~~text
Test client: WebServiceTemplate
    + SaajSoapMessageFactory
    + Jaxb2Marshaller(GetOrderRequest)
    + Wss4jSecurityInterceptor(securementActions="Timestamp Signature")
    + clientSigningCrypto(test private key)

Test server:
    + @Endpoint GetOrderRequest
    + Wss4jSecurityInterceptor(validationActions="Timestamp Signature")
    + validationSignatureCrypto(test truststore)
    + Mock domain service / invocation counter
~~~

Test case `WSS-02` uses a client signing key/cert issued by CA B while the server trusts CA A. HTTP(S) **must still succeed** if the separate TLS server certificate is valid; WSS4J then rejects the signature. If you accidentally reuse the CA B certificate for **mTLS identity** too, the request fails at TLS and never reaches WSS4J—meaning your test failed to isolate the layers.

### 16.3. Client-Side Signed Response Testing

`MockWebServiceServer` tests `WebServiceTemplate`, yet a `withPayload(...)` stub supplies plain XML and **does not generate a real X.509 signature**. To test an expired/untrusted **server SOAP signer**:

1. Have a test server build the SOAP response using WSS4J outbound `Signature` with a signer fixture.
2. Client uses `validationActions="Timestamp Signature"` and `validationSignatureCrypto` trusting CA A.
3. First run with valid signer A → response unmarshals cleanly.
4. Next run with CA B signer or expired leaf → client rejects **before domain code consumes the response**.
5. Confirm there is no fallback to "unmarshal as plain XML if verification fails".

When serving responses over a real HTTP(S) test server, keep the TLS server certificate valid so **you do not confuse `TLS-03` with `WSS-08`**.

### 16.4. Avoiding False Positives When Tests Bypass the Interceptor

A test may see HTTP 500 because:

- `@Endpoint` was not component-scanned.
- Wrong SOAP Envelope version (`VersionMismatch`).
- Mismatched JAXB request root QName.
- Test fixture missing runtime SAAJ/JAXB providers.
- Client POSTed to `.wsdl` instead of the SOAP endpoint.
- Security interceptor was never added to the endpoint mapping chain.

To prove WSS4J validation actually executed:

- Maintain a **positive fixture** with the exact same Body, URI, and SOAP version.
- Change only the certificate, key, or trust material.
- Inspect WSS4J/endpoint security rejection metrics/counters or sanitized fault causes.
- Assert domain service invocation count is **0** on negative and **1** on positive.
- Never let a test pass simply on "any exception thrown".

## 17. Response-Signing Negative Tests: The Risk of "Server Processed Yet Client Never Received"

An easily overlooked failure:

~~~text
Client sends valid PlaceOrder request.
Server validates request successfully.
Domain service persists order O-100.
Server prepares to sign SOAP response.
WSS4J cannot find server-signing private key.
Server cannot send a contract-compliant signed response.
Client times out or receives a server error.
~~~

The client **cannot tell** whether the order was created. This is an **outbound server securement failure** occurring after business side effects.

### Preventive Measures

1. **Preflight key material** at startup or before accepting traffic: verify signing alias exists, private key unlocks, certificate is valid, and key pair/algorithms match.
2. With HSM/KMS, monitor availability and key permissions; fail closed if contract-compliant responses cannot be produced.
3. For side-effecting operations, provide a **business idempotency key** and status/reconciliation endpoints.
4. Never emit an **unsigned** response to "report success" when WSDL/WS-Policy requires signed responses.
5. Intentionally test making the response-signing key unavailable and verify transaction/service outcomes per design rather than assuming domain work always rolls back.

**Never equate WS-Security replay protection with business idempotency:** when retrying a business call, the new request needs a fresh Timestamp/Nonce/Signature yet carries the same idempotency key bound to the caller and business payload.

## 18. Multi-Party Certificate Chain and Interoperability Testing

In enterprises, a SOAP client may call a .NET/WCF service through an ESB or reverse proxy; certificates may be verified across multiple hops:

~~~mermaid
flowchart LR
    A["Spring-WS client"] -->|"TLS #1"| B["API gateway / proxy"]
    B -->|"TLS #2"| C["SOAP service"]
    A -->|"WS-Security signed/encrypted SOAP"| C
    C -->|"WS-Security signed response"| A
~~~

### 18.1. Trust Pairs to Keep Distinct

| Hop | Who Verifies? | Which Certificate? | Key Negative Tests |
| --- | --- | --- | --- |
| Client → Gateway | Client | Gateway HTTPS server cert | Expired/untrusted/SAN |
| Gateway → Backend | Gateway | Backend HTTPS cert | Expired/untrusted/chain |
| mTLS Client → Gateway | Gateway | Client mTLS cert | Expired/wrong issuer/no key |
| mTLS Gateway → Backend | Backend | Gateway outbound mTLS cert | Wrong identity/expired |
| SOAP request | Backend WS-Security | Client SOAP signer cert | Expired/untrusted/wrong signer |
| SOAP response | Client WS-Security | Backend SOAP signer cert | Expired/untrusted signer |
| Encrypted request | Backend WS-Security | Recipient private key | Wrong/missing private key |

**Terminating TLS at the gateway does not make WS-Security Signatures redundant** when the contract requires message protection to the backend. Conversely, having WS-Security never justifies skipping HTTPS hostname verification.

### 18.2. Proxies Must Never Silently Alter Signed SOAP Headers

If `wsa:To`, `wsa:Action`, custom tenant headers, or the SOAP Body are in signed parts, a proxy rewriting XML breaks the signature. Tests must:

1. Send signed requests through the real proxy or an equivalent fixture.
2. Verify WSS4J succeeds when the proxy leaves signed bytes intact.
3. Intentionally alter a signed Header in a test → verification must fail.
4. Confirm HTTP URL rewriting by the proxy does not rewrite `wsa:To` outside contract rules.
5. Never strip signed headers from policy just to turn proxy tests "green".

### 18.3. Testing .NET/WCF/ESB Interoperability

Different stacks vary in:

- `BinarySecurityToken` placement or `KeyIdentifier` modes (`DirectReference`, `IssuerSerial`, ...).
- Signature, Digest, and Canonicalization algorithms.
- `Signature` vs `Encrypt` order and signed parts.
- SOAP 1.1/1.2 Fault layouts and certificate validation rules.
- Mutual TLS client certificate selection/aliases.
- OCSP/CRL reachability and chain building.

Never assume a "passing Spring-WS config" passes against every stack. Agree on **contracts/WS-Policy and wire-level fixtures**, backed by matching expiry/trust/mismatch negative tests.

## 19. Controlling Certificates in CI/CD and Test Environments

### 19.1. Avoid Brittle Real-Clock Test Dependencies

**Never** issue a 24-hour "good" certificate and check it into CI permanently; eventually every positive test will fail due to expiry with zero code changes.

Options:

| Fixture Approach | Advantage | Limitation |
| --- | --- | --- |
| **Long-expired** leaf with fixed dates | Negative test stays deterministically expired today | Tests only one time scenario |
| **Long-lived valid** leaf for tests only | Stable positive CI runs | Must track and rotate before expiry |
| PKIX unit test using `setDate(...)` | Deterministic across arbitrary instants | Does not test runtime TLS handshakes |
| Ephemeral certs generated per CI run by test CA | Guarantees fresh valid positive certs | Adds complexity; must secure test private keys and reproducibility |
| `Clock` injection at app/domain layer | Easy app-policy testing | JSSE/WSS4J providers ignore app `Clock` by default |

**Never alter the global OS/JVM clock or NTP on shared CI runners** just to force TLS expiry: it breaks unrelated tests, timestamps, tokens, and tooling. For handshake expiry, use **pre-expired leaf fixtures**; for unit/PKIX boundaries, use fixed-date APIs like `X509Certificate.checkValidity(Date)` / `PKIXParameters.setDate(Date)`.

### 19.2. Dynamic Test Certificates and Reproducibility

When CI generates test PKI per build:

1. Create isolated Test CA A and CA B in an isolated sandbox.
2. Assign clear serial numbers, SANs, EKUs, and KeyUsages per fixture.
3. Generate expired/future leaves from a test issuer supporting explicit validity windows; record metadata alongside fixtures.
4. Keep secret material strictly in temporary workspaces with tight file permissions.
5. Have every test load its explicit identity/truststore rather than relying on JVM global `cacerts`.
6. Delete temporary private keys post-test per policy.
7. Publish only **public fingerprint/serial/time metadata** in build reports—never private keys.

If your CLI tool cannot easily set past `NotBefore`/`NotAfter` in one command, use a test PKI library or pre-generated offline fixtures; **never take an expired production certificate** as a shortcut.

### 19.3. Splitting Test Jobs Across the Pipeline

~~~text
PR / fast tests
  - X509 validity fixed-time tests
  - Keystore alias / entry type / pair checks
  - PKIX chain validation with isolated anchors
  - MockWebServiceClient missing-security negative test

Integration pipeline
  - Embedded HTTPS server: expired/untrusted/SAN
  - Embedded mTLS: expired client/CA mismatch/no key
  - WSS4J request signature: expired/untrusted/missing key
  - WSS4J encryption/decryption: recipient key mismatch
  - Secure response validation: expired/untrusted server signer

Pre-release / contract interoperability
  - Gateway/proxy topology, certificate rotation
  - .NET/WCF or ESB partner test environments
  - Revocation behavior, key algorithm restrictions
  - WS-Addressing signed headers, MTOM attachment coverage
  - Concurrent load/retry/idempotency scenarios
~~~

**Never run negative tests using real partner certificates against production endpoints** without explicit authorization and an operational plan. Failing calls can trigger anti-abuse lockouts, audit alerts, or outages.

## 20. Fixture Security and Error Logging

Public certificates may be stored for fingerprint verification; **private keys and passwords remain secrets**, even if a test private key is named `demo`. For production keys, never write them to logs or paste them into support tickets.

### What Should Be Logged

~~~text
partner=orders-partner
operation=GetOrder
phase=SOAP_VALIDATION
failureClass=UNTRUSTED_SIGNER
soapVersion=1.1
publicCertFingerprint=SHA256:... (redacted/approved)
requestCorrelationId=req-8f21
domainCalls=0
~~~

This is a **suggested log format**, not automatic Spring-WS/WSS4J output. In production logs, use governed correlation IDs and avoid high-cardinality metric labels or exposing sensitive identities unnecessarily.

### What Must Never Be Logged

- Raw `wsse:Security`, `UsernameToken` passwords/digests, Nonces, private key bytes.
- PKCS#12/JKS passwords, key passwords, and secrets fetched from a secret manager.
- Full SOAP Bodies holding PII or sensitive contracts/documents.
- Decrypted SOAP messages or raw MTOM attachments.
- Private keys exported as PEM.
- Overly detailed trust/alias diagnostics in public SOAP Faults.

**Error messages returned to partners** should stay neutral, such as "Request does not meet security policy". Internal logs may classify `EXPIRED_CERTIFICATE`, `UNTRUSTED_CHAIN`, or `MISSING_SIGNING_KEY` after redacting secrets.

### Never "Fix" a Failing Negative Test by Turning Off Security

Fixes that code reviews must block:

~~~text
TrustManager accepting all certificates.
HostnameVerifier always returning true.
Disabling mTLS client-auth in production.
Disabling WSS4J validationActions when a partner cert breaks.
Disabling certificate expiry checks.
Falling back to an arbitrary private key alias if the configured alias is missing.
Falling back from signed SOAP responses to unsigned XML.
Disabling timestamp/replay checks to accommodate retries.
~~~

These changes turn a configuration error into a **security vulnerability**. The real fix is supplying valid certificates/chains/key material, updating trust policies under governance, synchronizing clocks/rotations, and re-testing.

## 21. Quick Diagnostics for Certificate and Key Failures

| Symptom | What to Investigate | What Not to Do |
| --- | --- | --- |
| `PKIX path building failed` on HTTPS | CA, intermediate, client/server truststore, sent chain | Trust-all, disable SSL verify |
| `CertificateExpiredException` in TLS | Leaf validity, clock, trust anchors, and target endpoint | Manually shift client clock to pass |
| `CertificateNotYetValidException` | `NotBefore`, clock skew, CA issuance pipeline | Broaden TTL everywhere |
| Hostname verification error | SAN, URL host, proxy TLS termination | `NoopHostnameVerifier` |
| `SSLHandshakeException` on mTLS | Client cert, private key, server `client-auth`, EKU/trust | Downgrade to HTTP |
| mTLS test uses cert-only store | Missing `PrivateKeyEntry` | Import more public certs expecting a private key |
| HTTP(S) passes yet SOAP `InvalidSecurity` | WSS4J trust/signature/policy, signed Body/Headers | Swap SSL truststore to fix SOAP signature |
| Client fails before POST | Signing alias/password/private key or JAXB/OXM setup | Increase HTTP timeout |
| SOAP decrypt fails | Recipient certificate, private decryption key, alias/password, algorithms | Remove `Encrypt` action |
| Server response fails to sign | Server signer private key unavailable | Return unsigned response when contract requires signed |
| Valid cert chain yet operation denied | Principal-to-partner/tenant/permission mapping | Treat valid cert as superuser |
| Revoked cert still accepted | Revocation disabled or CRL/OCSP fail-open | Claim expiry tests cover revocation |
| Behavior differs across pods | Divergent trust/key material, clocks, or caches | Disable validation on one pod |
| Cert-swap test still passes | Reused TLS connection/`SSLSession` | Conclude verifier ignores expiry |
| SOAP Fault exposes alias/key details | Internal exception leaked into `faultstring` | Log even more raw secrets |

### Repeatable Debugging Flow

~~~mermaid
flowchart TD
    A["SOAP call fails"] --> B{"Did TLS/mTLS handshake succeed?"}
    B -->|No| C["Leaf validity, CA chain, SAN, EKU,<br/>identity private key, client-auth"]
    B -->|Yes| D{"Did outbound WS-Security sign/encrypt?"}
    D -->|No| E["Signing/decryption alias, PrivateKeyEntry,<br/>password, recipient key, algorithm"]
    D -->|Yes| F{"Did server WSS4J validate/decrypt?"}
    F -->|No| G["Signer trust, expiry, signed parts,<br/>recipient private key, crypto policy"]
    F -->|Yes| H{"Did XSD/JAXB and principal authz pass?"}
    H -->|No| I["Contract, tenant/resource permission"]
    H -->|Yes| J["Domain service and signed response"]
    J --> K{"Did client verify/decrypt response?"}
    K -->|No| L["Server signing cert trust/expiry,<br/>client decryption private key"]
    K -->|Yes| M["Success; verify business data"]
~~~

**The first failing check** points to the layer to inspect first. If HTTPS handshake fails, do not tweak JAXB generated classes. If HTTPS passes yet WSS4J rejects the signer, do not blindly add a CA to the **TLS truststore** thinking it updates WS-Security trust `Crypto`.

## 22. Hands-On Exercises and Scenario Questions

### Exercise 1 — Testing an Expired Certificate at the Right Layer

Prepare a leaf `test-server-expired` with SAN `DNS:soap.test.local`, signed by trusted CA A, with only `NotAfter` expired. Start the HTTPS test server with that cert/key and call it via `WebServiceTemplate` using truststore A. Record:

- Was any SOAP HTTP response produced?
- Is the exception a transport/TLS error or a SOAP Fault?
- Were `@Endpoint` and the domain service invoked?
- What changes when replacing the leaf with unexpired `test-server-valid`?

**Expected answer:** the expired leaf is rejected by the TLS client and business logic never runs; the positive valid leaf passes. Never disable hostname verification or fall back to HTTP.

### Exercise 2 — Deterministic Time Unit Tests

Use `X509Certificate.checkValidity(Date)` with a fixed `Instant` to test `CertificateExpiredException` and `CertificateNotYetValidException`. Then add a chain-trust test using `PKIXParameters.setDate(Date)`.

**Question:** why do these two unit tests still not prove an mTLS handshake works?

**Guidance:** they do not test client certificate selection, TLS protocol, hostname/SAN, HTTP senders, or real server `client-auth`. Add an embedded HTTPS/mTLS test.

### Exercise 3 — Untrusted CA with Positive Control

Create independent CA A and CA B. Client trusts only A; server uses leaf B with valid SAN, EKU, and dates. Run the TLS call and confirm rejection. Repeat with leaf A to prove valid calls pass.

**Question:** if leaf B is rejected yet you also changed the hostname, can you conclude the CA trust test passed?

**Guidance:** no; vary only CA/chain while keeping hostname/SAN and all other parameters identical.

### Exercise 4 — Missing Private Key in PKCS#12

Create a store holding only a `trustedCertEntry` for `client-cert`. Inspect with `keytool -list -v` and `KeyStore.isCertificateEntry(...)`. Use that store as the client mTLS identity against a `client-auth=need` server.

**Expected answer:** the client cannot prove identity with a private key, and the server rejects it as a valid mTLS client. Re-importing public certificates **will not** fix this.

### Exercise 5 — Alias and Password in SOAP Signatures

Create a valid signer key/certificate in a test keystore. Configure WSS4J outbound `Signature` with an existing alias and run a positive test. Then:

1. Change to a nonexistent alias.
2. Change to a certificate-only alias.
3. Change the private-key password.
4. Verify local securement fails and nothing unsigned is sent.

**Key point:** the failure is not necessarily `SoapFaultClientException`; the client may not have sent an HTTP POST at all.

### Exercise 6 — Untrusted Signer Certificate

Configure the WSS4J server's `validationSignatureCrypto` to trust signer A. Create a SOAP request signed with private key/certificate B that is **still unexpired and mathematically valid**. Send it over HTTPS whose separate TLS setup is valid.

**Expected answer:** SOAP signature/trust validation rejects it, and the business endpoint never runs. If TLS also fails, fix your fixtures so the layers are tested independently.

### Exercise 7 — Missing Private Key for Decryption

Client encrypts the SOAP Body with public certificate A. Server holds only private key B. Then run a positive control with server holding private key A.

**Guidance:** pointing `validationDecryptionCrypto` at a truststore holding only public cert A is insufficient. Decryption requires the matching private key, password/callback, and supported algorithms.

### Exercise 8 — Expired Signed Response

Have the SOAP server sign its response with an expired signer certificate while the server's HTTPS certificate remains valid. Client requires response `Signature` and `Timestamp`.

**Expected answer:** client rejects the response during WSS4J validation rather than unmarshalling and using data "temporarily". Distinguish this from HTTPS expiry.

### Exercise 9 — Certificate Rotation and Pooled TLS Connections

On a test server, replace certificate A with certificate B after the client already established a connection. Send again via the connection pool and compare against a fresh client/`SSLContext`.

**Question:** why can the two tests yield different outcomes?

**Guidance:** an existing connection or `SSLSession` may be reused; a fresh handshake is required to observe the new certificate. Controlled trust rotation procedures are also required.

### Exercise 10 — Cross-Platform Incident

A Java SOAP client calls a .NET/WCF endpoint. HTTPS passes and the SOAP request is signed, yet the server returns `InvalidSecurity`. Both teams insist "the certificate is not expired". Write an investigation plan:

1. Confirm SOAP version, action, body QName, and WSS4J/WCF policy.
2. Cross-check signer certificate fingerprint/issuer/chain, not just `NotAfter`.
3. Inspect key identifier, signed parts, canonicalization, algorithms, and timestamp/clock.
4. Verify principal mapping and signer authorization for the operation.
5. Use test fixtures A/B; never paste private keys or passwords into tickets.

**Guidance:** an unexpired certificate is **necessary but insufficient**; a signature can be mathematically valid while the signer is untrusted or signed parts/policy mismatch.

### Exercise 11 — Security Regression Review

A PR adds `TrustAllStrategy` to "fix staging certificate errors" and falls back to sending unsigned SOAP when the client signing alias is missing. Identify the security flaws, write negative tests to catch the regression, and propose a safe fix.

**Expected answer:** reject the PR; provision the right CA/chain/alias/private key in staging, keep validation mandatory, and fail closed.

## 23. Acceptance Checklist for Certificate and Private Key Testing

| Category | Must Pass |
| --- | --- |
| **Clear scope** | Know whether testing TLS server, mTLS client, SOAP signer, or SOAP decryption recipient |
| **Positive baseline** | Same request/URI/hostname/CA/key algorithms with valid fixtures passes |
| **Expired** | Expired leaf rejected; future `NotBefore` tested |
| **Trust** | Untrusted CA B rejected; missing intermediate chain tested in isolated setup |
| **Hostname** | SAN mismatch rejected without disabling verification |
| **Usage** | `serverAuth`, `clientAuth`, and KeyUsage/algorithms match role |
| **Alias** | Alias verified; never falls back to "first key" when configured alias is missing |
| **Entry type** | Identity requires `PrivateKeyEntry`; truststore requires no private keys |
| **Key pair** | Private key matches public cert, key password, and chain |
| **mTLS** | Missing cert/private key or expired/untrusted client rejected at handshake |
| **WS-Security Signature** | Expired/untrusted signer cert and missing signing key rejected with no unsigned fallback |
| **WS-Security Encryption** | Recipient lacking decryption private key or holding wrong key rejects |
| **Signed response** | Client validates response signer and rejects expired/untrusted certs |
| **Certificate policy** | Trust anchor, signer-to-partner mapping, revocation/usage follow contract |
| **SOAP Fault vs TLS** | Never expect a SOAP Fault from a handshake error; never swallow local signing errors |
| **Side effects** | Endpoint/domain never runs on inbound security failure; outbound errors have idempotency/reconciliation |
| **CI determinism** | Fixtures/clocks controlled; never mutate OS time or depend on developer truststores |
| **TLS sessions** | Rotation tests force fresh handshakes rather than reusing pooled connections |
| **Cross-platform** | Java/.NET/ESB align on SOAP binding, key identifiers, signature/encryption, and cert trust |
| **Hardening** | Zero trust-all, zero hostname bypass, zero disabled validation, zero algorithm downgrades |
| **Privacy** | Never log private keys/passwords, sensitive SOAP Bodies, or `UsernameToken`s |
| **Operations** | Certificate expiry monitoring, rotation, alerts, and rollback plans tested ahead of expiry |

## 24. Authoritative References

Illustrative examples primarily target **Java 17+**, **Spring-WS 4.1.x**, and Apache WSS4J 2.x. Version changes can affect APIs, exception types, and TLS provider configuration; verify against official docs before applying to real systems:

- [Java SE — X509Certificate](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/X509Certificate.html): `checkValidity()`, `checkValidity(Date)`, `getNotBefore()`, and `getNotAfter()`.
- [Java SE — PKIXParameters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/PKIXParameters.html): trust anchors, `setDate(Date)`, and revocation validation options.
- [Java SE — KeyStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html): `isKeyEntry`, `isCertificateEntry`, `getKey`, and `getCertificateChain`.
- [Java SE — KeyManagerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html) and [TrustManagerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): TLS identity and trust configuration.
- [Spring Web Services Reference — Security](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): Signature, Encrypt, certificate trust, Crypto, SOAP Faults, and client/server WSS4J integration.
- [Spring-WS 4.1.4 — Wss4jSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): `validationSignatureCrypto`, `securementSignatureCrypto`, `validationDecryptionCrypto`, key identifiers, and revocation.
- [Spring-WS — CryptoFactoryBean](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/wss4j2/support/CryptoFactoryBean.html): loading key/trust material into Apache WSS4J `Crypto`.
- [Apache WSS4J](https://ws.apache.org/wss4j/): Crypto/trust config, XML Signature/Encryption, and processing errors.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS trust, server identity, and secure configuration.
- [OWASP Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): WS-Security, request processing, and message protection.

**Conclusion:** Certificate testing in **SPRING_WEB_SERVICES** must clearly separate **expired**, **untrusted**, and **missing/mismatched private keys**, while pinpointing whether failures occur at the **TLS/mTLS handshake**, **WSS4J outbound/inbound signing or decryption**, or **business authorization**. Reliable tests require a positive control, changing one independent variable at a time, asserting error boundaries and zero side effects, protecting secrets, and forbidding trust-all or unsigned fallbacks. Only when fixtures and checks run on both client and server—across HTTPS, SOAP Signature/Encryption, and signed responses—can the system prove it **rejects invalid identities and keys consistently, safely, and reproducibly**.
