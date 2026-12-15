# Credential Reconciliation in PAM

## 1. What Problem Does Credential Reconciliation Solve?

In a Privileged Access Management (PAM) system, the vault holds a credential version so brokers, authorized users, or applications can authenticate to resources. However, the credential on the target system may change outside the PAM workflow, or a rotation task may finish on the target without updating the vault.

This creates **credential drift**: a state where what PAM manages no longer matches the actual authentication state. The vault may return an old password, the broker fails to open sessions, applications fail when opening new connections, and the rotation service cannot use the current credential to rotate further.

**Credential reconciliation** is the process of bringing the managed credential and the authentication state at the target back into a consistent, verifiable state. For many PAM products managing passwords, reconciliation is typically performed using an authorized recovery identity to reset the target account's password, then synchronizing the protected value into the vault. Exact names and sequences depend on the product and connector.

Reconciliation does not necessarily mean reading the existing password on the target and copying it back to the vault. Many systems do not provide the ability to read back current passwords. Recovery typically means setting an authorized new credential, rather than trying to recover plaintext from the system's authentication store.

In managing administrative accounts, service accounts, and sensitive infrastructure, the goal does not stop at "the password changed." You must know the right account was handled, the vault and target match, consumers received the right credential, privileges are bounded, and evidence suffices for audits or incident response.

## 2. Distinguishing Verification, Rotation, and Reconciliation

| Activity | Primary purpose | Needs to know current credential? | Endpoint that must be verified |
|---|---|---|---|
| Verification | Check whether managed credential or auth state remains valid | Typically uses existing credential or checking mechanism | Valid/invalid or unknown result, on the right target |
| Rotation | Change credential per schedule, policy, or event | Protocol-dependent: uses current credential or another authorized identity | New credential accepted; vault and consumers updated |
| Reconciliation | Restore consistency when credential mismatches, desynchronizes, or becomes unusable per managed state | Can use reset privilege independent of the mismatched credential | Vault–target state consistent and operational impact addressed |

In some products, rotation and reconciliation use different accounts or APIs. Others combine multiple steps under one workflow. When designing, describe actual behavior rather than relying on UI button labels.

For example:

- Vault holds version `v41`; the target received a new credential from a rotation task, but updating the vault failed. This is post-change desynchronization.
- An administrator changed the password directly on the target. The vault credential no longer works, yet the cause and legitimacy of the change must be investigated.
- The account is locked, the target lost connectivity, or the connector called the wrong resource. These cases can cause authentication errors without being enough to conclude password drift.

Do not trigger credential resets for every login error. Misdiagnosis can cause disruption, mask security incidents, or mistakenly alter an account that is still working.

## 3. State Model Between Vault, Target, and Consumers

You can analyze three primary sides:

| Side | State that must be known |
|---|---|
| Vault/PAM | Secret ID, target account, published version, pending version, active tasks, and policy |
| Target system | Exact account, active/locked/expired state, authentication mechanism, and confirmed operation outcomes |
| Consumer | Which version brokers, replicas, services, jobs, or pipelines are using and how they receive new versions |

Data on the target side does not necessarily expose the current credential value. An API may only report whether the account exists, which keys are installed, which tokens remain valid, or whether a password change succeeded. Use platform-supported evidence rather than treating a vault version label as proof of actual target state.

```mermaid
flowchart LR
    V[Vault: managed credential] --> C[Broker or consumer]
    C -->|Authenticate| T[Account at target]
    D[Verification and error signals] --> O[Reconciliation coordination]
    O -->|Check policy and scope| R[Connector / reconciliation identity]
    R -->|Reset or replace authorized credential| T
    O -->|Controlled version update| V
    T -->|Outcome and evidence| A[Reconciliation and auditing]
    V --> A
    C --> A
```

The diagram shows logical relationships. The order of updating the vault and target must follow connector design; do not assume all sides participate in a single atomic transaction.

