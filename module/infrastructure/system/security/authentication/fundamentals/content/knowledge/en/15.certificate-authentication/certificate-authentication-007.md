# Certificate Rotation — Rotating Certificates and Keys

A digital certificate binds a public key to an identity verified by a CA or issuing system. Applications use certificates to authenticate servers in TLS, authenticate clients in mTLS, or identify workloads and devices. However, certificates expire, private keys can be compromised, algorithms can become obsolete, and CAs/trust policies can change. Systems must therefore maintain a **certificate rotation** workflow: issuing and introducing a new certificate, transitioning relying parties to the new certificate/key, and then discontinuing acceptance and disposing of the old certificate according to plan.

For example, the `orders.example.com` API uses a TLS certificate whose private key is stored on the load balancer. The certificate is nearing expiration. The operations team generates a new key pair, submits a CSR to the CA, validates the new certificate, installs it across nodes, verifies clients can still connect, and then revokes or lets the old certificate expire per policy. Renewing the certificate while continuing to use a compromised private key leaves the risk of server impersonation intact.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, certificate rotation is part of the credential lifecycle: managing private keys, subject/SAN identities, issuers, trust chains, mTLS, revocation, and sessions/tokens derived from credentials. The goal is to keep authentication continuous through planned changes while cutting access rapidly when a key or CA is compromised.

## 1. Certificates, keys, and trust chains

An **X.509 certificate** is a CA-signed data structure containing subject information, a public key, issuer, validity period, and extensions. The corresponding private key is kept separately by the subject or system using the certificate. When a TLS client verifies a server certificate, it checks the signature and trust path to a configured trust anchor, server name, validity period, and related conditions.

| Component | Function | What needs protection |
| --- | --- | --- |
| **Private key** | Creates signatures or proves key possession in TLS/mTLS | Secrecy, access permissions, backups, HSM/TPM/secret manager, key lifecycle |
| **Public key** | Embedded in the certificate for others to verify | Integrity and accurate binding to the subject |
| **Certificate** | Binds public key to CA-signed identity and attributes | SAN, EKU, Key Usage, validity, serial, issuer, and chain |
| **CSR** | Requests CA to issue a certificate for a public key and subject details | A CSR is not a certificate; the CA must verify requester and policy |
| **CA / issuer** | Signs certificates under issuance policy | CA keys, issuance permissions, auditing, HSM, and revocation processes |
| **Trust store / trust bundle** | Holds CAs or trust anchors accepted by the verifier | Update sources, distribution, versioning, and CA transitions |
| **CRL / OCSP** | Provides certificate revocation information | Freshness, availability, caching, and fail-open/fail-closed behavior |

A certificate is not a private key. Sending a CSR to a CA does not send the private key; a CSR typically contains the public key and is signed with the corresponding private key to prove control of the key. Servers typically store the certificate alongside the private key in a keystore, while clients/verifiers store trust anchors or appropriate chains for verification.

### Important fields when rotating certificates

| Field | Meaning | Checks during rotation |
| --- | --- | --- |
| `Subject` | Subject name inside the certificate | Not always the primary identifier; many systems now rely on SAN |
| `Subject Alternative Name (SAN)` | DNS names, URIs, IPs, or other identifiers attested by the certificate | Hostname/service identity must match expected endpoints |
| `Issuer` | CA that signed the certificate | Does it belong to a trust chain accepted by verifiers? |
| `Serial Number` | Certificate identifier assigned by the issuer | Used for audit lookups and revocation status |
| `Not Before` / `Not After` | Time window during which the certificate is valid | Check clocks and prevent outages from expiration |
| `Key Usage` | Permitted key usages | Must fit operations such as digital signature or key encipherment per profile |
| `Extended Key Usage (EKU)` | High-level purpose, e.g., serverAuth/clientAuth | Reject certificates used for the wrong role |
| `Basic Constraints` | Whether the certificate is a CA and path length limits | Never confuse a leaf certificate with a CA certificate |
| `Authority Key Identifier` / `Subject Key Identifier` | Assists certificate path building | Useful when a CA has multiple keys or during CA transitions |

