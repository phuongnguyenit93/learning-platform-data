# Retrieving CRLs in PEM or DER Format with Spring Vault

## 1. What is a CRL used for in a PKI system?

A **Certificate Revocation List (CRL)** is a list of digital certificates revoked by a **Certificate Authority (CA)** before their scheduled expiration. A CRL follows the X.509 structure and is digitally signed by the CA (or an entity authorized to publish CRLs under PKI rules) so verifiers can check its integrity and origin.

In the **Spring Vault** module, Java applications access **HashiCorp Vault** via `VaultTemplate` / `VaultOperations` to work with PKI, Transit, KV secrets, and other capabilities. With PKI, Vault can issue certificates, revoke certificates, and publish CRLs. When a service uses mTLS or certificate-based authentication, the verifier must confirm the certificate is both valid and **not revoked**.

Example: a CA issues a 30-day certificate to `payment-service`. On day five, the service's private key is compromised and an administrator revokes the certificate. Checking only the expiration date and certificate signature will not detect the revocation. The verifier must consult revocation data such as a CRL or OCSP.

```mermaid
flowchart LR
    CA["Vault PKI (CA)"] -->|"Issues X.509"| S["payment-service"]
    CA -->|"Revokes serial"| R["Revocation records in Vault"]
    R -->|"Publishes signed CRL"| C["CRL: PEM / DER"]
    C -->|"Fetches + verifies"| V["Application / TLS verifier"]
    S -->|"Presents certificate on connect"| V
```

A CRL provides core fields:

- **Issuer:** name of the CA publishing the CRL.
- **This Update (`thisUpdate`):** timestamp when the CRL was issued/updated.
- **Next Update (`nextUpdate`):** timestamp by which a new CRL is expected.
- **Revoked Certificates:** serial numbers, revocation timestamps, and optionally revocation reasons.
- **Signature Algorithm and signature:** used to confirm the CRL was issued by a valid CA and not tampered with.
- **CRL Number** and other extensions: manage CRL versioning, delta CRLs, or revocation scope.

**Key distinction:** A CRL is *revocation data*, not a CA certificate, not a private key, and it does not establish trust in a CA by itself. CRL verification is meaningful only when the application has the matching **issuer certificate**, verifies the CRL signature, and validates the certificate chain to a trusted trust anchor.

## 2. How do PEM, DER, and JSON differ?

An X.509 CRL is encoded in ASN.1 DER. **PEM** is simply a Base64 text representation of that DER data with identifying header/footer markers.

| Format | Representation | Common usage | Is it a different CRL conceptually? |
| --- | --- | --- | --- |
| **DER** | Raw ASN.1 DER binary bytes | X.509 libraries, `.der`/`.crl` files, CRL distribution endpoints | No, it is the CRL data in binary form |
| **PEM** | ASCII text with header, Base64, footer | `.pem` files, human-readable configs, OpenSSL tools | No, Base64-decoding PEM yields the exact DER bytes of the same CRL |
| **Vault JSON** | API object containing a PEM CRL field | HTTP integrations needing metadata/JSON | A data wrapper, not a third ASN.1 encoding |

Example PEM structure, with Base64 abbreviated:

```text
-----BEGIN X509 CRL-----
MIIB... (Base64 of DER data, truncated)
-----END X509 CRL-----
```

DER is **not** a UTF-8 string. Do not use `new String(derBytes, UTF_8)` to interpret DER, as that corrupts the binary data. When returning a binary CRL over HTTP, send the raw bytes with the proper content type (typically `application/pkix-crl`). With PEM, you can store it as text or pass it directly to PEM-capable tools.

**Converting PEM ↔ DER does not re-sign the CRL** and does not alter the revocation list. However, **two CRL downloads at different times** can differ if Vault has generated a newer CRL version.

## 3. HashiCorp Vault CRL endpoints

Examples assume the PKI secrets engine is mounted at `pki`. If mounted at `pki-int`, replace `/v1/pki/` with `/v1/pki-int/`. Endpoints include the `/v1/` prefix when calling Vault directly over HTTP.

