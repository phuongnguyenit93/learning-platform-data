# Issuing a Test Certificate and Replacing It Before Expiration

## 1. Goals of This Integrated Practice

In the **SPRING_VAULT** module, our Java application already knows how to reach HashiCorp Vault via `VaultTemplate`/`VaultOperations`, log in using workload identity, and restrict privileges with Vault ACLs. This exercise brings those skills together into a concrete workflow: **the application obtains a TLS certificate from Vault PKI, validates it, tracks its expiration, and issues a replacement certificate early enough to swap the active serving certificate**.

Suppose a test service named `orders-api` serves HTTPS on `orders.lab.example.test`. Rather than using a manually issued static certificate/private key pair across every deployment:

1. An operator prepares the Vault PKI engine, a test CA, and a role allowing certificates only for that domain.
2. The workload authenticates to Vault using a token or auth method granted **issue** permission on that role.
3. Spring Vault calls `VaultPkiOperations.issueCertificate(...)`, receiving a new certificate and corresponding private key.
4. The application validates the `X509Certificate`, specifically `NotBefore`, `NotAfter`, DNS SANs, EKU, and trust chain.
5. A TLS management component tracks the active certificate; before reaching `NotAfter`, it requests a new certificate, validates it, and **swaps the TLS identity**.
6. The application tests a new HTTPS handshake using the replacement certificate, monitors outcomes, and handles the old certificate per policy.

**Expected proof:** two issuances produce distinct serial numbers; the new certificate is valid and trusted by clients; new TLS connections present the replacement certificate prior to the old one expiring; and zero private keys appear in logs or unprotected files.

> All domains, tokens, TTLs, and CAs here are **test values**. Never use a dev CA as a trust anchor in production.

## 2. Distinguishing Certificate Re-Issuance, Lease Renewal, and CA Rotation

Before writing code, align on three distinct concepts that are not synonymous.

| Action | Target | Behavior | Replaces leaf private key? |
|---|---|---|---|
| **Re-issue / leaf certificate rotation** | `orders-api` certificate | Sends a new PKI `issue` request and adopts the new bundle | Yes, when Vault generates a fresh key pair per role config |
| **Renew Vault token** | Token used to call Vault | Extends or refreshes the app's Vault login session | No |
| **Renew/revoke secret lease** | Vault-managed lease | Extends or revokes backend-backed resources | Does not automatically mint a new TLS certificate |
| **Rotate CA/issuer** | Signing CA key/certificate | Changes trust anchor, issuer, and potentially CA chain | Not a routine per-leaf operation |

When a TLS certificate nears expiration, **never directly alter `NotAfter`**, and do not merely renew the Vault token. A signed X.509 certificate cannot have its validity modified while keeping its signature valid. You must issue a new CA-signed certificate and swap the application's TLS material.

Vault PKI can be configured with `generate_lease=false`, which is common for leaf certificates to avoid lease storage and management overhead. Therefore **never rely on `lease_duration` or `lease_renewable` to judge whether a certificate is still valid**. Always read `NotAfter` from the actual X.509 certificate. When a leaf must be revoked, use its serial number and the PKI revoke API under proper permissions; do not confuse it with `sys/leases/revoke` when the role issues no leases.

Also note that **issuing a new certificate does not automatically revoke the old certificate**. The old certificate generally remains acceptable until it expires or is revoked with appropriate revocation checks enabled.

## 3. Deployment Architecture and Responsibility Boundaries

~~~mermaid
sequenceDiagram
    participant O as Vault operator
    participant V as Vault PKI
    participant A as Java orders-api
    participant T as TLS runtime
    participant C as HTTPS client

    O->>V: Create test CA + orders-server role + Vault ACL
    A->>V: Authenticate with workload identity
    A->>V: POST pki-lab/issue/orders-server
    V-->>A: CertificateBundle #1 + private key #1
    A->>A: Validate X.509, SAN, EKU, trust chain
    A->>T: Install TLS identity #1
    C->>T: Handshake checking hostname and trust
    T-->>C: HTTPS succeeds
    Note over A,T: Safely ahead of NotAfter
    A->>V: POST issue for same role, fresh request
    V-->>A: CertificateBundle #2 + private key #2
    A->>A: Validate new certificate and private key
    A->>T: Stage, probe handshake, switch to identity #2
    C->>T: New TLS handshake
    T-->>C: Sees serial #2, TLS valid
    A->>A: Record #1 retired from serving
    Note over A,V: Revoke #1 if policy requires after safe cutover
~~~

| Component | Responsibility |
|---|---|
| Vault operator | Provisions CA/issuer and PKI role, configures allowed domains, TTL, issuer, policies, and trust |
| Workload auth / `SessionManager` | Obtains an issue-authorized token and manages token lifecycle for ongoing Vault calls |
| `VaultPkiOperations` | Sends certificate issuance requests to the role, returning `VaultCertificateResponse` |
| Validator | Verifies validity window, hostname/SANs, TLS EKU, CA chain, and private key match |
| Rotation coordinator | Schedules/coordinates re-issuance, prevents duplicate issuance, handles backoff and failures |
| TLS runtime adapter | Installs the new identity into the HTTP server, service mesh, ingress, or outbound TLS client |
| Client/truststore | Verifies CA chain, hostname, and revocation as configured |
| Monitoring | Alerts on remaining hours/days, issue/activate/handshake failure rates, and logs redacted request IDs |

**Spring Vault does not automatically swap certificates inside embedded Tomcat, Jetty, Netty, Envoy, or a JDBC client just because `issueCertificate` returned a new bundle.** Installing into the TLS runtime requires a dedicated adapter or a verified, tested framework/proxy hot-reload mechanism.

## 4. Preparing the Test Environment

A lab environment needs:

- A dev Vault server or Testcontainers `VaultContainer`, separate from production Vault.
- An operator account/token strictly for seeding fixtures.
- A workload token allowed only to issue against one role, or Kubernetes/AppRole auth properly wired in the test environment.
- Java 17+ and a project-managed Spring Vault version.
- `openssl` and, if running the shell snippets, `jq`.
- A test HTTPS endpoint supporting TLS identity replacement, or a dedicated test TLS listener.
- The CA certificate stored in a **lab-specific** truststore.

Names used in this lesson:

| Setting | Lab value |
|---|---|
| PKI mount | `pki-lab/` |
| PKI role | `orders-server` |
| Common Name / DNS SAN | `orders.lab.example.test` |
| Client-verified hostname | `orders.lab.example.test` |
| CA | `Spring Vault Lab Root CA` |
| Requested leaf lifetime | `15m` |
| Leaf TTL ceiling | `45m` |
| Rotation lead time | `5m` before `NotAfter` |
| Demo root CA lifetime | `72h` |

`15m` gives an easily observable lifecycle in the lab. In automated tests, **never wait 10 real minutes using `Thread.sleep`**; isolate the rotation decision into a pure function taking an injected `Clock`, while invoking the issuance flow directly in tests.

## 5. Step 1 — Building the PKI Test CA and Role with Vault CLI

Run using an **operator identity** on the dev/test Vault. Examples target a Linux/macOS shell; configure `VAULT_ADDR` and authenticate with an appropriate test credential beforehand.

~~~bash
# Enable only on dev/test Vault; never re-run on an existing mount.
vault secrets enable -path=pki-lab -max-lease-ttl=72h pki

# Internal self-signed CA for fixture setup; NEVER generate a demo root CA
# in production or distribute its trust widely.
vault write pki-lab/root/generate/internal \
  common_name="Spring Vault Lab Root CA" \
  key_type=rsa \
  key_bits=2048 \
  ttl=72h

# Issue only for subdomains of lab.example.test.
vault write pki-lab/roles/orders-server \
  allowed_domains="lab.example.test" \
  allow_subdomains=true \
  allow_bare_domains=false \
  allow_wildcard_certificates=false \
  allow_ip_sans=false \
  server_flag=true \
  client_flag=false \
  key_type=rsa \
  key_bits=2048 \
  ttl=15m \
  max_ttl=45m \
  generate_lease=false

vault read pki-lab/roles/orders-server
~~~

Notes:

1. `allowed_domains` combined with `allow_subdomains=true` permits `orders.lab.example.test`, while `allow_bare_domains=false` forbids requesting a certificate for CN `lab.example.test`. Block wildcards and IP SANs according to least-privilege goals.
2. `ttl` is the role's default; `max_ttl` caps requests alongside mount/system TTLs and the issuer's remaining lifetime. **Never assume a certificate will be exactly 900 seconds solely from the request**: inspect actual `NotBefore`/`NotAfter`.
3. Server TLS roles use `server_flag=true` and `client_flag=false`. Inspect Extended Key Usage on the issued certificate; your system policy may require specific key usages.
4. A root CA on a dev Vault instance is strictly a fixture. Production typically requires offline roots, intermediate CAs, HSM/KMS backing, issuer rotation, AIA/CDP/CRL/OCSP, and formal governance.
5. When multiple issuers share a mount, ensure the role and default issuer are aligned. Never let changing a default issuer place new certificates on a chain clients do not yet trust.

### Checking the CA and Trust Anchor

Fetch **only the public certificate** of the CA via an operator-permitted endpoint and add it to the test truststore. A CA certificate is public data, though its origin and fingerprint must still be verified.

~~~bash
# Contains ONLY the public CA certificate; lab example.
vault read -field=certificate pki-lab/cert/ca > lab-root-ca.pem

# Inspect public attributes; never access the root private key.
openssl x509 -in lab-root-ca.pem \
  -noout -subject -issuer -serial -dates -fingerprint -sha256
~~~

In multi-issuer setups, the public certificate path may vary; use the issuer endpoint matching your Vault version. Most importantly, **the client truststore must hold the exact approved CA**—never enable `trustAll` or disable hostname verification to force tests to pass.

## 6. Step 2 — Creating a Least-Privilege Policy for the Workload

The `orders-api` workload does not need permission to create CAs, read issuer private keys, edit PKI roles, or revoke another service's certificates. To request certificates, its Vault ACL only needs permission to submit requests to the specific role's issue endpoint.

~~~hcl
# orders-tls-issue.hcl
path "pki-lab/issue/orders-server" {
  capabilities = ["update"]
}
~~~

Create the policy as operator:

~~~bash
vault policy write orders-tls-issue orders-tls-issue.hcl
vault policy read orders-tls-issue
~~~

With Kubernetes auth or AppRole in production, **attach this policy to the workload's Vault auth role** and log in with the real identity. In an isolated lab, you may mint a scoped test token:

~~~bash
# Short-lived token, strictly for dev/test Vault.
# Never print tokens to CI logs; capture -format=json output
# in secure test fixture memory instead.
vault token create \
  -policy=orders-tls-issue \
  -no-default-policy \
  -ttl=1h
~~~

This command prints the token to the terminal, so **run it only in a private, unlogged lab**. In CI, capture output programmatically without echoing the token. Never commit tokens into `application.yml` or test reports.

Verify boundaries using the workload token:

~~~bash
vault token capabilities pki-lab/issue/orders-server
vault token capabilities pki-lab/roles/orders-server
vault token capabilities pki-lab/root/generate/internal
vault token capabilities pki-lab/revoke
~~~

With the right workload policy, `issue` reports `update`, while role/CA/revoke management paths are denied. Run these checks with the **actual workload token**, not the operator token, to prove ACL enforcement.

## 7. Step 3 — Initial Certificate Issuance

Authenticated as the workload identity, submit a request:

~~~bash
vault write pki-lab/issue/orders-server \
  common_name="orders.lab.example.test" \
  alt_names="orders.lab.example.test" \
  ttl="15m"
~~~

The response typically contains these key fields:

| Field | Role |
|---|---|
| `certificate` | PEM-encoded X.509 leaf certificate |
| `private_key` | **Sensitive private key** matching the leaf's public key |
| `private_key_type` | Key type info, depending on plugin/version |
| `issuing_ca` | Signing CA certificate |
| `ca_chain` | CA chain if returned by the engine |
| `serial_number` | Issued certificate identifier; useful for logs and revocation |
| `expiration` | Expiration timestamp in response data, though verify against X.509 |
| `lease_id` / `lease_duration` | May carry no renewal mechanism when `generate_lease=false` |

**Default `vault write` prints `private_key` to stdout.** In a real lab, write JSON output to a tightly restricted directory and never expose it in CI logs:

~~~bash
# Linux/macOS test shell: directory readable only by current user.
umask 077
mkdir -p ./lab-pki-private

# File contains private_key: never commit or attach to tickets/logs.
vault write -format=json pki-lab/issue/orders-server \
  common_name="orders.lab.example.test" \
  alt_names="orders.lab.example.test" \
  ttl="15m" > ./lab-pki-private/issued-01.json
~~~

This command **issues a brand-new certificate** rather than displaying the previous one. Every successful `issue` call creates a new leaf/key, so cap CI calls and avoid unconditional retries.

Extract **only the public certificate** for inspection:

~~~bash
jq -r '.data.certificate' ./lab-pki-private/issued-01.json \
  | openssl x509 -noout -subject -issuer -serial -dates \
      -ext subjectAltName,extendedKeyUsage
~~~

Adjust `openssl` flags per version and supported `-ext` options. Inspect extensions explicitly rather than guessing from Subject CN. **TLS hostname verification depends on matching DNS SANs**, not merely the Common Name string.

## 8. Step 4 — Issuing Certificates with Spring Vault

Spring Vault provides `VaultPkiOperations`, `VaultCertificateRequest`, `VaultCertificateResponse`, and `CertificateBundle`. The typed API avoids manually parsing raw JSON fields and private key formats.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;
import org.springframework.vault.support.VaultCertificateResponse;

public final class OrdersTlsCertificateIssuer {

    private static final String EXPECTED_DNS =
            "orders.lab.example.test";

    private final VaultPkiOperations pki;

    public OrdersTlsCertificateIssuer(VaultOperations vault) {
        Objects.requireNonNull(vault, "vault");
        this.pki = vault.opsForPki("pki-lab");
    }

    public CertificateBundle issueFreshBundle() {
        VaultCertificateRequest request =
            VaultCertificateRequest.builder()
                .commonName(EXPECTED_DNS)
                .altNames(List.of(EXPECTED_DNS))
                .ttl(Duration.ofMinutes(15))
                .format("pem")
                .build();

        VaultCertificateResponse response =
            pki.issueCertificate("orders-server", request);

        // Never log response or bundle: it contains the private key.
        return response.getRequiredData();
    }
}
~~~

What Spring Vault handles for you:

- `opsForPki("pki-lab")` selects the target mount.
- `issueCertificate("orders-server", request)` sends POST to that role's issue endpoint.
- `VaultCertificateResponse.getRequiredData()` unwraps `CertificateBundle`; if the payload is missing, execution fails rather than continuing with null.
- `CertificateBundle.getX509Certificate()` parses the leaf into an `X509Certificate`.
- `CertificateBundle.createKeyStore(...)` builds a `KeyStore` containing the private key and certificate chain for Java TLS integration.

**Scope limits:** this code assumes Spring Boot has already safely configured `VaultOperations` with the Vault URI, TLS CA trust, and a valid workload auth method. Never pass a root token into the issuer class. Re-issuance **does not automatically activate on the TLS server**; installing the certificate is a separate responsibility.

## 9. Step 5 — Validating the Certificate Before Installing in the TLS Runtime

Never blindly attach any returned certificate to a production endpoint. At minimum, verify:

1. The certificate is already valid (`NotBefore` is not in the future beyond clock skew tolerance) and has not expired.
2. `NotAfter` leaves sufficient remaining time for rollout, testing, and rollback before expiration.
3. DNS SANs contain the **exact hostname being served**, not relying on Subject CN alone.
4. The leaf is not a CA certificate (`basicConstraints`) and includes `serverAuth` EKU when policy requires.
5. The certificate chain anchors to a **client/truststore-approved CA**.
6. A private key is present and matches the leaf's public key; a probe handshake must confirm this.
7. For re-issuance tests, the serial number differs from the currently active certificate.
8. After Vault config changes, the certificate does not originate from an unexpected CA/issuer.

### Java: Validating X.509 Validity, SANs, and EKU

~~~java
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class OrdersCertificateValidator {

    private static final String SERVER_AUTH_EKU =
            "1.3.6.1.5.5.7.3.1";

    public void validateLeaf(
            X509Certificate certificate,
            String expectedDns,
            Clock clock,
            Duration requiredRemaining) throws CertificateException {

        Objects.requireNonNull(certificate);
        Objects.requireNonNull(clock);
        Instant now = clock.instant();

        certificate.checkValidity(java.util.Date.from(now));

        if (!certificate.getNotAfter().toInstant()
                .isAfter(now.plus(requiredRemaining))) {
            throw new CertificateException(
                "Certificate validity is too short for safe rollout");
        }

        if (certificate.getBasicConstraints() >= 0) {
            throw new CertificateException("Expected an end-entity leaf");
        }

        List<String> eku = certificate.getExtendedKeyUsage();
        if (eku == null || !eku.contains(SERVER_AUTH_EKU)) {
            throw new CertificateException("serverAuth EKU missing");
        }

        Collection<List<?>> sans = certificate.getSubjectAlternativeNames();
        if (sans == null) {
            throw new CertificateException("DNS SAN missing");
        }

        Set<String> dnsNames = sans.stream()
                .filter(x -> x.size() >= 2 && Integer.valueOf(2).equals(x.get(0)))
                .map(x -> String.valueOf(x.get(1)).toLowerCase(java.util.Locale.ROOT))
                .collect(Collectors.toSet());

        // Lab requires strictly one DNS name, no wildcards or extra hosts.
        if (!dnsNames.equals(Set.of(
                expectedDns.toLowerCase(java.util.Locale.ROOT)))) {
            throw new CertificateException("Unexpected DNS SAN set");
        }

        // Production must also validate the CA chain/trust anchor,
        // other SAN types, and a TLS handshake using the private key.
    }
}
~~~

This sample checks DNS SANs, yet **does not replace** `TrustManager` / PKIX path validation. In production, validate the full chain up to a pinned/configured trust anchor, reject unexpected SAN types (IP/URI if disallowed), check extension policies, and check revocation per requirements. Where tests permit only one hostname, reject any unexpected SAN types rather than checking only the DNS subset.

You can additionally check:

~~~java
X509Certificate leaf = bundle.getX509Certificate();
X509Certificate issuer = bundle.getX509IssuerCertificate();

leaf.verify(issuer.getPublicKey());

