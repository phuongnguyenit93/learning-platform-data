# Test certificate renewal

Test certificate renewal is the process of verifying that issuing, deploying, and transitioning to a new digital certificate proceeds with the right identity, right key, right trust chain, and zero service disruption. A successful renewal does not merely mean the CA issued a new certificate file. The application must load the matching certificate/private key, clients must validate the chain and hostname, mTLS must preserve the right identity, revocation state must be accurate, and new connections must actually serve the new certificate.

Certificate renewal must also be distinguished from key rotation. Renewal may reuse the current key pair or generate a new key pair and submit a new CSR. Replacing only the certificate without rotating the private key leaves residual risk if the old private key was exposed. Conversely, changing the key pair without updating certificates, trust stores, pinning, or consumers can break TLS handshakes.

In cryptographic key management, renewal testing must cover both the PKI lifecycle and application operations: CSR, CA policy, certificate profile, chain validation, SAN/EKU/key usage, validity, clock skew, secret/key storage, reload, rollout, revocation, monitoring, and rollback. This lesson presents a testing strategy from unit tests to production canaries, Java examples, a test matrix, and ways to avoid common mistakes.

## 1. Objectives of certificate renewal testing

A well-tested renewal workflow must prove:

- The new certificate is issued for the exact subject/SAN and workload identity.
- The CSR is created from the intended key pair; the corresponding private key remains inside its security boundary.
- The CA issues the certificate per approved profile, with valid algorithms and extensions.
- The certificate chain leads to the trust anchor clients are expected to trust.
- Hostname verification, EKU, key usage, validity, and policy constraints all pass.
- The application loads the matching certificate and private key without mixing files or versions.
- Fresh TLS/mTLS handshakes succeed after rollout.
- Existing connections, connection pools, and session resumption are handled as designed.
- Renewal introduces no gap between the old and new certificates.
- The old certificate is revoked/retired only after consumers migrate, except during compromise requiring immediate containment.
- Monitoring detects delayed renewals, issuance failures, reload failures, and expiring certificates.
- Audits record serial, fingerprint, issuer, validity, key reference, and deployment reference without leaking the private key.

Tests must verify both success and failure paths. A CA API returning HTTP 200 or a new `.crt` file appearing on disk does not prove the service is serving that certificate.

## 2. How certificate renewal and key rotation differ

A certificate binds a public key to an identity and is signed by a CA. A private key is the material used to prove possession of the key pair, such as signing handshakes or data. Renewal replaces the certificate; key rotation replaces the key pair/material. The two activities may occur together or independently.

| Scenario | Certificate | Key pair | Risks to test |
|---|---|---|---|
| Renew same key | New certificate, public key unchanged | Reuses private/public key | If old private key is compromised, renewal does not remediate it |
| Renew with new key | New certificate, new public key | Generates new key pair | Must update keystore, HSM reference, pinning, and consumers |
| CA/intermediate change | Issuer/chain changes | Key may stay or change | Clients must trust new chain prior to deployment |
| Identity/SAN change | Subject/SAN/extensions change | Key may stay or change | May alter the authenticated identity scope |
| Emergency replacement | New certificate, possibly new key | Typically generates new key pair on key compromise | Must revoke old certificate and handle urgent consumer updates |

Renewing with the same key reduces technical churn while extending private key lifetime. For high-value certificates, evaluate generating a new key pair per cryptoperiod and policy. If a private key is suspected exposed, never treat same-key renewal as remediation.

## 3. Components in the renewal workflow

A typical workflow includes these steps:

1. Scheduler detects an approaching expiration or change request.
2. Workload identity authenticates to the CA/ACME service or certificate management platform.
3. Key pair is generated in the appropriate HSM, KMS, keystore, or runtime.
4. CSR is created and signed with the corresponding private key.
5. CA verifies domain/identity ownership and applies issuance policy.
6. CA issues the leaf certificate along with the intermediate chain.
7. Certificate is checked for profile, chain, validity, and key match.
8. Certificate/key is written to secret store, keystore, or HSM reference.
9. Application loads the new config and reloads the TLS context.
10. Health check verifies handshake using the new certificate.
11. Consumers and clients are monitored during the overlap window.
12. Old certificate is retired or revoked per policy.

```mermaid
flowchart TD
    A[Renewal trigger] --> B[Resolve identity and certificate profile]
    B --> C[Generate or select key pair]
    C --> D[Create and sign CSR]
    D --> E[CA authorization and issuance]
    E --> F[Validate certificate and chain]
    F --> G[Store certificate + key reference]
    G --> H[Deploy and reload TLS context]
    H --> I{Fresh TLS/mTLS handshake passes?}
    I -->|No| J[Keep old cert active / rollback]
    I -->|Yes| K[Canary and monitor consumers]
    K --> L{All consumers migrated?}
    L -->|No| M[Continue overlap and investigate]
    L -->|Yes| N[Retire or revoke old certificate]
```

