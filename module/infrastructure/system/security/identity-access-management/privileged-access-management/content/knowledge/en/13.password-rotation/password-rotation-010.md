# Rollback After Failed Rotation

**Rollback after failed rotation** is the process of returning modified components to a prior state determined to be still safe and operational. In Privileged Access Management (PAM), this can involve the password at the target system, the current version in the vault, and configurations of applications using the credential.

This lesson belongs to the **Password rotation** chapter, within the scope of managing administrative accounts, service accounts, and sensitive infrastructure. The content integrates permission inventory, least privilege, JIT/JEA, vaulting, credential rotation, session monitoring, and evidence for auditing and incident response.

A failed rotation does not mean every component retained its old state. The target machine may have changed the password, the vault may not have updated its current version, and applications may still hold the prior secret. Therefore, before reverting, determine what actually happened and choose an appropriate recovery method.

After this lesson, you will be able to:

- Distinguish rollback, state reconciliation, and recovery via a new credential.
- Build a state matrix across target, vault, and consumers.
- Identify conditions permitting or blocking restoration of the old credential.
- Design handling for partial failures, uncertain outcomes, and retrying workers.
- Set verification criteria, evidence, and incident closure conditions.

## 1. Why Can You Not Just "Change Back to the Old Password"?

A rotation workflow may include:

```text
Generate candidate and protect recovery data
  → Change credential at target
  → Verify outcome
  → Update current version in vault
  → Update consumers
  → Handle old credential and remaining tasks
```

These steps usually do not belong to a single atomic transaction. The target may not support shared transactions with the vault; applications may receive secrets asynchronously and hold in-memory caches.

If the application update step fails, the new password at the target may still be valid. Switching the vault pointer back to the old version in that situation only causes the vault to issue a mismatched credential. Conversely, restoring the password at the target while forgetting applications that already received the new version also causes errors.

Some platforms also enforce password history, change conditions, or revocation mechanisms that prevent restoring the old value as desired. The old credential may also have been exposed, which is the very reason for an emergency rotation.

Rollback must be understood as a conditional, evidence-backed workflow, not a button that reverses all side effects.

## 2. Distinguishing Three Recovery Approaches

| Approach | Goal | Example |
|---|---|---|
| Reconciliation | Determine and synchronize actual state | Proving the target accepted the new version after a response was lost |
| Rollback | Restore an earlier still-permitted state | Restoring consumer config and old credential when all safety conditions pass |
| Forward recovery | Move to a new consistent state, possibly using a new credential | Completing application of the new version, or creating a subsequent version via a controlled repair path |

Reconciliation usually must happen before choosing between the other two paths. If it is unknown whether the target changed, automatically sending more password-change commands can make the situation harder to determine.

Forward recovery may be appropriate when the old value is no longer safe or cannot be re-set. It does not automatically mean less disruption: execution rights, consumer updates, and verification are still required.

A system may also temporarily use a pre-designed emergency access path for repair. That path must not be recorded as a successful rotation while the primary state remains unhandled.

## 3. State Model to Maintain

### 3.1 Three Primary Locations

- **Target:** which credential the account or auth service currently accepts under real conditions.
- **Vault:** which versions are protected, which is candidate, and which is issued for use.
- **Consumers:** which version proxies, applications, agents, or jobs hold and use.

Also track permission state, sessions, and whether the old credential remains accepted. Not every target allows only one active credential.

### 3.2 "Version at Target" Is a Logical Model

Target machines usually do not allow reading back passwords for comparison. Labels like `v7` or `v8` at the target in this lesson describe the version for which the workflow has sufficient evidence of target acceptance, not a requirement to extract plaintext from the target.

Evidence may come from change responses, controlled authentication, version metadata, or other platform-supported mechanisms. Each method has its own scope and freshness.

### Illustrative State Matrix

| Target | Vault Issued Version | Consumers | Meaning and Investigation Direction |
|---|---|---|---|
| `v7` | `v7`, candidate `v8` | `v7` | No evidence new version applied; candidate can be retired if confirmed no task will still execute |
| `v8` | `v7`, candidate `v8` | `v7` | Target changed but issuance source has not switched; consider completing new version |
| `v8` | `v8` | Some `v7`, some `v8` | Consumer cutover failure; manage deployment and caches |
| Indeterminate | Has `v7` and candidate `v8` | `v7` | Uncertain outcome; reconcile before further action |
| `v7` after rollback | `v8` | `v8` | Target rollback unsynchronized across parties; service may continue failing |
| Multiple credentials accepted | Designated version | Varying versions | Must know which credentials remain valid, respective rights, and termination deadlines |

Do not use this matrix to infer that all platforms support multiple passwords or restoring old versions. It helps ask the right questions before choosing an action.

## 4. Preparing Recoverability Before Rotation