// This only verifies the signature against the returned issuer's key;
// it does NOT prove that issuer is a trusted CA.
// Always validate against your approved CA truststore.
~~~

**Never trust a CA solely because it arrived inside the API response.** Trusting any server-supplied CA allows TLS tests to "pass" against a wrong or rogue issuer.

## 10. Determining When a Certificate Is Nearing Expiration

There are two timelines:

- `NotBefore` and `NotAfter` in the X.509 leaf: the certificate's actual validity window.
- Vault token TTL / lease TTL: Vault's separate authentication and lease lifecycles.

Base replacement decisions on **`NotAfter`**, factoring in `NotBefore`, clock skew, rollout time, and transient Vault outages. A testable formula:

~~~text
remaining = NotAfter - now
rotate_when = remaining <= rotation_lead_time
~~~

Example:

| Illustrative timestamp | Time left until `NotAfter` | Lead time = 5m | Action |
|---|---|---|---|
| Just issued | 15m | 5m | Keep serving current certificate |
| ~8m elapsed | 7m | 5m | Keep serving, monitor periodically |
| ~10m elapsed | 5m | 5m | Trigger new issuance |
| ~12m elapsed | 3m | 5m | If re-issue failed, escalate alerts and run bounded retries |
| 15m elapsed | 0 | 5m | Certificate expired; **never** treat as a valid fallback |

Timestamps above are illustrative; actual `NotAfter` may be capped by the CA or role. Choose lead time based on actual TTL, issuance latency, polling cadence, outage tolerance, instance count, and SLAs. Multi-day certificates need enough lead time to resolve incidents; short-TTL certificates require polling intervals and jitter well inside the safety window.

### Java: Pure Function Deciding Whether Rotation Is Due

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class CertificateRotationWindow {

    private CertificateRotationWindow() {
    }

    public static boolean isDue(
            Instant now,
            Instant notAfter,
            Duration leadTime) {

        Objects.requireNonNull(now);
        Objects.requireNonNull(notAfter);
        Objects.requireNonNull(leadTime);

        if (leadTime.isNegative()) {
            throw new IllegalArgumentException("leadTime must not be negative");
        }

        return !now.plus(leadTime).isBefore(notAfter);
    }
}
~~~

This function returns `true` even after expiration. That is right for signaling **replacement is overdue**, while never permitting continued serving of an expired certificate. The TLS activation layer must enforce its own failure policy.

## 11. Testing with a Mocked Clock Instead of Waiting Real TTLs

For scheduling logic, use JUnit 5 with fixed `Instant` values:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class CertificateRotationWindowTest {

    private static final Instant ISSUED =
            Instant.parse("2026-11-25T10:00:00Z");
    private static final Instant EXPIRES =
            ISSUED.plus(Duration.ofMinutes(15));
    private static final Duration LEAD = Duration.ofMinutes(5);

    @Test
    void notDueImmediatelyAfterIssuance() {
        assertFalse(CertificateRotationWindow.isDue(
                ISSUED, EXPIRES, LEAD));
    }

    @Test
    void dueExactlyAtSafetyWindow() {
        Instant now = ISSUED.plus(Duration.ofMinutes(10));

        assertTrue(CertificateRotationWindow.isDue(
                now, EXPIRES, LEAD));
    }

    @Test
    void overdueAfterExpiration() {
        assertTrue(CertificateRotationWindow.isDue(
                EXPIRES.plusSeconds(1), EXPIRES, LEAD));
    }
}
~~~

This unit tests **rotation timing** only; it does not prove Vault issued a certificate or the HTTPS server swapped identities. Issuance and TLS handshakes require separate integration tests against a real Vault.

In production, rather than trusting a single pod's clock unchecked, enforce NTP/clock stability and monitor clock drift. Across multiple instances, add jitter ahead of rotation or use centralized coordination when instances share TLS material to avoid thundering-herd issuance spikes.

## 12. Step 6 — Issuing a Second Bundle and Verifying Distinctness

Calling `issueCertificate` again **with the same role and valid CN/SAN** is an **issuance of a new certificate**, not an extension of the previous bundle's lifetime.

~~~java
OrdersTlsCertificateIssuer issuer =
        new OrdersTlsCertificateIssuer(vaultOperations);

CertificateBundle first = issuer.issueFreshBundle();
CertificateBundle second = issuer.issueFreshBundle();

String oldSerial = first.getSerialNumber();
String newSerial = second.getSerialNumber();

if (oldSerial.equals(newSerial)) {
    throw new IllegalStateException(
        "Expected a distinct certificate after re-issuance");
}

java.time.Instant oldNotAfter =
        first.getX509Certificate().getNotAfter().toInstant();

java.time.Instant newNotAfter =
        second.getX509Certificate().getNotAfter().toInstant();
~~~

Do not strictly assert `newNotAfter > oldNotAfter` when two requests fire back-to-back: both may share the same second-precision timestamp or be capped by the CA. What you must prove is that the new certificate carries a **new serial**, matching DNS SANs, valid chain, and a `NotAfter` far enough out for deployment.

If the issuer returns a certificate with too short a lifetime because the CA itself is near expiry, **do not activate** that bundle just to make a test pass. Investigate role TTL, mount limits, issuer `NotAfter`, and trigger CA rotation per operational policy.

## 13. Step 7 — Preparing the TLS Identity in Java

`CertificateBundle` provides both the certificate and private key. Spring Vault supports:

~~~java
import java.security.KeyStore;
import org.springframework.vault.support.CertificateBundle;

CertificateBundle bundle = issuer.issueFreshBundle();

// Password supplied by the lab/application secret manager.
// Never hardcode real passwords in source code.
char[] keyPassword = passwordSupplier.get();

try {
    KeyStore keyStore =
            bundle.createKeyStore("orders-tls", keyPassword);

    // TLS runtime adapter builds/installs KeyManagers from the KeyStore.
    // Never export a KeyStore holding private keys to logs or world-readable files.
    tlsIdentityInstaller.prepare(keyStore, keyPassword);
} finally {
    java.util.Arrays.fill(keyPassword, '\0');
}
~~~

This is an **integration snippet**: `passwordSupplier` and `tlsIdentityInstaller` are application-implemented, not built-in Spring Vault APIs. `passwordSupplier.get()` must return a fresh caller-owned `char[]`, not a shared buffer, because `finally` zeroes out that array. `prepare` must finish consuming the password synchronously before the array is wiped. If an adapter retains the password for later use, it must manage a protected copy and its own lifecycle.

