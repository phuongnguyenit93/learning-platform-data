# VaultPkiOperations and Supported Operations

**Chapter:** PKI Certificates  
**Module:** SPRING_VAULT

## 1. The problem: Java applications obtaining and operating X.509 certificates

When deploying HTTPS or mutual TLS (mTLS) for Java services, each workload needs an X.509 digital certificate, its corresponding private key, and a trusted CA certificate chain. With manual issuance, operations teams have to generate keys, create CSRs, wait for CA signing, distribute certificates, track expiration dates, and handle revocation. The **HashiCorp Vault PKI secrets engine** can act as a CA, issuing certificates according to a **role** and controlling callers via Vault authentication and policies.

In **Spring Vault**, Java applications use `VaultTemplate` through the `VaultOperations` interface and call `opsForPki()` or `opsForPki("pki")` to obtain **`VaultPkiOperations`**. This is the high-level API for common PKI operations; it uses the application's authenticated Vault session and wraps HTTP requests/responses into Java types.

Running example: the workload `api.internal.example` needs a short-lived server certificate to serve HTTPS or mTLS. Operators have prepared the CA/issuer, configured the `web-server` role at the `pki` mount, and granted a Vault policy to the workload's identity. The Java application only requests certificates for its role; it does not create CAs and has no PKI administrative permissions.

**After this lesson, you will be able to:**

1. Explain the roles of `VaultPkiOperations`, mount path, role, CA/issuer, and Vault token.
2. Correctly read the signatures, return types, and semantics of `issueCertificate`, `signCertificateRequest`, `revoke`, `getCrl`, and `getIssuerCertificate`.
3. Choose when Vault generates the private key versus when the application generates the key and submits a CSR.
4. Handle `CertificateBundle`, `Certificate`, `KeyStore`, and `InputStream` without exposing the private key.
5. Configure permissions, monitor certificate lifecycle, run integration tests, and troubleshoot errors in a Java environment.

## 2. Essential concepts before calling the API

| Concept | Meaning | Key takeaway |
| --- | --- | --- |
| **PKI secrets engine** | Mount providing CA capabilities and X.509 certificate issuance | Usually `pki`, though it can be mounted at `pki_int`, `team/pki`, etc. |
| **Issuer / CA** | Entity that signs certificates and forms the trust chain | A PKI mount can manage multiple issuers; an appropriate issuer/default is needed. |
| **Role** | Issuance policy: domains, SANs, TTL, key usage, key type, etc. | `roleName` is the role name **inside the mount**, not a Vault auth role. |
| **Certificate** | Public certificate containing subject/SAN, serial, issuer, validity, public key, and signature | Does not contain the private key. |
| **Private key** | Secret key matching the public key in the certificate | Must be kept confidential, distributed, and stored securely. |
| **CSR** | Certificate Signing Request, containing public key and proposed attributes, signed by the private key | Vault signs the CSR without receiving the private key from the client. |
| **CRL** | Certificate Revocation List published by the CA | The TLS verifier must actually enable/implement revocation checking. |
| **Vault identity/token** | Workload authenticates to Vault for permission to call endpoints | Vault authorization and TLS trust of the certificate are two separate concerns. |

### Diagram of the two ways to request a certificate

```mermaid
flowchart TD
    A["Java workload<br/>VaultOperations.opsForPki"] --> B{"Who generates the private key?"}
    B -->|"Vault"| C["issueCertificate(role, request)"]
    C --> D["Vault generates key + signs certificate"]
    D --> E["CertificateBundle:<br/>cert + private key + CA chain"]
    B -->|"Application / HSM"| F["Generate keypair locally<br/>and create PEM CSR"]
    F --> G["signCertificateRequest(role, csr, request)"]
    G --> H["Vault checks role + signs CSR"]
    H --> I["Certificate:<br/>cert + CA chain<br/>private key stays on client"]
    E --> J["Configure TLS/mTLS<br/>and schedule certificate rotation"]
    I --> J
```