Tests should attach a correlation ID across scheduler, CSR, CA issuance, secret version, deployment, and handshake. This traces from the renewal request to the certificate actually observed by clients.

## 4. Defining the certificate profile before testing

You cannot verify renewal without knowing what certificate is expected. Each profile should define:

- Permitted identity/subject and SANs.
- Certificate type: server TLS, client mTLS, code signing, document signing, CA, or service identity.
- Expected issuer/CA and trust anchor.
- Key algorithm, key size/curve, and signature algorithm.
- Key Usage (KU) and Extended Key Usage (EKU).
- Basic Constraints, path length, and name constraints if applicable.
- Validity period, renewal window, and overlap duration.
- Certificate policy OIDs, name constraints, or profile-specific extensions.
- Key storage: HSM, KMS, PKCS#11, PKCS#12, or protected keystore.
- Private key exportability and key ownership.
- Revocation mechanism: CRL, OCSP, stapling, or other policy.
- Client population, pinning behavior, and trust store distribution.

The profile must come from a managed, versioned configuration source. Never extract expected SAN or EKU from the newly issued certificate and treat it as the expected baseline; that only checks self-consistency, not policy compliance.

## 5. Testing the CSR

A CSR (Certificate Signing Request) contains the public key, subject, and requested attributes; the CSR is signed by the corresponding private key to prove proof-of-possession. The CA must still apply its own policy and is not obligated to accept every extension requested in the CSR.

Required checks:

- CSR parses cleanly and its CSR signature is valid.
- Public key in the CSR matches the approved algorithm, key size/curve, and profile.
- Subject/SANs match the approved identity.
- No out-of-scope wildcard SANs or DNS/IP entries.
- Requested extensions do not widen permissions outside policy.
- CSR was created by a workload identity permitted to request the certificate.
- Corresponding private key stays inside the intended boundary.
- CSR contains no unnecessary sensitive data in subject/attributes.
- CSR ID/request ID links to the issuance event.

With ACME, test the challenge flow such as HTTP-01, DNS-01, or TLS-ALPN-01 per design. Passing a challenge proves domain control under that mechanism, not certificate profile compliance or key custody.

## 6. Checking that the key pair matches the certificate

The certificate holds the public key. The application must load the matching private key. If a new certificate file is paired with an old private key or a keystore alias points to the wrong entry, TLS handshakes can fail or the system may present the wrong identity.

Verify by confirming the certificate's public key corresponds to the key pair. For RSA, modulus/exponent can be compared where appropriate; a more general method uses the private key to sign a test challenge and verifies with the public key in the certificate. For non-exportable HSM keys, execute the sign operation inside the HSM and verify with the issued public key; never export the private key for comparison.

Do not log private keys, encoded key bytes, or challenges containing business data. Test challenges should be synthetic random bytes carrying a request ID and kept out of production payloads.

## 7. Checking certificate fields

Upon receiving a certificate, inspect at least:

| Field | Check |
|---|---|
| Serial number | Valid value and unique within issuer scope per CA policy |
| Issuer | Approved CA/intermediate |
| Subject | Matches profile; do not rely on Subject instead of SAN for modern hostname verification |
| Subject Alternative Name | Contains required DNS/IP/URI identities and no extraneous identities |
| Not Before / Not After | Falls within validity window with sufficient overlap |
| Public key | Matches algorithm, key size/curve, and private key |
| Signature algorithm | Policy-approved; no weak/deprecated algorithms |
| Key Usage | Matches purpose, e.g., digitalSignature or keyEncipherment per profile |
| Extended Key Usage | Has serverAuth/clientAuth/codeSigning matching use case |
| Basic Constraints | Leaf certificate must be CA:FALSE if required by profile |
| Certificate Policies | Correct OID/profile if used by the organization |
| Authority/Subject Key Identifier | Links issuer/subject keys accurately across the chain |
| CRL Distribution Points / AIA | Valid revocation/issuer URLs and info per profile |

Not every certificate needs every extension. The expected profile must specify which extensions are mandatory, prohibited, or optional. Test both missing extensions and unexpected extra extensions.

## 8. SAN, hostname, and identity verification

For TLS servers, clients verify that the certificate's hostname/SAN matches the connected hostname. A certificate with a valid chain but wrong SAN must still be rejected.

Test these cases:

- DNS SAN matches the exact hostname.
- Wildcards match only within valid label boundaries per hostname verification rules.
- Mismatched hostnames must fail.
- IP address connections require matching IP SANs, not DNS SANs.
- SNI selects the right certificate when a listener serves multiple hostnames.
- No fallback to a default wrong-identity certificate on unknown SNI.
- IDN/punycode handled consistently if supported.
- Subject CN cannot override a SAN mismatch in modern clients.

