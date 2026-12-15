# Network Device Password Rotation

## 1. Objectives and Scope

Network device password rotation is rotating passwords used to administer network devices such as routers, switches, firewalls, VPN appliances, or load balancers. In Privileged Access Management (PAM), the process must coordinate the vault, connectors, devices, and parties using the account.

The goal does not stop at having the device accept a password-change command. You must ensure the new value is protected, can authenticate a fresh session, is effective at the right identity source, is persisted per device mechanisms, and is properly used by consumers. For multi-node clusters, you must also know which nodes the change reached.

For example, PAM changes a local account password on an active firewall without saving configuration or syncing to standby. An old administrative session remains active and the connector reports success. When the device reboots or fails over, the password may revert to a state differing from the vault. This is a credential lifecycle failure even though the initial command returned no error.

This lesson belongs to the Password rotation chapter, focusing on administrative accounts and service identities on sensitive network infrastructure. Implementations must connect with least privilege, JIT/JEA privileges where appropriate, vaulting, session monitoring, and evidence for auditing and incident response. State names and models below are references, not universal commands or APIs across all device vendors.

## 2. Identifying the Exact Password Type to Change

Before creating a rotation job, identify the authoritative credential management location and its function.

| Secret Type | Management or Usage Location | Distinctions to Make |
|---|---|---|
| Local account password | Account database on device or cluster | May be per-node or synchronized, depending on platform |
| Centralized AAA account password | Central identity system or authentication service | Changing on device may not affect the password in use |
| Privilege escalation password | Step transitioning to privileged mode or role | May differ from initial login password |
| Shared secret between device and AAA service | Trust relationship between client and auth server | Not an admin user password; requires two-sided coordination |
| Management tool credentials | NMS, config backup systems, automation, or API clients | Have multiple consumers, caches, and active sessions |
| Other protocol secrets | Monitoring credentials, protocol keys, or service secrets | Have separate lifecycles and dependencies; do not arbitrarily bundle into admin password rotation jobs |

AAA stands for Authentication, Authorization, and Accounting. A device may use multiple identity sources in a method list. Fallback behavior depends on configuration and platform; do not assume a centralized AAA rejection automatically falls back to a local account.

A local account and a centralized account may share the same name yet be two distinct identities. If a login test goes through AAA, its success does not prove the newly changed local password works. Know the actual authentication source in use.

Login passwords and privilege-escalation passwords must not be assumed identical merely because both belong to one device. If the connector needs both, references and versions must be managed consistently per supported workflows.

## 3. Inventorying Devices, Accounts, and Dependencies

Each rotation target needs sufficient information for identification and coordination.

| Information Group | Content to Define |
|---|---|
| Resource | Device or cluster ID, network role, environment, tenant, and owner |
| Management endpoint | Management address, API or protocol, network path, and allowed sources |
| Target identity | Account name, local vs. centralized, domain or authoritative source |
| Privileges | Login rights, password-change rights, config-save rights, and required task level |
| Platform | Device family, software version, connector profile, and tested capabilities |
| Configuration | Whether changes take effect immediately or via candidate/commit; persistence and rollback |
| Cluster | Nodes, per-node addresses, sync mechanism, shared vs. per-node accounts |
| Consumers | Brokers, scripts, NMS, config backups, automation tools, and authorized users |
| Recovery | Independent management path, accountable handler, window, and stop conditions |

A virtual management address may route only to the currently active node. Testing via that address does not prove standby or every stack member is in the right state. You need a binding list linking credentials, accounts, and each impacted resource.

If multiple records or automation systems manage the same account, unify lifecycle control. Two jobs rotating the same password can leave the vault and device continually out of sync, even if each job executes valid commands individually.

Consumers are not limited to interactive session users. A configuration backup system running on weekends may still hold the old password and lock out the account after rotation closed. Know reload methods, cache lifetimes, and low-impact per-consumer verification.

## 4. Preflight and Management Boundaries

```mermaid
flowchart LR
    O[Device owner / coordinator] --> P[Rotation policy and plan]
    P --> V[Vault and operation ledger]
    V --> C[Authorized connector]
    C --> M[Device management plane]
    M --> R[Running / candidate config]
    R --> S[Persistent config per platform]
    M --> H[Related nodes and auth sources]
    B[Broker / consumers] --> V
    B --> M
    C --> E[Secret-free audit]
    B --> E
```