In both branches, the **role** decides which requests are allowed (such as hostname and TTL). The role name in the API call does not replace Vault ACLs: the token must first be permitted to call the right endpoint, and then Vault validates the role constraints.

## 3. Initializing VaultPkiOperations

Spring Boot applications typically have a `VaultOperations` bean configured by Spring Vault/Spring Cloud Vault along with a workload authentication mechanism (Kubernetes, AppRole, or another suitable method). There is no need to hardcode a Vault token in code. Once this bean is available:

```java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;

@Service
public class PkiGateway {

    private final VaultPkiOperations pki;

    public PkiGateway(VaultOperations vaultOperations) {
        // PKI is mounted at "pki".
        this.pki = vaultOperations.opsForPki("pki");
    }

    public VaultPkiOperations operations() {
        return pki;
    }
}
```

`opsForPki()` is a convenience method when the default mount is `pki`. `opsForPki("pki-int")` uses the `pki-int` mount; the string passed in is the **mount path**, not the role name. For example, calling `issueCertificate("web-server", request)` on `opsForPki("pki")` corresponds to the HTTP endpoint `POST /v1/pki/issue/web-server`.

Assumed existing environment setup:

- The PKI engine is enabled and has a valid issuer capable of issuing certificates.
- The `web-server` role is configured for the target DNS name (`api.internal.example`), max TTL, and SAN restrictions.
- The app/workload has the necessary Vault identity and policy.
- The HTTPS connection from the application to Vault is authenticated using an appropriate trust store.

Tasks like creating root/intermediate CAs, configuring issuers, roles, AIA/CRL URLs, or mounting the engine typically belong to **administrative workflows**. `VaultPkiOperations` does not directly provide dedicated methods to perform all of those administrative operations.

## 4. Complete map of VaultPkiOperations methods

| Method | Corresponding Vault HTTP API | Return type | When to use |
| --- | --- | --- | --- |
| `issueCertificate(String roleName, VaultCertificateRequest request)` | `POST /pki/issue/:role` | `VaultCertificateResponse` containing `CertificateBundle` | Vault generates the keypair and returns the cert **with the private key**. |
| `signCertificateRequest(String roleName, String csr, VaultCertificateRequest request)` | `POST /pki/sign/:role` | `VaultSignCertificateRequestResponse` containing `Certificate` | Client generated the keypair/CSR; Vault only signs and returns the cert. |
| `revoke(String serialNumber)` | `POST /pki/revoke` | `void` | Revoke a certificate by serial number; requires sensitive permissions. |
| `getCrl(Encoding encoding)` | CRL endpoint of the PKI mount, such as `GET /pki/crl` | `InputStream`, **may be null** | Read the CRL in `PEM` or `DER` format. |
| `getIssuerCertificate(String issuer)` | `GET /pki/issuer/:issuer_ref/json` | `VaultIssuerCertificateRequestResponse` containing `Certificate` | Retrieve the CA issuer certificate and CA chain as an object. |
| `getIssuerCertificate(String issuer, Encoding encoding)` | Endpoint fetching issuer in `PEM`/`DER` format | `InputStream` | Retrieve raw issuer certificate data. |

**API version note:** The `getIssuerCertificate(...)` methods were added in Spring Vault **3.1**; for older versions, check the corresponding API documentation. The issue/sign/revoke/getCrl operations form the core of the interface; individual Spring Vault/Vault versions may differ in detailed endpoint support.

### Operations without dedicated methods on the interface

`VaultPkiOperations` **is not a full control panel for the PKI engine**. This API does not provide separate high-level methods to create root CAs, import/remove intermediates, create/edit roles, configure mounts/issuers, set up auto-tidy, OCSP, CRL/AIA distribution, or list all certificates. When those specialized APIs are needed, consult the [Vault PKI HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki) and use `VaultOperations.read(...)`, `write(...)`, `invoke(...)`, or an appropriate REST client per the version documentation. Only operators should be granted the corresponding administrative permissions.

## 5. Issuing certificates: issueCertificate

### 5.1. Building a request with VaultCertificateRequest

