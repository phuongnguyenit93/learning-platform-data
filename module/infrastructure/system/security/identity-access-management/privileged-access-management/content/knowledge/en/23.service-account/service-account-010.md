# Rotate service credential

## Lesson objective

After this lesson, you can:

- Explain why rotating service credentials is a coordinated workflow across target systems, secret stores, and consuming applications.
- Plan rotations based on consumer lists, permissions, secret distribution methods, and availability requirements.
- Distinguish workflows with two simultaneously valid credentials from workflows permitting only one credential.
- Verify the new credential works and the old credential is invalidated without exposing secret values.
- Design error handling, recovery, monitoring, and evidence for audits or incident response.

## 1. What does rotating a service credential mean?

Rotating a service credential means replacing authentication material currently used by a workload with new material, transitioning consumers to use the new material, and invalidating the old material through a verified workflow.

Credentials may be database account passwords, API keys, client secrets, SSH keys, or private keys paired with certificates. Workloads may be applications, scheduled jobs, pipelines, agents, or integration processes.

In PAM, rotation limits how long a secret can be reused, addresses potential exposure, and maintains accountability. It also eliminates default credentials, unknown-origin credentials, and unmanaged copies.

Creating a new secret in a vault is not a completed rotation. All three questions must be answered:

1. Does the target system accept the new credential?
2. Are all required consumers already using the new credential?
3. Can the old credential still establish new access or sustain existing access?

### 1.1. Separate identity from credential

A service account can keep the same identity and permissions while its credential changes. For example, the database account remains `svc_invoice_reader`, while password A is replaced with B.

Some alternative approaches create a new identity and migrate workloads to it. In that case, also inspect permissions, resource ownership, policy bindings, and impact on audit logs. Do not treat creating a new account as completely equivalent to changing a password.

Rotation also does not fix overly broad permissions. If an account has unneeded administrative rights, the new credential still carries the same privilege risk.

### 1.2. Do not confuse rotation with updating stored values

At least three places hold relevant state:

| Component | State you must know |
|---|---|
| Target system | Which credential is currently accepted for the account |
| Secret store or vault | Which version is stored and distributed |
| Consumer | Which version is actually active in memory, files, or config |

Updating only the vault can make applications receive a value the target system does not yet accept. Changing only the target can make consumers keep fetching the old value. Changing both while the app reads secrets only at startup can leave the app using an old cached copy.

A complete workflow must coordinate and reconcile all three.

## 2. When is rotation needed?

Common triggers include:

- Periodic schedule per internal policy or target system requirements.
- Credential approaching expiration.
- Suspected secret leak via source code, logs, tickets, or runtime environments.
- Detection of an unauthorized consumer using it.
- Operational handoffs when people no longer accountable may still hold secrets.
- Onboarding applications into vault/PAM management.
- Eliminating default credentials or overly shared credentials.
- Changing algorithms, authentication mechanisms, or identity designs.
- Concluding emergency usage that disclosed the credential value to humans.

Periodic intervals must reflect risk levels, operational capability, product limits, and applicable policies. No single number fits every credential type.

Suspected compromised credentials must be handled per urgency level; do not wait for periodic schedules. However, changing secrets without addressing a compromised workload can allow the new secret to be stolen as well.

## 3. Map dependencies before making changes

### 3.1. Consumers are not just the main application

A credential can be used by:

- Replicas serving live traffic.
- Background workers.
- Hourly, daily, or month-end jobs.
- Deployment pipelines and maintenance tasks.
- Backup or monitoring systems.
- Standby clusters and disaster recovery sites.
- Partner integration tools.
- Manual operational tools sharing the account.

A job that has not run this week can still be a valid consumer. Absence of recent logs is insufficient to conclude a consumer stopped operating.

### 3.2. Minimum information for a plan

| Item | Questions to answer |
|---|---|
| Identity and permissions | Which account, what effective permissions, any sensitive privileges? |
| Credential type | Password, API key, client secret, SSH key, or certificate? |
| Consumers | Who uses it, in which environments, on what schedules? |
| Distribution | Fetched directly from vault, via agent, file, or environment variables? |
| Caching | How long is the secret retained, can it reload or require restart? |
| Sessions | Do existing connections and issued tokens stay active after change? |
| Target capability | Can two credentials coexist or only one? |
| Health checks | How are new authentication and business checks verified? |
| Revocation | How is it proven the old credential is no longer accepted? |
| Recovery | On failure, halt, continue, create a third value, or use another path? |
| Accountability | Who coordinates, who has change rights, who verifies, and who receives alerts? |

