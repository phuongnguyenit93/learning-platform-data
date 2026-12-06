# Receiving Certificates, CA Chains, and Private Keys Upon Issuance

## 1. Problem statement and target outcomes

In **Spring Vault**, a Java application accesses HashiCorp Vault through `VaultTemplate` (`VaultOperations` interface), authenticates with a workload identity, and is permitted to call only the endpoints authorized by Vault policies. The **PKI secrets engine** is a major use case of this model: a service requests an X.509 certificate for HTTPS, mTLS, database connections, or microservice-to-microservice authentication. Beyond **requesting** a certificate, the application must know how to receive, inspect, and distribute the three components properly: **leaf certificate**, **CA certificate chain**, and **private key**.

Example: the service `orders.service.internal` has a valid workload identity. Vault PKI has already been configured by the platform team with a CA and the `orders-service` role. The application needs to request a short-lived certificate, install it into the process's TLS identity, and replace it automatically before expiration.

After this lesson, learners will be able to:

- Read a `pki/issue/:role` response and clearly identify which data is public and which must be kept secret.
- Distinguish `certificate`, `issuing_ca`, `ca_chain`, `private_key`, and issuance metadata.
- Receive data with `VaultPkiOperations.issueCertificate(...)` and `CertificateBundle` in Java.
- Convert certificates/keys into a `KeyStore`, select trust anchors, validate certificates, and handle private keys securely.
- Distinguish the **Vault-generated key** flow (`issue`) from the **client-retained private key with CSR** flow (`sign`).

> **Scope:** The CA, issuer, and PKI role are pre-created by administrators. This lesson focuses on **receiving and using the issued result**, not implementing root CA setup, intermediate CA creation, or full PKI infrastructure configuration.

## 2. How does a certificate issuance occur?

```mermaid
sequenceDiagram
    participant App as Java workload
    participant Vault as Vault PKI
    participant TLS as TLS runtime
    App->>Vault: Authenticate (workload identity)
    Vault-->>App: Vault token with matching policy
    App->>Vault: POST /pki/issue/orders-service (CN, SAN, TTL)
    Vault->>Vault: Validate role, generate keypair, sign leaf certificate
    Vault-->>App: certificate + issuing_ca + ca_chain + private_key
    App->>App: Validate cert/key/chain, build KeyStore
    App->>TLS: Load new TLS identity
```

At the `issue` endpoint, Vault generates a public/private keypair for the **leaf** certificate and signs the certificate with the issuer selected by the PKI role. In the response, **the leaf certificate's private key is returned to the client once, and Vault does not store that private key for later retrieval**. If the private key is lost, it cannot be reconstructed from the public certificate or queried by serial number; a new keypair and certificate must be requested.

This differs from the **CA/issuer** private key stored within the PKI management system. The application receives the private key of the newly issued leaf, **never the CA's private key**.

### 2.1. Four data components to understand

| Component | Role | Is it secret? | Where is it used? |
| --- | --- | --- | --- |
| `certificate` | Service's X.509 certificate containing public key, subject/SAN, serial, validity period, and issuer signature | Usually no; public information | Sent to the peer during the TLS handshake along with the appropriate chain |
| `private_key` | Private key paired with the public key in `certificate`, used to prove identity ownership | **Yes, highly sensitive** | Loaded only into the issued workload's identity/KeyStore |
| `issuing_ca` | Certificate of the CA that directly signed the leaf | Normally no | Helps the verifier build the certificate chain |
| `ca_chain` | List of CA certificates for the issuer and upstream CAs known to Vault | Normally no | Used for presenting/building the certification path; does not decide who is trusted |

Accompanying metadata typically includes `serial_number`, `expiration`, `private_key_type`, and Vault response-layer fields such as `lease_id`, `lease_duration`, and `renewable`. Whether values are present and how metadata is represented depends on Vault version, output format, and PKI role configuration.

### 2.2. A public key is not a private key

