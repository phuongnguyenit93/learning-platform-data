# Automated key rotation

In the **Automation and Operations** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains how to automate the cryptographic key rotation process. Automated key rotation helps create new key versions on a schedule or upon an event, transition workloads to the new version, verify operations, and retire the old version according to policy. Automation reduces manual tasks and helps apply cryptoperiods consistently, but it is only safe when backed by inventory, dependency mapping, least privilege, pre/post checks, auditing, and error-handling mechanisms.

## 1. What is automated key rotation?

**Automated key rotation** is a process that uses a scheduler, workflow engine, KMS/HSM, or automation service to change key material or switch applications to a new key version without requiring an operator to perform each step manually.

A complete rotation workflow typically includes:

1. Identifying keys that are due or require rotation.
2. Checking status, owner, purpose, dependencies, and policy.
3. Creating new key material or a new key version.
4. Activating the new version for the appropriate operations.
5. Updating aliases, metadata, or consumer configurations if needed.
6. Testing encrypt/decrypt, wrap/unwrap, sign/verify, or the corresponding operation.
7. Monitoring consumers that have migrated and data that still depends on the old version.
8. Retiring or restricting the old version according to the retention policy.
9. Performing destruction only when no dependencies remain and retention requirements have been met.
10. Recording audit logs and sending outcome notifications.

Rotation is not simply creating a new key and deleting the old one. The system must ensure that encrypted data, historical signatures, backups, and consumers continue to function throughout the transition.

## 2. Why automate rotation?

Keys have a cryptoperiod and a risk level that depend on their purpose, algorithm, length, environment, and the volume of protected data. If rotation is entirely manual, organizations easily miss deadlines, execute inconsistently, or lack sufficient evidence.

Automation can:

- Perform rotation on schedule and reduce reliance on operator memory.
- Apply the same policy across many keys sharing the same purpose.
- Detect overdue keys or keys without an owner.
- Create new key versions and update references following a standardized workflow.
- Send alerts when rotation fails or consumers have not transitioned.
- Record the actor, trigger, version, and result for auditing.
- Coordinate rotation with deployment, backups, KMS/HSM, and inventory.

Automation can also amplify errors. A misconfigured policy can rotate thousands of keys, break decryption capability, or cause service outages. Therefore, the level of automation must match the impact level and recoverability of each key type.

## 3. Distinguishing automated rotation from automated re-encryption

Rotation and re-encryption are two distinct operations:

| Operation | What changes | Is it always required? |
|---|---|---|
| Key material rotation | Creates new key material/version under a logical key or key resource | Does not always require changing ciphertext |
| Key replacement | Creates a new key resource and switches applications/aliases to the new resource | Depends on architecture |
| Rewrap DEK | Re-wraps an existing DEK using a new KEK | Often needed when replacing a KEK resource or required by policy |
| Re-encrypt data | Decrypts data with the old key and encrypts with a new DEK | Needed when changing DEKs or required by policy |
| Signing key rollover | Switches the signer to a new private key and updates verifiers | Requires consumer coordination and token/signature expiration handling |
| Key destruction | Destroys key material and recoverable copies | Only when dependencies and retention have been handled |

Some KMS platforms manage multiple key material versions under a single logical key. In that case, new operations can use the current version, while decrypting old ciphertext automatically selects the old version. There is no need to re-encrypt all data solely because key material has been rotated.

If replacing with a new key resource, applications may have to rewrap DEKs or re-encrypt data. The workflow must understand the platform's semantics and the key type rather than assuming every rotation has the same consequences.

## 4. Which key types can be automatically rotated?