## 4. Identifying Drift and Ruling Out Other Errors

Signals that commonly trigger investigation include rising login errors after rotation, a reset task timing out, detection of out-of-PAM changes, or newly started consumers failing to connect.

Before changing credentials, check:

1. **Right object:** Does the Secret ID point to the right resource, environment, tenant/domain, and account? Is it confused with a same-named account on another system?
2. **Connectivity path:** Are DNS, network, TLS/host identity, endpoint, and protocol correct?
3. **Account state:** Is the account locked, disabled, expired, or barred from login by policy?
4. **Task state:** Is a rotation/reconciliation currently running, recently timed out, or awaiting update?
5. **Version:** Is the consumer using an old cached version? Is the broker reading the right object or alias?
6. **Distributed targets:** Is the credential change waiting to replicate across authentication nodes, if the platform has that mechanism?
7. **Change traces:** Are there out-of-band change events, emergency activities, or signs of intrusion?

Verification also leaves traces and increments failed-login counters. Do not repeatedly test multiple candidate versions until the account locks. Limit frequency, attempt counts, and use appropriate diagnostic signals.

A surviving old connection does not prove the vault credential remains valid. Connection pools or already authenticated sessions can keep working even after credentials for new logins have changed.

| Observed outcome | Appropriate conclusion |
|---|---|
| Managed credential establishes a new connection to the right target | Evidence exists that the credential was accepted at check time |
| Target returns authentication error for the right account | Analyze password/key, account state, and policy; do not jump to a single cause |
| Endpoint unreachable | Credential validity remains undetermined |
| Change task timed out | Change outcome is unknown; the target may already have executed it |
| One consumer fails while others work | Check that consumer's version, cache, and connection path first |

## 5. Determining Authoritative Source and Recovery Scope

Reconciliation needs a clear rule on desired state. You cannot always pick "vault is right" or "target is right" while ignoring policy and context.

One design may specify that PAM governs credentials of onboarded accounts; out-of-band changes must be reviewed and, when authorized, establish a new credential via reconciliation. In another integration, an external identity system or credential issuer is authoritative, so PAM must refresh references or integrate properly rather than overwriting passwords itself.

Before executing, determine:

- Credential types and operations supported by the target system.
- Who approves recovery, within which resource and environment scope.
- Whether it may execute automatically upon drift detection or requires human decision.
- Blocking conditions: ongoing incident investigation, unknown dependencies, other active changes, or lack of safe permissions.
- Which consumers, sessions, and services are affected when the credential changes.
- How to verify, restore operations, and handle uncertain outcomes.

If account compromise is suspected, resetting the password may be necessary yet insufficient to finish response. Preserve appropriate evidence, block unauthorized access paths, review newly created permissions/keys, and handle active sessions or tokens.

### What Should a Reconciliation Request Contain?

```json
{
  "task_id": "reconcile-218",
  "managed_account_id": "account:payments-batch-prod",
  "target_resource_id": "database:payments-prod",
  "secret_id": "secret:payments-batch-prod",
  "expected_vault_revision": "rev-41",
  "reason": "POST_ROTATION_STATE_UNCERTAIN",
  "approval_reference": "change:218",
  "connector_id": "connector:payments-prod-db"
}
```

The example contains only identifiers and metadata, no secrets. This is not a product schema. The executing service must still verify principal, scope, approval, and integrity; requester-submitted data does not by itself grant credential-reset authority.

## 6. Managing the Reconciliation Account or Identity

A reconciliation identity often holds permission to reset credentials without knowing the invalid credential. This is an especially sensitive privilege: anyone controlling it can change credentials and disrupt or hijack another account.

Least privilege must apply to the recovery mechanism itself:

| Privilege domain | Limits to consider |
|---|---|
| Target accounts | Only assigned accounts or resource groups |
| Environments | Separate production from development and other trust domains |
| Operations | Reset/replace credentials as needed; do not implicitly include shells, system-wide admin, or rights to read all secrets |
| Vault access | Only use recovery credentials and write managed objects per workflow |
| Connector config | Do not let requesters arbitrarily swap hostnames, accounts, or execution behavior |
| Lifecycle | Dedicated owner, protection, rotation, validity checks, and revocation method |

Where the target permits, use specialized delegated mechanisms or temporary JIT privileges instead of standing full-privilege admin accounts. If privileges cannot yet be narrowed sufficiently, document the trust scope and appropriate compensating controls; never treat the name `"reconcile account"` as a guarantee of minimal privilege.

Separate credential consumers, reconciliation requesters, approvers, and policy/connector editors according to risk level. Someone able to modify a connector to reset any account and then self-approve destroys control boundaries.

### Avoiding Unrecoverable Dependency Cycles

The reconciliation identity's own credential can also expire or desynchronize. Know who or what mechanism can recover it, how that authority is protected, and whether failure scenarios break both normal and rescue paths.

Do not assume an account can always self-recover when its own credential stops working. Break-glass or special re-issuance paths must be designed upfront with scope, authorized personnel, and evidence.

## 7. Reconciliation Workflow for Managed Passwords

A sample workflow includes the following gates. Exact ordering must match the product and protocol, yet each gate requires a clear outcome.

1. **Intake and triage:** identify signal, account, resource, urgency, and known/unknown causes.
2. **Verify preconditions:** rule out mis-mapping, connectivity failures, or locked accounts; check policy and approval.
3. **Coordinate:** block conflicting change tasks, record task ID and expected revision; handle new checkout requests per policy.
4. **Prepare:** inventory consumers, change windows, recovery capability, reconciliation identity, and how to hold the new credential safely.
5. **Execute:** generate/set the new credential via an authorized connector on the exact target account.
6. **Synchronize:** update the vault version with concurrency control; do not overwrite newer changes from another task.
7. **Verify target:** use an authorized mechanism to test a fresh authentication or equivalent state on the right resource.
8. **Update consumers:** reload, redistribute configuration, establish new connections, or roll out per application design.
9. **Reconcile:** confirm all sides and handle old credentials/sessions/privileges per policy, recording incomplete parts.
10. **Close task:** mark completion only to the proven level; retain evidence and root cause to prevent recurrence.

There is no need to return the new credential to the requester for manual verification if a broker or connector can execute the check. Checkout flows without plaintext disclosure can still be preserved during reconciliation.

If the product supports holding a pending version before changing the target, protect that pending state and avoid prematurely issuing it to consumers. If updating the vault after changing the target, plan how to handle failures in that update step. Do not assume all connectors share the same sequence.

## 8. Concurrency Coordination and Uncertain Outcomes

Reconciliation must coordinate with rotation, checkouts, manual operations, and other controllers. A lock keyed on secret ID may be insufficient if two different records point to the same target account. Coordination scope must rely on canonical identifiers of the resource and account actually being modified.

Required mechanisms may include:

- One active task per account within the coordinated scope.
- Task IDs and state to recognize retries of the same request.
- Revision checks or equivalent mechanisms when updating the vault to prevent overwriting newer state.
- Bounds on coordination-lock duration and handling for stale execution workers continuing after timeout.
- Periodic reconciliation sweeps to detect stalled tasks and out-of-band changes.

A distributed lock in the coordinator does not automatically stop a stale runner from changing the target password after losing its lease. Where protocol/target supports fencing or generation checks, use them to mitigate this; otherwise, acknowledge the limit and design appropriate coordination, cancellation, and state checks.

Similarly, vault revision checks protect the vault record, not external target operations. A successful conditional write must not be treated as proof that the entire distributed operation was atomic.

### Failure-Point Handling Table

