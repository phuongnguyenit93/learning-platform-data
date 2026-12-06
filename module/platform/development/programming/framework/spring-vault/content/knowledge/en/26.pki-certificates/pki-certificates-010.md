# Issuing Replacement Certificates and Updating Consuming TLS Components

In the **PKI Certificates** chapter, we use HashiCorp Vault PKI as the issuer of X.509 certificates for Java applications. A TLS certificate is only valid between `Not Before` and `Not After`. Therefore, bringing a certificate into the system is only half the job: before expiration, you must **issue a replacement certificate, distribute the matching key/certificate pair, activate it where it is consumed, and verify that TLS connections actually serve the new certificate**.

This lesson places certificate replacement in the context of **SPRING_VAULT**: a Java application accesses Vault via `VaultTemplate`/`VaultOperations`, authenticates using a workload identity, and restricts operations via policies, while managing token lifecycles, Vault error handling, integration testing, and TLS observability.

Running example: the Spring Boot service `orders.svc.example.internal` uses a server certificate issued from PKI mount `pki/` under role `orders-server`. The current certificate is nearing expiration; the goal is to replace it while maintaining valid HTTPS connections.

## 1. Why must a **replacement** certificate be issued?

### Certificates, keys, and client trust

A TLS deployment typically involves the following components:

| Component | Meaning | Changes on reissuance? |
| --- | --- | --- |
| **Leaf certificate** (`tls.crt`) | The service's X.509 certificate carrying public key, DNS SAN, validity period, and serial number | **Yes**: receives a new certificate with a new serial/validity |
| **Private key** (`tls.key`) | Secret key corresponding to the leaf certificate's public key | **Recommended**: generate a new keypair during rotation |
| **Intermediate CA / chain** | Certification chain helping clients build trust up to a root CA | Changes only when the issuer/CA chain changes |
| **Truststore** | Set of CAs trusted by clients | Usually unchanged if the issuer stays under an already-trusted CA; must update when changing CAs |
| **TLS runtime** | Web server, reverse proxy, HTTP client, gRPC client, sidecar, ingress, etc. actually loading the cert/key | **Must verify reload**, via hot reload, SSL context swap, rolling restart, or product-supported mechanism |

**Issuing a new certificate does not mean activating it.** Vault can issue a certificate cleanly while the web server keeps serving the old certificate from memory. Likewise, updating a file inside a container does not guarantee every TLS library automatically re-reads it.

X.509 has no "direct renewal" that edits `Not After` on an already-signed certificate. What is operationally called *renewing a certificate* is actually **issuing a new certificate**, either by generating a new key and calling issue, or by submitting a CSR for the CA to sign.

### Do not confuse with Vault leases/tokens

- **Vault token:** authorizes a workload to call Vault APIs; depending on token type, it can be renewed or re-issued via auth methods. An expired token can cause the next certificate issuance attempt to be rejected.
- **PKI certificate:** has an independent `Not After` verified by TLS clients against clock and trust chain. `vault lease renew` does not extend the X.509 validity of the active leaf certificate.
- **PKI lease:** depending on role settings like `generate_lease`, Vault may attach a lease on issuance, though many PKI models recommend managing lifecycles via certificate validity and serial-based revocation. Never use `lease_duration` in place of inspecting `X509Certificate.getNotAfter()`.

Consequently, replacement schedules must rely on **the certificate's expiration timestamp** plus sufficient lead time for deployment, connection verification, and error handling.

## 2. Zero-downtime issuance and activation flow

A safe workflow cleanly separates **generating cryptographic material** from **activating it in the TLS runtime**:

~~~mermaid
flowchart TD
    A[Monitor active certificate expiration] --> B{Replacement threshold reached?}
    B -- No --> A
    B -- Yes --> C[Authenticate workload, call Vault PKI]
    C --> D[Issue new leaf and key or sign CSR]
    D --> E[Verify SAN, EKU, CA chain, validity, and keypair]
    E --> F{Valid?}
    F -- No --> G[Log error, bounded retry, alert]
    G --> A
    F -- Yes --> H[Stage new TLS material securely]
    H --> I[Activate via reload or rolling deployment]
    I --> J[Test HTTPS/mTLS, inspect served serial and expiry]
    J --> K{Service serving new cert?}
    K -- No --> L[Keep/restore valid config, alert]
    L --> A
    K -- Yes --> M[Record version, clean up old material per policy]
    M --> A
~~~

For a 24-hour certificate, a replacement threshold around 1/2–2/3 of the lifetime leaves buffer for outages, retries, and rollouts. This is an **illustrative policy**, not a mandatory formula; actual thresholds depend on TTL, Vault reliability, replica count, rollout speed, and expiration risk. Across multiple replicas, add jitter so all instances do not request replacements in the same second.

Events like **certificate issued** or **file updated** are intermediate milestones; completion requires **a successful TLS handshake presenting the new certificate across all expected instances**.

## 3. Preparing issuance permissions in Vault PKI

Assume an administrator has enabled `pki/` and configured root/intermediate CAs and the appropriate CA chain. The administrator defines a role constraining domain names, usage, and lifetimes. Reference configuration for a **server**:

~~~bash
# Administrative command, not a permission for the Spring Boot app.
vault write pki/roles/orders-server \
  allowed_domains="svc.example.internal" \
  allow_subdomains=true \
  allow_bare_domains=false \
  allow_any_name=false \
  server_flag=true \
  client_flag=false \
  key_type=ec \
  key_bits=256 \
  ttl=24h \
  max_ttl=72h \
  generate_lease=false
~~~

The role limits certificate issuance by domain and server authentication EKU. In real environments, set `allowed_domains` and SANs to the exact DNS names clients **actually** use, and explicitly govern wildcard/IP/URI SANs, TTL, and key algorithms. Certificate TTL is also bounded by the issuing CA's lifetime and PKI config.

An application solely **issuing replacement certificates** only needs the `update` capability on the corresponding role endpoint:

~~~hcl
# Policy for a workload authorized to issue server certificates.
path "pki/issue/orders-server" {
  capabilities = ["update"]
}
~~~

If the private key is generated on the client side and only a CSR is sent for Vault to sign, separate the policy:

~~~hcl
# Policy for a workload using CSRs.
path "pki/sign/orders-server" {
  capabilities = ["update"]
}
~~~

Never grant CA admin permissions, role modification, issuer switching, or `pki/revoke` to a workload that only requests certificates. `pki/revoke` can revoke another party's certificate by serial; that sensitive privilege belongs to an administrative workflow or properly authorized component.

Tokens obtained via Kubernetes auth, AppRole, or other workload auth must hold the exact role policy and be valid before rotation runs. Connect to Vault over HTTPS/TLS, verify the Vault server's identity, and avoid storing static tokens in source code.

## 4. Two ways to create replacement certificates

### Option A: Vault generates the private key and issues the certificate

Call `POST /v1/pki/issue/orders-server` with an appropriate `common_name` and `ttl`. Example using the Vault CLI in a **protected test environment**:

~~~bash
# Command generates a NEW certificate; response contains PRIVATE KEY.
# Do not run in CI/terminal logs stored publicly.
vault write pki/issue/orders-server \
  common_name="orders.svc.example.internal" \
  ttl=24h
~~~

Typical response includes:

~~~text
certificate       -----BEGIN CERTIFICATE-----...
issuing_ca        -----BEGIN CERTIFICATE-----...
ca_chain          [CA certificates in the chain]
private_key       -----BEGIN PRIVATE KEY-----...
serial_number     <new serial>
expiration        <expiration timestamp>
~~~

**Note:** Vault PKI returns a private key generated at the `issue` endpoint only in the issuance response; do not rely on retrieving that private key from Vault later. Ensure a secure transfer channel at issuance time.