| HTTP endpoint | Scope | Response format |
| --- | --- | --- |
| `GET /v1/pki/crl` | Complete CRL of the default issuer, local | **Raw binary DER** |
| `GET /v1/pki/crl/pem` | Complete CRL of the default issuer, local | **Raw PEM** |
| `GET /v1/pki/cert/crl` | Complete CRL of the default issuer, local | **Vault JSON**, `data.certificate` holds PEM (legacy API) |
| `GET /v1/pki/issuer/{issuer_ref}/crl` | Complete CRL of the specified issuer, local | **Vault JSON**, `data.crl` holds PEM |
| `GET /v1/pki/issuer/{issuer_ref}/crl/der` | Complete CRL of the specified issuer | **Raw DER** |
| `GET /v1/pki/issuer/{issuer_ref}/crl/pem` | Complete CRL of the specified issuer | **Raw PEM** |

`issuer_ref` can be an issuer ID, configured issuer name, or `default`. **Watch the asymmetry:** for the default issuer, `/pki/crl` is already DER with no `/der` suffix; for a specific issuer, append `/crl/der`. Additionally, the legacy JSON endpoint uses `data.certificate`, whereas the per-issuer JSON endpoint uses `data.crl`.

These public CA/CRL read endpoints are exposed **unauthenticated** at Vault's PKI API layer. That does not guarantee every client can reach them: reverse proxies, firewalls, TLS, network policies, and routing can still restrict access. Never issue a root token just to download a CRL.

### Full, delta, and unified CRLs

Vault also provides variants depending on configuration and version:

- **Full/complete CRL:** contains the full revocation list within the CRL's scope at generation time. By default, `/pki/crl` is of this type.
- **Delta CRL:** contains revocation changes since a base full CRL; e.g., `GET /v1/pki/crl/delta` (DER), `GET /v1/pki/crl/delta/pem` (PEM). Clients must support merging deltas with the **matching base full CRL**. Reading only a delta CRL **is not enough** to conclude a certificate is valid.
- **Unified CRL:** can reflect revocations across clusters with appropriate Vault Enterprise/HCP configurations and versions; e.g., `/v1/pki/unified-crl` and `/v1/pki/unified-crl/pem`. Do not assume this exists on Vault Community Edition.

In multi-issuer setups, a single PKI mount can publish **multiple distinct CRLs**. Fetch the CRL corresponding to the exact issuer that signed the certificate, while honoring the CRL Distribution Points (CDP) embedded in the certificate. Downloading `/pki/crl` for the default issuer and applying it to all certificates can yield wrong results.

## 4. Hands-on CRL retrieval with HTTP and OpenSSL

Start with a PKI mount that has a configured CA/issuer and generated CRL. The commands below use a Bash shell in a learning environment; replace the address with your Vault instance.

### 4.1. Downloading PEM and DER directly

```bash
export VAULT_ADDR="https://vault.example.test:8200"

# PEM is text; curl writes the exact response data.
curl --fail --silent --show-error \
  "$VAULT_ADDR/v1/pki/crl/pem" \
  --output ca-revocations.pem

# DER is binary; preserve raw bytes exactly when saving.
curl --fail --silent --show-error \
  "$VAULT_ADDR/v1/pki/crl" \
  --output ca-revocations.der
```

Do not append `| jq` to these two commands. They return **raw PEM/DER**, not JSON. Especially for DER, avoid string processing, logging HTTP bodies, or copy/pasting as text.

For a specific issuer, such as alias `team-intermediate`:

```bash
curl --fail --silent --show-error \
  "$VAULT_ADDR/v1/pki/issuer/team-intermediate/crl/pem" \
  --output team-intermediate.crl.pem

curl --fail --silent --show-error \
  "$VAULT_ADDR/v1/pki/issuer/team-intermediate/crl/der" \
  --output team-intermediate.crl.der
```

