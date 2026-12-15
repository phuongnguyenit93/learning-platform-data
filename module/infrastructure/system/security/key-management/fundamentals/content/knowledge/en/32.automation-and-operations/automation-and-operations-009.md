# Rotation failure handling

In the **Automation and Operations** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains how to handle failures in the cryptographic key rotation workflow. Rotation can fail before creating a new key version, after the KMS/HSM creates the version, while migrating consumers, during data rewrapping/re-encryption, or when emitting audit events. Handling must rely on actual key and data state, distinguish transient errors from non-retryable ones, preserve decryptability, and avoid re-enabling compromised keys.

## 1. What is rotation failure handling?

**Rotation failure handling** is the set of mechanisms to detect, classify, isolate, recover from, and record errors occurring during key rotation. The objective is to bring the workflow to a safe state, keep data readable, and avoid introducing additional risk when automation retries or operators intervene.

A rotation workflow can span multiple systems: scheduler, orchestrator, KMS/HSM, secret manager, consumer updater, database, event bus, audit pipeline, and applications. A failure at any step can leave state inconsistent across components.

Failure handling must answer:

- Which steps completed and which did not?
- Did the KMS/HSM create or activate the new key version?
- Have any consumers used the new version to create ciphertexts or signatures?
- Was data partially re-wrapped or re-encrypted?
- Is the old version still needed to decrypt or verify?
- Can it be safely retried, or must it stop for investigation?
- Is forward recovery, compensation, or incident response needed?
- Who is accountable and what audit evidence must be retained?

Never mark a rotation Completed simply because a request was sent or a new key version was created. Completion state must reflect the defined criteria for the specific key type and workflow.

## 2. Why can rotation fail?

Common causes include:

- KMS/HSM unavailable, throttled, or out of quota.
- Network timeouts leaving the client uncertain whether the operation completed.
- Principal lacking permission to create, activate, wrap, unwrap, or update aliases.
- Key disabled, pending deletion, or in a state disallowing rotation.
- Provider not supporting the new algorithm, key size, or parameters.
- Consumers missing new configuration, public keys, or secret versions.
- Rewrap/re-encryption failing mid-batch.
- Database or object storage failing to update metadata atomically.
- Event bus, audit sink, or inventory service experiencing disruptions.
- Concurrent workflows, duplicate retries, or stale workers overwriting new state.
- Key compromise, failed data integrity checks, or missed dependencies discovered.

Not every failure shares the same handling. Temporary throttling can be retried; permission denied typically requires fixing policies; authentication tag failures require halting data processing; key compromise requires incident response. Using a single generic retry loop for every failure can make matters worse.

## 3. Core principles

1. **Preserve recoverability:** keep key versions and data necessary to continue decrypting/verifying.
2. **Know the actual state:** verify KMS/HSM and consumer states before taking the next step.
3. **Retry only when safe:** retry only transient failures or operations with clear idempotency.
4. **Prefer forward recovery:** fix the root cause and continue when state changes cannot be safely reversed.
5. **Never revive a compromised key:** never re-enable an exposed key solely to restore availability.
6. **Keep original data until verified:** never overwrite original ciphertexts before new data is verified.
7. **Audit every transition:** record actor, request, key version, state, decision, and outcome.
8. **Limit blast radius:** pause workflows per key or dependency group instead of halting or modifying the whole system unnecessarily.

Failure handling requires clear owners, runbooks, and termination criteria. A workflow left in Paused or NeedsReview is better than reporting success while data remains unverified.

## 4. Classifying errors by retryability

| Error category | Examples | Initial handling approach |
|---|---|---|
| Transient | Throttling, service unavailable, network reset | Retry with backoff after confirming operation safety |
| Ambiguous outcome | Timeout after sending create/activate request | Query status by request ID/idempotency token before retrying |
| Permanent configuration | Wrong algorithm, parameters, provider, or format | Stop workflow, fix configuration, and review |
| Authorization | Permission denied, expired grant | Stop; inspect principal, policy, and approval |
| Invalid state | Key disabled, pending deletion, or invalid version | Pause; verify key state and dependencies |
| Data integrity | Invalid AEAD tag, checksum mismatch, invalid signature | Halt data processing; investigate source and original copy |
| Consumer incompatibility | Workload does not support new version/algorithm | Retain readability of old version; update consumers |
| Operational dependency | Event bus, inventory, or audit sink error | Decouple rotation failure from notification/recording failure |
| Security incident | Key compromise or unauthorized actor | Isolate, revoke/disable per incident policy, and investigate |
| Irrecoverable loss | Only copy of key material destroyed or backups lost | Trigger data-loss incident; do not assume key can be recreated |

