# Managing Keystore Passwords and Separating Secrets from Source Code

## 1. The Problem: SOAP Contract Is Valid, Yet Where Do Keys and Passwords Live?

In enterprise SOAP integrations, a **Spring Web Services (Spring-WS)** service may require multiple kinds of secrets simultaneously: PKCS#12 keystore passwords, private-key entry passwords, HTTP Basic credentials, WS-Security `UsernameToken` shared secrets, secret-manager credentials, and sometimes HSM PINs.

For example, the application sends a `CreateShipment` request over HTTPS with **mutual TLS (mTLS)** while also signing the SOAP Body with a **WS-Security XML Signature**. The partner service must trust the client certificate at the TLS layer and verify the message signature at the SOAP layer. A simple yet dangerous configuration looks like this:

```java
// ANTI-PATTERN: illustrates how NOT to deploy to production.
String storePassword = "real-password-in-source";
String keyPassword = "another-real-password";
```

The problem is not merely that passwords sit in Git. They can end up in container image layers, CI logs, exception messages, heap dumps, terminal history, or configuration copied across environments. Rotating a password also forces rebuilding/redeploying code and risks service disruption.

The solution is to **separate secret material from source code and public metadata**, then map each password type precisely to where it is used. Secret loading must go through a managed source with least privilege, rotation, auditing, and an explicit lifecycle.

This lesson belongs to the **Certificates and Keys** chapter of the **SPRING_WEB_SERVICES** module, situated within the **contract-first** SOAP development path covering XSD/WSDL design, JAXB/OXM, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

### Objectives

After this lesson, you will be able to:

1. Distinguish **certificates**, public/private keys, keystores, truststores, and their respective passwords.
2. Explain why **store passwords**, **key-entry passwords**, **HTTP passwords**, **`UsernameToken` shared secrets**, and **HSM PINs** are not interchangeable.
3. Understand PKCS#12, JKS, PEM, PKCS#11, and their differences in key storage and protection.
4. Load Java keystores via `KeyStore.load(...)` using `char[]` obtained from a managed source.
5. Configure `KeyManagerFactory`, `TrustManagerFactory`, and `SSLContext` without hard-coding passwords.
6. Separate `WebServiceTemplate` TLS/mTLS settings from WSS4J SOAP signing/encryption settings.
7. Use `WSPasswordCallback` for `SIGNATURE`/`DECRYPT` with explicit aliases and secret scoping.
8. Design secret references, workload identities, rotation, caching, and fail-closed behavior.
9. Identify leak risks across logs, runtime environments, images, CLI commands, and heap dumps.
10. Design tests for keystores, mTLS, WS-Security, certificate renewal, and interoperability.

## 2. Terminology Map: Cryptographic Material and Where It Is Used

| Concept | Nature | Is It a Secret? | Used For |
| --- | --- | --- | --- |
| **Private key** | Secret half of an asymmetric key pair | **Yes, highly sensitive** | TLS client authentication, XML signing/decryption |
| Public key | Corresponding public half | No | Signature verification, encrypting for a recipient |
| X.509 certificate | Public key plus identity/issuer/validity and CA signature | The certificate itself is usually not secret | Verifying subject and trust chain |
| Keystore | Store holding key entries and/or certificates | **May hold private keys** | Protecting and accessing required material |
| Truststore | Store holding trusted certificates/CA anchors | Usually holds no private keys; **integrity must be protected** | Verifying peer certificates |
| Store password | Password passed to `KeyStore.load(...)` depending on format/provider | Yes | Opening / verifying store integrity |
| Key-entry password | Password protecting a private-key entry | Yes | Used by `KeyManagerFactory` or `KeyStore.getKey(...)` to unlock key |
| Alias | Entry identifier inside a keystore | Usually not, though still metadata | Selecting the right key/certificate |
| HSM/KMS key handle | Reference to a non-exportable key | Handle does not replace authorization | Signing/decrypting via provider/service |
| HTTP Basic password | Password for origin/gateway | Yes | HTTP `Authorization` |
| `UsernameToken` shared secret | Secret for WS-Security `UsernameToken` | Yes | Creating/validating tokens per profile |
| Vault access token | Credential for retrieving secrets | Yes | Calling the secret manager |

**A keystore password is not a private key.** A keystore may contain an encrypted private key protected by a password. Knowing the password does not yield the key without the file/store or provider access. Conversely, having a file containing a private key does not let you unlock the entry without the password.

### 2.1. Similar-Sounding Terms with Different Purposes

- **Keystore password** is not always equal to **key-entry password**.
- **Truststore password** is not "the CA's password"; it is used per format/provider to read or check store integrity.
- **Client certificate** is not **client private key**.
- **mTLS signing operation** in the TLS handshake is not the same as **XML Signature** on the SOAP Body, even if both share the same PKI under policy.
- **Certificate chain** is not automatically a list of trust anchors; the server/client still checks CAs, hostname/identity, and other constraints.

## 3. Keystores and Truststores in Java

`java.security.KeyStore` is an abstraction storing multiple entry types. A `KeyStore` can contain:

- `PrivateKeyEntry`: private key plus certificate chain.
- `TrustedCertificateEntry`: trusted certificate.
- `SecretKeyEntry` in certain keystore types/providers.

The terms "keystore" and "truststore" usually denote **usage roles**, not two completely different Java classes. Both can be loaded via `KeyStore.getInstance(type)` and `load(...)`.

### 3.1. Example Separation by Purpose

```text
shipment-client-identity.p12
  alias: client-mtls-v2
  PrivateKeyEntry
    client private key
    client certificate chain

shipment-soap-signing.p12
  alias: signer-v3
  PrivateKeyEntry
    XML Signature private key
    signing certificate chain

partner-trust.p12
  aliases: partner-root-ca, partner-intermediate
  TrustedCertificateEntry
    public CA certificates
```

This is a logical layout. In practice, mTLS and SOAP signing keys/certificates may share a store or live in separate stores depending on policy. **Separating stores, aliases, permissions, and lifecycles by purpose** generally simplifies rotation and least privilege. Never reuse one private key across every protocol just to cut down on config if PKI/security policy disallows it.

### 3.2. Truststores Still Require Protection

Certificates inside a truststore are typically public, yet if an attacker can replace a trusted CA or inject their own root CA, the application can be tricked into trusting a spoofed endpoint. Therefore enforce:

- Filesystem permissions and image/artifact integrity.
- Review/approval workflows for trust anchor changes.
- Auditing of certificate fingerprints and truststore versions.
- Never loading a truststore from a URL specified in a SOAP client/Body.
- Real certificate chain/hostname checks, not merely "the truststore file loaded".

## 4. PKCS#12, JKS, PEM, and PKCS#11

| Option | Meaning | Suitable When | Warning |
| --- | --- | --- | --- |
| **PKCS#12** (`.p12`/`.pfx`) | Standard container holding keys/certificates | Exchanging keystores across Java and many platforms | Store/key protection depends on provider; never assume identical password semantics across all files |
| **JKS** | Traditional Java keystore format | Legacy Java systems | Not the best default for new cross-platform interoperability |
| **PEM** | Text encoding of certificate/key material | TLS gateways, OpenSSL, and many cloud SDKs | A PEM file holding a private key is a strict secret despite being plain text |
| **PKCS#11** | API/protocol accessing a cryptographic token/HSM | Private key must never leave hardware | Requires provider, PIN/credentials, lifecycle, and device permissions |
| **Remote KMS/HSM** | Signing/decryption or key management service | Centralized audit and key isolation | Signing APIs may not map directly to `KeyStore.getKey` or default WSS4J `Crypto` |

In modern Java, **PKCS#12 is the common default** for file keystores. However, never convert JKS → PKCS#12 simply by renaming the file extension; perform an actual conversion and verify entries, certificate chains, algorithms, passwords, and interoperability.

### 4.1. Do Not Confuse File Format with Access Control

- An encrypted/protected `.p12` **does not replace** file access controls and a secret manager.
- A PEM certificate (`-----BEGIN CERTIFICATE-----`) is generally not secret.
- `-----BEGIN PRIVATE KEY-----` can be an **unencrypted** private key: protect it like your highest-sensitivity credential.
- `-----BEGIN ENCRYPTED PRIVATE KEY-----` still requires separate passphrase management.
- An HSM may forbid exporting keys, yet the application must still restrict permission to **use the key**.