### 3.3. Verify access rights of the rotation mechanism

Automation needs sufficient permissions to perform its duty, yet should not have broader rights than needed.

For instance, ability to update credentials for one group of accounts does not mean reading every secret in the organization. If one identity can change passwords, read secrets, edit logs, and self-approve its own jobs, independent control weakens.

Where product capabilities allow, separate execution permissions, policy management permissions, and evidence viewing permissions.

## 4. Three common transition models

### 4.1. Two credentials can be valid simultaneously

Some systems support two API keys or multiple client secrets for the same principal.

```text
Only A valid
    ↓ create B
A and B valid
    ↓ verify B, switch consumers
A and B valid during transition window
    ↓ revoke A, verify
Only B valid
```

The advantage is migrating consumers gradually. The risk is A remaining active during the transition window. Without a deadline and owner, two credentials can coexist indefinitely.

Supporting multiple secrets does not guarantee consumers can switch without disruption. Reloads, connection pools, and authentication failure behavior still need verification.

### 4.2. Only one credential valid

An account may accept only one password at a time.

```text
A valid
    ↓ coordinate change window
Change target to B
    ↓ update distribution and consumers per runbook
B active on required consumers
    ↓ verify A rejected, handle residual sessions
Completed
```

Steps do not necessarily happen instantaneously or in a single transaction. Pausing jobs, shedding traffic, draining connections, or rolling restarts may be needed.

Do not promise zero disruption if target systems and consumers lack suitable transition support. A brief controlled maintenance window can beat a fragile workflow lacking recovery capability.

### 4.3. Replacing with another identity

In some architectures, account or principal B can be prepared, permissions verified, and consumers migrated away from principal A.

Evaluate:

- Do B's permissions match intended scope?
- Are resources or ownership tightly bound to A?
- Do audit logs and binding policies need updates?
- Can A be disabled after migration?
- Is there a risk of leaving two strong identities active long-term?

This is an identity-plus-credential migration. Do not merely copy all of A's permissions to B while skipping least privilege review.

## 5. Reference workflow when two credentials are supported

### Step 1: Prepare and verify preconditions

Record work item ID, credential ID, current version, consumer list, revocation deadline, and coordinator.

Verify execution rights, connectivity to target and vault, service health, job schedules, and observability. If an essential evidence source is missing, assess whether verification capability suffices to proceed.

Predefine stop criteria. For example: do not advance to the next consumer group if auth errors exceed accepted thresholds or active versions are unclear.

### Step 2: Generate new credential

Create B using a mechanism suited to the target system. If generating a value, use cryptographic randomness and rules compatible with target limits.

Never use predictable patterns like incrementing month suffixes, service name plus year, or deriving from the prior password.

Never place secrets in command-line arguments, logs, tickets, or approval text. Special character handling must pass through proper APIs or libraries, avoiding shell string concatenation containing secrets.

### Step 3: Store the new version under control

Save B to the right service and environment location. Attach metadata such as work item ID, version, and target account; do not record secret values in operational records.

Candidate states can be used before official distribution if supported. Labels like “candidate”, “current”, or “previous” are deployment conventions, not guarantees that the target is in the same state.

Keep version identifiers separate from secret values. Do not fabricate evidence by exposing partial secrets or arbitrary hashes of secrets.

### Step 4: Test B with fresh authentication

A proper test must establish a fresh authentication using B against the exact target system.

Follow up with a minimal, safe, meaningful business action for the service. “Can log in” does not prove required permissions are correct; conversely, the account might be over-privileged.

Do not modify production data solely for testing without an authorized process. Read-only actions or managed test objects can be chosen.

### Step 5: Migrate consumers in waves

Switch a small group first before expanding, if architecture permits.

For each group:

1. Update distribution reference or version.
2. Trigger reload, restart, or connection recreation per real mechanics.
3. Verify consumers received the expected version.
4. Test new connections and service functionality.
5. Observe errors and latency over the defined monitoring window.
6. Record outcomes before moving to the next group.

Do not check only values in manifests or deployment files. Running processes may still hold old values.

### Step 6: Handle infrequent consumers

Monthly jobs should not be considered migrated merely because configs changed. Authorized testing, connection initialization checks, or equivalent drills may be needed.

