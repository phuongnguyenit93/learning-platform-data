# Revoking Certificates by Serial Number

## 1. Why revoke a certificate before expiration?

An X.509 digital certificate has a validity interval from `notBefore` to `notAfter`. During this window, verifiers can accept the certificate provided the trust chain, key usage, subject identity, and other checks pass. Yet there are situations where a certificate must **stop being trusted before it expires**:

- A server or client private key is compromised or suspected of exposure.
- A host, workload, service account, or employee is no longer authorized to use the certificate.
- A certificate was issued with the wrong domain name, wrong identity, or wrong policy.
- A component's keys/configuration need emergency replacement after an incident.

**Certificate revocation** is the operation by which a CA records that an issued certificate is no longer trusted from the time of revocation onward. With the **HashiCorp Vault PKI secrets engine**, a common method is sending the certificate's **serial number** to the `pki/revoke` endpoint.

In the **Spring Vault** module, Java applications can call this endpoint via `VaultTemplate`/`VaultOperations`. However, API success is only part of the workflow: for the certificate to actually be rejected, verifiers must also consume revocation information—such as CRL or OCSP—according to their trust verification configuration.

**Lesson objectives:** after reading, you will be able to identify the serial to revoke, grant scoped Vault permissions, invoke revocation via CLI/HTTP/Java, verify revocation enforcement, and design an auditable incident-response workflow.

## 2. Foundations: serial, issuer, CA, and revocation status

### 2.1. How does a serial number identify a certificate?

In the X.509 model, a serial number is assigned by the CA and must be interpreted **within the scope of the issuing CA (issuer)**. Two certificates sharing the same common name (`CN`) can have different serials; a service reissuing a certificate also receives a new certificate with a new serial.

Example business metadata to persist upon certificate issuance:

| Attribute | Illustrative example | Meaning |
| --- | --- | --- |
| PKI mount | `pki-app` | Identifies the secrets engine managing the certificate |
| Issuer | `app-intermediate-ca` | Issuing CA; needed to distinguish when multiple CAs exist |
| Serial number | `4a:6f:12:9b:...` | Identifies the certificate to revoke within the CA scope |
| Subject/SAN | `orders.internal.example` | Identity recorded on the certificate; does not replace serial |
| `notAfter` | `2027-02-01T00:00:00Z` | Normal expiration timestamp |
| Internal status | `ACTIVE`, `REVOKE_REQUESTED`, `REVOKED` | Application tracking state; does not replace PKI proof on its own |

In applications spanning multiple PKI mounts or CAs, store at least **the corresponding mount/issuer alongside the serial**. Never store only `CN` or hostname and guess which certificate to revoke. Revoking the wrong serial can affect another certificate or fail to locate the intended certificate.

Serials are commonly represented as hexadecimal strings, possibly with delimiters. **Prefer preserving the exact `serial_number` value returned by Vault at issuance.** Do not convert it into Java `int`/`long` integers: serials can be much wider than those types. If normalization or format conversion is required, verify the input format supported by your Vault version.

### 2.2. Revocation, expiration, and key deletion are distinct actions

- **Expiration:** the clock passes `notAfter`; verifiers reject expired certificates without any revoke operation.
- **Revocation:** the CA marks a specific certificate as invalid prior to or during its validity window; this does not directly modify `notAfter` inside already-issued PEM files.
- **Certificate reissuance/rotation:** creates a new certificate, typically with a new keypair; the old certificate is actually revoked only if an explicit revoke operation occurs.
- **Deleting or replacing keys in the application:** does not automatically generate X.509 revocation records at the CA.
- **Vault tokens/leases:** expiring or revoking the Vault token used to call APIs does not implicitly revoke previously issued X.509 certificates.

Revocation generally has no safe "undo" operation to restore a certificate. When a certificate is revoked by mistake or during an incident, the right remediation is to **issue a new certificate** and redeploy the new identity.

## 3. Certificate revocation flow with Vault PKI

