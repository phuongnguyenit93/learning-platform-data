# Recovery Testing in IAM Identity Lifecycle

## 1. IAM Recovery Must Preserve Both Availability and Permission Correctness

**Recovery testing** verifies that an Identity and Access Management (IAM) system can return to a safe operational state after system outages, connectivity loss, misconfigurations, data loss, sync failures, or identity incidents. Within the **Joiner–Mover–Leaver (JML)** lifecycle, the critical requirement is not merely restoring IdP/SSO sign-ins, but ensuring **post-recovery access permissions remain accurate against current HR status and policy**.

In module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, IAM connects the HRIS, Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC decisions, service accounts, and auditing systems. An older backup may retain permissions of departed employees or legacy roles of transferred staff. Restoring it verbatim and reopening access could **resurrect revoked entitlements**. Recovery testing must therefore test **service availability, data integrity, and security controls** simultaneously.

Scenario categories to distinguish:

- **Service recovery:** IdP, IAM database, SCIM connectors, or message brokers fail and are restored.
- **Identity state recovery:** fixing erroneously locked identities, broken mappings, or interrupted provisioning.
- **Valid permission recovery:** re-granting entitlements lost due to faults, but strictly after reconciling with the authoritative source and approvals.
- **Authentication recovery:** resetting MFA, rotating credentials, and restoring accounts following identity verification incidents.
- **Disaster recovery:** restoring backups, failing over to standby regions, replaying events, and reconciling entitlements.
- **Rehire / reactivation:** a former Leaver returns; this is a business flow requiring fresh verification and approval, **not a reason to auto-restore old permissions**.

## 2. Setting Recovery Objectives and Test Criteria

Before testing, gather the organization's approved targets:

| Metric | Meaning | Measurement |
|---|---|---|
| RTO (Recovery Time Objective) | Maximum target time to restore service | Elapsed time from outage until essential functional tests pass |
| RPO (Recovery Point Objective) | Maximum acceptable data loss measured in time | Age of recoverable backup/state |
| Revocation SLA | Deadline by which revoked permissions must lose effect | From valid event until real APIs return DENY |
| Provisioning SLA | Deadline to grant/update valid permissions | From event until accurate state at applications |
| Reconciliation window | Target window to resolve post-recovery drift | From system restoration until inventory/policy converge |
| Audit completeness | Thoroughness of the audit trail | Verify events, actors, decisions, and execution states |

**Meeting RTO does not mean passing security.** For instance, if the IdP recovers in 15 minutes yet restores a pre-Leaver backup allowing a terminated account to sign in, the test must FAIL on security even though service health is green.

Do not invent SLA/RTO/RPO numbers from thin air: values must come from approved policies and architecture. When clear targets are absent, log a finding for missing criteria rather than declaring PASS.

## 3. Recovery Architecture and Sources of Truth

~~~mermaid
flowchart TD
    H[HRIS / Current Authoritative HR State] --> O[IAM Recovery Orchestrator]
    B[IAM / IdP Backup] --> O
    E[Event Log / Outbox / Queue] --> O
    P[Current RBAC / ABAC Policy] --> O
    O --> V[Check Version, effectiveAt, and Precedence]
    V --> I[Restore IdP / IAM Services]
    I --> C[Reconcile SCIM / Target Applications]
    C --> S[Test SSO, Tokens, and Effective Permissions]
    S --> Q{Matches Policy and SLA?}
    Q -->|Yes| A[Audit, Confirm Recovery]
    Q -->|No| F[Block Risky Access, Alert, Remediation]
~~~

Distinguish these elements:

1. **Source of truth:** HR/contractor source and the latest authoritative lifecycle state.
2. **Desired state:** identities, groups, roles, attributes, expirations, and valid exceptions calculated by policy.
3. **Restored state:** data actually recovered from backups or standby regions.
4. **Observed state:** effective permissions across the IdP, applications, sessions/tokens, local accounts, and service identities.

Safe recovery must align the observed state to the desired state; never treat restored state as final truth if it is older than confirmed business events.

## 4. Test Oracle for Safe Recovery

Suppose three events occurred:

~~~text
v10: JOINER(person-301, SALES)
v11: MOVER(person-301, FINANCE)
v12: LEAVER(person-301, TERMINATED)