`VaultCertificateRequest` is a value object describing the certificate to issue. Common fields:

| Property | Java example | Meaning |
| --- | --- | --- |
| Common Name | `.commonName("api.internal.example")` | Primary name of the certificate; modern TLS hostname verification relies primarily on SANs. |
| Subject Alternative Names | `.withAltName("api.internal.example")` | DNS SAN required for HTTPS. |
| IP SAN | `.withIpSubjectAltName("10.0.2.15")` | When TLS clients verify by IP, if allowed by the role. |
| URI SAN | `.withUriSubjectAltName("spiffe://example/ns/prod/sa/api")` | Can be used for workload identity if allowed by the role/PKI. |
| TTL | `.ttl(Duration.ofHours(12))` | *Requested* validity duration; role/issuer/Vault cap the actual lifetime. |
| Output format | `.format("pem")` | Format supported by the Vault API. |
| Private key format | `.privateKeyFormat("pkcs8")` | Private key format in the issue response, as supported by Vault. |

Java example:

```java
import java.time.Duration;

import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

public CertificateBundle issueServerCertificate(VaultPkiOperations pki) {
    VaultCertificateRequest request = VaultCertificateRequest.builder()
        .commonName("api.internal.example")
        .withAltName("api.internal.example")
        .ttl(Duration.ofHours(12))
        .build();

    VaultCertificateResponse response =
        pki.issueCertificate("web-server", request);

    return response.getRequiredData();
}
```

`getRequiredData()` retrieves the required data and throws an error if no valid `data` section is present, avoiding silent `null` handling. The actual response contains `certificate` (PEM), `issuing_ca`, `ca_chain`, `serial_number`, and **`private_key`** (along with other metadata depending on configuration/version).

### 5.2. Working with CertificateBundle

`CertificateBundle` extends `Certificate` and adds the **private key**. It supports retrieving certificates and creating a `KeyStore`:

```java
import java.security.KeyStore;
import java.security.cert.X509Certificate;

import org.springframework.vault.support.CertificateBundle;

public void inspectIssuedCertificate(CertificateBundle bundle)
        throws Exception {

    // Metadata does not contain the private key.
    String serialNumber = bundle.getSerialNumber();
    X509Certificate certificate = bundle.getX509Certificate();
    X509Certificate issuerCertificate =
        bundle.getX509IssuerCertificate();

    certificate.checkValidity(); // Checks NotBefore/NotAfter timestamps.

    // Use when TLS libraries require a KeyStore; KeyStore contains the private key.
    KeyStore keyStore = bundle.createKeyStore("tls-server");

    // Pass KeyStore into secure TLS configuration and design a reload mechanism.
    // Do not print, serialize, or push keyStore/private key into logs.

    System.out.printf("Issued serial length=%d, notAfter=%s%n",
        serialNumber.length(), certificate.getNotAfter());

    // "issuerCertificate" helps build the trust chain; it does not mean
    // every CA in the response is automatically trusted by clients.
}
```

Calling `getPrivateKey()` or `getPrivateKeySpec()` accesses the private key directly. **This is truly sensitive secret data**: avoid writing it to disk, avoid logging/dumping it, restrict read permissions, encrypt at rest if needed, and use a secure keystore/vault. Verify the certificate chain before deploying TLS; the connecting peer's trust store must contain the appropriate trust anchor rather than trusting every CA just because it appears in the response.

**Note:** `createKeyStore(...)` builds a Java `KeyStore` structure for integration. Creating a keystore does not automatically start an SSL server, hot-reload certificates, or distribute certificates to other applications. Those steps require framework/server-specific TLS configuration.

## 6. Signing a CSR: signCertificateRequest

When an organization requires that the private key **never leave the host, HSM, or application keystore**, choose the **CSR** flow:

1. The application/device generates a keypair inside the key-owning environment.
2. The key owner generates a PKCS#10 CSR in PEM format (containing the public key, identity fields, and a signature created with the private key).
3. Send the CSR and proposed parameters to `signCertificateRequest(...)`.
4. Vault validates the request against the role, signs it, and returns the certificate and CA chain.
5. The application pairs the signed certificate with the **private key still held locally** for TLS use.