For Java TLS, you can wire `KeyManagerFactory` and `SSLContext`:

~~~java
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;

KeyManagerFactory kmf =
    KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());

kmf.init(keyStore, keyPassword);

SSLContext candidateContext = SSLContext.getInstance("TLS");
candidateContext.init(kmf.getKeyManagers(), trustManagers, null);
~~~

Here `trustManagers` holds the verified trust anchors configured by your app; never install a `TrustManager` that accepts all certificates. Creating a new `SSLContext` **does not mean** an already-running embedded server has switched to it. You must bind `candidateContext` to your HTTP server connector or client connection factory according to its specific API and version.

### Distinguishing Inbound Server TLS vs. Outbound mTLS

| Scenario | Component that actually switches identity | What to verify after switch |
|---|---|---|
| Embedded Tomcat/Jetty/Netty serving HTTPS | Server connector / SSL bundle / key manager | New clients observe the new leaf serial |
| Java HTTP client using mTLS | HTTP client/connection manager and key managers | Server receives the new client certificate during handshake |
| Ingress/Envoy/Service mesh terminating TLS | Ingress/secret watcher/sidecar or control plane | Ingress endpoint serves new serial; JVM may hold no private key |
| Kubernetes Secret volume + file watcher | Controller/agent updating files plus runtime reload | New files appear in Pod and server actually reloads |
| Spring Cloud Vault Config Data | Property source / bean config if refreshed | Updating properties alone **does not** prove the TLS connector reloaded |

If HTTPS is terminated at an ingress, Java code should probably **not manage TLS identity in the JVM**. Use an appropriate controller/agent/cert-manager/Vault Secrets Operator to update the TLS Secret and reload ingress. This Java lab focuses on cases where the application directly manages TLS material.

## 14. Safe Certificate Cutover Workflow: prepare → probe → promote

A reliable rotation mechanism never overwrites an in-use keystore hoping the server picks it up cleanly. Use a staged approach:

~~~mermaid
flowchart TD
    A["Serving certificate #1"] --> B{"Inside lead time?"}
    B -->|No| A
    B -->|Yes| C["Issue bundle #2 from Vault PKI"]
    C --> D["Validate X.509, SAN, CA chain, private key"]
    D --> E{"Valid and sufficient lifetime?"}
    E -->|No| F["Do not activate; alert and retry boundedly"]
    E -->|Yes| G["Stage TLS identity #2"]
    G --> H["Handshake probe / canary traffic"]
    H --> I{"Probe succeeded?"}
    I -->|No| F
    I -->|Yes| J["Promote identity #2 atomically or via safe rollout"]
    J --> K["New handshakes see serial #2"]
    K --> L["Stop using #1 for new connections"]
    L --> M["Clean up material #1; revoke if policy requires"]
~~~

Steps:

1. **Prepare:** issue a new bundle once, validate X.509 attributes, and build the `KeyStore` or equivalent config.
2. **Probe:** verify certificate/key match, test a TLS handshake against a test/canary listener, and confirm hostname, CA, and expected serial.
3. **Promote:** activate the complete new identity atomically, avoiding half-old-certificate/half-new-private-key states.
4. **Observe:** monitor HTTPS handshakes and TLS error rates post-cutover.
5. **Retire:** stop serving old material for new connections and drain existing connections per policy.
6. **Cleanup:** purge old copies/private keys from temporary files/keystores; revoke the old certificate **if** policy and revocation infrastructure require it.

**Never revoke the old certificate before probe and promote succeed**, except in emergencies such as key compromise. If cutover fails while the old certificate remains valid, you may retain the old certificate during a short **grace period** and alert. If the old certificate is expired or revoked, never roll back to it.

### Application-Layer Coordination Interface

~~~java
import java.security.KeyStore;
import java.security.cert.X509Certificate;

public interface TlsIdentityInstaller {

    interface StagedIdentity {
    }

    // Stage without disrupting the currently serving identity.
    StagedIdentity stage(
        KeyStore keyStore,
        char[] privateKeyPassword,
        X509Certificate leaf) throws Exception;

    // Verify key pair, trust chain, and test handshake.
    void probe(
        StagedIdentity candidate,
        String expectedHostname) throws Exception;

    // Activate the new certificate for subsequent handshakes.
    void activate(StagedIdentity candidate) throws Exception;
}
~~~

This is an **example adapter contract**, not a built-in Spring Vault interface. It lets you swap implementations when moving from embedded Tomcat to Netty, a service mesh, or a TLS client. Whether `activate` is truly atomic depends on the underlying connector's behavior, not just this interface.

## 15. Coordinator Issuing Replacements Inside the Safety Window

The code below wires issuance, validation, and the installer together, **without pretending** Spring Vault auto-reloads TLS. The runtime must provide a `TlsIdentityInstaller` implementation and durable persistence/checkpointing before production use.

~~~java
import java.security.KeyStore;
import java.security.cert.X509Certificate;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.vault.support.CertificateBundle;

public final class OrdersTlsRotationCoordinator {

    private static final String DNS_NAME = "orders.lab.example.test";

    private final OrdersTlsCertificateIssuer issuer;
    private final OrdersCertificateValidator validator;
    private final TlsIdentityInstaller installer;
    private final Supplier<char[]> keyPasswordSupplier;
    private final Clock clock;
    private final Duration leadTime;

    private X509Certificate activeLeaf;

    public OrdersTlsRotationCoordinator(
            OrdersTlsCertificateIssuer issuer,
            OrdersCertificateValidator validator,
            TlsIdentityInstaller installer,
            Supplier<char[]> keyPasswordSupplier,
            Clock clock,
            Duration leadTime) {

        this.issuer = Objects.requireNonNull(issuer);
        this.validator = Objects.requireNonNull(validator);
        this.installer = Objects.requireNonNull(installer);
        this.keyPasswordSupplier = Objects.requireNonNull(keyPasswordSupplier);
        this.clock = Objects.requireNonNull(clock);
        this.leadTime = Objects.requireNonNull(leadTime);
    }