These examples assume the issuer alias exists; if Vault returns `404`, verify mount, issuer, and endpoint syntax. If Vault uses a private CA, `curl` must trust the Vault server's TLS certificate (e.g., pass `--cacert vault-ca.pem`); never disable TLS verification with `-k` in real environments.

### 4.2. Inspecting CRL contents with OpenSSL

```bash
# Read PEM file.
openssl crl -in ca-revocations.pem -inform PEM -noout -text

# Read DER file (must specify -inform DER).
openssl crl -in ca-revocations.der -inform DER -noout -text

# Quickly inspect issuer and CRL validity window.
openssl crl -in ca-revocations.pem -inform PEM \
  -noout -issuer -lastupdate -nextupdate
```

Fields to inspect: `Issuer`, `Last Update`, `Next Update`, `CRL Number` (if present), and the `Revoked Certificates` list. A CRL with an **empty revoked certificates list** can still be a valid CRL, unlike an HTTP `204 No Content` response or malformed body.

### 4.3. Converting between PEM and DER

```bash
# PEM -> DER.
openssl crl -in ca-revocations.pem -inform PEM \
  -outform DER -out ca-revocations.converted.der

# DER -> PEM.
openssl crl -in ca-revocations.der -inform DER \
  -outform PEM -out ca-revocations.converted.pem
```

These conversions preserve the revocation entries and signature inside the CRL. Do not run `base64 -d` on a full PEM file without stripping headers/footers; OpenSSL reads the entire PEM structure and handles formatting accurately.

### 4.4. Distinguishing JSON from raw CRLs

If a client needs JSON from a specific issuer:

```bash
curl --fail --silent --show-error \
  "$VAULT_ADDR/v1/pki/issuer/team-intermediate/crl" \
  --output crl-response.json

# The JSON response will contain data.crl (PEM string); not DER bytes.
```

The legacy API `/v1/pki/cert/crl` stores the PEM string in `data.certificate`. Do not assume every CRL endpoint shares the same JSON schema, and do not call `VaultOperations.read("pki/crl")` expecting a standard `VaultResponse`: `/pki/crl` returns **binary**, so use Spring Vault's dedicated API.

## 5. Retrieving PEM/DER in Java with Spring Vault

Spring Vault provides `VaultPkiOperations.getCrl(VaultPkiOperations.Encoding encoding)`. Its return value is an **`InputStream`**, or `null` if the server returns HTTP `204 No Content`.

Assume Spring Boot already provides a `VaultOperations` / `VaultTemplate` bean configured with endpoint, TLS, and workload authentication (such as Kubernetes auth or AppRole for authenticated APIs). The CRL call itself only needs the PKI mount.

### 5.1. Service to download a CRL by format

```java
import java.io.IOException;
import java.io.InputStream;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;

@Service
public class CrlDownloadService {

    private static final String PKI_MOUNT = "pki";
    private final VaultOperations vaultOperations;

    public CrlDownloadService(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public byte[] fetchCrl(VaultPkiOperations.Encoding encoding)
            throws IOException {

        // getCrl() returns a raw CRL stream, which may be null if Vault returns 204.
        try (InputStream input =
                     vaultOperations.opsForPki(PKI_MOUNT).getCrl(encoding)) {

            if (input == null) {
                throw new IllegalStateException("Vault has no CRL content");
            }

            byte[] result = input.readAllBytes(); // Java 9+
            if (result.length == 0) {
                throw new IllegalStateException("Vault returned empty CRL");
            }

            return result;
        }
    }

    public byte[] fetchDer() throws IOException {
        return fetchCrl(VaultPkiOperations.Encoding.DER);
    }

    public byte[] fetchPem() throws IOException {
        return fetchCrl(VaultPkiOperations.Encoding.PEM);
    }
}
```

`opsForPki()` defaults to mount `pki`. `opsForPki("pki-int")` targets a different mount. This code preserves the raw byte stream from Vault; DER never passes through a `String`, whereas PEM can be converted to a `String` once confirmed to be PEM.