## 5. Boundaries Between TLS/mTLS and WS-Security in Spring-WS

```mermaid
flowchart TD
    A[Application / WebServiceTemplate] --> B[SOAP Body from JAXB/OXM]
    B --> C[WS-Security WSS4J interceptor]
    C --> D[XML Signature / Encryption]
    D --> E[WebServiceMessageSender]
    E --> F[TLS / mTLS over HTTPS]
    F --> G[Partner endpoint]
    H[Managed secrets] --> I[Key password / Token provider]
    I --> C
    I --> F
    J[Keystore / HSM] --> C
    J --> F
    K[Truststore] --> F
```

Each layer consumes different material:

- **mTLS sender** uses `SSLContext`, client private key, certificate chain, trust anchors, and handshake.
- **WSS4J SOAP signing** uses `Crypto`/JCA private-key handling, signing alias, XML Signature policy, and key-entry password.
- **WSS4J SOAP validation** uses trust config/certificate validation, message references/algorithms, and optionally a callback to unlock decryption keys.
- **HTTP Basic/proxy** uses an HTTP credential provider; keep it out of the SOAP `KeyStore`.
- **Authorization** checks principal/tenant/permissions after security verification succeeds.

**TLS protects the transport channel; XML Signature protects messages across intermediaries.** A valid mTLS certificate does not prove the SOAP Body was signed per WSDL/security policy, and a valid SOAP signature does not prove the HTTP peer was mTLS-authenticated.

## 6. Why Must Keystore Passwords Never Live in Source Code?

An anti-pattern:

```java
KeyStore store = KeyStore.getInstance("PKCS12");
try (InputStream in = Files.newInputStream(
        Path.of("client-identity.p12"))) {
    store.load(in, "hardcoded-store-password".toCharArray());
}
```

That password can surface in:

1. Git history, forks, pull requests, and code review snapshots.
2. Build artifacts, compiled string constant pools, and caches.
3. Container image layers, config bundles, and backups.
4. Dependency/security scans, code search, and debugging sessions.
5. IDE autocomplete/indexing or terminal snippets.
6. Logs, stack traces, or memory dumps.
7. Config copies pasted into tickets, chats, or emails.
8. Shared secrets across dev/test and production.

Removing a literal in a new commit **does not revoke a secret already exposed in history**. If a real secret was ever committed, **rotate/revoke** it per plan, audit exposure, and check retention policies.

### 6.1. Does "Encrypting Passwords in Properties Files" Fully Solve It?

Only if **the decryption key does not sit alongside the data and is governed by a stronger trust boundary**. If both the encrypted password string and a hard-coded decryption key live in source code, an attacker can recover the secret; you only obfuscated the code without separating access control.

## 7. Classifying Configuration Metadata vs Secret Material

A SOAP client configuration should cleanly separate two categories.

**Metadata and policies suitable for reviewed configuration:**

- Endpoint URI, proxy host/port, SOAP version.
- Keystore/truststore resource references.
- Store types such as `PKCS12` or `JKS`.
- Key aliases such as `client-mtls-v2` or `signer-v3`.
- Logical secret reference names such as `secretref://prod/shipment/tls/store-password`.
- Connection timeouts, retry policies, expected peer identity.
- Allowed signature/encryption algorithms and certificate trust policies.

**Secret material that must flow through a separate managed channel:**

- Store passwords, key-entry passwords.
- Private-key bytes or HSM/KMS authentication PINs.
- HTTP passwords / Bearer tokens.
- WS-Security `UsernameToken` shared secrets.
- Client certificate bundles if they include a private key.
- Secret manager API tokens / workload credentials.

A config file free of **secret values** can still reveal topology and secret references. Protect metadata access per operational need, and apply strict protection to secret values.

## 8. Threat Model: Who Can Read Passwords?

| Scenario | Risk | Control |
| --- | --- | --- |
| Developer has repo read access | Password leaked in source | Never commit secrets; scanning and rotation |
| CI runner with unfiltered logs | Password printed to stdout/stderr | Redaction, minimal CI permissions, isolated jobs |
| Unauthorized container registry read | Secret baked into image/layer | Never copy private keys/secrets into build images |
| Compromised pod | Reads mounted secret or heap | Least privilege, pod isolation, rotation |
| Overly broad local file permissions | Another user reads PKCS#12/private key | ACLs/permissions and volume policies |
| SOAP client calls arbitrary URLs | SSRF or cross-origin credential leak | Destination allowlists, scoped HTTP auth |
| Full SOAP Header logged | Leaks `UsernameToken`/tokens/cert metadata | Mask/redact; never log raw payloads |
| Keystore/truststore tampered with | Swapped keys or trust anchors | Artifact integrity, signed releases, secure mounts |
| Secret manager outage | TLS/WS-Security fails to initialize | Fail closed, bounded cache/TTL, and runbooks |
| Certificate expired | mTLS handshake/signature fails | Expiry monitoring, early rollover |
| Unsynchronized secret rotation | Some pods still hold old passwords | Controlled cutover, probes, and instance audits |

**A secret manager does not eliminate risk**: it shifts trust to identity, policy, networking, auditing, and secret lifecycle controls. The goal is shrinking access scope and enabling rapid revocation, not promising nowhere can ever read a secret.

## 9. Architecture for Injecting Secrets into Applications

```mermaid
flowchart LR
    A[Reviewed configuration] --> B[Logical secret references]
    B --> C[Secret material adapter]
    D[Workload identity] --> C
    C --> E[Managed secret store]
    E --> C
    C --> F[Scoped char array lease]
    F --> G[KeyStore load / KMF / TLS]
    F --> H[WSS4J key password callback]
    G --> I[WebServiceTemplate]
    H --> I
    I --> J[SOAP partner]
```

**Never let a SOAP Body, SOAP Header, HTTP input, or caller parameter choose a secret reference.** References must come from operator-controlled configuration validated against an allowlist. With multiple partners, `partner/alias -> secretRef` must be a trusted mapping, never string concatenation from an unauthenticated username.

### 9.1. A Secret-Free Configuration Schema

```yaml
partner:
  shipment:
    endpoint-uri: https://soap.example.invalid/ws/shipments
    tls:
      identity-keystore: /run/secrets/shipment-client.p12
      truststore: /etc/certs/shipment-trust.p12
      key-alias: client-mtls-v2
      store-password-ref: secretref://prod/shipment/tls/store
      key-password-ref: secretref://prod/shipment/tls/key-client-mtls-v2
      truststore-password-ref: secretref://prod/shipment/tls/truststore
    ws-security:
      signing-alias: signer-v3
      signing-keystore: /run/secrets/shipment-signing.p12
      signing-store-password-ref: secretref://prod/shipment/ws-signing/store
      signing-key-password-ref: secretref://prod/shipment/ws-signing/key-signer-v3
```

This is an **illustrative schema**, not built-in Spring Boot auto-configuration properties. Paths and refs must be provisioned by the deployment environment, never taken arbitrarily from requests.

### 9.2. A `secretRef` Identifier Is Not a Password

`secretref://...` is a logical identifier, not a URL that an XML parser or HTTP client fetches directly. Only a governed adapter knows how to resolve it. If the secret provider uses a remote API, scope the application's access strictly to its required references.

## 10. An Abstraction for a Managed Secret Source

Rather than calling a Vault/AWS/GCP/Azure SDK directly inside the SOAP adapter, define a port:

```java
public interface ManagedSecretSource {
    /**
     * logicalRef belongs to an explicitly configured and approved list.
     * Returns a fresh lease without sharing buffers across requests.
     */
    SecretLease open(String logicalRef)
            throws SecretMaterialUnavailableException;
}
```

`ManagedSecretSource` and `SecretMaterialUnavailableException` are **application-defined types**, not built into Spring-WS. Real adapters might back onto:

- Workload identity + cloud secrets manager.
- Internal secret store over TLS with least privilege.
- A per-environment credential provisioning service.
- Kubernetes mounted secrets under strict policy.
- A PKCS#11/HSM PIN provider when needed.

What matters is testing that **the secret source can fail**, credentials can be revoked, and the client fails safely—never falling back to demo passwords, stale environment passwords, or hard-coded secrets.