Example using a CSR already generated with a library such as Bouncy Castle or the `openssl` tool:

```java
import java.time.Duration;

import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.Certificate;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultSignCertificateRequestResponse;

public Certificate signCsr(VaultPkiOperations pki, String csrPem) {
    VaultCertificateRequest request = VaultCertificateRequest.builder()
        .commonName("api.internal.example")
        .ttl(Duration.ofHours(12))
        .build();

    VaultSignCertificateRequestResponse response =
        pki.signCertificateRequest("web-server", csrPem, request);

    Certificate signed = response.getRequiredData();

    // Only certificate + issuer info, NO private key.
    return signed;
}
```

`csrPem` must be an actual PEM-formatted CSR, e.g., starting with `-----BEGIN CERTIFICATE REQUEST-----`. Do not pass `-----BEGIN CERTIFICATE-----` (that is an already-signed certificate). When generating a CSR with DNS SANs, verify the requested/signed SANs and the role's constraints; do not assume Vault copies all CSR fields by default.

### Comparing issue and sign

| Criterion | `issueCertificate` | `signCertificateRequest` |
| --- | --- | --- |
| Who generates the private key? | Vault PKI engine | Application/HSM/device |
| Is the private key returned in the response? | **Yes**, inside `CertificateBundle` | **No**, response is `Certificate` |
| Primary inputs | Role + `VaultCertificateRequest` | Role + PEM CSR + `VaultCertificateRequest` |
| Private key protection | Must protect upon receipt, storage, and deployment | Key never leaves the environment where it was generated |
| Best fit | Simple dynamic certificate bootstrapping | Non-exportable key requirements, TPM/HSM-backed devices |

Choosing between the two flows depends on key management requirements, TLS loading mechanisms, and operational tooling.

## 7. Reading the issuer certificate: getIssuerCertificate

Since Spring Vault 3.1, the interface provides two overloads:

```java
import java.io.InputStream;

import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.Certificate;
import org.springframework.vault.support.VaultIssuerCertificateRequestResponse;

public Certificate readDefaultIssuer(VaultPkiOperations pki) {
    VaultIssuerCertificateRequestResponse response =
        pki.getIssuerCertificate("default");

    return response.getRequiredData();
}

public byte[] readIssuerPem(VaultPkiOperations pki)
        throws java.io.IOException {

    try (InputStream stream = pki.getIssuerCertificate(
            "default", VaultPkiOperations.Encoding.PEM)) {
        return stream.readAllBytes();
    }
}
```

`"default"` references the default issuer of the PKI mount; alternatively, you can pass an issuer ID or operator-assigned issuer name. The object-returning overload reads structured certificate/CA chain information; the `InputStream`-returning overload fits cases needing raw bytes in **PEM** or **DER** format.

**PEM** is a Base64 text representation with header/footer markers (such as `BEGIN CERTIFICATE`), whereas **DER** is binary ASN.1 encoding. Both representations can hold the exact same X.509 certificate; they are **encodings**, not two different signing algorithms.

This data is typically used to build trust chains and inspect issuers; **do not** equate an issuer certificate with the CA's private key. Public certificate endpoints may be accessed differently from administrative endpoints, and issuers may exist that are not yet set as default. If no default issuer exists or a role points to the wrong issuer, coordinate with an operator to resolve it.

## 8. Reading the revocation list: getCrl

`getCrl(VaultPkiOperations.Encoding.PEM/DER)` fetches the **Certificate Revocation List** published by the CA from the PKI mount. The return type is `InputStream`, so read it carefully and close the stream afterward:

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.cert.CRL;
import java.security.cert.CertificateFactory;

import org.springframework.vault.core.VaultPkiOperations;