For mTLS client certificates, servers must verify identity via SAN/URI/DNS or policy-defined mappings. Do not check only CA trust; a valid certificate belonging to a different workload must not gain access to the current service.

## 9. Checking EKU, Key Usage, and algorithm constraints

Certificates must be issued strictly for their intended purpose:

- `serverAuth` for TLS servers when required by profile.
- `clientAuth` for TLS clients/mTLS.
- `codeSigning` for code signing per profile.
- CA certificates must carry Basic Constraints `CA:TRUE` and appropriate KU such as `keyCertSign`/`cRLSign`.
- Leaf certificates must not have CA authority unless explicitly designed as a CA.

Verify key algorithm, key size, curve, signature hash, and parameters against current crypto policy. For instance, overly short RSA keys, SHA-1 signatures, or disallowed curves must be rejected. Do not hardcode a single algorithm list for all organizations; use a managed, versioned policy and test against the actual JDK/provider.

## 10. Chain validation and trust stores

Clients validate the certificate path from leaf through intermediate(s) to a trust anchor. The chain may be sent alongside leaf and intermediate; trust anchors are typically configured separately in a trust store. Never trust a root merely because the server sends it during handshake.

Tests must verify:

- Leaf is signed by the expected intermediate.
- Intermediate chain leads to a client-trusted trust anchor.
- Intermediates have appropriate Basic Constraints and path length.
- Name constraints and policy constraints are honored.
- Expired or not-yet-valid certificates are rejected.
- Chains missing an intermediate are handled per design, without relying on accidental caches.
- Misordered chains or chains with unrelated certificates are not misselected.
- New roots/CAs are distributed to clients before servers switch certificates if the trust anchor changes.
- Trust stores do not inadvertently add unapproved roots.

If the CA/intermediate changes, test both older clients without the trust update and newer clients with the trust update. The overlap window must be long enough to update trust stores before servers begin serving the new chain.

## 11. Validity period and time checks

Certificates have `NotBefore` and `NotAfter`. Renewal must ensure the new certificate becomes valid before the old one expires, provides adequate overlap, and is not rejected due to clock skew.

Tests must cover:

- New certificate's `NotBefore` is not too far in the future.
- Client/server clock skew within defined limits.
- Renewal trigger fires before alert thresholds and before expiration.
- Scheduler handles daylight saving/timezones properly; store and compare times in UTC.
- Expired certificates are rejected past `NotAfter` per policy.
- Not-yet-valid certificates are rejected prior to `NotBefore`.
- Retries or CA delays do not create a gap between old and new certificates.
- New certificate's validity period does not exceed CA policy limits.

Never alter production clocks to test expiry. Use a test CA issuing short-lived certificates, clock abstractions in unit tests, or isolated environments with controlled clocks. Never issue production certificates with arbitrary backdated `NotBefore` values to compensate for clock skew.

## 12. Overlap window and zero-downtime rollout

Safe renewal typically requires an overlap window where both old and new certificates are valid. When changing CAs, distribute the new trust store before servers switch to the new chain. When changing key pairs, ensure consumers validate the new certificate and identity mapping before shifting traffic.

Recommended overlap flow:

1. Issue the new certificate and verify its profile/chain.
2. Update trust stores first if issuer/intermediate/root changed.
3. Place the new certificate into a new keystore/secret version.
4. Reload TLS context or roll out new instances.
5. Verify handshakes from representative clients across each trust domain.
6. Monitor observed certificate serials/fingerprints on new connections.
7. Wait for legacy consumers/instances to migrate within the overlap window.
8. Retire the old certificate; revoke if required by policy or compromise.

Do not delete the old certificate right after creating the new file. Legacy clients, load balancers, proxies, connection pools, or older instances may still rely on it. Yet do not keep the old certificate indefinitely either; set a deadline and completion criteria for overlap.

## 13. Atomic deployment and TLS reload

A common operational bug is updating certificate and private key in two separate operations. Between the two steps, the application may load the new certificate paired with the old private key or a half-written keystore.

Deployment controls:

- Write certificate, chain, and key reference to a new version; never overwrite files actively read by processes.
- Verify certificate/private key pairing before publishing the version.
- Use atomic rename/swap or a secret version pointer for synchronized cutover.
- Reload only after all material is ready and checksums/metadata are verified.
- If reload fails, keep the old TLS context active and raise an alert.
- Verify each instance loaded the new fingerprint; do not check only files on disk.
- During rolling deployments, track the percentage of instances serving old vs. new certificates.
- For Java processes, verify whether the framework/server supports hot reload; replacing a file on disk does not automatically refresh a running `SSLContext`.

