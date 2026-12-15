# IAM Migration Rollback: Rolling Back Safely Without Resurrecting Access

## 1. What is an IAM migration rollback?

**IAM migration rollback** is the set of actions taken to return an identity management system to a safe operating state when migrating an IdP, directory, provisioning connector, authorization policy, or target application fails. Rollback does not necessarily mean restoring an entire old backup: in IAM, **restoring stale data can resurrect Leaver accounts or previously revoked Mover permissions**. Therefore, rolling back configurations/processing paths must be separated from reversing business identity decisions.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, the **Joiner–Mover–Leaver (JML)** lifecycle is orchestrated from HRIS or authoritative identity sources to IdPs, SSO, SCIM, applications, RBAC/ABAC, and service accounts. During migration, old and new worlds may coexist; a bug in login routing, `externalId` mapping, token audience, or SCIM connectors can lock out valid users or leave departed users with access.

**Core principle:** a rollback succeeds only when **service availability is restored and actual access still conforms to current-time policy**, backed by readback evidence from target systems. "Sign-in works again" is insufficient to declare completion.

## 2. What can and cannot be rolled back

| Component | Can roll back | Must never be rolled back by default |
|---|---|---|
| Routing/SSO | Switch login path back to a verified old IdP | Re-enable terminated accounts |
| IdP configuration | Versioned policies, client configs, federation | Lower MFA assurance or drop conditional access unapproved |
| SCIM connector | Turn off new connector, restore old connector or compensating sync | Overwrite target account states with an old snapshot |
| Directory/group mapping | Fix mappings or restore verified mappings | Re-assign all groups from a pre-Mover backup |
| Sessions/tokens | Terminate sessions, force re-login, or change routing | Trust all tokens signed by old keys ignoring policy |
| Entitlements | Re-grant valid permissions lost due to migration | Re-grant permissions revoked under JML |
| Service identities | Revert endpoints, federation configs, safe secret references | Restore revoked keys or departed owners |
| Audit pipeline | Restore exporters, ingestion, and log reconciliation | Delete failure trails or alter decision history |

**Business** changes (departures, role transfers, expired permissions) represent newer truth, not "broken configuration" to undo. For components that executed irreversible actions (e.g., sending notifications, rotating keys, deleting accounts), apply controlled **compensation** rather than treating rollback as magic perfect reversal.

## 3. State model and trust sources

A safe IAM migration must manage at least four state layers:

1. **Authoritative identity state:** HRIS, contractor sources, and latest effective JML decisions.
2. **Desired access state:** entitlements computed by RBAC/ABAC policies and valid approvals at the current time.
3. **Migration state:** IdP/SSO configs, mapping versions, connector states, checkpoints, routing paths, and active write sources.
4. **Observed effective state:** accounts, groups, ACLs, local permissions, tokens/sessions, and permissions actually enforced by applications.

~~~mermaid
flowchart TD
    H[HRIS / authoritative JML] --> P[RBAC / ABAC policy]
    P --> E[Desired identity and grants]
    C[Migration checkpoint / version] --> R[Rollback controller]
    E --> R
    R --> O[Old IdP / connector]
    R --> N[New IdP / connector]
    O --> A[Applications / PEP]
    N --> A
    A --> V[Readback and authorization checks]
    V --> D{Observed matches desired?}
    D -->|Yes| F[Close with audit]
    D -->|No| X[Containment / reconcile / escalate]
~~~

**Do not use backup file timestamps as the sole basis** for picking the latest event. Rely on stable source identifiers, versions or event sequences guaranteed by authoritative sources, and effective times. If sources cannot be ordered directly, define explicit reconciliation and conflict-resolution rules.

## 4. Establishing rollback triggers

The migration team must agree on **go/no-go** criteria and triggers before cutover. Examples:

| Indicator | Evidence source | Planned action |
|---|---|---|
| SSO login failures across critical apps | Synthetic sign-ins, IdP errors | Pause rollout, evaluate switching routing back |
| SCIM creates wrong users or grants wrong access | Correlation IDs, target readback | Halt faulty writer and contain immediately |
| Leaver retains access past deadline | API probes with sessions/tokens, reconciliation | Critical alert, block access per playbook |
| Mover lacks essential access persistently | Desired/actual diff | Remediate; roll back if exceeding cutover threshold |
| Token issuer/audience rejected by apps | Auth logs, application tests | Restore approved trust config |
| Connector spawns duplicate identities | Mappings and inventory | Stop provisioning, investigate IDs before retry |
| Audit loss / untraceable decisions | Audit pipeline health | Block next migration stage per policy |

Thresholds, deadlines, and priorities must come from the **approved migration plan and SLAs**. An isolated defect may be solved safely with a forward fix; avoid full-system rollback if reversal risk is higher. Conversely, critical unauthorized access may require **immediate containment** without waiting for a formal rollback decision.

## 5. Prerequisites and checkpoints

Before cutover, prepare:

- **Inventory:** identity IDs, tenants, HR statuses, groups/roles, direct grants, apps, service principals, token/session policies.
- **Reversible mappings:** source identifiers, `externalId`, subject/NameID, old–new user IDs; resolve duplicate emails and name changes.
- **Configuration versions:** client IDs, redirect URIs, issuers, SAML metadata, SCIM endpoints, policy versions, signing key trusts, and routing.
- **Protected configuration copies:** encrypted, tested configuration backups; never scatter private keys/secrets across docs.
- **Runbooks and RACI:** decision-makers, routing operators, security verifiers, app owners, and communications owners.
- **Observability:** correlation IDs, audits, dashboards, synthetic tests, reconciliation, SLA breach alerts.
- **Old system readiness:** still operational, capacity-ready, trusted, and connected to current state; never assume instant switch-on.

Illustrative checkpoint:

~~~yaml
checkpointId: iam-cutover-cp-2026-12-01
environment: sandbox
sourceOfTruth: HRIS
oldIdp: idp-old
newIdp: idp-new
writerMode: single-writer
mappingVersion: "mappings-v7"
policyVersion: "iam-policy-v12"
capturedAt: "2026-12-01T01:00:00Z"
requireReconciliationBeforeResume: true
~~~

This is a planning template, not a standard API. **Single-writer** is a helpful principle during migration to prevent two connectors from writing in opposite directions or fighting to enable/disable the same account.

## 6. Phased rollback process

### Phase A — Confirm incident and freeze faulty changes

1. Open an incident/change record, marking timestamp, scope, and owner.
2. Gather evidence across AuthN, AuthZ, provisioning, audits, and residual access.
3. Halt traffic ramp-up to the new system; pause faulty writers **without dropping or ignoring urgent Leaver events**.
4. Ensure an authoritative containment path exists for risky accounts during transition.
5. List JML events received during the migration window and per-target processing status.

### Phase B — Prepare the switchback path

1. Verify the old IdP/connectors are available and their configs/trusts satisfy current policy.
2. Verify identity mappings by immutable ID, checking accounts with changed emails.
3. Compute desired state from the latest HRIS state and approved exceptions.
4. Inspect security actions executed on the new system: Leavers, token revocations, secret rotations, privileged expiries.
5. Define fail-safe behavior if the source of truth is temporarily unavailable: never auto-grant sensitive access from old snapshots.

### Phase C — Execute switchover

1. Only an authorized operator executes config/routing changes per the change record.
2. Switch authentication flows back to the old provider per plan; check clients/issuers/audiences, sessions, and certificates.
3. Stop new connectors or set them read-only; re-enable old connectors only while data and access are reconciled safely.
4. Reconcile identity–entitlement state against HRIS/policy; **never overwrite recent JML decisions with old snapshots**.
5. Run synthetic login and authorization tests covering active users, Movers, Leavers, admins, and workload identities.

### Phase D — Verify and close