The leaf certificate contains the public key and identity information signed by the issuer. The private key matching that public key must remain secret. In TLS, a server needs both **the certificate and the private key** to prove its identity; the client verifies the trust chain and hostname using information in the certificate. Receiving only `certificate` without the private key is insufficient to form a TLS server identity.

Conversely, having only the private key and leaf certificate without the necessary intermediate can prevent clients from building a path to a trusted root CA, causing handshake failures.

## 3. Distinguishing leaf, intermediate, root, and trust anchor

A typical CA hierarchy looks like:

```text
             Root CA (pre-trusted trust anchor)
                         |
                         v
                Intermediate CA
                         |
                         v
      orders.service.internal (leaf certificate)
      + private key of workload orders
```

An `issue` call might return:

```text
certificate  = leaf for orders.service.internal
issuing_ca   = Intermediate CA certificate
ca_chain     = [Intermediate CA, Root CA]  (illustrative)
private_key  = private key for orders.service.internal
```

**Do not confuse "returned by Vault" with "trusted."** A TLS client should hold a pre-approved set of root CAs (trust anchors) in advance. The CA chain presented by the server only helps the client build a path to those trust anchors. Never unconditionally add a root CA received in the same response into every client's truststore: doing so expands the trusted CA set based on peer-supplied data.

On Vault versions supporting multiple issuers, a role can select a specific issuer. `issuing_ca` indicates the direct issuer that signed the newly issued certificate; `ca_chain` reflects the chain Vault has configured/knows at issuance time. In practice, the chain can include one or more CAs; some configurations omit the self-signed root from `ca_chain` via `remove_roots_from_chain`. Never assume the last or first element of every chain is always the right trust anchor for all systems.

**Distinguishing Java certificate stores:**

- **Identity Keystore:** holds the workload's private key along with the matching leaf and certificate chain; used by the server's or mTLS client's `KeyManager`.
- **Truststore:** holds CA certificates the organization has chosen to trust; used by `TrustManager` to verify **the peer**. This is an independent trust policy.
- **Certificate chain sent during handshake:** typically leaf first, followed by required intermediates; the self-signed root CA usually does not need to be sent because the verifier must already hold its own trusted root.

An application may need both a keystore (to present its own identity) and a truststore (to trust other services).

## 4. Response structure when calling the Vault PKI Issue API

Suppose the PKI secrets engine is mounted at `pki/` and role `orders-service` allows issuing certificates for `orders.service.internal`. HTTP-level request:

```http
POST /v1/pki/issue/orders-service HTTP/1.1
X-Vault-Token: <workload-token>
Content-Type: application/json

{
  "common_name": "orders.service.internal",
  "alt_names": "orders.service.internal",
  "ttl": "12h",
  "format": "pem",
  "private_key_format": "pkcs8"
}
```

The CN, SAN, TTL, and algorithm values must satisfy the **PKI role policy**. If the role disallows the requested name or duration, Vault rejects the request or caps it per configuration. This illustrative example uses `format=pem` for human-inspectable PEM fields; production applications should select a format compatible with their TLS stack and key management mechanism.

Abbreviated response **showing structure only**:

```json
{
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "certificate": "<PEM leaf certificate>",
    "issuing_ca": "<PEM issuing CA certificate>",
    "ca_chain": [
      "<PEM intermediate CA certificate>",
      "<PEM root CA certificate>"
    ],
    "private_key": "<PEM private key - SECRET>",
    "private_key_type": "rsa",
    "serial_number": "39:dd:2e:90:...",
    "expiration": 1790000000
  }
}
```

These are **not real certificates, keys, or timestamps**. Depending on role configuration, the response may contain `lease_id` and `lease_duration` values different from the illustration. `expiration` is the certificate's Unix epoch expiration timestamp (in seconds); you should also inspect `notBefore`/`notAfter` directly from X.509. `serial_number` is useful for tracking or revocation; do not use the serial as a substitute for the private key.

### 4.1. Which fields are mandatory for the application?

In the **Vault generates key and issues certificate** (`issue`) flow, after receiving the response you must verify:

1. `certificate` is present, parses as X.509, and matches the service name to be served.
2. `private_key` is present and parses as a key matching the leaf's public key.
3. `issuing_ca`/`ca_chain` is sufficient to construct a chain to an organization-approved CA.
4. The leaf is currently valid, has the appropriate key usage (e.g., `serverAuth` for TLS servers, `clientAuth` for mTLS clients), and has the correct DNS SAN/IP SAN.
5. The usable TTL is long enough to install and operate until the next renewal cycle; the application has a plan to rotate the certificate before `notAfter`.

Checking only HTTP 200 or `private_key != null` is not enough to guarantee the certificate works in TLS.

### 4.2. Response formats

| `format` | Characteristics | Usage guidance |
| --- | --- | --- |
| `pem` (default) | Certificates and private key in PEM text with corresponding headers/footers | Easy to inspect with OpenSSL, easy to map in Spring Vault |
| `der` | Binary DER data passed inside JSON via Base64 | Used for systems requiring DER; must be decoded before parsing |
| `pem_bundle` | Concatenates private key, leaf, and applicable CAs into the `certificate` field | Do not assume `private_key` remains a separate field in parsers |
| `pkcs12_bundle` | Base64-encoded PKCS#12 archive containing private key, leaf, and chain for an `issue` request | Suitable for tools supporting PKCS#12; requires password management and algorithm compatibility |
| `jks_bundle` | Similar, but in JKS keystore format | Mainly for integrating legacy Java systems; prefer PKCS#12 when possible |

Spring Vault convenience APIs like `CertificateBundle` work most smoothly with the default format where the private key field is separate. If choosing binary bundle outputs or `pem_bundle`, verify how your Spring Vault version maps the data before adopting it; do not assume all formats share identical `getPrivateKey()`/encoding behavior.

## 5. Hands-on verification with the Vault CLI

To inspect the response in a test environment, you need a running Vault, provisioned CA/role, and a workload token with permission on `pki/issue/orders-service`. The example below uses Bash and `jq`:

```bash
# Run only in a test environment with non-production data.
# jq filters the private key out of the terminal output.
vault write -format=json pki/issue/orders-service \
  common_name=orders.service.internal \
  alt_names=orders.service.internal \
  ttl=12h \
  format=pem \
  private_key_format=pkcs8 \
  | jq '{
      serial: .data.serial_number,
      expiration: .data.expiration,
      key_type: .data.private_key_type,
      has_leaf: (.data.certificate != null),
      has_private_key: (.data.private_key != null),
      ca_chain_length: (.data.ca_chain | length)
    }'
```

This command **actually issues a new certificate**; it is not read-only metadata inspection. Never call it repeatedly inside a polling loop. The private key still passes through CLI and `jq` memory even if unprinted; do not enable shell tracing (`set -x`), HTTP body logging, or save raw JSON into log artifacts. In practice, integrate directly with Spring Vault and an in-memory `KeyStore`.

If the operations team has provided a test certificate file (a PEM without secrets), you can inspect the leaf:

```bash
openssl x509 -in leaf.pem -noout -subject -issuer -serial -dates
openssl x509 -in leaf.pem -noout -ext subjectAltName
```

With a pre-approved trust anchor and intermediate CA file:

```bash
openssl verify \
  -CAfile approved-root.pem \
  -untrusted intermediates.pem \
  leaf.pem
```

The PEM paths above are **examples of valid issued test certificate files**, not an instruction to create or export private keys onto disk. `openssl verify` checks the certificate path against the supplied trust anchor; hostname checks, EKU, CRL/OCSP, and TLS policy depend on additional flags and configuration.

## 6. Receiving a certificate bundle with Spring Vault

Spring Vault provides `VaultOperations.opsForPki("pki")` to obtain `VaultPkiOperations`. `issueCertificate(roleName, request)` returns `VaultCertificateResponse`, whose `getRequiredData()` yields `CertificateBundle`. This is the high-level API for retrieving the certificate, issuer, CA chain, and private key from a single issuance.