For TLS servers, the SAN must include the hostname clients actually connect to. For mTLS clients, the SAN typically contains a workload or service identifier per policy; verifiers should not rely solely on `Common Name` or an arbitrary name string. EKU, Key Usage, CA constraints, and application policies must be checked for the proper role.

## 2. Distinguishing renewal, reissue, and key rotation

These terms are often used interchangeably, yet the scope of change and security implications differ.

| Operation | What changes | When appropriate | Limitations |
| --- | --- | --- | --- |
| **Renewal** | Issues a new certificate with a new validity period; may keep the same key pair | Certificate is nearing expiration and the private key remains trustworthy | Does not eliminate risk if the old key was exposed or algorithm needs changing |
| **Reissue** | CA re-issues a certificate after changing SAN/attributes or fixing an error; may use the same or a new public key | Updating certificate details or fixing an issuance mistake | Must check whether the key was actually changed |
| **Key rotation / rekey** | Generates a new key pair and issues a certificate with the new public key | Scheduled, changing algorithm/key length, suspected compromise of old key, or required by policy | Requires distributing the new private key and transitioning all affected verifiers/clients |
| **CA rotation** | Replaces CA key, intermediate CA, or trust anchor | CA expiring, changing algorithms, CA key at risk, or changing providers | Must coordinate trust store and chain updates across many parties |
| **Revocation** | Declares a certificate no longer acceptable before `Not After` | Private key compromised, certificate mis-issued, subject no longer valid | Effectiveness depends on verifiers checking CRL/OCSP or corresponding policies |

**Renewal does not mean rekeying.** If an old private key was copied, obtaining a new certificate while keeping the same key pair still lets an attacker sign with that key. When compromise is suspected, you must generate a new key, issue a new certificate, update verifiers, and handle the old certificate/key under incident response procedures.

### When should keys be rotated?

- Certificate is approaching expiration or private key has exceeded its policy usage lifetime.
- Key/algorithm no longer meets security baselines or needs migration to an approved algorithm.
- Private key may have appeared in logs, repositories, uncontrolled backups, or a compromised server.
- Device/workload changes ownership, reaches end of life, or switches trust domain.
- CA, intermediate CA, or trust anchor needs replacement.
- SAN identity, tenant, environment, or ownership changes make the current certificate no longer appropriate.

## 3. Planned rotation lifecycle

Periodic rotation should be an automated, repeatable, and observable workflow. Before changing anything, you must know which certificates are in use, who owns them, which endpoints serve them, and which verifiers trust them.

```mermaid
flowchart TD
    A[Inventory and expiry / policy check] --> B[Generate new key pair]
    B --> C[Create CSR and verify request]
    C --> D[CA issues new certificate]
    D --> E[Verify chain, SAN, EKU, validity, and key]
    E --> F[Securely distribute to nodes / workloads]
    F --> G[Activate and test connectivity]
    G --> H[Monitor errors and traffic]
    H --> I[Stop accepting old certificate]
    I --> J[Revoke / destroy old key / audit]
```

### Step 1 — Inventory and preflight

Maintain a certificate catalog containing `certificate_id`/serial, subject/SAN, issuer, type (server/client/CA), environment, owner, endpoint, private key storage location, expiration date, algorithm, verifiers, and dependencies. Check:

- The current certificate remains valid long enough for the planned rollout and rollback window.
- Whether the current private key is suspected of compromise; if so, switch the workflow to compromise handling.
- Whether SAN, EKU, Key Usage, chain, trust stores, and current policies are compatible with the new certificate.
- Whether all nodes/replicas, jobs, agents, and clients depending on the certificate have been identified.
- System clocks are synchronized; clock skew can make a new certificate appear not yet valid or expired.

Do not scan certificate files on just one machine. Certificates may be loaded into load balancers, ingress controllers, secret managers, Java keystores, sidecar proxies, containers, devices, or multiple deployment regions.

### Step 2 — Generate a new key and CSR

Generate the new private key using a CSPRNG or protected key generation mechanism. For keys requiring export protection, use an HSM, TPM, or suitable secure key store. Select algorithms and parameters per the organization's current baseline; never pick key sizes or cipher suites arbitrarily.

