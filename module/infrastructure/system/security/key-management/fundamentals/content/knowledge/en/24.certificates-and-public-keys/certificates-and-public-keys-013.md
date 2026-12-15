# Certificate Pinning

## Learning Objectives

After this lesson, you will be able to:

- Explain what certificate pinning is and why pinning adds a trust constraint beyond ordinary TLS certificate checking.
- Distinguish pins by full certificate, Subject Public Key Info (SPKI), intermediate CA, and trust anchor.
- Design a pinset containing active and backup pins, and plan bootstrap, rotation, and emergency recovery.
- Understand the impact of pinning on certificate renewal, key rotation, CA rollover, CDNs, multi-region setups, and applications with long update lifecycles.
- Implement pinning while preserving checks for certificate path, hostname, validity, purpose, and revocation status.
- Identify scenarios where pinning causes outages or weakens security, especially when lacking backup pins and a reliable update channel.

## 1. What Is Certificate Pinning?

Certificate pinning is a technique that restricts which certificates or public keys a client accepts for a specific service. The client pre-stores one or more expected values and compares them against the certificate or public key received during TLS connection setup.

In standard TLS, a client checks whether the certificate chain leads to a trusted trust anchor, the hostname matches, the certificate is within validity, and the usage purpose is appropriate. If all conditions pass, the client can accept a new certificate issued by any CA trusted in the client's trust store that is permitted to issue for that hostname.

Pinning adds a constraint: beyond the certificate being valid under PKI, a certificate or public key in the chain must match a pin configured for the service. This can reduce the risk of a CA being abused or an unexpected certificate being issued for the domain.

Pinning does not replace PKI. A matching pin does not prove the certificate is still valid, has the right hostname, has the right EKU, or has not been revoked. Secure designs must preserve ordinary TLS validation steps and use pinning only as an additional condition.

## 2. What Does Pinning Add to TLS?

A TLS client typically relies on a trust store containing root CAs and certificate verification rules. When a trusted CA is compromised, misconfigured, or misissues a certificate for a domain, some clients might accept a forged certificate if it passes standard checks.

With pinning, the client also requires the received public key or certificate to belong to a pre-approved set of values. An attacker needs either the private key corresponding to the pin, or to compromise the client's pin distribution/update mechanism, in order to impersonate the endpoint in a way the client accepts.

```mermaid
flowchart TD
    A[Client receives certificate from TLS server] --> B[Validate chain to trust anchor]
    B --> C{Chain, validity, purpose valid?}
    C -->|No| X[Reject connection]
    C -->|Yes| D[Check hostname / identity]
    D --> E{Name and identity match?}
    E -->|No| X
    E -->|Yes| F[Compare SPKI or certificate against pinset]
    F --> G{Allowed pin matches?}
    G -->|No| X
    G -->|Yes| H[Accept TLS peer]
```

Pinning can be helpful when the client controls its trust policy—for example, a mobile app connecting to sensitive APIs, an embedded device calling home to a control plane, or internal services using mTLS. It also increases operational responsibility: changing a certificate or key without updating pins can lock out all clients.

## 3. Threat Model and Limitations of Pinning

Pinning typically aims to mitigate risks from:

- Public or enterprise CAs misissuing a certificate for a hostname.
- A CA being compromised or abused to issue unexpected certificates.
- Client trust stores containing too many CAs that the service does not need to trust.
- Certain forms of TLS interception relying on certificates trusted by the client yet not belonging to keys approved by the service.
- Errors in certificate management workflows of high-sensitivity services.

Pinning does not solve every problem:

- If an attacker obtains the private key corresponding to a pin, pinning still accepts that key until the pin is changed or the certificate is rejected by other checks.
- If the client's application, device, or OS is compromised, an attacker can patch pinning logic, read post-decryption data, or alter pins in memory.
- If the server is compromised and the attacker can use the pinned private key, pinning cannot distinguish the legitimate server from a hijacked server.
- If the pinset is updated over an insecure channel, an attacker can replace pins with their own values.
- Pinning does not protect data after TLS terminates at a compromised proxy or endpoint.
- Pinning does not replace authorization, access control, encryption at rest, or API protection.

Before enabling pinning, clearly define which attacker the system aims to defend against, which clients are under control, how pins are distributed, and how to recover if pins are wrong.

## 4. Common Types of Pins

Pinning can target different objects within the certificate chain. The choice of pin determines strictness and sensitivity to infrastructure changes.

| Pin Type | Stored Value | When Certificate Changes | Trust Scope |
|---|---|---|---|
| Certificate fingerprint | Hash of entire DER certificate | Usually changes when certificate is reissued, even if public key stays the same | Very specific to a single certificate |
| Leaf SPKI pin | Hash of Subject Public Key Info in leaf certificate | Stays the same if new certificate uses the same public key | Specific to the endpoint's key |
| Intermediate CA SPKI pin | SPKI hash of intermediate CA | Stays the same when leaf changes under the same intermediate key | Broader, accepts valid leaves from that CA |
| Root/trust anchor pin | SPKI hash or identifier of trust anchor | Can remain stable across many intermediates/leaves | Broadest among common options |
| Chain-set pin | One or more hashes of certificates/keys in path | Depends on chain built by client | Flexible, yet depends on path building |

No single pin type is best for all systems. Leaf SPKI is often a well-scoped choice for an endpoint, yet requires a key rotation plan. Pinning an intermediate or root reduces updates when leaves change, yet permits many certificates issued by that CA and therefore narrows additional trust less tightly.