Before making changes, verify the management path uses protected protocols and validate host identity via host keys, certificates, or appropriate trust mechanisms. Do not downgrade to unprotected protocols or disable host verification when a connector encounters errors.

The rotation identity needs only permissions suited to the account, operation, and device scope. Password-change rights should not automatically include permission to modify all network policies. Where config-save or broad admin rights cannot be separated on the platform, document the limit and add compensating operational controls.

Confirm maintenance window conditions, device health, other configuration operations, and independent recovery paths. A console session relying on the same failing AAA source is not necessarily an independent recovery path. Verify both permissions and reachability of that path per authorized procedures.

Rotation is a management-plane change, yet command errors or improper config saves can impact network services. Connectors must not simultaneously alter routing, firewall policies, or out-of-scope configuration merely for login convenience.

## 5. Preparing Passwords and Connector Profiles

New passwords must be generated by a trustworthy mechanism, meeting organizational policy and actual device limits. Limits may involve length, character sets, password history, or input handling over APIs and CLI. Verify limits in an authorized environment before production rollout.

Do not generate a value and then truncate, strip whitespace, or substitute characters just so the connector can send it. Transformation can leave the vault holding one value while the device receives another. Do not silently degrade strength; select compatible character sets and lengths directly in the generation policy.

Connector profiles must match the platform, software version, and management method. For interactive CLI, handle command modes, prompts, pagination, confirmations, syntax errors, command authorization, and unexpected responses. A returned prompt does not prove the command applied properly.

Some interfaces distinguish entering a new plaintext password from entering an encrypted or hashed representation. Do not copy strings from configuration and treat them as plaintext login passwords. Reading and writing must follow platform semantics; do not guess from a field label or transform formats beyond supported capabilities.

Secrets passing through a connector can appear in config command lines, terminal echo, traces, or exceptions. Protect these points before data reaches logs, session recordings, and support systems. Store version references and result codes, not full commands containing passwords. Masking in a log viewer is insufficient if raw streams still contain the value.

## 6. End-to-End Rotation Process

### 6.1. Creating Operations and Protecting Candidates

A typical process includes these steps:

1. **Confirm scope:** exact tenant, device, identity source, account, and password type; valid policy and change window.
2. **Coordinate:** acquire execution rights over the account and related configuration resources, verifying no conflicting rotation or change exists.
3. **Preflight:** verify management path, trust, account state, operation rights, consumers, and recovery plan.
4. **Stage version:** generate and store candidate password in the vault under recoverable protection; attach operation ID and required revision.
5. **Apply:** connector performs the exact credential change per profile without altering out-of-scope configuration.
6. **Verify:** create a fresh session using the exact candidate from the vault, exact authentication source, and minimal test task.
7. **Complete config:** commit, confirm, or persist per platform, then verify outcomes and related nodes.
8. **Publish:** update issued version under defined conditions, preventing overwrites by another operation.
9. **Migrate consumers:** reload credentials, test with fresh connections, and check functions per consumer.
10. **Close:** handle old permissions or sessions per policy, store evidence, release coordination lock, and monitor post-change.

The order among apply, commit, and verify must adapt to the platform. Some devices use new config only after commit; others immediately change the running value; some require confirmation before a timer to prevent auto-rollback. Do not impose one rigid command sequence on every device.

For single-password systems, the gap between changing the target and migrating consumers can cause auth errors. Have a plan to pause, coordinate, or transition as supported by the platform. Do not assume devices accept two passwords simultaneously for zero-disruption changes.

### 6.2. Tracking State Rather Than a Single Success Flag

The following pseudocode illustrates processing boundaries, not CLI commands or complete implementation code:

```text
rotate_network_account(binding, expected_revision, operation_key):
    authorize_current_scope(binding)
    operation = get_or_create_idempotent_operation(operation_key, binding)
    require_no_conflicting_change(operation)
    validate_management_path_and_recovery_plan(binding)

    candidate = stage_protected_password(operation)
    outcome = connector.apply_password(binding, candidate)
    if outcome is uncertain:
        record_unknown_outcome(operation)
        return pending_reconciliation

    require outcome.accepted
    verify_fresh_authentication_using_candidate(binding, candidate)
    complete_commit_or_persistence_if_required(operation)
    verify_durable_and_cluster_conditions(operation)
    publish_version_conditionally(expected_revision, operation, candidate)
    validate_consumer_transition(operation)
    record_completion_with_evidence(operation)
```

