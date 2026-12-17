# Zero-Downtime Rotation — Case Study on Safe Secret Cycling

## 1. Context, Objectives, and Problem Statement

A multi-tenant SaaS payments platform operates always-on APIs using database passwords, payment provider API keys, token signing keys, TLS certificates, and webhook verification secrets. Security policy requires rotating credentials periodically or immediately upon suspected exposure. If operators swap every value in the secret manager and restart all services at once, instances still holding old credentials fail authentication; in-flight connections drop; already-issued tokens fail verification; and partner webhooks get rejected.

**Zero-downtime secret rotation** is transitioning from an old secret/credential/key to a new version such that defined service journeys continue meeting **availability targets** and **security invariants** throughout the process. “Zero downtime” does not mean every request always has zero latency, nor that safe rotation is achievable under all conditions. Goals must be tied to concrete **SLOs, error budgets, dual-version acceptance windows, and revocation bounds**.

This lesson belongs to the **Case study secrets** chapter in the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. The module applies **least privilege, secure defaults, defense in depth, fail-secure error handling**, trust boundary definition, attack surface reduction, and pre-deployment architectural review.

After completing this lesson, learners will be able to:

- Distinguish **secrets, credentials, key material, certificates, and public verification keys**, and how rotation affects each.
- Design a **prepare → distribute → verify → switch → drain → revoke → cleanup** workflow with explicit transition gates.
- Apply **overlapping validity** or **dual credentials** properly so services do not lose connectivity en masse, while avoiding keeping old credentials indefinitely.
- Distinguish planned rotation from **emergency revocation** upon suspected exposure, knowing when abuse prevention outweighs uptime.
- Handle lifecycles for **DB connection pools, JWT/JWKS, TLS certificates, webhook HMAC keys, KMS encryption keys**, and active workers.
- Design telemetry, canaries, rollbacks, fault injection, and tests proving **no fail-open, no secret leaks, no data loss, and no cross-tenant access**.

> **Guiding principle:** Disruption can be minimized by letting the system **temporarily accept both old and new versions** in the right places for a controlled window, while **issuing or using only the new version for new operations**. Compatibility mechanisms must never turn into “every secret stays valid forever.”

## 2. Precisely Defining “Zero-Downtime Rotation”

Rotation serves two distinct, sometimes competing goals:

1. **Availability:** Valid requests continue completing within published error/latency budgets.
2. **Security:** Old credentials cease working after revocation, new credentials go only to authorized workloads/tenants, and the transition neither leaks keys nor expands privileges.

For a financial API, also protect **integrity**: no lost acknowledgements, no duplicate charges/refunds, and no corrupted payment state caused by retries during credential transitions. For tokens, protect **authentication/authorization correctness**: forged tokens must never validate simply because verifiers try arbitrary keys.

### 2.1. Glossary

| Term | Meaning | Distinctions to note |
| --- | --- | --- |
| **Secret** | Confidential material such as API tokens, passwords, signing private keys, or HMAC keys | Public keys/certificates are not necessarily secret |
| **Credential** | Proof of identity/authority used to authenticate to a service | A credential may combine ID + secret + scope + expiry |
| **Version** | Specific immutable identifier of key material or credential | `latest` is a pointer, not an immutable ID |
| **Active / primary** | Version used for new requests, new signatures, or new connections | Verification acceptance may cover a broader set of versions |
| **Accepted / secondary** | Old version still permitted during transition | Does not authorize issuing new tokens with the old key |
| **Revoked / disabled** | Version no longer accepted at enforcement points | Deleting material from storage may not revoke copies |
| **Drain** | Completing or proactively replacing connections/tasks still relying on old versions | Request timeouts differ from token TTLs |
| **Grace window** | Bounded overlap acceptance period | Must account for sessions, retries, clock skew, queue delays |
| **Rollback** | Returning to a verified safe config or usage path | Never re-grant authority to a secret known to be compromised |

**Zero downtime is a measured outcome**, not the name of a button in a secret manager. If 2% of logins fail during rotation, DB requests hit 401/403 because new credentials were not delivered, or webhooks drop, the system failed its objective even if every pod reads `Running`.

### 2.2. Two Common Rotation Directions

**Rotating credentials verified by a target service:** Databases or payment providers maintain valid credential lists; we create a new credential, roll it out to clients, then revoke the old credential.

**Rotating keys where others verify signed data:** The authentication server signs JWTs with a private key; verifiers must learn the new public key **before** newly signed tokens appear. Distribution delays and existing token lifetimes differ from swapping a DB password.

Hence **there is no universal “change secret and restart” recipe for all secret types**.

## 3. Trust Boundaries in Secret-Using Systems

Case study diagram:

```mermaid
flowchart LR
  U["Client / partner"] --> GW["Gateway / TLS"]
  GW --> API["Payment API replicas"]
  API --> DB[("Payment DB / pool")]
  API --> OUT["Outbox / queue"]
  OUT --> W["Payment workers"]
  W --> PAY["Payment provider API"]
  PAY --> WH["Signed webhook ingress"]
  WH --> DB
  ID["Identity issuer / JWKS"] --> GW
  ID --> API
  SM["Secret manager / KMS"] --> API
  SM --> W
  SM --> WH
  OP["Approved rotation controller"] --> SM
  OP -.-> ID
```

Trust boundaries:

- **Rotation controller → secret manager:** Who can create, relabel, and revoke versions? Are duties separated and audited?
- **Secret manager → workload:** Which workload identity receives secrets, are they environment/tenant-scoped, and are they protected in transit and at rest?
- **Application → DB/provider:** Which credentials does the target accept and during which phase? Does it work while old/new coexist?
- **Issuer → JWT verifier:** How are public keys published, cached, selected by `kid`, and revoked? Can tokens trick it via key/algorithm fields?
- **Provider → webhook:** How are HMACs/signatures verified per contract, how are event retries/replays handled, and how long is the old key accepted?
- **Service → logs/metrics/traces:** Could raw tokens, connection strings, private keys, or signed URLs leak into telemetry?

**A commonly overlooked boundary:** A secret manager updates instantly, yet processes still hold **cached copies**, live connection pools, or startup-loaded credentials. “New value saved” does not mean “everywhere switched.”

## 4. Pre-Rotation Discovery: Inventory and Dependency Graph

