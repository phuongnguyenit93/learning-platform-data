# Break-Glass Review in Emergency Access and IAM Lifecycle

**Break-glass review** is the periodic and event-driven verification process to confirm that **emergency administrative access paths remain usable when needed, only authorized personnel can access them, every use leaves evidence, and resulting privileges are revoked after an incident**. The review scope covers not only an account named "emergency," but also credentials, custodians, authentication paths, privilege scope, activation conditions, response procedures, sessions/tokens, exception configurations, and logs.

Suppose an enterprise maintains an emergency admin account to recover its Identity Provider (IdP) when Single Sign-On (SSO) fails. The account successfully signed in during the latest drill, yet the engineer managing credentials has transferred departments and an old password was once stored in internal documentation. **Evaluating only whether the account status is Active misses a major risk**: someone no longer assigned to the role may know the secret and use an admin path independent of SSO.

Within the **Identity and Access Management (IAM)** module following the **Joiner–Mover–Leaver (JML)** model, break-glass review is part of privileged governance involving **IdP, SSO, SCIM, RBAC/ABAC, PAM/JIT, service accounts, access review, auditing, and reconciliation**. The goal is to reduce residual access **without sacrificing recovery capability when a real incident occurs**.

## 1. Review Objectives and Scope

A thorough review answers four groups of questions simultaneously:

1. **Availability — is it still usable?** Does the access path depend on the very IdP, MFA, PAM, or network it is meant to recover?
2. **Security — is it protected against abuse?** Who holds credentials, is scope restricted, and are alerts and controls in place to prevent routine use?
3. **Accountability — is it traceable?** Are incident IDs, executing actors, changes, evidence, and independent post-incident reviews captured?
4. **Lifecycle — has it been updated/revoked properly?** Have Mover/Leaver personnel, old sessions, temporary privileges, secrets, and exceptions been addressed?

| Review Subject | Example | Warning Signs |
| --- | --- | --- |
| Emergency account | Local admin or tenant recovery account | Ownerless account; used routinely |
| Privilege | Tenant admin, restore, policy recovery | Scope broader than needed or permissions drifted |
| Credential | Password, hardware authenticator, recovery material | Secret previously copied or not rotated post-incident |
| Custodian | Person holding/managing retrieval method | Mover/Leaver status or missing backup |
| Authentication path | Local login, independent recovery route | Depends on a failure-prone system |
| Approval/runbook | Trigger, authority, out-of-band channel | Missing delegation when approver is absent |
| Session/token | Admin sessions and issued credentials | Still valid after incident closure |
| Detection/audit | Sign-in alerts, transcripts, event logs | Operator can delete their own trail |
| Remediation | Revoke, rotate, policy rollback | Post-incident review items incomplete |

**Break-glass review differs from recertifying routine admin privileges.** The focus is on **readiness of the emergency mechanism** paired with heightened protections commensurate with its privileges.

## 2. Distinguishing Related Review Activities

| Activity | Primary Question | When Performed? |
| --- | --- | --- |
| **Access review/recertification** | Who still needs the entitlement? | Periodically and upon JML events |
| **Break-glass design review** | Do emergency architecture and privileges match recovery needs? | After major changes and periodically |
| **Credential custody review** | Who can retrieve or knows the secret? | Periodically, upon Mover/Leaver, or suspected leak |
| **Emergency access drill** | Does the emergency path work under simulated failure? | According to approved drill schedule |
| **Post-use review** | Was a specific use valid, cleaned up, and verified? | After every activation |
| **Reconciliation** | Do actual entitlements differ from desired state? | Event-driven/periodically and post-remediation |

A successful sign-in drill **does not prove** credential custodians are still appropriate; a completed membership review **does not prove** the account remains usable during an IdP outage. Both forms of evidence complement each other.

## 3. Inventory: Knowing Every Break-Glass Path That Exists

Before reviewing, build a complete inventory. A system may have multiple recovery paths: tenant emergency accounts, local administrators, database recovery modes, network device admin accounts, or vault-specific recovery credentials.