The `InputStream` must be closed after reading. For very large CRLs, replace `readAllBytes()` with bounded streaming to a file or controlled buffer to avoid excessive memory consumption. Spring Vault can throw connection, authentication, or Vault API errors; `IOException` in the example covers only stream-reading errors, not all HTTP call failures.

### 5.2. Writing files for external tools

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.vault.core.VaultPkiOperations;

// Example call from a command/job injected with CrlDownloadService:
byte[] der = crlDownloadService.fetchDer();
Files.write(Path.of("ca-revocations.der"), der);

byte[] pem = crlDownloadService.fetchPem();
Files.write(Path.of("ca-revocations.pem"), pem);
```

After saving, inspect with `openssl crl` as in section 4. If an application serves a CRL over HTTP, set `Content-Type: application/pkix-crl` when returning DER and transmit **raw bytes**; do not serialize DER as a JSON string or JSON array expecting PKI clients to parse it.

### 5.3. When to use `getCrl()` vs. calling a specific issuer endpoint?

`getCrl(Encoding)` is a convenient way to fetch the **default issuer's** CRL from the configured PKI mount. In multi-issuer systems, target `/pki/issuer/{issuer_ref}/crl/pem` or `/der` (for example via an HTTP client configured with TLS, timeouts, and trusted URLs). Never append an issuer name to `getCrl()`; that API takes no issuer parameter.

If your application distributes CRLs to many TLS clients, consider letting clients read the CDP endpoint directly or via a controlled internal cache. Introducing an intermediary endpoint requires designing high availability, caching, refresh cycles, and stale-CRL protection.

## 6. Parsing and validating CRLs with standard Java X.509 APIs

The JDK includes `CertificateFactory.getInstance("X.509")` and `X509CRL` to read CRLs. The parser handles both PEM and DER as long as the input is valid. The code below demonstrates how to **parse, match the issuer, verify the signature, and check CRL validity times** before checking a certificate's revocation status.

```java
import java.io.ByteArrayInputStream;
import java.security.GeneralSecurityException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509CRL;
import java.security.cert.X509Certificate;
import java.util.Date;

public final class CrlVerifier {

    private CrlVerifier() {}

    public static boolean isRevoked(byte[] crlBytes,
                                    X509Certificate certificate,
                                    X509Certificate issuerCertificate)
            throws GeneralSecurityException {

        CertificateFactory factory = CertificateFactory.getInstance("X.509");

        X509CRL crl = (X509CRL) factory.generateCRL(
                new ByteArrayInputStream(crlBytes));

        // Avoid using a CRL from the wrong CA for the certificate under check.
        if (!crl.getIssuerX500Principal().equals(
                issuerCertificate.getSubjectX500Principal())) {
            throw new GeneralSecurityException("Wrong CRL issuer");
        }
        if (!certificate.getIssuerX500Principal().equals(
                issuerCertificate.getSubjectX500Principal())) {
            throw new GeneralSecurityException("Certificate issuer mismatch");
        }

        // Verify the CRL signature using the trusted issuer's public key.
        crl.verify(issuerCertificate.getPublicKey());

        Date now = new Date();
        Date thisUpdate = crl.getThisUpdate();
        Date nextUpdate = crl.getNextUpdate();

        if (thisUpdate == null || thisUpdate.after(now)
                || nextUpdate == null || !now.before(nextUpdate)) {
            throw new GeneralSecurityException("CRL is not currently valid");
        }

        return crl.isRevoked(certificate);
    }
}
```

Usage example:

```java
byte[] crlBytes = crlDownloadService.fetchDer();

// certificate: the service certificate being verified.
// issuerCertificate: the matching CA issuer certificate, already trust-chain validated.
boolean revoked = CrlVerifier.isRevoked(
        crlBytes, certificate, issuerCertificate);