## 5. Certificate Fingerprint Pinning

Certificate fingerprint pinning computes a hash over the entire DER certificate, commonly using SHA-256. The client compares the received fingerprint against stored values.

```text
certificatePin = Base64(SHA-256(certificateDER))
```

The advantage is identifying the exact certificate. The drawback is that any change inside the certificate alters the fingerprint: serial number, validity, SAN, issuer, extensions, or signature. Upon certificate renewal, the pin typically must be updated even if the public key remains unchanged.

This pin type fits devices or connections with static certificates, infrequent replacement lifecycles, and reliable pin-management channels. For TLS services rotating certificates frequently, pinning full certificates easily causes outages.

Do not confuse a certificate fingerprint with a public key fingerprint. They are computed over different data and behave differently under rotation.

## 6. SPKI Pinning

Subject Public Key Info (SPKI) is the X.509 structure containing the public key algorithm and public key material. SPKI pinning computes the hash over the DER encoding of SPKI rather than the entire certificate.

```text
spkiPin = Base64(SHA-256(DER(SubjectPublicKeyInfo)))
```

If a CA reissues a certificate with a new serial, validity, or extensions while the subject continues using the same key pair, the SPKI pin does not change. When the subject changes key pairs, the SPKI pin changes and clients must receive the updated pinset before the server switches to the new key.

SPKI pinning is generally better suited than certificate fingerprint pinning for applications needing periodic certificate renewal. However, if a key is compromised and remains unchanged, pinning will continue accepting that public key unless other checks reject it. On key compromise, replace the key pair and update pins.

An SPKI pin is commonly represented as Base64 of a SHA-256 digest. Standardize encoding, padding, casing, and storage format to avoid mismatches due to formatting differences.

## 7. Pinning Leaf, Intermediate, or Root?

### Pinning Leaf Public Key

Leaf SPKI pinning restricts connections to the endpoint's public key. Its scope is narrow and easy to explain. It fits when the organization controls server keys and can update clients before changing keys.

The main risk is key rotation. If the server switches to a new key before clients hold the new pin, connections fail even though the new certificate is completely valid under PKI.

### Pinning Intermediate CA

Intermediate SPKI pinning allows leaf certificates to change as long as the chain still contains the pinned intermediate key and other PKIX checks pass. This is less sensitive to leaf renewals and endpoint key changes.

In return, pinning accepts many leaf certificates that intermediate can issue. If an intermediate has overly broad issuance rights, pinning constrains endpoints less tightly than a leaf pin.

### Pinning Root or Trust Anchor

Root SPKI pinning is similar to restricting which trust anchors a client accepts. If a client has a broad trust store, root pinning can narrow CA scope; yet if that root has many intermediates and namespaces, pinning still does not identify a specific endpoint.

During root rollover, clients must receive updated pins or trust anchors. This is usually the hardest change because roots may be distributed across many application versions and devices.

### Pinning Multiple Components in the Chain

Some implementations check whether at least one SPKI in the chain matches the pinset. This can support multiple paths, yet requires defining clearly which chain is inspected, which certificates count as leaf/intermediate, how cross-signing is handled, and how libraries build paths.

Do not pin an arbitrary certificate in the chain without understanding client chain building. The same leaf can be built into different paths on different devices.

## 8. Pinning Is an Additional Condition on Top of PKIX

A client must continue checking:

1. Signatures of every certificate in the path.
2. Trust anchor present in an accepted trust store.
3. Validity of leaf and CA certificates.
4. Hostname or service identity matching expected SAN/identity.
5. Appropriate Basic Constraints, Key Usage, EKU, and purpose.
6. Name Constraints, policies, and critical extensions if applicable.
7. Revocation status per CRL/OCSP policy or equivalent mechanism.
8. Matching an allowed pin against the certificate/key belonging to the exact endpoint.

If a client skips chain validation and only compares pins, pinning can become a weaker trust mechanism than expected. For instance, a self-signed certificate containing a pinned public key could be accepted even without a valid chain, with a wrong hostname, or with improper validity.

Pinning does not make a certificate more valid. It merely adds a restriction on which keys or certificates are accepted after foundational validation conditions pass.

## 9. Static Pinning and Trust On First Use

**Static pinning** stores pre-approved pins inside the application, configuration, or device. Pins can be bundled in binaries, firmware, signed configurations, or trust policies deployed via MDM.

The advantage is that clients can verify keys on the very first connection without learning keys from an untrusted connection. The drawback is that pins must be updated when keys change; old clients may not receive new pins.

**Trust On First Use (TOFU)** records the key on the first connection and warns or rejects if the key changes later. This is useful in certain managed environments yet carries risk if the first connection is MITMed. An attacker could cause the client to record the attacker's key as trusted.

TOFU requires a trusted bootstrap channel or out-of-band confirmation step, such as fingerprints provided via an independent channel. Never treat the first connection over an untrusted network as sufficient proof to establish a pin.

## 10. Pinsets and Backup Pins

A pinset is the set of pins a client accepts for an endpoint. A pinset should contain at least:

- **Current pin:** pin of the key currently serving active traffic.
- **Backup pin:** pin of a backup key already generated and protected, though possibly not yet active in production.

