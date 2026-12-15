# Post-use rotation

## 1. Why is ending a break-glass session not the end of the job?

Break-glass is an emergency privileged access mechanism when normal paths fail to meet system recovery needs. Operators may open an envelope holding a backup password, retrieve credentials from a vault, activate an emergency account, or use an approved backup authentication method.

Once a credential is retrieved for use, the set of places that may know or retain that credential changes. It may have appeared in the admin workstation's memory, connection tools, clipboard, session recordings, or temporary stores. This does not prove the credential was definitely compromised, yet it means it should no longer be treated as a never-used secret.

**Post-use rotation** is the process of replacing relevant credentials or authentication materials, handling persistent access, and updating recovery readiness after a break-glass use.

In privileged access management, the goal is not simply “password changed.” Required outcomes include:

- The old credential is no longer accepted anywhere within the handling scope.
- Sign-in sessions, tokens, or leases spawned from that use are handled per policy.
- New credentials are stored in the right place without creating a new exposure loop.
- The emergency access path still works when needed.
- Sufficient evidence exists to confirm who acted, what changed, and any remaining exceptions.

For example, an administrator uses an emergency account to fix the vault's network configuration. Once connectivity recovers, closing the SSH window does not invalidate the old password. Even after the password changes, an open SSH session may continue running. Both issues require separate verification.

## 2. Distinguishing the objects that need handling

### 2.1. Identity, credential, and session are three distinct layers

An emergency account is an **identity**. A password, private key, or authenticator device is a **credential** proving the right to use that identity. After successful authentication, the system may create a **session**, token, or temporary access form.

Changes at one layer do not automatically guarantee every other layer changes along with it.

| Object | Example | What to examine post-use |
|---|---|---|
| Identity | Emergency admin account | Account status, role groups, activation mechanism, and owner |
| Credential | Password, SSH key, client secret | Replace, invalidate, or destroy per credential type |
| Recovery method | Recovery code, backup unlock code | Mark code consumed, reissue set if needed, update custody |
| Session | SSH, RDP, web admin session | Terminate or invalidate via platform mechanisms |
| Token and lease | Access token, refresh token, dynamic secret | Revoke if supported, block use, or monitor until expiry |
| Added privileges | Temporary memberships, role assignments | Remove per approved scope |

Never infer “password change succeeded” means “all old tokens are dead.” Session and token handling depend on platform, token type, and how target services verify privileges.

### 2.2. Rotate, revoke, and disable are not synonymous

- **Rotate**: generate or set a replacement credential and transition to using the new credential.
- **Revoke**: render an issued credential, token, session, or privilege unaccepted via an appropriate revocation mechanism.
- **Disable**: prevent an identity or access method from continuing to be used.
- **Expire**: let validity end according to a configured deadline.

For instance, adding a new SSH public key does not revoke the old SSH key. If the old key remains authorized on a server, anyone holding the old private key can still sign in to that host.

Similarly, an ephemeral credential might have no “change value” action. Post-use work then involves stopping new issuance, handling active permissions and sessions, revoking per platform support, or controlling the remaining window until expiry.

### 2.3. Rotation scope must be clearly defined

Scope goes beyond an account name. Determine:

1. Which identity was used.
2. Which credentials or authentication methods were opened, retrieved, or entered into systems.
3. Which targets accept that credential.
4. Which sessions, tokens, temporary privileges, and background jobs may still exist.
5. Which recovery copies, sealed documents, or vault versions must update.

If an administrative password is shared across multiple devices, changing it on one device leaves handling incomplete. Long-term design should favor per-identity or per-asset credentials managed centrally rather than maintaining one secret across the infrastructure.

## 3. Which events trigger rotation?

A workable policy must state the workflow trigger, accountable owner, and closure criteria.

| Event | Handling direction |
|---|---|
| Static credential used to sign in | Execute credential replacement and handle remaining access |
| Secret opened or viewed yet sign-in failed | Treat secret as accessed; apply corresponding handling policy |
| Credential issued yet system proves never shown or used | Determine by evidence and policy, not self-attestation alone |
| Recovery code used | Do not keep relying on used code; check set regeneration and custody |
| Signs of credential compromise or compromised admin host | Switch to incident response; scope may exceed recorded use |
| Dynamic credential expired | Verify end of validity, handle sessions/privileges; skip unnecessary password resets |