Do not start with “rotate all secrets on a schedule” before understanding who uses them. Build an inventory accurate enough to rotate **without disruption or privilege expansion**.

### 4.1. Dependency Map

| Secret/credential | Consuming principal | Verifying party | Loading mechanism | Risk when changed |
| --- | --- | --- | --- | --- |
| DB password | Payment API, worker | Database | Startup env, connection pool | New connections fail; old pools linger |
| Provider API key | Worker | Payment provider | SDK config, secret cache | 401s if old key is revoked prematurely |
| JWT signing private key | Identity issuer | Gateway, API via public JWKS | Signer + verifier cache | New tokens fail verification; old tokens rejected early |
| TLS private key/certificate | Gateway, service mesh | Clients and peers | TLS listener / sidecar | Handshake failures on expiry or bad listener reload |
| Webhook HMAC secret | Webhook verifier | Provider signing events | Env/secret manager | Callbacks rejected when provider switches secrets |
| KMS key / wrapping key | Encryption service | KMS and decrypt clients | Key ID + KMS API | Old ciphertext unreadable if old key disabled early |
| Service-to-service token | Internal client | Downstream IAM | OIDC/workload token cache | Wrong audience/scope, slow renewal |
| Backup recovery material | Disaster recovery | Backup/KMS | Secure vault + runbook | Data unrecoverable if decryption key lost |

**Data to collect per item:**

1. Business and technical **owners**; authorized applications, environments, tenants, and resources.
2. **Issuer** and authenticating backend; whether multiple concurrent credentials are supported.
3. **Blast radius:** which flows halt if invalid, SLO/RTO targets, and tolerable error budgets.
4. **Storage/delivery:** secret manager, workload identity, config injection, caches, sidecars, or SDKs.
5. **TTLs and lifecycles:** certificate expiry, JWT lifetime, webhook retry windows, queue retention, connection max age.
6. **Revocation behavior:** immediate or cache/lease-delayed? Is forced refresh supported?
7. **Circular dependencies:** Does fetching the new secret depend on a system relying on the very secret being rotated?
8. **Rollback and recovery:** tested in staging; does fallback preserve least privilege?

### 4.2. “Shared Secrets” Magnify Blast Radius

If every tenant or service uses one production API key, a single leak or botched rotation impacts the entire system. Check whether credentials can be separated by workload, environment, or tenant/partner within provider capabilities.

A stronger secret manager does not automatically cure **overly broad effective permissions**. If one credential can read all secrets or charge all accounts, rotation changes a string without shrinking blast radius. Combine rotation with **least privilege, partitioning, and removing excess rights**.

## 5. Controlled Rotation State Model

The model below applies to credentials supporting **two concurrent versions**. For key types or providers without overlap support, select an appropriate variant (blue/green principals, token exchange, endpoint migration, or an evaluated maintenance window).

```mermaid
stateDiagram-v2
  [*] --> INVENTORY
  INVENTORY --> PREPARED: Create new version, unused
  PREPARED --> DISTRIBUTED: Deliver to right workloads
  DISTRIBUTED --> VERIFIED: Probe with real scope, no secret leak
  VERIFIED --> SWITCHED: New requests use only new
  SWITCHED --> DRAINING: Drain old connections/jobs
  DRAINING --> REVOKED: Zero old dependencies + window elapsed
  REVOKED --> CLEANED: Remove old from caches/configs/backups per policy
  CLEANED --> [*]
  PREPARED --> ABORTED: Preflight failed
  DISTRIBUTED --> ABORTED: Insufficient replicas ready
  VERIFIED --> ABORTED: Probe failed
  SWITCHED --> DRAINING: Resume monitoring as needed
  ABORTED --> [*]
```

**Never automatically allow “rollback after REVOKED by re-enabling old”.** If old was suspected exposed or already marked for revocation, restoring old is no longer an allowed fallback. Rolling back prior to revocation to “use old for new requests” is permissible only while old remains valid and policy-compliant; post-revocation normally requires **rolling forward** with another new credential.

### 5.1. Gate Conditions at Each Transition

| Phase | Mandatory condition to advance | Evidence |
| --- | --- | --- |
| **Prepare** | New credential created with right scope, not logged; old remains valid | Secret version ID, effective permissions, issuance audit |
| **Distribute** | Required workloads can load new via valid identity | Per-instance distribution state, versioned config |
| **Verify** | New authenticates successfully with minimal operation in target environment | Probes from representative replicas, canary results |
| **Switch** | New becomes primary; no instance initiates new requests with old outside controlled exceptions | Secret-free credential generation/version metrics |
| **Drain** | Connections/queues/retries relying on old have completed or follow approved handling | Active connections, token TTLs, webhook retry ages |
| **Revoke** | Old no longer needed for valid operations; timing matches planned or emergency workflow | Revocation ack, negative auth test using old |
| **Cleanup** | Old removed from configs, caches, images, files, permissions; audits retained per policy | Residual inventory and cleanup evidence |

### 5.2. Invariants Never to Violate

- Only **approved versions** may initiate privileged requests.
- Verifiers never fall back to “trusting any value” when a new key is missing.
- All refreshes authenticate the source; never fetch secrets from caller-specified URLs or headers.
- Rotation never widens scopes or drops tenant isolation.
- Never put raw secrets in logs, traces, metric labels, or support tickets/chat.
- Retries after auth errors never cause duplicate side effects or alter idempotency keys.
- Old must be **verifiably revoked**, not merely untagged from `current`.

## 6. Planned Rotation vs. Emergency Rotation

For **planned rotation**, you can create a bounded overlap window to avoid disruption. For **suspected/confirmed compromise**, stopping use of the exposed key takes priority—accepting immediate revocation, workload isolation, reduced functionality, or safe-mode operation.

| Scenario | Priority | Strategy |
| --- | --- | --- |
| Scheduled rotation, no compromise signs | SLO + security together | Distribute new, canary, switch, drain, revoke old |
| Credential nearing expiry | Avoid simultaneous expiration | Rotate ahead of expiry with margin for cache/TTL/rollback |
| Credential leaked, scope unclear | Stop abuse and determine scope | Immediately narrow rights, monitor, issue new, revoke old per risk |
| Private signing key leaked | Prevent forged signed tokens | Revoke/deny old key appropriately; invalidate old tokens if needed rather than keeping overlap for uptime |
| DB password leaked and abused | Cut off unauthorized access | Revoke/disable old and kill sessions where supported; investigate and reconcile |
| KMS/encryption key suspected leaked | Protect old and new data | Assess exposure, key lifecycle, rewrap/re-encrypt, recovery; never delete keys before ensuring decryption paths |