| Inventory Field | Meaning |
| --- | --- |
| `emergencyAccessId` | Stable identifier for the access mechanism |
| `targetSystem` / `tenantId` | System and tenant being recovered |
| `accountId` | Emergency identity/account at the target |
| `allowedPurpose` | Permitted incident types or tasks |
| `privilegeMapping` | Usable roles/permissions |
| `credentialCustodian` | Person/group responsible for custody |
| `accessProcedureOwner` | Owner of the activation procedure |
| `approvalPolicy` | Activation rules, exceptions, SoD |
| `credentialStorageReference` | Reference to secure store, not the secret |
| `lastSuccessfulTest` | Evidence of most recent test |
| `lastActivation` | Most recent actual use |
| `reviewStatus` | Review outcome and open remediations |

This inventory is an **illustrative model**, not a SCIM or vendor-mandated schema. Never store passwords, recovery codes, or secret keys in metadata fields. Any local or administrative account lacking an owner must be prioritized for investigation as potential residual access.

## 4. Selecting Review Cadence by Risk and Events

No single fixed frequency suits every organization. Cadence is determined by **privilege level, infrastructure dependencies, disruption potential, compliance obligations, and personnel turnover**.

Events that should trigger an ad-hoc review:

- **Mover/Leaver** of a custodian, approver, incident commander, or recovery team member.
- Changes to **MFA, conditional access, federation, or SSO** that could affect the fallback path.
- Changes to **roles/permissions** of the emergency account or tenant architecture.
- Migration of **vault, secret storage, network access**, or authentication devices.
- Every actual **activation**, whether successful or failed.
- Suspected **credential exposure**, unauthorized use, or security events.
- Failed drills, missing alerts, or outdated runbooks.
- Changes in organizational requirements, operating partners, or disaster recovery plans.

For example, an organization might schedule quarterly custodian reviews and separate planned drills. This is merely illustrative: follow **risk assessment and policy** rather than assuming "quarterly" is a universal standard.

## 5. End-to-End Review Process

```mermaid
flowchart TD
    A[Initiate scheduled or event-driven review] --> B[Reconcile inventory and owner]
    B --> C[Read account, role, credential custody, JML]
    C --> D[Check recovery path independence]
    D --> E[Evaluate logs, activations, and incidents]
    E --> F[Reviewer makes decision]
    F --> G{Outcome}
    G -->|Keep with justification| H[Certify and schedule next review]
    G -->|Fix drift| I[Remediate / rotate / update runbook]
    G -->|No longer needed| J[Decommission with verified alternative]
    I --> K[Readback and safe testing]
    J --> K
    K --> L{Criteria met?}
    L -->|No| M[Escalate, assign owner and deadline]
    L -->|Yes| N[Verified closure]
    H --> O[Audit and reporting]
    N --> O
    M --> O
```

**Never disable the last emergency account solely because a metadata field is missing** if doing so could eliminate recovery capability. Assess the risk, apply temporary protection, establish an alternative path, and execute changes under control.

## 6. Reviewing Authority and Credential Custodians

An approver or custodian list can become stale the moment personnel change. Reviewers must verify:

1. Do individuals with retrieval access still hold valid employment/contractual relationships?
2. Are they still assigned response duties for that exact system/tenant?
3. Are authorized alternates available when primary custodians are absent?
4. Has access to vaults/devices—not just IdP groups—been updated?
5. Has anyone previously learned the password, copied the secret, or held recovery material?
6. Are there **Separation of Duties (SoD)** conflicts between requester, approver, and executor?
7. Does one person hold all access factors and also have permission to alter/delete audit logs?
8. Would rotating credentials affect activation capability for remaining authorized personnel?

**Removing vault read access does not make someone forget a secret they already saw.** Upon Mover/Leaver or suspected exposure, evaluate rotation, physical media retrieval, and commensurate monitoring.

## 7. Joiner: Reviewing Eligibility to Become a Responder

A **Joiner** entering an operations/response team does not automatically become authorized to use break-glass. Identity, responsibilities, training, authentication assurance, and onboarding approvals must be checked.

Distinguish:

- **Eligible:** permitted to participate in response workflows and request activation per policy.
- **Custodian:** responsible for managing/holding emergency access factors.
- **Approver:** authorized to grant approval or govern exceptions.
- **Active emergency privilege:** actual privilege currently in use during a specific situation.