    public synchronized boolean rotateIfDue() throws Exception {
        Instant now = clock.instant();

        if (activeLeaf != null &&
            !CertificateRotationWindow.isDue(
                now, activeLeaf.getNotAfter().toInstant(), leadTime)) {
            return false;
        }

        // POST issue creates a new certificate; never retry infinitely on error.
        CertificateBundle fresh = issuer.issueFreshBundle();
        X509Certificate candidate = fresh.getX509Certificate();

        validator.validateLeaf(
            candidate, DNS_NAME, clock, leadTime);

        char[] password = keyPasswordSupplier.get();
        if (password == null || password.length == 0) {
            throw new IllegalStateException("Key password unavailable");
        }

        try {
            KeyStore keyStore =
                fresh.createKeyStore("orders-tls", password);

            TlsIdentityInstaller.StagedIdentity staged =
                installer.stage(keyStore, password, candidate);

            installer.probe(staged, DNS_NAME);
            installer.activate(staged);

            // Update state only after activation is confirmed.
            activeLeaf = candidate;
            return true;
        } finally {
            java.util.Arrays.fill(password, '\0');
        }
    }
}
~~~

Implications and limitations:

- `synchronized` prevents two threads in the **same coordinator instance** from concurrently issuing and activating. It **does not** provide distributed locking across multiple Pods.
- In-memory `activeLeaf` is lost on JVM restart. Production should inspect the active identity from the runtime/persistent keystore or design warm starts rather than unconditionally re-issuing on every restart.
- `stage/probe/activate` are runtime-specific, potentially involving a canary HTTPS endpoint and serial verification. Some connectors swap certificates only for **new handshakes**, leaving existing connections open.
- A timed-out issue request may still have created a certificate on Vault. Retries need backoff/jitter, issuance caps, and audit visibility—never tight loops.
- If `activate` already updated the runtime before throwing an exception, verify the live serving identity before retrying or rolling back; in-memory state is not the sole source of truth.
- Never store a `CertificateBundle` inside DTOs exposed via `toString()` or Actuator `/configprops`.

### Scheduling in Spring Boot

An application can schedule `@Scheduled(fixedDelayString=...)` calling `rotateIfDue()`. Choose a frequency well below the lead time, such as once per minute for a 15-minute lab TTL. The scheduler must catch and classify exceptions, emit metrics/alerts, and never log `CertificateBundle` or private keys.

In multi-instance deployments, either **each instance owns and rotates its own certificate** or a shared secret delivery controller distributes it. Decide the model upfront; never run a single job assuming every Pod automatically receives the new certificate.

## 16. Step 8 — Verifying the TLS Handshake After Replacement

**Issuing the right certificate is not enough.** The goal of this lesson is proving the **actively served** certificate changed.

After `activate` succeeds on the test HTTPS listener, from a client holding the lab truststore:

~~~bash
# Hostname must resolve to the actual test HTTPS endpoint.
# Never pass -k to skip certificate verification.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.lab.example.test \
  -verify_hostname orders.lab.example.test \
  -CAfile lab-root-ca.pem \
  -showcerts < /dev/null
~~~

Notes:

- `-servername` sends the SNI hostname; `-verify_hostname` validates the served name; `-CAfile` checks against the test trust anchor.
- `-connect 127.0.0.1:8443` is only an illustrative local endpoint; real listeners may use other ports or an ingress.
- Verify the final result `Verify return code: 0 (ok)` along with certificate details. Do not merely check that TCP connects.
- Inspect the serial and `NotAfter` of the **served leaf**. You can run `openssl x509 -noout -serial -dates -ext subjectAltName` on the extracted public certificate without ever printing private keys.
- If connecting behind a multi-backend load balancer, verify every backend/instance or inspect telemetry showing which instances cut over.

### Expected Results

| Check | Before replacement | After replacement |
|---|---|---|
| TLS handshake with lab CA | Succeeds | Succeeds |
| DNS SAN | `orders.lab.example.test` | Still matches |
| Leaf serial number | `serial_1` | `serial_2` (distinct) |
| `NotAfter` | Approaching lead-time window | Sufficient margin for next rollout |
| Key pair | Certificate #1 matches key #1 | Certificate #2 matches key #2 |
| Logs | Metadata serial, NotAfter, outcome | New metadata, zero private keys |
| Old connections | May be open | May stay open until drain/timeout |

A listener that pins a certificate at startup **does not automatically reload** just because the app built a new `SSLContext`. If handshakes still return `serial_1`, replacement is **incomplete** even though the coordinator holds bundle #2.

## 17. Step 9 — When to Revoke the Old Certificate?

Distinguish two scenarios:

**Routine rotation:** The old certificate is simply nearing expiry and its private key was not compromised. You can wait until all instances/channels have switched and let the old certificate expire naturally, or revoke it per policy if CRL/OCSP infrastructure is actively checked by clients.

**Key compromise or mis-issued certificate:** Immediate revocation by serial, CRL/OCSP update, and emergency replacement are required. Never roll back to a compromised certificate/key.

Spring Vault provides this API:

~~~java
import org.springframework.vault.core.VaultPkiOperations;

VaultPkiOperations pki = vaultOperations.opsForPki("pki-lab");

// Works only when the token holds revoke permissions via a separate policy.
pki.revoke(oldCertificateSerialNumber);
~~~

Workload token `orders-tls-issue` **does not hold revoke permission** in this example; revocation belongs to a separate authorized operational workflow rather than being granted broadly to every app. Serial revocation differs from revoking a Vault token and does not guarantee every client checks CRL/OCSP.

With `generate_lease=false`, certificates do not carry leases to renew/revoke via lease APIs. The **PKI revoke API** may still apply depending on engine storage settings (`no_store`), so verify whether certificates are stored and revocable.

## 18. Integration Test Matrix

To validate end-to-end, spin up a test Vault with the matching PKI mount/role, a dedicated workload token, and a test HTTPS listener or TLS runtime whose served identity can be probed.