## 11. `SecretLease`: Controlled Lifetime for `char[]`

In Java, `String` is immutable; there is no API to wipe its contents from the heap. Java cryptographic APIs such as `KeyStore.load(InputStream, char[])` and `KeyManagerFactory.init(KeyStore, char[])` accept `char[]`, allowing the caller to **zero out the buffer** after use.

```java
import java.util.Arrays;
import java.util.Objects;

public final class SecretLease implements AutoCloseable {
    private char[] value;

    /**
     * Takes ownership of a fresh char[] from the source.
     * The caller must not retain or mutate the array afterward.
     */
    public SecretLease(char[] ownedValue) {
        this.value = Objects.requireNonNull(ownedValue);
    }

    public char[] chars() {
        if (value == null) {
            throw new IllegalStateException("Secret lease closed");
        }
        return value;
    }

    @Override
    public void close() {
        if (value != null) {
            Arrays.fill(value, '\0');
            value = null;
        }
    }
}
```

This pattern establishes an **ownership contract**: `ManagedSecretSource.open(...)` must allocate a fresh `char[]` per lease, never returning a cached array directly where one caller closing it would wipe it for other consumers. Alternatively, an implementation may return defensive copies while ensuring **every managed copy** is wiped.

### 11.1. Limitations of `char[]`

- `KeyStore`/JCA/providers may copy passwords internally; wiping the caller's array **does not guarantee** all internal copies are wiped.
- Some Spring/WSS4J setters accept only `String`, leaving a `String` secret on the heap until GC.
- A privileged JVM heap dump can still expose loaded key material.
- JIT/GC/OS memory paging may retain copies outside direct application control.

Thus `char[]` is a **exposure-reduction measure**, not proof that "the password vanished completely from memory".

## 12. Safely Loading PKCS#12 via `KeyStore.load`

Example helper taking a file path from **trusted configuration**, never chosen by SOAP callers:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;

public final class SecureKeyStores {

    private SecureKeyStores() {}

    public static KeyStore loadPkcs12(
            Path trustedPath,
            char[] storePassword)
            throws GeneralSecurityException, IOException {

        KeyStore store = KeyStore.getInstance("PKCS12");

        try (InputStream input =
                Files.newInputStream(trustedPath)) {
            store.load(input, storePassword);
        }

        return store;
    }
}
```

This class **never stores the password in a field**, never logs it, and closes the `InputStream` after loading. Still protect the file, path, mount, and keystore version; file paths can reveal infrastructure details and must never be returned directly in SOAP Faults.

### 12.1. An Important Detail About Store Passwords

In PKCS#12/JKS, `load(...)` uses the password per format/provider to verify integrity or decrypt protected data. Never assume `null`, an empty array, and a populated password array behave identically. Some stores/providers support special modes, yet production should enforce an **explicit password/integrity policy** tested on the exact target JDK/provider.

### 12.2. Do Not Rely on `KeyStore.getDefaultType()` When the Contract Says PKCS12

`KeyStore.getDefaultType()` can vary by JDK and security properties. If the provisioned artifact is PKCS#12, explicitly specify `KeyStore.getInstance("PKCS12")`; if JKS, specify `"JKS"`. Format changes require reviewing/testing entries and chains rather than guessing from file extensions.

## 13. Reading Secrets in Scope Without Holding Global `char[]`

Combining `ManagedSecretSource` and `SecureKeyStores`:

```java
public final class IdentityStoreLoader {
    private final ManagedSecretSource secrets;

    public IdentityStoreLoader(ManagedSecretSource secrets) {
        this.secrets = secrets;
    }

    public KeyStore load(
            Path trustedPath,
            String trustedPasswordRef) throws Exception {

        try (SecretLease password =
                secrets.open(trustedPasswordRef)) {

            return SecureKeyStores.loadPkcs12(
                    trustedPath, password.chars());
        }
    }
}
```

`trustedPasswordRef` must come from a **preconfigured allowlist**. If it is built by interpolating a `tenantId` from a SOAP request, an unauthenticated caller could probe unintended secrets.

### 13.1. Load Secrets Per Request or at Initialization?

For mTLS keystores, loading files and building `SSLContext` **per SOAP request** is expensive and invites races or DoS. Typically you build an **immutable client credential profile** at startup or rotation. The secret is needed only during load/init; the HTTP client and key manager hold the runtime material needed to serve requests.

For `UsernameToken` secrets, inbound WSS4J callbacks may need per-caller lookups. In that case, define explicit policies for caching, concurrency, expiration, and auditing. Never force every secret type into one lookup pattern.

## 14. Store Password vs Key-Entry Password: Two Distinct Steps

mTLS identity example:

```java
KeyStore identity = SecureKeyStores.loadPkcs12(
        identityPath, storePassword);

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());

kmf.init(identity, keyEntryPassword);
```

`KeyStore.load(...)` opens and verifies the store. `KeyManagerFactory.init(...)` supplies the password to access the private-key entries needed by the manager. The two passwords **can differ conceptually and in specific stores/providers**.

### 14.1. Why Do Many Examples Use the Same Password?

Some PKCS#12 toolchains or keystore import workflows set the same password for both the store and private-key entries; some providers have constraints around per-entry passwords. That **does not merge the two concepts into one**.

Verify:

- Which store password and key password the `.p12` creation tool used.
- Whether your JDK/provider supports distinct passwords.
- Whether `KeyManagerFactory` can unlock the private key at the target alias.
- Whether multiple key entries use different passwords.

If one keystore holds entries with different passwords, `KeyManagerFactory.init(store, onePassword)` may fail. You may need separate stores, `KeyStore.Builder`/provider-specific mechanisms, or a reviewed custom key manager—never blindly share one password across every key.

### 14.2. An Alias Is a Lookup Label, Not Access Authorization

`alias="client-mtls-v2"` only selects an entry. If the keystore is swapped or another key shares that alias, the application can pick the wrong key. Verify the expected certificate identity/fingerprint and entry type at initialization rather than trusting alias names blindly.

## 15. Building `SSLContext` for an mTLS Spring-WS Client

Standard JDK example:

```java
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerTlsContextFactory {

    private final ManagedSecretSource secretSource;

    public PartnerTlsContextFactory(
            ManagedSecretSource secretSource) {
        this.secretSource = secretSource;
    }

    public SSLContext create(
            Path trustedIdentityP12,
            Path trustedTruststoreP12,
            String identityStoreSecretRef,
            String privateKeySecretRef,
            String trustStoreSecretRef) throws Exception {

        try (SecretLease storePassword =
                    secretSource.open(identityStoreSecretRef);
             SecretLease keyPassword =
                    secretSource.open(privateKeySecretRef);
             SecretLease trustPassword =
                    secretSource.open(trustStoreSecretRef)) {

            KeyStore clientIdentity = SecureKeyStores.loadPkcs12(
                    trustedIdentityP12, storePassword.chars());

            KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
            kmf.init(clientIdentity, keyPassword.chars());

            KeyStore truststore = SecureKeyStores.loadPkcs12(
                    trustedTruststoreP12, trustPassword.chars());

            TrustManagerFactory tmf =
                    TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());
            tmf.init(truststore);

            SSLContext context = SSLContext.getInstance("TLS");
            context.init(
                    kmf.getKeyManagers(),
                    tmf.getTrustManagers(),
                    new SecureRandom());

            return context;
        }
    }
}
```

This factory is responsible only for **initializing the TLS context**. It does not configure:

- Hostname verification across all HTTP/SSL socket use cases.
- Proxy or HTTP Basic authentication.
- Timeouts, connection pooling, or redirect policies.
- SOAP XML Signature and WS-Security.
- Shipment-level authorization.

### 15.1. Hostname Verification Does Not Live in `KeyStore.load`

`TrustManagerFactory` verifies certificate chains against trust anchors/PKIX policy. **Hostname/SAN verification** checks the HTTPS endpoint identity in the TLS client. A valid `SSLContext` alone does not prove a raw `SSLSocket` or custom HTTP client has hostname verification enabled.

When using Java `HttpClient` over HTTPS, keep default HTTPS hostname verification enabled and test against a certificate with a mismatched SAN. **Never disable hostname validation** to "fix" a certificate error.

### 15.2. Never Replace the TrustManager with "Trust All"

The following is an anti-pattern:

```text
X509TrustManager.checkServerTrusted(...) -> no-op
HostnameVerifier -> always true
```

It allows a man-in-the-middle to impersonate the SOAP partner, capture HTTP Basic credentials or SOAP payloads, and tamper with responses. Fix the CA chain, SAN, truststore, and certificate issuance instead.

## 16. Wiring `SSLContext` into `WebServiceTemplate`

Spring-WS `WebServiceTemplate` sends SOAP messages through a `WebServiceMessageSender`. Example with Spring-WS 4.x and JDK `HttpClient`:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import javax.net.ssl.SSLContext;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.JdkHttpClientMessageSender;

public final class ShipmentSoapTransport {

    public static WebServiceTemplate create(
            SSLContext trustedContext,
            String trustedEndpointUri) {

        HttpClient client = HttpClient.newBuilder()
            .sslContext(trustedContext)
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkHttpClientMessageSender sender =
                new JdkHttpClientMessageSender(client);
        sender.setRequestTimeout(Duration.ofSeconds(20));

        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri(trustedEndpointUri);
        template.setMessageSender(sender);

        return template;
    }
}
```