1. Read back users/groups/roles in IdP and applications, including direct grants.
2. Check SSO logins, MFA, conditional access, and app token validation.
3. Test effective permissions via ALLOW/DENY API requests, including pre-cutover sessions/tokens.
4. Inspect queues/outboxes, retries, dead-letter queues, and pending workflows.
5. Record audit outcomes, residual risks, findings, and owners. Declare complete only when safety criteria pass.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant R as Rollback controller
    participant O as Old IdP
    participant N as New IdP
    participant A as Application
    R->>N: Quiesce new provisioning writer
    R->>H: Fetch current JML state/version
    H-->>R: Current identity state
    R->>O: Reconcile to approved desired state
    O-->>R: Readback identity/groups
    R->>R: Switch SSO routing with approved change
    R->>A: Test old/new session and authorization
    A-->>R: ALLOW / DENY evidence
    R->>R: Log completion or escalate finding
~~~

## 7. Handling JML changes during the rollback window

### Joiner

If a Joiner was provisioned in the new IdP yet absent from the old system, rollback could lock out valid hires. Runbooks must create/link the identity accurately per current source without creating duplicate accounts. Accounts staged ahead of a start date must not auto-open permissions before `effectiveAt`.

### Mover

An employee transferred Sales → Finance mid-migration may still hold Sales in the old IdP backup. Post-rollback, recompute entitlements from current policy, add approved Finance access, and strip obsolete Sales rights. If handover access is needed, enforce an approved time-bound exception.

### Leaver

The highest-risk case: pre-cutover backup stores the account as `ACTIVE`; post-cutover, HRIS emits `LEAVER`. When reverting to the old system, never reopen old logins or entitlements. Test new sign-ins, refresh tokens, old sessions, local roles, and API keys against real SLAs. If resource servers validate JWTs offline, old tokens may stay valid until `exp`; apply compensating controls so exposure stays within acceptable windows.

Event example:

~~~text
v30 JOINER: SALES
v31 MOVER: FINANCE
v32 LEAVER: TERMINATED

Old IdP checkpoint = v30
New IdP processed = v32
Rollback required after connection failure

Expected final = TERMINATED, no interactive access.
Do not restore v30 grants or process stale v31 afterward.
~~~

## 8. SCIM and API connectors: replay and idempotency

SCIM provisioning is often eventually consistent. If a new connector times out, the server may have created or disabled the account even though IAM received no response. Upon reverting to the old connector:

- Match users by stable linkage key `externalId`, not solely email.
- GET/readback `active` status, group memberships, and app permissions; handle pagination.
- Before retrying Create, check existence to avoid duplicates; before retrying Revoke, check whether permissions remain active.
- Preserve event versions/sequences and never replay stale events that re-create removed grants.
- Distinguish `404` from a validly deleted account vs. `404` from bad mapping; never assume success from HTTP status alone.
- Use bounded backoff for `429`, `5xx`, and timeouts; log `PARTIAL_FAILURE` when targets fail to converge.

Final verification requires **observed effective grants matching approved desired grants** by deadline, not merely SCIM reporting success.

## 9. SSO, sessions, and signing keys during rollback

Reverting to the old IdP can alter `issuer`, `audience`, federation metadata, signing keys, token claims, and session cookies. Common defects:

| Issue | Symptom | Safety check |
|---|---|---|
| Issuer/audience mismatch | App rejects valid tokens | Cross-check trusts and client configs |
| Wrong client redirect/ACS URL | Login loops | Synthetic SSO flow |
| Stale signing key | Tokens rejected or old tokens wrongly trusted | Trust only currently approved keys |
| Changed role claims | App over- or under-provisions | Test RBAC/ABAC at resources |
| Old sessions stay alive | Leaver retains access despite IdP lock | Verify session revocation and enforcement |
| Differing MFA/conditional access | Users enter app at lower assurance | Test policy after switching routing |