if (revoked) {
    throw new SecurityException("Certificate has been revoked");
}
```

**Important limitation of this example:** this illustrates *standalone CRL checking*. In real TLS/PKIX validation, you must also validate the certificate path to a trusted trust anchor, `BasicConstraints`, `KeyUsage` (`cRLSign` on the CRL-signing CA), the actual issuer, server hostnames, certificate validity, policies, and relevant CRL extensions. For **indirect CRLs**, delta CRLs, or multi-CA scenarios sharing a subject, simple issuer equality and `isRevoked()` may not suffice; use a full PKIX path validator such as `CertPathValidator` with proper revocation settings.

Also distinguish these two statements:

- `isRevoked(...) == false` means the certificate **does not appear in the checked CRL**, within that CRL's scope.
- This **is not sufficient** to conclude the certificate is trusted or unrevoked across all sources; the CRL could be stale, mis-scoped, missing deltas, or from the wrong issuer.

If the CRL cannot be downloaded, has an invalid signature, or is past `nextUpdate`, enforce your system's **failure policy** (typically fail-closed in sensitive auth flows), never defaulting to `revoked = false`.

## 7. CRL Distribution Points and update timing

Certificates commonly include a **CRL Distribution Points (CDP)** extension specifying where clients fetch the CRL. On Vault, operators must configure CA and CRL publication URLs. Illustrative example for a PKI mount with a default issuer:

```bash
# Example admin command; run in an environment with PKI configuration permissions.
vault write pki/config/urls \
  issuing_certificates="https://vault.example.test:8200/v1/pki/ca/pem" \
  crl_distribution_points="https://vault.example.test:8200/v1/pki/crl"