This is an **HTTP/TLS sender skeleton**, omitting JAXB marshaller/unmarshaller, `SOAPAction`, `Wss4jSecurityInterceptor`, Fault resolvers, and the application gateway. `trustedEndpointUri` must come from an allowlisted application configuration—**never** accept arbitrary URLs from requests—to prevent SSRF and credential leakage.

### 16.1. Why Build Client Profiles at Startup/Rotation?

An immutable profile can encapsulate:

```text
PartnerSoapClientProfile
  - approved endpoint URI
  - SSLContext (client identity + trust anchors)
  - HTTP sender (proxy/auth/timeouts/pooling)
  - SOAP version + JAXB marshaller
  - WS-Security signing/decryption policy
  - operation/certificate version metadata
```

During rotation, build the new profile, verify readiness, **swap it atomically**, and let in-flight requests on the old profile drain before retiring it. Avoid mutating keystore passwords or signing aliases on a live singleton handling concurrent requests.

## 17. Client and Server Truststores: Opposite Directions, Same Principles

**Outbound SOAP client:**

- Truststore lets the client verify the partner's server certificate.
- When mTLS is enabled, the identity keystore provides the client private key and certificate chain.
- Verify hostname SANs per HTTPS stack and route/proxy policy.

**Inbound Spring-WS server:**

- The TLS termination layer/container/gateway typically manages the server certificate and private key.
- If client mTLS is required, the TLS layer uses trust configuration to verify client certificates.
- The SOAP application must receive verified identity over a **trusted channel** after TLS termination and enforce authorization.

Never blindly trust an HTTP header such as `X-Client-Cert` sent by an Internet caller. If a gateway forwards identity, enforce a strict trust boundary (internal-only proxy access, gateway strips/overwrites headers, and gateway–backend authentication).

### 17.1. Overly Broad Truststores Are Also Dangerous

"Dumping every CA into the truststore to stop handshake errors" widens the trust surface unnecessarily. Select trust anchors per policy, verify certificate constraints, and avoid leaf pinning without a rotation plan. For partners with private CAs, test new intermediates, expired certs, hostname mismatches, and trust-root rollovers.

## 18. Keystore Passwords in WS-Security Differ from TLS

When a SOAP client **signs XML** with WSS4J, the engine typically needs:

- A `Crypto` pointing to the key/cert store or provider.
- The provisioned **signing alias**.
- A password to unlock the private-key entry when required by the provider.
- Signature algorithms and **the exact SOAP elements to sign**.
- Signing over the right nodes to prevent XML Signature Wrapping.

When a SOAP server **verifies signatures**, it needs a trust/validation `Crypto` to validate the signer certificate and signature references—**it does not need a private key password** merely to verify.

When a SOAP server **decrypts**, it needs the decryption private key and potentially its entry password.

### 18.1. Separating Secret References

| WS-Security Operation | Material | Separate SecretRef? |
| --- | --- | --- |
| Securement signature | Signing private key + entry password | Recommended |
| Validation signature | Trust/certificate policy | Protect truststore integrity; not always a key password |
| Validation decryption | Decryption private key + entry password | Recommended |
| `UsernameToken` | Shared secret / password-equivalent | Yes, separate from signing password |
| Symmetric encryption | Secret key | Yes, per key version/purpose |
| KeyStore encrypted properties | Master decryption password | Yes, separate from key-entry password |

Never share a single `SOAP_PASSWORD` across every purpose just to have fewer config variables.

## 19. WSS4J Crypto: Where Do the Keys Live?

Apache WSS4J defines `org.apache.wss4j.common.crypto.Crypto` for locating keys, certificates, and provider-specific trust operations. In Spring-WS, `Wss4jSecurityInterceptor` provides setters such as:

- `setSecurementSignatureCrypto(...)`.
- `setValidationSignatureCrypto(...)`.
- `setValidationDecryptionCrypto(...)`.
- `setSecurementSignatureUser(...)`.
- Corresponding security action and algorithm options.

Some Spring-WS examples use `CryptoFactoryBean` with a keystore resource and password. **Never copy literal passwords from examples into production config.** Check against your real Spring-WS/WSS4J versions: property names, constructors, and key-material handling vary across major versions and providers.

### 19.1. Do Not Equate Java `SSLContext` with WSS4J `Crypto`

`SSLContext` establishes and protects the TLS session. `Crypto` supplies material for **XML Signature/Encryption**. Both may read the same PKCS#12 file under policy, yet:

- They use certificates/keys for different purposes.
- They have different algorithms and coverage rules.
- They have different lifecycles, alias selection, and validation rules.
- SOAP signatures must verify that the **actual SOAP Body consumed** was signed.

Wiring `SSLContext` alone does not add `wsse:Security` to the SOAP Header.

## 20. `CallbackHandler` for Private-Key Entry Passwords

WSS4J uses `WSPasswordCallback` with `identifier` and `usage` to request the right secret. For `SIGNATURE` and `DECRYPT`, `identifier` is typically the **key alias** chosen by security config, and the callback returns the password unlocking that entry.

A purpose-restricted abstraction:

```java
import java.io.IOException;

public interface KeyEntryPasswordSource {
    SecretLease openForSigningAlias(String alias)
            throws IOException;

    SecretLease openForDecryptionAlias(String alias)
            throws IOException;
}
```

The source must enforce a trusted mapping:

```text
signer-v3 -> secretref://prod/shipment/ws-sign/key-signer-v3
decrypt-v2 -> secretref://prod/shipment/ws-decrypt/key-decrypt-v2
```

Never concatenate a key alias from the SOAP Body or an unauthenticated `wsse:Username` to look up arbitrary secret paths.

### 20.1. Illustrative Java `CallbackHandler`

```java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;

import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class ManagedKeyPasswordCallback
        implements CallbackHandler {

    private final KeyEntryPasswordSource source;

    public ManagedKeyPasswordCallback(
            KeyEntryPasswordSource source) {
        this.source = source;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {

        for (Callback item : callbacks) {
            if (!(item instanceof WSPasswordCallback callback)) {
                throw new UnsupportedCallbackException(
                        item, "Unsupported WS callback");
            }

            try (SecretLease lease =
                    openAllowedPassword(callback)) {
                if (lease == null || lease.chars().length == 0) {
                    throw new IOException(
                            "Key material unavailable");
                }

                // WSS4J requires String here; never log it.
                callback.setPassword(new String(lease.chars()));
            } catch (IOException problem) {
                // Never expose vault path/endpoint or secret details.
                throw new IOException(
                        "Key material unavailable");
            }
        }
    }

    private SecretLease openAllowedPassword(
            WSPasswordCallback callback)
            throws IOException, UnsupportedCallbackException {

        return switch (callback.getUsage()) {
            case WSPasswordCallback.SIGNATURE ->
                source.openForSigningAlias(
                    callback.getIdentifier());
            case WSPasswordCallback.DECRYPT ->
                source.openForDecryptionAlias(
                    callback.getIdentifier());
            default ->
                throw new UnsupportedCallbackException(
                    callback, "Unsupported key purpose");
        };
    }
}
```