### 6.1. Java example: reading, validating, and building a keystore

The snippet assumes `VaultOperations` is configured in the application with HTTPS, workload authentication (AppRole, Kubernetes auth, or equivalent), and session/token management handled by Spring Vault. The CA and `orders-service` role already exist. Java 17+ and a Spring Vault version supporting `CertificateBundle.getCaChain()`:

```java
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

public final class OrdersPkiIssuer {

    private final VaultPkiOperations pki;

    public OrdersPkiIssuer(VaultOperations operations) {
        this.pki = operations.opsForPki("pki");
    }

    public IssuedIdentity issue(char[] keyPassword) throws Exception {
        VaultCertificateRequest request = VaultCertificateRequest.builder()
                .commonName("orders.service.internal")
                .altNames(List.of("orders.service.internal"))
                .ttl(Duration.ofHours(12))
                .build();

        VaultCertificateResponse response =
                pki.issueCertificate("orders-service", request);
        CertificateBundle bundle = response.getRequiredData();

        X509Certificate leaf = bundle.getX509Certificate();
        X509Certificate issuer = bundle.getX509IssuerCertificate();
        leaf.checkValidity();

        if (leaf.getNotAfter().toInstant()
                .isBefore(Instant.now().plus(Duration.ofMinutes(30)))) {
            throw new IllegalStateException("Certificate lifetime too short");
        }

        String serial = bundle.getSerialNumber();
        List<String> caChainPem = List.copyOf(bundle.getCaChain());

        // KeyStore holds the leaf private key and certificate chain.
        // keyPassword is supplied via a secret channel, never hardcoded.
        KeyStore identity = bundle.createKeyStore(
                "orders-tls", true, keyPassword);

        if (!identity.isKeyEntry("orders-tls")
                || identity.getCertificateChain("orders-tls") == null) {
            throw new IllegalStateException("Incomplete TLS identity");
        }

        return new IssuedIdentity(
                identity, serial, leaf.getNotAfter().toInstant(),
                issuer, caChainPem);
    }

    public record IssuedIdentity(
            KeyStore keyStore,
            String serialNumber,
            Instant expiresAt,
            X509Certificate issuingCa,
            List<String> caChainPem) {}
}
```

In this example:

- `bundle.getX509Certificate()` returns the leaf for X.509 inspection.
- `bundle.getX509IssuerCertificate()` returns the direct issuer's certificate.
- `bundle.getCaChain()` returns the CA certificates as a PEM list per Vault configuration.
- `bundle.getSerialNumber()` provides the serial for lifecycle tracking.
- `bundle.createKeyStore("orders-tls", true, keyPassword)` creates a keystore containing the private key and certificate chain, suitable for use as a **TLS identity**.

This code focuses on **how to receive and access the data**. Before using the certificate on live connections, add checks for SAN/EKU, path validation to an approved trust anchor, key pair verification, and policy compliance; also plan how to update the TLS runtime without downtime. `getX509Certificate().checkValidity()` checks only the `notBefore`–`notAfter` validity window and **does not automatically verify** DNS names, signatures, chain, or revocation status.

**Extracting the raw private key when needed:** `CertificateBundle.getPrivateKey()` returns the private key as a PEM/DER string per encoding; `getPrivateKeySpec()` returns a `KeySpec` for JCA integration. Returning the key as a `String` creates copies hard to scrub from the Java heap. If your goal is simply installing a TLS identity, prefer creating a `KeyStore` directly and minimize private key copies in memory.

### 6.2. Using KeyStore in Java TLS

Once you have the workload's identity keystore and a **truststore containing approved root CAs**, you can wire JSSE:

```java
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class TlsContexts {

    public static SSLContext create(
            KeyStore workloadIdentity,
            char[] keyPassword,
            KeyStore approvedTrustAnchors) throws Exception {

        KeyManagerFactory keyManagers =
                KeyManagerFactory.getInstance(
                        KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(workloadIdentity, keyPassword);

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                        TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(approvedTrustAnchors);

        SSLContext sslContext = SSLContext.getInstance("TLS");
        sslContext.init(
                keyManagers.getKeyManagers(),
                trustManagers.getTrustManagers(),
                new SecureRandom());
        return sslContext;
    }
}
```

