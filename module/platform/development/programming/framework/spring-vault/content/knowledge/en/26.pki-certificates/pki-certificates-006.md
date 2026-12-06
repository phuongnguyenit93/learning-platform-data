# Retrieving Issuer Certificates by API Version

> **Spring Vault — PKI Certificates.** When a Java application uses HashiCorp Vault as its PKI infrastructure, retrieving a PEM string is not all that matters. You need to identify **which version the Vault server runs, which API Spring Vault uses, where the PKI engine is mounted, and which issuer you want to read**. Choosing the wrong endpoint easily leads to fetching the wrong default CA, missing the certificate chain, or mistaking a public read endpoint for an administrative API requiring privileges.

## 1. Objective and context

After this lesson, you will be able to:

- Distinguish an **issuer certificate (CA certificate)** from an application-issued certificate (*leaf certificate*), private keys, and trust chains (*CA chain*).
- Choose the right API URL to read an issuer between Vault **pre-1.11** and **1.11+**, including systems with multiple issuers in a single PKI mount.
- Use `VaultOperations.opsForPki(...)` and `VaultPkiOperations.getIssuerCertificate(...)` in **Spring Vault 3.1+**; know how to use `VaultOperations.read(...)` when the Java library is older.
- Receive JSON, PEM, or DER output; parse `X509Certificate` in Java; and inspect the certificate/chain before use.
- Handle issuer selection during CA rotation, endpoint errors, permission errors, wrong mounts, and security considerations when placing CAs into a truststore.

The examples assume Vault has enabled the **PKI secrets engine at mount `pki/`** and an issuer has been created/imported. This lesson covers **reading an existing issuer certificate**, not creating a root CA, signing new certificates, or retrieving private keys.

## 2. Understanding issuers and certificate read APIs

In Vault PKI, an **issuer** is a CA entity managed by Vault to sign certificates, comprising a CA certificate and a reference to the corresponding key material. The issuer's public X.509 certificate can be distributed to verifiers. **The CA's private key is never returned from certificate read endpoints**.

Example system with two intermediate CAs in one mount:

```mermaid
flowchart TD
    A["PKI engine: pki/"] --> B["Issuer A: intermediate-2025"]
    A --> C["Issuer B: intermediate-2026"]
    A --> D["Default issuer: B"]
    B --> E["CA certificate A"]
    C --> F["CA certificate B"]
    E --> G["CA chain / trusted root"]
    F --> G
    H["Java Spring Vault"] --> I{"Select API and issuer"}
    I --> |"default"| D
    I --> |"Name or issuer ID"| B
    I --> |"Name or issuer ID"| C
```

Key distinctions:

| Concept | Contents | When used |
|---|---|---|
| **Issuer certificate** | X.509 certificate of the CA Vault uses to sign child certificates | Identifying the CA, verifying certificates, building chains |
| **Issuer reference** (`issuer_ref`) | Issuer ID, configured issuer name, or `default` | Specifying which CA to read in Vault 1.11+ |
| **CA chain** (`ca_chain`) | List of related CA certificates, potentially including the issuer and parent CAs known to Vault | Verifying certification paths or distributing the chain |
| **Default issuer** | The issuer configured as the mount's default | Applications accepting CA changes via configuration |
| **Leaf certificate** | TLS/service certificate issued via role or CSR | Serves as workload identity; **not** an issuer certificate |
| **Trust anchor** | CA trusted by clients under an independent policy | Configuring truststores; **not automatically trusted** just because it was downloaded from Vault |

**Key takeaway:** Getting the issuer certificate only **reads** the CA certificate. It does not prove the chain is trustworthy and does not replace the trust anchor approval process.

## 3. API selection table by version: decide before coding

Vault **1.11.0+** added support for managing **multiple issuers within a single PKI mount**. The new endpoints select an issuer via `issuer_ref`; legacy APIs remain to read the default issuer. On the Spring Vault side, `getIssuerCertificate(...)` was introduced in **Spring Vault 3.1**.