public CRL readCrl(VaultPkiOperations pki) throws Exception {
    try (InputStream stream =
            pki.getCrl(VaultPkiOperations.Encoding.DER)) {

        if (stream == null) {
            throw new IOException("Vault PKI returned no CRL content");
        }

        return CertificateFactory.getInstance("X.509")
            .generateCRL(stream);
    }
}
```

By its Java contract, `getCrl(...)` can return **`null`** when Vault responds with HTTP `204 No Content`. Fetching a CRL does not mean a TLS client is already enforcing it. A certificate verifier that detects revocations must have an active **revocation verification workflow**: reading the right issuer's CRL, refreshing according to `NextUpdate`, checking signatures/chains, or using OCSP if supported.

In newer Vault PKI versions, there may be multiple issuers, per-issuer CRLs, full/delta CRLs, and auto-rebuild settings. `getCrl()` targets the mount's default/legacy CRL; if you need a specific issuer's CRL or another distribution type, use the corresponding PKI HTTP endpoint and follow your Vault configuration. Do not treat a single downloaded CRL as sufficient proof across every issuer or cluster.

## 9. Revoking a certificate: revoke

A certificate should be revoked early when its key is compromised, a workload is decommissioned, or that identity must no longer be accepted. Method:

```java
import org.springframework.vault.core.VaultPkiOperations;