~~~mermaid
sequenceDiagram
    autonumber
    participant Operator as Security/Operations
    participant Service as Spring Boot revoke service
    participant Vault as Vault PKI
    participant Store as Inventory/Audit DB
    participant Peer as TLS verifier

    Operator->>Service: Request revocation of certificateId + reason
    Service->>Store: Look up mount, issuer, serial; verify authorization
    Store-->>Service: pki-app + matching serial
    Service->>Vault: POST /v1/pki-app/revoke {serial_number}
    Note over Service,Vault: HTTPS + workload Vault token
    Vault-->>Service: Return revocation record response
    Service->>Store: Record status + timestamp + audit metadata
    Service-->>Operator: Result and correlation reference
    Vault-->>Peer: Revocation info via CRL/OCSP
    Peer->>Peer: Check certificate and revocation status
~~~

The diagram has two distinct phases:

1. **Vault records the revocation:** the request is authenticated, authorized, and processed by the PKI engine managing the certificate.
2. **Consuming systems learn of the revocation:** clients, reverse proxies, gateways, or TLS peers must fetch and actively check revocation data before trusting the certificate.

Never assume every active TLS connection drops immediately when the Vault API returns success. CRL/OCSP usage, cache lifetimes, and each verifier's revocation-checking policy dictate when the effect takes hold.

## 4. Prerequisites and access permissions

Assume the environment already provides:

- Vault initialized and unsealed, reachable over HTTPS from the application.
- PKI secrets engine mounted at `pki-app`, with CA/issuer and issuance roles previously provisioned by admins.
- Target certificate managed by that CA; its serial stored in inventory upon issuance.
- A revocation workload identity with a least-privilege Vault policy and suitable login mechanism (Kubernetes auth, AppRole, JWT/OIDC, etc.).
- Verifiers configured with a CRL/OCSP checking strategy per system security requirements.

### 4.1. Policy permitting only revocation

Example HCL policy for a dedicated revocation service on a single mount:

~~~hcl
# pki-revoker.hcl
path "pki-app/revoke" {
  capabilities = ["update"]
}
~~~

Administrator writes the policy:

~~~bash
vault policy write pki-revoker pki-revoker.hcl
~~~

For `POST /v1/pki-app/revoke`, the `update` capability is required. Do not grant `create`/`update` on `pki-app/roles/*`, `pki-app/root/*`, `pki-app/issuers/*`, or all of `pki-app/*` just to revoke by serial.

Crucially, enforce **two-tier authorization**: Vault policy restricts **which workload** can call revoke; the Java business layer must still verify **which user or job** is authorized to request revocation of **which certificate**. An HTTP endpoint accepting arbitrary serials and forwarding them directly under a revoker token can be abused for mass certificate revocation.

Across multiple teams or environments, use separate PKI mounts and separate tokens to isolate blast radius. Within one mount, permission on `pki-app/revoke` essentially covers every serial that endpoint handles; the application must enforce ownership rules over its managed certificates.

### 4.2. Binding the token to a workload

For example, for a job running on Kubernetes, a Vault auth role can map ServiceAccount `pki-revoker` in namespace `security-ops` to policy `pki-revoker`:

~~~bash
# Run only by an administrator after auth/kubernetes is configured.
vault write auth/kubernetes/role/pki-revoker \
  bound_service_account_names=pki-revoker \
  bound_service_account_namespaces=security-ops \
  token_policies=pki-revoker \
  token_ttl=30m
~~~

Spring Vault uses the matching `ClientAuthentication` mechanism for the infrastructure and manages session/token lifecycles appropriately. Avoid root tokens, long-lived tokens embedded in source code, or logging tokens. Separately control who can modify Kubernetes ServiceAccounts, Vault roles, and Vault policies.

## 5. Identifying the exact serial number to revoke

### 5.1. Capturing the serial from issuance results

When an application or tool issues a certificate via Vault PKI `pki-app/issue/<role>`, the response typically includes `data.serial_number`, `data.certificate`, `data.issuing_ca`, and key material depending on issuance mode. Example Java logic:

~~~java
VaultResponse issued = vaultOperations.write(
        "pki-app/issue/service-client",
        Map.of("common_name", "orders.internal.example", "ttl", "24h"));

if (issued == null || issued.getData() == null) {
    throw new IllegalStateException("Missing PKI issue response");
}

String serial = (String) issued.getData().get("serial_number");
if (serial == null || serial.isBlank()) {
    throw new IllegalStateException("PKI response does not contain serial");
}

// Save serial + mount/issuer + certificateId to an access-controlled inventory.
// Never log all of issued.getData(): it may contain private_key.
~~~