Standby sites must be verified per recovery designs. A stale configuration copy may expose failures right during a primary outage.

If a consumer cannot be verified yet, record the exception, owner, and resolution deadline. Do not use a consumer's silence as proof of success.

### Step 7: Revoke A

Once transition criteria are met, invalidate A at the target system. Deleting A from the vault does not replace this step.

If the system distinguishes key IDs, record the revoked ID. If using passwords without separate IDs, rely on change outcomes, versions, and designed verification checks.

Bound the A-and-B overlap window per policy and risk level. When A is suspected compromised, earlier revocation accepting service impact may be required per incident response decisions.

### Step 8: Verify revocation and handle residual access

Confirm A is no longer accepted for new authentications using permitted, controlled test methods. Tests must avoid locking accounts, creating retry loops, or logging secrets.

Simultaneously inspect existing sessions, tokens, or derived keys. “A cannot log in anew” does not mean all access created with A has ended.

### Step 9: Finalize and retain evidence

Record final states of target, vault, consumers, and residual access. Delete or clean up unneeded operational copies per policy while protecting backups that must be retained.

Close only when completion criteria are met or exceptions are handled under proper authority. If steps remain unclear, status must reflect that.

## 6. Workflow when only one password exists

This flow usually needs tighter coordination because no A-and-B overlap exists.

A reference runbook may include:

1. Inventory and confirm all consumers.
2. Schedule a change window, notify stakeholders, and staff responders.
3. Pause potentially conflicting jobs.
4. Coordinate traffic and connections per architecture.
5. Generate B and protect the value throughout the change flow.
6. Change password at target and update store in tested order.
7. Reload or restart consumers per plan.
8. Verify fresh authentication and functionality per group.
9. Reopen traffic, jobs, and monitor.
10. Verify A is invalidated, handle residual sessions, and store evidence.

Exact update order depends on products and distribution mechanisms. No single order guarantees safety for every system. Runbooks must clarify intermediate states and failure plans at each step.

If connection pools retain old connections, a service may look healthy while all new connections fail. Thus, testing fresh connections is a vital precondition before concluding success.

## 7. Tailoring by credential type

### 7.1. Database passwords

Check connection pools, account lockout policies, and whether the account is used outside the primary application.

Password changes may affect only subsequent authentications. Open sessions may keep running depending on the system. When incident containment requires cutting access, also evaluate terminating sessions and transaction impacts.

Do not run continuous retry loops with old passwords to test revocation. That can lock accounts or create unnecessary load.

### 7.2. API keys

Know which principal the API key binds to, its permissions, resource scope, and how many keys can coexist.

If the system has key IDs, use IDs to track lifecycle without logging key values. Confirm the old key is genuinely disabled at the provider, not merely removed from application config.

Create, activate, and revoke operations may have propagation delays. Conclude only on verified outcomes, accounting for delays in monitoring criteria.

### 7.3. Client secrets used to fetch tokens

Two different lifecycles exist:

```text
Client secret
     ↓ used to request
Access token / other token
     ↓ used to access
Resource
```

Revoking a client secret can stop obtaining new tokens with that secret. It does not implicitly invalidate all already-issued tokens.

Understand token lifetimes, caching, revocation support, and resource verification policies. If immediate revocation is unavailable, records must state residual risk windows and suitable mitigations.

### 7.4. SSH keys

Generating a new private key without updating verification locations prevents consumers from authenticating with it. Conversely, adding a new public key while forgetting to remove the old public key leaves the old key working.

Identify all target hosts, accounts, files, or key management systems involved. Inspect existing SSH sessions and agent/privilege forwarding mechanisms if within scope.

New private keys need protection during generation and distribution. Never attach private keys to tickets for handoff.

### 7.5. Certificates and private keys

Renewing a certificate using the same private key differs from replacing the private key with a new key pair. If the goal is addressing suspected private key compromise, issuing a new certificate for the same key does not solve that problem.

Check:

- Which certificate chain verifiers trust.
- Whether name constraints, key usages, and identities match.
- Whether consumers loaded the matching certificate and private key pair.
- How verifiers handle revocation and expiration.
- Whether existing connections need re-establishing or termination.

Do not assume marking a certificate revoked takes effect immediately across all verifiers. Actual behavior depends on checking mechanisms and deployment configuration.

## 8. Designing reconcilable automation

### 8.1. Persist per-step state

A job can be tracked using conceptual states:

| State | Meaning |
|---|---|
| PLANNED | Scope, owner, and criteria established |
| CANDIDATE_CREATED | Candidate credential generated |
| CANDIDATE_VERIFIED | Initial authentication and checks passed |
| CONSUMERS_MIGRATING | Transitioning consumers |
| READY_TO_REVOKE | Conditions to revoke old met |
| OLD_REVOKED | Revocation executed at target |
| FINAL_VERIFICATION | Checking revocation effect and residual access |
| COMPLETED | Meets closure conditions per policy |
| NEEDS_ATTENTION | Error or unclear condition requiring intervention |

These names are design examples. Real systems may use different names, yet must distinguish “operation requested” from “outcome verified”.

If a workflow stops after creating a credential at the target but before saving state, the next run must search and reconcile existing outcomes. Never blindly generate extra credentials on every retry.

### 8.2. Separate intent from observed state

A timeout response does not prove an operation failed. The target system may have finished while the response never returned.

Record:

- Intended operation.
- Involved resource identifier and version.
- Request timestamp.
- Received response.
- Subsequent state check outcome.

Avoid marking B active merely because the activation command was sent. Also avoid revoking B before understanding whether a retry references the right version.

### 8.3. Prevent overlapping rotations

If two controllers alter one credential simultaneously, they can update vault and target in conflicting orders.

Use per-account or per-credential coordination alongside version checks to prevent stale runs from overwriting newer results.

Expiring locks alone are insufficient in every design. A stalled controller can resume after its lock expired and passed to another controller. When platforms support it, use fencing mechanisms rejecting stale lock holders or conditional version checks before writes. When unsupported, provide corresponding coordination and reconciliation.

Recovery mechanisms must also handle abandoned locks; a broken lock must not block rotation forever.

### 8.4. Pseudocode for a two-credential flow

The following is pseudocode, not a directly runnable script:

```text
rotate(credential_ref, expected_version):
    acquire_coordination(credential_ref)
    verify_current_version(expected_version)
    job = load_or_create_rotation_job()

    observed = inspect_target_vault_and_consumers(job)
    reconcile_previous_attempts(job, observed)

    candidate = ensure_candidate_exists(job)
    verify_new_authentication(candidate)
    verify_required_permissions(candidate)

    for group in consumer_groups(job):
        migrate(group, candidate)
        verify_runtime_version(group)
        verify_new_connection_and_service(group)

    require_revocation_conditions(job)
    revoke_old_at_target(job)
    verify_old_authentication_is_rejected(job)
    handle_existing_sessions_and_derived_access(job)

    record_evidence_without_secret_values(job)
    mark_completed_only_if_conditions_hold(job)
    release_coordination()
```

Every operation needs error handling, deadlines, and reconciliation capability. Pseudocode omits all branches, yet highlights that updating a secret is only part of the flow.

## 9. Error handling and recovery

### 9.1. Common divergence states

| Scenario | Impact | Remediation |
|---|---|---|
| B created at target, vault save failed | Incompletely managed credential exists | Reconcile, safely store, or revoke B per runbook |
| Vault distributes B, target not yet accepting | Consumers may fail login | Halt expansion, check target state, restore consistency |
| One consumer group still uses A | Errors surface when A is revoked | Locate consumer and handle reload; bound overlap window |
| Revoking A failed | Old credential remains abusable | Keep job open, escalate, consider access restrictions |
| Controller stopped mid-flow | Unclear which steps finished | Inspect actual state before resuming |
| Legacy job runs days later | Late failures after presumed completion | Proactive checks and complete consumer list |
| B has insufficient or excess permissions | Business failures or privilege creep | Check effective permissions, not just authentication |
| Vault restored from old backup | Distributed version may be invalid | Reconcile against target; never auto-reactivate revoked values |

### 9.2. Rollback is not always reusing A

Distinguish two situations.

**Routine change fails while A is not suspected compromised:** a limited recovery path may exist depending on mechanism and policy. For example, in a two-key model, temporarily shift consumers back to A while A remains valid, keeping the job open and investigating B's failure.

**A is suspected compromised:** restoring A can restore attacker access. A suitable path may be generating C, fixing consumers on trusted environments, and revoking unsafe parts per incident response decisions.

Do not arbitrarily create C while abandoning B. Every created version must have status and an accountable owner.

### 9.3. Do not use vault errors to keep old secrets indefinitely