### 4.1 Inventorying Impact Scope

Record resources, accounts, owners, effective permissions, all known consumers, and authoritative credential-change sources. Include infrequent jobs, shared service accounts, and configurations in standby environments.

If one account serves multiple applications, rollback can impact all of them. Do not check only the first consumer returning errors.

### 4.2 Storing Necessary State and Data via Protected Mechanisms

Workflows need job ID, prior version, candidate, step state, worker identity, observed results, and config change references. The candidate must be protected early enough to enable recovery if the target changed successfully and then the worker crashed.

Retaining the previous version per policy does not mean granting read access to everyone handling the incident. The old version remains a secret and may still hold value elsewhere or on a restored backup.

Do not log passwords or password hashes to aid rollback. Use system-managed version references and store values via appropriate secret-protection mechanisms.

### 4.3 Determining Target Capabilities

Know:

- Can only one or multiple credentials be active simultaneously?
- Is setting the old value back supported and compliant with policy?
- How do apply or replication delays affect authentication?
- Are repair identities or authorized emergency paths available?
- Does changing credentials terminate sessions or affect only new authentications?
- How can validation and retry impact be bounded?

If rotating two alternating accounts rather than two credentials of the same account, treat them as two separate identities. Permissions, data ownership, and audits are not automatically equivalent just because role names match.

### 4.4 Setting Stop and Completion Criteria

Finalize beforehand when to halt rollout: authentication failures, unmet service health, missing evidence, or lost worker authority. Define who selects the recovery path, time limits, and how to handle failure of the first option.

Criteria must rest on real functionality and access rights, not merely running processes or control APIs returning success codes.

## 5. First Response When Rotation Fails

A reference procedure:

1. **Limit further changes:** pause batch expansion, uncontrolled retries, and new tasks that may modify the same account.
2. **Maintain clear handling authority:** identify the authorized worker or responder to continue; prevent late-running stale tasks.
3. **Preserve data:** keep candidate, related versions, job state, and evidence; do not delete data merely to reset the job to initial state.
4. **Gather observations:** correlate target responses, vault, consumers, and logs within authorized permissions.
5. **Classify:** failure before application, after application, consumer migration, or uncertain outcome.
6. **Choose approach:** reconciliation, conditional rollback, or forward recovery.
7. **Verify and close:** check end-to-end flow, handle temporary privileges and leftover credentials, and record final outcome.

Stopping the scheduler does not stop every already-sent request. A command executing at the target or a hung worker may proceed. Coordination mechanisms must consider both in-flight tasks and late-arriving requests.

Do not lower controls by disabling target verification, opening system-wide privileges, or putting secrets into tickets for manual testing by many people.

## 6. When Can the Old Credential Be Rolled Back?

Evaluate all of the following conditions together:

- Grounded basis exists that the old value remains safe to use; not considered exposed or subject to incident revocation.
- Target supports restoration under current mechanisms and policy.
- An identity with sufficient yet scoped permissions exists to perform it.
- Vault and already-updated consumers can be synchronized.
- No other worker will overwrite state after rollback.
- Methods exist to verify outcomes and handle remaining items.

If conditions are missing, do not force calling the action a successful rollback. Choose another recovery direction or escalate to accountable owners.

### Cases Where Automatic Restoration of Old Values Should Be Blocked

| Condition | Problem |
|---|---|
| Rotation triggered by suspected exposure of old credential | Restoring that value may restore attacker access |
| Unknown whether target changed | New mutations can obscure state needing reconciliation |
| Target policy rejects old version | Retrying fails to resolve and may cause more errors |
| Consumers insufficiently inventoried | Risks recovering one party while breaking others |
| Lost quorum or multiple writers | No authoritative state source to enforce consistency |
| Target identity unverified | Risks sending credentials to wrong resource |
| Target machine compromised | Restored or new credentials can continue being stolen or abused |

Blocking automatic rollback does not mean abandoning the service. It is the pivot point to reconciliation, recovery with a new version, or appropriate incident response procedures.

## 7. Phased Rollback Handling

### 7.1 Change Not Yet Sent to Target

If confirmed no request can still apply, cancel the candidate and staged changes per policy. Retain audit records of stop reason and final state.

If a request was sent without receiving a response, do not classify it here solely because the client reported a timeout.

### 7.2 Target Changed, Vault Current Version Not Switched

First protect the candidate and verify target state. If the new version was accepted and remains safe, finishing vault and consumer updates may be better than changing the target again.

If choosing rollback, apply the old version at the target via a permitted mechanism, verify, and then sync the issuance source and consumers per plan. Never merely flip the vault pointer.

Detailed ordering must account for concurrent credential support, issuance locking, and disruption impact. No single fixed order guarantees zero disruption across all platforms.