If TLS context cannot be reloaded safely, use a rolling restart with readiness gates. Ensure sufficient capacity remains available as each instance restarts.

## 14. Testing TLS handshakes after renewal

TLS smoke tests must establish fresh connections after deploying the certificate. Verify at minimum:

- TLS version and cipher suites match policy.
- TLS 1.2/1.3 enabled or disabled per profile; never accidentally enable legacy protocols for new certificate compatibility.
- Signature schemes and certificate key types negotiate cleanly between client and server, especially when switching RSA to ECDSA/EdDSA.
- SNI and hostname verification.
- Leaf certificate, serial, fingerprint, and chain actually sent by the server.
- Client trust store contains the required CA.
- EKU/KU and algorithm constraints are accepted.
- Client certificate and server-side authorization in mTLS.
- Session resumption does not retain old identities/certificates outside design.
- TLS termination at load balancers, ingress, service mesh, and backends are all updated accurately.
- Fresh connections from diverse client runtimes if the ecosystem spans multiple JDKs/OSes.

A connection opened prior to renewal may continue using an old session; it does not prove the new certificate was loaded. Open a new connection or inspect TLS session metadata after reload.

## 15. Testing two-way mTLS

With mTLS, both client and server present certificates. Renewal may occur on one side or both sides.

| Side | Checks on renewal |
|---|---|
| Server certificate | Client trusts chain, hostname/SAN matches, EKU serverAuth and validity pass |
| Client certificate | Server trusts chain, SAN/URI identity matches, EKU clientAuth and principal mapping pass |
| Server trust store | Trusts CA issuing new client certificates without broadening trust outside policy |
| Client trust store | Trusts CA issuing new server certificates |
| Authorization | Valid certificate whose identity is not on the allowlist is still denied |
| Revocation | Old certificate revoked per schedule and policy |
| Mixed fleet | Old and new clients/servers interoperate during the designed overlap |

Test a valid certificate belonging to a different workload to confirm authorization does not rely solely on CA trust. In mTLS, "trusted certificate" does not mean "principal authorized to call API."

## 16. Testing OCSP, CRL, and revocation

Renewal and revocation are related yet distinct actions. The old certificate typically stays valid during overlap, then expires naturally or is revoked per policy. On key compromise, revocation may need to occur immediately without waiting for overlap.

Test cases:

- OCSP responder returning `good`, `revoked`, and `unknown`.
- Fresh CRL fetched and applied; expired or unreachable CRL handled per policy.
- OCSP stapling providing a valid, current response for the exact certificate/issuer.
- Client handling OCSP timeouts per defined hard-fail/soft-fail policy.
- Old certificate revoked after consumer cutover; new clients reject per policy.
- New certificate not accidentally revoked due to serial/issuer mapping errors.
- OCSP/CRL caches do not retain stale statuses past freshness policy.
- Revocation endpoints and network dependencies have monitoring.

Hard-fail vs. soft-fail is a threat-model and business-requirement decision. Never silently weaken this policy during renewal just to "make handshakes work."

## 17. Testing automation and schedulers

Automated renewal must be tested as a stateful workflow with retries and idempotency.

- Triggers when sufficient lead time remains before expiry.
- Does not issue duplicate certificates unnecessarily on repeated scheduler runs.
- Retries use exponential backoff/jitter and bounded retry counts.
- CA rate limits, challenge failures, and API outages do not wipe the old certificate.
- Renewal job runs with a dedicated workload identity and scoped issuance permissions.
- Job logs no CSR private material, private keys, passwords, or tokens.
- Job records CSR ID, issuance ID, certificate serial/fingerprint, and secret version.
- Concurrent renewals cannot overwrite a newer version with an older version.
- Scheduler restarts or leader failover do not miss renewal windows.
- Alerts fire when renewal has not completed before the deadline.

Renewal should implement a state machine such as `DUE`, `REQUESTED`, `ISSUED`, `VALIDATED`, `DEPLOYED`, `VERIFIED`, `RETIRED`, and `FAILED`. State transitions must be idempotent; never transition to `DEPLOYED` merely because the secret store accepted a file.

## 18. Testing CA and dependency failures

Simulate these scenarios:

- CA API timeout or 5xx error.
- ACME challenge failure due to DNS/HTTP propagation.
- CA rate limit or quota exhaustion.
- CSR with invalid signature, wrong SAN, or disallowed algorithm.
- Issuance returning a chain missing intermediates or wrong issuer.
- Secret Manager/KMS unavailable when storing certificate/key reference.
- HSM failing to generate a key or sign the CSR.
- Network partition between renewal agent and CA.
- Clock skew making the new certificate not yet valid.
- CA issuing a near-expiry certificate or validity outside profile.