Never reinstate revoked secrets/keys simply to make an app work; adjust trusts/rotation per design and security approval. When unexpired tokens exist on both sides, define simultaneous acceptance windows and transition revocation methods.

## 10. Service accounts and non-interactive systems

Machine identities may use workload federation, certificates, client credentials, or vault secrets. Rolling back user SSO does not guarantee CI/CD jobs, API integrations, or scheduled tasks recover.

Checklist:

1. List service principals dependent on the new IdP or endpoints.
2. Verify owners remain valid, especially if an owner experienced a Mover/Leaver event.
3. Check audiences, certificates, workload trusts, scopes, and secret references.
4. Never reinstate secrets rotated/revoked after the checkpoint.
5. Test machine API calls with current credentials, enforcing least privilege.
6. Verify departed owners' secret-admin rights are removed while valid bots keep running.

If secrets must be rotated during rollback, do so via the secret manager with a consumer-update plan and verify old credentials fail.

## 11. Rollback or roll-forward?

Not every IAM migration failure warrants rollback. Comparison:

| Factor | Rollback | Roll-forward (fix in new system) |
|---|---|---|
| Old system still safe and live | Suitable once verified | May not need to revert |
| Minor mapping/trust bug in new system | May cause wider disruption | Often worth fixing directly |
| New system over-provisioned broadly | Containment then rollback may be required | Viable only if fast to fix with proof |
| Backup predates many JML changes | Risk of restoring old access | Forward fix on fresh state may be safer |
| Credentials rotated & data hard to undo | Requires compensation and verification | Often favorable if root cause fixed |
| Cutover completed across many apps | Many dependencies to unwind | Weigh by blast radius |

Decide based on **expected recovery time, permission convergence capability, JML source integrity, risk level, and test evidence**—not merely because rollback was written in the plan.

## 12. Rollback test matrix

| ID | Scenario | Expectation |
|---|---|---|
| RBK01 | SSO cutover fails, route to old IdP | Active users sign in per policy |
| RBK02 | Leaver occurred after old checkpoint | Account/permissions never resurrected |
| RBK03 | Mover during migration window | New permissions accurate, old permissions revoked |
| RBK04 | Joiner exists only in new IdP | Provisioned accurately, zero duplicates |
| RBK05 | SCIM timeout after successful mutation | Readback before retry, idempotent |
| RBK06 | Two connectors write simultaneously | Single-writer conflict blocked |
| RBK07 | Old event arrives after Leaver | Never restores permissions from stale version |
| RBK08 | App-local role still active | Residual access detected and revoked |
| RBK09 | Old JWT still calls API | Detected per SLA/revocation architecture |
| RBK10 | MFA policies differ between IdPs | Zero unauthorized assurance downgrade |
| RBK11 | Service account uses rotated secret | Old secret never resurrected; valid bot keeps running |
| RBK12 | HRIS unavailable during rollback | Never auto-grants sensitive access from old data |
| RBK13 | Audit loss during one phase | Detected and logged as finding |
| RBK14 | One application fails to converge | Marked partial failure, escalated |
| RBK15 | Rollback executed repeatedly | Zero duplicate identities or grants |

For every case, record `caseId`, `checkpointId`, input versions, JML events, expected grants, actual grants, `observedAt`, SLA, evidence, and outcome.

## 13. Example automated post-rollback test

This is **Python pseudocode** illustrating a test where the backup predates a Leaver; clients and `eventually` are test harness abstractions:

~~~python
def test_rollback_preserves_leaver_revocation(
    hris, migration, idp_old, app, policy
):
    person_id = "test-person-901"
    checkpoint = migration.create_test_checkpoint()

    hris.publish({
        "eventId": "leaver-901-v32",
        "version": 32,
        "personId": person_id,
        "type": "LEAVER",
        "effectiveAt": policy.test_effective_at,
    })
    eventually(
        lambda: hris.current_status(person_id) == "TERMINATED",
        timeout_seconds=policy.source_update_sla_seconds,
    )

    migration.rollback_test_checkpoint(checkpoint)
    migration.reconcile_current_identity_state()

    eventually(
        lambda: idp_old.is_disabled(person_id),
        timeout_seconds=policy.rollback_reconcile_sla_seconds,
    )
    eventually(
        lambda: app.effective_permissions(person_id) == set(),
        timeout_seconds=policy.rollback_reconcile_sla_seconds,
    )
    assert idp_old.try_sign_in(person_id).denied
    assert app.authorize(person_id, "customer.read") == "DENY"
