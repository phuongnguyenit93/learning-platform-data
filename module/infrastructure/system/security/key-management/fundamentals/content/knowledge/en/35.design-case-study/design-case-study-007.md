# Designing an HSM Boundary

An HSM boundary is a security boundary defining where key material is generated, stored, and used under the control of dedicated cryptographic hardware. A sound boundary design must clearly answer which components reside inside the HSM's protected boundary, which components may only invoke operations via API, which identities are authorized to call them, what data may cross the boundary, and how to detect or prevent abuse of legitimate privileges.

This case study designs an HSM boundary for a multi-tenant payment platform. The system must encrypt transaction data, protect signing keys, support rotation and recovery, and remain operable when an HSM device or deployment zone experiences an outage. The design focuses on keeping KEKs and private signing keys inside the HSM, constraining application permissions, and clarifying cases where DEKs must pass through application memory under envelope encryption.

An HSM does not automatically protect the entire application. An HSM can prevent key material from being directly extracted, yet a compromised application can still abuse the `Encrypt`, `Decrypt`, `Sign`, or `Unwrap` APIs that the application's identity is permitted to invoke. Therefore, the HSM boundary must combine hardware, networking, workload identity, per-tenant authorization, key policies, operator controls, auditing, recovery, and operational procedures.

## 1. Case Study Context

A hypothetical payment platform processes transactions for multiple merchants. Services store transaction records, reference tokens, reconciliation data, and vouchers. Certain data requires application-layer encryption for per-tenant key control. The system also signs messages exchanged with partners and signs internal artifacts.

Requirement groups:

- Each environment (production, staging, and development) has its own trust domain.
- Tenants must never use another tenant's keys.
- KEKs and private signing keys must be generated or imported under controlled ceremonies and never exported in plaintext.
- Applications may invoke only authorized operations; they hold no HSM administration privileges.
- Rotation must support reading historical data during migration.
- Backup and recovery must function when a device or site is unavailable.
- Audits must trace actor, key ID/version, operation, tenant, and outcome.
- Policy changes, restores, and destruction require appropriate approvals.
- HSM outages must never trigger silent fallback to software keys.

Exact throughput, latency, RPO, and RTO figures are derived from real workloads and operational SLAs. This case study does not assume a single universal value suited to every HSM.

## 2. Security Objectives and Trust Boundaries

The objective is to limit direct exposure to key material, minimize the number of principals authorized to use keys, and make every HSM operation controllable and auditable.

Assets to protect:

- Tenant KEKs used to wrap/unwrap DEKs.
- Private signing keys used to sign messages.
- Keys protecting backups or recovery packages.
- HSM security domains, partitions, and operator credentials.
- Policies, grants, key metadata, and key version mappings.
- Audit evidence of key usage and administration.
- Plaintext and DEKs during in-application processing.

A trust boundary is more than a network perimeter. It encompasses hardware, identity, process, tenant authorization, control plane, data plane, administrative access, and evidence storage boundaries.

## 3. Threat Model

The design must address the following threats:

| Threat | Attacker Objective | Primary Controls |
|---|---|---|
| Application RCE | Invoke `Decrypt`/`Sign` using legitimate permissions | Workload identity, tenant authorization, rate limiting, anomaly detection |
| Credential theft | Impersonate a workload | Short-lived identities, mTLS, attestation, session revocation |
| Network interception | Read or alter requests | Private networking, TLS/mTLS, endpoint validation |
| Operator compromise | Alter policies or export keys | Separation of duties, quorum, PAM, independent auditing |
| HSM admin misuse | Create principals or modify partitions | Dual control, restricted admin plane, ceremonies |
| Malicious deployment | Deploy code making unauthorized HSM calls | CI/CD controls, artifact signing, workload attestation |
| Backup theft | Steal key backups or recovery packages | Encrypted backups, independent custody, quorum |
| Audit tampering | Erase forensic trails | Append-only/WORM storage, independent collectors |
| HSM outage | Force the system onto weaker keys | Fail closed on crypto-critical paths, HA/DR |
| Cross-tenant bug | Use the wrong tenant's key | Server-side tenant binding, AAD, negative tests |

The threat model must distinguish key extraction from key misuse. An HSM can keep a private key non-extractable while still signing data sent by a compromised service. Likewise, KEKs never leave the HSM, yet an attacker holding `Unwrap` permissions can ask the HSM to unwrap numerous DEKs.

## 4. What Does the HSM Boundary Encompass?

The hardware boundary of an HSM typically encompasses the device, firmware, and the protected enclave storing/executing cryptographic operations per the vendor's certification or security model. Key objects can be marked sensitive and non-extractable according to device capabilities.

Components typically outside the hardware boundary:

- Business applications.
- Crypto gateways or key services.
- SDKs, JCA providers, or PKCS#11 client libraries.
- Host operating systems and container runtimes.
- Network switches, firewalls, and load balancers.
- CI/CD, secrets delivery, and deployment controllers.
- Operator workstations and privileged access systems.
- Audit collectors and SIEMs.

Some cloud HSMs have physical boundaries operated by the provider; the organization controls partitions, identities, and policies per service. Some on-premises HSMs let the organization control devices, server rooms, networks, and ceremonies. Read the security boundary and shared-responsibility model of the exact product.

Never describe a PKCS#11 client library or application as residing inside the HSM boundary merely because it calls the HSM. They are external components sending requests across a controlled interface.

## 5. Trust Zone Segmentation

This case study divides the system into zones:

| Zone | Components | Trust Level and Controls |
|---|---|---|
| Z0 | Merchants, partners, and internet clients | Untrusted; authenticated at the edge |
| Z1 | API gateway and ingress | Filters requests, authenticates clients, rate-limits |
| Z2 | Payment application | Business processing; no HSM admin privileges |
| Z3 | Crypto gateway | Workload identity, tenant authorization, operation allowlists |
| Z4 | HSM client network | Private endpoints, mTLS, or provider authentication |
| Z5 | HSM device/cluster | Key objects, crypto engine, partitions, and HSM policies |
| Z6 | Admin/custody plane | PAM, operator identities, quorum, and ceremonies |
| Z7 | Audit/evidence plane | Independent collectors, immutable storage, restricted reads |

Z3 is a valuable intermediary when multiple applications share an HSM. It enforces tenant and business-context authorization before calling the HSM. However, the crypto gateway also becomes a high-privilege component; harden it, isolate workloads, test thoroughly, and monitor closely.

## 6. Overall Architecture Diagram

~~~~mermaid
flowchart TB
    C[Merchant and partner clients]
    G[API gateway]
    A[Payment application]
    X[Crypto gateway]
    HN[Private HSM network]
    subgraph HB[HSM deployment zone]
        H1[HSM node A]
        H2[HSM node B]
        P[Partitions and key objects]
        H1 --- P
        H2 --- P
    end
    subgraph AP[Administrative plane]
        PAM[Privileged access management]
        O[Independent operators and custodians]
    end
    subgraph EP[Evidence plane]
        COL[Audit collector]
        W[Immutable audit store]
        SIEM[SIEM and incident response]
    end
    C --> G --> A --> X --> HN
    HN --> H1
    HN --> H2
    PAM --> O
    O --> H1
    O --> H2
    H1 --> COL
    H2 --> COL
    X --> COL
    COL --> W --> SIEM
~~~~

Applications do not connect directly to the administrative interface. The crypto gateway uses endpoints dedicated to cryptographic operations; operators use a separate administrative path. Audits are routed to an independent evidence plane so HSM operators cannot silently erase all traces.

The HSM subgraph in the diagram depicts the cluster's deployment/management zone. Each physical HSM module maintains its own security boundary per device certification and security model; clustering or partitioning does not automatically merge nodes into one single FIPS boundary spanning every node.

## 7. Control Plane and Data Plane Boundaries

The **data plane** executes key operations: `Encrypt`, `Decrypt`, `Sign`, `Verify`, `Wrap`, and `Unwrap`. The **control plane** manages key objects, policies, partitions, roles, grants, rotation, backup, restore, and destruction.

Separating these planes reduces workload privileges:

- Payment applications call only published business APIs.
- Crypto gateways invoke only an allowlisted set of operations on specific keys.
- Key administrators manage metadata/policies per procedure.
- HSM custodians participate in backups, restores, and ceremonies.
- Security approvers authorize privileged changes.
- Auditors read evidence without permission to alter key policies.

Never grant HSM admin privileges to a runtime workload just so it can retrieve key handles. Key handles or aliases are resolved inside the service from a verified registry.

## 8. Key Hierarchy for the Payment Platform

A reference hierarchy:

~~~~mermaid
flowchart TD
    R[HSM internal master/security domain]
    K1[Tenant KEK A version 3]
    K2[Tenant KEK B version 2]
    D1[DEK for payment object A]
    D2[DEK for settlement object A]
    D3[DEK for payment object B]
    S[Payment signing private key]
    B[Backup protection key]
    R --> K1
    R --> K2
    R --> S
    R --> B
    K1 --> D1
    K1 --> D2
    K2 --> D3
~~~~

Explanation:

- The HSM internal master/security domain protects key objects via the device's internal mechanisms; it is not necessarily a key applications call directly.
- Tenant KEKs wrap/unwrap DEKs belonging to their respective tenants.
- DEKs encrypt data using authenticated encryption such as AES-256-GCM.
- The signing private key is dedicated solely to signing; never reuse it as a KEK.
- The backup protection key belongs to the recovery domain and has separate custody.