These roles may belong to different individuals. On-call staff **should not automatically retain standing global-admin privileges** when duties can be handled via PAM/JIT/JEA.

## 8. Mover: Updating Emergency Personnel and Scope

| Mover Event | Drift to Detect | Required Action |
| --- | --- | --- |
| SRE transfers to Product | Retains read access to emergency credentials | Revoke custody, evaluate rotation |
| Engineer changes assigned tenant | Retains access to old tenant | Narrow scope, update runbook |
| Approver changes department | Approval delegation still active | Reassign authorized approver |
| On-call rotation changes | Off-rotation user retains JIT activation | Adjust eligibility and time limits |
| Vault ownership transfers | Former owner keeps copy of recovery material | Retrieve physical media, check old secrets |

**Mover is not just adding new permissions.** Old privileges must be revoked **everywhere**: IdP/AD, vault, local accounts, approval lists, out-of-band retrieval mechanisms, and authentication devices.

## 9. Leaver: Eliminating Access Paths Independent of SSO

For departing employees or custodians, the Leaver process must handle:

1. Disable business accounts in IdP/directory.
2. Revoke eligibility, approval rights, and response group memberships.
3. Remove credential retrieval access in vaults and out-of-band channels.
4. Retrieve physical media, hardware authenticators, and sensitive recovery documents.
5. Evaluate rotation of secrets that may have been known or copied.
6. Terminate active sessions/tokens and emergency privileges per system capabilities.
7. Transfer custody to a new qualified custodian.
8. Perform readback and controlled drills to verify **the recovery path still works**.

**Disabling the IdP account does not eliminate a break-glass path independent of the IdP.** If the recovery account uses separate credentials, revocation must occur directly within that mechanism.

## 10. Evaluating Least Privilege and SoD

A break-glass account may require high privileges to repair broken policies. Nevertheless, reviewers must verify whether **those privileges are necessary to recover the specific system**.

| Question | Good Sign |
| --- | --- |
| Can the account recover the target system? | Verified necessary permissions exist |
| Are tenant-wide rights granted for small tasks? | Prefer JEA/JIT when normal paths work |
| Can recovery domains be separated? | Narrow scope and separate inventory |
| Can the account edit/delete its own audit logs? | Independent controls and protected logs exist |
| Can one person retrieve secrets and self-approve all actions? | Compensating controls/dual control applied where appropriate |
| Are shared accounts untraceable? | Tied to individuals via custody/incident/session |
| Are permanent exceptions used for routine work? | No; exceptions are controlled and post-reviewed |

**Least privilege does not mean stripping an emergency role to the point that recovery becomes impossible.** Test recovery capability and apply monitoring, custody, and compensating approvals for genuinely required elevated privileges.

## 11. Verifying Recovery Path Independence

An emergency account is only useful if it remains usable in the failure scenario it was designed to handle.

Reviewers should build a **dependency map**:

| Dependency | Review Question |
| --- | --- |
| IdP / federation | Does sign-in depend on the very IdP that could fail? |
| MFA | Does the auth factor depend on a device/service that could go down? |
| Conditional access | Could policies inadvertently lock out the emergency account? |
| PAM/vault | During a PAM outage, what is the fallback credential retrieval method? |
| Network/VPN/DNS | Does the admin path depend on the infrastructure needing rescue? |
| Monitoring | Are events recorded and forwarded if part of IAM fails? |
| Runbook/ticket | Can responders read instructions if the wiki goes down? |
| Personnel | Are authorized individuals available across different time zones/shifts? |

Do not treat "excluding the account from an MFA policy" as the default answer. **Evaluate the threat model and platform guidance**, select strong resilient authentication, and apply appropriate access controls and alerts.

## 12. Reviewing Sign-In Activity and Actual Activations

Every use of an emergency account requires a verified justification. Reconcile:

- **Login success/failure** of the emergency account.
- **Credential retrieval** from the vault or fallback media.
- **Incident/ticket ID** and activation criteria.
- **Actual executor** and approver/incident commander.
- **Connection source, timestamp, and target resources**.
- **Changes to roles/policies/accounts, secrets, and configurations**.
- **Incident closure time** versus how long the session stayed active.
- **Post-incident review evidence**, scope of changes, and restoration.
- **Sign-ins without an incident**, especially outside scheduled drills.

A break-glass sign-in without a valid incident should trigger **alerts and investigation**, though it should not automatically be concluded as malicious if it was an approved test with an improperly recorded correlation ID.

## 13. Post-Use Review: After Every Break-Glass Use

Post-use review must verify **both the legitimacy of the activation decision and the completeness of privilege cleanup**.

Sample workflow:

1. Cross-check usage justification against triggers/runbook.
2. Verify identities of the credential retriever and operator.
3. Verify who approved, exception reasoning, and timestamps.
4. Compare **actual changes** against authorized recovery scope.
5. Check whether credentials were exposed, copied, or entered into insecure channels.
6. Close/revoke active administrative sessions.
7. Handle issued access/refresh tokens, API keys, or secrets.
8. Revert conditional access exceptions, temporary roles, or relaxed policies.
9. Check newly created accounts, groups/ACLs, and secondary access paths.
10. Verify services are restored and normal access controls are re-applied.
11. Record unresolved drift with owner, deadline, and evidence.
12. Conduct an independent post-incident review, and update procedures and alerts.

**Changing a password does not automatically invalidate all sessions/tokens.** Self-contained JWTs may remain accepted by APIs until expiry unless appropriate state checks or revocation mechanisms exist.

## 14. Emergent Privileges and "Privilege Residue"

**Privilege residue** is access or paths remaining after response concludes. Recovery can create multiple sources of residue:

| Source | Example | Verification |
| --- | --- | --- |
| Temporary role/group | Assigning `cloud-admin` to a responder | Readback entitlements at IdP and cloud |
| Session | Console session never logged out | Close or invalidate session per platform |
| Token | Access token carrying stale admin claims | Negative authorization test |
| API key | Fallback key created to repair system | Inventory, revoke/rotate |
| Local account | Newly created recovery account | Keep/delete decision per policy |
| Policy exception | Bypassing MFA or conditional policy | Revert and test |
| ACL | Direct permission on resource | Compare desired/observed state |
| Monitoring exception | Disabling alerts during troubleshooting | Re-enable and verify events |

**A connector returning HTTP 200 is not proof that all privileges have vanished.** A SaaS application may retain a local role after the IdP removes a group. Reconciliation and readback at the authorization enforcement point are required.

## 15. IdP, SSO, SCIM, and Effective Privilege State

| Component | What to Review? | Limitation |
| --- | --- | --- |
| **IdP/AD** | Account, groups, emergency exclusions | Does not govern all local recovery accounts |
| **SSO/OIDC/SAML** | Federation trusts and related sessions | Disabling IdP does not close all RP sessions |
| **SCIM/connector** | Provisioned/deprovisioned Users/Groups/roles | Not a protocol for revoking all tokens |
| **RBAC** | Role-based recovery privileges | Broad roles can leave excess privileges |
| **ABAC/PBAC** | Restrictions by resource/context/incident | Must be enforced at PEP using trusted data |
| **PAM/JIT/JEA** | Short-lived activations, restricted commands | May be unavailable during an outage |
| **IGA/JML** | Are eligible personnel and custodians still valid? | Must read authoritative sources |
| **Audit/reconciliation** | Access history and residual privileges | Does not replace enforcement at the target |

**An OIDC ID token must not be treated as an access token for API calls.** APIs must validate issuer, audience, scope/permissions, and applicable authorization policies; a successful emergency sign-in does not confer unconditional access to all resources.

## 16. Safe Testing and Drills

Break-glass drills must balance **readiness** with **risk of disruption**. Never break production intentionally just to test.