This snippet illustrates only **how to extract the serial**; issuance itself belongs to its own permission and workflow. When Vault returns a private key in the response, strictly protect memory, transport, storage, and logs. Never use a revocation policy to issue certificates.

### 5.2. Cross-checking from an existing PEM file

If you already hold the certificate file of the workload or host to revoke:

~~~bash
openssl x509 -in service-cert.pem -noout -serial -issuer -subject -dates
~~~

This command inspects serial and issuer from the certificate. OpenSSL may display serials as a continuous hex string, whereas Vault typically formats serials with separators. When converting formats, cross-check against inventory or issuance responses; **do not accidentally submit the serial of an intermediate CA, another leaf, or another mount**.

For certificate chains, verify you are reading the **leaf certificate** to revoke, not `ca.pem`. Revoking a CA/intermediate is a wide-impact event requiring dedicated incident response and assessment of all child certificates.

## 6. Revoking by serial via Vault CLI and HTTP API

Suppose a sample serial issued under mount `pki-app` is:

~~~text
4a:6f:12:9b:23:cd
~~~

This is an illustrative value; in practice, use the exact serial from the target certificate's data.

### 6.1. Using the Vault CLI

~~~bash
# Use a Vault login session holding the pki-revoker policy.
vault write pki-app/revoke serial_number="4a:6f:12:9b:23:cd"
~~~

Vault returns operation result fields, which can include revocation timestamp `revocation_time`. Timestamps recorded for internal audit must come from the actual response; do not assume the client machine's clock equals the time recorded by the CA.

This is a state-changing operation with security impact, so before running in production verify the request, certificate identity, reason, and operator authorization.

### 6.2. Calling the HTTP API

~~~http
POST /v1/pki-app/revoke HTTP/1.1
Host: vault.internal.example
X-Vault-Token: <workload-token>
Content-Type: application/json

{
  "serial_number": "4a:6f:12:9b:23:cd"
}
~~~

A successful response typically returns revocation details inside `data`. Abbreviated example:

~~~json
{
  "data": {
    "revocation_time": 1790000000
  }
}
~~~

The `revocation_time` value in the example only illustrates Unix timestamp format, **not an executed result**. Depending on Vault version and PKI configuration, additional fields may be returned.

In both CLI and HTTP calls, identify the exact mount. `pki-app/revoke` and `pki/revoke` are distinct paths when an environment hosts two PKI mounts; do not substitute arbitrarily.

## 7. Implementing with Spring Vault

Spring Vault provides `VaultOperations` to call Vault endpoints, with `VaultTemplate` as a standard implementation. The snippet below keeps the PKI endpoint as a logical path **without the `/v1/` prefix**, since Spring Vault handles that API URL prefix.

### 7.1. Service to revoke by serial

~~~java
package com.example.security.pki;

import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PkiCertificateRevocationService {

    private static final String REVOKE_PATH = "pki-app/revoke";

    // Accepts hex and separators; caps request length.
    // Do not alter the serial value once verified from the issuance source.
    private static final Pattern SERIAL_PATTERN =
            Pattern.compile("[0-9a-fA-F:-]{1,256}");

    private final VaultOperations vaultOperations;

    public PkiCertificateRevocationService(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public RevocationReceipt revokeBySerial(String serialNumber) {
        Objects.requireNonNull(serialNumber, "serialNumber");
        String serial = serialNumber.trim();

        if (!SERIAL_PATTERN.matcher(serial).matches()) {
            throw new IllegalArgumentException("Invalid certificate serial");
        }

        VaultResponse response = vaultOperations.write(
                REVOKE_PATH,
                Map.of("serial_number", serial));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Vault PKI response");
        }

        Object rawTime = response.getData().get("revocation_time");
        if (!(rawTime instanceof Number time)) {
            throw new IllegalStateException(
                    "Vault PKI response has no revocation_time");
        }

        return new RevocationReceipt(
                serial, Instant.ofEpochSecond(time.longValue()));
    }

    public record RevocationReceipt(
            String serialNumber, Instant revokedAt) {}
}
~~~

This snippet uses `record` syntax and pattern matching suitable for Java 17+. On older Java versions, use POJOs and traditional type checks.