**Zero downtime cannot be guaranteed absolutely once a key is compromised.** In some incidents, forcing re-authentication or pausing a feature is the safe choice. Present this trade-off transparently in design reviews rather than hiding behind “fallback allow all.”

## 7. Core Case Study: Rotating a Payment Provider API Key

Suppose Payment Worker calls a payment provider with an API key. The provider supports **two simultaneously active API keys on one merchant account**, plus a non-financial test endpoint. These are **case study assumptions** that must be verified against real provider docs before implementation.

### 7.1. Initial Architecture and Risks

Payment Service runs 12 replicas, each initializing an SDK with the API key from startup environment variables. Disabling the old key immediately causes:

1. Unrestarted replicas continue sending old and receive `401`.
2. Automated retries can trigger a request storm, exhausting thread pools or backing up queues.
3. A request timing out after a charge commits might be retried with a fresh idempotency key, causing duplicate charges.
4. Long-running queued workers may keep using old.
5. New canaries might read the new secret yet lack proper merchant/scope rights, failing only for certain tenants.

**The solution is not** stuffing two secrets in a file and blindly trying old whenever new fails. Automatic fallback to old prolongs usage of a key slated for revocation, masks misconfigurations, and expands exposure.

### 7.2. Proposed Design

```mermaid
flowchart LR
  RC["Rotation controller (restricted)"] -->|Create new with minimal scope| PP["Provider credential management"]
  RC -->|Store version + policy| SM["Secret manager"]
  SM -->|Identity-scoped read| A["Worker group A"]
  SM -->|Identity-scoped read| B["Worker group B"]
  A -->|New key after switch| API["Provider API"]
  B -->|New key after switch| API
  A --> Q[("Job/outbox with idempotency")]
  B --> Q
  API --> OBS["Auth result + provider status telemetry"]
  OBS --> RC
```

**Step-by-step plan:**

1. Confirm the provider allows two concurrent active keys, no broader scope, and non-charging auth probes.
2. Create **new** key with proper owner, expiry, merchant/environment. Store versioned in secret manager; never log key-creation responses.
3. Enable all workers to **fetch the new version securely** and refresh/hot-reload without switching primary immediately.
4. Canary one worker cohort using new to probe and process approved/sandbox transactions; verify merchant, tenant, and permissions.
5. Shift traffic to new progressively by cohort while keeping operation/idempotency keys stable.
6. Monitor provider `401/403` rates, timeouts, success/unknown states, queue lag, and worker version coverage; halt rollout on threshold breach.
7. Drain workers holding old configs, rebuilding client/connection objects if the SDK binds credentials at instantiation; enforce deadlines on lingering tasks.
8. Once coverage reaches target and no legitimate workload needs old, **revoke old at the provider**, then confirm rejection via safe negative testing.
9. Remove old versions from runtime/configs and tighten secret manager rights; retain audit metadata and handle any previously exposed copies.

### 7.3. Never Alter Transaction Identity When Changing Keys

**Merchant account, payment intent, tenant, and provider idempotency key** must remain bound to the same business operation. When replaying a charge after a timeout, query the existing operation reference or retry using the **same downstream idempotency key and provider-supported semantics**; never generate a fresh request with a different key simply because the API credential rotated.

Rotation cannot justify treating `UNKNOWN` state as `FAILED`. A charge executed by the provider whose HTTP response dropped requires reconciliation to preserve integrity.

## 8. Hot-Reloading Secrets in Multi-Replica Applications

A sound pattern holds **verified versioned configurations** and swaps client objects safely for **new requests**, while in-flight requests retain stable references until completion.

### 8.1. Worker Pseudocode Using Provider Credentials

This is concurrency and state pseudocode; **not a production runtime library**:

```python
class CredentialGeneration:
    def __init__(self, version, client):
        self.version = version
        self.client = client  # Client initialized with secret; never log secret.

class ProviderClientManager:
    def __init__(self, secret_source, credential_factory):
        self.secret_source = secret_source
        self.credential_factory = credential_factory
        self.active = None

    def prepare(self, version):
        # Secret source and version must be verified/allowlisted.
        secret = self.secret_source.read_authorized_version(version)
        candidate = CredentialGeneration(
            version=version,
            client=self.credential_factory.build(secret),
        )
        # Probe verifies minimal rights only; never creates real charges.
        candidate.client.check_scoped_access()
        return candidate

    def switch_atomically(self, prepared_generation):
        # In real code use runtime-appropriate locking/atomic reference;
        # new requests only pick up the new generation.
        old = self.active
        self.active = prepared_generation
        return old

    def submit_authorized_payment(self, approved_intent):
        generation = self.active
        if generation is None:
            raise SecurelyUnavailable("no_verified_credential")
        # Intent already authorized; tenant/merchant bound;
        # downstream idempotency key stays constant across retries and rotations.
        return generation.client.charge(
            merchant_id=approved_intent.merchant_id,
            amount=approved_intent.amount,
            currency=approved_intent.currency,
            idempotency_key=approved_intent.provider_key,
        )
```

**What this pseudocode omits:** tracking active references, refcounting/draining, concurrency safety, zeroing key material, retry budgets, provider-specific SDK behavior, SSL limits, thread safety, auditing, and timeouts. Design these specifically for your runtime.

### 8.2. Keep Secrets in Process Memory No Longer Than Necessary

- Keep secrets out of URLs, metric labels, exceptions, debug logs, and trace spans.
- Scope secret manager access by workload identity and exact version/stage.
- Verify version metadata, source identity, and platform checksums/integrity; never accept secrets via caller-controlled headers or configs.
- If the app cannot hot-reload safely, use **rolling restarts** with readiness, surge capacity, draining, and headroom; verify both old and new instances enforce policy.
- Never assume unsetting an environment variable wipes material from memory, crash dumps, or images; manage runtime and environment lifecycles properly.

### 8.3. Caution Regarding Automatic Fallbacks