```

`/pki/crl` returns DER suitable for many PKI clients. When operating **multiple issuers**, HashiCorp recommends per-issuer AIA/CDP configuration so certificates point to the exact matching CRL. Use URLs reachable by actual clients; a Vault server address like `127.0.0.1` usually fails for clients on remote hosts.

Operational points to understand:

1. **Revocation does not notify every client instantly.** If a client caches an older CRL, it will not see newly revoked serials until its next refresh.
2. CRLs carry `thisUpdate` and `nextUpdate`; avoid caching past the validity window and reject expired CRLs per policy.
3. Vault supports `expiry`, `auto_rebuild`, and `enable_delta` settings under `pki/config/crl`. Auto-rebuild may regenerate CRLs periodically rather than immediately upon every revocation.
4. For fresher status than full CRLs, consider **OCSP** or delta CRLs as supported by both clients and Vault. Never build a delta merge by concatenating PEM strings.
5. CRL distribution needs high availability (e.g., Vault HA, controlled caching proxies). Caches must refresh safely and respect `nextUpdate`.

Some CRL endpoints support `If-Modified-Since`/`304 Not Modified` when mount config enables request/response header passthrough. Conditional caching reduces bandwidth, but verify header configuration and continue enforcing CRL validity dates.

## 8. Java error handling and monitoring

| Case | What to inspect | How to handle |
| --- | --- | --- |
| HTTP `204` or `getCrl()` returns `null` | PKI has no CRL to return at that endpoint | Classify as `NO_CONTENT`; never interpret as "no certificates revoked" |
| HTTP `404` | Mount/`issuer_ref`/path does not exist | Verify raw vs. JSON endpoint, mount, and issuer |
| HTTP `403` | Proxy/policy/mount restriction or calling an authenticated endpoint | Verify access path and role; never add a root token |
| HTTP `5xx` or timeout | Vault HA, storage backend, or network outage | Bounded backoff retries, use still-valid cache per policy, fail when expired |
| PEM missing header/footer | Wrong response read or truncated payload | Check body and status; never treat parse errors as an empty CRL |
| DER parsing fails | Bytes altered by text/JSON handling | Preserve raw binary; avoid arbitrary UTF-8 conversions |
| CRL signature fails verification | Wrong issuer, wrong public key, or corrupted data | Reject the CRL; check CA chain and source |
| `nextUpdate` has passed | Stale CRL or auto-rebuild not running as expected | Request a fresh CRL, inspect PKI operations; enforce failure policy |
| Newly revoked serial not listed | CRL not rebuilt, checking wrong issuer/cluster, or delta not merged | Check `thisUpdate`, issuer, local/unified scope, and CRL/delta config |
| Very large CRL causes OOM | Unbounded `readAllBytes()` | Stream to file/bounded buffer and cap HTTP client payload size |

Collect metrics such as: CRL download success rate, download latency, parse/signature error counts, CRL age, time remaining until `nextUpdate`, cache hit ratio, and CRL size. Log helpful fields like `issuer_ref`, endpoint, HTTP status code, and timestamps; avoid logging tokens, workload credentials, or unnecessary sensitive certificate fields.

For high-security applications, explicitly decide **fail-open vs. fail-closed** when the CRL is unavailable. Treating a CRL fetch failure as "not revoked" lets revoked certificates slip through. Conversely, fail-closed can impact availability if Vault/CDP goes down; design valid CRL caching, HA, and monitoring ahead of time.

## 9. Integration testing scenarios

Run tests against a dev/test Vault with a configured PKI mount, test issuer, and test-only certificates. Separate admin issuance/revocation actions from a CRL-reading Java workload. Key scenarios:

| Scenario | Expected result |
| --- | --- |
| Download CRL as PEM | Body starts with `-----BEGIN X509 CRL-----` and parses with OpenSSL/JDK |
| Download CRL as DER | Output is binary bytes and `openssl crl -inform DER` reads it cleanly |
| Convert PEM → DER | CRL parses successfully; issuer, serial list, and signature remain unchanged |
| CRL with zero revoked serials | Still a valid CRL with an empty revocation list |
| Revoke certificate and refresh CRL | Updated CRL contains the serial; may require rebuild/wait per configuration |
| Fetch from two different issuers | Each CRL reflects its own issuer without cross-contamination |
| Verify signature with wrong issuer cert | Verification fails |
| Expired or unreachable CRL | Verifier detects the error and enforces configured policy |
| `getCrl()` receives HTTP 204 | Service handles `null` explicitly without returning a false "safe" result |
| Revocation occurs after client caches CRL | Test demonstrates the difference between stale cached CRL and refreshed CRL |

For a meaningful end-to-end test, issue a test certificate, save its serial, fetch the initial CRL, revoke the serial in Vault with an admin account, and ensure the CRL updates per configuration. Then re-fetch the CRL from the Java service, parse and verify the CRL signature, and confirm `isRevoked(certificate)` reflects the revocation. No production service private keys are needed.

## 10. Practical checklist

1. Identify the PKI mount and **issuer** that signed the certificate under check.
2. Choose **PEM** (`/crl/pem`) or **DER** (`/crl` for default issuer; `/issuer/{issuer_ref}/crl/der` for a named issuer).
3. Use `curl` or `vaultOperations.opsForPki().getCrl(Encoding)` to retrieve the raw CRL; close the stream and preserve raw bytes.
4. Parse with OpenSSL or JDK `X509CRL`; verify issuer, signature, `thisUpdate`, and `nextUpdate`.
5. Check revocation status within **the right CA/CRL scope**, alongside certificate path validation and other TLS/PKIX checks.
6. Configure CRL Distribution Points, caching, refresh schedules, monitoring, and a policy for when the CRL is unavailable.

## References

- [HashiCorp Vault — PKI Secrets Engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki): per-issuer PEM/DER/JSON CRL endpoints, full/delta/unified, `config/crl`.
- [HashiCorp Vault — PKI Considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations): CRL Distribution Points, multi-issuer, caching, and rebuilds.
- [Spring Vault — `VaultPkiOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html): `getCrl(Encoding)`, `InputStream` return type, `null` behavior.
- [Spring Vault — `VaultOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `opsForPki()`, `opsForPki(String path)`.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 CRL structure, validity checks, and revocation processing.

**Remember:** Spring Vault's `getCrl(Encoding.PEM)` or `getCrl(Encoding.DER)` retrieves the CRL in the desired format. When used in certificate validation, trust depends on **the right issuer, valid signature, unexpired CRL, and complete revocation checking**, not merely a successful file download.