“No successful sign-in” does not mean “credential was not exposed.” If a password was pasted into an untrusted jump host, authentication failing does not restore confidentiality.

Rotation deadlines should reflect risk, technical capability, and organizational workflow. No single minute count fits every system. Still, delays require a reason, owner, and specific review checkpoint; never let work turn into an open-ended reminder.

## 4. Preconditions before replacing credentials

### 4.1. Confirm execution authority and ownership

A break-glass use should tie to an incident ID or approved request. Subsequent rotation stays under that request's control scope.

Common roles:

| Role | Primary responsibility |
|---|---|
| Incident coordinator | Decides when to shift from recovery to cleanup; tracks residual risk |
| PAM operator | Replaces credentials and updates custody stores |
| Target system owner | Confirms impact on services, sessions, and dependencies |
| Verifier | Reconciles outcomes against acceptance criteria |
| Incident response team | Handles compromise indicators, preserves evidence, expands scope |

Dual control can be applied per policy. The goal is reducing the chance one person opens, uses, replaces, and verifies the whole lifecycle without independent checks.

### 4.2. Prepare a verified recovery path

Changing credentials mid-incident can break the last remaining access path. Before invalidating the active credential, know how to recover if the update fails.

Recovery paths may be another emergency account, out-of-band console, or platform-supported recovery method. They must:

- Match approved authority.
- Not depend entirely on the just-failed component.
- Have people and tools able to operate them in current conditions.
- Be testable without introducing uncontrolled risk.

Never “ensure safety” by deliberately leaving old credentials valid indefinitely. If an access path must temporarily persist during transition, manage it as a scoped, time-bound exception.

When an attacker is suspected of actively using a credential, blocking access may need priority over convenient pre-checks. Coordinators must weigh continued hijacking risk against recovery lockout risk rather than mechanically applying one fixed order.

### 4.3. Check the administrative environment and dependencies

Do not generate new credentials on an admin workstation suspected of compromise. Generating a new private key or typing a new password on that machine may merely trade one exposed secret for another exposed secret.

Before proceeding, determine:

- Whether a trusted admin machine or channel is available.
- Whether the vault and target connections are stable.
- Whether the rotation account has sufficient rights and depends on the credential being replaced.
- Whether automated jobs, services, or devices use this credential.
- Whether another worker is rotating the same identity concurrently.
- Whether needed logs are protected and whether revocation affects evidence capture.

If a background service runs under an emergency account, handle that dependency carefully. Never change the password assuming the service auto-updates. Post-incident, separate service identities from break-glass accounts to prevent recurrence.

## 5. Post-use rotation workflow

A workflow can be expressed through these states:

```mermaid
flowchart TD
    A["Record usage and scope"] --> B["Assign handler and coordination lock"]
    B --> C["Assess compromise and recovery path"]
    C --> D["Choose containment and transition order"]
    D --> E["Replace or revoke credential"]
    E --> F["Handle sessions, tokens, and temporary privileges"]
    F --> G["Verify across in-scope targets"]
    G --> H["Update vault and recovery packages"]
    H --> I{"Closure criteria met?"}
    I -->|Yes| J["Close with evidence"]
    I -->|No| K["Track exceptions or resolve errors"]
    K --> C
```

The diagram shows required work; it does not mandate always rotating credentials before revoking sessions. During active unauthorized access, revocation or isolation may be needed right at the containment step.

### Step 1: Record the usage

Tie the rotation request to the specific break-glass use. Record at minimum:

- Incident ID and usage ID.
- Identity and target assets.
- Who retrieved and used it.
- Retrieval, session start, and operation end timestamps.
- Credential type, vault version reference, and privilege scope.
- Whether exposure or compromise indicators exist.

Do not place passwords, private keys, recovery codes, or tokens into tickets. Use secret reference IDs, version IDs, and event IDs for reconciliation.

### Step 2: Halt new uses within handling scope

When suited to the incident, block new checkouts or continued use of the just-used break-glass path. Prevent two teams from rotating simultaneously or someone fetching an old version mid-transition.

Coordination locks may use per-identity locks, PAM maintenance states, or controlled changes. Never disable all emergency accounts at once if that removes total recovery capability.

If locks have leases, a worker losing its lease must not keep writing changes as if still owning the job. Automation should detect stale ownership to minimize concurrent runs overwriting each other.

### Step 3: Plan replacement by credential type

Specify the actual operations:

- Set a new password at the target system.
- Generate a new SSH keypair and remove the old public key from targets.
- Issue a new client secret, migrate consumers, and revoke the old secret.
- Replace certificate and private key when the private key risks exposure.
- Reissue recovery methods or update sealed packages.
- Revoke leases or terminate dynamic credential privileges per supported mechanism.

For systems allowing two concurrent credentials, decide whether to use an overlap transition window. This cuts disruption when updating dependencies, yet extends how long the old credential remains valid. Use only within accepted scope and enforce an endpoint.

For systems allowing only one valid password, never assume vault and target updates happen in one atomic transaction. Design detection and recovery for partial updates upfront.

### Step 4: Generate and apply the new credential

New credentials must be generated via proper mechanisms and protected throughout transfer.

Practical rules:

- Use vault generation or approved tools.
- Never reuse old passwords, other accounts' passwords, or tweak-a-few-characters rules.
- Keep secrets out of recordable CLI arguments, widely collected env vars, or diagnostic logs.
- Minimize human viewing of credentials when delivery over protected channels is possible.
- Avoid capturing secrets in screen recordings, transcripts, or command text.
- Apply to the exact target system and identified identity.

The order of updating storage vs. auth targets depends on platform capability. A pending version can be staged, set on the target, verified, and promoted to active. If the target updated while the vault did not, put the job in reconciliation-needed state rather than pretending everything completed.

### Step 5: Handle residual access

Check each category separately:

1. Open SSH, RDP, web, or console sessions.
2. Refresh tokens capable of minting more access tokens.
3. Still-valid access tokens.
4. Issued leases or temporary credentials.
5. Role assignments, memberships, or temporary elevations.
6. Background jobs started from the privileged session.

Changing a password might not terminate these accesses. If the platform offers “revoke sessions,” verify its actual scope: all sessions or a subset, any propagation delay, and whether it affects tokens cached at target services.

For self-contained tokens accepted by services until expiry, revoking at the identity system may be insufficient. Target-side blocking, policy edits, route isolation, or monitoring through the remaining validity window may be needed depending on design and incident demands.

Never kill a system process just because it appeared during an emergency session without understanding its impact. Identify valid recovery jobs, unneeded processes, and takeover owners.

### Step 6: Verify the new credential and removal of the old one

There are two separate questions:

- **Positive verification**: does the new credential work as designed?
- **Negative verification**: is the old credential removed from targets or no longer accepted?

Positive verification does not prove negative verification. Signing in with a new password does not rule out an old SSH key remaining authorized.

Prefer checking authoritative configurations, API states, and auth logs to confirm old credential removal. Only test authenticating with the old credential when necessary, authorized, and controlled. Do not retry repeatedly enough to lock accounts, scatter secrets, or trigger new incidents.

Verify across the exact scope: nodes, devices, identity providers, or config zones actually accepting the credential. Where replication or caching exists, determine completion per system mechanics rather than treating one host as representative of the whole infrastructure.

### Step 7: Update the vault and recovery packages

After reconciling targets and stores:

- Designate the exact active credential version in the vault.
- Block checking out old versions per policy.
- Remove temporary copies from controllable operational spots.
- Update out-of-band envelopes or recovery stores if they hold replaced material.
- Record custodian, location, seal ID, and update timestamp.
- Test the emergency access path using an approved method.

Keeping version history in a vault for governance does not mean permitting old credentials to be used. Control history read permissions and retention.

Never delete incident evidence just to claim “all copies erased.” Distinguish unneeded secret copies from evidence requiring preservation; evidence holding secrets must have restricted access and proper handling.

### Step 8: Close or hand off exceptions

Close only when agreed criteria are met. If one device remains un-updated or a token cannot be revoked, log it as incomplete work or an approved exception with risk mitigations.

A tool reporting “rotation completed” only proves the tool finished its programmed steps. Operators still need to determine which credentials, sessions, and targets that covered.

## 6. Differences by credential type

### 6.1. Administrative passwords

Change passwords at the authoritative auth source, then check effects of replicas, caches, and related local accounts.

If identically named domain and local accounts exist, never treat them as one single identity. Changing the password in one place may leave the other untouched.

Authenticated sessions can survive password changes. Use proper session management or revocation mechanisms instead of just closing client apps on a user's machine.

### 6.2. SSH keys

An SSH key replacement flow must cover both generating the new key and removing the old one:

1. Generate the new keypair in a trusted environment.
2. Distribute the new public key to the exact targets.
3. Verify new sign-in per approved privileges.
4. Remove the old public key from relevant authorization sources.
5. Handle remaining SSH sessions and multiplexed connections if within revocation scope.
6. Verify no target was missed.

Never copy an old private key to a newly named file and call it rotation. With SSH certificates, distinguish short-lived certificates from the underlying private key and the revocation checks hosts actually enforce.

### 6.3. API keys, client secrets, and service credentials

Some systems allow multiple simultaneously active secrets. Creating a new secret is then only the first step.

Identify consumers, roll out the new reference, monitor traffic, and disable the old secret. If a credential is used on a break-glass path, restrict distribution scope; avoid turning an emergency account into a daily multi-service account.

For access tokens issued from a client secret, rotating the client secret does not necessarily revoke those tokens. Examine token privileges and lifespans separately.

### 6.4. Certificates and private keys

If addressing potential private key exposure, reissuing a certificate over the same private key fails to remove the risk. A fresh keypair plus plans for updating trust or mappings are required.

Certificate revocation also depends on relying-party checks. CRL or OCSP does not ensure every client stops accepting immediately; caches, latency, or clients skipping checks can occur.

Completion evidence must reflect how systems actually check credentials, not merely CA issuance status.

### 6.5. Recovery codes and backup authentication factors

Recovery codes may be single-use or part of a batch, depending on platform. After use:

- Confirm the consumed code is invalidated per platform mechanics.
- Determine if regenerating the entire batch is required.
- Update recovery packages and retire managed old copies.
- Verify custodians and retrieval for the next emergency.

If backup authentication hardware or authenticator seeds are suspected exposed, handle that auth factor rather than only changing passwords. Unenrolling and re-enrolling factors requires an appropriate recovery path to avoid locking out the emergency account.

### 6.6. Dynamic credentials and JIT privileges

Short-lived dynamic credentials reduce the need to maintain static long-lived secrets, yet they do not eliminate post-use work.

Verify leases, expirations, and granted privileges ended. Sessions or resources created while privileges were active can outlive the credential itself. Check those changes within usage scope.

Never extend TTLs just to delay cleanup. When emergency work continues, require an explicit, logged extension decision.

## 7. Automating without skipping verification

A PAM system can trigger rotation upon checkout or session end. Automation helps when it maintains explicit state, error handling, and real evidence.

### 7.1. Required properties

- Each rotation carries an operation ID and links to the break-glass use.
- Per-identity coordination prevents conflicting parallel runs.
- Steps can resume after failure without spawning uncontrolled extra credentials.
- Secrets never appear in logs, exceptions, or notifications.
- Never blindly retry credential replacement when prior success is unknown.
- Separate “applied at target” from “reconciled with vault.”
- Alert and assign owners when overdue or needing manual intervention.

“Idempotent” here does not mean generating a brand-new password on every retry. It means the same request processes consistently, tracking finished steps without losing track of the active valid version.

### 7.2. Pseudocode for a single processing run

The snippet below illustrates orchestration, not executable commands or a specific product's API. Functions must map to real platform capabilities.

```text
function close_break_glass_use(use_id):
    record = load_use_record(use_id)
    operation = get_or_create_rotation_operation(use_id)

    ownership = acquire_identity_ownership(record.identity)
    try:
        verify_ownership_is_current(ownership)
        plan = build_plan(record, operation)

        assert plan.authorized
        assert plan.recovery_or_containment_decision_recorded
        assert plan.execution_environment_trusted

        if operation.outcome_is_uncertain:
            reconcile_target_and_vault_without_logging_secrets()
            if state_is_still_uncertain:
                mark_needs_reconciliation()
                notify_owner()
                return

        if plan.requires_immediate_containment:
            contain_access_using_supported_controls()

        if plan.requires_replacement_credential:
            staged_reference = get_or_create_staged_secret(operation)
            apply_or_reconcile_target_credential(staged_reference)
            record_target_update_result()

        handle_sessions_tokens_and_temporary_grants(plan)
        verify_new_access_if_applicable(plan)
        verify_old_access_removed_across_scope(plan)
        reconcile_active_vault_reference(plan)
        update_recovery_material_and_custody(plan)

        if all_closure_conditions_verified():
            mark_closed_with_evidence_references()
        else:
            mark_open_with_owner_and_due_time()
    finally:
        release_identity_ownership(ownership)
```