If new fails authentication, the safe strategy is typically **halting the cutover, isolating the fault, and conditionally rolling back before revocation**, rather than retrying with old on every request indefinitely. If new lacks the proper merchant/tenant scope, retrying with old hides authorization bugs.

## 9. Database Credential Rotation Without Dropping Valid Connections

Rotating DB passwords has two sides:

- **New connections:** must use the new credential accepted by the database.
- **Existing connections:** may survive after the old password changes or is revoked, depending on DB/driver/auth mechanisms. Behavior cannot be assumed uniform across engines.

### 9.1. Blue/Green DB Principals

Where the database permits, create a **new principal** with the exact workload privileges, switch connections to it, then revoke the old principal after draining. This is often easier to observe than rotating a single principal's password because connections and grants can be tracked per distinct identity.

```mermaid
sequenceDiagram
  participant Op as Rotation controller
  participant DB as Database/IAM
  participant SM as Secret manager
  participant S as Service replicas
  Op->>DB: Create green identity with minimal grants
  Op->>SM: Publish green credential version
  S->>SM: Read green using workload identity
  S->>DB: Probe new pool with green
  DB-->>S: Auth + scoped query PASS
  Op->>S: Progressive switch to green pool
  S->>DB: Complete or drain old blue connections
  Op->>DB: Revoke blue, verify negative test
  Op->>SM: Remove old runtime references
```

### 9.2. Details That Cause Downtime

1. **Connection pooling:** configure `maxLifetime` or pool rotation short enough to cycle connections; avoid slamming all active connections shut simultaneously.
2. **Long transactions:** define processing limits, deadlines, and completion/reconciliation; avoid severing mid-transaction.
3. **Readiness:** accept traffic only once new connections succeed with the proper role/tenant scope, not merely because the process is alive.
4. **Least privilege:** never grant green `SUPERUSER` or `ALL PRIVILEGES` just to make probes pass.
5. **Replication/failover:** confirm secrets/identities work across primary, replicas, proxies, and all failover targets per DB engine mechanics.
6. **Background jobs:** migrations, scheduled tasks, and read-only reporting outside the main request path may still hold blue.
7. **Revocation semantics:** revoking a password differs from killing open sessions. To stop a compromised credential, evaluate terminating active sessions and its impact.
8. **Rollback:** if blue was disabled due to compromise, transition to green/fresh credentials; never re-enable blue for convenience.

### 9.3. Verify with Representative Operations

A `SELECT 1` verifies connectivity but not authorization. Probes should run an operation **that does not mutate sensitive data**, represents real required permissions, and checks tenant isolation. Distinguish `permission denied` from authentication failures rather than widening privileges to “fix” errors.

## 10. JWT Signing Key Rotation: Publish Early, Sign Later, Revoke on Time

With asymmetric JWTs, the **private signing key** remains inside the protected issuer; verifiers validate signatures using **public keys** served via a trusted channel like verified JWKS. Public keys are not secret, yet **provenance, `kid` mapping, algorithms, and lifetimes** are critical.

### 10.1. Expected Non-Disruptive Rotation Flow

1. Generate a new signing key pair inside an HSM/KMS or appropriate key store; **never export the private key** to logs or unprotected files.
2. Publish the **new public key** under a unique `kid` via trusted JWKS while the issuer **continues signing with old**.
3. Wait for verifiers to refresh per cache policy, warm caches proactively, or confirm verifier coverage (including mobile apps or verifying partners).
4. Switch the issuer to sign **new** tokens with the new private key using a fixed allowed algorithm.
5. Keep publishing the **old public key** long enough for valid old tokens to expire, accounting for clock skew, caching, and session/revocation policies.
6. Once the approved window closes and no valid cases depend on old, remove old from the accepted set and revoke/destroy the private key per policy; test that old tokens are rejected accordingly.

**Note:** If old JWTs live 30 minutes while verifiers refresh JWKS only every 60 minutes, signing with new immediately after updating JWKS causes verification failures. Account for **maximum distribution latency**, not just token lifetime.

### 10.2. Preventing Key Confusion During Dual Verification

Verifiers must never:

- Trust the token's `alg` header to downgrade into weak modes or `none`.
- Fetch arbitrary token-controlled `jku`/`x5u` URLs without trusted-source policies.
- Select keys by `kid` without verifying issuer/audience, key type, intended use, and algorithm allowlist.
- Accept invalid signatures merely because the new key isn't cached yet.
- Accept tokens signed by keys from another environment or tenant outside proper scope.

**Holding two public keys during rotation does not mean a verifier may trust any key it finds.** Valid keys must remain bound to approved issuers and trust configurations.

### 10.3. When the Old Private Key Is Compromised

In this case, do not keep the old public key until TTL expiry merely to reduce errors, as an attacker can forge tokens. Follow emergency procedures: restrict/lock privileges, block the old key or related issuer/sessions, refresh tokens, monitor, and accept forcing users to re-authenticate. Impact depends on the threat model and revocation capabilities.

## 11. TLS Certificate Rotation and Existing Connections

Certificate rotation has two independent parts:

1. Loading the new key/certificate chain onto the TLS endpoint.
2. Ensuring clients trust the chain/CA and new handshakes succeed.

Swapping files on disk without reloading the listener leaves the service presenting the old certificate until restart. Unsafe listener reloads can break incoming handshakes.

### 11.1. TLS Checklist

- Generate keys/certs matching required domains or workload identities, with correct SAN/EKU and trust chains.
- Validate expiry, chain, private-key match, file/secret permissions, policy-compliant algorithms, and SNI config.
- Deploy to instances and **verify new handshakes** before shifting traffic.
- In service meshes/mTLS, distinguish **leaf certificate** rotation from **root/trust anchor** rotation; rotating a CA usually requires overlapping trust bundles in strict order.
- Avoid forcibly terminating active TLS connections unnecessarily; verify long-lived gRPC/WebSocket drain policies.
- Monitor handshake failures, certificate expirations, and endpoints still serving old certs.
- Post-cutover, remove old certs/keys from endpoints and check for stray copies or configuration backdoors.

### 11.2. Distinguish Leaf vs. Trust Anchor Rotation

Rotating a leaf certificate may require no client trust-store changes if the chain remains trusted. **Rotating a root CA** can affect every workload: typically distribute a **trust bundle accepting old+new roots** first, switch issuance to new, and drop old only once all valid certificates and consumers have migrated. Never treat root CA rotation like swapping an application secret file.