### 7.3 Vault and Target Switched, Consumers Partially Failed

Halt deployment changes that could continue distributing unwanted versions. Check which consumers hold the old version, which received the new one, and which only have old connections still working.

Fix delivery paths, reload, or redeploy consumers to use the new version. If reverting to the old version, coordinate both target credentials and all in-scope consumers, including config history and caches.

Rolling back an application release does not automatically restore passwords. The old app release may still fetch the current secret from the vault or carry stale config, depending on design.

### 7.4 Target Revoked Old Version

Do not assume the old value can be re-enabled. A subsequent credential, an alternative identity, or a supported repair path may be needed.

If using another credential, verify least privilege, resource scope, and audit. A full-privilege emergency account must not become an everyday service account after the incident closes.

### 7.5 Applied Candidate Lost

If required data was lost after the target changed, do not try to infer the password from logs or sensitive dumps. Transition to recovery via an authorized administrative mechanism, set a new credential, and update all parties per policy.

This incident indicates a need to fix candidate and job-state protection before subsequent rotations.

## 8. Uncertain Outcomes and Safe Retries

### 8.1 Timeout Is Not Proof of No Change

A request may succeed at the target before the response is lost. If a worker generates a different password on every timeout, target and vault can cycle through versions while neither side knows the active value with certainty.

Preserve job ID, sent state, and related versions. Perform bounded verification or read authoritative metadata per target capabilities before making further mutations.

### 8.2 Compensating Actions Are Not Automatically Idempotent

Resending the same password-set command may be rejected by history or target rules. Sending a different password creates further side effects. "Retry" must be a workflow-level decision, not merely repeating network connections.

Each compensating action needs preconditions, side effects, postconditions, and detection of prior execution. If safe confirmation is impossible, stop automation and escalate to accountable handling.

### 8.3 Preventing Stale Results from Overwriting New Decisions

A worker may return a late success after an operator already chose another recovery path. If the system accepts that result without checking job version, the vault pointer can revert to an inappropriate state.

Require expected-state checks on updates, execution identifiers, and current authority. Fencing or coordination must also consider target-side effects; a target machine unaware of PAM coordination tokens must be protected via other suitable mechanisms.

### 8.4 Avoiding Account Lockouts During Reconciliation

Do not test multiple passwords sequentially from multiple workers without bounds to find the working one. Coordinate per-account authentication budgets considering consumer activity and real lockout policies.

Distinguish network, trust, or rate-limit errors from rejected authentication. Do not use one generic response to conclude with certainty about credential versions.

## 9. Batches, Clusters, and Multiple Consumers

### 9.1 Recovering by Account and Blast Radius

If rotating in batches across machines with unique credentials, each account may be in a different state. Failure on the third machine is not by itself a reason to revert passwords on every machine that completed safely.

Inventory results by asset and account: unchanged, verified, indeterminate, consumers un-updated, and recovered. Then decide per scope sharing dependency relationships.

### 9.2 One Account Shared by Many Consumers

This is one credential change with multiple consumers, not multiple independent rotations. Maintain one authoritative source and one plan to update or contain failure scope.

Offline consumers may still hold the old version when they return. Do not mark all parties migrated merely because online instances are healthy. Maintain handling states for scheduled jobs, standby environments, and unused configs.

### 9.3 Authentication Services with Replication

A multi-node target system may have apply lag or distinct consistency rules. Know which node checks hit and whether outcomes represent real usage paths.

Do not set different passwords across nodes of a shared identity merely to make individual tests pass. Designs must follow the service's actual authentication and replication model.

## 10. Recovery Plan Model

The following example expresses design requirements only, not direct deployment configuration for a PAM product:

```yaml
rotation_recovery_model:
  account_reference: orders-production-service-account
  owner_reference: payments-platform-team
  workflow_controls:
    durable_execution_state: true
    protected_candidate_before_target_change: true
    single_authorized_executor: true
    late_results_checked_against_current_execution: true
  decisions:
    reconcile_uncertain_outcome_before_new_mutation: true
    old_credential_reuse_requires_safety_check: true
    compromised_old_credential_must_not_be_restored: true
    forward_recovery_supported_by_runbook: true
  coordination:
    vault_version_reference_required: true
    consumer_inventory_required: true
    deployment_jobs_coordinated: true
    bounded_authentication_attempts: true
  completion:
    target_state_confirmed: true
    vault_current_version_confirmed: true
    required_consumers_confirmed: true
    residual_credentials_and_access_tracked: true
    evidence_recorded_without_secret_values: true
```

Each requirement needs an accountable component, enforcement mechanism, and verification evidence. Keeping a configuration like this does not by itself create distributed transactions or target rollback capability.

### Preconditions and Postconditions

For a concrete action, clearly specify:

```text
Preconditions:
  Right account and resource; handling authority;
  known or classified state; permitted approach;
  competing tasks controlled.

Action:
  Execute change per supported mechanism,
  preserve recovery data, and record job metadata.

Postconditions:
  Confirm target, issuance source, and consumer states;
  explicitly list uncertainties and follow-up items.
```

If postconditions are unmet, the action cannot be treated as closing the incident, even if the administrative operation returned success.

## 11. Example: Target Changed Successfully but Application Did Not Update

A service has three instances using a database account. Before the change, vault, target, and all three instances used `v7`. The workflow protected candidate `v8`.

### Timeline

1. Target accepts the change to `v8`.
2. Worker loses response and has not switched the vault's current version.
3. Some old connections keep working, while new connections with `v7` fail.
4. Application dashboard reports errors, while the rotation job reports timeout.

Service errors do not prove the target failed to change. Reverting pointers or app configs to `v7` will not fix anything if the target now accepts only `v8`.

### Reconciliation

The response team halts automated retries, keeps handling authority with one party, and preserves versions. Controlled testing confirms `v8` is accepted by the exact target and account.

The team chooses forward recovery: completing the `v8` issuance source, updating instances, verifying fresh authentication and business health, and managing connection pool transitions per app capacity. Reconnection creation is throttled to avoid causing new overload.

### Confirming Outcome

Evidence shows the vault issues the right version, in-scope consumers received config, and new connections work. Old connections or tasks are handled per policy rather than assumed terminated solely because the password changed.

If `v7` was exposed, recovery decisions still must not bring it back into effect. If `v8` was also at risk of exposure during the incident, a subsequent version and root-cause fix are needed rather than stopping once service resumes.

### When Rollback Might Be Chosen

In another scenario, the old credential is confirmed still safe, the target supports resetting it, and consumers can be fully coordinated. The team may choose to roll back the credential and related configuration under a controlled plan.

Results must be verified across target, vault, and consumers. Simply restoring a snapshot or config file and seeing the process run does not prove a complete rollback.

## 12. Verification, Evidence, and Incident Closure

### 12.1 End-to-End Verification

Verify items matching scope:

- Exact resource and identity confirmed.
- Selected credential is actually accepted by target in usage context.
- Vault issues right version per latest decision.
- Consumers pass fresh authentication and required tasks.
- Target privileges remain as designed, with no lingering over-scoped repair privileges.
- Leftover credentials, candidates, old versions, and retry jobs handled or clearly tracked.
- Remaining sessions, tokens, and tasks evaluated separately.

A healthy old connection can mask credential errors on new connections. Conversely, forcing all connections closed immediately to test can cause major disruption. Choose bounded tests ramping up as needed.

### 12.2 Secret-Free Auditing

Retain incident ID, rotation job, resource, account, referenced versions, observed states, decisions, executing person or service, timestamps, and per-action results. State reasons for choosing rollback vs. forward recovery and remaining limits.

Protect logs, session recordings, and diagnostic data. Do not record process environments, connection strings, or full requests if they may contain secrets. Permission to read evidence does not imply permission to view every credential used for repair.

### 12.3 Revoking Temporary Privileges and Reviewing Root Cause

End repair sessions per policy, revoke JIT grants, and handle used emergency credentials. Rotation does not perform these steps automatically.

Identify root cause: lost candidate, response timeout, consumer failing to reload, target policy, missing privileges, multiple writers, or trust errors. Improve workflows and runbooks from evidence rather than merely raising retry counts or lowering security checks.

## 13. Controlled Failure Practice

In an authorized lab environment, use test accounts, dummy data, and known lockout limits. These are recommended learning scenarios, not test results of a specific product.

| Scenario | What to Observe |
|---|---|
| Failure before sending change | No unnecessary target restore; candidate handled properly |
| Lost response after target applies | Uncertain outcome reconciled before next mutation |
| Vault fails to update current version | Candidate protected; wrong-state version not issued |
| Consumer updates only partially | Per-consumer inventory exists rather than relying solely on first instance |
| Target refuses restoring old password | Alternative recovery path exists without relaxing policies |
| Old credential considered exposed | Not brought back into effect to reduce disruption |
| Stale worker returns late result | Does not overwrite newer decisions and current version |
| Two workers handle concurrently | Only authorized party modifies account |
| One machine fails in batch of separate accounts | Recovery decided per scope rather than mechanically reverting all |
| Offline consumer returns | Does not use stale credential outside plan |
| Old session continues after change | Handled separately under session and privilege revocation goals |
| Emergency repair path used | Evidence, limits, and post-incident privilege cleanup exist |

An operationally ready runbook must clearly describe states, authorities, preconditions, impacts, postconditions, and escalation points for manual handling. Recoverability is proven when the system reaches a consistent state, privileges are controlled, and evidence explains the entire process.