Secrets in pseudocode are represented by protected references. Never turn reference IDs into an excuse to print actual values to logs during error handling.

### 7.3. Handling duplicate events and lost messages

A session-end event may be sent multiple times or dropped. Relying on a single callback is therefore insufficient.

Combine:

- Usage IDs to deduplicate events.
- Queues with acknowledgments and policy-based retries.
- Reconciliation jobs spotting unclosed uses.
- Alerts when credentials stay checked out past allowed durations.
- Drift checks between PAM state and target systems.

If an application receives no reply after a password-change call, the logical state is “outcome unknown.” Never infer the target stayed unchanged and immediately generate another secret.

## 8. Real-world scenario: recovering the vault after a network outage

### 8.1. Situation

A routing error cuts operations off from the vault. An approved administrator uses a local emergency account on a network management host to fix configuration.

The password came from an out-of-band recovery package. During fixes, a console admin session opened and an SSH session connected to the relevant device.

Once routing works again, the team must finish the break-glass lifecycle.

### 8.2. Defining scope

Operations records:

- Local emergency account used on one network management host.
- Recovery package opened.
- One console session and one SSH session involved.
- No compromise indicators found at assessment time.
- An independent out-of-band console path is usable if password update fails.
- Credential not permitted for background services.

If investigation shows the password was also copied to another device, expand scope before concluding completion.

### 8.3. Illustrative handling sequence

| Milestone | Action | Condition to observe |
|---|---|---|
| Network fix ends | Reconcile assets and opened sessions | Miss no related target or session |
| Rotation prep | Assign operator, confirm recovery console | Able to recover if update fails |
| Credential swap | Generate new secret and update target via trusted admin channel | Target confirms action with version reference |
| Access cleanup | End unneeded sessions | Do not merely close client windows |
| Verification | Test new access path and verify old credential removed | Covers exact auth sources and targets |
| Recovery update | Replace sealed package, reconcile vault | Package ID, custodian, and version match |
| Close request | Attach secret-redacted evidence | All closure criteria show results |

Milestones do not mandate fixed minute counts. Operations must attach deadlines based on incident risk and real technical capability.

### 8.4. Indicators that closure cannot occur yet

Completion cannot be declared if:

- The new password works yet old-copy status is unconfirmed.
- Old SSH sessions still run without a handling decision.
- The vault serves a different credential than what the target accepts.
- The sealed recovery package still holds old info.
- The team cannot explain an identity authentication occurring after expected revocation time.

If unauthorized activity is found, rotation becomes part of incident response. Hunt for privileges, accounts, keys, or persistence mechanisms an attacker may have created; rotating the initial credential alone will not remove them.

## 9. Common errors and recovery

| Error | Risk | Handling |
|---|---|---|
| Target changed, vault un-updated | Unknown which credential is valid | Hold in reconciliation-needed state; use protected refs or recovery path to identify and sync |
| Vault activated new version, target un-updated | Checkouts return unusable credentials | Keep request open; reconcile target state and served version |
| Some targets updated, others failed | Old credential remains valid on missed hosts | Log per-target outcomes, isolate if needed, continue owned handling |
| Lost response after change command | Unknown whether command succeeded | Check state before retrying; do not spawn consecutive secrets |
| New credential written to logs | Replacement secret may also be exposed | Restrict evidence access, run secret-exposure workflow, rotate again cleanly |
| Unrevocable tokens remain | Privileges can persist until expiry | Apply platform-supported controls, watch remaining window, keep open |
| Two people rotate concurrently | Target and vault versions diverge | Halt conflicting writes, assign owner, reconcile real outcome |
| New emergency path does not work | Cannot recover in next incident | Fix before closing; storing in vault alone is insufficient |

### Do not recover by reinstating a suspected exposed secret

When rotation breaks access, a common reflex is resetting back to the old password. If that password was treated as potentially exposed, resetting it reintroduces risk.

A better approach uses the prepared recovery path to set a different new credential and reconcile the vault. If an extreme exception is forced, it requires an explicit incident response decision—never hide exceptions under a “rollback succeeded” label.

Configuration backups also merit care. Restoring an old snapshot or config can resurrect old credentials, public keys, or account states. Post-restore, reconcile access controls against current state.

## 10. Evidence and completion criteria

### 10.1. Evidence to retain

