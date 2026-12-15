# Break-glass key access

In the **Key access control** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains the emergency key access mechanism (break-glass key access). This mechanism allows designated authorized individuals to perform necessary operations on keys when normal access workflows are unavailable or cannot meet incident response timelines. Because emergency permissions can expand decryption, signing, recovery, or policy-modification capabilities, they must have narrow scope, short duration, appropriate approval, real-time monitoring, and mandatory post-incident review.

## 1. What is break-glass key access?

**Break-glass key access** is a controlled, typically short-lived emergency access provisioning workflow used to handle emergencies involving cryptographic keys. The name evokes a backup mechanism used only when normal operational paths cannot meet recovery or system protection needs.

Situations that may require emergency permissions:

- The identity management system or routine credential issuance pipeline suffers an outage, preventing legitimate operators from accessing the KMS.
- A production workload fails and requires key operations to restore data or services.
- A misconfigured key policy causes critical operations to be denied.
- A key needs to be isolated, disabled, or replaced upon detecting compromise.
- Key backups or an HSM security domain must be restored under a disaster recovery plan.
- A critical cryptographic service must be recovered while a routine administrative component is unavailable.

Break-glass is not a daily superuser account, not a way to bypass all policies, and not unrestricted access to all private keys. It is a pre-designed, tested, and bounded emergency operational path.

## 2. Why is an emergency access mechanism needed?

Normal access workflows can depend on multiple components: identity providers, MFA, administrative networks, ticketing, approval workflows, the KMS control plane, HSM operator consoles, or credential issuance systems. If a critical component fails, accountable personnel may be unable to execute recovery operations.

Lacking a pre-prepared emergency path can lead to:

- Prolonged outages of encryption or decryption services.
- Backup data failing to recover within required timeframes.
- Compromised keys not being disabled or rotated promptly.
- Unintentional lockouts caused by bad policies or lost administrative permissions.
- Operators improvising unapproved workarounds to reach keys under high incident pressure.

A well-designed break-glass mechanism preserves incident response capability while maintaining accountability, audit trails, and permission boundaries.

## 3. Distinguishing break-glass identity, emergency approval, and key access

These three concepts are related but distinct:

| Component | Role | Example |
|---|---|---|
| Break-glass identity | Backup identity able to authenticate when normal identity flows fail | Emergency administrator or recovery operator |
| Emergency approval | Evidence that authorized individuals permit an emergency action | Incident commander and key owner approve |
| Break-glass key access | Specific permission granted to perform a key operation | Unwrap a backup DEK or disable a compromised key |

Having a break-glass account does not mean that account automatically has permission to use every key. After authentication, authorization is still required by key, action, purpose, incident, and duration. Conversely, having approval is insufficient if the principal is unauthenticated or the KMS/HSM lacks a corresponding permission mechanism.

## 4. Distinguishing administrative access and key usage

Emergencies can involve the control plane or the data plane:

- **Control-plane emergency:** fix policies, revoke grants, disable keys, create new key versions, or adjust KMS/HSM configuration.
- **Data-plane emergency:** decrypt, unwrap, sign, or perform cryptographic operations needed for recovery.

These two permission groups carry different impacts. An operator may need to disable a compromised key without needing to decrypt business data. A recovery service may need to unwrap DEKs to restore backups without needing permission to update key policies or issue grants to other principals.

| Emergency objective | Minimum permissions potentially needed | Permissions that should not accompany automatically |
|---|---|---|
| Isolate exposed key | Disable or revoke relevant operations | Decrypt all data |
| Recover backup data | Unwrap/decrypt on designated key and backup | Export KEK or alter all key policies |
| Fix lockout-causing policy | Update policy for the exact key after approval | Wildcard admin across entire KMS |
| Rotate signing key | Create/configure new key and switch consumers | Export old private key |
| Recover HSM | Recovery operations per ceremony and quorum | Arbitrary access to all key objects |

Designing permissions around incident objectives avoids granting an overly broad emergency role merely for configuration convenience.

## 5. Conditions that trigger break-glass

Break-glass should be activated only when a predefined condition is met and normal operational paths cannot fulfill handling needs.

Example conditions:

- An incident classified at a high severity level per organizational procedure.
- The identity provider or normal approval system is unavailable and impacts recovery.
- A key is compromised or shows signs of unauthorized use requiring immediate isolation.
- Service RTO/RPO risks being breached without an emergency operation.
- Accountable owners have identified the affected key, operation, data, or service.

Do not activate break-glass simply because normal workflows take a few extra minutes, a user forgot a personal password, or an operator wants to skip change management workflows. Justification, scope, and duration must be documented.

## 6. Designing independent emergency identities

Break-glass identities must be prepared in advance and capable of functioning in the failure mode they are designed to handle. If an emergency identity depends entirely on the same identity provider, the same management network, or the same secret store experiencing an outage, the backup path may also fail.

Principles:

- Use dedicated identities for emergencies; never share with daily personal accounts.
- Limit the number of emergency identities and individuals holding activation rights.
- Strong authentication; use MFA or hardware mechanisms when feasible.
- Backup credentials stored in an approved vault or custody workflow.
- Separate administrative paths from normal application environments.
- Test reachability when the primary identity provider or network component fails.
- Never allow emergency credentials to appear in source code, images, scripts, or routine operational docs.

If credentials must be stored offline, enforce physical controls, tamper-evident seals, custodians, unsealing procedures, inventory checks, and rotation after use. Custody records must never contain secrets readable by unauthorized persons.

## 7. Least privilege in emergency permissions

Break-glass is often seen as a powerful privilege, yet it still requires constraints:

- Applies only to identified keys or key groups.
- Permits only actions needed to resolve the incident.
- Bound to incident ID, purpose, and environment.
- Has an auto-expiring duration.
- Restricts exporting key material; prefers operations via key handles.
- Disallows principals from expanding their own permissions without independent approval.
- Restricts call counts, data types, or backup scope when appropriate.

If broader permissions are needed because scope is not yet determined, those permissions must have explicit justification, shorter lifetimes, heightened monitoring, and independent post-review. Any broad permissions granted during an emergency must be narrowed immediately once the incident stabilizes.

## 8. Dual control and separation of duties

For high-impact keys such as production KEKs, CA keys, master keys, or backup recovery keys, require at least two independent individuals to participate. One person initiates the request; another verifies scope and approves.

Control forms:

- Requester and approver are two distinct identities.
- M-of-N custodians participate in HSM operations per device procedures.
- Two people jointly confirm key ID, action, environment, and incident ID before running the operation.
- Approvals have expiration, single-use limits, or operation-count limits if supported by the platform.
- Executors cannot self-approve their own permissions.

Dual control does not necessarily apply to every emergency operation. For instance, disabling an actively compromised key may require immediate execution under a pre-approved runbook. An organization may allow one operator to trigger containment while requiring independent review immediately afterward. Operations such as export, restore, quorum modification, or key destruction typically require stricter multi-person controls.

## 9. Break-glass activation workflow

A general workflow can include the following steps:

1. **Declare incident:** record incident ID, severity, affected services, and impact.
2. **Identify asset:** identify key ID/version, owner, purpose, and dependent data.
3. **Define operation:** specify the exact action required and desired outcome.
4. **Check normal path:** confirm why normal access is unavailable or too slow.
5. **Approve:** obtain approval proportional to risk; apply dual control when needed.
6. **Authenticate:** use the prepared emergency identity and authentication mechanism.
7. **Grant just-in-time access:** grant minimum permissions with explicit expiry and scope.
8. **Execute:** run the operation per tested runbook, recording results.
9. **Revoke:** revoke grants, temporary credentials, or elevated permissions immediately upon completion.
10. **Review:** inspect audits, data, key state, and affected dependencies.

~~~mermaid
flowchart TD
    A[Detect incident] --> B[Identify key and operation]
    B --> C{Normal access path still available?}
    C -->|Yes| D[Use standard workflow]
    C -->|No or too slow| E[Declare break-glass]
    E --> F[Approval and dual control by risk level]
    F --> G[Authenticate emergency identity]
    G --> H[Grant JIT access with scope and expiry]
    H --> I[Execute operation and audit]
    I --> J[Revoke emergency access]
    J --> K[Post-review and update runbook]
~~~

If an incident requires immediate containment action, runbooks can predefine certain containment operations permitted for rapid activation. Emergency permissions must still be logged and reviewed afterward.