When the current key needs rotation, clients already holding the backup pin can accept the new key once the server switches. A backup pin must represent a real generated public key whose corresponding private key is managed securely; never invent a random string and call it a backup pin.

```mermaid
flowchart LR
    A[Pinset in client] --> B[Current SPKI pin]
    A --> C[Backup SPKI pin]
    S1[Current server key] --> P1[Current pin matches]
    S2[Post-rotation server key] --> P2[Backup pin matches]
    P1 --> OK[Client accepts after PKIX]
    P2 --> OK
```

A pinset can contain more than two pins if the system spans multiple regions, endpoints, or transition windows. However, each added pin widens the accepted key set; include only approved keys with accountable owners.

## 11. Managing Pins as Cryptographic Assets

A pin is not a private key, yet it is critical security metadata. Wrong pins can cause outages; overly broad pins can diminish trust restriction effectiveness.

A pin inventory should record:

| Field | Purpose |
|---|---|
| Pin ID | Unique identifier in the management system |
| Endpoint/hostname | Service to which the pin applies |
| Pin type | Certificate fingerprint, leaf SPKI, intermediate SPKI, or trust anchor |
| Digest algorithm | E.g., SHA-256 per policy |
| Pin value | Canonicalized and encoded digest |
| Key ID/version | Link to key in HSM/KMS or key inventory if available |
| Status | Current, backup, scheduled, retired, or revoked |
| Valid from / until | Planned validity window of the pin |
| Owner / approver | Accountable owner and approver |
| Client versions | App/firmware versions containing the pin |
| Rotation ticket | Change and testing evidence |

Never store private keys alongside pins. Do not log pins as sensitive identifying data unnecessarily; instead use Pin ID or truncated fingerprints for reconciliation.

## 12. Bootstrapping Pins Safely

Clients must obtain pins from a trustworthy source. Bootstrap methods include:

- Bundling pins inside an application signed by a trusted distribution platform.
- Placing pins in firmware or device configuration during controlled manufacturing/enrollment workflows.
- Distributing pins via MDM or an authenticated, digitally signed configuration service.
- Using out-of-band provisioned trust anchors or signed metadata.
- For internal systems, tying pins to service identities issued and managed by a trusted control plane.

If pins are fetched from the very endpoint being pinned without independent signatures or authentication, an attacker can swap both the certificate and the pin. Pin updates require integrity, source authentication, replay protection, and anti-rollback.

A signed pin configuration should bind to endpoint, policy version, effective timestamps, and a monotonically increasing version. Clients must verify signatures using pre-provisioned trust keys and reject configs older than the already-accepted version.

## 13. Pin and Server Key Rotation Workflow

Rotation must be designed before the first pin is released. General workflow:

1. Generate a new key pair in an HSM, KMS, or appropriate protection boundary.
2. Compute the SPKI pin of the new public key and verify with an independent tool.
3. Add the new pin into clients' backup pinsets via a trusted update channel.
4. Measure client adoption of the new pin and verify active versions.
5. Issue a certificate for the new key; check chain, SAN, EKU, and TLS conditions.
6. Deploy the new certificate by region/cluster with rollback capability.
7. Monitor handshakes, pin mismatches, PKIX errors, and legacy client ratios.
8. When ready, promote the new pin to current and retain the old pin during an approved overlap window.
9. Remove the old pin only once client populations and server fleets have transitioned per criteria.

```mermaid
sequenceDiagram
    participant K as KMS / HSM
    participant C as Client release
    participant S as Server fleet
    participant M as Monitoring
    K->>K: Generate new key pair
    K-->>C: New public key / SPKI pin
    C->>C: Release pinset with current + backup
    C-->>M: Report updated clients
    S->>S: Install certificate using new key
    S-->>M: TLS handshakes with new key
    M-->>C: Confirm client success rate
    C->>C: Keep old pin during overlap then retire
```

Never deploy a new server key before critical clients hold the new pin, unless a controlled fallback path exists. For mobile apps with slow-updating users, account for months or years of legacy version survival.

## 14. Certificate Renewal vs. Key Rotation

Renewal and key rotation are two distinct events:

- **Renew certificate with same key:** certificate DER changes yet SPKI stays identical. Certificate fingerprint pins usually require updates; SPKI pins can remain unchanged.
- **Renew certificate with new key:** both certificate DER and SPKI change. Clients need the new pin.
- **CA rollover:** issuer or chain changes. Leaf SPKI may remain unchanged while intermediate/root pins may change.
- **Server migration:** endpoint may move to another CDN, load balancer, or provider with different keys.

Pin rotation schedules must tie to both key lifecycles and certificate lifecycles. Monitoring only certificate expiration dates is insufficient if keys can be replaced early due to compromise or infrastructure changes.

## 15. Pinning and KMS/HSM

Pinning directly relates to managing public/private key pairs. A KMS or HSM can generate and protect private keys; public keys are exported to create certificates and compute pins.

Typical workflow:

1. Generate key pair in an HSM or asymmetric-capable KMS.
2. Read public key/SPKI via permitted APIs.
3. Submit CSR or request CA to issue certificate for the public key.
4. Compute pin from canonicalized SPKI DER.
5. Record the linkage: Pin ID ↔ key ID/version ↔ certificate serial ↔ endpoint.
6. Distribute pins to clients and deploy certificate.
7. Monitor status of keys, certificates, pins, and client versions.