Classification must rely on error codes and authoritative state. For example, a network timeout does not prove the KMS operation failed; a 403 response is not a transient error to retry continuously.

## 5. State machine and error states

Rotation should be coordinated by a durable state machine rather than relying solely on a running script process:

| State | Meaning | Handling on error |
|---|---|---|
| Pending | Job scheduled | Can be cancelled or rescheduled prior to side effects |
| Preflight | Checking policy, inventory, and dependencies | Stop if prerequisites are missing |
| Creating | Sending version creation request | On ambiguous outcome, query request/resource |
| Created | New version exists | Keep version inactive if investigation is needed |
| Activating | Switching new version for new operations | Verify current version before retrying |
| Migrating | Switching consumers, rewrapping, or re-encrypting | Pause at checkpoint; keep old version |
| Verifying | Testing operations and data | Do not retire old version until verification passes |
| Retiring | Restricting old version | Verify dependencies and actual state |
| Completed | Success criteria satisfied | Update inventory and audit |
| Paused/NeedsReview | Awaiting investigation or approval | Resume only after explicit decision |
| Failed | Cannot continue under current workflow | Record cause, side effects, and recovery plan |

State must reflect confirmed truth. If the KMS created a version but the worker crashed before saving the response, the job must not revert to Pending and create another key. It must query by idempotency token, request ID, or metadata attached to the operation.

## 6. Timeouts and uncertain outcomes

This is a common source of duplicate failures: automation sends a create-key-version request, the KMS succeeds, but the response is lost in transit. The client sees only a timeout.

Safe procedure:

1. Record rotation job ID, idempotency token, request ID, and key ID.
2. Do not immediately send a new create request.
3. Query operation or resource status using the saved reference.
4. Check whether the new version exists, belongs to the right key, and what state it is in.
5. If already created, continue from the Created state.
6. If the source confirms it was not created, retry per policy.
7. If indeterminate, move to NeedsReview or invoke a reconciliation procedure.

If the API supports idempotency tokens, use a stable token for the same logical operation. Do not generate a new token on every retry, as that can cause the KMS to treat the retry as a distinct operation.

Never rely solely on names or approximate timestamps to conclude a version resulted from a job. Use request references, controlled tags/metadata, or platform-supported audit sources.

## 7. Retries, backoff, and bounds

Retries are appropriate only for transient errors or operations whose state can be safely determined. A standard strategy uses:

- Exponential backoff to widen intervals between attempts.
- Jitter to prevent multiple workers from retrying simultaneously.
- Caps on attempt count and total duration.
- Honoring `Retry-After` or quota responses if provided by the service.
- Circuit breakers when dependencies fail persistently.
- Halting retries on permission, invalid state, policy conflict, or integrity errors.
- Routing jobs to a manual review queue once the retry budget is exhausted.

Pseudo-logic example:

~~~text
for attempt in bounded_retry_budget:
    result = call_operation()

    if result.success:
        persist_confirmed_state()
        break

    if result.outcome_is_ambiguous:
        state = query_operation_by_idempotency_reference()
        if state.is_completed:
            persist_confirmed_state()
            break
        if state.is_unknown:
            pause_for_reconciliation()
            break

    if result.is_permanent_or_security_error:
        pause_and_alert()
        break

    wait(exponential_backoff_with_jitter(attempt))
else:
    move_to_manual_review()
~~~

This is illustrative logic. Retry durations must fit SLAs, KMS/HSM quotas, and key criticality. Never let infinite retry loops hold locks, generate load, or mask an incident.

## 8. Idempotency, locks, and fencing