`approvedTrustAnchors` must be constructed from the organization's approved root CAs **before** trusting peer services. Never use a trust-all manager or disable hostname verification to bypass configuration errors. For TLS servers in Spring Boot or specific networking libraries, how `SSLContext` is loaded and swapped depends on the server/client stack and active TLS configuration.

### 6.3. If saving PKCS#12 for legacy system integration is required

The `KeyStore` in the example above can initially stay in memory. If exporting to PKCS#12 is unavoidable, use secret storage with minimal file permissions, paths under a secret volume, controlled backups, and cleanup/rotation of old files. Once the `KeyStore` is built, it can be written with `KeyStore.store(OutputStream, password)` in a dedicated configuration layer; never write to the working directory, classpath, Git, or application logs by default.

With the direct REST API, `format=pkcs12_bundle` can return a Base64-encoded archive; `pkcs12_password` and encryption profiles must be runtime-compatible. The Spring Vault `CertificateBundle` API above is demonstrated with `pem`, so these are **two distinct ways of receiving data** and must be handled according to the chosen format.

## 7. CSR submission case: no private key in the response

When the application itself, an HSM, Kubernetes CSR, or a device generates the keypair and must not send the private key over the network, it creates a **Certificate Signing Request (CSR)** using its own key and submits it to Vault. At `POST /v1/pki/sign/:role`, Vault only validates the role/CSR and signs the certificate. The response includes `certificate`, `issuing_ca`, `ca_chain`, and metadata, **with no `private_key`**; the private key stays where the CSR was generated.

In Spring Vault:

```java
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.Certificate;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultSignCertificateRequestResponse;

VaultSignCertificateRequestResponse signed = pki.signCertificateRequest(
        "orders-service",
        csrPem, // PEM CSR generated by the workload while protecting its matching private key.
        VaultCertificateRequest.create("orders.service.internal"));

Certificate signedLeaf = signed.getRequiredData();
String pem = signedLeaf.getCertificate();
String issuerPem = signedLeaf.getIssuingCaCertificate();
```

Here, `pki` is a configured `VaultPkiOperations`, and `csrPem` is a real CSR. The application must pair the signed certificate with **the exact private key that created the CSR**, rather than attempting to extract a private key from `signedLeaf`. The CSR model is especially suitable when keys must reside in an HSM/TPM or workload memory and never pass through Vault.

| Criterion | `pki/issue/:role` | `pki/sign/:role` |
| --- | --- | --- |
| Who generates the leaf private key? | Vault at issuance time | Workload or device generating the CSR |
| Is `private_key` returned? | Yes with standard `format=pem`/DER | **No** |
| What does the application receive? | Private key + leaf + issuer/chain | Leaf + issuer/chain; retains private key locally |
| Primary risk | Secret is transmitted from Vault to the application | Securely managing the key and CSR on the application side |
| When to use | Service needs quick TLS identity issuance from Vault | Service requires private key never leave the key-generation environment |

**Technical conclusion:** You cannot fix an "empty `private_key`" from `sign` by calling an API to fetch a CA key. That is the intended design of the CSR signing flow.

## 8. Handling certificate lifecycle and token lifecycle

PKI certificate, Vault token, and Vault lease are three distinct concepts:

| Attribute | Purpose | On expiration or revocation |
| --- | --- | --- |
| **X.509 `notAfter`** | Bounds the TLS identity's validity window | A new certificate must be reissued; renewing the token does not extend an already-signed certificate |
| **Vault token TTL** | How long calling issue/sign/revoke endpoints is authorized per policy | Workload auth/token renewal is needed to keep requesting certificates |
| **Vault lease** (if PKI role creates leases) | Vault mechanism tracking issued secrets/certs, potentially tied to revocation | Does not imply extending `notAfter`; certificates are not "renewed in place" |