| Vault server | Spring Vault | Recommended read method | Constraints to keep in mind |
|---|---|---|---|
| **Pre-1.11** | Any compatible version | `GET /v1/pki/cert/ca` (JSON), `/v1/pki/ca/pem` (PEM), `/v1/pki/ca` (DER) | Default CA only; no multi-issuer `issuer_ref` API |
| **1.11 or later** | **3.1 or later** | `vaultOperations.opsForPki("pki").getIssuerCertificate(ref)` or `Encoding` overload | Reads the exact specified issuer; verify ref and mount |
| **1.11 or later** | **Older than 3.1** | `VaultOperations.read("pki/issuer/<ref>/json")` or HTTP GET PEM/DER endpoint | Vault provides the API, but the Spring library lacks typed methods |
| **1.11 or later** | Any | `GET /v1/pki/issuer/<ref>/json`, `.../pem`, `.../der` | JSON returns `certificate` and `ca_chain`; PEM/DER return encoded certificate |
| **1.11 or later** | Any | `GET /v1/pki/cert/ca` or `/v1/pki/ca/pem` | Legacy compatibility paths; always read the **default issuer** |

`<ref>` in the table is **a single path segment**, such as `default`, `intermediate-2026`, or an issuer UUID. In real URLs, replace mount `pki` with your configured Vault path, such as `pki-int`. Do not confuse the **Vault server version** with the **Spring Vault dependency version in Java**.

Endpoint selection diagram:

```mermaid
flowchart TD
    A["Verify Vault server version"] --> B{"Vault >= 1.11?"}
    B -->|"No"| C["Legacy: pki/cert/ca or pki/ca/pem"]
    B -->|"Yes"| D{"Spring Vault >= 3.1?"}
    D -->|"Yes"| E["opsForPki().getIssuerCertificate(ref)"]
    D -->|"No"| F["VaultOperations.read(.../issuer/ref/json)"]
    E --> G["Inspect certificate, ca_chain, and CA identity"]
    F --> G
    C --> G
```

Do not guess from the `spring-vault-core` artifact name alone: check the actual version in your dependency tree/build and the actual Vault server version. Consult the **Javadoc matching the exact major/minor version in use**.

## 4. Verify mount and issuer before calling the API

With an admin account in a **lab environment**, verify Vault is running and check the PKI mount:

```bash
# VAULT_ADDR and authentication are already configured for the test environment.
vault status
vault secrets list -detailed

# On Vault 1.11+ with the multi-issuer API:
vault list pki/issuers
```

`vault status` shows the **server** version and sealed/HA status. `vault secrets list -detailed` confirms `pki/` is indeed a PKI engine. Under restricted permissions/auth, admin commands may be rejected; applications only need to know the mount provided by the operations team. **Never grant administrative policies just to GET public certificates.**

Vault 1.11+ lets you list issuers via HTTP:

```bash
export VAULT_ADDR="https://vault.example.internal"

# LIST is a Vault-supported HTTP method; not a standard GET.
curl --silent --show-error --fail-with-body \
  --request LIST \
  "$VAULT_ADDR/v1/pki/issuers"
```

Abbreviated response:

```json
{
  "data": {
    "keys": [
      "00000000-1111-2222-3333-444444444444",
      "55555555-6666-7777-8888-999999999999"
    ],
    "key_info": {
      "00000000-1111-2222-3333-444444444444": {
        "issuer_name": "intermediate-2025"
      },
      "55555555-6666-7777-8888-999999999999": {
        "issuer_name": "intermediate-2026"
      }
    }
  }
}
```

The UUIDs and names above are **illustrative data only**. `issuer_ref` offers three options:

1. **`default`:** fetches whichever issuer Vault currently configures as default. Suitable if the app intentionally follows rotation configuration.
2. **Issuer name:** human-readable, e.g., `intermediate-2026`. You must know that the name exists and has not been renamed.
3. **Issuer ID:** uniquely identifies one specific issuer. Useful when inspecting or comparing a CA certificate from rotation history.

If using `default`, never assume the CA stays constant over time: operators can change the default within the same mount. If you need to pin CA identity, manage ID/fingerprint details through configuration and approved workflows while planning truststore rotation.