**Key points:**

- `REVOKE_PATH` should come from controlled deployment config if the app supports multiple PKI mounts. Never build paths dynamically from client HTTP parameters.
- `serial_number` belongs in the **JSON body**, never appended to the URL. It should originate from inventory/issuance records and be verified against the issuer before calling.
- `revocation_time` should be read from the Vault response when present. Contract violations must raise errors; audits should distinguish "Vault may have recorded it" from "the app read the receipt."
- Handle all Spring Vault HTTP/permission/connection errors at the caller layer. Never mark success merely because the request was sent.
- Only services that have verified business authorization should invoke `revokeBySerial`. Never expose an open endpoint accepting arbitrary serials.

**About input validation:** the illustrative regex is only a basic filter. It does not prove the serial exists, belongs to the right CA, or fits every Vault version's rules. Resolving **certificateId → mount + issuer + serial** in a trusted datastore is the essential check.

### 7.2. Integrating into a business workflow

Suppose a table `issued_certificates` stores `id`, `mount`, `issuer`, `serial`, `owner`, and `status`. The application layer should coordinate as follows:

~~~java
// Pseudocode: the interfaces below belong to the application, not Spring Vault.
void revokeCertificate(UUID certificateId, Operator operator, String reason) {
    IssuedCertificate cert = certificateStore.findById(certificateId)
            .orElseThrow();

    authorization.checkCanRevoke(operator, cert);
    requireApprovedReason(reason);
    verifyExpectedMountAndIssuer(cert);

    audit.recordRevocationRequested(operator, cert.id(), reason);

    // Must handle intermediate states when Vault processed the request
    // but persisting to the DB or receiving the response failed.
    var receipt = revocationService.revokeBySerial(cert.serial());

    certificateStore.markRevoked(cert.id(), receipt.revokedAt());
    audit.recordRevocationConfirmed(operator, cert.id(), receipt.revokedAt());
}
~~~

Because this is a network call to an external system, updating the DB and revoking in Vault **do not form an atomic distributed transaction**. In production, persist the intent and intermediate states, implement reconciliation, guard against duplicate processing on the app side, and plan recovery if DB writes fail or connections drop after Vault processed the revocation.

If an API timeout occurs after sending the request, you cannot assume the request never reached Vault. Before retrying automatically, inspect recorded state and idempotency behavior for your Vault version; do not assume repeated revoke calls always return identical outputs.

### 7.3. Spring Vault client configuration and token lifecycle

The application can obtain `VaultOperations` via a `VaultTemplate` bean configured by Spring Vault/Spring Cloud Vault with:

- Appropriate HTTPS endpoint and truststore.
- Workload-specific `ClientAuthentication`; each service must have its own identity.
- Re-authentication or session/token management per auth method; token TTLs must be monitored.
- Timeouts, bounded retries for transient errors, and concurrency limits on revoke calls.

A token may expire or be revoked while an already-revoked certificate remains revoked. Conversely, **revoking a Vault token does not revoke X.509 certificates**. Track these two lifecycles independently, especially during offboarding or key-compromise response.

## 8. Checking revocation via CRL and OCSP

### 8.1. What is a CRL?

A **Certificate Revocation List (CRL)** is a CA-published list containing revoked serial numbers and related metadata. Clients fetch the CRL issued by the matching CA, verify the CRL's signature and validity window, and check the certificate's serial.

Some certificates contain **CRL Distribution Points (CDP)** indicating where to retrieve the CRL. Vault PKI has URL configuration to embed corresponding distribution locations into issued certificates. Example:

~~~bash
# Run only by PKI admins in an environment with properly designed URLs.
vault write pki-app/config/urls \
  issuing_certificates="https://pki.example.internal/v1/pki-app/ca" \
  crl_distribution_points="https://pki.example.internal/v1/pki-app/crl" \
  ocsp_servers="https://pki.example.internal/v1/pki-app/ocsp"
~~~

The URLs above are examples only. Depending on Vault configuration, issuers, HA/replication, and API version, distribution paths may differ. They must be reachable by **certificate verifiers**; a URL reachable only internally inside Vault does not help external clients fetch the CRL.

You can inspect a published PEM CRL using:

~~~bash
# Illustrative URL: requires valid TLS and matching PKI endpoint config.
curl --fail --silent --show-error \
  "https://pki.example.internal/v1/pki-app/crl/pem" \
  -o current-crl.pem

openssl crl -in current-crl.pem -noout -text
~~~

Look for the target serial in the list while verifying the CRL is signed by the right CA, currently valid, and up to date. `openssl crl -text` prints diagnostic data; a verifier must perform proper signature/issuer/validity checks rather than grepping a serial string in an unverified file.

### 8.2. What is OCSP?

**Online Certificate Status Protocol (OCSP)** lets verifiers query the status of an individual certificate from an appropriate responder rather than downloading the entire CRL. Vault PKI can serve an OCSP endpoint depending on deployment version/config; certificates commonly advertise it via **Authority Information Access (AIA)**.

OCSP, CRLs, and caching have distinct characteristics. Never claim "once revoke returns, every TLS client immediately rejects the cert": a client may have revocation checking disabled, hold stale CRL/OCSP caches, or exhibit *soft-fail* behavior when the status endpoint is unreachable.

### 8.3. Practical consequences of revocation

| Situation | Operational meaning |
| --- | --- |
| Vault returns revoke success | CA recorded the request; verify the revocation status distribution channel |
| CRL contains the revoked serial | Clients checking the right CRL can now detect the revoked certificate |
| OCSP returns revoked status | Clients configured for OCSP can reject that certificate |
| Client does not check CRL/OCSP | Certificate may still be accepted if other checks pass |
| Active TLS connections | Not necessarily terminated immediately; separate connection termination or access revocation may be needed |
| Client uses cached CRL/OCSP | Propagation lag persists until the verifier refreshes per its policy |

For sensitive systems, explicitly test **revocation checking** on the actual client libraries, JVM/TLS stacks, ingress controllers, service meshes, load balancers, or network appliances in production. Never test only the Vault API and assume TLS policy enforcement follows automatically.

## 9. Incident handling, API errors, and monitoring

### 9.1. Classify errors before acting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| HTTP `403` | Token lacks `update` on `pki-app/revoke` or bound to wrong policy | Check auth role, token policy, and mount; never grant a root token as a workaround |
| HTTP `400` | Invalid serial, unrecognized serial, or rejected input state | Check serial from issuance, CA/issuer, and actual request |
| HTTP `404` | Wrong PKI mount, missing endpoint, or missing resource | Verify mount and active PKI configuration |
| HTTP `429`/`5xx` | Rate limiting or Vault/infrastructure failure | Use bounded backoff retries and monitor availability |
| Timeout/connection reset | Request processing state uncertain | Reconcile before retrying; do not immediately mark final failure |
| Vault succeeds, client still accepts cert | CRL/OCSP delay, cache, or client has revocation checks disabled | Check distribution URLs, CRL/OCSP, and actual trust configuration |

Do not handle every exception by returning `REVOKED`. In particular, a timeout does not reveal whether Vault recorded the revocation; recording an intermediate state like `UNKNOWN`/`RECONCILIATION_REQUIRED` supports investigation and reconciliation.

### 9.2. Audit and metrics

For each revocation request, the system should securely record:

- `certificateId`, PKI mount/issuer, serial, and owner identity.
- Who requested, who approved (if required), reason, and request timestamp.
- Business correlation/idempotency key, Vault response outcome, and recorded timestamp.
- Reconciliation status and when CRL/OCSP reflected the revocation per system checks.

Track revocation counts by outcome, `403`/`4xx`/`5xx` rates, p95/p99 latency, token authentication failures, CRL freshness, and responder reachability. Avoid logging private keys, Vault tokens, full certificate issuance payloads, or unnecessary data. Vault audit logs and business audit logs serve complementary purposes.

### 9.3. When a private key is actually compromised

If an active compromise is underway, treat it as an incident response workflow:

1. Identify the exact certificate, CA, and where it is deployed; isolate affected key versions and workloads.
2. Revoke the certificate and confirm Vault's response.
3. Publish/refresh revocation status; verify CRL/OCSP reachability from TLS peers.
4. Stop using the old keypair, lock or isolate affected workloads, and sever untrusted connections if needed.
5. Generate a new keypair, issue a new certificate under proper permissions, and deploy in a controlled rollout.
6. Preserve incident evidence and verify the old certificate is rejected at critical verification points.