Depending on PKI role configuration, `generate_lease` may be disabled (often the default). In that case, responses may lack a useful lease; applications **must not infer certificate replacement time from `lease_duration`**. Instead, rely on the leaf's `notAfter` and `notBefore`, or `expiration` alongside X.509 inspection.

Appropriate operational workflow:

1. At startup, authenticate the workload to Vault and request a certificate for the role.
2. Validate the certificate, key, SANs, EKU, chain, and validity window before loading.
3. Install the new identity into the TLS runtime; keep the old configuration active until the new identity is verified working.
4. Proactively reissue before `notAfter`, with enough headroom for retries, Vault outages, and clock skew.
5. Track serial, issuance time, expiry, and near-expiry alerts **without logging private keys into logs/metrics**.
6. On key compromise, wrong certificate identity, or workload retirement, execute revocation by serial (if the role stores certs and policy permits), update CRL/OCSP, and distribute replacement identities.

A certificate still within its validity window does not guarantee it has not been revoked; mTLS clients may need to check CRL/OCSP depending on system policy.

## 9. Vault permissions and private key protection

For an application that only needs to `issue` certificates under an existing role, a minimal Vault policy can be:

```hcl
path "pki/issue/orders-service" {
  capabilities = ["update"]
}
```

The issue endpoint uses HTTP POST, so `update` is the capability typically required; do not grant `sudo`, root/intermediate admin rights, role creation rights, or `pki/issuer/:issuer_ref/issue/:role` unless the workload has a reason to choose an issuer other than the role's setting. Reading public CA chains can be configured separately; policies for `sign` or `revoke` should only be added to workloads that truly need them.

Set `allowed_domains`, `allow_subdomains`, `allow_ip_sans`, `server_flag`, `client_flag`, TTL/max TTL, and key type limits on the role so workloads cannot request certificates for unmanaged names. Tenant authorization and workload identity must be verified before forwarding CN/SAN values to Vault.

Because `pki/issue` returns the private key:

- Never write the raw HTTP response, `CertificateBundle`, `private_key`, PEM bundle, or keystore to application logs/tracing, stdout, message queues, or bug reports.
- Protect the Vault transport with TLS using the proper CA, authenticate workloads with short-lived tokens, scope policies by role/mount, and never embed root tokens.
- Minimize private key residency in memory, avoiding passing secrets as `String` across many layers or keeping them in unbounded caches.
- If persisting a keystore to disk, use dedicated secret storage, strict file permissions, no out-of-policy backups, and rotate/delete old files.
- Separate **identity paths** from **trust paths**; data in `ca_chain` does not grant itself authority to become a trusted CA.
- Consider the **CSR/sign** flow when the private key must stay on the originating device or HSM.

## 10. Common errors when receiving certificates

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `403 permission denied` | Token lacks `update` on exact `pki/issue/:role` | Check workload auth, policy, mount, and role |
| `400` on domain/SAN/TTL | `common_name`, SAN, or TTL violates role constraints | Fix the request or ask an administrator for a controlled role adjustment |
| Missing `private_key` in response | Called `sign`/CSR or used a bundle format that does not separate keys | Check exact endpoint and format; for CSR, use the original private key |
| `CertificateBundle` parsing error | PEM/DER does not match parser format, missing response fields, or client version mismatch | Use `pem` for the typed API example; check encoding and Spring Vault version |
| Java fails to build TLS identity | Missing private key, leaf, or chain; key does not match leaf | Verify keypair, issuer chain, alias, and keystore format |
| `PKIX path building failed` | Client lacks trusted root, missing intermediate, or wrong issuer chain | Install the approved root in the truststore and provide necessary intermediates |
| `No subject alternative names matching` | SAN does not include the actual DNS/IP used to connect | Request a cert with matching SANs; keep hostname verification enabled |
| `CertificateExpiredException` | Past `notAfter` or significant clock skew | Reissue earlier, synchronize clocks, and review renewal schedule |
| Cert valid by date but handshake rejected | Incompatible EKU/key usage, signature algorithm, CRL/OCSP, or mTLS policy | Check certificate purpose, trust chain, and verifier rules |
| Key gone after restart | Issue response was not persisted securely; Vault does not retain leaf private keys | Request a new cert and redeploy identity; you cannot recover private key from serial |