`KeyEntryPasswordSource` must enforce an **alias allowlist**, not merely look up paths formed from `getIdentifier()`. `SecretLease.close()` zeroes the `char[]`; however, `new String(...)` still creates an immutable copy in the JVM because the callback API requires `String`. You cannot claim every byte was zeroized.

### 20.2. Why Not Write One Handler Returning the Same Password for Every Usage?

`WSPasswordCallback.USERNAME_TOKEN` requests the `UsernameToken` shared secret; `SIGNATURE`/`DECRYPT` use key-entry passwords; usages like `SECRET_KEY` may require `setKey(byte[])`. A handler returning the same `String` for every usage violates policy, widens blast radius, and can feed the wrong secret to the engine.

### 20.3. Which Callback Runs Inbound vs Outbound?

Do not assume every operation uses the same setter:

- Spring-WS `setValidationCallbackHandler(...)` supplies callbacks during configured **validation/decryption flows**.
- Some outbound securement flows use `setSecurementPassword(...)` or WSS4J-specific callback integration.
- `SIGNATURE` usage in callbacks corresponds to unlocking a signing key; `DECRYPT` corresponds to decryption.
- **Do not invent a `setSecurementCallbackHandler(...)` method** if your Spring-WS version does not publish that API.

Test the actual SOAP message-security chain to verify the callback fires at the right stage. When outbound passwords are held in a singleton interceptor, favor **rebuilding profiles on rotation** rather than unsynchronized hot-mutation.

## 21. Keystore Password vs Secret Manager Token

The application may use a workload identity to call Vault:

```mermaid
flowchart TD
    A[Pod / VM workload identity] --> B[Managed secret store]
    B --> C[Keystore store password]
    B --> D[Private-key entry password]
    C --> E[KeyStore.load]
    D --> F[KeyManagerFactory / WSS4J]
    G[Protected PKCS12 artifact] --> E
    E --> F
```

The workload identity is **not** the store password. It is a credential authorizing the service to request allowed values from the secret manager. If a single credential can read every secret across production, compromising one service compromises all of them.

### 21.1. Least Privilege

- Grant `read` only to the exact refs required.
- Disallow `list` across tenants unless necessary.
- Separate production, staging, and dev identities.
- Audit by `secretRef`/version without logging secret values.
- Restrict application network egress to the secret manager.
- Maintain revocation policies for workload tokens upon compromise.
- Enable response encryption/attestation from the secret source if required by threat model.

**Never expose Vault URLs or client tokens in public SOAP Faults** when lookups fail.

## 22. Secrets in Environment Variables: Pros and Limitations

Environment variables are easy to wire yet carry risks:

- Exposed via privileged process inspection, diagnostic dumps, or debug tooling.
- Easily printed in CI environment dumps or startup logs.
- Stored as `String` in runtime memory; hard to wipe.
- Variables set at process start **do not auto-refresh** when the secret manager rotates values.
- Orchestration/monitoring dashboards may expose env metadata to authorized viewers.

Therefore, environment variables **do not make a password safe on their own**. Prefer workload identity, mounted secrets, or secret SDKs per security policy, lock down access, and ensure log redaction.

### 22.1. Secret File Mounts

For mounted secrets:

- Mount with minimal read permissions at a path outside Git.
- Keep private-key material out of container build images whenever possible.
- Avoid syncing secrets into build artifact directories or shared volumes.
- Ensure the application never prints file contents on error.
- Plan how updates are picked up; swapping a mounted file does not auto-reload already loaded `SSLContext`/JCA objects.
- Verify cleanup/revocation after pod termination and check backup policies.

### 22.2. What Are Kubernetes Secrets?

Kubernetes `Secret` objects store values submitted through the cluster API; the `data` field uses **base64 encoding**, which is **not encryption protecting data from anyone who can read the YAML**. Enforce RBAC, encryption at rest/KMS per cluster configuration, secret encryption/CSI/external stores where appropriate, and restrict API/etcd access.

Never commit a Kubernetes Secret manifest containing base64-encoded production values assuming it is encrypted.

## 23. Avoid Passing Passwords via Command-Line Arguments

An operational anti-pattern:

```text
java -Dkeystore.password=real-secret -jar shipment.jar
```

Command-line args and JVM system properties can appear in process listings, diagnostic tools, crash reports, or launcher logs depending on OS and privileges.

When running `keytool`/`openssl` manually, use interactive prompts or environment-supported secure input mechanisms rather than pasting plaintext passwords into shell history. Never include private keys or passwords inside commands shared in chats or tickets.

### 23.1. Renaming a Variable Does Not Remove a Secret

Renaming `KEYSTORE_PASSWORD` to `SECRET_ENCRYPTED_VALUE` while leaving the decryption key in source code solves nothing. Security reviews trace **the secret's data flow**, not property names.

## 24. Workflow for Creating and Storing PKCS#12 in Test Environments

A safe learning workflow:

1. Generate a **test keypair/certificate** using approved PKI tooling.
2. Export a PKCS#12 identity bundle containing the private key and right certificate chain.
3. Assign an alias expressing purpose and version, e.g., `client-mtls-test-v1`.
4. Build a truststore containing only the required test CA.
5. Store the password in a test secret provider **never committed to Git**.
6. Run unit/integration tests and verify aliases and chains.
7. Clean up temporary files, logs, and test secrets after the exercise per policy.

### 24.1. Inspecting Metadata with `keytool`

Example command without passwords:

```sh
keytool -list -v -storetype PKCS12 -keystore client-identity.p12
```

The tool prompts for the store password or reads from an operator-supplied channel. Never put real passwords into sample command lines. Output includes subject, issuer, certificate fingerprints, and aliases; while not private keys, consider infrastructure visibility before sharing.

### 24.2. Never Use Test Keys in Production

Demo keypairs, self-signed certificates, or memorable passwords belong strictly in sandboxes. Production certificates require verified identities, key usages, validity windows, trusted issuers, compliant algorithms, and lifecycle management under PKI policy.

## 25. Rotation: Rotate the Exact Thing That Needs Changing

There are at least four distinct rotation types:

| Change | What Changes? | What May Stay the Same? |
| --- | --- | --- |
| **Store password rotation** | Password protecting the container | Private key/certificate may stay |
| **Key-entry password rotation** | Password protecting an entry | Public certificate may stay |
| **Private key/certificate rotation** | Key pair/certificate/alias/chain | Other configs may stay unchanged |
| **Trust anchor rotation** | CA/intermediate certificates or trust policy | Client signing key may stay |

Never treat "changing the keystore password" as rotating the certificate or private key. If a private key is compromised, changing the store password alone is **insufficient**: revoke and replace the key/certificate per PKI incident response policy.

### 25.1. Certificate Rollover May Require Both Sides

When a client mTLS certificate changes:

1. Partner must trust the new certificate/issuer per policy.
2. Client must hold the new private key and chain.
3. Alias selection must pick the new identity.
4. Deployment must transition without dropping in-flight requests.
5. Monitor handshake failures, wrong issuer/SAN, and revoked/expired certificates.
6. Revoke the old certificate after the agreed transition period.

If the SOAP Body signing certificate changes, the partner must also update **WS-Security trust configuration**, not just the TLS truststore.

## 26. Blue/Green Credential Profiles and Atomic Cutover

One deployment pattern:

```mermaid
flowchart TD
    A[Profile v1 active] --> B[Fetch v2 secret/key/cert]
    B --> C[Build KeyStore, TLS, WSS4J profile v2]
    C --> D[Verify alias, certificate, handshake, signature]
    D --> E{Profile v2 passes checks?}
    E -->|No| F[Keep v1, alert, do not publish v2]
    E -->|Yes| G[Atomically swap routing/client profile]
    G --> H[Drain in-flight v1 requests]
    H --> I[Close/retire profile v1]
    I --> J[Audit and purge caches]
```

In multi-instance services, rollouts and cutovers require coordination, readiness probes, and compatibility windows between both parties.

### 26.1. Why Not Mutate Passwords Directly on a Singleton?

If two threads sign SOAP messages concurrently while one thread swaps `securementPassword` or the alias mid-flight, a request can pair **certificate v2 with password/alias v1**, causing errors or misattributed identity. Immutable profiles + atomic swaps prevent this race.

### 26.2. `SSLContext` Usually Does Not Auto-Reload Files

