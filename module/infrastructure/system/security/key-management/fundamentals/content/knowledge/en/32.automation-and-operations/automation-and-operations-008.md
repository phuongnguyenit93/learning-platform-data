# Rotation scheduler

A **rotation scheduler** is the automated component that determines when a key needs rotation, plans the rotation run, coordinates the approved workflow, and tracks results until the new state is verified. The scheduler combines periodic schedules with events such as approaching cryptoperiod expiration, policy changes, credential exposure, or incident response requests.

In cryptographic key management, rotation is more than creating a new key. The system must also transition workloads to the new version, preserve readability of legacy data, update wrapped DEKs or ciphertexts when necessary, verify backups and replicas, and only then restrict or revoke the old key. A scheduler that simply issues create-key-version commands without tracking downstream steps can cause application outages or undecryptable data.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, the rotation scheduler ties together key lifecycle, cryptoperiods, KMS/HSM, envelope encryption, access control, backup/recovery, auditing, and automation. The scheduler orchestrates operations per policy, while executing cryptographic primitives and protecting key material remain the responsibility of the KMS/HSM or approved provider.

## 1. Why is a rotation scheduler needed?

Keys may require replacement for many reasons: cryptoperiod expiration, usage count thresholds, algorithm or provider deprecation, personnel/admin access changes, signs of key exposure, or compliance mandates. If each team tracks expiration dates via spreadsheets and acts manually, organizations easily miss keys, rotate out of order, or lack proof that data migrated to the new version.

A rotation scheduler helps:

- Monitor inventory and identify due keys per policy.
- Combine lifetimes, operation counts, key state, and dependencies.
- Plan ahead, spread load, and avoid simultaneous mass rotations.
- Orchestrate approvals, prechecks, new version creation, rollout, and verification.
- Track un-updated workloads or data still depending on the old key.
- Retry safely on transient errors without creating unintended duplicate versions.
- Alert when rotation is blocked, overdue, or requires human decisions.
- Maintain audit trails and workflow closure evidence.

The scheduler alone does not guarantee keys are well-protected. Outcomes rely on accurate inventory, sound policies, provider semantics, least privilege, migration procedures, and recoverability.

## 2. Distinguishing rotation from related operations

In operations, the word "rotation" is sometimes used for different tasks. Distinguish them so the scheduler picks the right workflow.

| Operation | What changes | Does encrypted data need reprocessing? |
|---|---|---|
| Key version rotation | Creates a new key version under a logical key or key family | Depends on purpose; new data uses new version, old data may still need old version |
| DEK rotation | Replaces the data encryption key | Usually requires re-encrypting data or migrating DEKs under a migration workflow |
| KEK rotation | Replaces the key protecting DEKs | DEKs can be re-wrapped without re-encrypting payloads |
| Rewrapping | Re-wraps a DEK with a new KEK | Payload ciphertext and DEK stay unchanged |
| Re-encryption | Decrypts and re-encrypts data with a new DEK/algorithm | Yes; requires data migration |
| Credential rotation | Replaces passwords, API tokens, or access credentials | Not data key rotation, though it may belong to the same automation platform |
| Certificate renewal/rekey | Renews a certificate or generates a new key pair | Depends on PKI workflow and whether the private key changes |
| Revocation/disable | Blocks use of a key or credential per provider semantics | Does not automatically migrate data to a new key |

The scheduler must explicitly identify `rotationType`, `keyPurpose`, and `migrationStrategy`. Never route rewrapping, re-encryption, credential replacement, and certificate renewal through one generic "rotate" workflow.

## 3. Scheduler triggers

A scheduler typically supports scheduled triggers and event-driven triggers.

| Trigger | Example | Suggested behavior |
|---|---|---|
| Time-based | Rotation date reached per cryptoperiod | Create rotation plan per policy |
| Usage-based | Operation count or data volume crossed threshold | Evaluate early rotation and check provider limits |
| Expiry-based | Key version or certificate nearing expiration | Plan ahead of expiration timestamp |
| Policy change | Algorithm/provider deprecated or key length policy changed | Identify impacted keys and prioritize migration |
| Security event | Suspected key compromise or credential exposure | Route to emergency rotation/incident workflow |
| Access change | Owner, workload, tenant, or trust boundary changed | Re-evaluate permissions and need for key replacement |
| Manual request | Key owner requests approved rotation | Validate permissions, justification, scope, and change window |
| Recovery event | Backup restore or failover to another region | Verify key versions and states before resuming |