The private key never needs to leave the HSM to compute a pin. SPKI is public data. Ensure the public key is retrieved from the exact key ID/version and not mixed up across test, staging, and production.

If the KMS generates a new key during rotation, the new pin must be computed and approved before the server uses that key. Never reuse an old pin for a different key or update pins based solely on an alias whose target can change.

## 16. Pinning for Mobile Applications

Mobile apps typically control their HTTP/TLS client and can bundle pins inside the app. This helps when communicating with sensitive APIs, yet creates challenges due to unsynchronized release and update lifecycles between client and server.

Factors to account for:

- How many app versions remain active?
- How long can users defer updates?
- Does the app support forced updates when pins approach expiration?
- Are pins stored in binaries, native libraries, or signed remote configs?
- Are backup pins included for key rotation?
- Does a safe connection-halt mechanism exist on pin mismatch?
- Can emergency updates ship rapidly to app stores and devices?
- Can pin mismatches be observed without logging sensitive data?

Obfuscation or native code does not turn a pin into a secret. An attacker controlling a device can analyze binaries or patch logic. Pinning aims to tighten trust constraints while the client remains trustworthy, not to defeat every form of reverse engineering.

## 17. Pinning for Server-to-Server and Workloads

In server-to-server scenarios, organizations usually control both client and server and can coordinate rotation more tightly. Pinning may apply to:

- Payment gateways or partners with stable endpoints.
- High-sensitivity internal APIs.
- Device or agent control planes.
- mTLS connections between services or across administrative domains.

For internal workloads, private PKIs and short-lived certificates can simplify trust. A service mesh can manage certificates and trust bundles automatically; evaluate whether pinning adds value beyond trust bundles and identity policies.

If pinning external partners, agree beforehand on key rotation notification workflows, overlap windows, backup pins, endpoint failover, and incident contacts. Never assume a partner will keep keys unchanged or notify changes on your schedule.

## 18. Pinning in mTLS

Mutual TLS (mTLS) requires both client and server to present certificates. Pinning may be used in one or both directions, yet distinguish:

- Client pins server certificate/key to restrict which servers the client accepts.
- Server validates client certificate via PKI, trust bundles, identity mapping, and policy.
- Server may pin client public keys or CA if the enrollment model demands a narrow list.

In mTLS, certificate verification does not replace authorization. The server must map certificate identity (URI SAN, SPIFFE ID, subject, or profile-defined attributes) to API call permissions. Never grant authorization solely because a certificate chain is valid.

Pinning individual client keys creates friction when workloads are recreated frequently. Consider pinning trust domains/issuers or using short-lived identity certificates alongside managed trust bundles rather than hardcoding every leaf pin.

## 19. Pinning with CDNs, Load Balancers, and Multi-Region

A hostname can terminate TLS at multiple points: CDN, edge, load balancer, ingress, or origin. Each point may use different certificates/keys. If a client pins leaf SPKI, the pinset must cover every valid key the client might encounter across all regions and failover paths.

Before enabling pinning, build an inventory of:

- Actual hostnames and aliases.
- CDN/edge providers and certificate deployment models.
- Load balancer, ingress, and origin TLS termination points.
- Regions, disaster recovery sites, and failover endpoints.
- Current key pairs, backup keys, and rotation schedules.
- Redirects, alternate hostnames, and endpoints called by the app.

If a CDN rotates keys automatically in ways the organization cannot predict or control, leaf pinning may be unsuitable. Consider pinning a narrowly scoped intermediate, using a private PKI, or omitting pinning if operational risk outweighs benefit.

Redirects must also be controlled. An HTTP client could redirect from a pinned hostname to a different hostname. The client must enforce policy per target origin and never mistakenly apply endpoint A's pins to endpoint B. For implementation examples, disable automatic redirects or re-verify hostname and pinset after every redirect.

## 20. Browser Pinning and HPKP

HTTP Public Key Pinning (HPKP) previously allowed websites to send headers instructing browsers to remember public key pins for a period. This mechanism was removed from modern browsers due to the risk of misconfiguration locking users out of websites, alongside governance and recovery issues.

Do not deploy new HPKP headers for public websites. Modern browsers rely on Web PKI, trust stores, Certificate Transparency, revocation mechanisms, and other controls. Those mechanisms are not equivalent to static pinning inside native applications.

Certificate pinning can still fit organization-controlled applications, embedded devices, or service-to-service connections with clear rotation workflows. Evaluate client update capability and recovery before choosing it.

## 21. Pinning vs. Certificate Transparency, CAA, and Revocation

These mechanisms address different problems:

| Mechanism | Role | Does Not Replace |
|---|---|---|
| Certificate pinning | Restricts keys/certificates client accepts for endpoint | PKIX validation, hostname, and revocation |
| Certificate Transparency | Provides observability of certificate issuance in logs | Preventing misissuance or auto-revoking certificates |
| DNS CAA | Restricts which CAs a domain allows to issue certificates | Client-side certificate checks |
| CRL/OCSP | Provides revocation status | Verifying pins or hostnames |
| mTLS | Authenticates both sides via certificates | Business authorization |
| Private trust store | Restricts which CAs a client trusts | Narrowly pinning exact leaf keys if a CA issues broadly |

An architecture can combine CAA, CT monitoring, revocation, private trust stores, and pinning. Each layer requires its own owner, operational workflow, and testing criteria.

## 22. Pin Expiry and Configuration Lifetimes

Pinsets can be managed by version and effective windows. Determine:

- When does a pin take effect?
- How long is an old pin retained during overlap?
- Until when does a backup pin remain valid?
- Who has permission to add, remove, or revoke pins?
- Can pin configurations be rolled back?
- How will long-offline clients handle expired pins?

Do not automatically drop a pin merely because `validUntil` arrives if clients or servers have not finished rotation. Systems must distinguish active allowed pins, staged preparation pins, retired pins, and compromised pins.

For infrequently updated clients, a backup pin may need to persist across multiple releases. However, an overly broad or overly long-lived pinset widens the accepted key set. Balance availability against trust constraints using actual client telemetry.

## 23. Emergency Rotation When a Pin or Key Is Compromised

If the private key matching the current pin is exposed, an attacker can use that key to impersonate the endpoint under suitable conditions. Emergency procedures must:

1. Identify key ID, certificate serial, endpoint, region, and suspected compromise time.
2. Isolate or halt usage of the affected key; revoke certificate and block key per policy.
3. Activate the backup key if its private key is unaffected and its pin is already in clients.
4. Issue a new certificate and shift traffic to the new key.
5. Distribute a new pin to clients over an authenticated channel.
6. Handle clients lacking the backup pin via emergency updates or out-of-band recovery workflows.
7. Assess TLS sessions, session resumption, connection pools, and data exchanged during the exposure window.
8. Monitor pin mismatches, certificate errors, and client transition rates.
9. Retain evidence, update inventory, and perform root-cause review.

If both current and backup keys are suspected exposed, never keep trusting old pins just to preserve availability. An independent update channel authenticated by a separate trust root or device recovery workflow is required. This procedure must be designed and rehearsed before an incident.

## 24. Pin Mismatches and Error Handling

On pin mismatch, the client should reject the connection and log an investigable security event. Never automatically bypass a pin mismatch and fall back to the standard trust store, as doing so reduces pinning to an ineffective warning.

Log details should aid diagnosis without recording sensitive data:

- Endpoint/hostname and environment.
- Configured Pin ID or truncated digest.
- Received digest (if policy allows).
- Certificate serial, issuer, and check timestamp.
- App/firmware version and region.
- Separate classification for PKIX, hostname, expiry, or pin mismatch errors.

Never log private keys, session secrets, tokens, or user payloads. Do not send full certificate chains to public analytics without evaluating privacy and identifying metadata.

Distinguish pin mismatches from CA errors, hostname mismatches, expired certificates, revocation failures, TLS protocol mismatches, or network failures. Different errors require different actions.

## 25. Fail-Open and Fail-Closed

For pinning, fail-closed means rejecting the connection without a matching valid pin. This is normally the right behavior for pinning constraints. Fail-open—such as skipping pins when the server rotates certificates—negates the entire value of pinning.

Instead, engineer availability using backup pinsets, rotation overlaps, and recovery channels rather than bypassing pins. Some products offer break-glass modes, which must be approved, time-bounded, endpoint-scoped, fully audited, and never self-triggered by network errors.

Never use an unauthenticated remote config boolean `pinningEnabled=false`. If an emergency disable is ever needed, it must carry a digital signature, anti-rollback versioning, clear scope, and multi-party approval.

## 26. Updating Pins via Remote Configuration

Remote pin updates can reduce app-release dependencies, yet become a control plane capable of altering trust. Configuration requires:

- Digital signature from a pre-provisioned update key.
- Schema version and policy version.
- Explicit endpoint/hostname and pin type.
- Effective timestamps, expiry, and overlap.
- Replay and rollback protection via monotonic version/counter.
- Independent approval workflow for production pin changes.
- Audit logs, confirmed distribution, and controlled rollback capability.
- Recovery mechanism if the update key is compromised.

Never download new pins from the very endpoint being pinned and immediately trust the returned values. The update key should be separate from the pinned server key so a server compromise does not automatically allow altering trust policy.

## 27. Designing a Safe Rollout

Before enabling pinning across all clients, roll out in stages:

1. **Inventory:** collect endpoints, certificate chains, SPKIs, CDNs, regions, and client versions.
2. **Shadow evaluation:** compute pins and log match results without blocking connections, if supported by the platform.
3. **Pinset review:** verify current pin, backup pin, key provenance, owners, and approvals.
4. **Canary:** enable enforcement for internal clients or a small percentage of traffic.
5. **Observe:** monitor mismatches, expirations, regions, and client versions.
6. **Expand:** widen scope as metrics stabilize and rollback plans stand ready.
7. **Rotation drill:** rehearse switching to the backup pin before enabling for all clients.
8. **Retire:** remove old pins once criteria are met and approved.

Do not treat shadow mode as final proof that pinning is safe. It only reveals valid keys clients currently encounter; independent verification of each pin's provenance and ownership is still mandatory.

## 28. Testing Pinning

The test matrix must cover both success and failure scenarios:

| Scenario | Expected Outcome |
|---|---|
| Valid chain, matching hostname, current pin matches | Accept |
| Valid chain, matching hostname, backup pin matches | Accept per approved pinset |
| Valid chain yet pin mismatches | Reject |
| Pin matches yet certificate expired | Reject |
| Pin matches yet wrong hostname | Reject |
| Pin matches yet wrong EKU/purpose | Reject |
| Untrusted chain yet pin matches | Reject |
| Revoked certificate per policy | Reject or handle per defined revocation policy |
| Certificate renewal with same key | SPKI pin still matches; certificate fingerprint pin may change |
| Key rotation with backup pin present | New connection accepted after PKIX |
| Key rotation without updated pin | Reject and emit alert |
| Redirect to another hostname | Enforce pinset and hostname policy of target origin; do not inherit blindly |
| CDN failover to another key | Accept only if key was pre-pinned |
| Remote pin config signature tampered | Reject config |
| Old remote pin config replayed | Reject due to version rollback |
| CRL/OCSP unreachable | Handle per separate revocation policy; do not bypass pin |
| Client lacks backup pin | Execute recovery/update per runbook; never fail-open |

Beyond unit tests, run integration tests across real OSes, TLS providers, proxies, CDNs, and physical devices. The same certificate chain can behave differently due to varying path building or trust stores.

## 29. Example: Computing an SPKI Pin with OpenSSL

For a PEM certificate, you can extract the public key as DER SubjectPublicKeyInfo, then compute SHA-256 and Base64:

```bash
openssl x509 -in server.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256 -binary \
  | openssl base64 -A
```

The output is a Base64-encoded SPKI pin. For a certificate chain, specify which certificate is being computed: leaf, intermediate, or root. Do not take a fingerprint from `openssl x509 -fingerprint` and mistake it for an SPKI pin; that command normally hashes the entire certificate DER.

To verify a pin independently, compute it from the DER public key exported from HSM/KMS and compare against the pin extracted from the certificate. The two values must match if the certificate holds the exact public key of the approved key ID/version.

## 30. Java 17 Example: PKIX Validation Plus SPKI Pinning

The example below uses the platform's default trust manager to validate the certificate chain, then verifies the leaf certificate's SPKI pin. HTTPS endpoint identification is enabled to check hostnames. Automatic HTTP redirects are disabled so the application can enforce origin-specific policies.

```java
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.Set;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.TrustManager;
import javax.net.ssl.TrustManagerFactory;
import javax.net.ssl.X509ExtendedTrustManager;
import javax.net.ssl.X509TrustManager;

public final class PinnedHttpClient {
    private PinnedHttpClient() {}

    public static void main(String[] args) throws Exception {
        TrustManagerFactory factory = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        factory.init((java.security.KeyStore) null);

        X509TrustManager platformTrust = null;
        for (TrustManager manager : factory.getTrustManagers()) {
            if (manager instanceof X509TrustManager x509) {
                platformTrust = x509;
                break;
            }
        }
        if (platformTrust == null) {
            throw new IllegalStateException("No platform X509TrustManager");
        }

        // Replace these examples with verified SHA-256 SPKI pins.
        Set<String> pins = Set.of(
                "BASE64_SHA256_OF_CURRENT_LEAF_SPKI",
                "BASE64_SHA256_OF_BACKUP_LEAF_SPKI");

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, new TrustManager[] {
                new SpkiPinningTrustManager(platformTrust, pins)
        }, new SecureRandom());

        SSLParameters parameters = new SSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        HttpClient client = HttpClient.newBuilder()
                .sslContext(context)
                .sslParameters(parameters)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI endpoint = URI.create("https://api.example.internal/health");
        HttpRequest request = HttpRequest.newBuilder(endpoint).GET().build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status: " + response.statusCode());
    }

    static final class SpkiPinningTrustManager extends X509ExtendedTrustManager {
        private final X509TrustManager delegate;
        private final X509ExtendedTrustManager extended;
        private final Set<String> allowedPins;

        SpkiPinningTrustManager(X509TrustManager delegate,
                                Set<String> allowedPins) {
            this.delegate = delegate;
            this.extended = delegate instanceof X509ExtendedTrustManager x
                    ? x : null;
            this.allowedPins = Set.copyOf(allowedPins);
        }

        private void validateServer(X509Certificate[] chain, String authType,
                                    Socket socket, SSLEngine engine)
                throws CertificateException {
            if (extended != null) {
                if (engine != null) {
                    extended.checkServerTrusted(chain, authType, engine);
                } else if (socket != null) {
                    extended.checkServerTrusted(chain, authType, socket);
                } else {
                    extended.checkServerTrusted(chain, authType);
                }
            } else {
                delegate.checkServerTrusted(chain, authType);
            }

            if (chain == null || chain.length == 0) {
                throw new CertificateException("Empty server certificate chain");
            }
            String actualPin = spkiPin(chain[0]);
            if (!allowedPins.contains(actualPin)) {
                throw new CertificateException("Server SPKI pin mismatch");
            }
        }

        private static String spkiPin(X509Certificate certificate)
                throws CertificateException {
            try {
                byte[] spki = certificate.getPublicKey().getEncoded();
                byte[] digest = MessageDigest.getInstance("SHA-256")
                        .digest(spki);
                return Base64.getEncoder().encodeToString(digest);
            } catch (Exception e) {
                throw new CertificateException("Cannot calculate SPKI pin", e);
            }
        }

        @Override
        public void checkServerTrusted(X509Certificate[] chain, String authType)
                throws CertificateException {
            validateServer(chain, authType, null, null);
        }

        @Override
        public void checkServerTrusted(X509Certificate[] chain, String authType,
                                       Socket socket) throws CertificateException {
            validateServer(chain, authType, socket, null);
        }

        @Override
        public void checkServerTrusted(X509Certificate[] chain, String authType,
                                       SSLEngine engine)
                throws CertificateException {
            validateServer(chain, authType, null, engine);
        }

        @Override
        public void checkClientTrusted(X509Certificate[] chain, String authType)
                throws CertificateException {
            delegate.checkClientTrusted(chain, authType);
        }

        @Override
        public void checkClientTrusted(X509Certificate[] chain, String authType,
                                       Socket socket) throws CertificateException {
            if (extended != null) extended.checkClientTrusted(chain, authType, socket);
            else delegate.checkClientTrusted(chain, authType);
        }

        @Override
        public void checkClientTrusted(X509Certificate[] chain, String authType,
                                       SSLEngine engine)
                throws CertificateException {
            if (extended != null) extended.checkClientTrusted(chain, authType, engine);
            else delegate.checkClientTrusted(chain, authType);
        }

        @Override
        public X509Certificate[] getAcceptedIssuers() {
            return delegate.getAcceptedIssuers();
        }
    }
}
```