When dependencies fail, the system must keep the current valid certificate active, retry per policy, and alert early. Never keep using an expired certificate merely because of a CA outage; if no valid path remains, trigger approved incident/contingency procedures.

## 19. Testing rollback

Rollback depends on the root cause:

- If the new certificate has a wrong SAN/chain or TLS reload failed, revert to the old version if the old certificate remains valid and uncompromised.
- If the new key is suspected exposed, do not revert to the old key if the old key is also at risk or compromised.
- If the new CA/intermediate is untrusted by clients, revert to the old chain during overlap if old trust remains valid.
- If the old certificate was already revoked, rolling back to it may fail and must not be assumed a default option.
- If the old private key was compromised, prioritize containment and replacement even at the cost of disruption.

Test rollbacks using a staging CA and test identities. Confirm rollback does not point alias/version pointers to a key mismatching the certificate, overwrite audit evidence, or restore a revoked certificate.

## 20. Java: checking validity, SAN, and EKU

Java `X509Certificate` provides APIs to inspect certificate validity and extensions. The snippet below illustrates basic profile checks; chain validation and hostname verification still require separate execution.

```java
import java.security.cert.X509Certificate;
import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Set;

public final class CertificateProfileCheck {
    private CertificateProfileCheck() {}

    public static void validateServerCertificate(
            X509Certificate certificate,
            Instant now,
            Set<String> expectedDnsNames) throws Exception {

        certificate.checkValidity(java.util.Date.from(now));

        List<String> eku = certificate.getExtendedKeyUsage();
        if (eku == null || !eku.contains("1.3.6.1.5.5.7.3.1")) {
            throw new SecurityException("serverAuth EKU is required");
        }

        boolean sanMatch = false;
        Collection<List<?>> sans = certificate.getSubjectAlternativeNames();
        if (sans != null) {
            for (List<?> san : sans) {
                if (san.size() >= 2 && Integer.valueOf(2).equals(san.get(0))) {
                    Object value = san.get(1);
                    if (value instanceof String dns
                            && expectedDnsNames.contains(dns)) {
                        sanMatch = true;
                    }
                }
            }
        }

        if (!sanMatch) {
            throw new SecurityException("Expected DNS SAN is missing");
        }
    }
}
```

This example checks only exact DNS SAN matches and does not handle wildcards, IDN, or full hostname matching. Production should use standardized hostname verifiers/TLS stacks rather than writing custom hostname matching logic. EKU OID `1.3.6.1.5.5.7.3.1` is serverAuth; clientAuth has OID `1.3.6.1.5.5.7.3.2`. Semantics of certificates omitting EKU depend on profile/PKI policy; never assume validity if the profile explicitly requires EKU.

The example uses pattern matching for `instanceof`, requiring Java 16 or later.

## 21. Java: verifying matching public and private keys

For non-exportable keys in an HSM, request the HSM to sign a test challenge and verify with the certificate's public key. The example below illustrates verifying an RSA SHA-256 signature; HSM calls are represented through an interface.

```java
import java.security.Signature;
import java.security.cert.X509Certificate;

interface SigningKeyHandle {
    byte[] sign(String algorithm, byte[] message) throws Exception;
}

public final class KeyPairMatchCheck {
    private KeyPairMatchCheck() {}

    public static void verifyMatch(
            SigningKeyHandle keyHandle,
            X509Certificate certificate,
            byte[] challenge) throws Exception {

        byte[] signatureBytes = keyHandle.sign("SHA256withRSA", challenge);
        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(certificate.getPublicKey());
        verifier.update(challenge);
        if (!verifier.verify(signatureBytes)) {
            throw new SecurityException(
                "Private key does not match certificate public key"
            );
        }
    }
}
```

This snippet assumes RSA and `SHA256withRSA`; for RSA-PSS, ECDSA, or Ed25519, use the exact algorithm and parameters matching the certificate/key profile. Challenges must be random test bytes containing no secrets or business payloads. Do not log the challenge if policy requires clean audits; log the result, key reference, certificate fingerprint, and operation ID.

## 22. Java: checking certificate path

Chain validation must rely on an independently configured trust anchor. Conceptual example:

```java
import java.security.cert.CertPath;
import java.security.cert.CertPathValidator;
import java.security.cert.PKIXParameters;
import java.security.cert.TrustAnchor;
import java.security.cert.X509Certificate;
import java.util.Date;
import java.util.Set;

public final class CertificatePathCheck {
    private CertificatePathCheck() {}

    public static void validate(
            CertPath path,
            X509Certificate trustedRoot,
            Date validationTime) throws Exception {

        TrustAnchor anchor = new TrustAnchor(trustedRoot, null);
        PKIXParameters parameters = new PKIXParameters(Set.of(anchor));
        parameters.setDate(validationTime);
        parameters.setRevocationEnabled(true);

        CertPathValidator validator =
            CertPathValidator.getInstance("PKIX");
        validator.validate(path, parameters);
    }
}
```