Arrows from the HSM security domain in the diagram represent protection and key-object management relationships in the deployment model. They do not assert that an internal master key directly wraps every tenant KEK, signing key, or backup key identically across all vendors. Consult the specific device's security domain and backup semantics documentation to describe actual relationships.

Do not share one KEK across all tenants if isolation requires dedicated keys. If tenant count is too high, group by tenant group or domain, while analyzing blast radius and rewrap feasibility when a tenant offboards.

## 9. Key Classification and Storage Location

| Key | Location | Plaintext Exportable? | Used By |
|---|---|---|---|
| HSM internal master key | Inside HSM | No, via normal APIs | Firmware/security domain |
| Tenant KEK | HSM key object | No | Crypto gateway via Wrap/Unwrap |
| Signing private key | HSM key object | No | Signing service via Sign |
| DEK | Short-lived processing memory or HSM object depending on model | May exist briefly in app memory under client-side envelope model | Crypto service |
| Public verification key | Registry/certificate store | Yes | Applications/verifiers |
| Backup wrapping key | Recovery HSM/security domain | Per controlled backup mechanism | Custodians/restore workflow |

Crucially, the KEK boundary and DEK boundary can differ. With client-side envelope encryption, plaintext DEKs typically appear in the crypto service's memory to encrypt data. The design must explicitly acknowledge this risk and constrain which processes can observe DEKs.

## 10. Selecting the Data Processing Model

There are two primary models:

| Model | How It Works | Pros | Costs / Risks |
|---|---|---|---|
| HSM processes payload | HSM holds DEK and executes `Encrypt`/`Decrypt` | DEK never enters application memory | Throughput, payload size, latency, and session capacity depend on device |
| Envelope encryption | App uses DEK; HSM protects KEK to wrap/unwrap | Fits large payloads and application scaling | Plaintext DEK resides briefly in crypto service memory |

This case study chooses envelope encryption for large transaction data and HSM-held signing keys for signing operations. The crypto gateway is the sole component permitted to handle plaintext DEKs. For small payloads or operations with strict non-extractable DEK mandates, the HSM can execute cryptographic operations directly if performance and the provider support it.

Never claim envelope encryption keeps DEKs entirely inside the HSM when the application receives plaintext DEKs from `Unwrap`. That is an intentional boundary crossing.

## 11. Data Flow: Data Encryption

Encryption workflow:

1. API gateway authenticates the caller and forwards a verified identity context.
2. Payment application determines tenant and object from server-side data.
3. Crypto gateway verifies caller, tenant, purpose, and `Encrypt` permission.
4. Crypto gateway generates a random DEK via CSPRNG inside a hardened process.
5. The DEK encrypts the payload using AES-256-GCM with a key-unique nonce.
6. Crypto gateway sends the DEK to the HSM to be wrapped under the resolved tenant KEK version.
7. HSM returns the wrapped DEK (EDK); the KEK never leaves the HSM.
8. System stores ciphertext, nonce, authentication tag, EDK, key ID/version, and encryption context.
9. Crypto gateway clears DEK references and performs best-effort zeroization where APIs allow.
10. Audit event logs operation, principal, tenant, key ID/version, and outcome.

Zeroization in a managed runtime like Java is best-effort only; the garbage collector, heap copies, and provider implementations can retain copies. Never claim all physical copies were wiped solely because `Arrays.fill` was called on a byte array.

~~~~mermaid
sequenceDiagram
    participant App as Payment application
    participant CG as Crypto gateway
    participant H as HSM
    participant DB as Encrypted storage
    App->>CG: Encrypt(tenant, object, plaintext)
    CG->>CG: Authorize tenant and purpose
    CG->>CG: Generate random DEK
    CG->>CG: AES-GCM encrypt with AAD
    CG->>H: Wrap DEK with tenant KEK
    H-->>CG: Wrapped DEK
    CG->>DB: Store ciphertext, nonce, tag, EDK and key reference
    CG-->>App: Object reference
    CG->>CG: Best-effort clear DEK buffer
~~~~

## 12. Data Flow: Data Decryption

Decryption workflow:

1. Application requests to read an object and supplies business authorization context.
2. Crypto gateway resolves tenant/object identity from the registry and verified storage metadata.
3. Gateway verifies the caller is authorized to read the object and use the corresponding key purpose.
4. Gateway resolves the exact KEK ID/version; never use an unverified alias.
5. Gateway sends the EDK to the HSM for `Unwrap`.
6. Under the client-side envelope model, the plaintext DEK is returned into crypto gateway memory.
7. Gateway checks encryption context and uses AES-GCM to verify the tag before returning plaintext.
8. On authentication tag mismatch, tenant mismatch, or AAD mismatch, reject and return no plaintext.
9. Audits log `Decrypt`/`Unwrap`, actor, resource, outcome, and request reference.
10. Gateway performs best-effort DEK buffer clearing and closes the session.