| Key type | Rotation objective | Post-version-creation work |
|---|---|---|
| KEK in KMS | Protects DEKs and key hierarchy | May require rewrapping DEKs, or keeping old versions to unwrap historical data |
| DEK | Encrypts application data | Re-encrypt data or create new object versions |
| HMAC/signing secret | Authenticates webhooks, APIs, or tokens | Distribute the new secret, overlap verification, and retire the old secret |
| Asymmetric signing key | Signs JWTs, documents, or artifacts | Publish the new public key, switch the signer, and retain the old public key for verification |
| TLS private key/certificate | Protects endpoints and authenticates peers | Issue new certificate, roll out to endpoints, and monitor client trust |
| Database encryption key | Encrypts stored data | Coordinate with database engine, replicas, and backups |
| Backup/recovery key | Protects backups and recovery procedures | Verify restore capability before retiring the old key |

Not every key should be automatically rotated on the same cycle. CA private keys, root keys, HSM security domain keys, or keys requiring a ceremony process may require approval and dual control. Automation can prepare records, check preconditions, and orchestrate execution steps while humans approve sensitive actions.

## 5. Triggers for automated rotation

Automation can start from several types of triggers:

- **Time-based:** the key reaches its cryptoperiod or rotation schedule.
- **Age-based:** the key has existed longer than the allowed duration.
- **Usage-based:** the operation count or volume of data used exceeds a policy threshold.
- **Event-based:** there is a change in algorithm, policy, provider, or dependent systems.
- **Incident-based:** key compromise is suspected or confirmed.
- **Compliance-based:** control requirements or audits detect a key failing the baseline.
- **Manual approved:** an operator requests rotation under an approved change record.

Triggers need clear rules, a consistent timezone, and a trusted time source. A simple cron schedule should not be used for all keys while ignoring dependencies, maintenance windows, and KMS/HSM service limits.

Scheduled rotation and emergency rotation require different workflows. Periodic rotation can have longer overlap and migration windows; compromise-driven rotation may require rapidly disabling the old key, revoking credentials, and accepting availability impact after assessment.

## 6. Building inventory and dependencies before automating

Automation is only safe when you know which data or services a key protects. Each key should have minimum metadata:

- Key ID, version, key type, and algorithm.
- Accountable owner and operations team.
- Purpose: encryption, signing, MAC, TLS, backup, or key wrapping.
- Environment, tenant, region, and classification.
- Creation date, cryptoperiod, status, and rotation schedule.
- KMS/HSM/provider and current policy.
- Dependent consumers, applications, jobs, endpoints, and backup systems.
- Data or ciphertext that still requires old key versions.
- RTO/RPO and retention/recovery requirements.

Do not automatically rotate keys that lack an owner, have an unclear purpose, or lack dependency mapping. First bring the key into the inventory, identify the accountable owner, and add recovery procedures.

Dependency mapping must include infrequently active consumers such as batch jobs, archives, disaster recovery, historical reporting, and offline backups. Inspecting only current traffic can miss data accessed only once every few months.

## 7. General automation architecture

An architecture typically includes the following components:

- **Policy/inventory:** identifies keys, owners, cryptoperiods, and dependencies.
- **Scheduler/event trigger:** detects due keys or receives compromise events.
- **Orchestrator:** coordinates the state machine and persists progress.
- **KMS/HSM:** creates, activates, wraps, unwraps, signs, or performs operations.
- **Consumer updater:** updates aliases, configurations, certificates, public keys, or wrapped DEKs.
- **Verifier:** tests operations and confirms consumers have transitioned.
- **Audit/event pipeline:** records events and emits notifications.
- **Monitoring/alerting:** tracks progress, errors, latency, and unresolved dependencies.

~~~mermaid
flowchart TD
    A[Key inventory + rotation policy] --> B[Scheduler / event trigger]
    B --> C[Preflight checks]
    C -->|Fail| X[Stop + alert + audit]
    C -->|Pass| D[Rotation orchestrator]
    D --> E[KMS / HSM create new version]
    E --> F[Activate or select new version]
    F --> G[Update consumers / rewrap / re-encrypt]
    G --> H[Verification]
    H -->|Fail| I[Recovery workflow + alert]
    H -->|Pass| J[Retire old version when safe]
    J --> K[Audit + inventory update]