public void revokeIssuedCertificate(
        VaultPkiOperations pki, String serialNumber) {

    pki.revoke(serialNumber);
}
```

`serialNumber` should come from `Certificate.getSerialNumber()` or a reliable issuance record, keeping the serial format Vault emits (typically colon-separated hex). `revoke` operates by **serial**, with no role, CSR, or private key parameter.

**Strict authorization:** the `POST /pki/revoke` endpoint can revoke **someone else's** certificate if the token is permitted to call it. Therefore, do not grant it to every workload just because it has `issue` permission. Isolate revocation rights into a dedicated operations service/identity and verify the reason, serial, and scope before calling.

After revocation, Vault updates the certificate's status and CRL/OCSP mechanisms per configuration. Depending on `auto_rebuild`, the public CRL might not be regenerated immediately. Furthermore, **clients with established TLS connections do not necessarily disconnect automatically**, and clients that do not check CRL/OCSP will not detect the revocation on their own. Revocation does not replace rotating a compromised key and establishing new connections with a clean certificate.

## 10. Vault ACL permissions for each flow

To allow a workload only to **request certificates** under the `web-server` role, a least-privilege policy for that goal can look like:

```hcl
# Attach this policy to the identity of the workload allowed to request certs.
path "pki/issue/web-server" {
  capabilities = ["update"]
}
```

For a workload that generates its own key and submits a CSR, grant the corresponding **sign** permission:

```hcl
path "pki/sign/web-server" {
  capabilities = ["update"]
}
```

Reading issuers/CRLs requires appropriate permissions or access configuration aligned with the endpoint/version and actual network topology. If an endpoint serves CA certificates publicly, that public availability **does not** imply administrative endpoints are freely accessible. Example operator-only revocation policy:

```hcl
# Dedicated operations role; do not attach to every application identity.
path "pki/revoke" {
  capabilities = ["update"]
}
```

Separate **Vault auth roles** (AppRole/Kubernetes roles used for authentication) from **PKI roles** (such as `web-server`, used to constrain issued certificates). Vault policies determine which endpoints can be called; PKI roles control DNS/SAN names, TTL, key types, and certificate attributes. A service cannot arbitrarily issue wildcard DNS names just because it has permission on `pki/issue/web-server`: the role still enforces limits.

### Certificate validity vs. Vault token TTL

- **Token TTL:** determines how long a workload can authenticate/call Vault; the token can be renewed per policy.
- **Certificate validity:** the X.509 lifetime from `NotBefore` to `NotAfter`; a new certificate must be signed/issued before expiration.
- **Vault lease:** metadata that may accompany some PKI responses depending on Vault API/configuration, but **you must never assume** renewing a Vault token or lease extends the `NotAfter` field of a certificate.
- **Revoke:** marks a certificate as no longer trusted under the revocation mechanism, distinct from expiration of the Vault access token.

This distinction is critical when designing automated rotation; token management handled by Spring Vault does not automatically switch HTTPS/mTLS over to a new certificate.

## 11. Integration design: issuing, validating, and rotating certificates safely

For the `api.internal.example` service, a typical production flow looks like:

1. The workload authenticates to Vault using the configured mechanism and receives permission to call `pki/issue/web-server`.
2. Call `issueCertificate` with CN/SAN and TTL within the role limits. Never let end clients arbitrarily control certificate names.
3. Receive `CertificateBundle`, check `X509Certificate.checkValidity()`, SANs, issuer chain, and `NotAfter` timestamp. If using a CSR, keep the private key in the client environment.
4. Load the cert/key/chain into the server or client TLS source using appropriate security protections; switch to the new configuration only after all material is complete and verified.
5. Schedule **reissuing a new certificate before `NotAfter`** with buffer for Vault/network/rollout failures. Reload the TLS/connection pool using the running framework's API; verify the actual cert served on new connections.
6. Monitor expiration dates, issuance failures, request error rates, CA chain integrity, CRL/OCSP health, and API latency, and never log private keys.
7. If a key is suspected of compromise, stop using it, issue a new certificate/key, and revoke via an authorized channel. Record the old cert's serial/issuer for audit.

Across Vault versions, some issuer APIs and revocation settings may vary. Rely on the API docs for the exact version in use. Under high load or zero-downtime requirements, rotation designs must account for concurrent instances, open TLS connections, and in-memory key material.

## 12. Common pitfalls and troubleshooting

| Symptom | Typical cause | Resolution |
| --- | --- | --- |
| `403 permission denied` on issue/sign/revoke | Token/identity lacks permission on the endpoint | Check auth role, token policies, mount path, and `update` capability; do not over-grant permissions. |
| `404` or role not found | Wrong mount, role, or issuer name | Check `opsForPki("...")` and actual role/issuer names; do not confuse `pki` with `pki_int`. |
| Vault rejects CN/SAN | Requested name is outside `allowed_domains`, wrong DNS/IP, or role SAN restrictions | Adjust the request to match the role; have an operator review the role if business rules changed. |
| Vault rejects TTL | TTL exceeds role/issuer max TTL, issuer is near expiry, or PKI validity rules | Request a shorter TTL; inspect CA/issuer expiration and role configuration. |
| `signCertificateRequest` reports invalid CSR | Input is not a valid PEM CSR, truncated CSR, or unsupported algorithm | Generate a valid PKCS#10 CSR and verify it with PKI tools before sending. |
| Cert issued cleanly but HTTPS fails trust | Missing root/intermediate CA in trust store or server does not send full chain | Configure trust anchor and full chain properly; verify hostname/SAN. |
| Cert is within validity but mTLS rejects it | Wrong key usage/EKU/SAN, CRL/OCSP reports revoked, or client does not trust issuer | Inspect TLS details, role, chain, EKU, revocation status, and system clock. |
| `getCrl(...)` returns `null` | Vault responded with no CRL body | Handle nullability, check CRL/mount settings, and never parse `null` as DER/PEM. |
| Revoked cert still accepted by clients | CRL not rebuilt/cache stale, or client does not check revocation | Inspect CRL/OCSP architecture and refresh status at the verifier; do not assume revocation is instant for every client. |
| Repeated issuance creates extra certificates | Retrying on timeout without knowing if the prior request succeeded | Track issuance/serials in the app, retry cautiously, and avoid unintended certificate proliferation. |

**Logging:** log only correlation ID, operation name, non-sensitive role/issuer identifiers, response time, error category, and non-sensitive metadata. Never log `CertificateBundle.getPrivateKey()`, CSRs with unnecessary sensitive identity fields, Vault tokens, keystore bytes, or full responses. `4xx/5xx` errors can come from the Vault server, a reverse proxy, or the TLS connection to Vault; check the true source of the failure.

## 13. Integration testing with Vault

You can unit-test business logic by mocking `VaultPkiOperations` to verify role names, CN/SAN, TTL, and `issue`/`sign` branching; that **does not replace** testing against a real CA. Integration environments should use dedicated test PKI mounts, issuers, and roles with scoped test tokens, never reusing production CA keys.

JUnit 5 example assuming the test injects a test-configured `VaultPkiOperations pki`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.security.cert.X509Certificate;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;

@SpringBootTest // Uses dedicated Vault configuration for integration tests.
class VaultPkiIntegrationTest {

    @Autowired
    private VaultOperations vaultOperations;

    @Test
    void issueReturnsUsableCertificateBundle() throws Exception {
        VaultPkiOperations pki = vaultOperations.opsForPki("pki");
        VaultCertificateRequest request =
            VaultCertificateRequest.builder()
                .commonName("api.internal.example")
                .withAltName("api.internal.example")
                .ttl(Duration.ofMinutes(30))
                .build();

        CertificateBundle bundle =
            pki.issueCertificate("web-server", request)
               .getRequiredData();

        assertNotNull(bundle.getPrivateKey());
        assertFalse(bundle.getPrivateKey().isBlank());
        assertNotNull(bundle.getSerialNumber());

        X509Certificate x509 = bundle.getX509Certificate();
        x509.checkValidity();
        assertNotNull(x509.getSubjectAlternativeNames());

        // Additional assertions/cleanup based on policy and test lifecycle.
        // Do not print private keys or commit test certificates to the repository.
    }
}
```