The HSM protects KEKs from direct export, yet cannot prevent a compromised crypto gateway from misusing a plaintext DEK it received. Thus, that process requires isolation, memory protection, least privilege, patching, runtime monitoring, and egress restrictions.

## 13. Encryption Context and Tenant Binding

Every encrypted object needs sufficient metadata to decrypt in the right context:

- Tenant ID.
- Object ID or record ID.
- Purpose.
- Algorithm and format version.
- KEK ID/version.
- DEK wrapping mechanism.
- AEAD nonce and authentication tag.
- Ciphertext reference.

AES-GCM AAD should bind attributes like tenant ID, object ID, purpose, and schema version using canonical encoding. AAD is not secret, but it must be authenticated. Never take a caller-supplied tenant ID header at face value; the gateway must resolve the tenant from the authorization context.

If tenant A's ciphertext is copied to tenant B, an AAD mismatch must cause authentication to fail. Tests must verify object swapping, tenant swapping, purpose swapping, and altering key version metadata.

## 14. Network Boundary

HSM client endpoints must be reachable only from the crypto gateway or approved workloads.

Network controls:

- Place HSMs on a dedicated private subnet or network segment.
- Never expose HSM management interfaces to the internet.
- Use firewall/security-group allowlists scoped to source workloads and required ports.
- Separate cryptographic traffic from administrative traffic.
- Use TLS/mTLS where endpoints and vendor protocols support it; verify certificates and hostnames.
- Never disable certificate validation to work around connection errors.
- Restrict egress from the crypto gateway.
- Collect flow logs and alert on connections from unknown sources.
- Use private connectivity or dedicated links when required by the deployment model.
- Maintain a certificate rotation process for the HSM client channel.

Network segmentation does not replace HSM authentication and authorization. A host residing in an allowed subnet must still authenticate by identity and be permitted only the specific operations it needs.

## 15. Workload Identity and Authorization

Each crypto gateway instance needs its own identity or a traceable workload identity. Avoid sharing a single PIN, password, or API credential across the entire application fleet.

Authorization must evaluate:

- Verified workload identity.
- Authorized tenant.
- Key ID/version and purpose.
- Allowed operation: `Wrap`, `Unwrap`, `Sign`, etc.
- Environment and security domain.
- Request rates and batch limits.
- Incident state or key lifecycle state.
- Approval references for control-plane operations.

Never let callers pass an arbitrary key alias for the gateway to execute against. The gateway must map business purpose and tenant to an immutable key ID/version from an authoritative registry.

## 16. HSM Partitions and Tenant Isolation

Partitions are resource/permission isolation constructs inside an HSM, though semantics vary across vendors and models.

A strategy:

- Separate partitions for production and non-production.
- Separate partitions for signing/CA or unusually high-blast-radius keys if needed.
- Dedicated tenant KEKs inside the production partition per policy.
- Separate operator, crypto user, and auditor roles.
- Scope sessions and operations per partition.
- Key objects carry inventory labels/attributes; labels do not replace authorization.
- Never share operator credentials across environments.

Creating one partition per tenant is not always necessary. The choice depends on device limits, administration, isolation requirements, quotas, and recoverability. When sharing a partition, prove tenant authorization is enforced at the gateway and key policies, and maintain cross-tenant denial tests.

## 17. Key Generation, Import, and Non-Exportability

Sensitive keys should be generated inside the HSM whenever supported by the provider. Key objects require attributes suited to their purpose:

- Sensitive.
- Non-extractable.
- Permitted only for required operations.
- Disallowed from deriving or wrapping unless needed.
- Constrained by key usage and algorithm.
- Tracked in the registry with owner, purpose, tenant, and version.
- Assigned lifecycle state and cryptoperiod.

If key material must be imported, use an approved custody workflow verifying origin, integrity, key check values, or vendor-equivalent mechanisms. Never transmit keys over email, tickets, clipboards, or shell history.

Non-extractable is a property of the HSM/provider and key object; verify its semantics rather than inferring it merely because an application receives a `PrivateKey` object. Tests must confirm export paths are rejected by policy and inspect key attributes from the HSM management interface.

## 18. Operator and Administrative Boundary

The administrative plane must be isolated from runtime cryptographic traffic.

Controls:

- Operators use individual identities, MFA, and PAM.
- Separate Security Officer, Crypto Officer, Crypto User, and Auditor per vendor roles.
- Enforce dual control/quorum for security domain initialization, backup, restore, and critical operations.
- Never share smart cards, PINs, or tokens.
- Log ceremony participants, devices, firmware, operations, and timestamps.
- Time-bound admin sessions, logged and reviewed.
- Break-glass access is scoped and TTL-limited.
- Operators hold no permission to read plaintext business data via applications.
- Auditors read logs without permission to alter key objects or policies.