Consumers may cache to survive brief outages. Yet if fallback keeps using old copies indefinitely, the organization cannot guarantee revocation.

Cache policy must specify:

- When existing copies may still be used.
- Maximum duration.
- Behavior if target rejects.
- How degraded status is alerted.
- Who approves extending exceptions.
- How updates occur once the secret store recovers.

Applications should not silently cycle through historical credentials upon errors. That masks rotation failures and widens old secret usage surfaces.

## 10. Distinguish technical success from control completion

A rotation can be partially successful:

- B has been created.
- Main API uses B.
- A remains valid.
- Monthly job is untested.
- Tokens issued by A remain valid.
- An evidence record is uncollected.

Announcing “rotation succeeded” in this state is premature.

Use closure criteria such as:

| Criterion | Suitable evidence |
|---|---|
| B works | Fresh auth results and functional checks |
| B permissions match scope | Effective permission test results |
| Consumers migrated | Runtime version metadata and per-group checks |
| A creates no new access | Target revocation result and authorized check |
| Residual access handled | Inspection outcomes for sessions, tokens, and derived keys |
| Copies controlled | Cleanup outcomes for configs, caches, and distribution sources |
| Errors resolved | Remediation tasks or authorized exceptions |
| Complete record | Work item ID, timestamps, executor, and verifier |

Not observing usage of A for a period is a useful signal, yet does not prove A is disabled. Evidence from the credential-accepting side is required.

Nor can you rely solely on a consumer reporting it received B to conclude it uses B. Tests aligned with actual authentication moments are needed.

## 11. Implementation example: API, worker, and standby site

An invoice processing service uses client secret A to fetch access tokens from the identity system. There are three consumers:

- Request-serving API.
- Queue-processing worker.
- Standby deployment running only during failover.

The system allows A and B to coexist during transition. Consumers cache access tokens and request new ones only when needed.

### 11.1. Risks of naive verification

Operations creates B, updates the vault, and observes the API still calling the target service successfully.

That is insufficient because:

- The API may be using an access token fetched prior to switchover.
- The worker may read the client secret only at startup.
- The standby site may retain old config.
- A can still be used to fetch new tokens.
- Revoking A does not implicitly invalidate old access tokens.

### 11.2. Better workflow

1. Attach work item ID and confirm all three consumers.
2. Create B, save candidate version, and test fetching a new token with B.
3. Verify target resource permissions of the new token.
4. Shift one API group, actively verifying a controlled new-token fetch flow.
5. Shift remaining APIs and workers, monitoring auth errors.
6. Verify standby site startup capability with the new version.
7. Confirm no valid consumers still need A.
8. Revoke A and verify fetching new tokens with A is denied per permitted methods.
9. Determine status of issued tokens; handle per mechanism and risk level.
10. Save evidence and conclude per actual conditions.

Do not place client secret or access token values in records as proof. Use version IDs, timestamps, request IDs, and sanitized outcomes.

### 11.3. Illustrative timeline

| Milestone | Event | Control state |
|---|---|---|
| T0 | Create and test B | A and B both valid |
| T1 | Shift API | Worker and standby still need verification |
| T2 | Shift worker, test standby | Sufficient consumers migrated |
| T3 | Revoke A | Issued tokens inconclusive |
| T4 | Complete residual access handling | Sufficient data to evaluate closure |
| T5 | Accountable person verifies record | Complete if no unresolved exceptions remain |

T0–T3 is the dual-validity window requiring separate monitoring. T3–T4 reflects access that may persist after revoking the root secret.

## 12. Monitoring and notifications during rotation

### 12.1. Operational metrics

Track:

- Due, active, and overdue jobs.
- Duration per phase.
- Dual-validity duration.
- Unmigrated or unverified consumers.
- New auth errors post-change.
- Failed revocations.
- Rollbacks or replacement versions created.
- Credentials lacking owners or runbooks.
- Open exceptions and backlog duration.

Do not report only the rate of “secrets updated in vault”. That metric ignores unswitched consumers and targets still accepting old credentials.

### 12.2. Alerts must be actionable

Alerts must identify credential ID, job, failure stage, owner, and next step, without containing secrets.

Conditions to watch:

- Due yet not started.
- Job stuck too long in one state.
- Old credential still valid past deadline.
- Consumers reading old version after switchover time.
- Auth errors spiking on critical resources.
- Changes occurring outside controllers or permitted workflows.
- New credential nearing expiration without a follow-up plan.