| Failure point | Possible state | Behavior to design |
|---|---|---|
| Change not yet sent to target | No evidence target changed | Halt safely, release prep state, and log reason |
| Target returns explicit error | May be rejected due to permissions or policy | Verify error semantics; do not publish unaccepted credential |
| Timeout after sending request | Target may or may not have changed | Keep uncertain state; reconcile before retrying |
| Target changed, vault update failed | New credential may exist only in protected task state | Restore sync via designed mechanism without leaking value to logs/tickets |
| Vault revision already changed | Another task or newer change occurred | Do not blindly overwrite; determine ordering and target state |
| Vault and target match, consumers un-updated | Business operations may disrupt on new connections | Keep incomplete consumer items; roll out verified updates |

A password-reset operation is not necessarily idempotent regardless of API appearance. Retries may generate different passwords or hit password-history policies. Use exact connector semantics and task IDs rather than generating a new secret on every retry loop and losing track of which one is active.

Do not sequentially try multiple suspected passwords without bounds to find the working one. Beyond lockout risk, this expands where secrets are handled and obscures state. Use product/target-supported reconciliation procedures and protected recovery privileges.

## 9. Consumers, Change Windows, and Operational Recovery

Reconciliation for a service account can impact many consumers: replicas, batches, scheduled jobs, standby systems, or pipelines. Inventory infrequent consumers too, not just active connections.

| Consumer | What to verify post-reconciliation |
|---|---|
| Admin session broker | Fetches right version, connects to right resource, and applies permitted profile |
| Multi-replica service | Each replica receives new credential per reload/rollout mechanism |
| Connection pool | Can establish new connections; old connections do not mask config errors |
| Infrequent job | Has representative test or open acceptance item |
| Standby system | Holds permission to fetch new version and retains no unmanaged old config |

Update methods depend on the application: on-demand secret reads, agent delivery, config reloads, or controlled restarts. If application and target support only one password at a time, do not promise zero disruption without a verified cutover mechanism.

If the target supports multiple concurrent credentials, a bounded overlap window can migrate consumers. If alternating two accounts, verify permissions, object owners, audit trails, and blast radius of both. Do not assume all systems support this model.

### Recovery Is Not Necessarily Reverting to the Old Password

Once the target changed, restoring old consumer configs may only keep sending an invalid credential. Restoring an old vault backup also does not rewind the target account back to the same point in time.

Runbooks must specify:

1. Who decides to halt changes or shift to recovery.
2. How to identify the active credential or authentication mechanism without sending values over unauthorized channels.
3. How to restore consistent state, potentially using a different new credential rather than reusing the old one.
4. Which consumers need reload/rollout and criteria for service recovery.
5. How to handle running tasks, leases, sessions, and temporary privileges.

An old credential may be barred from reuse by policy or suspected compromise. In that case, prioritize establishing a safe new state and updating consumers per procedure, rather than trying to roll back to an unsuitable value.

### Reconciliation Does Not Replace Privilege Revocation

Changing a password typically does not terminate all authenticated sessions. Previously issued tokens, database connections, or privileges may survive. In compromise incidents, handle sessions, tokens, privileges, added keys, and residual access paths separately per system capabilities.

## 10. Reconciliation by Credential Type

Password-reset procedures cannot be copy-pasted unchanged to every credential. Analyze state and privileges per integration type.

| Credential type | Issues potentially needing reconciliation | Handling direction per platform capability |
|---|---|---|
| OS/directory/database password | Vault password rejected by target | Verify account, reset via delegated privilege, and sync consumers |
| SSH key | Managed private key mismatches authorized public key or login policy | Check key ID/fingerprint and trust config; install new/revoke old within scope |
| API key | Key ID disabled, secret lost, or permissions changed | Check state via management API; issue replacement key, migrate consumers, disable old when ready |
| Certificate | Expired, wrong identity, trust issue, or private-key mismatch | Issue/deploy cert per workflow; verify trust and handle suspected compromised keys |
| Dynamic credential/lease | Lease tracking lost, backend revoked, or inconsistent state | Reconcile with issuer; re-issue/revoke per supported mechanism; do not convert into static password |
| Workload/federated identity | Wrong subject, audience, issuer, lifetime, or trust | Fix trust/mapping in controlled way; re-issue tokens per procedure; handle old tokens if needed |