Application-level approval workflows do not replace quorum enforcement inside the HSM. For operations where the HSM requires multiple custodians, enforce that control on the device itself.

## 19. HSM Backup and Disaster Recovery

HA and backup serve different goals. An HSM cluster can survive a node failure, yet cannot recover from losing an entire security domain, site, or custodian credentials.

Recovery design:

- Place HSM nodes in separate failure domains per vendor-supported topology.
- Verify key replication semantics: synchronous, asynchronous, or manual.
- Create secure HSM backups using vendor-supported mechanisms.
- Protect backups with an appropriate security domain/backup key.
- Store backups in separate locations and accounts.
- Enforce quorum/split knowledge for recovery material.
- Maintain manifests, versions, device compatibility, and custody records.
- Test restores on compatible recovery devices or environments.
- Conduct periodic recovery drills and measure recovery times.
- Verify backups of key policies, partition mappings, and the metadata registry.

Never copy raw HSM storage files as a backup unless vendor-supported. Never assume HSM replication equals an independent backup or can restore onto a different model.

## 20. Rotation and Lifecycle

Key versions must be explicitly managed. When creating a new KEK:

1. Generate the new version inside the HSM.
2. Verify key attributes, policy, and owner.
3. Update the registry with the immutable key ID/version.
4. Direct new writes to the new KEK.
5. Continue unwrapping older data with the prior KEK version during migration.
6. Batch-rewrap EDKs with checkpoints and idempotency.
7. Check backups, archives, replicas, and DR.
8. Transition the old key out of use for new writes.
9. Schedule deletion only after passing dependency, retention, and approval gates.

Signing key rotation has its own flow: publish the new public key/certificate, update trust and verifiers, retain the old public key for historical verification per policy, then dispose of the old private key per retention and evidence requirements.

Never disable an old KEK immediately after creating a new KEK if EDKs or backups still require unwrapping under the old key.

## 21. Auditing and Evidence

Auditing must span at least two layers:

- HSM/provider audits capture operations and administrative events observed by the device/provider.
- Crypto gateway audits capture business context such as tenant, object reference, request ID, and authorization decisions.

Fields to correlate:

- Actor/workload identity.
- Request ID, trace ID, and correlation ID.
- Provider operation ID.
- HSM cluster, partition, and key ID/version.
- Operation and outcome.
- Tenant/purpose.
- Policy version and approval reference.
- Source endpoint and timestamp.
- Key lifecycle state.

Never log key bytes, PINs, tokens, plaintext, or full DEKs. Audit collectors and evidence stores should be independent of HSM administrators; use append-only or immutable storage where appropriate. Verify clock synchronization and record both event time and ingest time.

## 22. Monitoring and Operational Signals

Signals to monitor:

- HSM node availability, health, and tamper alarms.
- Session exhaustion, login failures, and operation latency.
- `Wrap`/`Unwrap`/`Sign`/`Decrypt` volume by principal, key, and tenant.
- Spikes in authorization denials.
- Key policy, partition, or role modifications.
- Unscheduled operator logins and ceremonies.
- Backup age, backup failures, and restore drill outcomes.
- Rotation backlogs and lingering usage of old key versions.
- Network connections from non-allowlisted sources.
- Audit ingestion lag, gaps, and integrity failures.
- HSM failovers and error rates by mechanism.

Alerts must differentiate hardware faults, client errors, policy denials, capacity saturation, and suspected compromise. Never fail over automatically to software keys on HSM failure.

## 23. Performance and Capacity Planning

HSMs have limits on sessions, operation rates, key object counts, and supported algorithms. Capacity tests must use realistic workloads:

- Separate `Wrap`/`Unwrap`, `Sign`/`Verify`, and bulk `Encrypt`/`Decrypt`.
- Measure p50/p95/p99 latency.
- Measure throughput under rising concurrency.
- Test session pools and reconnection.
- Test batch sizes and backpressure.
- Measure failover when a node goes offline.
- Verify per-tenant rate limits.
- Test queue saturation and timeouts.
- Measure audit logging overhead.
- Reserve headroom for rotation, recovery, and incident response.

Never optimize by caching plaintext KEKs or private keys. Metadata, certificates/public keys, and verified mappings can be cached. If caching DEKs, enforce TTLs, memory isolation, scoping, invalidation, and explicit risk acceptance.

## 24. Java 17: Accessing a Signing Key via SunPKCS11

The following example illustrates how Java JCA accesses a private key on a PKCS#11 token. The private key is obtained as a provider-backed key object; the application does not read raw private key bytes.

~~~~java
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import java.util.Arrays;

public final class HsmSigningExample {
    public interface CredentialProvider {
        char[] readHsmPin();
    }

    private HsmSigningExample() {
    }