Define step conditions and profile-appropriate ordering clearly. Do not hold database transactions open across long network calls; operation state should be persisted at recoverable checkpoints. Coordinating remote operations and atomically updating the vault are distinct responsibilities.

Idempotency prevents a retry from accidentally creating another operation, yet it does not guarantee a device-side command ran only once. Connectors must inspect state or reconcile outcomes. Expiring locks also do not stop a stale actor from continuing to modify a device; designs need mechanisms to manage that per platform capabilities.

### 6.3. Verifying with a Fresh Session

Sessions logged in prior to password change usually do not re-authenticate merely because a credential changed. A planned session may be kept open to assist recovery, but do not use it as evidence the new password works.

Establish an independent session using the vault-stored candidate, not a value in an operator's private memory or an old multiplexed connection. Verify exact device identity, account, and authentication source. If the account has a separate privilege escalation step, verify each step per granted connector capabilities.

Functional checks should be permitted minimal reads of identity or status. If login succeeds but a command fails due to command authorization, record this as an action-permission error; do not automatically elevate full privileges just to report success.

If verifying a local account when normal ingress always uses AAA, have a platform- and policy-approved local verification method. Do not take down production AAA to force fallback during routine rotation jobs. Where reliable verification is unavailable, record clearly that the binding is not yet fully verified.

## 7. Running Config, Commit, and Persistence

### 7.1. Understanding Platform Semantics

On some devices, changes take effect in running configuration and then require saving to survive reboot. Other platforms use candidate and commit models or auto-persist via their own mechanisms. Do not assume all devices share running/startup pairs or identical save operations.

Track distinct milestones:

| Milestone | Required Evidence |
|---|---|
| Operation accepted | Result parsed by connector per profile, not merely a prompt returned |
| New credential authenticates | Fresh session using right version and identity source |
| Commit or confirm completed | Operation status on device per supported mechanism |
| Persisted | Evidence relevant configuration was written per platform semantics |
| Cluster compliant | Sync status and checks across relevant bindings |

If the platform auto-rolls back after an unconfirmed timeout, track the deadline and confirmation result. Logging in with the new password before rollback triggers is insufficient to declare the change durable.

### 7.2. Do Not Blindly Save Out-of-Scope Changes

A save or commit operation may include other pending configuration changes, depending on the device. Coordinate with configuration owners, check for conflicting changes, and verify approved scope. Do not automatically save all pending edits just to persist the new password.

If snapshots or diffs are needed for recovery, protect them as sensitive data: configs can hold accounts, hashes, shared secrets, and infrastructure details. Do not dump entire config contents into logs to prove a save occurred. Store appropriate evidence and references to protected artifacts when needed.

Do not reboot production devices as a default test after every rotation. Confirm persistence via supported mechanisms; reboot testing requires a separate operational plan, scope, and window.

### 7.3. When Runtime Changed but Persistence Is Incomplete

Maintain clear transitional state. The candidate password must remain protected and accessible to authorized recovery components while normal issuance follows the defined plan. Do not mark complete or blindly revert to the old password before knowing which value the target currently accepts.

If the save operation times out, the outcome may also be unknown. Reconcile device and operation state before resending changes. Declare completion only when committed durability criteria pass, or report clear remaining exceptions.

## 8. HA Appliances, Stacks, and Multi-Node Clusters

### 8.1. Identifying the Actual Unit of Rotation

In multi-node systems, accounts may be per-member local, cluster-synchronized objects, or centralized external identities. Coordination units must follow where credentials are actually managed, not merely IP address count.

If config is automatically synced, two independent jobs changing the same account on two nodes can collide. If accounts are per-node, changing active leaves standby untouched. Connector profiles and binding metadata must accurately represent that model.

Track at least node role, management endpoint, authentication source, verified version, persistence state, and required sync. Do not store passwords or hash contents in tracking tables just to differentiate nodes.

### 8.2. Planned Cutover and Per-Binding Verification

Ordering across active, standby, or other members depends on platform and sync model; no single order fits every cluster. Plans must ensure all management paths are not lost simultaneously and include stop conditions if the first node fails checks.

When per-node endpoints exist, verify exact node identity and trust. A new session through a virtual IP proves only the current ingress path, not bindings on other nodes. If a node cannot be tested directly by design, document the limitation and approved alternative evidence.