In a real project, tests need test-specific Vault configuration, a `VaultOperations` bean, and pre-configured mounts/issuers/roles before execution. If the PKI sandbox allows, add a CSR signing test and compare the returned certificate's public key with the pre-generated keypair. Revocation tests require dedicated **test operator** permissions and must not touch shared certificates owned by others.

**Verifiable test checklist:** (1) issuing a cert with valid CN/SAN succeeds; (2) exceeding domain/TTL is rejected; (3) issue returns a private key while sign does not; (4) serial and issuer chain are returned properly; (5) the system's TLS client trusts the cert when given the matching trust store; (6) an issue-only workload is denied when attempting to revoke; (7) CRL reads in the expected format; (8) after rotation/reload, new TLS connections serve the new certificate.

## 14. Self-assessment questions

1. Where does the difference between `opsForPki("pki")` and `issueCertificate("web-server", request)` lie?
2. When should you choose `signCertificateRequest` instead of `issueCertificate`?
3. Why must `CertificateBundle` be protected more carefully than `Certificate`?
4. What Java type does `getCrl(Encoding.DER)` return, and when can the result be `null`?
5. What data does `getIssuerCertificate("default")` retrieve? Can it retrieve the CA private key?
6. Why does granting only `pki/issue/web-server` permission not allow issuing certificates for any domain?
7. What is the difference between token TTL, certificate `NotAfter`, and revocation?
8. If revocation succeeded yet a TLS client still accepts the certificate, what should you check?

**Hints:** (1) Mount path and role are two separate layers; (2) use sign when the private key must remain on the client; (3) the bundle contains the private key; (4) `InputStream`, or `null` on HTTP 204; (5) issuer cert/chain, never the private key; (6) the role still enforces constraints; (7) Vault access permission, X.509 validity, and revocation status are independent; (8) CRL/OCSP, caches, client policy, and already-established connections.

## References

- [Spring Vault — PKI secrets engine](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): configuring `opsForPki`, requesting certificates, `CertificateBundle`, and revocation.
- [Spring Vault — VaultPkiOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html): exact signatures of issue, sign, revoke, CRL, and issuer methods.
- [Spring Vault — VaultCertificateRequest API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultCertificateRequest.html): properties for certificate requests.
- [Spring Vault — CertificateBundle API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/CertificateBundle.html): private key, certificate chain, `KeyStore`, and `KeySpec`.
- [HashiCorp Vault — PKI HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki): issuers, roles, issuing/signing certificates, serial revocation, CRL/OCSP, and Vault version configuration.