When capturing fields in a script, perform **a single issuance call** and process the entire response in memory or protected storage. Never call `pki/issue` three separate times to extract `certificate`, `private_key`, and `ca_chain`, as each call produces a **different** certificate and keypair.

### Option B: Generate the private key on the workload and send a CSR

If policy requires that the private key never leave an HSM, keystore, or application host, generate the key **on the consuming side**, build a PKCS#10 CSR, and call `POST /v1/pki/sign/orders-server`. Vault only signs the CSR and returns the certificate and CA chain; the private key is **never sent to Vault**.

Simple OpenSSL example on a secure test host (with Vault CLI configured):

~~~bash
umask 077

openssl req -new -newkey ec \
  -pkeyopt ec_paramgen_curve:prime256v1 \
  -nodes \
  -keyout tls-next.key \
  -out tls-next.csr \
  -subj "/CN=orders.svc.example.internal" \
  -addext "subjectAltName=DNS:orders.svc.example.internal"

# Role must permit using CN/SAN names from the CSR.
vault write pki/sign/orders-server \
  csr=@tls-next.csr \
  ttl=24h
~~~

In this case, keep `tls-next.key` safe (or store the key in a controlled device/keystore) and pair the resulting certificate with **the exact private key that generated the CSR**. Role options `use_csr_common_name`, `use_csr_sans`, and role constraints affect the resulting certificate fields; after signing, **parse the X.509 certificate** to verify DNS SAN/KU/EKU rather than trusting the initial CSR alone.

| Criterion | `pki/issue/<role>` | `pki/sign/<role>` |
| --- | --- | --- |
| Where private key is generated | Vault generates per request/role and returns to caller | Workload/HSM generates and retains the key |
| Data caller receives | Certificate, private key, issuer/CA chain, metadata | Signed certificate, issuer/CA chain, metadata; no private key |
| Best fit | Centralized secret/keystore management and distribution | Private key must never leave workload or HSM |
| Primary responsibility | Keep returned bundle secret, distribute to the right host | Manage key/CSR and prove keypair correspondence |

### When does the CA need to change?

Rotating a **leaf certificate** and rotating an **issuing CA** are two separate operations. While the same intermediate CA remains valid, clients normally do not need truststore updates. When changing a CA/issuer, roll out the new trust anchor to clients first, plan a trust overlap window, update the chain sent by servers, and verify both sides before retiring the old CA. Never add a standalone leaf certificate to truststores as a substitute for standard CA trust when using PKI.

## 5. Issuing certificates with Spring Vault

Spring Vault provides `VaultPkiOperations` to issue and sign certificates. Assume the application has a `VaultOperations` bean configured with Vault endpoint, TLS, workload authentication, and session management:

~~~java
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.util.Collection;
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultPkiOperations;
import org.springframework.vault.support.CertificateBundle;
import org.springframework.vault.support.VaultCertificateRequest;

@Service
public class OrdersCertificateIssuer {

    private static final String HOST = "orders.svc.example.internal";
    private final VaultPkiOperations pki;

    public OrdersCertificateIssuer(VaultOperations vault) {
        this.pki = vault.opsForPki("pki");
    }

    /**
     * Calls Vault once and returns a consistent certificate/key bundle.
     * Returned object contains PRIVATE KEY: never log or publicly serialize.
     */
    public CertificateBundle issueReplacement() throws CertificateException {
        VaultCertificateRequest request = VaultCertificateRequest.builder()
                .commonName(HOST)
                .ttl(Duration.ofHours(24))
                .build();

        CertificateBundle bundle = pki
                .issueCertificate("orders-server", request)
                .getRequiredData();

        X509Certificate leaf = bundle.getX509Certificate();
        leaf.checkValidity(); // Checks NotBefore and NotAfter at issuance time.

        if (!hasDnsSan(leaf, HOST)) {
            throw new CertificateException("Certificate does not contain expected DNS SAN");
        }

        return bundle;
    }

