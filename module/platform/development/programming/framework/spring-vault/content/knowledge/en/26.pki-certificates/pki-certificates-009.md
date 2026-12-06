# Distinguishing Certificate Validity from a Secret Lease in Spring Vault

## 1. Why must these two lifecycles be distinguished?

In a Java system using **SPRING_VAULT** and HashiCorp Vault, an application may simultaneously request a TLS certificate from the **PKI secrets engine** and database credentials from the **database secrets engine**. Both can be requested with a Time-To-Live (TTL), yet the two resource types follow distinct mechanisms.

- **An X.509 certificate** carries its validity window *inside the certificate itself*, via **`notBefore`** and **`notAfter`**. Extending usage normally requires **issuing a new certificate**.
- **A leased dynamic secret** is a Vault-managed secret carrying **`lease_id`**, **`lease_duration`**, and **`renewable`** status. When the backend supports it, the client can **renew the lease** to keep the existing credential active longer; **revoking the lease** asks Vault to revoke the underlying resource.
- **A Vault token** used to authenticate API calls has its own TTL/lifecycle. Renewing the token does not extend the expiration of an X.509 certificate you already hold.

This is foundational knowledge for implementing PKI, workload authentication, Vault authorization, token and lease management, error handling, monitoring, and integration testing in Spring Vault.

**Goal:** know which exact fields to inspect to tell whether a certificate is still valid, whether a secret lease is still alive, and when to **renew**, **reissue**, **rotate**, or **revoke**.

## 2. Three separate "clocks"

| Resource | Governing timestamps | Who enforces? | How to maintain |
| --- | --- | --- | --- |
| **X.509 certificate** | `notBefore` / `notAfter` inside the certificate, plus trust chain and revocation checks | TLS/mTLS peer verifier or certificate validator | **Reissue** / sign a new CSR and install the new certificate; you cannot edit dates on a signed cert |
| **Dynamic secret lease** | Issue time + `lease_duration`, `renewable`, and secrets engine max TTL rules | Vault and the target system managed by the secrets engine | **Renew lease** if allowed, or fetch new credentials; **revoke** when needed |
| **Workload Vault token** | TTL, renewability, token/auth method limits | Vault when authenticating requests | Renew or re-login per auth method, such as Kubernetes auth or AppRole |

A certificate can have 20 hours of validity left while the Vault token used to request it has already expired. Conversely, the token can be alive while the certificate installed on the server has expired. Never substitute a token or lease lifetime for `notAfter`.

### 2.1. "Unexpired" does not mean "accepted"

A certificate satisfying `notBefore ≤ current time < notAfter` meets only the **time condition**. The TLS verifier still checks the signature and trusted CA chain, hostname/SAN, key usage/EKU, algorithm policies, and, where applicable, revocation status via CRL/OCSP. An unexpired certificate that has been revoked or is untrusted can still be rejected.

## 3. How is a PKI certificate's validity determined?

When an application submits a CSR to Vault via `pki/sign/:role` or asks Vault to generate keys and a certificate via `pki/issue/:role`, the PKI engine issues a signed certificate. The certificate contains key X.509 fields:

| X.509 field | Meaning | Illustrative example |
| --- | --- | --- |
| `notBefore` | Start of validity | 2026-12-01 00:00 UTC |
| `notAfter` | End of validity | 2026-12-02 00:00 UTC |
| `subject` and `subjectAltName` | Subject and certified DNS/IP identities | `api.internal.example` |
| `serialNumber` | Issuer-assigned certificate identifier used for revocation/lookup | Certificate serial number |
| `issuer` | CA that signed the certificate | Internal CA |

When requesting a certificate, a client can suggest a `ttl`, such as `24h`. Actual lifetime also depends on PKI role configuration, mount TTL caps, remaining CA/issuer validity, and active Vault policy. **Never assume the requested `ttl` equals the final validity duration.** Read `notBefore` and `notAfter` from the received certificate; the PKI response may also include an `expiration` field for operational convenience.

Note: on systems configured with backdated start times or clock skew tolerances, `notBefore` may be slightly earlier than issuance time. Thus never treat "API call time + TTL" as an absolute source of truth.