## 5. Reading an issuer via the Vault 1.11+ HTTP API

### 5.1. JSON: best when certificate and chain are needed

```bash
export VAULT_ADDR="https://vault.example.internal"
export PKI_MOUNT="pki"
export ISSUER_REF="intermediate-2026"

curl --silent --show-error --fail-with-body \
  "$VAULT_ADDR/v1/$PKI_MOUNT/issuer/$ISSUER_REF/json"
```

Abbreviated response structure:

```json
{
  "data": {
    "certificate": "-----BEGIN CERTIFICATE-----\nMIIB...-----END CERTIFICATE-----\n",
    "ca_chain": [
      "-----BEGIN CERTIFICATE-----\nMIIB...-----END CERTIFICATE-----\n",
      "-----BEGIN CERTIFICATE-----\nMIIC...-----END CERTIFICATE-----\n"
    ],
    "revocation_time": 0
  }
}
```

- `data.certificate` is the PEM certificate of **the selected issuer**.
- `data.ca_chain` is the list of CA certificates forming the chain Vault knows for the issuer. In intermediate/root setups, check each element and its order before exposing to clients.
- `revocation_time` reports associated revocation status; combine with validity checks, signatures, and trust policy.
- Never treat an arbitrary element of `ca_chain` as an already-trusted trust anchor on the Java host.

### 5.2. PEM: suited for TLS tools and OpenSSL

```bash
curl --silent --show-error --fail-with-body \
  "$VAULT_ADDR/v1/$PKI_MOUNT/issuer/$ISSUER_REF/pem" \
  --output issuer.pem

openssl x509 -in issuer.pem -noout \
  -subject -issuer -serial -dates -fingerprint -sha256
```

PEM is text containing a `-----BEGIN CERTIFICATE-----` block, not a private key. Do not use `openssl rsa` or private key parsers on this endpoint.

### 5.3. DER: directly suited for Java X.509 parsers

```bash
curl --silent --show-error --fail-with-body \
  "$VAULT_ADDR/v1/$PKI_MOUNT/issuer/$ISSUER_REF/der" \
  --output issuer.der

openssl x509 -inform DER -in issuer.der -noout \
  -subject -issuer -dates
```

DER is binary data. Do not read `issuer.der` with a UTF-8 text reader expecting PEM. **PEM/DER endpoints return the issuer certificate in the requested encoding; when you need the chain list and metadata, prefer JSON.**

### 5.4. Public APIs vs. administrative APIs

| Endpoint (omitting `/v1/` and mount name) | Purpose | Auth required per Vault docs |
|---|---|---|
| `issuer/:issuer_ref/json` | Issuer certificate and chain in JSON | **No** |
| `issuer/:issuer_ref/pem` | Issuer certificate in PEM | **No** |
| `issuer/:issuer_ref/der` | Issuer certificate in DER | **No** |
| `issuers` via `LIST` | List of issuer IDs and names | **No** |
| `issuer/:issuer_ref` (without `/json`) | **Admin metadata**: ID, name, key reference, usage, chain policy, etc. | **Yes** |
| `config/issuers` or updating `issuer/:issuer_ref` | Change default configuration / manage issuers | **Yes** |

Do not change `.../issuer/team-ca/json` to `.../issuer/team-ca` in regular workloads to read "more details." That is a **different API**; the application would require different ACLs and does not need admin privileges merely to fetch public certificates.

## 6. Vault pre-1.11: reading only the default CA certificate

For older Vault versions without multi-issuer support, use the legacy endpoints:

```bash
export VAULT_ADDR="https://vault-legacy.example.internal"

# JSON: certificate data of the default CA
curl --silent --show-error --fail-with-body \
  "$VAULT_ADDR/v1/pki/cert/ca"

# PEM: default CA
curl --silent --show-error --fail-with-body \
  "$VAULT_ADDR/v1/pki/ca/pem" \
  --output ca.pem

# DER: default CA
curl --silent --show-error --fail-with-body \
  "$VAULT_ADDR/v1/pki/ca" \
  --output ca.der

openssl x509 -in ca.pem -noout -subject -issuer -dates
```