A trigger is not synonymous with immediate execution. For example, `rotationDueAt` may create a plan in `DUE` state; the workflow still needs prechecks and approvals if policy requires them. Compromise cases must prioritize incident response and containment rather than queuing as routine scheduled rotations.

## 4. Data sources and key inventory

The scheduler can only plan reliably when it knows which keys exist, who owns them, and which data depends on them. The inventory should serve as an authoritative metadata source or sync cleanly from the KMS/HSM and related systems.

Critical fields:

| Group | Suggested attributes |
|---|---|
| Identification | `keyId`, `keyVersion`, provider reference, account/project, region |
| Classification | `keyType`, `algorithm`, `purpose`, `tenant`, `environment`, `classification` |
| Lifecycle | `status`, `createdAt`, `enabledAt`, `rotationDueAt`, `expiresAt`, `retireAfter` |
| Policy | `rotationEnabled`, `rotationInterval`, usage threshold, algorithm policy, approval requirement |
| Ownership | key owner, service owner, data owner, on-call contact |
| Dependencies | DEK/KEK relationships, encrypted datasets, wrapped DEKs, backups, replicas, archives, workloads |
| Automation status | `lastRotationRunId`, `lastSuccessfulRotationAt`, `nextAttemptAt`, failure reason |

Do not infer purpose or owner solely from an alias or directory name. Metadata governing permissions and migration must come from governed sources. If inventory lacks an owner, dependencies, or a recognizable provider, the scheduler should raise a finding and transition to `BLOCKED` to supply the missing data.

## 5. Defining cryptoperiods and rotation schedules

A cryptoperiod is the time span during which a key is permitted or expected to be used for a specific purpose. Appropriate duration depends on algorithm, key size, key type, volume of data/operations, threat model, confidentiality lifetime, and organizational requirements.

Policies may combine multiple conditions:

- Time elapsed since the key version was created or activated.
- Operation count or volume of processed data.
- Expiration timestamp of associated certificates or credentials.
- Algorithm/provider status and deprecation roadmap.
- Data classification and blast radius if compromised.
- Contractual, standards, or regulatory requirements.

Do not hardcode the same number of days for every key. CA signing keys, KEKs, per-object DEKs, short-lived TLS keys, and backup keys have distinct threat models and workflows. Policies must store `rotationInterval`, `rotationBasis`, `maxUsage` (if applicable), owner, and approval source.

### 5.1. Computing due dates

A simple formula is `rotationDueAt = activatedAt + rotationInterval`. In real systems, clarify the anchor timestamp: `createdAt`, `enabledAt`, `firstUseAt`, or issuance time. If a key version is created days before activation, using the wrong anchor skews the rotation schedule.

Schedulers should use UTC and synchronized clocks. Calendar-based schedules must define month-end rules, daylight saving time if local timezones appear in policy, and behavior when the scheduler runs late after an outage.

### 5.2. Usage-based rotation

For keys bounded by usage counts or data volume, the scheduler needs counters from a reliable source. Counters must clarify scope: per key version, logical key, region, or entire account. If metrics arrive late or counters are inconsistent, do not assume the key is below threshold; mark data completeness insufficient and apply safe policy thresholds.

## 6. Distributed scheduling and avoiding thundering herds

When many keys come due simultaneously, the scheduler must not fire thousands of concurrent requests at the KMS/HSM. Doing so can exhaust quotas, spike latency, cause cascading timeouts, or disrupt workloads encrypting/decrypting traffic.

Countermeasures:

- **Deterministic jitter:** spread start times based on key ID within a policy-permitted window.
- **Batching:** group rotation plans by provider, region, tenant, or priority.
- **Rate limiting:** cap concurrent operations and request rates against actual quotas.
- **Concurrency caps:** limit workflows actively creating keys or running rewrap/re-encryption.
- **Priority queues:** prioritize emergency/security events, followed by expiring keys and routine rotations.
- **Maintenance windows:** avoid rolling out during peak business traffic unless urgent.
- **Backpressure:** stop accepting more work when queues, providers, or downstreams cannot keep up.