## 12. Webhook HMAC Secret Rotation: Coordinating with Partners

Symmetric webhook secrets involve one signing party and one verifying party. If the provider starts signing with new before the receiver knows new, valid webhooks fail; if the receiver deletes old too soon, retried old events are lost.

### 12.1. Safe Sequence

1. Confirm whether the provider supports **dual-secret overlap**, secret identifiers, or scheduled cutovers; never assume.
2. Deliver new to the verifier before the provider begins using new.
3. Have the verifier hold the approved set of secrets scoped to the **right provider, endpoint, tenant, and validity window**.
4. Provider switches to signing with new; monitor validation success by key version or non-sensitive metadata.
5. Keep old for a **bounded grace window** covering legitimate retries/in-flight events per contract.
6. Revoke old at the provider and verifier; run negative tests confirming events signed with old fail after the window.

**Never log raw signatures or secrets**; for auditing, record event ID, provider, result, key version identifier, and sanitized correlation ID.

### 12.2. Verify Raw Bytes per Contract

If the provider computes HMAC over the **raw HTTP body**, the verifier must validate those exact bytes rather than parsing and re-serializing JSON. Follow the provider's scheme, headers, timestamps, event IDs, key selection, and timing-safe comparisons. In all cases, **a valid HMAC does not mean a valid business event**: still verify amounts, merchants, tenants, refund/payment references, replay protection, and state transitions.

If the provider lacks overlap support, you may need versioned endpoints/verifiers or tightly coordinated cutovers within defined limits, yet absolute zero downtime cannot be promised by default. Unprocessed webhooks must have safe retry/reconciliation paths.

## 13. KMS Encryption Key Rotation: Keeping Old Data Readable

Encryption key rotation differs from authentication credential rotation: encrypted data may require **old keys for long-term decryption**, even when all new writes use the new key.

### 13.1. Envelope Encryption and Key Versioning

A typical pattern:

- **Data Encryption Key (DEK)** encrypts plaintext.
- **Key Encryption Key (KEK)** managed by KMS wraps/unwraps DEKs.
- Ciphertext metadata references enough **key ID/version/algorithm** information to decrypt accurately.

Rotating a KEK can mean **rewrapping DEKs** under the new KEK version without necessarily re-encrypting all underlying data with a new DEK. Rotating DEKs may require **re-encrypting** data depending on requirements and algorithms. These are distinct operations designed around actual KMS semantics.

```mermaid
flowchart LR
  P["Plaintext record"] --> DEK["Encrypt with DEK"]
  DEK --> CT["Ciphertext + metadata"]
  OLD["Old KEK"] --> WD["Wrapped DEK old"]
  NEW["New KEK"] --> WN["Wrapped DEK new"]
  WD -->|Verified unwrap + rewrap| WN
  CT --> READ["Read path resolves referenced key version"]
  WN --> READ
```

### 13.2. Data Migration Path

1. Inventory where ciphertexts, version metadata, backups, snapshots, long-lived records, and replicas reside.
2. Create the new key version with proper scope and permissions; test encrypt/decrypt on synthetic data.
3. Switch **new writes** to the new key; **reads** continue decrypting via the referenced key version.
4. Batch-rewrap/re-encrypt older data where needed using checkpoints, integrity checks, idempotent retries, and throttling.
5. Track remaining records depending on old, plus backups/archives and restore paths; test representative records on real read paths.
6. Disable/destroy old only after ensuring all required data remains decryptable per retention, compliance, and recovery policies.

**Critical warning:** Deleting an old encryption key too early causes permanent data loss. “Current key works” is insufficient; prove **backup restores** still succeed. For a suspected compromised key, assess ciphertext exposure, tighten access, re-encrypt, and revoke cleanly rather than deleting the key without a plan.

## 14. Caching, Propagation Delay, and Overlap Windows

Overlap windows must be derived from runtime behavior, not guessed as “wait 5 minutes.”

### 14.1. Factors to Consider

- Application/sidecar secret refresh intervals.
- Maximum rollout time across all instances/regions and offline instances returning.
- SDK/DB connection pool lifetimes; long-running background jobs/transactions.
- JWT access token TTLs, JWKS cache TTLs, clock skew, and session tolerances.
- Webhook retry age, queue visibility timeouts, DLQ/replay policies.
- Propagation of provider IAM/secret revocations, certificate caches, and trust stores.
- SLOs, downtime budgets, and security-mandated blocking scenarios.

For **planned rotation**, the grace window must accommodate legitimate dependencies still using the old version per the model while enforcing an approved **upper bound**. Do not blindly sum TTLs: some intervals overlap in parallel, some run sequentially, and offline consumers exist.

### 14.2. Example Lifetime Calculation for Signing Keys

Suppose **strictly for illustration**:

- Verifiers refresh JWKS at most every 10 minutes.
- New tokens have a 20-minute TTL.
- Policy maximum clock skew is 2 minutes.
- Signing canary/rollout for new takes 15 minutes.

Do not sign with new until **the new public key is sufficiently distributed** or verifiers are proven to fetch unknown `kid`s safely. After stopping signing with old, retain the old verification key at least past **when the last old token can remain valid** (including contracted skew), not merely after rollout finishes.

If a verifier violates refresh contracts or goes offline past expiry, enforce policy: reject new tokens safely rather than falling back to skipping signatures. **These example numbers are not default recommendations.**

## 15. The Secret Manager Is Not a Single Source of Truth

A secret manager aids versioning, ACLs, auditing, and rotation, yet can fail or be misconfigured itself. A secure system distinguishes:

1. **Transient disconnection:** Workloads holding valid credentials may continue within permitted lease/TTL bounds; requests needing out-of-scope secrets must not be auto-permitted.
2. **Misissued version:** A new secret version carries the wrong merchant/environment/scope; catch via probes, canaries, and identity bindings.
3. **Over-opened permissions:** Unrelated workloads can read any version; prevent via IAM policies and negative tests.
4. **Distribution leaks:** Secrets spilled into CI logs, world-readable config files, container images, or telemetry.
5. **Circular dependency:** Workload needs DB credentials to boot, yet secret lookup calls a service relying on that same DB.