~~~

The orchestrator must persist state durably. If the process restarts mid-way, the workflow must resume from the confirmed state instead of creating another new key version or repeating non-idempotent operations.

## 8. Preflight checks before rotating

Before creating a new version, automation should verify:

1. The key exists, with the right owner and environment.
2. The key is in a state that permits rotation.
3. No other rotation is currently running for the same logical key.
4. Policy allows the automation principal to perform the required actions.
5. The KMS/HSM endpoint, quota, and provider are operational.
6. The dependency inventory is complete and consumer owners are identified.
7. A backup/recovery path suitable for the key type exists.
8. Sufficient capacity, quota, and time exist for rewrap/re-encryption if needed.
9. Maintenance window and approvals satisfy policy.
10. The new version is compatible with algorithms, formats, and consumers.

If a critical condition fails, the workflow should stop before changing key state. Do not automatically bypass preflight checks just because rotation is overdue; exceptions require a separate incident or approval.

## 9. State-machine rotation workflow

Instead of a long stateless script executing consecutive commands, rotation should be modeled as a state machine:

| State | Meaning | Transition condition |
|---|---|---|
| Pending | Scheduled or request received | Time reached and preconditions met |
| Preflight | Checking inventory, policy, and dependencies | All mandatory preconditions pass |
| Creating | Requesting KMS/HSM to create a new version | Result and resource reference returned |
| Created | New version exists | Attributes and policy verified |
| Activating | Switching new version to be used for new operations | KMS confirms state |
| Migrating | Updating consumers, rewrapping, or re-encrypting | In-scope consumers complete |
| Verifying | Testing operations with the new version | Test results pass |
| Retiring | Restricting the old version as planned | No disallowed new operations remain |
| Completed | Rotation meets completion criteria | Audit and inventory updated |
| Failed/Paused | Error occurred or approval required | Clear recovery/approval provided |

Each state transition must record timestamp, actor, request ID, outcome, and errors. Do not update inventory to Completed when only a new version has been created.

## 10. Creating a new version and activating safely

The KMS/HSM may support native automatic rotation or APIs to create new key versions. You must determine the exact behavior:

- Does the logical key ID remain the same?
- Is the new version automatically active for encrypt/sign?
- How are decrypt/verify operations handled for old ciphertexts/signatures?
- Can a version be explicitly selected for operations?
- Can the old version be switched to decrypt-only or verify-only?
- Do aliases or consumer configurations need to be updated?

After creating the version, verify key type, algorithm, key size, purpose, policy, and state. Do not activate a version solely because the key creation API returned success.

If the system uses aliases, alias updates need concurrency control. A consumer might read an alias while it is switching; ensure in-flight requests do not mix metadata from the old version with the new version.

## 11. Consumer migration and overlap

Many applications need time to switch to a new key version. Some protocols support an overlap period:

- Signers start signing with the new key.
- Verifiers accept both the new and old keys for a limited time.
- Encryptors use the new key for new data.
- Decryptors continue supporting the old key for historical ciphertext.
- Endpoints deploy the new certificate while clients update trust/caches.

Overlap needs clear start time, end time, and retirement criteria. Do not keep the old key active for creating new data after cutover if policy requires using the new version.

The consumer updater should use controlled APIs/configurations, confirm the deployment version, and wait for health checks. Do not broadcast key material to consumers if they only need a key ID, public key, or permission to call the KMS.

## 12. KEK rotation in envelope encryption

In envelope encryption, a DEK encrypts data and a KEK protects the DEK. When rotating a KEK:

1. Create or activate the new KEK version.
2. Identify wrapped DEKs and metadata using the old KEK.
3. Check whether the KMS supports automatic version handling or requires rewrapping.
4. If rewrapping is needed, use the KMS/HSM to unwrap the DEK with granted permissions and rewrap it with the new KEK.
5. Atomically update the wrapped DEK metadata.
6. Test unwrapping the new DEK and decrypting sample data.
7. Monitor errors and operations still using the old version.
8. Retain the old KEK until all wrapped DEKs, backups, and replicas have been handled.