    public static byte[] sign(
            String pkcs11ConfigPath,
            String keyAlias,
            byte[] payload,
            CredentialProvider credentialProvider
    ) throws Exception {
        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException("SunPKCS11 provider is unavailable");
        }

        Provider hsmProvider = base.configure(pkcs11ConfigPath);
        if (Security.getProvider(hsmProvider.getName()) == null) {
            Security.addProvider(hsmProvider);
        }

        char[] pin = credentialProvider.readHsmPin();
        try {
            KeyStore token = KeyStore.getInstance("PKCS11", hsmProvider);
            token.load(null, pin);

            Key key = token.getKey(keyAlias, null);
            if (!(key instanceof PrivateKey privateKey)) {
                throw new IllegalStateException("HSM signing key was not found");
            }

            Signature signature = Signature.getInstance(
                    "SHA256withRSA",
                    hsmProvider
            );
            signature.initSign(privateKey);
            signature.update(payload);
            return signature.sign();
        } finally {
            Arrays.fill(pin, '\0');
        }
    }
}
~~~~

Conditions when applying:

- The PKCS#11 config path is administrator-managed and never taken from requests.
- Vendor library, firmware, and JCA provider versions must be compatible.
- Key aliases are resolved from a trusted registry.
- PINs come from an appropriate credential provider/PAM, never hardcoded in source or images.
- Key objects must be created with proper attributes, including non-extractable per provider.
- `SHA256withRSA` is illustrative; choose mechanisms matching the key type and cryptographic policy.
- The HSM/provider must actually execute the operation; never fall back silently to a software provider.
- Verify provider behavior, session lifecycles, login/logout, and error semantics in an HSM test environment.

Clearing the PIN array is best-effort in Java. Credential providers, native libraries, or the JVM may hold internal copies; minimize credential lifetimes and access at those layers too.

## 25. Crypto Gateway API and Policy Gate

Never let business applications call PKCS#11 directly. The gateway should expose operation-constrained business-level APIs.

Example contract:

~~~~text
WrapDataKey(
  tenantId,
  purpose,
  keyVersion,
  plaintextDataKey,
  requestId
) -> wrappedDataKey

UnwrapDataKey(
  authenticatedWorkload,
  tenantId,
  purpose,
  keyVersion,
  wrappedDataKey,
  objectContext,
  requestId
) -> plaintextDataKey

Sign(
  authenticatedWorkload,
  signingKeyId,
  signingKeyVersion,
  messageDigest,
  requestId
) -> signature
~~~~

The gateway must:

- Verify workload identity from an authenticated channel.
- Resolve tenant and object from server-side authorization context.
- Allowlist operations per service.
- Verify key state, purpose, version, and algorithm.
- Enforce quotas, rate limits, and request size limits.
- Audit decisions before/after operations per policy.
- Never return internal key handles or HSM admin metadata to callers.
- Block callers from tampering with key IDs/versions arbitrarily.
- Provide idempotency and reconciliation for asynchronous operations.

The `Unwrap` API is highly sensitive. Do not check merely whether the caller can reach the HSM; verify the caller is authorized to read the specific object belonging to that tenant.

## 26. Failure Modes and Failover

| Failure | Desired Behavior |
|---|---|
| HSM node down | Shift to healthy nodes per tested cluster policy |
| Entire HSM unavailable | Reject or queue safely; never substitute software keys |
| Client session expired | Re-authenticate and retry per idempotency policy |
| Provider timeout | Reconcile operation ID before retrying |
| Key version missing | Fail closed; alert inventory mismatch |
| Unwrap denied | Never automatically try another KEK |
| Audit sink unavailable | Durable buffer or halt sensitive operations per policy |
| HSM tamper alarm | Isolate per vendor runbook and incident response |
| Backup restore mismatch | Halt recovery, preserve evidence, and investigate |
| Clock skew | Attach timestamp quality flag without dropping events |

Falling back to software keys alters the trust boundary and security properties. If the business requires a degraded mode, design a separate standby key domain, approvals, auditing, data compatibility, and explicit failover decisions upfront.

## 27. Case: Compromised Application Without Key Extraction

Suppose an attacker compromises a payment service container. HSM private signing keys remain non-extractable and KEKs cannot be exported. However, the container holds a valid workload identity, and the crypto gateway authorizes `Sign` or `Unwrap`.

Containment measures:

1. Revoke the workload identity/session.
2. Block network sources and isolate the workload.
3. Suspend anomalous operations by principal/key/tenant.
4. Preserve HSM, gateway, IAM, and deployment audits.
5. Identify successful `Sign`/`Unwrap`/`Decrypt` operations within the time window.
6. Identify data or messages potentially accessed or forged.
7. Inspect policies/grants and credential issuance.
8. Issue fresh identities after eliminating the root cause.
9. Rotate/rekey if keys or trust domains were impacted.
10. Verify the old principal is rejected and holds no active sessions.