    private static boolean hasDnsSan(X509Certificate cert, String dns)
            throws CertificateException {
        Collection<List<?>> names = cert.getSubjectAlternativeNames();
        if (names == null) {
            return false;
        }
        for (List<?> item : names) {
            // GeneralName dNSName has type = 2.
            if (Integer.valueOf(2).equals(item.get(0))
                    && dns.equalsIgnoreCase((String) item.get(1))) {
                return true;
            }
        }
        return false;
    }
}
~~~

After obtaining `CertificateBundle`, the deployment component can use `bundle.getCertificate()`, `bundle.getPrivateKey()`, `bundle.getCaChain()`, `bundle.getSerialNumber()`, or `bundle.createKeyStore(...)` to prepare TLS material. **Never log the entire bundle**, expose the private key via REST endpoints, or log objects whose `toString()` prints private keys.

The example checks validity dates and DNS SAN for illustration and **is not a complete X.509 validator**. In the installation workflow, also verify `serverAuth` or `clientAuth` EKU, `KeyUsage`, signatures/chains, minimum remaining lifetime, and algorithm compatibility; a real TLS handshake confirms end-to-end configuration.

When using a CSR:

~~~java
import org.springframework.vault.support.Certificate;
import org.springframework.vault.support.VaultSignCertificateRequestResponse;

// csrPem holds a CSR generated by an external PKI/HSM library.
VaultCertificateRequest request = VaultCertificateRequest.builder()
        .commonName("orders.svc.example.internal")
        .ttl(Duration.ofHours(24))
        .build();

VaultSignCertificateRequestResponse result = vault
        .opsForPki("pki")
        .signCertificateRequest("orders-server", csrPem, request);

Certificate signedCertificate = result.getRequiredData();
// Install certificate alongside the private key retained on the workload side.
~~~

Do not equate **Spring Vault API success** with **the TLS runtime already using the new certificate**. `issueReplacement()` only requests and performs initial checks on the material; storing and updating TLS components must be designed separately.

## 6. Updating the TLS component consuming the certificate

### 6.1. Spring Boot HTTPS server case

Example Spring Boot setup using a **PEM SSL bundle** backed by files on an external volume/disk:

~~~yaml
spring:
  ssl:
    bundle:
      pem:
        orders-tls:
          reload-on-update: true
          keystore:
            certificate: "file:/run/tls/orders/fullchain.pem"
            private-key: "file:/run/tls/orders/tls.key"
server:
  port: 8443
  ssl:
    bundle: orders-tls
~~~

This relies on **Spring Boot's** SSL bundle reload feature (e.g., supported Spring Boot 3.2+ versions), **not an automatic Vault PKI feature**. The files must be updated by a controller, agent, sidecar, or certificate rotation job. According to Spring Boot docs, Tomcat and Netty support SSL bundle reloading; verify exact support for your Boot version and embedded server. For servers or TLS consumers that do not support hot reload, use rolling restarts or re-initialize the SSL context per supported mechanism.

`fullchain.pem` usually contains **the leaf certificate first, followed by required intermediate certificates**, omitting the root CA when unneeded. `tls.key` must be the private key matching the leaf. Both files must have strict permissions and never appear in Git, public Docker images, or build artifacts.

File update procedure:

1. Issue the new certificate/key and receive the complete chain from **one** result.
2. Write to a staging directory with least-privilege permissions (typically owner-only read for the private key); do not overwrite the active version before validation.
3. Verify the private key matches the leaf's public key, DNS SAN/EKU/CA chain, and validity dates.
4. Activate **as a consistent version**: use a secret mount/deployment mechanism supporting atomic coordinated updates, or package PKCS#12 and swap a single artifact, or roll out new instances. Avoid states where the file watcher sees the new `fullchain.pem` while `tls.key` is still the old one.
5. Wait for reload/rolling readiness to succeed, open a fresh TLS connection, and verify the served **serial/fingerprint** belongs to the new certificate.
6. Mark complete only after instances are updated and health checks pass; keep the prior valid version available for a rollback window if no key compromise occurred.