If one node uses the new password while another has not synced, keep transitional state, restrict competing tasks, and reconcile cause. Do not generate extra cluster passwords or split a shared object into multiple values unsupported by the target model.

Do not force failover solely to test passwords in a routine job. Failover testing is a separate operational activity performed only under authorized plans. Routine evidence must rely on platform-supported methods and documented boundaries.

## 9. Integrating with AAA and Emergency Accounts

### 9.1. Centralized Account Rotation

If devices authenticate via a central service, changing that account's password must occur at the authoritative source. One change may affect numerous devices and non-network systems. Inventory consumers across the centralized identity scope rather than letting each device rotate to a different value.

Verify against the exact AAA source and related evidence. A same-named local account can mislead testers. Do not intentionally make AAA unavailable to prove fallback works unless part of an authorized test plan.

Command authorization may also be governed by AAA. If the connector can log in yet lacks permission to edit accounts or save config, address specific action privileges per policy. Do not strip authorization controls or assign global admin roles automatically.

### 9.2. Shared Secrets and User Identities

Shared secrets between devices and AAA services represent a different relationship from admin user passwords. Uncoordinated one-sided changes can break authentication or accounting depending on integration mechanisms.

Maintain separate managed objects, dependency scopes, transition sequences, and checks for that secret type. Do not bundle shared secret changes into local password rotation jobs merely because both appear in the same device config section.

### 9.3. Emergency Local Accounts

Emergency accounts need separate owners, usage rights, access paths, privilege durations, and evidence. A private management path or console is insufficient if login still depends entirely on a failing component.

When rotating the primary authentication source, know which recovery paths remain operational. Do not simultaneously change all primary and emergency credentials without a sequence protecting manageability. If an emergency credential is suspected exposed, address it by risk; do not keep it indefinitely just because it is a fallback.

After break-glass usage, handle privileges, sessions, and rotation per policy. Closing a checkout window does not prove the user forgot or deleted the password they read.

## 10. Partial Failures and Handling Approaches

| Situation | State to Preserve | Appropriate Action to Consider |
|---|---|---|
| Unreachable or host trust mismatch | No valid management path established | Diagnose network and target identity; do not disable trust checks |
| Candidate password fails policy | No valid change confirmed | Fix generation policy or profile; do not truncate strings |
| CLI returns prompt with syntax or auth error | Application unproven | Classify response, inspect action step and exact privileges |
| Password change times out | Outcome unknown | Reconcile operation, device state, and grounded candidate |
| Fresh session logs in, save/commit times out | Runtime verified, persistence unknown | Inspect and complete exact operation; do not report complete |
| Auto-rollback may have triggered | Change state requires re-determination | Check commit or rollback per profile and bounded auth |
| Active passes, standby unknown | Cluster criteria unmet | Halt progression per plan, address missing binding and sync |
| Vault unpublished though target changed | Transition incomplete | Complete known version conditionally; avoid rotating target again |
| A consumer holds old password | Dependency unmigrated | Stop bad-attempt source, fix loading, test with fresh connection |
| Suspected exposure or out-of-band change | Requires investigation and privilege review | Revoke or replace, reconcile sessions, and protect evidence |

### 10.1. Retries Must Not Increase Desynchronization

A change timeout does not prove the device did not execute it. Keep the protected candidate and operation ID, checking outcomes via platform-permitted mechanisms. Do not repeatedly reset with new values or test all historical versions.

Authentication checks can also trigger account lockouts. Budgets must sum across all consumers and connectors sharing the identity. If a backup tool continuously retries the old value, a connector making only a few checks can still push over the lockout threshold. Stop retry sources and fix dependencies before unlocking under granted authority.

### 10.2. Recovery Does Not Default to Restoring the Old Password

If the new password works while consumers fail, transition can be completed by fixing consumers. If reset via an independent management identity is required, that privilege must be properly scoped and results saved and re-verified.

Do not restore old values when suspected compromised, revoked, or violating policy. Even when rollback is allowed, it still must execute on the device, accounting for persistence and consumers; flipping a vault pointer does not change target state.

Restoring old configuration can also resurrect old credentials or drift the vault from the device. After restoration, reconcile authentication sources, account states, and scheduled rotations. Config backups must be protected since they may hold auth data or forensic clues; do not wipe everything to conceal incidents.