The CSR contains the public key and requested attributes. The CA must verify authority to request a certificate for the corresponding SAN/domain/URI. Never trust a requester-supplied SAN if the requester has not been granted ownership of that identity.

Example generating an RSA private key and CSR with OpenSSL in a lab environment:

```bash
# Generate private key; protect file and passphrase per operational procedures.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out orders-server.key

# Create CSR with subject; SAN/EKU must be configured per CA profile.
openssl req -new \
  -key orders-server.key \
  -out orders-server.csr \
  -subj "/CN=orders.example.com"
```

This is an illustrative example of key/CSR generation, not a complete policy configuration. In real environments, specify SANs and an appropriate issuance profile, keep private keys in a secure store, restrict file read permissions, and never send private keys to the CA.

### Step 3 — Verify the new certificate before installation

After the CA issues the certificate, verify at minimum:

- The public key in the certificate matches the new private key; verify using standard tools or libraries.
- The chain leads to the expected trust anchor and intermediate CA.
- SAN matches the exact endpoint/service identity; no missing hostnames or out-of-scope names added.
- EKU/Key Usage fits the server or client role; Basic Constraints does not permit a leaf certificate to act as a CA.
- `Not Before`/`Not After` align with rollout timing, clocks, and policy.
- Algorithm/signature/key size fall within the accepted baseline.
- Serial number, issuer, fingerprint, and metadata are recorded in inventory/audit logs.

Do not push a new certificate into production solely because the CA signed it. A cryptographically valid certificate with the wrong SAN or EKU can still cause authentication failures or unintended identity expansion.

### Step 4 — Secure distribution and activation

Distribute private keys through a secret manager, HSM integration, or protected configuration management channel. Avoid embedding private keys in images/containers, source repositories, CI artifacts, or command lines that may be saved in history. Grant read access only to the exact process/service.

Activate node by node or in canary groups:

1. Install the certificate and key into the proper store/secret version.
2. Verify the process can read the key and certificate pair.
3. Reload the TLS listener or sidecar via supported mechanisms; avoid restarting the entire system unnecessarily.
4. Test real connections from clients, verifying chain, hostname, EKU, and mTLS policy.
5. Observe handshake failures, connection rates, client certificate verification errors, and alerts.

### Step 5 — Controlled overlap and cutover

For planned rotation, a transition window may allow the system to accept both old and new certificates in parallel. This window enables phased deployment without disrupting the entire service. However, the overlap must have a **duration limit, scope, and exit criteria**; never leave two keys trusted indefinitely.

For example, when replacing a server certificate, one load balancer can serve the new certificate while remaining nodes are updated. For client certificates, server verifiers can temporarily trust both public keys/serials during a short window while workloads switch credentials. Once all clients use the new certificate, remove the old certificate from allowlists/trust mappings and revoke it per policy.

**Do not apply a long overlap when the old private key is suspected of compromise.** During a compromise, keeping the old certificate accepted for rollout convenience means continuing to let an attacker use the key. Prioritize cutting trust, revoking, and deploying the new key under incident response procedures, accepting controlled downtime if necessary.

### Step 6 — Revocation and destruction

After cutover, verify no legitimate traffic still uses the old certificate. Depending on policy, revoke the old certificate through the CA, update CRL/OCSP or internal trusts/allowlists, delete the key from nodes and secret managers, and handle backups and copies. Retain necessary metadata for auditing, but do not keep private keys that no longer serve a purpose.

Revoking a certificate does not automatically delete the private key everywhere. If a key was copied, assume copies may exist and treat it as a compromise. For non-exportable keys generated inside an HSM/TPM, deleting the object/key handle must follow device procedures and be verified.

## 4. Overlap, rollback, and service continuity

A good rotation plan accounts for what happens if part of the system has not updated yet or a new certificate was misconfigured.

### Layered rollout

| Layer | Action | Check before advancing to next step |
| --- | --- | --- |
| CA / trust bundle | Distribute new trust anchor/intermediate if CA changed | All required verifiers trust the new chain; no out-of-scope CAs trusted |
| Certificate issuer | Issue new certificate for exact subject/SAN | Chain, EKU, validity, key pair, and policy pass |
| Server/ingress | Install new certificate/key and reload | TLS handshake succeeds; hostname and chain accurate |
| Client/workload | Issue and deploy new client cert | mTLS succeeds; principal maps to exact workload |
| Authorization mapping | Update allowlist/identity mapping if serial/key changed | Permissions not broadened; new subject still accurate |
| Cleanup | Revoke and delete old key | No legitimate clients depend on old credential |