Jitter must only distribute within the policy-permitted window. Never push rotation past an approved deadline or shrink minimum protection intervals. Emergency rotations must not be delayed by routine schedule jitter.

## 7. Rotation scheduler architecture

A reference architecture comprises inventory, policy engine, scheduler, workflow orchestrator, KMS/HSM adapters, and audit/monitoring systems.

```mermaid
flowchart TD
    A[Key inventory + dependency graph] --> B[Rotation policy engine]
    C[Time / usage / security triggers] --> D[Scheduler]
    B --> D
    D --> E[Rotation plan queue]
    E --> F[Workflow orchestrator]
    F --> G[Precheck + approval]
    G --> H[KMS / HSM provider adapter]
    H --> I[Create new version / rewrap / migrate]
    I --> J[Canary + rollout + verification]
    J --> K[Retire old version when safe]
    F --> L[Audit events]
    H --> L
    J --> L
    F --> M[Metrics / alerts / operations]
```

Responsibilities must be cleanly separated:

- **Inventory:** describes keys, versions, owners, and dependencies.
- **Policy engine:** determines when and how to rotate.
- **Scheduler:** detects due jobs, prioritizes, and enqueues.
- **Orchestrator:** manages state machine, retries, approvals, and checkpoints.
- **Provider adapter:** calls specific KMS/HSM APIs, handling semantics and error codes.
- **Migration worker:** updates DEKs, wrapped DEKs, ciphertexts, or workloads as planned.
- **Verifier:** confirms the new version works properly and legacy data remains readable.
- **Audit/monitoring:** stores evidence, metrics, alerts, and operational state.

Never let the scheduler handle raw key material directly. Adapters should use key IDs/handles and provider APIs; scheduler permissions must be restricted to necessary orchestration actions.

## 8. State machine of a rotation run

Rotation is a multi-step workflow that can span seconds to days. Persist durable state to resume after restarts or outages.

| State | Meaning |
|---|---|
| `DISCOVERED` | Due key or new trigger detected |
| `PLANNED` | Plan created with defined scope, owner, and strategy |
| `AWAITING_APPROVAL` | Waiting for policy-required approval |
| `PRECHECKING` | Verifying provider, quota, backups, dependencies, and workloads |
| `NEW_VERSION_CREATED` | New version validly created or imported |
| `CANARY` | Small set of workloads/data transitioning to new version |
| `ROLLING_OUT` | Expanding rollout in batches |
| `VERIFYING` | Checking new operations, old-data readability, and audits |
| `OLD_VERSION_READ_ONLY` | Blocking new writes/encryption with old version while keeping required read access per policy |
| `RETIRED` | Old version no longer used in routine operations |
| `COMPLETED` | Workflow met closure criteria with evidence |
| `BLOCKED` | Missing precondition or approval; needs human intervention |
| `FAILED_RETRYABLE` | Transient error, retryable per policy |
| `FAILED_FINAL` | Non-retryable error or requires new decision |
| `CANCELLED` | Plan validly cancelled before irreversible effects |

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> PLANNED
    PLANNED --> AWAITING_APPROVAL
    PLANNED --> PRECHECKING
    AWAITING_APPROVAL --> PRECHECKING
    PRECHECKING --> NEW_VERSION_CREATED
    PRECHECKING --> BLOCKED
    PRECHECKING --> FAILED_RETRYABLE
    NEW_VERSION_CREATED --> CANARY
    CANARY --> ROLLING_OUT
    CANARY --> BLOCKED
    ROLLING_OUT --> VERIFYING
    VERIFYING --> OLD_VERSION_READ_ONLY
    VERIFYING --> FAILED_RETRYABLE
    OLD_VERSION_READ_ONLY --> RETIRED
    RETIRED --> COMPLETED
    FAILED_RETRYABLE --> PRECHECKING
    BLOCKED --> PRECHECKING
    PLANNED --> CANCELLED
    COMPLETED --> [*]