Multiple workflows can run concurrently due to duplicate triggers, redelivered messages, or worker retries. If two workflows rotate one logical key simultaneously, they may create multiple versions, flip aliases back and forth, or write metadata out of order.

Countermeasures:

- A unique rotation job ID per logical rotation run.
- Stable idempotency tokens for supporting APIs.
- Distributed locks/leases scoped per logical key.
- Fencing tokens or generation numbers so stale workers cannot overwrite newer state.
- Persist checkpoints after each confirmed side effect.
- Deduplicate events by event ID.
- Use compare-and-set/version checks when updating aliases or metadata.

Locks only reduce concurrent execution; they do not prove an old worker stopped after its lease expired. Every critical update should verify the current fencing token or generation. Never allow a stale worker to activate a version after workflow ownership moved to a new worker.

## 9. Failures when creating a new key version

### Preflight failure

If owner, policy, approval, quota, or dependencies fail checks, stop before calling the KMS/HSM. Record the reason and assign to the owner. Never bypass conditions automatically just to keep the rotation schedule.

### KMS/HSM rejects key creation

Check principal, key policy, service quotas, algorithm, key size, HSM partition, and resource state. Permission denied or invalid parameter errors should not be continuously retried.

### Version created with wrong attributes

Do not activate. Check key type, algorithm, size, purpose, origin, extractability, and policy. If the version fails requirements, isolate it via platform mechanisms and open a change/incident to resolve; never use it merely because it exists.

### Version created but response lost

Query using request/idempotency reference and resume from the confirmed state. Never create a second version just to get a fresh response.

## 10. Failures during activation or alias switching

Activation can fail due to key state, policy, concurrency, or API outages. If it is unclear whether activation occurred:

1. Read the current primary/active version from an authoritative source.
2. Reconcile audit events and request IDs.
3. Inspect actual aliases or routing.
4. Identify which consumers have already started using the new version.
5. Resend activation only when state and API semantics allow.

If the alias already switched while inventory did not update, reconcile from current state and the audit source. Never revert an alias to the old version just to match stale inventory.

If some consumers read the old alias during cutover, identify in-flight requests, recorded metadata, and whether ciphertexts were produced under the old or new version. Retaining both versions may be required for decryption during transition.

## 11. Failures in consumer migration

Consumers may miss new configurations, cache old key IDs, fail to fetch new public keys, or lack support for the new algorithm/version.

Handling:

- Identify the consumer list via inventory and telemetry.
- Halt retirement of the old version while valid consumers still need it.
- Check rollouts, secret manager refreshes, JWKS caches, certificate chains, and provider support.
- Update consumer groups via canary or batches.
- Verify health checks and real operations after updates.
- Monitor stale consumers still sending requests post-cutover.
- Never distribute raw secrets/key material if consumers only need key IDs or public keys.

If a consumer cannot upgrade on time, the owner must decide on a compatibility plan or time-bounded exception. Never leave overlap open indefinitely.

## 12. Failures in KEK rotation and rewrapping

During KEK rotation, errors can occur while unwrapping DEKs with the old KEK or wrapping DEKs with the new KEK.

| Scenario | Handling approach |
|---|---|
| KMS cannot unwrap old DEK | Verify key version, encryption context, permissions, and ciphertext integrity |
| Wrap with new KEK fails | Keep old wrapped DEK; check key state, quotas, and policy |
| Rewrap succeeds but metadata un-updated | Look up result, update metadata via transaction/idempotency |
| Metadata updated but event failed | Replay event from outbox/audit; do not re-wrap again |
| Subset of DEKs rewrapped | Persist per-DEK checkpoints; continue remainder after verification |
| Backups not rewrapped | Retain old KEK per retention or process backups as planned |

Never delete the old KEK while wrapped DEKs, backups, or archives need it. If the KMS supports native key material versioning and selects old versions automatically on unwrap, understand exact semantics before launching bulk rewrapping.

## 13. Failures in DEK rotation and re-encryption

Re-encryption can run across millions of objects. A batch may fail after part of the data has migrated.

Safe design requires:

- Per-object/record checkpoints, not just total batch counters.
- Writing version metadata alongside ciphertext in an atomic operation.
- Retaining original ciphertexts until new ciphertexts are verified.
- Verifying AEAD tags or integrity before accepting plaintext.
- Recording succeeded, failed, and in-progress objects.
- Retrying only failed objects, avoiding re-encrypting completed ones.
- Capping concurrency and protecting the KMS/HSM from overload.
- Inspecting replicas, backups, archives, and concurrently updated data.

If new ciphertext is written while key version metadata is not updated, applications may fail to decrypt. If metadata updates before ciphertext, applications may pick the wrong key. Use transactions, atomic renames/object replacements, or versioned manifests to guarantee ciphertext/metadata pairs stay consistent.

If a tag is invalid, checksum mismatches, or plaintext fails business checks, halt on that object and keep the original copy intact. Never ignore authentication failures or overwrite originals with unverified plaintext.

## 14. Failures in signing key or certificate rotation

For asymmetric signing keys, common errors include verifiers missing the new public key, unrefreshed JWKS caches, undeployed certificate chains, or signers switching keys before consumers are ready.

Handling:

- Verify key ID/`kid` and the corresponding public key.
- Check JWKS publication, `cache-control`, cache refresh, and issuer configuration.
- Check certificate chain, SAN, validity, EKU, key usage, and trust stores.
- Retain old public keys/certificates while valid signatures/tokens still exist.
- Switch signers via canary and verify new tokens/signatures.
- Never use an old private key for new signing if the key was compromised.

For HMAC signing secrets, distribution errors can leave signer and verifier on different versions. Use key ID/version, time-bounded overlap, and provisioning audits. If the old secret is exposed, do not maintain routine overlap; switch to incident response.

## 15. Audit or event publication failures

The rotation operation and event publication are two separate outcomes. The KMS may rotate successfully while the event bus or SIEM misses the notification.

Handling procedure:

1. Check KMS/HSM current state and native audit logs.
2. Determine whether the rotation operation completed.
3. If complete, retain the confirmed rotation state.
4. Replay the notification from a transactional outbox or audit source with a stable event ID.
5. Deduplicate at consumers.
6. Monitor event ingestion and acknowledgements.

Never rerun rotation just because event publishing failed. If the audit sink is a mandatory control for sensitive operations, policy may require pausing subsequent operations until auditing recovers. If local buffering is allowed, the buffer must be durable, protected, and monitored for capacity alerts.

Never put secrets, raw key bytes, plaintext, or wrapped key material into events to "help debug." Use request IDs, key IDs, versions, error categories, and correlation IDs.

## 16. KMS/HSM outages and quota exhaustion

When the KMS/HSM is unavailable:

- Pause new rotations if key states cannot be verified.
- Never create keys outside the KMS/HSM or switch to an unapproved provider to bypass errors.
- Use health checks, circuit breakers, and bounded retries.
- Inspect endpoints, regions, networks, partitions, sessions, and quotas.
- If a DR region/cluster exists, fail over only per tested runbooks.
- Verify replicas and key version mappings before resuming.
- Notify owners of keys nearing expiration if the outage persists.

Quota exhaustion can stem from overly concurrent rotation jobs, oversized rewrap batches, or retry storms. Lower concurrency, apply backpressure, split batches, and prioritize by key criticality. Do not raise quotas or privileges arbitrarily without understanding the root cause.

A break-glass identity cannot fix a KMS/HSM service outage if endpoints and hardware are down. Resilience requires availability architecture, replicas, backups, and dedicated vendor/DR procedures.

## 17. Permission denied and policy conflicts

When the KMS/HSM denies an operation:

1. Verify the actual principal/workload identity.
2. Inspect key policies, IAM policies, grants, permission boundaries, and organization guardrails.
3. Check key state and whether the action is permitted.
4. Verify context, tenant, environment, and purpose.
5. Check for expired credentials or broken workload identity bindings.
6. Record the policy decision and request ID.

Never auto-grant admin or wildcard permissions just to unblock the workflow. If a policy change is needed, open a separate change/approval and grant only minimum actions. If the error is a policy conflict, pause the job to avoid a loop of denied requests.