If the KMS automatically manages key material versions under a logical key, decrypting old ciphertext may automatically use the appropriate version. In that case, you do not need to rewrap every DEK simply because internal rotation occurred. Rely on the service's semantics.

Do not put plaintext DEKs into logs, queues, or events. If the application must hold a DEK in memory, limit permissions, lifetime, and the ability to generate heap dumps.

## 13. DEK rotation and data re-encryption

DEK rotation may require re-encrypting data because ciphertext usually depends directly on the old DEK. For large data volumes, the workflow needs to:

- List objects/records and their current DEK version.
- Partition into bounded batches with checkpoints.
- Read ciphertext, decrypt with the old DEK, and encrypt with the new DEK.
- Validate the tag/integrity before accepting plaintext.
- Write the new ciphertext and version metadata via a transaction or atomic object replacement.
- Verify checksums, record counts, and readability after migration.
- Retry failed objects without corrupting the original copy.
- Retain old data/keys for the approved rollback or recovery window.

Do not delete old ciphertext immediately when a single batch succeeds. You must verify all partitions, replicas, backups, archives, and consumers before retiring the old DEK. If data cannot be decrypted or the tag is invalid, halt the batch and investigate; do not overwrite the original with unverified results.

## 14. Signing key and certificate rotation

For asymmetric signing keys, automation typically creates a new key pair in the HSM/KMS and then updates public keys for verifiers:

1. Create a new private/public key pair.
2. Assign a new key ID or `kid`.
3. Update JWKS, certificates, or trust distribution.
4. Switch the signer to the new private key.
5. Confirm verifiers have loaded the new public key.
6. Monitor verification errors, caches, and still-valid tokens.
7. Retain the old public key for historical signatures/tokens for the required duration.
8. Disable/retire the old private key and destroy it when eligible.

For TLS certificate rotation, check hostname/SAN, chain, validity, EKU, key usage, endpoint rollout, and client trust. Merely creating a new certificate does not prove every endpoint is presenting the new certificate.

For HMAC signing secrets, both signer and verifier need the shared secret. Automation must distribute the new secret version through a secret manager or authenticated provisioning channel, with overlap and key IDs. Do not send secrets in events or logs.

## 15. Idempotency and handling duplicate runs

A scheduler may trigger the same workflow multiple times due to timeouts, retries, or multiple workers picking up the same job. Rotation operations are not always idempotent: calling create key multiple times can create unnecessary versions.

Countermeasures:

- Assign a unique `rotation_job_id` to each run.
- Use an idempotency token if supported by the KMS/HSM API.
- Persist workflow state durably.
- Use a distributed lock or lease mechanism per logical key.
- Check the current key state before creating a version.
- If a request times out, query status by request ID before retrying.
- Allow only one workflow to activate/switch aliases for the same key at a time.
- Consumers process events using event IDs and deduplication.

Locks need a lease/expiry so they are not held forever if a worker crashes. However, lease expiration alone is not enough to prove an old worker has stopped; updates require fencing tokens or generation checks to prevent an old worker from overwriting new state.

## 16. Retries, timeouts, and failure recovery

Not every error should be retried:

| Error category | Handling approach |
|---|---|
| Temporary throttle/quota | Retry with exponential backoff and jitter, bounded attempts |
| Network timeout, unknown whether operation completed | Query request/resource state before resending |
| Permission denied | Stop and alert; do not retry continuously |
| Invalid key state or policy conflict | Pause workflow, require investigation/approval |
| HSM/KMS outage | Retry according to health state and DR runbook; do not create keys out-of-band |
| Consumer migration failure | Keep old version available, retry consumers from checkpoint |
| Integrity/authentication failure | Halt processing of affected data and open an incident if needed |
| Audit/event publication failure | Recover delivery from outbox/source log; do not start a new rotation just to re-emit an event |