If normal paths are unavailable, escalate to the device owner or use prepared break-glass under permitted conditions. Do not switch to an unauthorized broad shared platform account.

## 11. Example: HA Firewall Changed Runtime with Unknown Persistence

Suppose a firewall pair has a local account managed under a confirmed cluster profile. The plan requires checking credentials on both management bindings and corresponding persistence evidence. Broker and config backup tools are coordinated in the transition window.

The vault protected V12 as candidate, with V11 as the published version prior to change. After execution, both nodes authenticate V12 via fresh sessions, but persistence response from the second node is lost. Illustrative metadata might look like:

```json
{
  "credential_ref": "cred-fw-cluster-local-admin",
  "operation_ref": "rotation-fw-241",
  "published_version_ref": "version-011",
  "candidate_version_ref": "version-012",
  "state": "PERSISTENCE_UNKNOWN",
  "normal_consumers": "HELD_BY_CHANGE_PLAN",
  "bindings": [
    {
      "resource_ref": "fw-node-a",
      "fresh_authentication": "VERIFIED_V12",
      "persistence": "CONFIRMED"
    },
    {
      "resource_ref": "fw-node-b",
      "fresh_authentication": "VERIFIED_V12",
      "persistence": "UNKNOWN"
    }
  ]
}
```

This is synthetic metadata, not a device API, and contains no secrets. V11 remains the old published reference yet is not issued for new sessions during the planned transition hold. Authorized recovery components must access the exact candidate and operation state.

The response team does not generate V13 to rerun the whole job. They reconcile node B's persistence state using profile-supported methods, determining whether the operation finished or needs completion, while protecting against concurrent config edits.

Once persistence and sync conditions confirm, the process publishes V12 under the current operation and revision. Broker and backup tool load the new version, establish fresh connections, and pass functional checks. Only after handover conditions pass is status closed complete.

If node B cannot be determined or auto-rollback is pending, keep incomplete status and escalate to the accountable owner. Do not force failover, reboot, or skip durability evidence just to make the dashboard green.

## 12. Evidence and Post-Rotation Monitoring

Evidence must link change request, actor, tenant, credential, versions, device or cluster, operation, and consumers. Separate timestamps for apply, fresh auth, commit, persistence, sync, and consumer cutover rather than logging one "password changed" event.

Useful data includes:

- Object and version references, operation ID, profile, and account scope.
- Device or node IDs, actual authentication source, and tested management endpoints.
- Timestamps, structured outcomes, error codes, and unknown states if any.
- Persistence, commit, or sync evidence per platform capabilities.
- Per-consumer results, probe counts, and authorized recovery actions.
- Publication decision, approving actor if applicable, and handover outcomes.

Do not store passwords, raw sessions containing secret commands, or full configs in ordinary audit logs. If snapshots must be kept for recovery, store them in a protected location and reference them in the change record.

Check log sources on devices, connectors, brokers, AAA services, and central aggregators. Password entry commands can flow through accounting or traces depending on platform behavior; client-side redaction does not protect copies already written elsewhere. Use dummy data in authorized tests to inspect logging paths and choose proper controls rather than disabling all accounting to avoid leaking secrets.

Monitor remaining states such as unknown persistence, unverified nodes, consumers still using old versions, lockout errors, and post-restore drift. A successful auth check must bind to timestamp, version, and binding; do not treat it as proof the password will stay valid forever.

After device software or connector upgrades, prompt recognition, errors, commits, and password policies may change. Re-verify profiles within change scope before expanding rollout. Do not rely on past job success to ignore changed integration behavior.

## 13. Design Test Matrix

Perform these tests in authorized environments and scopes using lab accounts or credentials. This lesson does not call for inducing failures on production devices.