| Scenario | Expectation |
| --- | --- |
| Primary IdP unavailable in simulation | Fallback path remains valid |
| PAM/vault disconnected | Policy-compliant credential retrieval procedure exists |
| Primary custodian absent | Authorized alternate can act |
| Former custodian is a Leaver | Can no longer retrieve current credentials |
| Unauthorized requester only | Cannot self-activate |
| Account activated without an incident | Alert triggered and investigated |
| Emergency privilege restricted to resource A | Does not automatically grant access to B |
| Valid sign-in but out-of-scope action | Denied if platform supports it, or detected/investigated |
| Incident ends | Sessions/tokens/temporary privileges handled |
| Credential rotation | Authorized personnel can still recover |
| Primary monitoring fails | Plan preserves supplemental evidence |

After testing, record **scenario, environment, participants, passed/failed steps, gaps discovered, and remediation plan**. A successful sign-in alone does not prove critical recovery actions can execute; test recovery actions using a safe, pre-approved method.

## 17. Reviewing Rarely Used Emergency Accounts

Break-glass accounts are typically **rarely or never used** in normal operations. Therefore, low `lastLogin` cannot be used as the sole reason to delete the account or automatically downgrade its privileges.

Evaluate:

- **Does a clear recovery scenario still exist?**
- Is there an alternative recovery path that is tested and better governed?
- Does the account need its current privileges to handle critical failures?
- Are credential custodians still valid?
- Are rare or unusual sign-ins investigated?
- Is the latest test recent enough relative to architectural changes?
- Are credentials being misused by scripts or scheduled jobs?

If the mechanism is no longer needed, **decommissioning** must include a transition plan and recovery test before removing the final access path.

## 18. Service Accounts, Workloads, and Automated Recovery Paths

Workloads may need recovery mechanisms, yet **must not borrow break-glass credentials for routine CI/CD or cron jobs**.

Reviewers should verify:
- Is there a dedicated service identity, owner, and minimal scope?
- Do recovery scripts require confirmation from an authorized human when appropriate?
- Are secrets stored in easily readable pipeline variables or logs?
- Are replay protections, environment/tenant limits, and expirations in place?
- Can the automation creator who underwent Mover/Leaver still edit the job or read secrets?
- How are machine-to-machine permissions reconciled against actual resources?
- If revoking a service credential, which dependencies must be handled first?

**Do not blindly delete critical workloads**, yet do not keep an unowned or unjustified high-privilege service account. Human emergency paths and workload identities should be governed separately.

## 19. Review Decisions and Exception Handling

| Outcome | When Appropriate? | Accompanying Requirements |
| --- | --- | --- |
| **Certify / Keep** | Mechanism needed, privileges appropriate, custody secure | Reason, owner, next review date |
| **Reduce scope** | Recovery possible with fewer privileges | Test recovery capability |
| **Rotate credential** | Post-use, suspected leak, or custodian change | Rotation plan and retest |
| **Change custodian** | Response team or duties changed | Revoke old custody, update runbook |
| **Update dependencies** | SSO/MFA/PAM/network changed | Drill against new architecture |
| **Investigate** | Missing owner, logs, or evidence | Alert, deadline, interim controls |
| **Decommission** | No longer needed and safe alternative exists | Change approval, recovery test prior to deletion |
| **Exception** | Drift cannot be resolved immediately | Owner, reason, timebox, compensating controls |

Never treat **Overdue / No response** as an automatic Keep. For high-risk items, escalate, heighten monitoring, or apply interim handling per policy while avoiding loss of recovery capability without a fallback plan.

## 20. Audit Evidence and Metrics

Every review should record **campaign/review ID, emergency access ID, target account, custodian, reviewer, policy version, snapshot time, dependency map, log/incident references, decision, remediation, and readback**.

Never store plaintext passwords, OTPs, tokens, cookies, private keys, or secrets in evidence. Store logs with integrity protection and access control, ideally protected independently of the privileges break-glass governs.

| Metric | Purpose |
| --- | --- |
| **Custody review coverage** | Percentage of mechanisms with re-confirmed custodians |
| **Recovery drill success rate** | Ability of emergency paths to function in tests |
| **Unauthorized activation count** | Uses outside valid incidents/drills |
| **Activation detection latency** | Alert delay when break-glass is used |
| **Post-use review completion** | Percentage of activations with post-use review |
| **Residual emergency privileges** | Privileges/tokens/ACLs remaining post-incident closure |
| **Credential rotation completion** | Secrets requiring change that have been rotated |
| **Mover/Leaver custody drift** | Personnel without duties who still have credential retrieval access |
| **Dependency failures** | Common points of failure rendering recovery paths useless |
| **Remediation verification rate** | Percentage of issues fixed with readback |
| **Runbook freshness** | Time since latest update/drill |