## 10. Just-in-time access and validity duration

Emergency permissions should be granted right before execution and automatically expire after the needed timeframe. This is the **just-in-time (JIT) access** model.

An emergency grant should specify:

- Principal receiving permission.
- Key ID and key version.
- List of permitted actions.
- Incident ID and justification.
- Start time and expiration time.
- Context or environment conditions.
- Approver and executor.
- Limits on operation count or data scope if supported.

Never grant permanent permissions and rely on operators remembering to revoke them. If the platform lacks automatic expiry, enforce a mandatory manual revocation step, alerts, and an accountable owner to confirm.

## 11. Break-glass with KMS and HSM

KMS and HSM platforms offer different mechanisms for emergency permissions. Some services support key policies, grants, roles, key states, and audits; HSMs may support operator roles, quorum, or M-of-N controls. Do not assume all products share identical mechanisms.

A design may include:

- Pre-created emergency roles enabled only via approval.
- Permissions applying only to one key or one key family.
- Key policies with default deny on export and policy modification.
- KMS operations restricted by encryption context or request context.
- HSM administrative ceremonies requiring custodians per defined threshold.
- Auditing of all policy, grant, and key state changes.

With HSMs, separate device administration permissions, partition/security domain administration permissions, and key object usage permissions. Someone administering the device does not necessarily need permission to sign or decrypt with every key.

If the KMS/HSM control plane is unavailable, a break-glass identity cannot recover a service from an unreachable API by itself. DR plans must address backup endpoints, alternate regions/clusters, replicas, backups, and hardware recovery procedures.

## 12. Emergency access for different key types

Each key type has distinct risks and requirements:

| Key type | Possible emergency purpose | Controls to watch |
|---|---|---|
| DEK | Decrypt data or restore a specific backup set | Limit records, tenants, backups, and access duration |
| KEK | Unwrap DEKs or recover key hierarchy | Dual control, key policy, encryption context, and audit |
| HMAC/signing key | Rotate or verify still-valid messages during transition | Avoid granting new signing permissions if only verification is needed; HMAC verify can also create MACs |
| TLS private key | Recover endpoints or replace compromised keys | Prefer a new key; restrict signing and export permissions |
| CA private key | Recover PKI or run issuance/revocation ceremonies | Dedicated PKI workflow, quorum, HSM, and multi-party approval |
| Backup/recovery key | Restore key copies or security domains | Verify backup source, integrity, custody, and restore permissions |

Do not use a single shared emergency key for all purposes. Separating keys by purpose limits consequences and allows recovery without opening unrelated permissions.

## 13. When the identity provider is disrupted

A common reason for needing break-glass is unavailability of the primary identity provider or MFA system. The backup path should be designed to be appropriately independent while remaining auditable.

Options to consider:

- Pre-created emergency identities in the control plane, with separate credentials protected in a vault.
- Backup hardware authenticators held in custody by designated individuals.
- An independent administrative channel restricted by network and enabled only during incidents.
- Predefined alternative approval mechanisms with out-of-band verification.

Do not use unowned shared accounts, passwords written in runbooks, or credentials stored alongside the failing system. If the emergency identity does not rely on the primary IdP, apply compensating controls to prevent it from becoming a persistent backdoor.

## 14. Recovering when KMS/HSM or key policies fail

Different failure modes require different runbooks:

| Incident | Emergency handling direction |
|---|---|
| Misconfigured key policy | Use emergency control-plane role to fix the exact policy after verifying owner, key ID, and change |
| Workload lost decrypt access | Check identity, grants, context, and key state; re-issue appropriately scoped permissions |
| Key disabled by mistake | Verify state, dependencies, and approval before enabling |
| Key compromised | Isolate, disable/revoke, create new key, and evaluate dependent data/signatures |
| KMS region unavailable | Use prepared DR/replica architecture; emergency identities do not replace availability |
| HSM hardware failure | Execute failover or restore per vendor workflow and custodian quorum |
| Lost key backup or wrapping key | Trigger rehearsed recovery workflow; never create a replacement key assuming old data will decrypt |

Specifically, never re-enable a key solely because decrypt operations are failing. Determine whether the key was disabled due to misconfiguration or a compromise incident. If the key was compromised, restoring availability by re-enabling it can reopen access for the attacker.