For SSH, hosts typically keep authorized public keys or trust a corresponding authentication mechanism; private keys cannot be reconstructed from public keys alone. If a private key is lost or exposed, use an appropriate key issuance/installation and revocation workflow rather than trying to "read it back" from the host.

For API keys, some services return the secret only at creation time. If the value is no longer retrievable, creating a new key may be needed instead of re-syncing the old value. Concurrent key limits, transition windows, and create/delete permissions depend on the service.

For certificates or tokens, distinguish cryptographic validity, trust, permissions, and revocation status. Issuing a new certificate does not automatically invalidate all older certificates or tokens. Revocation assurance also depends on how systems consume revocation info and lifetimes.

## 11. Outcome Levels, Evidence, and Metrics

A reconciliation report should clearly state how far verification reached. You can separate logical outcome levels:

| Outcome level | Meaning |
|---|---|
| Undetermined | Insufficient evidence to know whether target operation occurred or which credential is accepted |
| Vault–target synchronized | Managed credential verified at target per supported mechanism |
| Consumers verified | In-scope consumers successfully used the new mechanism/version |
| Old access handled | Residual credentials, sessions, tokens, and privileges handled per policy or explicitly excepted |

These levels are an operational governance model, not mandatory product status names. Do not report `"fully recovered"` when only a single connector login was confirmed.

### Minimum Evidence Based on Need

- Task ID, managed account, target resource, and secret ID.
- Triggering signal, root-cause classification, and pre-action state.
- Requester, approval, policy, and executing identity/connector.
- Relevant revision/version, request timestamp, and confirmation outcome.
- Verification method, actual target, result, and observation timestamp.
- Updated consumers, unverified items, and service impact.
- Supplementary revocation/rotation tasks, residual privileges, errors, and remediation.

Do not log old/new passwords, private keys, full tokens, or reconciliation credentials. Request IDs, versions, and verification outcomes typically suffice to link workflows without copying secrets into evidence systems.

Useful metrics include time from detection to verified sync, number of undetermined tasks, accounts experiencing repeated drift, un-updated consumer rate, and tasks outside permitted windows. Distinguish network errors, mapping errors, permission errors, and true drift so metrics do not drive wrong automated actions.

Repeated drift may indicate ongoing out-of-band operations, two controllers managing the same account, unsuitable policies, or consumers using stale configurations. Reconciling repeatedly without fixing root causes can mask a governance flaw or security incident.

## 12. Illustrative Scenario: Rotation Loses Response

An account `svc_settlement_prod` serves three replicas and one month-end job. The vault publishes revision `rev-41`. During rotation, the connector sends the password-change request and times out before recording full results. Later, one replica restarts and fails to log in; the two replicas with existing connections keep running.

### Appropriate Handling

1. Record the rotation result as undetermined; do not conclude the target never changed just because of a timeout.
2. Verify the right account/target, account state, network, and any task evidence retrievable via supported mechanisms.
3. Prevent another conflicting rotation/reconciliation for the same account within coordination scope.
4. Determine impact scope and replica/job update plan; fulfill preconditions to run reconciliation if needed.
5. Use the authorized reconciliation identity to establish a new credential via the connector workflow.
6. Sync the vault with revision checks, verify fresh login on the exact target, and update replicas per plan.
7. Test the month-end job via an accepted representative method or keep that item unaccepted.
8. Handle old sessions/privileges per policy, store outcomes, and investigate why rotation failed to complete.

Two replicas still running is not proof that `rev-41` remains valid. They may simply be holding connections authenticated prior to the change. Conversely, one failing replica is not enough to immediately reset the password if it merely read the wrong secret or could not reach the endpoint.