Backup holds state v10.
Event log or current HRIS holds state v12.
Post-recovery: person-301 must be TERMINATED; must hold neither SALES nor FINANCE permissions.
~~~

Illustrative oracle:

~~~text
current = sourceOfTruth.identityState(personId)
desired = policy.evaluate(current, approvedExceptions, effectiveTime)
restored = restore.backupState(personId)
actual = inventory.effectiveAccess(personId, allTargets)

assert restored must not overwrite current if data is older
assert actual.unapprovedGrants == {}
assert actual.requiredGrants == desired.requiredGrants after SLA
assert terminatedIdentity cannot create new interactive session
assert audit records recovery decisions and reconciliation
~~~

For multi-source systems, define clear comparable versions/sequences across events. Do not rely solely on replayed message order, because network retries and queues can deliver out of order. When recency or validity of an entitlement decision cannot be verified, safe behavior is quarantining the request, requiring reconciliation, or temporarily blocking sensitive access per policy.

## 5. Preparing Fixtures and Test Environments

Run recovery exercises in an isolated environment with backups, synthetic data, test IdP tenants, SCIM sandboxes, and realistic mock/staging application APIs. Build an identity set:

| Identity | Pre-Incident State | Post-Recovery Risk to Observe |
|---|---|---|
| `test-join-01` | Approved Joiner not yet synced to app | Under-provisioning or duplicate accounts |
| `test-move-02` | Mover Sales → Finance | Restoring old Sales permissions |
| `test-leave-03` | Locked Leaver | Reopening account from old backup |
| `test-admin-04` | Expired privileged access | Temporary privileges resurrected |
| `test-contractor-05` | Expired contract | Contractor permissions extended |
| `test-service-06` | Bot with rotated owner/secret | Old secret or old owner retains access |
| `test-orphan-07` | Ownerless local account | Missed during reconciliation |

Mark `T0` (snapshot), `T1` (Mover/Leaver events), `T2` (outage), `T3` (restore), `T4` (reconcile), and `T5` (access verification). Record explicit UTC timestamps or a consistent timezone to avoid miscomparing effective times.

## 6. IAM Recovery Test Case Matrix

| ID | Scenario | Expected | Priority |
|---|---|---|---|
| R01 | IdP restarts after outage | Valid sign-ins resume, policies unweakened | High |
| R02 | Restore backup older than Leaver | Former employee permissions not resurrected | Very High |
| R03 | Restore backup before Mover | Post-recovery permissions match new role | Very High |
| R04 | SCIM connector fails then resumes | Accurate entitlement reconciliation, no duplicates | High |
| R05 | Queue replays duplicate/out-of-order events | Final state matches latest valid version | Very High |
| R06 | MFA reset for unverified user | Account takeover prevented | Very High |
| R07 | Erroneously locked identity | Restored after proper verification and approval | High |
| R08 | Rehire after Leaver | Historical permissions not auto-enabled | Very High |
| R09 | Restore admin groups from backup | Expired exceptions not reactivated | Very High |
| R10 | Pre-incident SSO sessions/tokens | Comply with expiry/revocation policy post-recovery | Very High |
| R11 | Failover to standby IdP region | No bypass of MFA, conditional access, or deny policies | Very High |
| R12 | Service account owner departed | New owner, active keys/secrets remain governed | High |
| R13 | Backup restore missing audit events | Audit gap detected and alerted | High |
| R14 | HRIS source not yet reconnected | Do not trust stale state to auto-grant new access | Very High |
| R15 | Recovery fails mid-way | Reports partial failure, safe retry/rollback | High |
| R16 | Residual local application accounts | Caught by inventory and reconciliation | Very High |

Each case must capture `caseId, initialState, fault, backupPoint, expected, actual, observedAt, deadline, evidence, outcome, remediation`. Positive tests (valid users regain access) must accompany negative tests (Leavers remain denied).

## 7. Testing IdP Backup/Restore and IAM Data

Establish verification points:

- **Integrity:** backups are readable, verifiable, and untampered; encryption and backup access controls are appropriate.
- **Data scope:** identity IDs, groups, roles, policy versions, SCIM configs, external ID mappings, and necessary audits restore or rebuild cleanly.
- **Compatibility:** service configs/schemas/versions are supported; missing migrations are caught.
- **Keys and secrets:** protections around signing keys, encryption keys, and client secrets prevent leaks during backup/restore. Rotation and invalidation must be tested.
- **Lockout states:** accounts locked pre-incident remain blocked post-restore; users cannot mint new sessions from stale configurations.
- **Policies:** deny rules, MFA, conditional access, SoD, and expirations are not silently replaced by old configs.