Do not retain the old private key just because the new certificate carries the same domain name as the previous one.

## 10. Integration testing with Vault PKI

To test real behavior, use an isolated test Vault with dedicated test PKI mounts/CAs/roles. Never issue and revoke production certificates just to test code.

Cases to verify:

1. **Happy path:** issue a test leaf certificate, record its serial, call `revoke` via Spring Vault with a revoke-only token, and verify the response and recorded state.
2. **CRL publication:** download the matching CA's CRL after revocation, verify its signature/validity, and confirm the serial appears; CRL rebuild delay may depend on engine configuration.
3. **Authorization:** tokens with issue-only or read-only permissions cannot call `pki-app/revoke`.
4. **Wrong target:** non-existent serials, serials from another mount, or mismatched issuers are detected and handled without marking the target certificate revoked.
5. **Network errors:** simulate a timeout after sending the request; verify internal state supports reconciliation rather than misreporting.
6. **TLS endpoint:** configure a client with real CRL/OCSP checking and confirm the old certificate is rejected after revocation propagates.
7. **Token and lease:** expiring the Vault token does not expire or revoke the X.509 certificate; test the two lifecycles separately.

Sketch of a JUnit/AssertJ test (assuming a fixture configured the test Vault and created a certificate):

~~~java
@Test
void revokesCertificateBySerial() {
    String serial = testCertificate.serialNumber();

    var receipt = revocationService.revokeBySerial(serial);

    assertThat(receipt.serialNumber()).isEqualTo(serial);
    assertThat(receipt.revokedAt()).isNotNull();

    // Fixture waits/reconciles the matching CRL, then verifies status
    // via CRL or OCSP checks configured for the test CA.
    assertThat(testPkiVerifier.isRevoked(serial)).isTrue();
}
~~~

This is a test structure example, not a standalone runnable test: `testCertificate` and `testPkiVerifier` are fixtures you must implement. Avoid fixed `Thread.sleep` waits for CRL updates; use bounded polling on observable state, and capture failure diagnostics on timeout.

## 11. Hands-on exercise: revoking a workload's client certificate

**Context:** the `orders-worker` service uses mTLS to call an internal API. The workload is decommissioned; you need to revoke its active certificate even though it has not yet reached `notAfter`.

Perform step by step in a test environment:

1. Issue a client certificate from PKI mount `pki-app` using a test role; record serial, issuer, owner, and expiration.
2. Create policy `pki-revoker` with only `update` on `pki-app/revoke` and authenticate with a test workload identity.
3. From Spring Vault, call `PkiCertificateRevocationService.revokeBySerial(serial)`; store the revocation timestamp and audit record.
4. Check the corresponding CRL/OCSP and confirm the serial is treated as revoked by a verifier with revocation checking enabled.
5. Attempt a new mTLS connection with the revoked certificate to observe rejection; also verify another unrevoked test certificate remains valid.
6. Attempt calling revoke with an unauthorized token and with a wrong serial; confirm neither reports success.
7. Issue a new certificate for the replacement workload using a fresh keypair and update inventory.

**Self-check questions:**

1. Why cannot `CN` and serial be used interchangeably when requesting revocation?
2. Why store both PKI mount/issuer and serial in a multi-CA system?
3. How does `vault write pki-app/revoke serial_number=...` differ from revoking a Vault token?
4. After Vault returns success, why might some TLS clients still accept the certificate?
5. If connectivity drops right during a revoke call, how do you avoid misreporting success/failure?
6. Why does a revoke-only token still need a business-layer authorization check in Spring Boot?

## 12. Conclusion

Revoking certificates by serial number is a critical security administration operation in **Vault PKI**. To perform it reliably, Java applications must accurately identify **mount + issuer + serial**, use **VaultTemplate/VaultOperations** with least-privilege `update` permission on the corresponding `pki/revoke` endpoint, persist auditable outcomes, and handle uncertain states during network failures.

Equally important is **enforcement at the certificate verifier**: CRL/OCSP must be configured, distributed, and actively checked by TLS peers. With Spring Vault, certificate protection combines workload authentication, authorization, token lifecycle tracking, PKI operations, error handling, monitoring, and end-to-end integration testing from issuance until old certificates are rejected.