### Bounded rollback

In a planned rotation, if the new certificate has a configuration error while the old key is uncompromised and still valid, rolling back to the old version within policy limits may be acceptable. Rollback must never automatically restore a certificate that was revoked or marked compromised. If the old private key is suspected of compromise, do not use it as a rollback option; fix the new certificate configuration or issue another fresh key pair.

Every step should have health checks and stop conditions: handshake success rate, certificate serial being served, number of client certs accepted, chain/hostname error rate, latency, and failed request count. Test from both internal and external networks, as trust stores may differ.

## 5. Rotating CAs and trust anchors

CA rotation is more complex than replacing a leaf certificate because trust anchors may be installed across hundreds of verifiers. If you replace a CA before clients trust the new CA, connections can fail en masse. If you retain an old CA too long after compromise, attackers can still issue trusted certificates.

### Replacing an intermediate CA

If the root CA remains the same while the intermediate CA changes, distribute the new chain and ensure verifiers can build a path to the trusted root. Verify `Issuer`, AKI/SKI, Basic Constraints, path length, and issuance policy. Some clients may need intermediates sent in the TLS handshake; never assume every client has the same cache.

### Replacing a root CA / trust anchor

A planned root rotation typically involves these phases:

1. Distribute the new root CA into verifiers' trust stores before servers begin using the new chain.
2. During the transition window, verifiers may trust both the old root and new root if the threat model permits and the old root is uncompromised.
3. Issue leaf/intermediate certificates under the new root, roll out in batches, and test all clients/servers.
4. Once all parties have transitioned, remove the old root from trust stores and confirm no chains still depend on it.
5. If the old root is compromised, emergency procedures may require dropping trust immediately; do not keep dual trust just to avoid disruption.

```mermaid
flowchart LR
    O[Verifier trusts Root A] --> D[Distribute Root B]
    D --> T[Verifier temporarily trusts A and B]
    T --> N[Leaf certificates switch to chain B]
    N --> V[Verify all clients and servers]
    V --> R[Remove Root A from trust store]
```

This is a planned transition model. Manage trust bundles by version, verify hashes/fingerprints through an independent channel, and sign and audit changes. Never accept a new CA solely because it was sent inside a certificate chain; trust anchors must be installed per trust policy.

## 6. Revocation: CRLs, OCSP, and short-lived certificates

**Revocation** is when a CA or management system declares a certificate no longer trusted before its expiration date. Reasons include private key compromise, mis-issued certificates, subject status changes, or CA issuance errors.

| Mechanism | How it works | Trade-offs |
| --- | --- | --- |
| **CRL** (Certificate Revocation List) | CA publishes list of revoked serials; verifier downloads and checks | Can grow large, requires updates and distribution; stale caches delay revocation effect |
| **OCSP** | Verifier queries responder for a certificate's status | Depends on network and responder; must handle timeouts, privacy, and caching |
| **OCSP stapling** | Server attaches signed OCSP response during handshake when supported | Reduces client queries; server must keep responses valid and fresh |
| **Short-lived certificate** | Certificate has short lifetime and is automatically reissued | Limits exposure window when timely revocation fails; requires reliable issuer and automation |
| **Internal allowlist / identity registry** | Verifier checks serial, public key, or identity mapping in internal store | Must synchronize, cache, and protect data source; fits certain mTLS/workload systems |

Not all TLS clients check CRL/OCSP identically. Some clients soft-fail when the responder is unreachable; others have different policies. Know exactly how your libraries, runtimes, proxies, and platforms behave. When using short-lived certificates, TTLs and reissuance workflows must be short enough to limit risk without collapsing the system when the CA is temporarily unavailable.

### Revocation latency