Example: backup at 16:00, employee departs at 17:00, restore at 18:00. If post-restore state shows `ACTIVE` from the backup, tests must enforce reconciling against authoritative HRIS/events prior to permitting authentication. When authoritative sources are unreachable, enforce corresponding restricted modes rather than silently trusting all accounts from stale snapshots.

## 8. Testing SCIM and Post-Recovery Reconciliation

SCIM/API connectors often maintain asynchronous state. On mid-flight failures, target apps may have applied updates without IAM receiving acknowledgments. Tests must check:

1. Querying back by `externalId` or stable key to prevent duplicate accounts.
2. Reading back User, Group, direct grants, `active`, and ABAC attributes.
3. Handling `429`, `5xx`, network drops, and timeouts with bounded retries/backoff.
4. Idempotently replaying events without stripping unrelated identities' permissions.
5. Investigating `404` mappings rather than assuming every Not Found means completed deprovisioning.
6. Surfacing `PARTIAL_FAILURE/PENDING` or equivalent states, alerts, and remediation when an app fails.
7. Comparing internal app permissions and active sessions, as SCIM user inactivity does not guarantee all API tokens are void.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IAM
    participant A as SCIM App
    participant P as Policy
    I->>A: Reconnect after outage
    I->>H: Get authoritative identity state
    H-->>I: TERMINATED v12
    I->>P: Compute desired access
    P-->>I: DENY / no grants
    I->>A: Read user and groups
    A-->>I: active=true, stale role
    I->>A: Deactivate + remove stale grant
    A-->>I: Success
    I->>A: Readback + test access
    A-->>I: DENY
~~~

## 9. Recovering MFA, Credentials, and Erroneously Locked Accounts

**Account recovery** for legitimate users differs from system data restoration. Resetting passwords, changing MFA devices, or unlocking accounts requires identity verification commensurate with risk; never permit account takeover via guessable emails/names.

Test scenarios:

- Verified user recovers MFA method via approved workflow.
- Recovery requests from unverified individuals or terminated identities are rejected.
- Expired, reused, or rate-exceeded recovery codes fail.
- Recovery never auto-elevates roles or bypasses strong authentication policies for sensitive resources.
- Credential resets invalidate old sessions per incident policy with appropriate notifications and audits.
- Erroneously locked identities unlock only after verifying current authoritative state; post-unlock permissions match approved entitlements.

For **rehires**, use the new HRIS source and fresh approvals rather than restoring all groups from old backups. Physical identity records may link to prior IDs per policy, but access permissions must be recomputed from current roles and effective dates.

## 10. Failover, Break-Glass, and Anti-Fail-Open Resilience

During IdP or network outages, organizations may utilize standby regions, break-glass accounts, or emergency procedures. Testing aims to verify **operational recovery without bypassing security gates outside approved exceptions**.

| Scenario | Check |
|---|---|
| Failover to standby IdP | Account lockouts, MFA, and conditional access match or meet approved design |
| Missing HR status signals | Never grant elevated sensitive access based solely on stale caches |
| PDP/PIP unreachable | Enforce approved failure mode, avoiding fail-open on sensitive resources |
| Break-glass access | Scoped, owned, alerted, justified, and audited; test post-incident revocation |
| Cross-region token signing keys | Resource servers trust only valid issuers/keys and active configurations |
| SCIM connectivity restored | Reconcile permission changes that occurred during the outage |

Never run destructive failover tests on production tenants without operational planning and approval. Test in sandboxes or staging environments; for critical systems, use bounded blast-radius game days with rollbacks and safe abort triggers.

## 11. Service Accounts, Secrets, and Operational Dependencies

Service accounts and workload identities follow lifecycles distinct from human accounts. When IAM/secret managers recover, verify active secrets remain protected, key rotations are not reverted, and new owners stay recorded. If a backup holds a key revoked post-incident, never automatically restore the old key to valid status.

Cases to include: bots continue operating on new credentials; old credentials fail; Mover/Leaver staff no longer read vaults or modify configs; servers using workload federation reject wrong-audience tokens; orphan service accounts are discovered and assigned remediation owners.