| Scenario | Required Behavior | Evidence to Inspect |
|---|---|---|
| Same-named local and AAA accounts | Verify exact source; do not treat AAA result as local proof | Verified authentication source and binding |
| Host key or certificate mismatch | Halt at trust step; do not lower protection | Decision and no credential sent to unverified target |
| Password has unsupported characters or length | Caught by policy and profile; no silent truncation or edits | Validation results and protected version |
| CLI returns prompt with syntax error | Do not report change succeeded | Response classification and operation state |
| Login succeeds but lacks save permission | Separate authentication from operation authorization | Per-step results; do not elevate full privileges |
| Device updates runtime immediately without persisting | Keep transitional state | Separate fresh auth and persistence |
| Commit or save times out | Reconcile outcome; do not reset sequentially with new values | Operation ID and actual device state |
| Auto-rollback exists after timeout | Track confirmation or rollback result per profile | Commit state and subsequent check |
| Other config changes pending save | Do not blindly save out-of-scope edits | Change coordination and approved scope |
| Cluster has one unsynced node | Do not close complete for entire cluster | Per-node results and sync source |
| Virtual IP routes only to active | Do not infer all nodes passed | Bindings and appropriate checks for relevant nodes |
| Vault unpublished though target changed | Resume same operation and candidate when justified | Revision, version, and publication outcome |
| Backup tool still caches old password | Stop bad-attempt source, update, and re-authenticate fresh | Actual version used, errors, and functional check |
| Consumers retry concurrently | Bounded by actual account impact | Target attempt count and retry coordination |
| Raw logs or AAA accounting contain sensitive data | Detect and protect at source; handle recorded copies per policy | Source logs, collectors, indexes, and exports |
| Old config restored | Reconcile credentials and auth sources before normal issuance | Recovery state, verification, and reconciliation if needed |

For post-change timeouts, test both target-changed and target-unchanged cases separately. For HA, test per-node and shared account models matching the platform within design scope. For consumers, require a fresh authentication rather than watching an old session stay alive.

Test results must state limitations. If persistence or a binding could not be verified, hand over that state with an accountable owner rather than substituting guesses from a prompt or cluster IP.

## 14. Acceptance Criteria

You can use this checklist when deploying the rotation process:

- [ ] Exact password type, identity source, and change authority identified; not confused with shared secrets or other protocol secrets.
- [ ] Device owner, account scope, tenant, bindings, and consumer list confirmed.
- [ ] Connector profile matches platform, operation style, and password policy; no unapproved transformations of secret values.
- [ ] Management path verifies exact host identity, executing identity has scoped rights, and recovery path is tested.
- [ ] Operations coordinated with other rotations and config changes; retries and uncertain outcomes have reconciliation paths.
- [ ] Candidate password protected and recoverable under model before failure windows requiring handling.
- [ ] Device accepted change; fresh session using exact candidate, account, and auth source verified.
- [ ] Commit, confirmation, or persistence meets platform conditions; not relying solely on old sessions remaining alive.
- [ ] Required nodes and sync mechanisms reconciled, or exceptions explicitly recorded rather than reporting cluster-wide completion.
- [ ] Version published conditionally, consumers loaded properly, and functional checks passed with fresh connections.
- [ ] Old passwords and existing sessions handled per policy, especially on suspected credential exposure.
- [ ] Logs, traces, accounting, and snapshots do not leak secrets outside protection boundaries; evidence traces every milestone.
- [ ] Post-change monitoring, escalation points, and re-alert criteria exist for drift, lockouts, or consumer errors.

If only partially complete, report that exact portion. For example, "new password authenticates on two nodes, node B persistence indeterminate" is an actionable state requiring follow-up. Separating milestones helps on-call responders pick the right action instead of rerunning the entire rotation.

## 15. Design Practice Exercise

Use a context with an HA firewall pair, one local account, one AAA account, and two consumers: a broker and a config backup tool. Use dummy data; do not put real credentials into diagrams or shared tools.

1. Diagram each account's identity source, management endpoints, node relationships, and sync mechanism under your chosen lab model.
2. Distinguish local password rotation jobs, centralized password rotation jobs, and AAA shared secret rotation. Explain why they must not be merged arbitrarily.
3. Plan staging candidate, applying, verifying via fresh session, committing or persisting, publishing, and migrating consumers.
4. Define what evidence proves the local password was used rather than a same-named AAA account.
5. Describe a scenario where runtime changed but persistence response was lost. Show retained states, reconciliation checks, and actions forbidden from blind repetition.
6. Design a per-node and per-consumer results table; explain handling when one binding is unverified or the backup tool still holds the old password.
7. List where commands or secrets might be logged, how to protect them, and secret-free audit evidence.
8. Describe an independent recovery path and closure criteria without using reboot, failover, or disabling AAA as default tests.

Handover records must demonstrate the new credential is effective at the right source, configuration meets persistence conditions, and bindings and consumers were checked. Those milestones determine the scope of rotation actually completed on network devices.