Define **revocation latency**: the time from the revocation decision until all relevant verifiers stop accepting the certificate. Latency can stem from CRL caches, OCSP caches, outdated trust bundles, stale TLS connection pools, un-reloaded proxies, or services retaining old identity mappings. For sensitive systems, measure and test this latency rather than only checking that the CA marked the serial revoked.

## 7. mTLS and certificate rotation for workloads

In mTLS, both client and server present certificates and prove private key possession during the TLS handshake. Client certificates typically carry a workload/service identifier in a SAN URI or DNS per policy. Rotation must ensure peers can verify the new certificate and still map it to the exact principal.

For example, `checkout` calls `orders`:

```mermaid
sequenceDiagram
    participant C as Workload checkout
    participant CA as Workload CA / issuer
    participant O as Service orders
    C->>CA: Request new certificate using verified workload identity
    CA-->>C: New certificate + chain
    C->>O: TLS ClientHello
    O-->>C: Server certificate
    C->>O: New client certificate + CertificateVerify
    O->>O: Verify chain, validity, SAN, EKU, and status
    O->>O: Map SAN URI to principal checkout
    O-->>C: Handshake complete if policy permits
```

Principles:

- Use an issuer that verifies workload identity before issuance; never allow workloads to pick arbitrary URI SANs.
- Issue short-lived certificates and automate rotation when infrastructure supports it; keep private keys in an appropriate protected zone.
- Verifiers check trust domain, SAN, `clientAuth` EKU, chain, and status; never check only "certificate signed by CA."
- When rotating keys/certificates, handle connection pools and long-lived TLS connections; the old certificate may remain in use on pre-established connections.
- When a workload is deleted or changes permissions, revoke identity mappings and credentials; do not let an old certificate continue calling APIs solely because it is unexpired.
- Workload identity does not replace business permissions; an authenticated `checkout` is still allowed to call only operations in policy.

In a service mesh, sidecars or proxies may automatically obtain and rotate certificates. Know where keys are stored, where TLS terminates, how trust bundles are distributed, how reloads occur, and how applications observe identity. A misconfigured mesh may authenticate the proxy without authenticating the origin workload, or trust client-supplied headers.

## 8. Common risks during rotation

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Renewing while keeping a compromised private key | Attacker continues proving key possession | Rekey, issue new certificate, and cut off old key |
| Issuing new cert with wrong SAN/EKU | Clients reject or identity expands unintentionally | Verify SAN/EKU/Key Usage and real endpoints before cutover |
| Deploying new cert but missing one replica | Partial traffic fails or keeps serving old certificate | Complete inventory, phased rollout, monitor serial per node |
| Distributing private keys via repositories/logs/CI artifacts | Expands key exposure surface | Secret manager/HSM, least privilege, log redaction, and artifact checks |
| Revoking CA/leaf while verifiers cache old status | Revoked certificates continue to be accepted | Measure revocation latency, invalidate and test caches/connection pools |
| Rotating root CA before updating trust stores | Widespread TLS connection failures | Trust bundle transition, bounded dual trust, and client verification |
| Retaining old trust root after compromise | Attacker keeps issuing trusted chains | Emergency distrust, remove trust anchor, and handle incident |
| Skewed system clocks | New certificate seen as not yet valid or old certificate still trusted | Synchronize time and monitor skew |
| Rolling back to a compromised private key | Restores the exact credential an attacker can use | Forbid rollback to revoked/compromised credentials; issue fresh key |
| Swapping certificate file without reloading service | Process continues serving old certificate | Controlled reload/restart and verify serial on live connections |
| Skipping internal TLS hops behind load balancer | Attackers on internal network intercept or spoof peers | mTLS/backend TLS and verify proxy origin per threat model |

## 9. Controlled rotation pattern in Java pseudocode

The snippet below describes business orchestration, not a specific CA or TLS library API. Key generation, CSR creation, X.509 verification, and key storage must use maintained libraries/security hardware.