If another task updated the vault revision during recovery, the current task must not blindly overwrite it. Reconcile tasks and target state to determine the next step.

### How to Report Results

An accurate report might state: vault–target synchronized, three replicas successfully established new connections, month-end job unverified, and one investigation item open. This report is more accurate than simply writing `"reconciliation succeeded"` while unconfirmed dependencies remain.

## 13. Scenarios to Verify During Implementation

The checks below are for design or testing within authorized scope. Do not reset production credentials solely to prove a workflow branch.

| Scenario | Expected outcome |
|---|---|
| Current credential valid | No unnecessary reset; appropriate verification retained |
| Target unreachable | Verification outcome stays undetermined; not treated as password drift |
| Account locked | Classified accurately; unlocked only if separate policy/permission permits |
| Wrong environment/account mapping | Halts before changes; does not reset out-of-scope objects |
| Unauthorized requester or executor | Denied with evidence; no credential leaked |
| Credential drift confirmed and eligible | Executes on right target, synchronizes, and verifies outcome |
| Timeout after change request | Keeps undetermined state and reconciles before retry |
| Two tasks target same account | No concurrent mutations violating designed coordination semantics |
| Vault revision newer than expected | No overwrite; requires reconciliation |
| Reconciliation identity expired or wrong privileges | Halts/recovers via authorized path; no self-escalation |
| One consumer lacks new version | Consumer acceptance not closed; alerts and remediates |
| Reset after suspected compromise | Handles related sessions/tokens/privileges, not just password change |

Inspect error logs, payloads, and diagnostics to ensure no secrets leak. For verifying successful tasks, use evidence from targets and appropriate consumers; a green portal status alone does not prove the full chain completed.

## 14. Common Mistakes and Self-Check Questions

| Mistake | Consequence | Remediation |
|---|---|---|
| Resetting on every login error | Unnecessary credential changes; potential service outages | Diagnose mapping, network, account state, and versions first |
| Assuming reconciliation always reads passwords from target | Design mismatches system capabilities | Define reset/re-issuance/reconciliation mechanics per credential type |
| Unmanaged domain-wide recovery identity | Huge blast radius if compromised | Restrict resources/operations, protect, and manage dedicated lifecycle |
| Treating timeouts as certain failures | Retries may change again and desynchronize state | Retain undetermined outcome; reconcile per protocol |
| Two controllers managing one account | Credentials repeatedly overwritten and drift recurs | Lock coordination authority, check concurrency, detect out-of-band tasks |
| Updating vault only and reporting done | Credential may be invalid at target | Verification and execution evidence on the right resource |
| Using old connections to verify | Misses consumers unable to make new logins | Test fresh connections or equivalent verification mechanisms |
| Rolling back solely by restoring old vault | Vault mismatches target password again | Recover based on real state; reconcile across sides |
| Treating password reset as full privilege revocation | Sessions, tokens, or other keys remain active | Handle privileges and sessions/tokens per mechanism |
| Repeated reconciliation without investigation | Masks out-of-band changes or intrusion | Analyze root cause and fix underlying controls |

To self-check your design, answer:

1. What evidence distinguishes drift from network errors, mis-mappings, or locked accounts?
2. Who or which system holds authority to decide desired credential state?
3. Which accounts can the reconciliation identity reset, and who recovers that identity itself?
4. If a timeout occurs after the target changed, how is state determined and resynchronized without exposing secrets?
5. Can a stale runner continuing after losing its lease keep mutating the target?
6. How are infrequent consumers, standby systems, and existing connections verified?
7. Which sessions, tokens, or privileges may survive after resetting the credential?
8. Does reporting distinguish vault–target sync, consumer recovery, and residual privilege handling?

Credential reconciliation must operate as a controlled privileged recovery workflow. Outcomes carry value when the right account is handled, vault–target consistency is verified, consumers are updated, and remaining privileges are accounted for with evidence.