When PEM files are updated separately, Spring Boot's file watcher provides `spring.ssl.bundle.watch.file.quiet-period` to wait for files to stabilize before reloading. That reduces partial-write glitches, yet **does not replace** verifying key/cert consistency and testing handshakes.

### 6.2. Java application calling other services over mTLS

For an mTLS client, the application typically holds a **keystore with the client certificate/key** and a **truststore trusting the server's CA**. When replacing the client certificate:

- Swap the identity bundle (private key + leaf + chain) used by the HTTP/gRPC client; trigger reload or initialize a new TLS client/SSL context per library capabilities.
- Verify the server endpoint accepts the new certificate based on CA, SAN/subject, `clientAuth` EKU, and authorization policy.
- Refresh connection pools, HTTP/2 connections, or long-lived TLS sessions if necessary. Test with a **fresh handshake**; pre-existing open connections are not proof that the certificate updated.
- If the CA changes, prepare truststores on both sides during the transition so inter-service mTLS does not break.

For example, an app using `SslBundle` can invoke `sslBundle.createSslContext()` to build a TLS context for **new** connections. Bundle reloadability does not mean every client library automatically replaces existing SSL contexts or connection pools; follow the exact client library's contract.

### 6.3. Ingress, proxy, Kubernetes, and other layers

If TLS terminates at an ingress controller or reverse proxy, replacing certificates inside the Spring Boot application **does not change** the certificate presented on the public endpoint. Update **where TLS actually terminates**.

On Kubernetes, cert-manager with a Vault issuer is a common option for managing CSRs/reissuance and Kubernetes Secrets. Still, the controller only updates the Secret according to its mechanics; Pods, ingresses, and proxies still need Secret reload support or rollouts. For each layer, document **the owner of the TLS material**, change detection, activation action, and handshake verification.

## 7. Verifying certificates before and after activation

Useful OpenSSL checks; run the commands below only against certificates/keys in **an authorized test environment**. Never send private keys to stdout or logs.

~~~bash
# Inspect subject, issuer, serial, validity, and SANs on the candidate certificate.
openssl x509 -in fullchain.pem \
  -noout -subject -issuer -serial -dates -ext subjectAltName

# Returns exit 0 if the leaf does not expire within the next 12 hours.
openssl x509 -in fullchain.pem -checkend 43200 -noout

# SHA-256 fingerprint of the candidate certificate.
openssl x509 -in fullchain.pem -noout -fingerprint -sha256

# Verify chain construction up to a trusted root CA.
# ca-root.pem is the trust anchor; intermediate.pem contains intermediate CAs.
openssl verify -CAfile ca-root.pem \
  -untrusted intermediate.pem fullchain.pem
~~~

Cross-check the leaf certificate's public key against the private key using the DER public key digest:

~~~bash
openssl x509 -in fullchain.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in tls.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Both digests must match. This verifies the keypair; **do not** compare PEM strings directly because encoding/formatting can differ even for the same key.

After reload/rollout, verify over the network against the live serving endpoint:

~~~bash
# Inspect the server certificate via a fresh TLS handshake.
openssl s_client \
  -connect orders.svc.example.internal:8443 \
  -servername orders.svc.example.internal \
  -showcerts </dev/null

# Perform a real HTTPS check with trusted CA and hostname verification.
curl --cacert ca-root.pem \
  https://orders.svc.example.internal:8443/actuator/health
~~~

Inspect `s_client` output for the leaf certificate, serial/fingerprint, chain, and verification status; pass `-CAfile` if needed. `curl --cacert` demonstrates CA and hostname verification, though health endpoints may use another path or require auth. **Never use `curl -k`/`--insecure` to claim TLS is working safely**.