### 15.1. Distribution Design Principles

- Authenticate workload/tenant/environment before delivering secrets.
- Use **immutable version IDs** for preparation and validation; advance `current` aliases only with evidence.
- Separate **read secret** from **manage/rotate/revoke secret**; enforce separation of duties when risk warrants.
- Minimize secrets in memory/runtime and network paths; prefer KMS/HSM operations over exporting private keys.
- Never copy production secrets to staging to “test compatibility.”
- Implement startup readiness, refresh-failure telemetry, and safe shutdown/drain.
- Define emergency modes when the secret manager is unavailable; **never hardcode default/admin secrets** to bypass controls.

## 16. Multi-Region and Mixed-Version Deployments Preserving Invariants

**Multi-AZ/multi-region** spreads traffic but adds complexity: one region may receive new while another holds old; policies, secret managers, and KMS can have replication lag or distinct namespaces.

### 16.1. Distribution Status Table

| Region/group | Can read new secret? | Scoped probe? | New requests use | Status |
| --- | --- | --- | --- | --- |
| Region A canary | Yes | PASS | New | Canarying |
| Region A stable | Yes | PASS | Old → new per rollout | Transitioning |
| Region B stable | Yes | PASS | Old | Not yet switched |
| Batch workers | Yes | PASS | Old → new at job boundaries | Awaiting drain |
| Disaster recovery standby | Unverified | Untested | Not ready for failover | **BLOCK cutover** |

This illustrative table shows that **looking only at active production is not enough**. If standby lacks the new credential after old is revoked, an incident failover causes downtime.

### 16.2. Canaries Must Verify Security Too

Not just `healthz = 200`. Canaries must verify:

- Valid operations authenticate with new under the exact intended scope.
- **Out-of-scope** operations (another merchant, another tenant, or ungranted API) are denied.
- Retries/idempotency create no duplicate side effects.
- No secrets appear in logs or sensitive error details.
- Latency and error rates stay steady without retry storms.

This turns rotation into an **evidence-backed architectural change**, not merely a secret manager admin action.

## 17. Test Plan: Proving Zero-Downtime and Fail-Secure Behavior

Run all tests in staging first using test credentials and provider sandboxes. If production verification is approved, bound blast radius, avoid destructive testing on real data, assign owners, and define stop conditions.

### 17.1. Positive and Compatibility Tests

| Test | How to run | PASS when |
| --- | --- | --- |
| Old-only baseline | Run test workload with old pre-rotation | Meets approved baseline, no abnormal auth errors |
| New credential probe | Use new with minimal permissions | Succeeds on valid scoped operations |
| Mixed replicas | Part of workers on old, rest on new | Valid transactions continue within error budget |
| Rolling restarts | Restart instances under traffic | Readiness/draining keeps sufficient capacity for valid requests |
| DB pool renewal | Establish new connections via green principal | Queries/transactions properly scoped, no RLS bypass |
| JWKS pre-publish | Verifiers receive both old/new public keys | Tokens verified under exact key and issuer/alg/audience checks |
| Webhook overlap | Mock provider signs with old/new in window | Validly signed events accepted and processed idempotently |
| TLS reload | New TLS handshakes during rollout | SAN/chain/workload identity accurate; handshake errors within SLO |
| KMS rewrap | Rewrap test records and test restore | Readable before/after; key version metadata accurate |
| Standby failover | Switch to prepared DR replica | No missing secrets; tenant/policy and target RTO preserved |

### 17.2. Negative Security Tests

| Scenario | Expectation |
| --- | --- |
| Unauthorized workload attempts to read new | Secret manager denies without leaking raw value |
| New key lacks scope for another merchant | Provider/IAM denies; rollout halts |
| New secret pulled from wrong environment | Rejected in production |
| Client specifies secret version in header | Server refuses to pick arbitrary credentials |
| JWT with unknown `kid`, disallowed `alg`, or wrong issuer | Verifier rejects; never picks arbitrary keys |
| Webhook signed with wrong or cross-tenant secret | Rejected prior to side effects |
| Old revoked; request signed/authenticated with old | Rejected per revocation contract |
| Old key leaked in emergency scenario | “Rollback” cannot re-enable old authority |
| Secret manager timeout without valid credential | Never fails open or falls back to default admin credential |
| Metrics and error paths | No secrets/tokens/private keys emitted to logs, traces, or error bodies |

### 17.3. Fault Injection and Concurrency

| Simulated fault | Acceptable outcome |
| --- | --- |
| Secret manager lost mid-refresh | Workload uses **still-valid** cache if policy permits, else halts safely |
| New key has wrong tenant/scope | Canary fails; privileges never widened |
| 10% of replicas haven't loaded new | Do not revoke old while replicas serve valid traffic; alert raised |
| Old revoked before connection pool drains | Failures detected; never auto-switches to admin credential |
| Provider timeout after charge commit | Reconciled via exact operation ID; no double charge |
| Worker crashes right after side effect | Idempotent redelivery without privilege expansion |
| Stale JWKS cache | Do not sign with undistributed keys ahead of plan; verifiers do not fail open |
| Old webhook signature arrives past grace | Rejected per policy and reconciled with provider if needed |
| Old KMS key disabled in recovery drill | Never destroys real data; test catches backup/restore dependency |
| One region lost mid-rotation | Fail over only to regions holding valid credentials/policies |
| Deployment rolled back to old release | Release unaware of new credential is blocked or safely migrated |

### 17.4. Property Tests

```text
For every approved payment intent x and rotation generation g:
  authorized_effect(x, g) must preserve the same tenant,
  merchant, amount, recipient and idempotency identity.

For every credential version v and principal p:
  after v is revoked, p must not gain new authority by
  reusing v, falling back to v, or requesting another scope.

For every encrypted record r needed for recovery:
  before deactivating its referenced key, there must be
  a verified decryption/restore path under approved policy.
```

Check properties within **defined environments and scopes**; mocks prove test logic rather than real provider, KMS, or cluster propagation. Combine contract tests, integration tests, and operational telemetry for sufficient evidence.

## 18. Telemetry: Tracking Progress Without Measuring Raw Secrets

Emit rotation signals keyed by **non-sensitive version IDs**, workload groups, environments, and operation types; never put raw secrets or secret hashes into metrics.