**Do not call** `/pki/issuer/:issuer_ref/json` on pre-1.11 Vault; that endpoint does not exist there and typically returns a route/404 error. If an application must manage multiple CAs on an older Vault, structure separate PKI mounts or upgrade Vault per operations planning.

On Vault 1.11+, legacy endpoints remain useful for older clients, but **always select the default issuer**. Reading a specific older issuer during CA rotation requires switching to the `issuer_ref` endpoints.

## 7. Spring Vault 3.1+: using `VaultPkiOperations`

The typed API introduced in Spring Vault **3.1** is the cleanest approach when both the library and Vault server support it.

```java
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.Certificate;
import org.springframework.vault.support.VaultIssuerCertificateRequestResponse;

@Service
public class IssuerCertificateReader {

    private final VaultPkiOperations pki;

    public IssuerCertificateReader(VaultOperations vaultOperations) {
        // Must match the actual PKI mount, not a role name.
        this.pki = vaultOperations.opsForPki("pki");
    }

    public X509Certificate readIssuer(String issuerRef)
            throws CertificateException {

        // issuerRef accepts "default", an issuer name, or an issuer ID.
        Objects.requireNonNull(issuerRef, "issuerRef");

        VaultIssuerCertificateRequestResponse response =
                pki.getIssuerCertificate(issuerRef);

        Certificate payload = response.getData();
        if (payload == null) {
            throw new CertificateException("Vault returned no issuer certificate");
        }

        // Issuer's X.509 certificate, not a private key.
        X509Certificate x509 = payload.getX509Certificate();

        // Check validity of the certificate itself.
        x509.checkValidity();
        if (x509.getBasicConstraints() < 0) {
            throw new CertificateException("Returned certificate is not a CA");
        }

        return x509;
    }
}
```

`getIssuerCertificate(String)` calls the JSON API by issuer reference and maps it into `VaultIssuerCertificateRequestResponse`, which holds a `Certificate` along with CA chain data. `payload.getCertificate()` returns the certificate content; `payload.getCaChain()` (on API versions supporting it) exposes the chain.

Caller example:

```java
X509Certificate cert = issuerCertificateReader.readIssuer("default");

System.out.println("Subject: " + cert.getSubjectX500Principal());
System.out.println("Issuer : " + cert.getIssuerX500Principal());
System.out.println("NotAfter: " + cert.getNotAfter());
```

This example **extracts public certificate details**. Never print tokens or private keys. Beyond `checkValidity()` and `getBasicConstraints()`, production validation must still build a certification path to configured trust anchors, check signatures, verify KeyUsage/BasicConstraints, and check revocation status per policy. **Do not treat those two assertions alone as proof of a trusted chain.**

### 7.1. When DER is needed instead of a JSON response

The second overload returns raw bytes as a stream, fitting `CertificateFactory`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;

import org.springframework.vault.core.VaultPkiOperations;

public final class IssuerDerParser {

    private final VaultPkiOperations pki;

    public IssuerDerParser(VaultPkiOperations pki) {
        this.pki = pki;
    }

    public X509Certificate read(String issuerRef)
            throws IOException, CertificateException {

        try (InputStream der = pki.getIssuerCertificate(
                issuerRef, VaultPkiOperations.Encoding.DER)) {

            CertificateFactory factory =
                    CertificateFactory.getInstance("X.509");

            return (X509Certificate) factory.generateCertificate(der);
        }
    }
}
```

The `getIssuerCertificate(String, Encoding)` overload is also available from **Spring Vault 3.1**. The `InputStream` must be closed. This example processes **a single issuer certificate**; if you need to inspect `ca_chain`, use the JSON response and iterate over each entry in the list.

### 7.2. If the PKI mount is not `pki`

```java
VaultPkiOperations intermediatePki =
        vaultOperations.opsForPki("pki-intermediate");