If a load balancer sits in front of the app, one handshake tests only the selected backend instance. Check every instance or use telemetry/health gates tracking certificate version; if SNI or multiple TLS ports are used, test the exact hostname and port.

## 8. Revoking old certificates and managing rollbacks

Replacing a certificate does not always require revoking the old leaf immediately. During routine rotation, keeping two valid certificates briefly overlapping supports rollouts and rollbacks, provided security policy permits. If the old private key is compromised, host identity is hijacked, or policy mandates ending trust, **revocation** is urgent.

Vault PKI supports revoking by serial, for instance via a **separately authorized admin operation**:

~~~bash
vault write pki/revoke serial_number="<old-certificate-serial>"
~~~

Revocation does not mean every TLS client instantly knows the old certificate is invalid. Enforcement depends on whether clients download and check CRL/OCSP per PKI design, cache lifetimes, and revocation implementation. For very short-lived certificates, policies may rely primarily on short TTLs and workload isolation; decisions should match specific security requirements.

When rotation fails, rolling back to the prior version is acceptable **only if it is still valid, its key was not compromised, and policy permits**. Never roll back to an expired, revoked, or wrong-SAN certificate just to "restore service." If all existing certificates are invalid, switch to incident recovery and issue fresh valid material.

## 9. Common errors, alerts, and contingency plans

| Symptom | Potential cause | Action |
| --- | --- | --- |
| Vault returns 403 during reissuance | Expired token, broken workload auth, policy lacks `update` on `pki/issue/<role>` | Inspect auth/token flow and exact endpoint policy; never log tokens |
| Vault returns 400 | CN/SAN rejected by role, TTL exceeds cap, invalid CSR | Check role, request, SANs, and issuer limits |
| API returns new cert but TLS still serves old serial | Wrong TLS termination layer updated, reload missed, or a replica skipped | Compare runtime certs across instances; re-trigger reload via supported mechanism |
| TLS handshake fails right after reload | Private key mismatches leaf, missing chain, wrong SAN/EKU, untrusted CA | Validate in staging, restore valid bundle, and inspect chain/hostname |
| New cert expires earlier than expected | CA nearing expiration, role/backend TTL cap | Read actual `Not After` on the leaf and monitor intermediate CA expiry |
| Mass rotation spikes load on Vault | All workloads reissue at the exact same moment | Adjust cadence, add jitter, cap concurrency, and use backoff retries |
| Vault outage during rotation | Timeout, 429, 5xx, network partition, or leader failover | Keep valid existing certificate, use bounded retries, alert before expiry; fail closed if no valid cert remains |

Monitoring should distinguish at least three signals:

- **`certificate_remaining_seconds`**: remaining lifetime of **the actively served certificate**, not only a newly issued certificate from Vault.
- **`certificate_rotation_last_success_timestamp`** and failure counts/durations for issuance, staging, reload, and handshakes; logs should contain only policy-approved non-sensitive role, hostname, issuer ID/serial/fingerprint.
- **Consistency** across replicas: how many instances still serve the old serial vs. new serial, rollout completion time, and alerts when thresholds are exceeded.

These metric names are observability examples, **not built-in Spring Vault metrics**. Export them via Micrometer/Prometheus and configure multi-tier alerts, such as early warnings at the rotation threshold and urgent alerts near expiration or after all retries fail.

## 10. Lifecycle integration testing

A lab setup should use a test Vault instance with pre-configured PKI/issuer/role and a test Spring Boot HTTPS application. Keep PKI admin accounts separate from workload certificate-issuance accounts.