The workflow must separate the rotation operation outcome from the event publication outcome. A key may have rotated successfully while the event bus is temporarily down. In that case, replay the event from an audit log/outbox with a stable identifier rather than rotating again.

## 17. Rollback and recoverability

Rotation does not always have a rollback in the sense of returning the system to the old key. If the new version has already encrypted data or created signatures, reverting to the old version may not resolve dependencies and can complicate state further.

Recovery design requires:

- Keeping the old version in decrypt-only/verify-only state when appropriate.
- Not destroying the old key before migration and retention are complete.
- Having checkpoints and data copies to recover batch re-encryption.
- Using atomic updates for aliases or wrapped DEK metadata.
- Being able to switch the signer back to the old key during overlap if the old key is uncompromised and policy permits.
- If the old key is compromised, never re-enabling it just to roll back; transition to incident response instead.
- Documenting rollback conditions, approvers, and time limits.

For already re-encrypted data, recovery may require restoring pre-migration ciphertext/metadata and the corresponding key version. Therefore, test the restore path before starting a large batch.

## 18. Emergency rotation due to compromise

Scheduled rotation and compromise-driven rotation have different goals. When a key is exposed, creating a new version alone is insufficient because an attacker may continue using the old key or already possess a copy of the key material.

An emergency workflow may:

1. Confirm the affected key ID/version and scope.
2. Disable or revoke operations on the old key according to incident policy.
3. Revoke potentially exposed credentials, grants, and sessions.
4. Create a new key in a verified protection domain.
5. Update consumers and policies to use only the new key.
6. Assess data, ciphertexts, signatures, tokens, and backups that depended on the old key.
7. Re-encrypt, rewrap, or reissue credentials/certificates as needed.
8. Monitor continued operations targeting the old key.
9. Preserve audit logs and evidence for investigation.

Do not keep an overlap with a compromised key out of scheduled-rotation habit. If historical signatures must be verified or historical data decrypted, create a restricted, approved, and separately monitored access path; do not allow the old key to continue signing or encrypting new data.

## 19. Permissions for rotation automation

The automation service needs enough permissions to complete the workflow, but should not have full KMS administrative privileges.

A permission set may include:

- Reading key metadata and status within assigned scope.
- Creating versions or requesting native rotation for permitted keys.
- Activating versions or updating aliases according to policy.
- Invoking operations required for rewrapping/verification.
- Reading audit status and emitting events.
- Updating inventory/workflow state.

Permissions that should be separated or denied by default:

- Exporting raw key material.
- Modifying key policies or granting permissions to itself.
- Deleting keys or scheduling destruction.
- Accessing all tenants/environments.
- Decrypting business data outside rotation scope.
- Disabling auditing or altering retention.

For sensitive operations, use approval/dual control or human-in-the-loop. Automation credentials should be short-lived workload identities, not static access keys embedded in scripts.

## 20. Monitoring and alerting

Track both progress and actual outcomes:

| Metric/event | Meaning |
|---|---|
| Keys due for rotation | Number of keys due or overdue |
| Rotation success/failure | Rate of completed and failed workflows |
| Rotation duration | Time from trigger to activation/completion |
| Consumer migration lag | Delay in consumers switching to the new version |
| Old-version operation count | Operations still using the old version |
| Rewrap/re-encryption progress | DEKs/objects processed and remaining |
| Decrypt/sign failure rate | Errors occurring after cutover |
| Retry and throttle count | Signs of quota limits or service instability |
| Missing audit/event count | Rotations without evidence or failed event pipeline |
| Key age/cryptoperiod drift | Keys exceeding policy limits |

Alerts should fire when production rotation fails, keys become overdue, consumers fail to transition within deadline, old operations continue after retirement, or an unapproved rotation occurs. Each alert needs an owner, severity, runbook, and closing criteria.