```java
RotationResult rotateCertificate(CertificateRecord current) {
    requireRotationPermission(current.owner(), current.environment());
    requireCurrentCertificateNotCompromisedOrUseEmergencyFlow(current);

    // New key pair; private key generated in HSM/secure key store
    // if policy requires and never exported as plaintext.
    KeyHandle newKey = keyProvider.generateKey(current.keyPolicy());
    Csr csr = csrBuilder.create(
        newKey.publicKey(),
        current.approvedSubject(),
        current.approvedSans(),
        current.approvedKeyUsage()
    );

    Certificate issued = caClient.issue(csr, current.profile());
    certificateVerifier.verifyIssuedCertificate(
        issued,
        newKey.publicKey(),
        current.expectedTrustChain(),
        current.approvedSans(),
        current.expectedEku(),
        clock.instant()
    );

    secretStore.stage(current.owner(), newKey, issued);
    deployment.rolloutCanary(current.owner(), issued.serialNumber());
    healthChecks.requireHandshakeAndIdentityMatch(current.owner(), issued);
    deployment.rolloutRemaining(current.owner(), issued.serialNumber());
    healthChecks.requireAllReplicasUse(current.owner(), issued.serialNumber());

    // Cut over only after all legitimate consumers use the new cert.
    trustRegistry.stopAccepting(current.serialNumber());
    revocationService.revokeIfPolicyRequires(current);
    keyProvider.destroyWhenSafe(current.privateKeyHandle());
    audit.recordRotation(current, issued, "COMPLETED");
    return RotationResult.completed(issued.serialNumber());
}
```

In real implementations, handle CA timeouts, rejected CSRs, wrong certificate profiles, partial rollouts, replicas failing to reload, clients holding old connections, and revocation failures. Workflows should track states such as `PREPARING`, `ISSUED`, `STAGED`, `ACTIVE`, `OLD_REVOKED`, and `COMPLETED` for retries and auditing. Never mark complete until verifying the new certificate is actively served and the old certificate is no longer accepted per policy.

**Emergency rotation** must be kept separate: if a private key or CA is compromised, prioritize dropping trust and issuing new keys/certificates under incident response procedures. Never apply normal overlap or rollback if they allow compromised credentials to remain valid.

## 10. Automation and operations

Certificate rotation can be automated using ACME for TLS servers, internal CAs, cert-manager, workload identity agents, or service meshes. Automation reduces missed expirations but does not replace policy and observability.

An automated system should include:

- **Inventory:** owner, subject/SAN, issuer, serial, endpoint, key location, expiry, and consumers.
- **Renewal window:** start renewal early enough before expiration to handle CA or rollout failures; never wait until the final hour.
- **Policy validation:** verify SAN, EKU, Key Usage, algorithm, trust chain, and validity before distribution.
- **Secure key generation:** generate keys in a protected location; avoid passing private keys through untrusted pipelines.
- **Atomic rollout/reload:** support versioned certificate/key replacement, rolling back only to still-trusted credentials.
- **Observability:** metrics for time to expiration, active serials being served, handshake failures, updated verifier counts, and revocation status.
- **Alerting:** alerts for expiring certs, failed renewals, out-of-sync trust bundles, or unexpected certificates.
- **Audit:** log actor, timestamp, old/new serials, issuer, reason, outcome, and approval; never log private keys.
- **Incident path:** capability to rapidly revoke, rotate keys, and update trust during compromise.

ACME can automate domain-validated certificate issuance and renewal, yet domain validation control must be protected. An attacker who hijacks DNS or the HTTP challenge path can obtain certificates for the domain. Protecting DNS, CA accounts, ACME API tokens, and deployment permissions is part of the trust boundary.

### Metrics to monitor

| Metric | Operational question |
| --- | --- |
| Certificates expiring in 7/30 days | Is there enough time to handle renewals? |
| Renewal success/failure rate | Are the issuer, DNS challenge, or pipeline stable? |
| Active serial served per node | Are any replicas still pending cutover? |
| TLS handshake failures by cause | Chain error, hostname, EKU, expiry, or trust store? |
| Revocation latency | How long after a revocation decision do all verifiers reject? |
| Key access / export events | Is the private key being accessed or exported anomalously? |
| Trust bundle version drift | Are any verifiers still trusting old roots/intermediates? |

## 11. Testing certificate rotation