**Low activation counts do not prove break-glass is secure or ready.** Similarly, completing a review form does not prove credentials, sessions, or excess privileges have been addressed.

## 21. Example: Post-IdP Incident Review

Illustrative scenario: a misconfigured sign-in policy locked administrators out of the tenant. The response team used the emergency path to recover.

| Review Item | Finding | Action |
| --- | --- | --- |
| Trigger | Loss of standard sign-in capability | Confirm alignment with runbook |
| Custodian | Authorized on-call responder | Save credential retrieval evidence |
| Scope | Account fixed policy of affected tenant | Verify no out-of-incident changes |
| Monitoring | Emergency sign-in alert fired | Reconcile incident ID and logs |
| Session | Admin session still active post-recovery | Close or invalidate per platform |
| Credential | Secret retrieved via shared mechanism | Evaluate rotation and everyone who accessed it |
| Policy | Temporary exception not reverted | Restore policy, verify |
| JML | One approver had a Mover event | Update authority/owner |
| Recovery readiness | Normal path restored | Run safe verification drill and close incident |

Review conclusions must separate **service restored** from **emergency privileges cleaned up**. If an exception remains active, the control item cannot be closed as complete.

## 22. Review Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Ownerless account | Priority investigation, assign owner and interim controls |
| Credential custodian becomes Leaver | Revoke custody, evaluate rotation |
| MFA change breaks recovery path | Detected via testing and fixed |
| Break-glass used for daily tasks | Alert, transition to PAM/JIT |
| Incident ended but token remains valid | Do not close remediation; handle sessions/tokens |
| Account unused for a long time | Review purpose and test availability; do not auto-delete |
| Reviewer lacks authority | Cannot self-certify |
| Uninventoried local account discovered | Add to inventory, investigate ownership |
| Rotation succeeds but authorized users cannot sign in | Must remediate recovery readiness |
| Connector reports revoke success but target role stays | Readback detects and escalates |
| Workload uses emergency credential | Flag violation, replace with proper service identity |
| Missing logs for an activation | Post-incident review fails gate; address evidence and alerting |

## 23. Self-Check Questions

**Scenario A:** A break-glass account has not been logged into for six months. Should it be deleted for "inactivity"? **Not automatically.** Evaluate recovery purpose, alternative paths, and drill results.

**Scenario B:** A Leaver employee previously knew the break-glass password, even though their IdP account is disabled. Is further action needed? **Yes.** Update custody and evaluate independent credential rotation.

**Scenario C:** During an IdP outage, the emergency path still calls the IdP to authenticate. What should the review conclude? **The design fails to meet that fallback objective** unless an appropriate independent path exists.

**Scenario D:** The incident ends and the password is changed, yet an admin token still accesses the API. Can cleanup be marked complete? **Not yet.** Handle tokens/sessions and verify at the target.

**Scenario E:** A reviewer sees the account has broad privileges, but only those privileges suffice to repair broken policies. Must privileges be downgraded immediately? **No;** evaluate necessity, test recovery, and add commensurate monitoring/custody.

**Scenario F:** A job uses the break-glass key nightly. How must the review handle this? **Do not keep it as a standing credential**; design a dedicated workload identity and remove the dependency under control.

## Key Takeaways

**Break-glass review** must simultaneously prove **recovery readiness, privileged protection, user accountability, and post-incident privilege cleanup**. Inspect **inventory, owners/custodians, independence from IdP/SSO/PAM/MFA, activation criteria, logs, drills, credentials, sessions/tokens, policy exceptions, and post-incident review evidence**. Combine **Joiner–Mover–Leaver controls, least privilege, SoD, IdP/SSO, SCIM, RBAC/ABAC, service identity, and reconciliation** so the emergency mechanism **genuinely works when systems fail without creating an ungoverned residual administrative path**.