### 3.1. Common PKI endpoints

| Vault endpoint | Role | Key points |
| --- | --- | --- |
| `POST pki/issue/:role` | Vault generates private key and certificate per role | Response may include the **private key**; protect like a high-privilege credential |
| `POST pki/sign/:role` | Vault signs a client-generated CSR | Private key stays on the client; suitable when private keys must not leave or come from Vault |
| `POST pki/revoke` | Requests revocation by certificate serial | Requires appropriate scoped/admin permission; updates revocation distribution mechanisms |
| `GET pki/cert/:serial` | Retrieves stored certificate details from the PKI engine when applicable | Not a certificate renewal operation |

The paths above assume the PKI engine is mounted at `pki/`. If a deployment uses multiple mounts/issuers, paths and roles must match accordingly.

## 4. What is a dynamic secret lease?

A **lease** represents permission to use a Vault-issued secret/resource for a bounded duration. For example, requesting `database/creds/reporting` can create a short-lived database account. Responses typically contain metadata such as:

```json
{
  "lease_id": "database/creds/reporting/<LEASE_ID>",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "<DYNAMIC_USERNAME>",
    "password": "<REDACTED>"
  }
}
```

This example shows `lease_duration=3600` seconds (1 hour), which is not fixed across all backends. In practice, check token permissions, backend configuration, and max TTL limits:

- **Renew:** the client calls the lease management endpoint (or uses Spring Vault's lifecycle manager) to extend the lifetime of *the same credential*. Vault may reject renewal if the lease is non-renewable, the token lacks permission, or max TTL is reached.
- **Revoke:** Vault instructs the backend to invalidate the credential/resource. For dynamic database credentials, this typically revokes/drops the Vault-created account.
- **Expire:** when a lease expires, Vault manages resource cleanup via the backend's mechanism; how and when the target system reflects that state can depend on open connections, retries, and configuration.

Merely seeing lease metadata in an API response does not mean **a PKI certificate will be "renewed in place."** If a specific API version attaches a lease to a certificate, that remains a Vault-tracked resource lifecycle; it does not alter the `notAfter` value signed into the certificate itself by the CA. Availability of renew/revoke must be verified for the specific secrets engine and API in use.

### 4.1. Renewing a lease vs. reissuing a secret

| Operation | Dynamic database secret | PKI certificate |
| --- | --- | --- |
| **Renew** | Can extend lease when `renewable=true` and backend allows | Does not extend `notAfter` of an already-signed certificate |
| **Reissue** | Request new credential when old lease cannot be extended | Request a new certificate via CSR or issue API; receives new serial, validity, and signature |
| **Revoke** | Revoke lease to disable backend credential | Revoke **certificate serial** via PKI workflow and distribute CRL/OCSP |
| **Rotation** | Swap credential/secret on a schedule | Periodically replace certificate, and optionally keypair and chain |

**Important:** Revoking or expiring an application's Vault token does not revoke the TLS certificates that application previously received. A certificate is a signed X.509 object that peers may continue accepting until expiration or rejection via trust/revocation controls.

## 5. Example of three independent timelines

Suppose at 09:00 UTC a Java service:

1. Logs into Vault and obtains a token with a **30-minute** TTL.
2. Fetches a dynamic database credential with a **60-minute** lease.
3. Uses Vault PKI to sign an mTLS certificate valid for **24 hours**.

<code>09:00</code> is an *illustrative* start time, assuming no renewal or early revocation:

```text
09:00               09:30             10:00                         09:00 next day
│                     │                 │                                      │
├── Vault Token ──────┤                 │                                      │
├──────── DB Lease ─────────────────────┤                                      │
├───────────────────── mTLS Certificate ───────────────────────────────────────┤
│                     │                 │                                      │
Fetch all three      Token TTL ends    Lease TTL ends                        Cert notAfter
```

At **09:40**, the initial token has expired; the application needs re-authentication to call Vault. In the example, the database lease is still valid, and the mTLS certificate can still be accepted by peers since `notAfter` has not arrived if other TLS checks pass.

At **10:10**, the database lease has expired unless renewed; you must not infer that the TLS certificate also expired. Conversely, when a certificate expires at 09:00 the next day, renewing the database lease or Vault token does not alter X.509 validation outcomes.

Therefore, systems must store and monitor **three separate states**. Never collapse them into a single `expiresAt` field for every resource type.

## 6. Hands-on with the Vault CLI: inspecting the right fields

Assume an administrator has enabled and configured `pki/`, role `web-server` allowing signing for `api.internal.example`, and a valid CA/issuer. Generate the CSR and private key **on the application or appropriate key-management host**; then submit the CSR to Vault:

```bash
# This issues a new certificate; the role and CSR must already exist.
vault write -format=json pki/sign/web-server \
  csr=@server.csr \
  ttl=24h
```

The PKI response typically contains `data` fields such as `certificate`, `issuing_ca`, `serial_number`, and `expiration`. Do not confuse `expiration` with Vault's generic lease-management metadata. You can save the PEM to a file only in a protected environment and inspect the X.509 fields directly:

```bash
openssl x509 -in server.crt -noout -dates -serial -subject -issuer
```

OpenSSL prints the start and end dates of **the actual certificate**. TLS validation depends on system clocks, trust stores, chains, and the verifier's policies.

For a leased dynamic secret, an operator can inspect lease metadata via the Vault CLI and check `renewable` before renewing:

```bash
# Syntax example only: use an actual issued lease_id.
vault lease lookup "database/creds/reporting/<LEASE_ID>"

# Run only if renewable, policy, and max lifetime allow.
vault lease renew "database/creds/reporting/<LEASE_ID>"
```

The commands above **are not commands to renew an X.509 certificate**. Never speculatively run `vault lease renew` merely because you received a certificate from the PKI engine.

## 7. Spring Vault: checking exact certificate expiration

A Java application can use `VaultTemplate` to call `pki/sign/:role` to sign a CSR created from a safely stored private key. The Java 17+ example below extracts the PEM certificate from the response and parses the X.509 certificate using standard Java APIs.

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.security.cert.CertificateException;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class PkiCertificateService {
    private static final String SIGN_PATH = "pki/sign/web-server";
    private static final Duration RENEWAL_WINDOW = Duration.ofHours(6);

    private final VaultTemplate vaultTemplate;
    private final Clock clock;

    @Autowired
    public PkiCertificateService(VaultTemplate vaultTemplate) {
        this(vaultTemplate, Clock.systemUTC());
    }

    // Allows injecting Clock.fixed(...) in unit tests.
    PkiCertificateService(VaultTemplate vaultTemplate, Clock clock) {
        this.vaultTemplate = vaultTemplate;
        this.clock = clock;
    }

    public record CertificateInfo(
            String certificatePem,
            String serialHex,
            Instant notBefore,
            Instant notAfter,
            boolean reissueSoon
    ) {}

    public CertificateInfo signCsr(String csrPem)
            throws CertificateException {
        VaultResponse response = vaultTemplate.write(
                SIGN_PATH,
                Map.of("csr", csrPem, "ttl", "24h")
        );
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Empty PKI response");
        }

        Object pemValue = response.getData().get("certificate");
        if (!(pemValue instanceof String pem) || pem.isBlank()) {
            throw new IllegalStateException("Missing PKI certificate");
        }

        CertificateFactory factory =
                CertificateFactory.getInstance("X.509");
        X509Certificate certificate = (X509Certificate)
                factory.generateCertificate(new ByteArrayInputStream(
                        pem.getBytes(StandardCharsets.US_ASCII)
                ));

        Instant notBefore = certificate.getNotBefore().toInstant();
        Instant notAfter = certificate.getNotAfter().toInstant();
        Instant now = clock.instant();
        boolean reissueSoon =
                !notAfter.isAfter(now.plus(RENEWAL_WINDOW));

        return new CertificateInfo(
                pem,
                certificate.getSerialNumber().toString(16),
                notBefore,
                notAfter,
                reissueSoon
        );
    }
}
```

In this example:

- `VaultTemplate.write(...)` invokes the PKI engine. Vault enforces the workload policy when signing the CSR.
- `CertificateFactory` reads **`notBefore` and `notAfter` from the PEM certificate**. This is the data to schedule reissuance against, rather than relying on `lease_duration` from the response.
- `reissueSoon` signals that a new certificate should be prepared at least 6 hours before `notAfter` in this example; choose the buffer based on actual TTL, issuance latency, Vault availability, and rollout duration.
- This example focuses on **time-validity inspection**. Production code must also verify CSR/keypair matching, SANs, EKU, CA chain, trust store, policy compliance, and safe keystore/TLS context swapping. The private key created prior to CSR signing must remain secret; this snippet does not manage it.

For leased credentials, Spring Vault provides session/secret lifecycle mechanisms to renew or rotate depending on resource type; exact configuration must match the secrets engine and library version. For PKI certificates, implement a **reissuance and replacement schedule** based on `notAfter`, with pre-expiry alerts, rather than assuming a lease-renewal listener automatically updates installed certificates.

### 7.1. Least-privilege permissions for PKI

If a workload only needs to **sign CSRs under role** `web-server`, the HCL policy can be scoped as follows:

```hcl
path "pki/sign/web-server" {
  capabilities = ["update"]
}
```

Do not add administrative rights on `pki/roles/*`, `pki/config/*`, or `pki/revoke` to a service meant solely for issuance. Authenticate to Vault via Kubernetes auth, AppRole, or a workload-scoped method; never embed a root token in code or committed configuration. Managing **Vault token** TTL/renewal is an independent process from TLS certificate reissuance.

## 8. Operational workflow for reissuance and revocation

### 8.1. When a certificate nears expiration: reissue and replace

1. Measure remaining lifetime from the stored `notAfter` or by reading the active keystore.
2. Ahead of the alert threshold, generate a **new keypair and CSR** if policy requires private key rotation, or create a valid CSR per active policy.
3. The workload authenticates to Vault and calls `pki/sign/:role`. Verify SANs, issuer/chain, EKU, algorithm, and validity dates of the new certificate.
4. Pair the new certificate with the right private key in the keystore/TLS context; apply updates safely with rollback capability.
5. Reload the TLS context or perform a rolling restart so new endpoints serve the new certificate. Verify mTLS end-to-end and monitor handshake errors.
6. Maintain a suitable overlap window so active connections drain; once complete, retire old certificates/private keys per policy. Revoke the old certificate when an appropriate revocation reason/strategy applies.

```mermaid
flowchart TD
    A[Read X.509 notAfter] --> B{Sufficient time left?}
    B -->|Yes| C[Continue monitoring]
    B -->|Expiring soon| D[Generate CSR and call Vault PKI sign]
    D --> E[Verify certificate and CA chain]
    E --> F[Swap keystore or TLS context]
    F --> G[Verify TLS/mTLS and monitor]
    G --> C
```

There is no valid way to "edit `notAfter`" on an already-signed certificate: altering that field invalidates the digital signature. Certificate reissuance scheduling is a dedicated operational responsibility.

### 8.2. When a private key is suspected compromised: revoke

If a private key is compromised, waiting for `notAfter` is insufficient. Administrators/PKI owners can revoke the certificate serial via Vault PKI, publish CRL/OCSP per configuration, and ensure relying parties **actively verify** revocation status. CRL/OCSP propagation incurs lag; a client that skips revocation checking may continue accepting a revoked certificate until its expiration date.

If a workload's Vault token is compromised, handle the token/session and Vault access permissions. If a database credential is compromised, handle the backend's **lease/credential**. All three incidents can occur simultaneously, yet their response workflows are not interchangeable.

## 9. Common errors and monitoring

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| TLS handshake reports certificate expired | Certificate `notAfter` has passed | Reissue, roll out new certificate, check system clocks |
| Certificate not yet valid | `notBefore` is in the future or clock skew | Check time/NTP and X.509 validity window |
| Vault PKI returns 403 | Token expired or lacks permission on the role | Check workload auth and `pki/sign/:role` policy |
| Vault PKI rejects TTL/SAN | TTL exceeds configuration or name disallowed by role | Adjust request to conform to policy; do not loosen controls to bypass checks |
| Database credential suddenly fails | Lease expired/revoked or backend rejected it | Check `lease_id`, renewal policy, replace credential and reconnect |
| Certificate still works after token expires | Token TTL is independent of certificate lifetime | Expected behavior; monitor certificates and tokens separately |
| Certificate has future `notAfter` but is rejected | Trust chain, SAN/EKU, or revocation check failed | Inspect full chain and validation policy, not just expiration date |
| Certificate revoked yet some clients still connect | Clients skip checking or hold stale CRL/OCSP | Audit revocation distribution and verifier configuration |

Monitor at least:

- **`certificate_seconds_until_expiry`**: computed from `notAfter` of each certificate actively served by the application; alert across tiered thresholds accounting for rollout time.
- **Remaining lease lifetime** and renewal failure rate: per dynamic secrets engine and credential; prevent lease expiry from breaking database connections.
- **Token TTL and auth errors**: catch workloads unable to mint new certificates when reissuance is due.
- **PKI issuance errors and TLS handshake failures**: separate policy errors, network issues, chain errors, and certificate expiration errors.

Never log or emit metrics containing private keys, Vault tokens, passwords, secret workload PEMs, or sensitive data. Public certificates can be inspected to extract expiration dates, serials, issuers, and fingerprints, though metadata should still be governed if it reveals internal system identities.

## 10. Integration testing and practice scenarios

In an isolated test environment, use Vault dev/Testcontainers with a dedicated test PKI engine and role. Key test cases:

1. **Actual TTL:** request `ttl=24h`, sign CSR, and read `notBefore/notAfter` via `CertificateFactory`; inspect actual dates instead of assuming exactly 24 hours.
2. **Token expires before cert:** issue a cert using a short-lived token and let the token expire; confirm reading/validating the X.509 cert does not depend on the token. Confirm subsequent Vault API calls require re-authentication.
3. **Lease expires before cert:** issue a short-lease dynamic database credential and a longer-lived PKI cert. Observe the DB credential and X.509 cert across two independent timelines.
4. **Renew lease:** use a secret type with `renewable=true`, renew before expiration, and confirm its TTL updates; do not expect the PKI certificate's `notAfter` to change.
5. **Reissue:** use `Clock.fixed(...)` or clock injection to simulate approaching expiration, trigger new certificate issuance, install it, and verify a handshake against a test trust store.
6. **Revoke:** revoke a serial in the test environment and verify CRL/OCSP status plus behavior of a client with revocation checks enabled; never assume all TLS clients check by default.
7. **Vault failures:** simulate 403 tokens, PKI 5xx/timeouts, and invalid CSRs. The application must preserve safe state, alert, and retry responsibly without silently bypassing TLS validation.

### Self-check questions

**Scenario A:** Vault issues a certificate with `notAfter` at 18:00. At 17:00, the application renews a database credential lease for another 12 hours. Will the certificate remain valid after 18:00?

**Answer:** No. Renewing a database lease does not alter the signature or `notAfter` of the certificate. You must reissue and install a new certificate before expiry.

**Scenario B:** A certificate has two days of validity remaining, yet its serial was revoked. Can you conclude every TLS client will reject it immediately?

**Answer:** No. Rejection depends on whether clients actively check revocation and fetch fresh CRL/OCSP state. Relying-party behavior must be configured, tested, and monitored.

**Scenario C:** A service's Vault token expires right after its certificate is issued. Can peers still accept that certificate?

**Answer:** Yes, if the certificate is within validity and passes all other TLS checks. Token expiration restricts **subsequent API calls to Vault**; it does not alter already-issued X.509 certificates.

## 11. Key takeaways

**PKI certificates follow X.509 validity; dynamic secrets follow leases; workloads follow token TTL.** These are three distinct mechanisms and can expire at three different times.

- Use **`notBefore/notAfter` inside the certificate** to schedule **reissuance/rotation** and monitor TLS.
- Use **`lease_id/lease_duration/renewable`** to manage **renew/revoke** for dynamic secrets where the backend supports them.
- Use the **Vault token** lifecycle to ensure the Spring Vault application retains permission to call Vault when it needs to issue certificates or fetch secrets.
- Use **PKI revocation + CRL/OCSP checking** when invalidating a certificate early, while recognizing each TLS client's constraints.
- Never infer the validity of one resource type solely from the TTL or lease of another.