| Signal | Meaning | Threshold/response to define |
| --- | --- | --- |
| `credential_generation_active` | How many instances initiate requests using new? | Do not revoke old before coverage target |
| `secret_refresh_success_total` | Are refreshes/hot-reloads succeeding? | Alert on error spikes, grouped by reason |
| `provider_auth_failures_total` | 401/403s post-switch | Stop rollout; check scope/merchant |
| `db_new_connection_failures_total` | Can green DB principal connect? | Gating readiness and draining |
| `jwt_unknown_kid_total` | Verifier lacks new public key | Pause issuer switch or fix distribution |
| `tls_handshake_failures_total` | Wrong cert/chain or unreloaded listener | Detect failover/certificate issues |
| `webhook_signature_denied_total` | Callback errors while provider rotates | Measure retries/DLQ; inspect source/version |
| `old_credential_usage_after_switch` | Which workloads still send old? | Drain and handle owner-approved exceptions |
| `rotation_phase_duration` | Which phase is stalling? | Deadlines and escalation |
| `payment_unknown_operations` | Timeouts/async awaiting reconciliation | Never blindly retry with a new intent |
| `kms_old_key_dependencies` | Records/backups still needing old to decrypt | Do not disable old encryption key |

### 18.1. Audit Trails Must Be Accountable

Record actor/operator, action, secret **reference/version ID**, approvals, policy version, transition timestamps, probe/revocation results, and evidence. Only authorized roles may view audits. **Never record plaintext secrets, raw provider keys, passwords, tokens, or private keys.**

When mandatory audit logging fails, deployment/revocation must follow organizational policy (e.g., durable buffering in a controlled zone or halting sensitive changes). Never mark “rotation successful” backed only by volatile logs.

### 18.2. Rollout Stop Conditions

Pre-agree on: specific auth failure, latency, or payment error thresholds; any out-of-scope canary grants; credentials appearing in logs; PDP/KMS unavailability; unready DR sites; any breach of tenant isolation, duplicate charges, or decryption failures. If a security invariant breaks, **halt the rollout and handle as an incident**, never trading away security by temporarily disabling authentication.

## 19. Rollback and Roll-Forward: Safety Boundaries

Rollback is not merely flipping the `current` label back to old. During rotation, state across providers, secret managers, apps, JWKS, and connection pools shifts asynchronously.

### 19.1. Before Old Is Revoked

If new fails due to scope/config and old is **not suspected compromised**, stop the cutover, keep workloads on old per approved policy, fix new, and retry. Verify:

- Old remains valid and within approved permission bounds.
- Workers already on new finish in-flight requests without altering idempotency keys.
- No data schema or policy rollback reopens a vulnerability.
- Rotation retains an owner, deadline, and completion plan; never leave two keys active indefinitely.

### 19.2. After Old Is Revoked or Suspected Compromised

**Never quietly re-enable the old credential.** The standard path is **roll forward**: generate another new version, distribute and cut over via controlled workflow, or pause a sensitive feature to protect the system. For a leaked JWT signing key, reject old tokens and re-establish sessions. For a leaked DB credential, evaluate active connections and remaining access rights.

### 19.3. Rollback Runbooks Must Be Complete

Runbooks must state every source-of-truth state: active provider keys, secret manager aliases/versions, which cohorts use which generation, valid tokens/webhooks/queues, committed transaction evidence, and rollback preconditions. A single line reading “git revert deployment” cannot safely recover a rotation.

## 20. Practical Exercise: Region-by-Region Payment Failures During Rotation

### 20.1. Scenario

An operations team plans to rotate the **provider API key** and **webhook HMAC secret** for a payment system serving tenants Alpha and Beta across two regions. The provider permits two concurrent API keys, yet webhooks allow only **one active signing secret**, with cutover timing applied by the provider. Region A uses the new secret manager; Region B loads secrets once at startup. Payment workers use default retries and occasionally generate a **new idempotency key per retry**. Under the hypothetical contract, signed webhooks may be retried by the provider for up to 48 hours. Current runbook:

1. Create a new API key.
2. Replace the value in the secret manager.
3. Delete the old API key immediately.
4. Change the webhook secret in the provider dashboard.
5. Restart half the pods in Region A; handle Region B later.
6. If errors occur, enable `ignore_signature=true` for webhooks to avoid losing events.

**Analysis prompts:**

1. Identify at least **six design flaws** in the runbook.
2. Map trust boundaries across the provider API, webhook, secret manager, and workers.
3. Design an API key rotation plan with overlap and rollout across both regions.
4. With webhooks supporting only one active secret, how do you organize cutover and reconciliation? Can absolute zero downtime be promised?
5. If the old key was exposed, what changes compared to a planned rotation?
6. List positive, negative, and fault tests that must PASS before revocation.
7. Define metrics and rollback/roll-forward stop conditions.

### 20.2. Analysis Guidance

**Key flaws:**

- Revoking the old API key before all workers/DR standbys loaded and verified the new key.
- Region B lacks hot-reload and continues calling with old.
- Webhook step disables signature verification (`ignore_signature=true`), risking forged events and unauthorized payment state changes.
- No plan for retrying webhooks or events signed with old.
- Retries changing idempotency keys risk duplicate charges after timeouts.
- Missing metrics for provider auth failures, webhook validation, unknown operations, and rotation coverage.
- Ignoring merchant/tenant scope and permissions on the new key; a valid key might belong to the wrong account.
- Missing runbooks for DR, active requests, queue backlogs, audit/approval, or rollout-stop rules.

**API key plan:** Create new scoped to right merchant → store versioned and verify IAM → distribute to both regions and standby → probe rights via sandbox operation → canary → switch generation for new requests by cohort → drain/reconcile → verify zero old usage → revoke old at provider → negative test old → cleanup.

**Webhook plan:** Because the provider supports only one active signing secret, verify exact timing and whether APIs expose secrets before/after cutover. Prepare verifiers capable of selecting **old or new** during an approved window if the contract and issuance path support it, coordinate the switch, track old/new-signed events, and enforce event-ID replay protection. If old-signed webhook retries arrive after old's window expires, reconcile state via authenticated provider APIs as source of truth; never disable signature checks. If the provider cannot specify cutover timing, dual verification is unsupported, or consumers cannot update in time, **do not promise absolute zero downtime**; design a safe plan tolerating callback delays while guaranteeing payment-state reconciliation.