Important notes:

- This is an illustrative example; replace placeholder pins with independently verified digests.
- `getPublicKey().getEncoded()` returns SubjectPublicKeyInfo encoding on common Java providers; test against the actual provider.
- The example pins the leaf SPKI and is suitable only for a client dedicated to the endpoint matching those pins. Never arbitrarily reuse this client across different origins.
- The default trust manager still performs chain validation against the platform trust store; hostname verification is enforced via `SSLParameters`.
- Revocation checking is not automatically guaranteed merely because pinning is enabled. Configure CRL/OCSP per application policy and test freshness/failure behavior.
- Never install a trust-all trust manager, never omit hostname verification, and never check only pins while skipping PKIX.
- In production, handle redirects, proxies, connection pools, TLS session resumption, and secondary origins under separate policies.

## 31. Case Study: Mobile App Calling a Payment API

A mobile app calls a payment API via `api.pay.example`. The organization wants to reduce risk from misissued certificates. The app uses leaf SPKI pinning with one current pin and one backup pin.

Operations generates the current key in an HSM, issues the certificate, and embeds the SPKI pin in the app. Ahead of rotation, they generate a new key, compute the new pin, and release an app version containing both the current and backup pins. Telemetry shows the vast majority of devices are on the new version; then the server deploys the new certificate region by region.

During the transition window, old clients hold only the old pin and would be rejected if un-updated. Thus, the team keeps the old endpoint during an overlap period, encourages app updates, and retires the old endpoint/key only when client ratios meet criteria. They maintain an emergency update signed by an independent update key in case the current pin is compromised.

The lesson is that pinning requires coordinating client and server releases. Without control over client updates or a recovery path, security gains can be outweighed by the risk of locking users out of the service.

## 32. Case Study: Internal Services Using a Private PKI

A microservice platform uses a private CA and short-lived workload certificates. Instead of pinning individual leaf keys across thousands of pods, clients trust a trust bundle of an intermediate dedicated to workload identity and verify URI SANs against service identities.

The organization considers pinning the intermediate SPKI to restrict trust to the exact issuing CA. During intermediate rollover, the control plane distributes the new trust bundle first, allows a timed overlap, and then migrates workload certificates to the new branch.

In this model, a trust bundle can fit better than leaf pins because workloads are recreated frequently. Pinning should be retained only if it creates an additional trust constraint beyond the private trust store, SAN identity, and authorization policy.

## 33. Anti-Patterns to Avoid

1. **Having only a single pin.** Losing or rotating the key can lock out clients.
2. **Pinning certificate fingerprints on frequently renewed endpoints.** New certificates can change fingerprints even when keys stay identical.
3. **Pinning an overly broad root without justification.** Acceptance scope approaches trusting that entire CA.
4. **Pinning while skipping PKIX or hostname verification.** Weakens foundational verification.
5. **Ignoring pin mismatches to preserve availability.** Pinning ceases to be an enforcement control.
6. **Fetching pins from the unauthenticated endpoint itself.** An attacker can swap both certificate and pin simultaneously.
7. **Failing to account for CDNs, regions, and failover.** A legitimate endpoint could use another unpinned key.
8. **Lacking client version inventory.** No visibility into how many clients still hold old pins.
9. **Sharing a pinset across unrelated hostnames.** Unintentionally widens trust scope.
10. **Not rehearsing emergency rotation.** On key compromise, the organization does not know how to update pins.
11. **Treating TOFU as secure bootstrapping.** The first connection can be MITMed.
12. **Failing to distinguish certificate renewal and key rotation.** Can lead to redundant or missing pin updates.
13. **Not tracking backup pins.** A backup pin could belong to a lost, exposed, or unusable key.
14. **Ignoring redirects and proxies.** Clients could connect to origins lacking proper pin policies.

## 34. Pre-Enablement Pinning Checklist

- [ ] Threat model clearly identifies the risks pinning aims to reduce.
- [ ] Clear rationale exists for pinning rather than relying solely on private trust stores or mTLS.
- [ ] Appropriate pin type and chain scope selected.
- [ ] PKIX path validation, hostname/identity, validity, and purpose checking remain enabled.
- [ ] Revocation policy and CRL/OCSP failure behavior are defined.
- [ ] CDNs, load balancers, regions, failovers, and redirects are inventoried.
- [ ] Current pin and backup pin are computed from verified keys.
- [ ] Key ID/version, certificate serial, and endpoint are linked in inventory.
- [ ] Pins are provisioned via authenticated, tamper-resistant channels.
- [ ] Procedures exist for rotation, overlap, retirement, and emergency updates.
- [ ] Legacy client counts and realistic update timelines have been assessed.
- [ ] Pin mismatches reject connections and emit investigable logs.
- [ ] Tested across real OSes, TLS providers, proxies, and physical devices.
- [ ] Recovery path exists for faulty pinsets or key compromise.
- [ ] Switching to backup pin rehearsed before broad enforcement.