Dashboards should group by purpose, environment, owner, and criticality. Do not display only the count of successful rotations; highlight incomplete dependencies and old key versions still in use.

## 21. Audit and events for automated rotation

Each workflow needs to record:

- Rotation job ID and event ID.
- Key ID, logical key ID, and old/new versions if provided by the source.
- Trigger, policy version, and cryptoperiod.
- Actor/workload identity and approval reference.
- Timestamps for each state transition.
- KMS/HSM request ID and result.
- Updated consumers, verified operations, and test results.
- Errors, retries, pause/resume, and recovery actions.
- Retire/disable/destroy timestamps if executed.

A success event must only be emitted when defined success criteria are met. If only a new version was created and consumers have not yet migrated, emit a separate event such as `key.version.created` or `rotation.phase.completed`, rather than claiming the entire workflow is complete.

Audits must not log key bytes, passwords, secrets, plaintext, or wrapped key material. Logs must be protected from tampering, and audit administration permissions should be separated from rotation automation permissions.

## 22. Rotation scheduling and load coordination

If thousands of keys become due simultaneously, the scheduler can create load spikes on the KMS/HSM, consumers, and event pipeline.

Coordination techniques:

- Jitter execution times within a policy-approved window.
- Limit concurrency by account, region, HSM partition, and key purpose.
- Batch by owner or dependency group.
- Prioritize key criticality and overdue keys.
- Avoid rotating keys sharing the same dependency simultaneously if it could disrupt service.
- Monitor quotas and throttling before increasing concurrency.
- Provide a pause switch to halt new workflows during an incident.

Jitter must not push past the maximum cryptoperiod or compliance deadline. For critical keys, use an approved schedule with prioritization rather than purely random timing.

## 23. Example rotation policy configuration

The YAML example below illustrates a logical policy for a KEK used in production:

~~~yaml
rotation_policy:
  name: orders-kek-production
  key_id: orders-kek-prod
  purpose: envelope-encryption
  environment: production
  rotation:
    mode: scheduled
    cryptoperiod_days: 180
    jitter_window_hours: 24
    max_concurrent_jobs: 1
  preconditions:
    owner_required: true
    dependency_inventory_required: true
    recovery_test_required: true
    approval_required: true
  workflow:
    create_new_version: true
    activate_after_validation: true
    rewrap_required: provider_dependent
    verify_decrypt: true
    retain_old_version_days: policy_defined
    destroy_old_version_automatically: false
  controls:
    default_deny: true
    export_allowed: false
    audit_required: true
    alert_on_failure: true
~~~

This is a modeling example, not a schema used directly by a specific KMS. Cryptoperiod and retention must be based on organizational policy, applicable standards, and risk analysis. In particular, do not enable automatic destruction without dependency proof and appropriate approval.

## 24. Example pseudo-workflow

Orchestration logic can be expressed as follows:

~~~text
job = load_rotation_job(rotation_job_id)
if job.state == COMPLETED:
    return existing_result

acquire_lock(job.logical_key_id, fencing_token)
try:
    assert_owner_and_policy(job)
    assert_no_conflicting_rotation(job)
    assert_recovery_and_dependency_ready(job)

    if not job.new_version_id:
        job.new_version_id = create_or_find_version(
            idempotency_token=job.rotation_job_id
        )
        persist(job, state=CREATED)

    validate_key_attributes(job.new_version_id)
    activate_version_if_policy_allows(job)
    persist(job, state=ACTIVATED)

    migrate_consumers_or_rewrap_if_required(job)
    verify_crypto_operations(job)
    verify_consumer_adoption(job)
    persist(job, state=VERIFIED)

    retire_old_version_when_safe(job)
    publish_completion_event_once(job)
    update_inventory(job, state=COMPLETED)
finally:
    release_lock_if_owned(job.logical_key_id, fencing_token)
~~~