Lesson: HSMs reduce key extraction risk, but do not automatically prevent API misuse. Authorization must bind to tenant, object, purpose, and business request.

## 28. Case: HSM Site Outage and Recovery

A site loses connectivity to all HSM nodes. The system shifts traffic to the surviving failure domain if cluster topology and provider support permit. If the security domain is lost, the recovery team restores from backups following a defined ceremony.

Steps:

- Scope the outage and key object states.
- Never create a new key with the same alias to replace an old key.
- Verify backup manifest, key versions, device compatibility, and custody.
- Assemble custodian quorum and approvals.
- Restore into the appropriate partition/security domain.
- Verify key attributes, key ID mappings, and run test operations.
- Reconcile audits and inventory.
- Reopen traffic via canary.
- Verify decryption of historical data and verification of prior signatures.

Recovery tests must prove both key material and metadata/policy/registry mappings are restored. Having keys without mappings to ciphertext versions can still render data unreadable.

## 29. Test Strategy for the HSM Boundary

Tests must cover both boundary enforcement and failure behavior.

| Test | Expected Result |
|---|---|
| App without HSM network route | Connection refused |
| Invalid workload identity | Rejected by gateway/HSM |
| Cross-tenant unwrap | Denied; no DEK returned |
| Wrong object AAD | AEAD authentication fails |
| Key alias substitution | Resolves immutable ID/version or rejects |
| Export non-extractable KEK | Rejected by HSM |
| Runtime calls admin API | Rejected by IAM/network/HSM role |
| Single operator runs quorum-gated ceremony | Rejected by HSM/workflow |
| HSM node failover | Operations continue per HA policy |
| Entire HSM unavailable | No silent fallback |
| Old KEK post-rotation | Permitted only under historical unwrap policy |
| Key policy tampering | Alerts and approval gates trigger |
| Audit sink outage | Buffering/failure behavior matches policy |
| HSM backup restore | Keys and metadata verified |
| HSM tamper alarm | Incident/runbook triggered |
| High concurrency | Within capacity and zero audit loss |
| Session expiry | Safe re-authentication |
| Duplicate requests | Proper idempotency/reconciliation |
| Signing key isolation | Only signing service can invoke `Sign` |
| Software provider fallback | Test detects and fails if prohibited by policy |

Beyond functional testing, penetration-test network boundaries, workload identities, the operator plane, gateway authorization, and CI/CD paths. Real HSM tests must use test partitions/accounts, test keys, and synthetic data.

## 30. Architecture Decisions and Trade-Offs

| Decision | Rationale | Trade-off |
|---|---|---|
| Keep KEKs in HSM | Reduces key-wrapping export risk | Depends on HSM availability/capacity |
| Envelope encryption for large payloads | Decouples bulk crypto from HSM throughput | DEKs appear in gateway memory |
| Central crypto gateway | Consistent authorization/auditing | Gateway is a high-value component |
| Partition by environment/domain | Reduces blast radius | Increases operations and quotas |
| Dedicated tenant KEKs | Tenant isolation and crypto-erasure granularity | More key objects and rotation effort |
| Separate admin plane | Prevents runtime credentials from managing HSM | Requires operating separate PAM/custody |
| Immutable audit store | Resists evidence alteration/deletion | Storage and retrieval costs |
| No silent software fallback | Preserves trust boundary | Availability depends on HSM/DR |

Every decision should be captured in an architecture decision record noting threat model, owner, assumptions, failure modes, and review criteria.

## 31. Implementation Roadmap

A rollout can be staged as follows:

1. Inventory existing keys, workloads, tenants, and operations.
2. Finalize threat model, trust zones, and key hierarchy.
3. Establish HSM security domains, partitions, and operator custody.
4. Set up private networking, workload identities, and audit sinks.
5. Build the crypto gateway with API allowlists and policy enforcement.
6. Provision test keys; verify non-exportability and auditing.
7. Onboard a canary service; test encrypt/decrypt/sign.
8. Test cross-tenant denials, HSM outages, and audit failures.
9. Migrate data/keys in checkpointed batches.
10. Expand workloads via canary while monitoring capacity.
11. Rehearse rotation, backup restores, and incident response.
12. Review operator, workload, and evidence access post-rollout.

Never migrate all workloads before verifying the recovery path. A system that succeeds on happy-path encrypt/decrypt yet cannot restore keys or trace key versions is not ready for production.

## 32. HSM Boundary Design Checklist

### Boundary and Network

- [ ] HSM hardware/security boundary documented per provider manuals.
- [ ] Applications and PKCS#11 clients classified as external to the HSM.
- [ ] Crypto data plane and administrative plane separated.
- [ ] HSM exposed only via private endpoints/routes from authorized workloads.
- [ ] TLS/mTLS and certificate validation enabled where supported.
- [ ] Egress and source allowlists enforced.