Do not retry indefinitely on `403`, wrong role, or invalid SANs. For network errors, temporary Vault unavailability, or token expiration, implement timeouts, backoff retries, and re-authentication; avoid minting certificates in tight error loops.

## 11. Practice exercise and integration testing tips

**Prerequisites:** An isolated dev/test Vault, test PKI CA and role prepared by an administrator, and a Spring Vault client authenticated with a test workload identity. Do not generate certificates for production domains or use real private keys in the exercise.

1. Call `pki/issue/orders-service` with a valid CN/SAN; in Java fetch `response.getRequiredData()` and verify `getCertificate()`, `getPrivateKey()`, `getIssuingCaCertificate()`, and `getCaChain()` match expected shapes. **Never print the private key value**.
2. Inspect `getX509Certificate()`: verify subject, SAN, serial, `notBefore`, `notAfter`, and public-key algorithm; compare against request and role.
3. Build a `KeyStore` using `createKeyStore(...)`; confirm a private-key entry exists and the chain has the leaf and expected intermediate. Test loading `KeyManagerFactory` to verify format and password.
4. Use a separate test-approved root CA to validate the path; test a truststore without the root and observe the verification failure, then add the proper root.
5. Generate a CSR with a local keypair, call `pki/sign/:role`, and confirm the response **returns no private key**. Verify the new certificate matches the CSR's public key.
6. Attempt a request with an out-of-policy CN/SAN or excessive TTL and confirm Vault blocks it.
7. Test a workload token lacking issue permission; verify `403` and ensure the app writes no sensitive data to logs.
8. Use a short-TTL test certificate, schedule reissuance before expiry, and verify swapping the identity in the TLS runtime plus closing/releasing the old identity.

Integration tests should verify actual TLS handshake behavior: server/client present the right leaf and chain, the peer trusts the approved root, DNS matches SAN, validity dates are sound, and the private key corresponds. **Testing only that objects are non-null** does not prove a certificate works.

## 12. Deployment checklist

- [ ] PKI role constrains CN/SAN, TTL, key type, EKU, and issuer to the workload's function.
- [ ] Application requests certificates via `VaultPkiOperations.issueCertificate(...)` with a least-privilege token.
- [ ] Leaf, issuing CA, CA chain, and private key are clearly separated; leaf private keys are never confused with CA keys.
- [ ] Responses are parsed per the chosen `format`; with PEM, `CertificateBundle` is used to build a `KeyStore`.
- [ ] Certificate validity, DNS/IP SANs, EKU/key usage, and chain to an independent trust anchor are verified.
- [ ] Identity keystore and truststore serve separate purposes; trusted roots are never blindly adopted from the response.
- [ ] Private keys never appear in logs, traces, repositories, command history, or unprotected backups.
- [ ] If using CSR/sign, the private key stays where the CSR was created and is not expected in the response.
- [ ] Reissuance and identity replacement occur **before** certificate expiration.
- [ ] Monitoring tracks serial/expiry/error types; permission and policy failures do not retry infinitely.

## References

- HashiCorp, [PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki) — dynamic certificate issuance concepts.
- HashiCorp, [PKI HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki) — `issue`, `sign`, `certificate`, `ca_chain`, `private_key`, `format`, `generate_lease`.
- Spring Vault, [Vault Secrets Engines — PKI](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html) — `VaultPkiOperations` and `CertificateBundle` examples.
- Spring Vault, [VaultPkiOperations Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html) — issue/sign/revoke.
- Spring Vault, [CertificateBundle Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/CertificateBundle.html) and [Certificate Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Certificate.html) — reading leaf, CA chain, private key, and building a `KeyStore`.