Replacing `client-identity.p12` on disk does not reload an already initialized `SSLContext`/`KeyManager`. You need to **rebuild** or use a tested reload mechanism, while also managing existing pooled TLS connections holding the old identity.

## 27. Truststore Rotation and Checking Certificate Validity

Truststore renewal requires policy:

- Install new CAs/trust anchors via an approved workflow.
- Keep old anchors during the permitted overlap window.
- Verify certificate chain validation as partners cut over certificates.
- Check hostname/SAN matching and expected identity.
- Remove old anchors once confirmed unused.
- Audit every CA addition, since adding a root CA expands trust scope.

### 27.1. Monitoring Certificate Expiration

Certificates carry `notBefore` and `notAfter`, yet reading expiry dates alone is **not enough**. Track:

- Expected hostname/SAN and key usage/extended key usage.
- Chain completeness.
- Algorithms and key sizes per policy.
- Certificate revocation if required by the environment.
- Active certificates on **actual** load balancers/gateways, not just files in a repository.
- Rotation lead time sufficient for partner approvals.

Alert ahead of expiration with enough lead time; never wait for a production handshake outage to notice.

## 28. Secret Caching: Performance Must Not Defeat Revocation

Fetching secrets over the network on every SOAP request adds latency and risks DoS. Conversely, caching too long keeps revoked credentials active.

A **managed secret cache** should have:

- Keys scoped by trusted `secretRef` + version/purpose.
- Bounded TTL and cache size limits.
- Invalidation hooks upon rotation or revocation.
- Fresh array copies returned to consumers.
- Thread-safe refresh preventing thundering herds against Vault.
- No raw secrets written to disk dumps or JSON.
- Metadata-only hit/miss/refresh auditing without secret values.
- Fail-closed behavior when a cached secret expires and cannot refresh per policy.

For TLS/WS-Security material loaded into active client profiles, **crypto object caches** also exist alongside secret caches. Invalidating a secret cache entry does not automatically tear down live `SSLContext` or WSS4J `Crypto` instances.

### 28.1. What Does Fail Closed Mean?

When a secret is unavailable:

- Never fall back to a default password.
- Never drop mTLS or disable signature validation.
- Never substitute an empty keystore or trust-all `TrustManager`.
- Never silently call an insecure fallback SOAP endpoint.
- Never return a successful business response masking an authentication failure.

Fail safely and refuse operations that policy requires to be protected.

## 29. Multi-Partner, Multi-Tenant Risks and Key Mix-Ups

An integration app may call Partner A and Partner B, each with its own endpoint, client cert, trust anchors, and signing key.

Anti-pattern:

```java
// ANTI-PATTERN: shared mutable profile across multiple partners.
sharedTemplate.setDefaultUri(partnerEndpointFromRequest);
sharedSecurity.setSecurementSignatureUser(aliasFromRequest);
```

Two concurrent requests can cause the client to send **A's credentials to B's endpoint**. That is far worse than a transient timeout.

### 29.1. Isolate Profiles by Trusted Destination

```text
Partner A
  endpoint allowlist A
  mTLS identity A
  WS-Security signing alias A
  trust policy A
  secret references A

Partner B
  endpoint allowlist B
  mTLS identity B
  WS-Security signing alias B
  trust policy B
  secret references B
```

Partner identity must come from **configuration/validated routing**, never raw XML Body fields supplied by callers. If a partner shares one key across multiple tenants, enforce explicit tenant authorization—never equate sharing a certificate with access to every tenant.

## 30. Validating Keystores After Loading

Loading without exceptions does not prove the expected identity is present. Validate entry types and certificate metadata against the profile:

```java
import java.security.KeyStore;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;

public final class KeyStoreChecks {

    public static X509Certificate requireIdentity(
            KeyStore store, String trustedAlias)
            throws Exception {

        if (!store.isKeyEntry(trustedAlias)) {
            throw new IllegalStateException(
                "Expected key entry is unavailable");
        }

        Certificate certificate =
                store.getCertificate(trustedAlias);

        if (!(certificate instanceof X509Certificate x509)) {
            throw new IllegalStateException(
                "Expected X.509 identity not found");
        }

        x509.checkValidity();
        return x509;
    }
}
```

This is a **minimal check**, not complete. Production may also require:

- Key usage/EKU matching mTLS or XML signing profiles.
- Subject/SAN matching the provisioned identity.
- Expected issuer/chain/public-key fingerprint per policy.
- Algorithm and key length checks.
- Certificate path/trust validation.
- Certificate status/revocation when required.
- Ensuring the key manager picks the right alias when multiple entries exist.

`checkValidity()` checks dates only; **it does not prove the certificate is trusted or belongs to the right partner**. Never log full certificates/keys on failure; log only safe fingerprint/alias metadata per runbook.

## 31. What Errors Should Be Returned on Wrong Passwords?

When `KeyStore.load` or `KeyManagerFactory.init` fails:

- `IOException` or `GeneralSecurityException` may contain provider-internal details.
- Never place those raw messages directly into SOAP Faults or HTTP responses.
- Never disguise them as business errors like `SHIPMENT_NOT_FOUND`.
- If this occurs at startup/cutover, mark the application **not ready** and retain the valid prior profile if permitted.
- If it occurs at runtime with no valid security profile, **never process** requests under degraded protection.

### 31.1. Classifying Operational Errors

| Error | Classification | Response |
| --- | --- | --- |
| Missing password ref | Configuration/secret management | Fail closed, alert |
| Secret manager 403 | Workload authorization | Check service identity; never leak `secretRef` to client |
| Wrong PKCS#12 password | Key material/config | Refuse to build TLS/WSS4J profile |
| Wrong alias | Configuration | Reject profile; never fall back to another key |
| Expired certificate | PKI lifecycle | Reject/rotate per policy |
| Partner certificate untrusted | TLS or XML Signature trust | Keep verification enforced; fix trust path |
| Private key/certificate mismatch | Key material integrity | Reject profile |
| HTTP 401/407 | Origin/proxy authentication | Check separate HTTP credential provider |
| Invalid WS-Security signature | SOAP security | Reject before use-case execution |
| Timeout after SOAP command sent | Transport/unknown outcome | Query status / enforce idempotency |

**A keystore failure can occur before any SOAP Envelope exists**: for instance, when the TLS handshake fails to initialize. Never promise every certificate error produces a typed SOAP Fault.

## 32. Observability and Auditing Without Leaking Secrets

A safe structured event log looks like:

```text
partner=shipment-provider
component=tls-client-profile
profileVersion=v3
certificateAlias=client-mtls-v3
event=KEYSTORE_INITIALIZATION_FAILED
correlationId=CFG-1042
result=REJECTED
```

Never log:

- `storePassword`, `keyEntryPassword`, or `SecretLease.chars()`.
- Full `System.getenv()` or property dumps during debugging.
- Raw WS-Security `UsernameToken` or sensitive signed SOAP payloads.
- PEM private keys, PKCS#12 bytes, or Vault tokens.
- Provider exceptions embedding URLs/credentials or secret values.
- `KeyStore` object dumps or stack traces in public errors.

### 32.1. Example Metrics

```text
soap_tls_handshake_failures_total{partner="shipment",cause="trust"}
soap_keystore_profile_load_total{partner="shipment",result="failure"}
soap_certificate_days_until_expiry{partner="shipment",role="client-mtls"}
soap_ws_signature_failures_total{partner="shipment"}
soap_secret_lookup_errors_total{source="managed",reason="timeout"}
```

These names are **design examples**, not built-in Spring-WS metrics. Avoid high-cardinality labels like request IDs, tokens, raw usernames, or detailed `secretRef`s.

### 32.2. Heap Dumps and Debugging Tooling

If a production incident requires a heap dump, treat the heap dump as a **highly sensitive artifact** because JCA/WSS4J may retain key material and password `String`s. Enforce restricted access, encryption, short retention, and explicit deletion—never attach heap dumps to public tickets.

## 33. Unit Tests: Password Sources, Leases, and Keystores