```

Each transition must record actor/system, timestamp, policy version, input references, operation ID, and outcome. Never jump directly from `NEW_VERSION_CREATED` to `COMPLETED`; creating a new key does not prove workloads use it or that legacy data remains recoverable.

## 9. Prechecks before rotation

Prechecks stop the scheduler from starting workflows when prerequisites are missing. Depending on key type, prechecks may include:

- Key ID/version and provider state verified.
- Owner, purpose, tenant, environment, and policy still valid.
- Dependency graph up-to-date: ciphertexts, wrapped DEKs, backups, replicas, archives, caches, and consumers.
- Tested backup or recovery path exists when required by policy.
- KMS/HSM health, quotas, latency, and capacity to create new versions are sufficient.
- Workloads support reading both old and new versions during transition.
- Rollout plan, batch size, maintenance window, and rollback/containment plan exist.
- Sensitive-action approvals and necessary permissions granted for the right window.
- Audit pipeline operational and able to record the workflow.
- No conflicting incident/hold/rotation active on the same key family.

If a precheck fails, transition to `BLOCKED` with a specific reason code. Never skip dependency or backup checks just to hit on-time rotation KPIs.

## 10. Selecting strategies by key type

The rotation scheduler must choose a strategy based on purpose and how the key is used.

| Key type | Common strategy | What to verify |
|---|---|---|
| KEK in envelope encryption | Create new KEK version, then re-wrap DEKs | Wrapped DEKs updated; DEKs and payload ciphertexts stay consistent |
| Per-object/record DEK | Create new DEK and re-encrypt data or migrate objects | Nonce, tag, AAD, transactions, and data integrity |
| Signing key | Create new key pair, publish public key/certificate, switch signer | Verifiers accept new key; historical signatures remain verifiable |
| TLS private key | Generate or issue new key/certificate and roll out endpoints | Certificate chain, hostname, trust, reload, and client compatibility |
| HMAC key | Issue new version and support verify overlap | Consumers distinguish versions; stop creating new MACs with old key post-cutover |
| Backup encryption key | Create new KEK, re-wrap backup DEKs, or migrate per format | Old archives still restore and key references are preserved |
| KMS/HSM root/cluster key | Follow provider/device-specific procedure | Quorum, backup/restore, replication, and vendor-supported semantics |

For public-key signing, you cannot "re-wrap" old signatures with a new private key. Retain historical public keys/certificates along with timestamp/revocation info to verify signatures per policy. For TLS, private key rotation usually accompanies certificate issuance and endpoint rollout; this is a PKI workflow with distinct dependencies.

## 11. KEK rotation and DEK rewrapping

In envelope encryption, data is encrypted with DEKs; the KEK protects the DEKs. When rotating a KEK, the scheduler typically creates a new KEK version and asks the KMS/HSM to re-wrap or unwrap-wrap DEKs via permitted APIs.

Reference procedure:

1. Create the new KEK version and verify purpose, policy, region, and state.
2. Put the new version into a state able to wrap new DEKs.
3. Enumerate wrapped DEKs still depending on the old KEK, including backups, replicas, and archives.
4. Re-wrap in batches, atomically storing new wrapped DEKs with key version/context.
5. Read and verify a data sample using the newly wrapped DEK.
6. Continue until all in-scope dependencies are processed or have approved exceptions.
7. Move the old KEK to a state disallowing new wraps while still allowing unwraps if legacy data depends on it.
8. Retire/disable/destroy only according to lifecycle criteria and provider semantics.

Rewrapping changes neither the DEK nor payload ciphertext. However, wrapped DEKs and related metadata must update consistently. If applications store wrapped DEKs in a database, use transactions or compare-and-swap to prevent two workers from overwriting each other's outputs.

## 12. DEK rotation and re-encryption

When a DEK is compromised, its algorithm is disallowed, or policy mandates DEK replacement, rewrapping with a new KEK is insufficient. You must generate a new DEK and re-encrypt payloads.

The workflow should:

- Identify all objects, versions, backups, replicas, snapshots, and data copies.
- Retain old ciphertexts until new ciphertexts are verified and recoverable.
- Bind AAD to tenant, record ID, purpose, and format version per standardized schema.
- Atomically write new ciphertext, nonce, tag, wrapped DEK, and key reference.
- Use checkpoints, idempotency, and CAS to resume after errors.
- Test reading back, integrity, and restorability before marking objects migrated.
- Plan for offline data or archives that cannot be processed immediately.

Re-encryption can be resource-intensive and long-running. The scheduler must cap throughput, track progress, and ensure concurrently updated data suffers no lost updates.

## 13. Multi-stage rollout and canary

Do not switch all workloads at once if segmentation is possible. Canarying detects provider, policy, or application bugs before broad expansion.

A rollout may include:

1. **Shadow validation:** check policy and metadata of the new key version before using it on real data.
2. **Canary:** shift a small workload or subset of records.
3. **Observe:** monitor decrypt/sign errors, latency, retries, audits, and business metrics.
4. **Batch rollout:** expand by tenant, partition, region, or workload group.
5. **Cutover:** set the new version as default for new write/sign operations.
6. **Old-version restriction:** stop creating new ciphertexts/signatures with the old version while retaining required read/verify capabilities.
7. **Dependency clearance:** address backups, archives, offline clients, and historical data.
8. **Retirement:** retire only once criteria are satisfied and approved.

If the canary fails, halt rollout and maintain a recoverable state. Never immediately delete the new key version if ciphertexts were already created under it; verify dependencies first.

## 14. Retries, idempotency, and duplicate-run prevention

Distributed schedulers may dispatch the same job multiple times due to timeouts, leader failovers, queue redeliveries, or worker restarts. Key creation APIs can also succeed provider-side while the response is lost. Blind retries can produce extra key versions or run migration twice.

Design requirements:

- A stable `rotationRunId` per logical rotation run.
- Idempotency keys per operation/provider request if supported by the API.
- Persist checkpoints after each confirmed transition.
- Record provider operation IDs to query status on ambiguous responses.
- Use locks/leases or optimistic concurrency so one workflow governs a key family at a time.
- Use fencing tokens/versions so stale workers cannot write state after lease expiry.
- Distinguish retryable errors like timeouts/throttling from final errors like invalid policy/unsupported algorithm.
- Bounded backoff with jitter; transition to `BLOCKED` or `FAILED_FINAL` past threshold.

Do not assume every KMS/HSM API supports idempotency keys. If unsupported, persist request intent and reconcile against key inventory/provider operations before resending key creation.

## 15. Locking, leases, and concurrency control

Two scheduler instances may detect the same due key simultaneously. Database locks or distributed leases reduce duplicate runs, yet an expiring lock while a worker still runs can cause split-brain.

Controls to include:

- Scope locks by `keyId` or key family, not system-wide unless necessary.
- Leases with expiry and heartbeats.
- Monotonically increasing fencing tokens so stale workers cannot overwrite newer workers.
- CAS on `keyVersion`, `rotationRunId`, or state version when committing.
- Unique constraint allowing only one active rotation run per key family.
- Reconciliation when leases expire or workflows stall.

Scheduler locks do not replace concurrency control at the data storage layer. When updating wrapped DEKs or ciphertexts, applications still need transactions/version checks to prevent lost updates.

## 16. Approvals, IAM, and separation of duties

Not every rotation needs manual approval. Policy can permit automation for low-risk keys while requiring dual control for root keys, CA signing keys, HSM partitions, or operations risking data loss.

| Component | Appropriate permissions | Permissions to avoid granting broadly |
|---|---|---|
| Scheduler identity | Read metadata, create plans, enqueue workflows | Export key material, destroy keys, arbitrarily alter policies |
| Rotation worker | Call specific operations via provider adapter | Account-wide admin or access to all keys |
| Key administrator | Manage policies/versions per duty | Self-approving and self-executing destructive actions |
| Approver | Approve scope/actions/change windows | Directly using keys for unrelated business tasks |
| Auditor | Read audits/evidence | Modify policies or key material |

Policies can evaluate key purpose, tenant, environment, risk level, change tickets, and approval status. Workload identities must be separate, short-lived, and tightly scoped. Never store root tokens or long-lived admin credentials in scheduler configuration.

## 17. Backups, recovery, and dependency management

Rotation can alter which key version backups or archives require for recovery. Before retiring the old key, inspect the dependency graph:

- Wrapped DEKs still using the old KEK.
- Ciphertexts, object versions, database snapshots, and WAL/CDC logs.
- Full/incremental backups and restore catalogs.
- Cross-region replicas or DR environments.
- Long-term archives and offline data.
- Un-updated consumers, periodic batch jobs, or rarely active clients.
- Historical digital signatures, certificate chains, and timestamp evidence.

The scheduler should have a `DEPENDENCY_PENDING` state or equivalent while unconverted data remains. You can retire a key from the new-write path while keeping unwrap/decrypt/verify permissions per policy. Never interpret `rotation completed` as permission to destroy the old key immediately.

Recovery tests must verify both new and old key versions restore as designed. Where providers offer native backup/replication with dedicated semantics, adapters must use proven procedures instead of manually copying key material.

## 18. Provider-specific KMS/HSM behavior

KMS/HSM platforms do not share identical semantics for key states, rotation, and deletion. One provider may automatically create new versions under a logical key; another may require creating a new key object and updating an alias. An HSM may require quorum for backups or disallow key export.

Adapters must abstract operations while preserving critical differences:

- Creating keys/versions and resolving immutable key references.
- Reading provider state and per-operation usability.
- Wrapping/unwrapping or re-encrypting per supported APIs.
- Whether rotation schedules are provider-managed or application-orchestrated.
- Replication, backup, restore, and quorum.
- Disable, pending deletion, cancellation, and destruction semantics.
- Quotas, throttling, timeouts, eventual consistency, and operation status.

Never assume an `Enabled` state means a key is permitted by business policy to encrypt new data. A provider may keep a key enabled to decrypt old data while application policy restricts it to unwrapping. Conversely, never assume providers retain all old versions indefinitely.

## 19. Emergency rotation and key compromise

Emergency rotation stems from an incident, not a routine schedule. When compromise is suspected, the first priority is containment and scoping; creating a new key is only one part of the response.

High-level workflow:

1. Receive incident and verify affected keys/credentials.
2. Restrict permissions, isolate workloads, or disable operations per incident commander decision.
3. Preserve audits, memory/host evidence, and dependency metadata for investigation.
4. Generate new keys through an approved emergency workflow.
5. Migrate workloads and data by impact; prioritize active data.
6. Revoke old credentials/keys where feasible and inspect all replicas/providers.
7. Assess affected ciphertexts, plaintext caches, wrapped DEKs, backups, and signatures.
8. Verify the old key sees no unauthorized continued use and archive evidence.

Never use the routine scheduler to delay response. Emergency triggers must have high priority, bypass maintenance windows only when incident policy permits, and retain full auditing. If raw key material is exposed, rotating a wrapping key alone may not suffice; strategy must account for the exposed key type and potentially decrypted data.

## 20. Failure handling and circuit breakers

Rotation can fail due to provider outages, quotas, policy denials, incompatible workloads, invalid backups, or incomplete dependency inventories.

| Failure | Suggested handling |
|---|---|
| KMS/HSM timeout | Query operation status before retrying; use backoff and idempotency |
| Throttling/quota | Lower concurrency, keep queued, and retry after cooldown |
| Permission denied | Stop and transition to `BLOCKED`; do not auto-request broader permissions |
| Unsupported algorithm/provider | `FAILED_FINAL` or require a new migration policy |
| Backup/recovery check fails | Do not retire old key; raise incident/remediation |
| Canary decrypt/sign fails | Stop rollout, keep old version, and investigate |
| Inventory/dependency mismatch | Stop destructive steps; reconcile data sources |
| Audit sink unavailable | Apply fail-closed policy or durable local buffer for sensitive operations |
| Scheduler outage | Recover from persistent state; do not blindly replay dispatched operations |

Circuit breakers can temporarily pause provider calls when error rates exceed thresholds. When a circuit opens, workflows must hold clear state and never mark completion. Once the provider recovers, reconciliation determines which operations succeeded before the outage.

## 21. Java: building a rotation plan from policy

The example below illustrates a planner identifying a due key version. It creates a plan in memory only; it does not call KMS/HSM, generate key material, or alter provider state.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

enum KeyLifecycleStatus {
    ENABLED, DISABLED, COMPROMISED, PENDING_DELETION, DESTROYED
}

record KeyRotationMetadata(
        String keyId,
        String keyVersion,
        String purpose,
        String owner,
        KeyLifecycleStatus status,
        boolean rotationEnabled,
        Instant activatedAt,
        Duration rotationInterval,
        Instant rotationDueAt,
        boolean emergencyHold) {}

record RotationPlan(
        String keyId,
        String sourceVersion,
        String purpose,
        Instant dueAt,
        Instant plannedAt,
        String reason) {}

final class RotationPlanner {
    private RotationPlanner() {}

    static Optional<RotationPlan> planIfDue(
            KeyRotationMetadata key,
            Instant now) {

        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(now, "now");

        if (isBlank(key.keyId()) || isBlank(key.keyVersion())
                || isBlank(key.purpose()) || isBlank(key.owner())
                || key.status() == null || key.rotationDueAt() == null) {
            throw new IllegalArgumentException("Incomplete key rotation metadata");
        }
        if (key.activatedAt() == null || key.rotationInterval() == null
                || key.rotationInterval().isZero()
                || key.rotationInterval().isNegative()
                || key.rotationDueAt().isBefore(key.activatedAt())) {
            throw new IllegalArgumentException("Invalid rotation schedule metadata");
        }

        if (!key.rotationEnabled()
                || key.status() != KeyLifecycleStatus.ENABLED
                || key.emergencyHold()
                || key.rotationDueAt().isAfter(now)) {
            return Optional.empty();
        }

        return Optional.of(new RotationPlan(
                key.keyId(),
                key.keyVersion(),
                key.purpose(),
                key.rotationDueAt(),
                now,
                "SCHEDULED_ROTATION_DUE"));
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

The planner fails fast when required metadata is missing and produces no plan for keys that are disabled, compromised, pending deletion, or under an emergency hold. `rotationInterval` and `activatedAt` are stored so the policy engine can compute `rotationDueAt`; this example takes the precomputed due date to separate policy calculation from scheduling. In production, verify `rotationDueAt` comes from a trusted source, validate owner/purpose/tenant, assign a stable `rotationRunId`, persist the plan, and use locks/CAS to prevent duplicate runs.

Java `record` requires Java 16 or later. For Java 8 or 11, replace with standard immutable classes. Never put key bytes into `KeyRotationMetadata` or `RotationPlan`; use key references and metadata only.

## 22. Auditing, metrics, and alerts

Every rotation run must be reconstructible from trigger to outcome. Audit events should store:

- `rotationRunId`, key ID/version, and purpose.
- Trigger type, due time, policy version, and rotation strategy.
- Actor/system, approval reference, and change/incident ID.
- State transitions, timestamps, provider operation IDs, and results.
- Batch/canary scope, processed object counts, and checkpoints.
- Verification results, remaining dependencies, and exceptions.
- Timestamp when old key moved to read-only/retired and approver.

Never record raw key material, DEKs, KEKs, passwords, tokens, or plaintext in audits. Use key references and correlation IDs.

Metrics to monitor:

- Counts of due, overdue, blocked, and failed keys.
- Rotation success rate and duration by provider/purpose.
- Queue depth, oldest due job, and scheduler lag.
- Retries, throttling, timeouts, provider errors, and circuit breaker states.
- Canary failures, rollout progress, and remaining dependencies on old keys.
- Percentage of key inventory with valid owner, purpose, due date, and recovery path.
- Exception counts, exception ages, and renewal count.

Alert when keys become overdue, rotation runs stall, audit events go missing, provider operations have ambiguous outcomes, or old keys still receive write operations post-cutover.

## 23. Testing the rotation scheduler

Testing must cover planner, state machine, concurrency, provider adapters, migration, and recovery.

| Test category | Scenario | Expected outcome |
|---|---|---|
| Due calculation | Before, at, and after `rotationDueAt` | Plan generated only when due per rules |
| Invalid metadata | Missing owner, purpose, key ID, or due time | Fail-fast and raise finding |
| Disabled/compromised key | Key not in an eligible state | No routine scheduled rotation generated |
| Duplicate trigger | Same event delivered multiple times | Single logical rotation run, no duplicate versions |
| Concurrent scheduler | Two instances discover same key | Lock/fencing/CAS prevents parallel execution |
| Provider timeout | Provider may have completed but response lost | Query operation status before retrying |
| Throttling | KMS/HSM quota exceeded | Backoff, reduce concurrency, and retain job |
| Missing approval | Key requires dual control | Transition to `AWAITING_APPROVAL`, do not invoke operation |
| Canary failure | New decrypt/sign errors | Halt rollout and maintain safe read path |
| Re-wrap retry | Worker reruns same batch | Idempotent, wrapped DEKs remain uncorrupted |
| Re-encryption race | Record updated concurrently | CAS/transaction prevents lost updates |
| Old key dependency | Backups/archives still require old version | Do not retire/destroy prematurely |
| Audit outage | Audit sink unreachable | Durable buffer or fail-closed per policy |
| Scheduler restart | Worker crashes mid-workflow | Resume from checkpoint, reconcile provider state |
| Emergency trigger | Key compromise during scheduled run | Incident priority and containment workflow triggered |

Beyond unit tests, rehearse rotation in integration environments with KMS/HSM sandboxes, backup restores, multi-region setups, and canary workloads. Never use real production keys in automated tests.

## 24. Common mistakes when automating rotation

| Mistake | Consequence | Control |
|---|---|---|
| Relying on cron without inventory | Keys outside the schedule get missed | Sync inventory and reconcile providers |
| Creating a new key and marking complete | Workloads keep using old key | Monitor rollout and verify real operations |
| Deleting old key right after rotation | Loss of ability to read backups/legacy data | Dependency clearance and retirement gates |
| Non-idempotent key creation retries | Unmanaged multiple key versions | Operation IDs, reconciliation, and stable run IDs |
| Rotating all keys simultaneously | KMS/HSM overload or service outages | Jitter, batching, rate limits, and priorities |
| Using one strategy for all key types | Wrongly rewrapping where re-encrypt or rekey is needed | Strategy per purpose and key type |
| Ignoring backup/DR | Unable to recover data after cutover | Restore tests and dependency inventory |
| Sharing broad admin credentials | Huge blast radius if scheduler compromised | Workload identity and least privilege |
| Lacking canary/verification | Bugs surface only after wide rollout | Staged rollout and negative tests |
| Confusing provider Enabled with write policy | Old key keeps encrypting new data | Separate provider state from application policy |
| Neglecting emergency triggers | Compromises wait on routine schedule | High-priority incident workflow |
| Not persisting audits/checkpoints | Unable to reconstruct state on failure | Durable state, audits, and reconciliation |

## 25. Rotation scheduler operational checklist

Before deploying the scheduler to production, confirm:

- [ ] Inventory contains key ID/version, owner, purpose, provider, and dependencies.
- [ ] Policy defines cryptoperiods, usage thresholds, rotation strategies, and due-time basis.
- [ ] Separate paths exist for scheduled triggers, event triggers, and emergency triggers.
- [ ] Scheduler uses UTC, synchronized clocks, and jitter rules respecting policy deadlines.
- [ ] Queues enforce priorities, rate limits, concurrency caps, and backpressure.
- [ ] Workflow has a durable state machine and checkpoints after transitions.
- [ ] Prechecks cover provider health, quotas, backups, dependencies, and approvals.
- [ ] Provider adapters respect KMS/HSM semantics and avoid unnecessary raw key exports.
- [ ] Stable run IDs, idempotency/reconciliation, and concurrency controls are in place.
- [ ] Canary, staged rollout, and workload/data verification exist.
- [ ] KEK rewrap, DEK re-encrypt, signing-key rekey, and credential rotation are distinct.
- [ ] Old keys remain available for read/unwrap/verify while dependencies exist.
- [ ] Retirement/destruction enforces dependency clearance, approvals, and recovery evidence.
- [ ] Scheduler and worker identities have least privilege; SoD covers sensitive actions.
- [ ] Audit records trigger, policy, transitions, provider operations, approvals, and outcomes.
- [ ] Metrics/alerts detect overdue jobs, blocked runs, retry loops, and stale-key writes.
- [ ] Runbooks exist for provider outages, scheduler restarts, rollbacks, and key compromise.
- [ ] Backup restores, multi-region failovers, and emergency rotations have been drilled.

A rotation scheduler turns cryptoperiods and policies into a repeatable, observable, and auditable workflow. A safe workflow knows which keys are due, why rotation is needed, which data depends on them, who approved, what the provider executed, and whether workloads transitioned cleanly. By combining accurate inventory, durable state machines, idempotency, phased rollouts, dependency clearance, and comprehensive auditing, organizations can automate rotation while preserving historical readability and incident recoverability.