## 18. Key compromise during rotation

Compromise is a security incident, not an ordinary technical failure. If a key is exposed or there is evidence of unauthorized principal usage:

1. Open an incident and identify the key ID/version, owner, purpose, and impact scope.
2. Revoke related credentials/grants and disable/revoke operations per incident policy.
3. Do not keep overlap with the compromised key for operations creating new data.
4. Create a new key within a verified protection domain.
5. Switch consumers and policies to the new key.
6. Assess ciphertexts, DEKs, signatures, tokens, certificates, and backups depending on the old key.
7. Re-encrypt, re-wrap, reissue tokens/certificates, or require fresh credentials as needed.
8. Monitor continued operations targeting the old key.
9. Preserve audit evidence and investigate the leak path.

If historical data must be decrypted or verified, you may need a restricted access path for the old key under explicit approval and monitoring. That does not mean permitting the old key to continue encrypting or signing new data.

## 19. Loss of key material or accidental destruction

If the sole copy of key material is destroyed or lost without valid backups/replicas, no algorithm can reconstruct the original random key from ciphertext. This can be an irrecoverable data loss incident.

When key loss is suspected:

- Halt operations that might overwrite metadata or delete remaining copies.
- Determine key ID/version and destruction status from audit sources.
- Inspect backups, replicas, HSM clusters, recovery domains, and approved escrows.
- Verify backups actually contain the corresponding key material and can be restored.
- Never create a new key with the same name and assume old ciphertexts will decrypt.
- Open an incident, assess data scope, and notify per organizational procedures.

If a key is scheduled for deletion but still inside the grace period, cancel deletion only per policy and appropriate approvals after confirming root cause. Never treat cancelling deletion as the default fix when a key was compromised.

## 20. Rollback or forward recovery?

Not every rotation step can be safely reversed. Once a new version has encrypted data or generated signatures, reverting to the old version may leave dependencies unresolved.

| Situation | Typically appropriate action |
|---|---|
| Preflight fails, no side effects | Fix conditions and rerun or cancel job |
| New version created but not activated | Leave unused; validate or isolate per policy |
| Activation occurred, no consumer used new version | Can revert per procedure if old key is safe and KMS supports it |
| Some consumers used new version | Usually prefer forward recovery and keep reading both versions |
| Partial re-encryption | Resume from checkpoint or recover individual objects; never delete originals |
| Event publication failed | Replay event; do not reverse rotation |
| Old key compromised | Incident response; never roll back to re-enable old key |
| Old key destroyed | Recover only if valid backup/replica exists; otherwise may be irrecoverable |

Forward recovery means fixing the root cause and continuing from the confirmed state. Compensation is a new action moving the system toward a safer business state; it does not necessarily invert cryptographic side effects. For example, if an alias switched and new data was encrypted under the new version, you can keep both versions readable and continue migration instead of trying to reverse every record.

Every rollback/compensation decision must weigh key compromise status, newly created data, backups, consumers, and policies.

## 21. Pause, quarantine, and kill switches

Automation needs safe stopping mechanisms:

- Pause a specific rotation job.
- Pause jobs belonging to a key family or dependency group.
- Pause the scheduler from creating new jobs.
- Block activation/alias switches during an incident.
- Quarantine unverified new versions.
- Stop batch re-encryption while preserving checkpoints.
- Prevent destruction while incidents or dependency reviews are open.

Kill switches must have owners, usage permissions, audits, and resume procedures. Avoid a single kill switch that halts all KMS operations needed to handle an incident. For instance, pause routine rotations while still allowing disabling a compromised key under the emergency runbook.

## 22. Observability and alerting for failure handling

Track both technical failures and progress metrics:

| Metric/event | Meaning |
|---|---|
| Rotation failure rate | Percentage of failed jobs by key purpose and environment |
| Jobs in Paused/NeedsReview | Workflows awaiting operator handling |
| Ambiguous operation count | Timed-out requests with unresolved outcomes |
| Retry count and age | Attempt counts and how long jobs are delayed |
| KMS/HSM throttle/error rate | Quota and service health |
| Consumer migration lag | Consumers not yet switched to new version |
| Rewrap/re-encryption backlog | Unprocessed DEKs/objects remaining |
| Old-version operation count | Operations still using old key version |
| Integrity verification failures | Invalid tags, checksums, or signatures |
| Missing audit/event count | Operations lacking evidence or dropped events |
| Key overdue duration | How long keys have exceeded their cryptoperiod |