An adequate record typically includes:

- Incident ID, usage ID, and rotation operation ID.
- Identity, target scope, and credential type.
- Operator, verifier, and timestamps with clear timezones.
- Before/after version references in the custody store.
- Application results per target.
- Handling results for sessions, tokens, leases, and temporary privileges.
- Verification results for new access and old path removal.
- Reference to the updated recovery package.
- Exceptions, owners, deadlines, and risk mitigations.

Do not put the hash of a weak password into a ticket as a substitute for storing the password. Exposed hashes still aid offline password guessing. Proper evidence uses event IDs and custody-system references, not data aiding secret recovery.

Example of a secret-scrubbed record:

```yaml
incident_id: INC-DEMO-042
break_glass_use_id: BGU-DEMO-017
identity_ref: emergency-admin-network
rotation_operation_id: ROT-DEMO-017
credential_kind: password
target_scope:
  - network-management-host
new_secret_reference: protected-reference-version-new
target_update: verified
vault_reconciliation: verified
sessions_handled: verified
old_credential_removed: verified
recovery_package_updated: verified
verification_evidence_ref: EVIDENCE-DEMO-017
remaining_exceptions: []
closure_state: closed
```

This example only illustrates structure. In real systems, each “verified” outcome must link to evidence and the verifying human or component.

### 10.2. Closure checklist

- [ ] Identity, credential, and target asset scope defined.
- [ ] Credential replaced or handled appropriately for its type.
- [ ] Credential store and auth targets reconciled.
- [ ] Old credential removed across handling scope.
- [ ] Sessions, tokens, leases, and temporary privileges resolved.
- [ ] No unmanaged operational copies remain within controllable scope.
- [ ] Recovery packages and emergency paths updated and verified.
- [ ] Evidence contains no misplaced secrets.
- [ ] Exceptions resolved or policy-accepted with owners and deadlines.
- [ ] Accountable person confirmed closure.

Approved exceptions must not be scrubbed from metrics. Distinguish “closed per policy with exceptions” from “all verifications complete” so readers grasp residual risk.

## 11. Tracking operational effectiveness

Counting successful password resets easily creates false confidence. Track lifecycle metrics instead:

| Metric | Meaning |
|---|---|
| Time from usage end to old credential removal | Post-use exposure window |
| Percentage of uses fully reconciled | Process coverage |
| Rotations needing manual reconciliation | Drift/uncertainty between PAM and targets |
| Sessions or tokens valid past expected cutoff | Quality of residual access handling |
| Un-updated recovery packages | Risk of failing break-glass next time |
| Overdue exceptions | Tracking of incomplete work |
| Suspicious authentications post-revocation | Potential missed credentials or persistence mechanisms |

Define start and end points for each metric. “Rotation time” might measure only the password-reset API call, while real risk persists until old credentials and related privileges stop working.

Post-rotation auth logs must be interpreted by event type. A successful sign-in under the identity does not prove the old credential still works unless logs specify credential method or version. Reconcile event sources, sessions, and config changes before concluding.

## 12. Thought exercise

Consider an emergency account with a static password. An administrator used it to open a web admin session and create an access token for config fixes. The password rotated cleanly and the vault updated, yet the token stays valid for two hours and the out-of-band recovery package has not changed.

Determine:

1. Which parts of the workflow are complete?
2. Why can the overall usage not yet be considered handled?
3. What evidence must be gathered before picking an action for the token?
4. If revoking the token stops an active recovery job, who decides and what gets recorded?
5. How should the recovery package be updated without leaking the new secret outside protected channels?

Analysis guide:

- The password credential and store updated, yet proof that the old password is rejected across scope is still needed.
- The token and web session are separate objects; password rotation does not prove they expired.
- Know the token type, privilege scope, revocability, and how target services enforce expiry or policy.
- Coordinator and system owner must weigh impact vs. risk, setting time limits if part of the access must stay briefly.
- Recovery packages must update via approved custody procedures with verification, without sending new secrets into tickets.

## 13. Key takeaways

Post-use rotation is the stage that restores the control state of the break-glass path. It covers replacing credentials when needed, revoking or handling remaining access, reconciling stores with targets, and ensuring emergency access works next time.

Three practical questions determine process quality: **where does the old credential still work, what privileges remain from that use, and has the new recovery path been verified?**

Only when these questions have answers backed by proper evidence do operations have grounds to close post-use tasks.