### 33.1. `SecretLease` Zeroizing `char[]`

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SecretLeaseTest {

    @Test
    void wipesOwnedBufferAfterClose() {
        char[] chars = "TEST-ONLY".toCharArray();

        SecretLease lease = new SecretLease(chars);
        assertEquals("TEST-ONLY", new String(lease.chars()));

        lease.close();

        for (char c : chars) {
            assertEquals('\0', c);
        }

        assertThrows(
            IllegalStateException.class, lease::chars);
    }
}
```

This tests **array ownership and zeroization**, not proof that the JVM cleared every copy on the heap. `"TEST-ONLY"` is a non-sensitive fixture.

### 33.2. Fake Managed Provider

```java
ManagedSecretSource fake = logicalRef -> {
    if (!"test/tls/store".equals(logicalRef)) {
        throw new SecretMaterialUnavailableException(
                "Unavailable test credential");
    }
    return new SecretLease("TEST-STORE-PW".toCharArray());
};
```

`SecretMaterialUnavailableException` is an application-defined exception. Tests must prove:

- Approved refs resolve properly.
- Unapproved refs are rejected.
- Secret values are never logged.
- Provider errors never trigger a default password.
- Every lease closes even if `KeyStore.load` throws an exception.

### 33.3. Using Dedicated PKCS#12 Test Artifacts

With a **test-only** keystore fixture:

1. Load with the right password and verify the alias.
2. Load with a wrong store password and expect failure.
3. Initialize `KeyManagerFactory` with valid and invalid key passwords.
4. Check certificate validity and expected identity.
5. Never open test stores with production passwords.
6. Delete temporary files and test secrets after runs per policy.

Tests can construct in-memory keystores; however, providers differ in PKCS#12 and key-entry support, so integration tests with **real files/artifacts** remain necessary.

## 34. Integration Tests: TLS, mTLS, and SOAP Signatures

### 34.1. mTLS Test Matrix

| Scenario | Observed Outcome |
| --- | --- |
| Valid client certificate and right chain | TLS handshake succeeds |
| Client lacks certificate when server requires mTLS | Handshake/security rejection |
| Client certificate expired | Rejected per trust policy |
| Server certificate hostname/SAN mismatch | HTTPS client rejects |
| Server certificate outside trusted CAs | Rejected without trust-all workarounds |
| Wrong identity keystore password | Client profile fails to initialize |
| Wrong key-entry password | Key manager fails to unlock key |
| Provisioned alias missing | Profile rejected prior to traffic |
| New certificate during overlap window | Succeeds after trust/profile update |
| Tampered truststore | Artifact integrity/security check catches it |

### 34.2. SOAP WS-Security Test Matrix

- SOAP Body carries a valid signature from the provisioned signing alias.
- Signature modified by even one byte is rejected.
- Truststore/validation crypto rejects untrusted partner certificates.
- Valid signature omitting a required SOAP Body part is rejected per policy.
- `SIGNATURE`/`DECRYPT` callbacks reject non-allowlisted aliases.
- Rotating private keys/passwords between requests causes no credential cross-talk.
- Passing HTTP/mTLS yet failing SOAP signature is still rejected.
- Valid SOAP signature from a caller unauthorized for the shipment is still rejected at application authorization.

### 34.3. `MockWebServiceServer` Is Not Enough

Spring-WS mock clients can test SOAP XML and callbacks, yet **do not verify** TLS handshakes, keystore loading, proxies, certificate validation, or network mTLS. Test against a **TLS test server fixture** with test certificates and a real SOAP endpoint/interceptor. For partner Java/.NET/ESB clients, verify interoperability across key identifiers, signature algorithms, canonicalization, and trust policies.

### 34.4. Test Unknown Outcomes on Connection Drops

A SOAP command may commit on the server before the client sees a TLS reset/timeout. Never blindly retry with a new `requestId` simply because the exception looks technical. Test idempotency, status queries, and transaction behavior alongside certificate rotation, since rotations can drop connections unpredictably.

## 35. Secrets in CI/CD and Deployment

Recommended pipeline:

1. **Source**: zero passwords or private key artifacts.
2. **Static scan**: scan for secret patterns, credentials in Git history, and dependencies.
3. **Build**: never bake production keystores or private keys into images.
4. **Deploy**: workload identity/mounts from secret stores with per-environment policies.
5. **Startup**: load profiles, verify aliases/certificates, and fail readiness if missing.
6. **Rotation**: pull new versions, build new profiles, verify handshakes/signatures.
7. **Observability**: track expirations, trust failures, and secret lookup errors.
8. **Incident**: revoke/rotate upon exposure and purge leaked copies from logs/artifacts per policy.

### 35.1. If a Password Was Committed Previously

Deleting the literal in the latest commit is **not enough**. Treat the secret as exposed:

- Revoke/rotate passwords or keys/certificates depending on what leaked.
- Assess partner, account, and tenant impact.
- Audit logs, CI artifacts, backups, and repo mirrors.
- Run the security incident response process.
- Only rewrite Git history if organizational policy approves—and still assume someone may have cloned the earlier commit.

### 35.2. Builds Should Not Depend on Production Secrets

Unit and contract tests should use test-only keys, fake secret providers, or isolated test vaults. If integration tests need real sandbox PKI, grant the CI runner minimal permissions and never persist secrets as build artifacts. Never require every developer to hold production secrets just to run a Gradle/Maven build.

## 36. Common Anti-Patterns

### 36.1. Putting Store Passwords in Committed `application.yml`

**Fix:** store logical secret references in config; supply secret values at runtime via workload identity.

### 36.2. Baking Private Keys and Passwords into the Same Container Image

**Fix:** inject/mount via governed mechanisms, tighten file permissions, and keep secrets out of images.

### 36.3. Confusing Store Passwords with Private-Key Entry Passwords

**Fix:** separate `KeyStore.load` from `KeyManagerFactory.init`/`KeyStore.getKey`; check provider semantics and test both.

### 36.4. Sharing One Secret Across TLS, WSS4J, HTTP Basic, and Proxies

**Fix:** separate secrets by **purpose, environment, partner, lifecycle, and access boundary**.

### 36.5. Enabling Trust-All Whenever Truststores Fail

**Fix:** fix the CA chain, SAN, trust anchor, or certificate renewal; never disable server verification.

### 36.6. Reading Secret Manager Paths from Unverified SOAP Headers

**Fix:** map aliases/users/partners via trusted configuration and enforce an identifier allowlist.

### 36.7. Dumping `KeyStore.load` Exceptions Verbatim into SOAP Faults

**Fix:** return a generic public error, keep controlled internal diagnostics, and never leak file paths, passwords, or secret endpoints.

### 36.8. Assuming a Password-Protected PKCS#12 File Is Enough Protection

**Fix:** apply ACLs, secret management, integrity checks, auditing, and rotation; keep files out of repos and build artifacts.

### 36.9. Replacing a Keystore File and Assuming `SSLContext` Auto-Reloads

**Fix:** rebuild crypto/client profiles or use a verified reload mechanism.

### 36.10. Assuming Clearing `char[]` Erases Every Secret Copy

**Fix:** understand JVM/callback `String` limits, minimize copies and lifetimes, restrict heap dumps, and use HSMs when needed.

### 36.11. Sharing One Mutable `WebServiceTemplate` Across Multiple Partners

**Fix:** use immutable, isolated credential profiles, approved routing, and controlled cutovers.

### 36.12. Testing Only JAXB SOAP Requests Without Testing TLS/WS-Security

**Fix:** add integration tests for certificate trust, key aliases, signatures, SOAP Faults, and authorization.

## 37. Step-by-Step Implementation Workflow

1. **Read WSDL/XSD and security policy**: identify HTTPS, mTLS, `UsernameToken`, and XML Signature/Encryption requirements.
2. **Inventory secret material**: store passwords, key passwords, trust anchors, private keys, HSM PINs, and HTTP/proxy credentials.
3. **Assign purpose and owner**: origin/partner/environment, usage site, expiration, and rotation plan.
4. **Choose key storage**: PKCS12/JKS/PEM/PKCS11/KMS matching your stack and non-exportability requirements.
5. **Provision trusted artifacts/aliases**: compliant certificate chains, SAN/EKU, and algorithms.
6. **Keep secrets out of Git**: store only logical references and non-sensitive config.
7. **Build `ManagedSecretSource`**: workload identity, allowlist, least privilege, timeouts, auditing, and fail-closed behavior.
8. **Load Java `KeyStore`** using scoped `char[]` buffers and wipe them once profiles are built.
9. **Build TLS profile**: `KeyManagerFactory`, `TrustManagerFactory`, `SSLContext`; test hostname and chain validation.
10. **Build WS-Security profile**: `Crypto`, signing/decryption aliases, callbacks, and algorithm/reference policies.
11. **Build `WebServiceTemplate`/HTTP sender** per partner without mutating global credentials.
12. **Write unit tests** for secret lookup, zeroization, wrong passwords, and missing aliases.
13. **Write integration tests** for mTLS handshakes, XML Signature verification, and SOAP responses/Faults.
14. **Audit CI/CD** so secrets, PKCS#12 files, and private keys never enter images, logs, or artifacts.
15. **Set up rotation/expiry monitoring** and runbooks for partner certificate renewals.
16. **Rehearse failures**: vault outages, key leaks, truststore tampering, expired certs, and partial rollouts.
17. **Verify interoperability** with Java/JAXB and partner .NET/ESB sandboxes under the same security policy.

## 38. Hands-On Exercises

### Exercise 1 — Distinguish Password Types

Given an mTLS + WS-Security signed SOAP client with an identity PKCS#12, signing PKCS#12, and truststore, list **store password, key-entry password, truststore password, HTTP password, and `UsernameToken` secret**, specifying which Java/Spring-WS/WSS4J API consumes each.

### Exercise 2 — Implement `ManagedSecretSource`

Build a fake provider accepting only three provisioned logical refs. Use `SecretLease` returning `char[]` and assert post-close zeroization. Pass an arbitrary ref supplied by a request and verify the provider is never invoked.

### Exercise 3 — Read PKCS#12

Create a test PKCS#12 containing alias `client-mtls-test-v1`. Load it via `SecureKeyStores.loadPkcs12`, verify `isKeyEntry`, and check certificate validity. Test wrong store passwords and wrong key-entry passwords without putting passwords into production source.

### Exercise 4 — mTLS Connection

Stand up a local TLS test service requiring client certificates. Wire `SSLContext` into `JdkHttpClientMessageSender` and call a test SOAP operation. Test valid CA/alias, wrong hostname, expired certificate, and mismatched truststore.

### Exercise 5 — Sign SOAP XML

Use WSS4J to sign the SOAP Body with a test signing alias whose key password comes from the managed source callback. Verify the receiver accepts only signatures/certificates matching trust policy; tamper with the Body and confirm rejection.

### Exercise 6 — Concurrent Rotation

Create v1/v2 profiles and simulate 50 concurrent requests while swapping profiles mid-run; confirm each request uses a consistent profile with no mixed certificates, aliases, or passwords.

### Exercise 7 — Vault Outage

Simulate secret-source timeouts and HTTP 403 errors. Verify fail-closed behavior, no fallback to demo passwords, logs containing only categories and correlation IDs, and readiness probes reflecting initialization failure.

### Exercise 8 — CI Security Audit

Inspect a sandbox repository containing dummy test credentials. Set up secret scanning, confirm container images hold no `.p12` files with private keys or plaintext passwords, and verify env/log redaction. Never use production credentials in exercises.

## 39. Pre-Production Review Checklist

- [ ] XSD/WSDL, `SOAPAction`, and security policy explicitly define TLS/mTLS/WS-Security requirements.
- [ ] Store passwords, key-entry passwords, truststore passwords, and HTTP/`UsernameToken` secrets are clearly separated.
- [ ] Zero production passwords or private keys exist in Git, source code, build artifacts, or container images.
- [ ] All secret values come from a managed source via workload identity, access control, and auditing.
- [ ] Only secret refs and aliases live in reviewed config; refs are never derived from unauthenticated SOAP inputs.
- [ ] `KeyStore` types and JDK/providers are explicitly configured; PKCS12/JKS semantics tested.
- [ ] Keystore/truststore paths belong to trusted config with strict file permissions.
- [ ] `KeyStore.load` and `KeyManagerFactory.init` receive the right secret for each role.
- [ ] `SecretLease` or an equivalent mechanism scopes lifetimes and zeroizes caller arrays.
- [ ] Team understands `String`/JCA heap copies cannot be completely erased.
- [ ] TLS `SSLContext` enforces trust chains, hostname validation, and EKU/SAN policies.
- [ ] No trust-all manager or always-true hostname verifier exists.
- [ ] mTLS identity and WS-Security signing identity have explicit purposes and aliases.
- [ ] WSS4J `Crypto`/callbacks use the right key aliases, key-entry passwords, and `SIGNATURE`/`DECRYPT` usages.
- [ ] `CallbackHandler` is not mistaken for certificate trust verification or domain authorization.
- [ ] HTTP Basic/proxy credentials are separated from keystores and WS-Security secrets.
- [ ] Independent rotation plans exist for store passwords, key-entry passwords, key pairs/certificates, and truststores.
- [ ] New profiles are verified prior to cutover; existing connections and concurrency are handled safely.
- [ ] Caches enforce TTL/revocation and never hand shared mutable `char[]` buffers to multiple callers.
- [ ] Multi-partner profiles isolate credential scopes, endpoint routing, and trust policies.
- [ ] Certificate expirations, chains, key usages, and active endpoint identities are monitored.
- [ ] SOAP Faults and logs never expose passwords, private keys, sensitive `secretRef`s, or stack traces.
- [ ] CI/CD packages no production key material; tests use sandbox secrets.
- [ ] Unit tests cover source lookups, wrong passwords, aliases, zeroization, and fail-closed behavior.
- [ ] Integration tests cover TLS/mTLS, SOAP Signature/Encryption, trust, and partner interop.
- [ ] Runbooks exist for secret manager outages, expired certificates, and private key compromises.

## 40. References

- [Oracle Java — KeyStore API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html): `load`, entries, aliases, protected keys, and key store types.
- [Oracle Java — KeyManagerFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): supplying private keys/identities to TLS.
- [Oracle Java — TrustManagerFactory API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): verifying TLS peer chains.
- [Oracle Java — SSLContext API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html): creating TLS contexts from key/trust managers.
- [Oracle Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): TLS/mTLS, keystores, key/trust managers, and certificate verification.
- [Spring Web Services — Reference](https://docs.spring.io/spring-ws/reference/): `WebServiceTemplate`, HTTP senders, and WS-Security integration.
- [Spring-WS — Wss4jSecurityInterceptor API](https://docs.spring.io/spring-ws/docs/4.0.6/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): `Crypto`, signing aliases, and validation configuration.
- [Apache WSS4J — User Guide](https://ws.apache.org/wss4j/user_guide.html): security actions, `Crypto`, callback usages, and signature/decryption.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): inventory, secret sources, rotation, and auditing.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): certificate validation and TLS hardening.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): access control, encoding, and supplying secrets to workloads.
- [OASIS — WS-Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): message security, signature/encryption, and token processing.

Java examples target Java 17+, Spring-WS 4.x, and WSS4J 2.x where applicable. **API references must be verified against your actual Spring Framework, JDK, provider, HSM, and security policy**; code snippets are architectural illustrations, not copy-paste production applications.

## 41. Summary

**Managing keystore passwords is not merely swapping a hard-coded string for an environment variable.** A secure SOAP integration distinguishes private keys, certificates, store passwords, key-entry passwords, truststores, HSM PINs, HTTP credentials, and `UsernameToken` shared secrets—each with its own purpose, access permissions, and lifecycle.

In Java, `KeyStore.load(...)`, `KeyManagerFactory.init(...)`, `TrustManagerFactory.init(...)`, and `SSLContext.init(...)` build TLS/mTLS profiles from provisioned material. In **Spring Web Services**, `WebServiceTemplate` runs an HTTP sender with that TLS profile, while WSS4J uses `Crypto`, key aliases, and callbacks to sign and decrypt SOAP messages. Neither replaces the other.

Keep **secret values out of source code, Git, images, and logs**, load them through an allowlisted least-privilege managed provider, use scoped `char[]` buffers where supported, minimize copies, protect certificate integrity, manage rotations with immutable client/security profiles, and **fail closed** when secrets are unavailable. Only after testing PKCS#12 loading, TLS/mTLS, WS-Security, failure paths, concurrency, and real interoperability is a **SPRING_WEB_SERVICES** integration stable and production-ready.