Alerts should distinguish:

- **Critical:** key compromise, unauthorized rotation, key loss, or integrity failures impacting critical data.
- **High:** production rotation failure, stuck consumer migration, sharp spike in decrypt/sign failures.
- **Medium:** retries exceeding threshold, delayed events, overdue keys still within grace period.
- **Informational:** intentional job pause, transient retry recovered, or rotation completed.

Each alert needs an owner, runbook, severity, correlation ID, and closing criteria. Avoid unbounded repeat alerts; use deduplication and time-based escalation.

## 23. Audit records for rotation failures

A failure record should capture:

- Rotation job ID and event ID.
- Key ID, logical key ID, and involved versions.
- Actor/workload identity and trigger.
- State before failure and state after verification.
- KMS/HSM operation/request ID.
- Error category, code, retryability, and timestamp.
- Confirmed or indeterminate side effects.
- Impacted consumer/data scope.
- Retry, pause, compensation, or recovery actions.
- Approval, incident/change reference, and accountable person.
- Final outcome and closure timestamp.

Never log key material, secrets, passwords, plaintext, or wrapped key bytes. Logs must be tamper-protected and stored under appropriate retention. If outcomes remain undetermined, record ambiguous state explicitly rather than guessing failed or succeeded.

## 24. Rotation failure handling runbook

A general runbook:

1. **Stop unsafe progression:** pause steps that could cause further side effects.
2. **Declare/triage:** determine severity, key owner, service, and incident/change ID.
3. **Read authoritative state:** query KMS/HSM, key inventory, and audit sources.
4. **Map side effects:** identify created/activated versions, switched consumers, and converted data.
5. **Classify failure:** transient, ambiguous, configuration, authorization, integrity, dependency, or compromise.
6. **Choose recovery:** retry, resume, forward recovery, compensation, controlled rollback, or incident response.
7. **Protect old material:** retain versions needed for decrypt/verify; never destroy prior to dependency checks.
8. **Execute with approval:** use least-privilege principals and minimal actions.
9. **Verify:** test operations, consumers, data, and audits.
10. **Close:** update inventory, revoke temporary permissions, notify owners, and document post-mortem.

Never start from the assumption that the new key version is active or that the old key remains safe. Every decision must rest on verified state.

## 25. Example: timeout after creating a KEK version

Suppose the rotation orchestrator calls the KMS to create a new KEK version. The request times out and the worker receives no response.

1. The job transitions to `NeedsReconciliation` without sending a new create request.
2. The orchestrator queries by idempotency token/request ID.
3. KMS audits confirm the new version was created but is not yet active.
4. The worker verifies key type, algorithm, size, purpose, and policy.
5. If attributes pass, the workflow persists the version ID and proceeds to activation per approval.
6. If attributes fail, keep the version unused and open a review.
7. Once activation finishes, the workflow migrates consumers/re-wraps per KMS semantics.
8. Mark the phase `Completed` only after verification.

If the KMS offers no operation lookup and the outcome stays unknown, the job must remain in `NeedsReview`. Creating extra versions generates orphaned resources or leaves the workflow unsure which version is authoritative.

## 26. Example: re-encryption failing mid-batch

A service is migrating 100,000 objects from an old DEK to a new DEK. After 40,000 objects, the worker loses storage connectivity.

1. Stop new batches and preserve per-object checkpoints.
2. Reconcile objects committed with new ciphertexts against key version metadata.
3. Verify whether in-flight objects are in an atomic state.
4. Confirm uncommitted objects still retain original ciphertexts.
5. Run integrity/decryption tests on a sample of the completed batch.
6. Restore storage connectivity and KMS/HSM quotas.
7. Resume from unfinished objects; avoid re-encrypting committed objects unless idempotency requires.
8. Monitor counts, checksums, and per-object errors.
9. Retire the old DEK only after all objects, replicas, backups, and archives are checked.