This pseudo-workflow highlights saving checkpoints and looking up a created version after a timeout. Real implementations must handle crashes between steps, transaction boundaries, API idempotency, permissions, and KMS/HSM state. Do not treat `try/finally` as a guarantee that all operations are rolled back if the process or host terminates abruptly.

## 25. Testing automation before production

Before enabling automated rotation for production keys, test:

- Triggering exactly due keys and skipping keys not yet due.
- Default deny when owner, purpose, approval, or dependencies are missing.
- Only one workflow running for the same logical key.
- Timeout after KMS creates a version but before saving the response.
- Event publication failure after rotation has completed.
- Consumers receiving duplicate or out-of-order events.
- Consumers incompatible with the new algorithm/key version.
- Rewrap or re-encryption failing mid-batch.
- KMS/HSM throttling, outage, or revoked permissions.
- Restoring data and decrypting with the retained version.
- Retirement not occurring while dependencies remain.
- Compromise rotation path disabling the old key per incident policy.

Run a dry-run to display affected keys, dependencies, actions, timing, and required approvals. A dry-run does not replace actual tests on test keys and test data.

## 26. Common mistakes

- **Only creating a new key version and marking Completed:** consumers and data may not have migrated yet.
- **Equating rotation with re-encryption:** ciphertext may still depend on the old key.
- **Not checking inventory/dependencies:** missing backups, archives, or batch jobs.
- **No idempotency:** retries create multiple key versions.
- **No concurrency locking:** two workflows simultaneously activate or switch aliases.
- **Blindly retrying on timeout:** an operation that already succeeded gets repeated.
- **Deleting the old key immediately:** historical data may lose decryptability.
- **Re-enabling a compromised key to roll back:** restores the attack path.
- **Giving automation broad admin privileges:** a single script bug can impact all keys.
- **Not limiting concurrency:** causes KMS/HSM throttling or outages.
- **Emitting success events too early:** monitoring and consumers misread the state.
- **No pause/kill switch:** errors spread before an operator can intervene.
- **Not testing restore:** rotation succeeds while recovery fails.
- **Not tracking old consumers:** the old version continues being used unexpectedly.

## 27. Automated key rotation implementation checklist

- [ ] Keys have owners, purposes, criticality, and complete inventory.
- [ ] Cryptoperiods and triggers are defined by policy.
- [ ] Native rotation vs. key-resource replacement workflow is determined.
- [ ] KMS/HSM version semantics and old-data decryption behavior are understood.
- [ ] Dependencies include applications, batches, backups, archives, and DR.
- [ ] Preflight checks policy, approval, quota, recovery, and key state.
- [ ] Workflow has a state machine and durable checkpoints.
- [ ] Idempotency tokens, locks/leases, and fencing are present where needed.
- [ ] Retries classify errors, use backoff, have bounds, and verify state after timeouts.
- [ ] Consumer migration, overlap, and verification have completion criteria.
- [ ] Rewrap/re-encryption has checkpoints, integrity checks, and a recovery path.
- [ ] Old versions are retired/destroyed only after dependency and retention checks.
- [ ] Rotation automation uses workload identity and least privilege.
- [ ] Approval/dual control exists for critical keys and operations.
- [ ] Audit logs actor, trigger, versions, state transitions, and outcomes.
- [ ] Monitoring tracks failures, overdue keys, lag, old-version usage, and event delivery.
- [ ] Pause switch, incident workflow, and clear runbooks are in place.
- [ ] Dry-runs, failure-mode tests, and restore drills have been performed.

Automated key rotation helps organizations enforce cryptoperiods consistently and reduce manual errors, but it is only complete when the new version is used properly, consumers have transitioned, and historical decryption/verification remains assured. Workflows require complete inventory and dependencies, preflight checks, a state machine, idempotency, controlled retries, auditing, and monitoring. Old versions may only be retired or destroyed after proof that no dependencies remain; for compromised keys, incident response must be used rather than blind rollback.