var issuer = intermediatePki.getIssuerCertificate("default");
```

`pki-intermediate` is the **secrets engine mount path**; `default` is the **issuer reference**. Do not include `/v1/`, `/issuer/`, or `/json` in `opsForPki(...)`: Spring Vault constructs the request path from the mount and operation.

## 8. Older Spring Vault: using `VaultOperations.read` or an HTTP client

If the project's Spring Vault version **does not yet include** `getIssuerCertificate`, you can still read the JSON API via `VaultOperations`.

### 8.1. Vault 1.11+ with Spring Vault pre-3.1

```java
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public class LegacySpringIssuerReader {

    private final VaultOperations vault;

    public LegacySpringIssuerReader(VaultOperations vault) {
        this.vault = vault;
    }

    public String readIssuerPem(String issuerRef) {
        // issuerRef comes from trusted configuration, never arbitrary client path input.
        String path = "pki/issuer/" + issuerRef + "/json";

        VaultResponse response = vault.read(path);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Issuer certificate not found");
        }

        Map<String, Object> data = response.getData();
        Object pem = data.get("certificate");
        if (!(pem instanceof String certificatePem) ||
                !certificatePem.contains("BEGIN CERTIFICATE")) {
            throw new IllegalStateException("Invalid Vault issuer response");
        }
        return certificatePem;
    }
}
```

This snippet uses Java 16+ pattern matching for `instanceof`; on older Java versions, replace it with `instanceof String` and an explicit cast. This approach uses `VaultOperations.read(String)`, making it portable across Spring Vault versions while still depending on **whether the server supports the path**.

In production code, validate that `issuerRef` is a valid name/ID from trusted configuration or an allowlist; **never concatenate untrusted external input directly into URL paths**. Spring Vault automatically uses its configured Vault client/auth channel.

### 8.2. Vault pre-1.11 with any Spring Vault version

```java
VaultResponse response = vaultOperations.read("pki/cert/ca");

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Default CA certificate unavailable");
}

String pem = (String) response.getData().get("certificate");
```

Here, there is no way to select a different issuer by ID within the same mount via the legacy API. If only the public PEM is needed without a configured Vault client, you can use a standard HTTP client to GET `/v1/pki/ca/pem`; you must still **verify TLS for the Vault server itself**.

### 8.3. Rules for choosing APIs in multi-version codebases

Do not "try the new endpoint, and on any exception fall back to the old endpoint." A `403` policy error, `5xx` unhealthy Vault response, TLS failure, or missing issuer would be masked if you blindly fell back to `default`. Instead:

1. **At startup or deployment**, know the configured server version and mount in advance.
2. **Select one strategy**—`LEGACY_DEFAULT` or `ISSUER_REFERENCE`—from vetted configuration.
3. If both must be supported, separate the two certificate-reading implementations and test each contract.
4. Log strategy type, validated mount, and issuer ID safely; never log tokens, keys, or sensitive data.
5. Let unexpected errors surface clearly; fall back only when compatibility policy **explicitly allows** it and there is evidence the server is on the legacy branch.

## 9. Verifying certificate quality before adding to a truststore

Successfully parsing `X509Certificate` proves only that the encoding is syntactically valid. The application must also verify at least:

| Check | Why it is required |
|---|---|
| **CA identity**: Subject, Issuer, serial, SHA-256 fingerprint | Ensures you received the expected issuer, especially when `default` changes |
| **NotBefore / NotAfter** | The CA cert might not yet be valid or might be expired |
| **BasicConstraints / KeyUsage** | A certificate acting as a CA must be permitted to sign certificates under PKI policy |
| **CA chain** | An intermediate requires a path to a trust anchor trusted by the client |
| **Signature / trust anchor** | Proves the chain is anchored by an authoritative CA per organizational config |
| **Revocation policy** | Where required, check CRL/OCSP or the appropriate CA revocation management process |
| **Rotation policy** | A new issuer may be valid yet not yet rolled out into trusted systems |

Example computing a fingerprint to compare against configuration:

```java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.HexFormat;