### Keys and Workloads

- [ ] KEKs/signing private keys generated/imported per custody policy.
- [ ] Non-extractability and key usage attributes verified.
- [ ] Tenant/purpose/key version bound server-side.
- [ ] Distinct workload identities; no shared credentials.
- [ ] Crypto gateway enforces operation allowlists and rate limits.
- [ ] DEK memory exposure documented and minimized.
- [ ] No out-of-policy software fallbacks.

### Operations and Evidence

- [ ] Operators, approvers, custodians, and auditors separated.
- [ ] Quorum/dual control enforced at the appropriate layer.
- [ ] HA and backups designed separately.
- [ ] Restore drills tested keys and metadata mappings.
- [ ] Rotation preserves readability of historical data.
- [ ] Audits record actor, key ID/version, operation, and outcome.
- [ ] Audit store independent of HSM administrators.
- [ ] Capacity, policy changes, and anomalies monitored.
- [ ] Incident playbooks exist for app compromise and HSM outages.
- [ ] Negative tests cover cross-tenant, export, direct admin, and fallback paths.

## 33. Self-Check Questions

**1. What is an HSM boundary?**

The hardware, firmware, key objects, and operations protected under the HSM's security model, together with the surrounding control layers.

**2. Is a PKCS#11 client inside the HSM hardware boundary?**

No. Client libraries and host applications reside outside and send requests across the HSM interface.

**3. Does an HSM prevent a compromised application from calling Decrypt?**

Not automatically. The HSM keeps keys non-extractable yet still executes operations authorized by identity and policy.

**4. Why is a crypto gateway needed?**

To centralize workload identity, tenant authorization, operation allowlists, key resolution, rate limiting, and auditing before calling the HSM.

**5. How do a KEK and a DEK differ?**

A KEK wraps/unwraps DEKs; a DEK encrypts actual data.

**6. Does envelope encryption keep DEKs completely inside the HSM?**

Not necessarily. In the client-side model, plaintext DEKs enter crypto service memory.

**7. How does AAD aid tenant isolation?**

AAD binds ciphertext to tenant/object/purpose; altering context causes AEAD authentication to fail when encoded and validated properly.

**8. Should one KEK be shared across all tenants?**

Only if threat model and isolation requirements permit; dedicated keys reduce blast radius at higher management cost.

**9. Does non-extractable mean an application cannot abuse a key?**

No. Applications can still invoke operations permitted by policy.

**10. How does the control plane differ from the data plane?**

The control plane administers keys/policies/lifecycles; the data plane executes cryptographic operations.

**11. Why separate the admin network from the crypto network?**

So runtime workloads cannot reach administrative interfaces and privilege escalation risk is reduced.

**12. Can dual control live solely in a web workflow?**

Not when the HSM requires hardware quorum; the device must enforce ceremonies per its security model.

**13. Does an HSM cluster replace backups?**

No. HA handles node failures; backup/recovery handles loss of security domain, site, or custody.

**14. Should a system fall back to software keys during an HSM outage?**

Never silently. Fallback alters the trust boundary and must be designed, approved, and audited in advance.

**15. When rotating a KEK, can the old key be destroyed immediately?**

No, if EDKs, backups, archives, or data still need unwrapping under the old key.

**16. Why retain immutable key IDs/versions?**

To avoid alias repointing and ensure ciphertexts are decrypted with the exact key version.

**17. Does a Java PrivateKey object mean the raw private key was loaded into the heap?**

Not necessarily; with a PKCS#11 provider, the object may be a handle to a token key. Verify provider behavior.

**18. Why do audits need both HSM events and gateway events?**

HSM events record provider-level operations; gateway events add tenant, business purpose, and authorization context.

**19. When an app is compromised while HSM keys are non-extractable, what risk remains?**

Attackers can abuse the compromised workload's `Sign`/`Decrypt`/`Unwrap` privileges.

**20. When is an HSM boundary design considered complete?**

When hardware, network, identity, key policies, tenant isolation, admin custody, HA/DR, auditing, monitoring, and negative tests are all verified.

## 34. References

- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management.
- NIST SP 800-53 Rev. 5 — Security and Privacy Controls: access control, separation of duties, audit, and system integrity.
- FIPS 140-3 — Security Requirements for Cryptographic Modules.
- PKCS #11 Cryptographic Token Interface Base Specification.
- Java Cryptography Architecture (JCA) Reference Guide and SunPKCS11 Provider Documentation.
- NIST SP 800-207 — Zero Trust Architecture.
- Vendor documentation for the deployed HSM's security boundary, partitions, key attributes, backup/restore, HA, and operator roles.
- Internal policies covering key inventory, workload identity, change approval, incident response, and disaster recovery.