This is a condensed example. `CertPath` must contain leaf/intermediate certificates in the proper order; the trust anchor is provisioned from a trusted source. When `revocationEnabled=true`, the runtime requires CRL/OCSP mechanisms and matching network/configuration; tests should provide deterministic revocation data or configure `PKIXRevocationChecker` explicitly. Never disable revocation just to pass tests if production requires revocation checking.

This code uses `Set.of`, available since Java 9. In PKIX tests, control CRL/OCSP sources so outcomes are repeatable; never depend on public responder states that shift unexpectedly.

## 23. Java: testing TLS handshake with a trust store

Inspecting an individual certificate object does not prove the TLS listener reloaded the new certificate. Integration tests must open a fresh connection to a test endpoint and inspect the actual peer certificate.

Directional example using Java `HttpsURLConnection`:

```java
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import java.net.URI;
import java.security.cert.X509Certificate;

public final class TlsRenewalSmokeTest {
    private TlsRenewalSmokeTest() {}

    public static void verifyEndpoint(
            URI endpoint,
            SSLContext approvedContext,
            String expectedFingerprint) throws Exception {

        HttpsURLConnection connection =
            (HttpsURLConnection) endpoint.toURL().openConnection();
        connection.setSSLSocketFactory(approvedContext.getSocketFactory());
        connection.setConnectTimeout(3000);
        connection.setReadTimeout(3000);
        connection.setRequestMethod("GET");

        try {
            int status = connection.getResponseCode();
            if (status < 200 || status >= 500) {
                throw new IllegalStateException("TLS smoke endpoint failed");
            }

            X509Certificate peer = (X509Certificate)
                connection.getServerCertificates()[0];
            String fingerprint = CertificateFingerprints.sha256(peer);
            if (!expectedFingerprint.equalsIgnoreCase(fingerprint)) {
                throw new SecurityException("Unexpected peer certificate");
            }
        } finally {
            connection.disconnect();
        }
    }
}
```

`CertificateFingerprints.sha256` is a helper to implement using `MessageDigest` over the certificate's DER encoding; it is not a built-in JDK API. `approvedContext` must be built from an approved trust store. Never install a trust-all `TrustManager` or always-true hostname verifier to make smoke tests pass. Target a test endpoint and open a new connection post-reload; behind multi-node load balancers, repeat checks across each node/zone or verify deployment telemetry.

## 24. Testing keystores, secret stores, and HSM references

Renewal may issue the right certificate yet store it in the wrong place or cause applications to load the wrong version. Check:

- Right keystore format (`PKCS12`, HSM/PKCS#11, or chosen store).
- Right new alias without overwriting other aliases.
- Complete certificate chain in the right order.
- Private key entry executes operations without being exportable outside policy.
- Keystore password/secret references retrieved from secret store, never hardcoded or logged.
- Secret version/keystore version updated atomically.
- Accurate HSM key handle, partition, label, and object attributes.
- Keystore or HSM object backup/restore paths tested.
- Filesystem/secret API permissions restricted to required workloads.
- Temporary files and build artifacts retain no private keys outside policy.

When certificates are stored in Secret Manager, test version promotion, IAM access, reload, and rollback. When private keys reside in an HSM, certificate files may be distributed separately, but key references must point to the exact object in the right partition.

## 25. Testing certificate pinning and client compatibility

Some clients pin public keys, certificate fingerprints, or CAs. Renewal can cause clients to reject the new certificate despite a valid chain.

Tests must identify:

- Whether clients pin leaf certificate, SPKI/public key, or CA/intermediate.
- Whether same-key renewal preserves the pin; new-key renewal requires pin overlap.
- New pin sets are distributed before servers switch certificates.
- Backup/secondary pins and expiry/retirement policies exist.
- Mobile apps, embedded clients, or partner integrations have independent release schedules.
- Certificate transparency or issuer validation policies affect issuance.
- Legacy clients incompatible with new algorithms/chains are identified prior to cutover.

Do not use certificate pinning as a substitute for trust chain/hostname verification. Pinning policies need update and recovery mechanisms to avoid locking out all clients upon certificate changes.

## 26. Testing observability and alerting

The renewal pipeline should emit operational events without leaking key material.

Useful events:

- `certificate_renewal_due` and `certificate_renewal_started`.
- `csr_created` with CSR ID and key reference.
- `certificate_issued` with issuer, serial, fingerprint, SAN summary, and validity.
- `certificate_validation_failed` with reason code.
- `certificate_deployed` with secret/keystore version and deployment ID.
- `tls_context_reloaded` and `tls_handshake_verified`.
- `old_certificate_retired` or `certificate_revoked`.
- `renewal_failed` with dependency/error class and retry count.

Do not log private keys, CSR private material, keystore passwords, tokens, HSM PINs, or secret payloads. A CSR is a public-key request but may contain sensitive metadata; log references/fingerprints and identity summaries per policy rather than the entire CSR.

Alerts should fire while time remains to act: renewal not started before threshold, repeated CA issuance failures, new certificate not deployed, instances still serving old serials past deadline, chain/hostname test failures, or production certificates nearing expiration.

## 27. Certificate renewal test matrix

| Category | Passing case | Failing case to reject |
|---|---|---|
| CSR | Valid signature, right key/profile | Invalid CSR signature, weak key, or out-of-scope SAN |
| Issuance | CA issues right issuer/profile | Wrong CA issuer, missing extensions, or excessive validity |
| Identity | Matching SAN/URI | Mismatched hostname/SAN/tenant identity |
| Key match | Private key signs matching challenge | Certificate paired with different private key |
| Chain | Leaf/intermediate chains to trust anchor | Missing intermediate, untrusted root, or broken chain |
| Validity | NotBefore/NotAfter satisfy overlap | Not yet valid, expired, or excessive clock skew |
| Usage | Matching KU/EKU | Missing serverAuth/clientAuth or leaf carrying CA:TRUE against policy |
| Algorithm | Approved algorithm/key size/curve | SHA-1, weak key size, or banned curve |
| Revocation | Valid OCSP/CRL status | Revoked certificate or unknown status under hard-fail policy |
| TLS | Fresh connection observes new fingerprint | Hostname mismatch, trust failure, wrong SNI, or banned cipher |
| mTLS | Both sides verify exact identity | Valid client cert with wrong workload identity |
| Deployment | Atomic update/reload succeeds | Reload failure, file pair mismatch, or stale instance |
| Automation | Proper retry/idempotency | Duplicate issuance, race condition, or missed renewal deadline |
| Rollback | Reverts to valid old cert when appropriate | Attempting to rollback to revoked/compromised cert |
| Observability | Complete events/alerts with no secrets | Missing events, stale telemetry, or secrets in logs |

Run the test matrix across real target JDKs/runtimes, TLS terminators, load balancers, proxies, and major clients. Passing on a developer's JVM does not guarantee compatibility across all production consumers.

## 28. Tiered testing workflow

### 28.1. Unit tests

Test parsers, certificate profile validators, validity windows, SAN/EKU/KU, key reference mappings, state machines, and retry policies using fixture/test certificates. Use clock abstractions to test timing without altering system clocks.

### 28.2. PKI integration tests

Use a test CA or isolated PKI to submit CSRs and verify issuance profiles, chains, revocation responses, and certificate versions. Avoid using the production CA to generate dummy certificates or test negative issuance whenever possible.

### 28.3. Application integration tests

Place the new certificate into a test keystore/secret store/HSM test partition, reload the TLS context, and verify the listener presents the new fingerprint. Test connection pools, mTLS, hostnames, and client compatibility.

### 28.4. Failure injection

Simulate CA timeouts, HSM unavailability, secret store errors, bad chains, wrong keys, expired certs, reload failures, stale nodes, and revocation endpoint outages. Verify the old certificate stays active during overlap when safe and alerts are emitted.

### 28.5. Staging canary

Deploy to a small subset with test identities or staging workloads. Verify TLS handshakes from representative clients, monitor serials/fingerprints, error rates, and expirations. Expand rollout only when all gates pass.

### 28.6. Production verification

Run only safe smoke tests after change approval. Never create test certificates, revoke real certificates, or alter production clocks. Verify fresh connections, telemetry, rollout coverage, and old-cert retirement per policy.

## 29. Real-world scenario: CA renewal succeeds yet TLS still serves old certificate

A Java service uses a PKCS12 keystore with in-process TLS termination. A renewal job generates a CSR, the CA issues a new certificate, and the secret store saves the new version. However, the application reads the keystore only at startup; the job updates the file on disk without reloading `SSLContext`. The renewal dashboard reports `ISSUED` and `DEPLOYED` based on file existence, while new connections continue receiving the old certificate.

The team adds distinct states `VALIDATED`, `STORED`, `RELOADED`, and `HANDSHAKE_VERIFIED`. After saving the new version, deployment invokes a tested reload API or performs a rolling restart with readiness gates. Smoke tests open fresh connections, verify SAN/chain, and compare fingerprints against the expected certificate. Alerts trigger if the old serial is still observed past the deadline.

The team also maintains the old certificate during an overlap window to support rollback if the new certificate has a wrong profile. Once all instances and clients transition, the old certificate is retired per policy. Thus, renewal status reflects the certificate actually served rather than merely the issued artifact.

## 30. Common mistakes when testing certificate renewal

- **Testing only CA issuance success:** does not prove the application serves the new certificate.
- **Confusing renewal with key rotation:** same-key renewal does not remediate private key compromise.
- **Skipping SAN checks:** valid chains with wrong hostnames still slip through flawed tests.
- **Ignoring EKU/KU:** certificates can be misused outside intended purposes.
- **Trusting roots sent by servers:** trust anchors must come from managed trust stores.
- **Skipping legacy clients:** pinning or un-updated trust stores cause outages.
- **Not opening fresh connections:** existing connections do not prove TLS context reloaded.
- **Overwriting cert and key separately:** creates transient mismatch states.
- **Revoking old certs too early:** consumers that have not migrated fail.
- **Retaining old certs indefinitely:** expands attack surface and complicates lifecycle management.
- **Disabling revocation checks to pass tests:** masks OCSP/CRL bugs and alters security semantics.
- **Using trust-all TrustManagers:** invalidates chain verification.
- **Ignoring clocks:** NotBefore/NotAfter mismatches can break handshakes.
- **Not testing HSM key references:** right certificate paired with private key handle in wrong partition.
- **Logging CSRs/keystores/secrets:** creates extra copies of sensitive metadata or credentials.
- **Skipping rollback testing:** risks reverting to revoked certificates or compromised keys.
- **Not checking the whole fleet:** a single node or load balancer may still serve the old certificate.

## 31. Certificate renewal testing checklist

- [ ] Certificate profiles and expected identities/SANs are versioned.
- [ ] Renewal and key rotation are explicitly distinguished; reuse/new-key decisions are approved.
- [ ] CSR signatures, public keys, SANs, and requested extensions are verified.
- [ ] CA issuance matches expected issuer, serial, validity, and profile.
- [ ] Certificate key pair matches the private key/HSM handle.
- [ ] SAN, hostname, SNI, EKU, KU, and Basic Constraints are accurate.
- [ ] Algorithms, key sizes/curves, and signature parameters comply with crypto policy.
- [ ] Chain validation leads to approved trust anchors.
- [ ] NotBefore/NotAfter, clock skew, renewal windows, and overlap are tested.
- [ ] OCSP/CRL, stapling, hard-fail/soft-fail, and caching are tested.
- [ ] Consumer trust stores/pinning are updated before needed.
- [ ] Certificates and keys are stored versioned, atomically, and with proper access control.
- [ ] TLS context reload or rolling restarts are tested.
- [ ] Fresh handshakes verify fingerprint/serial, hostname, and chain.
- [ ] mTLS client/server identities and authorization are tested bidirectionally.
- [ ] Connection pools, session resumption, load balancers, and all instances have migrated.
- [ ] CA/HSM/Secret Manager failures, retries, idempotency, and deadline alerts are tested.
- [ ] Rollback uses only valid, uncompromised old certificates.
- [ ] Old certificates are retired/revoked per overlap and incident policy.
- [ ] Audits/metrics capture issuance, deployment, reload, and handshake evidence without leaking secrets.

## 32. Self-check questions

1. How does certificate renewal differ from key rotation?
2. Why does renewing with the same private key fail to remediate key compromise?
3. What does a CSR prove, and what must the CA still verify?
4. Why are SANs more important than merely comparing Subject CN for hostname verification?
5. What purposes do EKU and Key Usage control?
6. Why can't a server make a client trust a root certificate merely by sending the root in the handshake?
7. How does chain validation differ from hostname verification?
8. How do NotBefore, NotAfter, and clock skew affect renewal?
9. How does an overlap window help avoid downtime?
10. Why does updating a keystore file on disk not guarantee the Java TLS context has reloaded?
11. What must be checked after replacing a certificate in mTLS?
12. What roles do OCSP and CRL play in certificate revocation?
13. What kind of decision are hard-fail vs. soft-fail revocation checks?
14. Why must pinning and client compatibility be tested before cutover?
15. What idempotency and retry properties does a renewal scheduler need?
16. During a CA outage, how should the system handle the existing certificate?
17. When is rolling back to an old certificate unsafe?
18. How do you verify an HSM private key matches a certificate without exporting the key?
19. Which events should be logged to audit renewal without exposing secrets?
20. What evidence proves the entire fleet is serving the new certificate?

Test certificate renewal must prove the entire chain from CSR and CA issuance to key matching, trust validation, TLS reload, and live handshakes. By distinguishing renewal from key rotation, verifying profiles and revocation, rolling out atomically with overlap, validating every client, and tracking fingerprints across the entire fleet, organizations can replace certificates on schedule without weakening key custody or causing service disruption.