A failed job should not merely log and exit silently.

### 12.3. Outcome reports must reflect open items

Suitable example:

> API and worker switched to version B. Standby passed startup check. A has been revoked for new token requests. Verification of already-issued tokens remains in progress; record not closed, IAM team responsible for updating.

Do not write “all access revoked” if only the client secret was disabled.

## 13. Protecting secrets within the rotation process itself

Secret rotation workflows often hold high privileges and touch both old and new values. If they log excessively or run in untrusted environments, rotation itself can become a leak source.

Pay attention to:

- Never log requests or responses containing passwords, API keys, or private keys.
- Never transmit secrets over chat, email, or work item attachments.
- Never store values in command histories or parameters easily scraped by ops tools.
- Protect temporary files if forced to use them, limit permissions, and clean up after use.
- Restrict read permissions on controller diagnostic data.
- Control identities deploying and updating automation code.
- Audit who or which system made changes without logging secret values.
- Limit executors' ability to edit or delete their own evidence.

If automation tooling is compromised, merely rotating the credentials it manages may be insufficient. Address the tool's identity, runtime environment, and related trust relationships.

## 14. Testing before broad rollout

Use appropriate test accounts and data to test:

1. Normal flow completes with sufficient evidence.
2. Consumer reading secrets only at startup.
3. Connection pool retaining old sessions.
4. Infrequent job and standby site.
5. Vault unresponsive at each stage.
6. Target system timing out after possibly executing the change.
7. Controller restarting mid-process.
8. Two rotation requests arriving concurrently.
9. One consumer lacking permission to read the new version.
10. Old credential revocation fails.
11. New credential has missing or wrong permission scope.
12. Old credential suspected compromised mid-transition.
13. Old tokens or sessions remain working after root secret revocation.
14. Vault or app restored from old backups.
15. No alert recipient responds within required timeframe.

A failure test passes when the system detects the condition accurately, preserves reconcilable state, notifies responders, and recovers as designed. Do not evaluate only whether the system retries automatically.

## 15. Common design errors

| Error | Consequence | Fix |
|---|---|---|
| Equating secret rotation with changing vault data | Target and consumers may diverge | Track all three states |
| Not inventorying infrequent consumers | Late failures surface | Check jobs, standby sites, and helper tools |
| Health checking on old connections | Misses new auth failures | Open new connections under control |
| Keeping old keys indefinitely “just in case” | Risk reduction never finishes | Bound revocation deadlines and escalate |
| Retrying without reading actual state | Creates stray keys or revokes wrong key | Reconcile before every continuation |
| Allowing two controllers to run concurrently | Overlapping updates | Coordinate and verify versions |
| Rolling back to suspected compromised credential | Restores abuse capability | Use trusted recovery, possibly creating another new value |
| Believing password change cuts all sessions | Residual access overlooked | Verify and handle sessions and tokens separately |
| Closing record despite unverified revocation | Misleading status reporting | Enforce explicit closure criteria |
| Creating replacement account with blindly copied rights | Sustains or increases privilege | Review effective permissions and actual need |
| Putting secrets in evidence | Opens new leak sources | Use IDs, versions, and sanitized results |

## 16. Practical exercises

### Exercise 1: Write a runbook for a database password

Suppose three API replicas and one nightly job share an account allowing only one valid password.

Define the change window, how to pause the job, update order, how to open new connections to test, and recovery conditions. Specify what happens if one replica fails to restart.

### Exercise 2: Analyze lingering tokens

A client secret was revoked, yet a previously issued access token still accesses the resource.

Explain why this is not necessarily proof that client secret revocation failed. Identify additional data needed to evaluate residual access and decide appropriate actions.

### Exercise 3: Fix a completion report

Initial report:

> New secret saved in vault. App running normally. Rotation succeeded.

Add evidence of fresh auth, effective permissions, consumer list, old revocation, residual sessions/tokens, and verifier. If a standby site remains unchecked, the report must reflect an exception or incomplete status.

## 17. Key takeaways

Service credential rotation is a controlled transition between old and new credentials across the entire authentication chain. Success is not just generating a new secret, but ensuring consumers use the right value, permissions remain properly scoped, and the old credential is handled where it is accepted.

A good runbook anticipates intermediate states, per-step failures, reconciliation, and recovery. Completion evidence must distinguish new authentications, open sessions, and derived permissions so credential management serves operations, audits, and incident response alike.