~~~

**Note:** checking final state is insufficient if rollback momentarily opened unauthorized access. Add continuous access probes across the transition window to ensure zero exposure gaps; for sensitive systems, block access until reconciliation finishes. Pseudocode must never run on production and does not replace real security testing at the PEP.

## 14. Audits, metrics, and rollback closure decision

Evidence to retain:

- Incident detection time, rollback approver, scope, and execution plan.
- Checkpoint/configuration versions, before/after routing, list of stopped/started connectors.
- JML events in the cutover window, staled versions, and replay outcomes.
- Outcomes of IdP sign-in, MFA/SSO, SCIM target readback, direct grants, sessions/tokens.
- Desired–observed discrepancies, remediations, owners, deadlines, and open issues.
- Checks on bots/service identities and vault/secret permissions.

Useful metrics: rollback execution duration, time-to-safe-authentication, reconciliation latency, duplicate account count, stale grant count, connector error count, ALLOW/DENY test pass rate, and audit gap count. Separate **service restored** from **security verified**; green uptime dashboards never substitute for real permission verification.

## 15. Sample rollback runbook

~~~markdown
# IAM Migration Rollback Record

Change ID / Incident ID:
Migration phase and affected targets:
Decision owner and approver:
Checkpoint / policy / mapping version:
Rollback trigger and evidence:
Authoritative HRIS state/version source:

## Before rollback
- [ ] Containment for risky identities
- [ ] Old IdP and connector security preflight
- [ ] All JML events since checkpoint accounted for
- [ ] No conflicting provisioning writers

## Execution
- [ ] Quiesce failed writer
- [ ] Switch approved routing/config
- [ ] Reconcile active, mover, leaver and privileged grants
- [ ] Verify SSO / MFA / service credentials

## Verification
- [ ] Check active users ALLOW where approved
- [ ] Check Leaver / revoked access DENY
- [ ] Check stale events cannot restore grants
- [ ] Check sessions, local roles, service principals
- [ ] Attach audit, target readback and deviations

## Closure
Remaining findings / owners / deadlines:
Security approval:
Operations approval:
Rollback result: PASS / PARTIAL_FAILURE / FAILED
~~~

## 16. Comprehensive practical exercise

Simulate migrating `idp-old` to `idp-new` with a SCIM-backed CRM, an OIDC-backed Finance app, and a deploy bot using workload federation:

1. Create a pre-cutover checkpoint; record mapping version, policy version, and owner.
2. Emit Joiner, Mover, and Leaver events while running the new system; flag one expired admin grant.
3. Simulate an SSO issuer error and SCIM timeout; gather evidence to decide rollback vs. roll-forward.
4. Halt the faulty writer, ensuring urgent Leaver containment remains active.
5. Revert routing to the old IdP, reconciling current HRIS state prior to opening access.
6. Test active user sign-in, Mover holding only new permissions, Leaver unable to sign in or call APIs, and expired admin grant staying absent.
7. Replay a stale Mover event and a duplicate Create event; verify idempotency and zero permission resurrection.
8. Test the service bot and rotated secret; verify right owner.
9. Export a report with `caseId, decision, checkpoint, desired, observed, evidence, owner, remediation, outcome`.

**Acceptance criteria:** routing/configs restored per plan, zero previously revoked permissions re-granted, zero duplicate identities created, valid operations restored, and any deviations have owners and evidence. The core principle is **rolling back IAM infrastructure without rolling back real-world user and entitlement facts**.