If newly migrated objects fail decryption or authentication tags fail, halt migration and open an incident. Never delete original copies or press on with batches to hide errors.

## 27. Example: key compromise during scheduled rotation

A scheduler is preparing a scheduled signing key rotation when the SIEM detects an unauthorized principal calling `sign` with the current key.

1. Halt the running scheduled rotation to prevent automatic overlap.
2. Open an incident and identify the key, principal, timeframe, and affected tokens/signatures.
3. Revoke credentials/grants of the suspected principal.
4. Disable signing permissions on the old key per incident policy; retain historical verification if necessary and safe.
5. Generate a new signing key inside a verified HSM/KMS.
6. Publish the new public key or distribute the new secret version over a trusted channel.
7. Switch signers and verifiers; revoke related tokens/certificates as needed.
8. Monitor continued requests using the old key and verification failures.
9. Investigate the compromise source, preserve audits, and hold a post-incident review.

Never use routine overlap rotation to keep signing with a suspected compromised key. If legacy signatures must be verified, separate verify permissions from sign permissions where supported by the platform; for HMAC, both share a secret and require special controls.

## 28. Common mistakes

- **Retrying every error:** permission or invalid state errors cause retry storms without fixing the root cause.
- **Retrying create after timeout:** generates multiple key versions when the initial call already succeeded.
- **Marking Failed when outcome is ambiguous:** inventory diverges from KMS/HSM state.
- **Marking Completed upon version creation alone:** consumers and data may not have moved.
- **Rolling back by re-enabling the old key:** can resurrect a compromised key or leave new data unreadable.
- **Deleting the old key immediately on error:** destroys historical decryption capability.
- **Continuing re-encryption after tag failure:** risks accepting tampered data.
- **Not checkpointing per object:** prevents safe resumption after batch failures.
- **Letting stale workers overwrite state:** lacks fencing/generation controls.
- **Conflating rotation failure with event delivery failure:** runs rotation a second time merely because a notification dropped.
- **Granting broad admin to fix permission denied:** expands blast radius and masks policy bugs.
- **Not pausing the scheduler:** spawns new jobs while an incident remains unresolved.
- **Failing to distinguish outage from compromise:** re-enables a key disabled due to an incident.
- **Not testing restores:** unaware whether recovery paths actually work.

## 29. Rotation failure handling checklist

- [ ] Workflow has a durable state machine and saves checkpoints after side effects.
- [ ] Errors are classified into transient, ambiguous, permanent, authorization, integrity, and compromise.
- [ ] Timeouts are reconciled using request/idempotency references before retrying.
- [ ] Retries use backoff, jitter, retry budgets, and circuit breakers.
- [ ] Locks/leases, fencing tokens, and protections against concurrent workflows exist.
- [ ] Key states are read from the KMS/HSM or an authoritative source.
- [ ] Unverified new versions are never activated.
- [ ] Consumer migration can pause/resume and be monitored separately.
- [ ] Rewrap/re-encryption uses checkpoints, atomic metadata, and integrity verification.
- [ ] Original ciphertexts and old key versions are retained per dependency/retention.
- [ ] Audit/event failures are decoupled from rotation operation results.
- [ ] Permission denied never automatically triggers granting broader permissions.
- [ ] Key compromise triggers incident response rather than blind rollback.
- [ ] Key loss/destruction is handled as a data-recoverability incident.
- [ ] Pause/kill switches exist with owners and auditing.
- [ ] Alerts include severity, owner, runbooks, and escalation.
- [ ] Timeouts, partial migrations, KMS outages, event drops, and restores have been drilled.

Rotation failure handling ensures workflows do not proceed blindly when key or data states are unclear. Errors must be classified, KMS/HSM states verified, retries made idempotent, checkpoints persisted, and old versions kept while dependencies remain. When irreversible side effects occur, forward recovery is usually safer than rollback; when keys are compromised or lost, transition to incident response and assess data impact. Auditing, monitoring, and recovery drills equip organizations to handle failures while preserving integrity, decryptability, and operational accountability.