| Scenario | How to test | Pass criteria |
| --- | --- | --- |
| Basic issuance | Call `VaultPkiOperations.issueCertificate` twice with the same CN | Two calls produce certificates with distinct serials and valid SAN/TTL |
| Unauthorized | Workload lacks `pki/issue/orders-server` | API fails with authorization error; no certificate generated/deployed |
| Invalid CN/SAN | Request domain outside `allowed_domains` | Vault rejects request per role |
| Keypair rotation | Issue new cert + key and inspect with OpenSSL | Leaf public key matches new private key, not the old key |
| TLS reload succeeds | Place new material into a supported Spring Boot SSL bundle | New handshake to server sees new serial/fingerprint; HTTPS health OK |
| Reload fails | Simulate unsupported consumer or skip activation | Runtime monitoring detects stale serial and does not report rotation complete |
| Vault outage while valid | Disconnect Vault during rotation window | Service keeps using valid existing cert, retries, alerts, and writes no empty files |
| Near-expiry issuance | Request TTL/issuer near expiration | Guard policy blocks installing a certificate with insufficient remaining lifetime |
| mTLS client | Rotate client cert and open a fresh mTLS connection | Server accepts expected client identity, EKU/CA, and authorization policy |
| CA change | Rotate issuer per plan and update truststore | Clients trust both chains during transition before retiring old CA per gate |

When writing automated tests, do not assert only on `issueCertificate` outputs. Prove **before/after** state via X.509 certificates read from a TLS socket, and test happy paths, rollbacks, and failure paths separately. Tests must not hardcode specific serials or timestamps from Vault, as those values are dynamic.

## 11. Practical deployment checklist

Before rollout, owners should be able to answer:

1. **Who owns renewal?** Java scheduler, dedicated controller, cert-manager, sidecar, or platform tooling? Only one owner should actively renew a given TLS asset set.
2. **Who owns the key?** Does Vault generate/return the bundle, or does the workload/HSM generate keys and send CSRs? Where and for how long is the private key protected?
3. **Where is the TLS path?** Spring Boot, ingress, proxy, or outbound client? Which cert/keystore/truststore does each layer use?
4. **When do we rotate?** Threshold computed from actual `Not After`, with safety margin, jitter, retry/backoff, and pre-expiry alerts.
5. **How do we know it succeeded?** Serial/fingerprint on a fresh handshake, readiness, and hostname/CA checks across all replicas.
6. **What happens on failure?** Never overwrite active valid material before validation; roll back only to trusted valid certs; handle Vault unavailability cleanly.
7. **When do we revoke old certs?** Routine rotation differs from key compromise; revocation permissions and CRL/OCSP distribution must be clear.

Keep the core principle in mind: **Vault PKI issues the new certificate; the deployment pipeline places it into the right TLS component; a real handshake confirms the entire transition took effect.** With Spring Vault, every step must respect workload authorization, token lifecycles, keypair consistency, and resilience when Vault is temporarily unreachable.

### Self-check questions

1. Why cannot running `vault lease renew` extend `Not After` on an actively served X.509 certificate?
2. How do `pki/issue/<role>` and `pki/sign/<role>` differ regarding where the private key resides?
3. After `VaultPkiOperations.issueCertificate` succeeds, what additional steps are needed for a Spring Boot server to serve the new certificate?
4. Why can updating `tls.crt` before `tls.key` cause TLS failures, and how can that be prevented?
5. When the same CA continues issuing new leaf certificates, do client truststores need to change? In what scenario does that answer change?
6. Which metrics or checks verify the difference between "Vault issued a new cert," "files updated," and "TLS runtime serves the new cert"?

### References

- [HashiCorp Vault — Set up and use the PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki/setup)
- [HashiCorp Vault — PKI Secrets Engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki)
- [HashiCorp Vault — PKI considerations](https://developer.hashicorp.com/vault/docs/secrets/pki/considerations)
- [Spring Vault — PKI and VaultPkiOperations](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — VaultPkiOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultPkiOperations.html)
- [Spring Boot — SSL bundles and reloading](https://docs.spring.io/spring-boot/reference/features/ssl.html)