| Case | Scenario | Passing condition |
|---|---|---|
| P01 | Workload issues role-permitted CN/SAN | Receives `CertificateBundle` with valid leaf and private key |
| P02 | X.509 validation | Exact SAN, `serverAuth` EKU, expected CA, sufficient `NotAfter` |
| P03 | Clock outside lead time | Triggers no new issue call |
| P04 | Clock reaches lead time | Coordinator issues replacement with distinct serial |
| P05 | Candidate staged/probed | Test handshake succeeds using CA truststore |
| P06 | Activate candidate | Fresh handshake to live endpoint returns `serial_2` |
| P07 | Multi-instance cutover | All target backends serve the new leaf |
| N01 | CN outside `lab.example.test` | Rejected by Vault PKI role |
| N02 | Disallowed wildcard or IP SAN | Rejected by Vault PKI role |
| N03 | Workload attempts to edit role/CA | Denied by Vault ACL |
| N04 | Candidate has wrong SAN/unknown issuer/short `NotAfter` | Never activated |
| N05 | TLS probe fails | Keeps old identity **if still valid**, alerts |
| N06 | Vault temporarily unreachable | Bounded retries, zero secret leaks |
| N07 | Old certificate expired | Never rolls back or keeps serving as valid |
| N08 | Token expired while leaf still valid | Auth/session handled separately; re-issuance retry verified |
| N09 | Two scheduler ticks collide | Single coordinator never double-issues |
| S01 | Inspect logs/metrics | Zero private keys, tokens, or raw PKI responses |

Distinguish a handshake error caused by an unexpired old certificate from a CA trust failure or a client hitting a backend that has not yet reloaded.

### JUnit 5: Proving Two Issuances Produce Different Serials

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.CertificateBundle;

@SpringBootTest
class PkiRotationIntegrationTest {

    @Autowired
    private VaultOperations vault;

    @Test
    void reissueProducesAnotherValidLeafCertificate() throws Exception {
        OrdersTlsCertificateIssuer issuer =
                new OrdersTlsCertificateIssuer(vault);

        OrdersCertificateValidator validator =
                new OrdersCertificateValidator();

        CertificateBundle first = issuer.issueFreshBundle();
        CertificateBundle second = issuer.issueFreshBundle();

        assertNotNull(first.getPrivateKey());
        assertNotNull(second.getPrivateKey());
        assertNotEquals(
                first.getSerialNumber(),
                second.getSerialNumber());

        validator.validateLeaf(
                first.getX509Certificate(),
                "orders.lab.example.test",
                Clock.systemUTC(),
                Duration.ofMinutes(5));

        validator.validateLeaf(
                second.getX509Certificate(),
                "orders.lab.example.test",
                Clock.systemUTC(),
                Duration.ofMinutes(5));
    }
}
~~~

**Run prerequisites:** requires a real/containerized test Vault, provisioned CA and role, a token with `update` on the exact issue path, and reasonably synchronized clocks. Distinct serials alone do not prove the TLS listener reloaded; **P06 must verify a real handshake** against the adapter-configured listener.

Never use Mockito unit tests returning two fake `CertificateBundle` objects to replace testing Vault PKI roles, SANs, TTLs, and ACL enforcement. Mockito is great for unit-testing rotation timing or `TlsIdentityInstaller` failures, while issuance/ACL/PKI verification must hit a real server.

## 19. Testing Failures and Rollback Decisions

| Failure | May reuse old leaf? | Action |
|---|---|---|
| Vault API 403 | Yes, if old leaf is **valid and unrevoked** | Alert on ACL/workload auth; never widen privileges carelessly |
| Vault unreachable | Yes, if old leaf is valid | Bounded retry/backoff; inspect Vault health/TLS |
| PKI role rejects CN/SAN | Yes, if old leaf is valid | Fix request inputs or role per policy |
| Candidate chain untrusted | Yes, while old leaf remains valid | Do not promote; check issuer/truststore/CA rotation |
| Candidate key mismatch | Yes, while old leaf remains valid | Do not promote; inspect keystore assembly |
| Activation failed on one backend | Based on **actual** backend state | Inspect live served serial; canary/roll back per instance |
| Old leaf expired | **No** | Fail closed or restore with a valid new identity |
| Old private key compromised | **No** | Revoke per runbook, rotate keys, and investigate |
| New `NotAfter` too short | Yes, if old leaf remains valid | Inspect issuer `NotAfter`, role TTL, and mount cap |
| Token/lease renewal fails | Old leaf may still be valid | Separate Vault login failures from leaf validity |

**Note:** `issue` retries have no built-in idempotency key. If a response is lost after Vault issued the certificate, retrying mints additional certificates and serials. Cap retry attempts, use backoff with jitter, and monitor issuance rates. Never call `issue` per HTTP request or TLS handshake.

## 20. Monitoring the Rotation Process

In operations, emit low-sensitivity metrics:

| Metric/log field | Meaning | Notes |
|---|---|---|
| `tls_cert_seconds_until_expiry` | Seconds remaining until `NotAfter` | Gauge keyed by fixed service/instance/role |
| `pki_issue_attempts_total` | Count of issue attempts | Counter by outcome and normalized role |
| `pki_issue_duration_seconds` | Vault PKI call latency | Histogram/timer |
| `tls_cert_activation_total` | Activation successes/failures | Labeled by outcome |
| `tls_handshake_failures_total` | Post-rotation TLS failures | Bounded-cardinality error category |
| `vault_request_id` | Request ID for an issuance | Logs/traces only; **never** a metric label |
| `certificate_serial` | Identifies active serving certificate | Protected logs/records only, never high-cardinality metric labels |
| `not_after` | Active certificate expiration timestamp | Safe to log as timestamp without private keys |

Never log `private_key`, `CertificateBundle.toString()`, tokens, raw Vault responses, CSRs with sensitive identifiers, or keystore bytes. Public leaf serials/certificates are normally not secrets, yet they reveal system names and deployment schedules; restrict them to controlled observability backends.

Example alerting thresholds (tune per TTL and SLA):

~~~text
INFO:  remaining > lead_time
WARN:  remaining <= lead_time and no candidate active yet
ERROR: remaining <= critical_margin or rotation repeatedly failing
PAGE:  certificate expired or TLS handshake against approved truststore failing
~~~

Do not treat `issue success` as a sufficient SLI; **the active serial seen via a fresh TLS handshake** and `seconds_until_expiry` prove rotation actually completed.

## 21. CI/CD and Test Environments

A reliable pipeline spans three tiers:

1. **Unit tests:** lead-time decisions, skipping premature re-issuance, retry/backoff, and stage/probe failures using a mocked `Clock` without Vault.
2. **Vault integration tests:** Testcontainers dev Vault with PKI CA/role fixtures verifying issuance, distinct serials, SAN/TTL constraints, and negative ACLs without production root tokens.
3. **TLS end-to-end tests:** connect to a real test HTTPS listener, verify trust chain and hostname, observe serial change before/after activation, and test multi-instance load balancers if applicable.

CI hygiene controls:

- Pin Vault image tags and Spring Boot/Spring Vault versions; never use `latest` when reproducing bugs.
- Use dynamic ports, isolated test CAs, and logical namespaces; never hand production root tokens to CI runners.
- Never print JSON issue responses containing private keys to CI artifacts or console logs.
- Avoid waiting 15 minutes in unit tests. Integration tests only need two back-to-back leaf issuances to verify issuance; use `Clock.fixed` to unit-test timing conditions.
- Include Vault health/readiness checks to distinguish container startup lag from ACL 403s.
- Remove containers, temporary JSON/PEM/keystore files, and test tokens on job teardown.
- If storing PKI private keys in files during tests, restrict directory permissions and wipe after tests; in production, prefer vetted secret delivery mechanisms.
- When using Kubernetes ingress or service mesh, run an E2E test covering **controller/agent hot-reload**, not just JVM TLS.

## 22. Advanced Exercises and Acceptance Criteria

### Exercise A — Initial Issuance and Certificate Validation

Set up `pki-lab`, role `orders-server`, and the workload token per sections 5–7. Issue a certificate for `orders.lab.example.test` and inspect public leaf details using OpenSSL and `X509Certificate`. Verify DNS SANs, `serverAuth` EKU, `NotBefore`, `NotAfter`, and issuer.

**Pass** when valid requests succeed and the workload cannot read or modify roles or the CA.

### Exercise B — Replacing at Five Minutes Remaining

In Java, track `NotAfter` of the leaf currently serving in the TLS runtime. Using `CertificateRotationWindow.isDue`, write tests for `remaining=6m`, `remaining=5m`, and `remaining=4m`. Once inside the window, re-issue, validate, and stage the candidate.

**Pass** when the schedule avoids premature issuance, issues once per coordinator upon crossing the threshold, and avoids real wall-clock waits in unit tests.

### Exercise C — Swapping Certificates on an HTTPS Listener

Implement `TlsIdentityInstaller` for a test HTTPS listener. Before promotion, the client observes leaf serial #1. After promotion, the client connects with the verified CA truststore and hostname verification; the served serial must be #2.

**Pass** when both trust verification and serial change succeed without `-k` or `trustAll`.

### Exercise D — Negative/Failure Testing

Test out-of-domain CNs, disallowed wildcards, tokens missing `update`, unreachable Vault, bad candidate chains, and failed installer probes. In every failure case, never activate a bad certificate; if the old leaf expired, fail closed instead of returning HTTPS "success" with an invalid certificate.

**Pass** when logs/metrics capture error signals without containing tokens or private keys.

### Exercise E — Distinguishing Leaf Rotation from Issuer Rotation

Suppose operators begin migrating to a new intermediate CA. Design a timeline distributing the updated trust chain before issuing leaves under the new issuer, retaining the old CA long enough for valid certificates to validate or be revoked per runbook. Test client truststores across the issuer transition.

**Pass** when at no point are certificates served that clients cannot yet validate.

## 23. Self-Check Questions

1. Why does renewing a Vault token not extend an X.509 certificate's `NotAfter`?
2. Why might `lease_duration` not reflect the actual lifecycle of a PKI leaf certificate?
3. Which constraints can a Vault PKI role enforce: domains, wildcards, IP SANs, TTL, key type, server/client usage?
4. After calling `issueCertificate` a second time, what proves a **new leaf** was issued?
5. Why can asserting `newNotAfter > oldNotAfter` fail or mislead when two issuances happen close together?
6. Why must you validate DNS SANs rather than relying solely on Subject Common Name?
7. Do `CertificateBundle.createKeyStore` and `SSLContext.init` automatically replace the certificate on a running Tomcat server?
8. Why must you probe before promoting a new TLS identity?
9. When may an old certificate be kept as a fallback, and when must it never be reused?
10. Why must negative 403 tests run with the workload token rather than Vault dev's root token?
11. How do you verify a TLS endpoint serves the new serial post-rotation, including behind a load balancer?
12. When multiple Pods fetch certificates simultaneously, what concurrency or thundering-herd concerns arise?

## 24. Summary

This integrated practice, **"Issuing a Test Certificate and Replacing It Before Expiration,"** connects Vault PKI, workload authentication, ACLs, Spring Vault, X.509 validation, TLS runtimes, and integration testing into a single cohesive workflow.

Key milestones: **build a constrained test CA/role**, **issue leaves via `VaultPkiOperations.issueCertificate`**, **verify actual `NotAfter`/SAN/EKU/CA trust**, **detect the replacement window via `Clock`**, **issue a fresh bundle**, and execute **stage → probe → promote** on the TLS endpoint. Already-issued certificates do not extend when Vault tokens or leases renew, and TLS servers do not reload automatically simply because `VaultTemplate` received a new bundle.

Acceptance must rely on a **real TLS handshake observing the new serial**, not merely a successful issue API call. Maintain least privilege, keep private keys out of logs, control failure/rollback/revocation flows, and include negative tests so automation never becomes a privilege-escalation vector or TLS outage trigger.

### References

- [Spring Vault — PKI via VaultPkiOperations](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html#vault.vault-secret-engines.pki)
- [Spring Vault — VaultPkiOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html)
- [Spring Vault — VaultCertificateRequest API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultCertificateRequest.html)
- [Spring Vault — CertificateBundle API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/CertificateBundle.html)
- [Spring Vault — VaultCertificateResponse API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultCertificateResponse.html)
- [HashiCorp Vault — PKI secrets engine API](https://developer.hashicorp.com/vault/api-docs/secret/pki)
- [HashiCorp Vault — Quick start root CA](https://developer.hashicorp.com/vault/docs/secrets/pki/quick-start-root-ca)
- [HashiCorp Vault — PKI considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations)
- [HashiCorp Vault — PKI rotation primitives](https://developer.hashicorp.com/vault/docs/secrets/pki/rotation-primitives)