public static String sha256Fingerprint(X509Certificate cert) throws Exception {
    byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(cert.getEncoded());
    return HexFormat.of().formatHex(digest);
}
```

`HexFormat` was added in Java 17. On older Java, use an equivalent hexadecimal formatter. **Fingerprints serve for matching**, and are trustworthy only if the expected value is distributed over a secure administrative channel. Fetching a CA certificate from a public endpoint and blindly inserting it into a truststore turns whoever controls the network path or mount config into the authority granting trust.

Do not confuse the certificate structures:

- Issuer `certificate`: the selected CA certificate.
- `ca_chain`: related CA certificates, not a private key bundle.
- Leaf certificate from `POST /pki/issue/<role>`: workload certificate, typically accompanied by on-demand key material.
- `GET /pki/issuer/:issuer_ref` (no suffix): administrative metadata; not a ready-to-import truststore.

## 10. Error handling, permissions, and monitoring

| Symptom | Likely possibilities | Investigation steps |
|---|---|---|
| `404` on `/issuer/<ref>/json` | Server is pre-1.11; issuer ref does not exist; wrong mount | Check version/mount; call `LIST /issuers` if applicable |
| `404` on `/ca/pem` | Wrong PKI mount or no default CA configured | Verify PKI mount and CA/default status |
| `403` on GET `/issuer/<ref>` | Called the **admin** API instead of public `/json`; insufficient ACL | Check exact route, `read` capability, and actual requirement |
| `403` when reading via Vault client | Proxy/gateway, namespace, token, or route blocked | Check path and auth layer; never use a root token as a workaround |
| `5xx`, timeout, connection reset | Vault sealed/unavailable, network issue, HA/failover | Retry with bounded backoff where appropriate; attach metrics and alerts |
| TLS handshake failure | JVM does not trust the **Vault server's** TLS certificate | Fix HTTP client TLS truststore; never disable TLS verification |
| JSON missing `certificate` or `ca_chain` | Wrong legacy API selected, issuer lacks chain, or malformed data | Check schema per version; validate response |
| `CertificateException` in Java | Malformed PEM/DER, truncated data, or non-X.509 payload | Check Content-Type/payload, endpoint, and encoding |
| Unexpected CA returned | `default` rotated; wrong mount or tenant/namespace | Compare issuer ID/fingerprint against approved changes |

Some public certificate APIs **do not require a Vault token**, yet still require **network access controls**, TLS protection, and controlled trust anchor distribution. Operations like `POST /issue`, `POST /sign`, issuer configuration, or key management are **separate flows** requiring workload authentication and matching policies.

For applications polling issuers periodically, track **success/failure counts**, HTTP status, latency, remaining CA validity, fingerprint change frequency, and when the system adopts a new issuer. Cache with an appropriate TTL; when using `default`, maintain an invalidation/refresh procedure for rotations. Avoid aggressive polling loops and never place tokens in URLs or logs.

## 11. Integration testing against a real Vault

Use a test Vault environment with a PKI mount and at least one issuer; never run CA-modifying tests in production. Tests should hit real endpoints and verify what mocks cannot check: routing, format, version, and identity.

JUnit 5 example with a Spring Boot test context configured with `VaultOperations`, Spring Vault 3.1+, and Vault 1.11+:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.security.cert.X509Certificate;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.Certificate;

@SpringBootTest
class IssuerCertificateIT {

    @Autowired VaultOperations vaultOperations;

    @Test
    void readsDefaultIssuerAndParsesCaCertificate() throws Exception {
        var response = vaultOperations.opsForPki("pki")
                .getIssuerCertificate("default");

        assertNotNull(response);
        Certificate payload = response.getData();
        assertNotNull(payload);
        assertTrue(payload.getCertificate().contains("BEGIN CERTIFICATE"));

        X509Certificate x509 = payload.getX509Certificate();
        x509.checkValidity();
        assertTrue(x509.getBasicConstraints() >= 0);
        assertNotNull(x509.getSubjectX500Principal());

        // If multiple issuers exist, also test specific issuer ID/name
        // and verify against the expected fingerprint from test fixtures.
    }
}
```

The test suite should expand across a matrix:

| Test | Setup | Assertion |
|---|---|---|
| **V01** — legacy | Pre-1.11 Vault or legacy API fixture | `/pki/cert/ca` or `/pki/ca/pem` returns the right default CA |
| **V02** — multi-issuer | Vault 1.11+ with two issuers | Reading by each issuer ID returns the right CA; `default` matches config |
| **V03** — formats | One valid issuer | JSON/PEM/DER yield the same certificate content once decoded |
| **V04** — CA chain | Intermediate issuer with parent CA | `ca_chain` has expected elements; verify chain against lab trust anchor |
| **V05** — rotate | Default A then switched to B in lab environment | `default` updates; reading by issuer ID A still returns A while A exists |
| **E01** — invalid ref | Non-existent issuer in mount | Fails clearly without silently falling back to another CA |
| **E02** — old/new mismatch | Call multi-issuer endpoint on legacy Vault | Fails per contract or uses pre-selected legacy strategy |
| **E03** — wrong mount | `opsForPki` targets non-PKI mount | Distinguishes 404/mount errors from certificate parsing errors |
| **S01** — ACL | Account without admin privileges | Public certificate API works per network policy; admin API is blocked |
| **S02** — trust | Valid X.509 CA fixture untrusted by organization | Parses cleanly; trust chain validation rejects per policy |

Never generate root CAs or switch `default` in tests running against a shared Vault. If testing rotation, spin up a dev/test Vault instance or dedicated PKI mount and clean up per fixture scope. CA certificates may be public, yet CA private keys must still never enter source code or test output.

## 12. Practice exercise

**Scenario:** A system runs Vault 1.12, PKI mount `pki-intermediate`, with issuers `team-2025` and `team-2026`. A Java application uses Spring Vault 3.2 and must read the exact older issuer to compare its fingerprint before completing a rotation.

1. Write the appropriate HTTP API endpoint to retrieve **issuer `team-2025` as JSON**. Why does `/pki-intermediate/cert/ca` fail to satisfy the requirement?
2. Write the Java call using `VaultOperations` and `getIssuerCertificate` for issuer `team-2025`.
3. Explain how to read `data.certificate` and `data.ca_chain` without assuming certificates in the chain are automatically trustworthy.
4. If `getIssuerCertificate("team-2025")` fails with `404`, what should you inspect before modifying code?
5. An older application uses Spring Vault 3.0 while the Vault server is still 1.12: which alternative API should you pick? Should it automatically fall back to default when a specific issuer does not exist?

**Hints:** (1) `GET /v1/pki-intermediate/issuer/team-2025/json`; the legacy route only returns default. (2) `vaultOperations.opsForPki("pki-intermediate").getIssuerCertificate("team-2025")`. (3) Parse each X.509, check validity/signatures, and match against approved trust anchors. (4) Check mount, issuer name/ID, server version, and exact path. (5) `VaultOperations.read("pki-intermediate/issuer/team-2025/json")`; do not automatically fall back to default when the original request targets a specific issuer.

## 13. Official references for version comparison

- [HashiCorp Vault PKI HTTP API — Notice about multi-issuer, List issuers, Read issuer certificate](https://developer.hashicorp.com/vault/api-docs/secret/pki): defines JSON/PEM/DER endpoints, `issuer_ref`, legacy endpoints, and the difference between reading public certificates and reading administrative metadata.
- [HashiCorp Vault — PKI considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations): how to structure CAs, rotation, multi-issuer setups, chains, and CRLs.
- [Spring Vault — `VaultPkiOperations` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html): `getIssuerCertificate` overloads (Since: 3.1) and return types.
- [Spring Vault — `VaultTemplate` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html): `opsForPki()`, `opsForPki(String)`, and `read(String)`.
- [Spring Vault — `VaultIssuerCertificateRequestResponse` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultIssuerCertificateRequestResponse.html): typed response data.
- [Spring Vault — `Certificate` Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Certificate.html): PEM, `getX509Certificate()`, and CA chain.

**Remember:** verify **both versions independently** (Vault server and Spring Vault), choose the right **PKI mount** and **issuer reference**, and only then select the API. With Vault 1.11+ and Spring Vault 3.1+, `getIssuerCertificate(ref)` is the typed reader; in older environments, the default CA endpoint or `VaultOperations.read(...)` must be chosen deliberately.