**If compromise is suspected:** You may need to stop accepting old immediately and tighten isolation, even if it disrupts some requests. Follow incident response rather than switching to an uncontrolled broad fallback secret.

### 20.3. Handover Test Matrix

| Test | Action | PASS criteria |
| --- | --- | --- |
| New API key for Alpha | Probe Alpha merchant | Minimal request succeeds, zero real charge |
| New API key out of scope | Attempt ungranted operation/merchant | Denied, no privileges added |
| Region B still configured with old | Canary/rollout across Region B | Detected and blocks premature old revocation |
| Worker crashes after provider commit | Redeliver same intent | No double charge, accurate reconciliation |
| Webhook signed with new | Send sample event with new key | Verifier validates and processes right tenant/payment |
| Webhook signed with old inside grace | Send valid retry | Behaves per window/contract, deduplicated |
| Forged or stale/replayed webhook | Invalid signature/reference | Zero payment state modification |
| Webhook response timeout | Provider resends event | No duplicate ledger entries |
| Secret manager failure | Worker refresh fails | Never uses unverified keys or fails open |
| Old provider key revoked | Attempt read-only call with old | Confirmed rejected post-revocation |
| Service v1 rollback | Service unaware of new secret | Blocked or handled via safe rollback path |
| Region failover | Shift traffic to standby | Valid credentials, proper tenant/rights, target RTO |

**Mandatory evidence:** version IDs and grants (without raw secrets), probe outputs, per-region coverage, controlled status/ledger logs, webhook signature and dedup outcomes, remaining old requests, provider revocation confirmation, negative tests, and runbook for investigating `UNKNOWN` states.

## 21. Design Review and Release Gate Checklist

Thoroughly question any rotation plan before execution:

1. **Asset inventory:** Which secrets/keys/certs are rotating; where else do they live across apps, sidecars, CI, workers, standbys, backups, and vendors?
2. **Owner:** Who issues, approves, distributes, and revokes; are duties separated and audited?
3. **Identity scope:** Does the new credential carry exact principal, environment, tenant, merchant, and least privileges?
4. **Provider semantics:** How does the verifier handle overlap/versions, revocation, session/connection termination, and propagation?
5. **Runtime loading:** Do workloads read secrets at startup or hot-reload? Are rolling restarts/drains safe?
6. **Generation switch:** Do new requests use new; do old requests drain/reconcile; is unbounded fallback to old absent?
7. **Grace/TTL:** Are token lifetimes, JWKS caches, queue/retry windows, webhook ages, clock skew, and distribution latency accounted for?
8. **Crypto specifics:** Do JWT keys, TLS leaf/root certs, HMACs, and KMS KEK/DEKs follow semantically accurate workflows?
9. **Data continuity:** Are old encryption keys still required to decrypt backups, snapshots, and historical data?
10. **Business invariants:** Are payment/refund rules, idempotency, tenant isolation, merchant bindings, and `UNKNOWN` states protected?
11. **Secret hygiene:** Do CI, env dumps, logs, traces, tickets, metrics, and error messages stay free of raw secrets?
12. **Canary:** Are both positive **and negative** scope/tenant tests executed on the new version?
13. **Coverage:** Do all regions, replicas, long-running jobs, failover sites, and background workers have new ready?
14. **Telemetry:** Are old/new usage, auth errors, handshakes, webhook signatures, queue lag, unknown operations, and KMS read dependencies monitored?
15. **Fail securely:** Do secret manager, provider, IdP, or PDP failures create auth bypasses or default admin access?
16. **Revoke:** Are preconditions and proof defined showing old is no longer accepted after the cutoff?
17. **Emergency:** Upon suspected compromise, do procedures prioritize stopping abuse over optimizing availability?
18. **Rollback:** Does the plan distinguish pre- vs. post-revocation, block restoring compromised old secrets, and handle older releases?
19. **Recovery:** Are runbooks, backup operators, properly permissioned key backups/restores, and drills in place?
20. **Acceptance:** Are SLOs, error budgets, security invariants, test evidence, owner sign-offs, and unverified gaps explicit?

An **illustrative release gate**:

```text
ROTATION_CUTOVER_ALLOWED =
  new_credential_scoped_and_verified
  AND all_required_workloads_ready
  AND canary_positive_tests_pass
  AND canary_negative_tests_pass
  AND no_unreconciled_critical_side_effect
  AND rollback_or_roll_forward_path_approved

OLD_REVOCATION_ALLOWED =
  cutover_complete
  AND no_required_old_usage_remains
  AND grace_window_and_contract_satisfied
  AND recovery_dependencies_checked
  AND authorized_revoke_decision_recorded
```

These conditions are an evaluation framework; during an **emergency compromise**, revocation may need to proceed earlier even before full coverage, paired with protective/incident controls. Never use planned rotation gates to delay revoking an exposed secret indefinitely.

## 22. Summary

**Zero-downtime rotation** is a **state coordination problem across multiple trust boundaries**: issuers, storage, consuming workloads, verifiers, historical data, active connections, and monitoring tools. Success is not measured by “the secret manager has a new version,” but by proof that **legitimate requests stay within availability targets, unauthorized requests remain denied, and old credentials are genuinely revoked on time**.

Uphold secure design principles throughout the workflow:

- **Least privilege:** Every secret and workload holds only the required permission/tenant/environment scope, including transitional credentials.
- **Secure defaults:** Without valid secrets, signatures, or trusted policies, never auto-grant authority or skip checks.
- **Defense in depth:** Secret manager IAM, workload identity, data-plane permissions, bounded overlap, canaries, and negative tests reinforce one another.
- **Attack surface reduction:** Eliminate shared long-lived credentials, secrets in logs/images, unbounded legacy fallbacks, and unneeded rotation rights.
- **Fail securely:** On rollout failure, provider timeout, compromised keys, or KMS decrypt errors, preserve invariants and reconcile rather than trading uptime for widened access.

The final question for reviewers is: **“From creating the new secret until old is invalidated, is there any moment where a legitimate request loses authentication, an unauthorized request gains privilege, or historical data loses recoverability?”** A rotation plan is ready when that question is answered with a **dependency map, policies, gated rollout, fault tests, and revocation/restore evidence**—not merely a password-change calendar.