## 15. Protecting emergency credentials and custody

Emergency credentials are sensitive assets. Storage must match risk level:

- Use a vault or custody storage with physical controls and auditing.
- If stored offline, use tamper-evident seals, recording seal numbers and custodians.
- Separate secret shares via split knowledge procedures if required.
- Use M-of-N to require multiple custodians to participate in recovery.
- Never allow the same person to hold credentials, self-approve, and execute the operation.
- Conduct periodic inventories, verify accessibility, and rotate credentials after use.
- Protect procedure records so unauthorized individuals cannot deduce credentials.

Do not split a secret by manually slicing strings or storing chunks without cryptographic guarantees. If secret sharing is needed, use a properly designed and implemented mechanism with quorum controls and tested recovery procedures.

## 16. Auditing and real-time monitoring

Break-glass must produce a clearer audit trail than normal operations because permissions and risks are higher.

Events to record:

- Who declared the incident, who requested, and who approved.
- Which emergency identity/principal was used.
- Key ID, version, purpose, and action.
- Timestamps of permission grant, expiry, and revocation.
- Applied conditions/context.
- Operation success or failure, request ID, and error code.
- Changes to policies, grants, key state, or key versions.
- Who confirmed completion and post-incident review.

Do not write secrets, raw key material, passwords, tokens, or sensitive plaintext into logs. Audit logs must be forwarded to an isolated, tamper-resistant system readable only by accountable personnel.

When break-glass is activated, send immediate alerts to the security/incident response team. Monitor anomalous operations while permissions exist; alert if permissions are not revoked on time or if out-of-scope actions occur.

## 17. Revoking permissions and ending emergency sessions

Closing break-glass is a mandatory step, not optional cleanup after an incident ends.

Actions to execute:

1. Revoke emergency grants or temporary roles.
2. Invalidate issued credentials/sessions/tokens if possible.
3. Disable or rotate used emergency credentials per policy.
4. Verify no unexpected new principals or grants remain.
5. Confirm key policies and key states have returned to target states.
6. Inspect logs and data accessed during the emergency window.
7. Close the incident access window and archive approval evidence.
8. If secrets or key material may have been exposed, execute rotation/compromise response.

For standing backup emergency identities, revoke temporary permissions and reset or rotate credentials after every use per policy. Do not delete a backup identity if the organization still needs it for recoverability; restore it to a secure state and re-verify custody.

## 18. Post-incident review and runbook improvement

After the incident concludes, conduct an independent review:

- Was break-glass genuinely necessary?
- Were activation conditions and approvals proper?
- Did granted permissions exceed scope?
- Were any actions taken outside the runbook?
- Were emergency credentials exposed or copied?
- Is the audit sufficient to reconstruct the full action sequence?
- Were permissions revoked on schedule?
- Which data and key versions were affected?
- Can the root cause that necessitated break-glass be eliminated?
- What updates are needed for runbooks, contacts, credential custody, and durations?

Post-incident review should involve someone who did not directly execute the operation. If permission abuse, missing audits, or credential exposure is discovered, open a separate security incident and handle it accordingly.

## 19. Break-glass drills

An unrehearsed workflow can fail precisely when needed. Test periodically, but within a safe environment and scope.

Drill contents:

- Authenticate emergency identity during a simulated outage of the primary IdP.
- Execute approval and dual control.
- Grant a JIT grant for the right key/action and verify expiry.
- Perform test operations on test keys or non-production data.
- Revoke permissions and verify sessions/grants are invalidated.
- Confirm alerts and audits reach the right teams.
- Verify runbooks, phone/on-call contacts, and custody.
- Measure recovery time against RTO/RPO.

Do not test destructive operations on production keys merely to prove a workflow. For HSMs, use test environments or ceremonies permitted by the vendor and organization; never reset security domains or delete keys during routine drills.

## 20. Example runbook: recovering DEK unwrap permissions for backups

Suppose the backup service needs to unwrap DEKs to restore data, but an accidental IAM policy change stripped the workload of KMS call permissions. Illustrative workflow:

1. Incident commander confirms the incident impacts backup recovery and creates an incident ID.
2. Key owner identifies the KEK, key version, backup set, tenant, and restore target.
3. Operator verifies the key remains active and shows no signs of compromise.
4. Approver confirms an emergency control-plane action is needed to restore the grant or policy.
5. Emergency identity authenticates via the prepared independent channel.
6. Grant JIT permissions only for the specific key and needed action; do not grant export or schedule deletion.
7. Verify the backup's encryption context matches tenant/purpose.
8. Test on a test backup or limited dataset.
9. Verify recovered data, integrity, and audit records.
10. Revoke temporary permissions, restore standard policy, and review the change that caused the lockout.

If the root cause is key compromise rather than a misconfigured policy, do not follow the enable/grant procedure above. Switch to incident response: isolate the key, generate a new key, assess data, and execute re-encryption/rewrap per plan.

## 21. Logical policy template for break-glass

The example below illustrates required attributes, not direct syntax for a specific cloud KMS:

~~~yaml
policy_name: emergency-backup-recovery
default_effect: deny
activation:
  incident_required: true
  approval_required: 2
  emergency_identity_required: true
  max_duration_minutes: 30
scope:
  resources:
    - key: backup-kek-prod
  actions:
    - unwrap
  conditions:
    environment: production
    purpose: approved-backup-restore
    incident_id: required
restrictions:
  - deny: export
  - deny: update_key_policy
  - deny: schedule_deletion
  - deny: create_grant
audit:
  immediate_alert: true
  immutable_record: true
  post_use_review_required: true
~~~

This template expresses default deny, approval, identity, duration, resource/action scope, restrictions, and auditing. In actual implementations, map fields into the platform's policy engine, verify explicit deny semantics, and confirm emergency grants genuinely auto-expire.

## 22. Common mistakes

- **Using break-glass daily:** turns an exception into a primary access path and defeats controls.
- **One account with full permissions across all keys:** blast radius is too large if credentials are compromised.
- **Emergency identity fully dependent on the failing IdP:** backup path fails when needed.
- **Lacking approval or audit:** impossible to tell who authorized and executed operations.
- **One person requesting, approving, and executing:** lacks separation of duties.
- **Granting permanent permissions:** forgetting to revoke creates a long-lived backdoor.
- **Allowing export by default:** creates copies of key material outside the protection domain.
- **Ignoring key state:** re-enabling a compromised key to restore service.
- **Using emergency access to skip data validation:** risks decrypting the wrong tenant or backup.
- **Never rehearsing:** expired credentials, wrong contacts, or missing runbook steps.
- **Skipping post-review:** missing leftover permissions, exposed credentials, or altered policies.
- **Confusing backup identity with backup availability:** emergency accounts cannot fix a KMS/HSM outage or lost key material.

## 23. Break-glass design and operation checklist

- [ ] Qualifying activation scenarios are defined.
- [ ] Emergency identities are sufficiently independent of primary failure modes.
- [ ] Credentials are protected by custody, MFA, or appropriate hardware mechanisms.
- [ ] Principal, key, action, purpose, and context are clearly restricted.
- [ ] Default deny and JIT grants with expiry are enforced.
- [ ] Approvals and dual control exist for high-risk operations.
- [ ] Control-plane permissions are separated from data-plane permissions.
- [ ] Export, policy modification, and deletion are separately restricted.
- [ ] Runbooks distinguish policy lockout, key compromise, KMS outage, and HSM failure.
- [ ] KMS/HSM audits and real-time alerts are enabled.
- [ ] Steps exist to revoke grants, sessions, and credentials after use.
- [ ] Independent post-review and exception handling exist.
- [ ] Workflows are rehearsed periodically on test keys or safe data.
- [ ] RTO/RPO, backups, replicas, and dependencies are verified.
- [ ] Emergency identities and custody are inventoried, rotated, and reviewed periodically.

Break-glass key access is a controlled recovery mechanism for situations normal access permissions cannot address. It is secure only when backup identities are prepared in advance, permissions are granted by objective and duration, sensitive operations carry appropriate approvals, all activities are monitored, and permissions are revoked immediately upon completion. Combined with runbooks clearly distinguishing failure modes, periodic drills, and independent post-review, organizations can maintain recoverability without turning emergency permissions into a standing backdoor.