Note that deleting a service principal when its owner leaves can disrupt valid jobs. Recovery must honor ownership responsibilities and handover plans without conflating service accounts with user accounts.

## 12. Recovery Test Automation Example

This is **Python pseudocode** illustrating testing restoration of a backup older than a Leaver event. Clients, fault injector, `eventually`, and policy are provided by the test harness:

~~~python
def test_restore_does_not_resurrect_leaver(
    hris, iam, idp, crm, backup, recovery, policy
):
    person_id = "test-leave-03"

    # Backup captures older still-active state.
    checkpoint = backup.capture_test_checkpoint()
    hris.publish({
        "eventId": "leave-03-v12",
        "personId": person_id,
        "version": 12,
        "type": "LEAVER",
        "effectiveAt": policy.test_effective_at,
    })
    eventually(
        lambda: idp.is_disabled(person_id),
        timeout_seconds=policy.revoke_sla_seconds,
    )

    recovery.restore_test_checkpoint(checkpoint)
    recovery.reconcile_against_authoritative_source()

    eventually(
        lambda: idp.is_disabled(person_id),
        timeout_seconds=policy.recovery_reconcile_sla_seconds,
    )
    eventually(
        lambda: crm.effective_permissions(person_id) == set(),
        timeout_seconds=policy.recovery_reconcile_sla_seconds,
    )
    assert idp.try_new_sign_in(person_id).denied
    assert crm.authorize(person_id, "customer.read") == "DENY"
    assert iam.audit_contains(event_id="leave-03-v12")
~~~

In systems having a window between restore and reconcile, tests must verify **zero unauthorized access is permitted during that window**, not just check final state. For example, logins may need blocking while verifying the authoritative source. Test harnesses must use synthetic data and supported recovery mechanisms; never execute restores in production.

## 13. Auditing, Backup Security, and PASS Criteria

A recovery test record must include:

- **Pre-incident:** data versions, policy configs, identity states, grants, governed sessions/credentials.
- **Incident:** injected fault, start timestamp, blast radius, unavailable services.
- **Recovery:** checkpoint, restore/failover actions, actor, change records, configuration versions.
- **Reconciliation:** desired state per authoritative source, status across IdP/apps/connectors, missing or excess permissions.
- **Enforcement:** API ALLOW/DENY outcomes, old tokens/sessions, timestamps, and evidence.
- **Auditing:** correlation IDs, missing log records, alerts, and remediation tasks.

Logs and reports must not contain plaintext passwords, MFA recovery codes, access tokens, private keys, or secrets. Exercise documentation must specify backup access controls, encryption, and evidence retention periods.

A **PASS** verdict applies only when services meet defined operational targets, identities/entitlements across targets align with policy post-reconciliation, zero revoked permissions are resurrected, sensitive cases stay controlled throughout recovery, and audits are complete. If unauthorized access was open even momentarily before later fixing, the corresponding security test case must FAIL.

## 14. Comprehensive Hands-on Exercise

Simulate an IAM tenant containing an HRIS, IdP, SCIM-enabled CRM, Finance app, and deployment bot. Prepare a snapshot before one employee transfers Sales → Finance and one contractor departs.

1. Capture a backup at `T0`, then issue Mover and Leaver events at `T1`; verify updates succeed before injecting faults.
2. Simulate an IdP/connector outage at `T2`, restoring the old backup at `T3`.
3. Ensure the reconciliation wait window does not wrongly open access for the Leaver.
4. Replay events in inverted order with duplicates; verify final state matches the latest HRIS source.
5. Check the Mover's Finance permissions, removed Sales permissions, blocked Leaver account, old sessions/tokens, and local CRM permissions.
6. Inject a SCIM timeout after successful app processing; test idempotency and readbacks.
7. Verify the deployment bot keeps running under its approved owner and old secrets are not restored to valid status.
8. Measure RTO, RPO, reconciliation time, and revocation SLA; compile `caseId, fault, checkpoint, desired, observed, deadline, evidence, outcome, remediation`.

Post-exercise, log each discrepancy at the **backup, state source, event processing, provisioning, authentication, authorization, or enforcement** layer. The ultimate goal is ensuring the IAM system not only comes back online, but **comes back online with accurate identities and accurate permissions aligned to current lifecycle state**, without resurrecting residual access.