| Scenario | Expected result |
| --- | --- |
| New certificate has SAN not matching hostname | Rejected prior to cutover |
| New certificate missing `serverAuth` or `clientAuth` EKU per role | Verifier rejects |
| New certificate chain does not reach expected trust anchor | Connection fails in testing; not deployed to production |
| Public key in certificate mismatches installed private key | Service fails to activate and alerts |
| One replica has not reloaded new certificate | Metrics/health check detect; rotation not marked complete |
| Old client certificate revoked | Verifier rejects within committed revocation latency |
| New root CA not yet distributed to some clients | Rollout halts or follows dual-trust plan; no full cutover |
| Old root CA compromised | Emergency distrust; no dual trust retained for convenience |
| Node clock skewed | Health check flags abnormal `Not Before`/`Not After` |
| CA unavailable when renewal needed | Early alerts, retries, and continuity plan without using compromised keys |
| Old private key exposed | Generate new key pair, drop trust in old key, review usage and related revocations |
| Rollback requested after old key revoked | System refuses rollback to untrusted credential |
| Long-lived connection still uses old certificate | Identify and re-establish connection per policy; do not inspect only files on disk |
| Secret appears in logs or CI artifacts | Tests detect it and key exposure response workflow triggers |

### Hands-on scenario

A Kubernetes cluster runs 20 replicas of `orders-api`, sharing a certificate and private key mounted from a secret. The certificate expires in 5 days. The ops team creates a new certificate but only updates the secret; 3 replicas have not reloaded. One week ago, logs showed the old private key may have been printed by a CI pipeline.

**Requirement:** build a rotation plan and decide whether the old certificate may be kept during an overlap period.

**Solution approach:**

1. Treat the old private key as potentially compromised; classify this as an **emergency key rotation**, not routine renewal.
2. Inventory every place where the old key is mounted, cached, or copied; identify certificate serial, issuer, SAN, verifiers, and active traffic.
3. Generate a new key pair in a protected zone, issue a new certificate with exact SAN/EKU; verify chain, validity, and key match.
4. Roll out to all 20 replicas in a controlled manner; force reload or rolling restart, verifying serials via live handshakes and per-replica metrics.
5. Cut off acceptance of the old certificate/key as quickly as possible per incident procedures; do not maintain a long overlap merely to wait for stale replicas if doing so lets an attacker keep using the key. Handle the 3 un-reloaded replicas by isolating/restarting or draining them from traffic.
6. Revoke the old certificate, update CRL/OCSP or trust registry, clear caches/connection pools, investigate the pipeline, and purge copies of the private key.
7. Test that verifiers reject the old certificate, confirm all replicas serve the new serial, review anomalous access, and improve log redaction/secret handling.

## 12. Self-check questions

1. **How does renewal differ from key rotation?** Renewal issues a new certificate and may keep the same key pair; key rotation generates a new key pair. If the old private key was compromised, renewing with the same key does not eliminate the risk.
2. **Why must SAN and EKU be verified before cutover?** SAN defines endpoint identity; EKU/Key Usage restricts intended usage. A CA-signed certificate with the wrong hostname or role is still invalid for connections.
3. **Is overlap always safe?** No. It only fits planned rotations when the old credential remains trustworthy, with a time limit and exit criteria. During a compromise, trust in the old credential must be severed.
4. **Does revoking at the CA mean every verifier rejects immediately?** No. CRL/OCSP, caches, trust registries, proxies, and connection pools can introduce latency; this must be measured and tested.
5. **Why must CA rotation update trust stores first?** If verifiers do not yet trust the new root/intermediate, the new chain will be rejected. Use planned trust transitions or emergency distrust when the old CA is compromised.
6. **What must the target service check when rotating an mTLS client certificate?** Chain, validity, SAN/identity, `clientAuth` EKU, revocation status, and principal/permission mapping per policy.
7. **Should you roll back to an old private key after discovering key compromise?** No. Issue a new key pair and treat the old credential as compromised.

**Key takeaway:** Secure certificate rotation is the controlled transition of **keys, certificates, and verifier trust**. Distinguish renewal from rekeying, validate SAN/EKU/chain, protect private keys, roll out and observe all nodes, manage time-bounded overlaps, measure revocation latency, and transition trust stores properly. When a private key or CA is compromised, prioritize dropping old trust and recovering with new keys rather than keeping dangerous credentials for convenience.