## 35. Pre-Rotation and Post-Rotation Checklists

### Before Rotation

- [ ] Generate new key pair and protect private key in appropriate HSM/KMS.
- [ ] Compute SPKI pin from public key of exact key ID/version.
- [ ] Verify pin with an independent tool and peer review.
- [ ] Distribute backup pin via signed update or app release.
- [ ] Measure client adoption and identify clients not yet supporting the new pin.
- [ ] Verify certificate, SAN, EKU, chain, and endpoints across all regions.

### After Rotation

- [ ] Server fleet switched to the right new certificate/key.
- [ ] Current pin and backup pin have accurate status in inventory.
- [ ] Handshake success rates and pin mismatches are within thresholds.
- [ ] Legacy clients handled per overlap plan.
- [ ] Sessions, connection pools, and failover paths verified.
- [ ] Old pin retired only after meeting criteria and obtaining approval.
- [ ] Audit and key inventory updated.

## 36. Self-Check Questions

**1. What additional condition does certificate pinning add to TLS?**

The client requires the received certificate or public key to belong to an approved pinset, in addition to passing ordinary TLS checks.

**2. Does pinning replace certificate path validation?**

No. The client must still verify chain, trust anchor, validity, hostname, purpose, and revocation per policy.

**3. How do a certificate fingerprint and an SPKI pin differ?**

A fingerprint hashes the entire DER certificate; an SPKI pin hashes the SubjectPublicKeyInfo structure. Certificate renewal usually changes fingerprints yet can preserve SPKI if the key stays unchanged.

**4. Why should there be a backup pin?**

A backup pin lets clients accept a new key during rotation without relying on unpinned connections or bypassing checks.

**5. What is the advantage of leaf SPKI pinning?**

It restricts connections to the endpoint's specific public key, narrowing trust scope compared to pinning a broad CA.

**6. What is the drawback of pinning an intermediate CA?**

It accepts many valid leaf certificates issued by that intermediate, making the pinning scope broader than a leaf pin.

**7. What risk does TOFU carry?**

If the first connection is MITMed, the client may record the attacker's key as a trusted pin.

**8. Why can pinning cause outages during certificate renewal?**

If pinning the full certificate, the new certificate may have a different fingerprint; clients will reject it even though the key stayed the same.

**9. What happens if the server switches keys before clients hold the new pin?**

Clients must reject the connection. Deploy the new pin prior to server key rotation or use an authenticated recovery channel.

**10. Does pinning stop an attacker who already stole the pinned private key?**

No. The attacker can use that key until the key/certificate is disabled and the pinset is updated.

**11. Does pinning replace CRL/OCSP?**

No. Pinning checks whether a key/certificate is in the pinset; CRL/OCSP provides revocation status.

**12. Why should you not download new pins from the pinned server itself?**

If the server or connection is controlled by an attacker, the attacker can replace both the certificate and the pin. Pin updates require signatures or an independent channel.

**13. Should HPKP be used for public websites today?**

No. HPKP was removed from modern browsers due to the risk of misconfiguration locking users out of websites and recovery difficulties.

**14. Does pinning need to account for CDNs and multi-region setups?**

Yes. Clients may encounter multiple valid keys across edges, load balancers, or failover regions; all accepted keys must be present in the pinset.

**15. Why must redirects be controlled?**

Redirects can send clients to different hostnames. Clients must apply the hostname and pin policy of the target origin rather than blindly reusing the initial origin's pins.

**16. How do KMS/HSM support pinning?**

KMS/HSM generate and protect private keys; public keys/SPKIs are exported to compute pins, linked with certificates, and distributed to clients.

**17. What risk does an overly broad pinset carry?**

It expands the number of accepted keys or CAs, diminishing trust restriction effectiveness and complicating audits.

**18. How should pin mismatches be handled?**

Reject the connection, classify the error, and record sufficient audit/telemetry for investigation; never automatically bypass pins.

**19. What protections does remote pin configuration require?**

Digital signatures, authenticated source, anti-rollback versioning, endpoint scoping, validity windows, approvals, and auditing.

**20. When is pinning not worth using?**

When the organization cannot control client updates, lacks backup pins/recovery paths, or outage risks outweigh benefits compared to private trust stores and standard PKI.

## 37. Conclusion

Certificate pinning restricts the certificates or public keys a client accepts for an endpoint, adding a layer of control alongside PKI and TLS. SPKI pinning is usually more stable than certificate fingerprints during same-key renewals, while leaf, intermediate, and root pins establish differing trust scopes.

Pinning is only safe when paired with PKIX validation, hostname and purpose checking, pinsets with backups, trustworthy bootstrapping, rotations with overlap, client version monitoring, and emergency recovery procedures. If an organization cannot update pins before keys change or cannot recover clients when pins are wrong, pinning can cause prolonged outages. Therefore, pinning decisions must rest on the threat model, client control, and operational capability across the entire certificate/key lifecycle.
