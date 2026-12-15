# Post-Use Revocation in Emergency Access: Ending Emergency Privileges and Verifying Zero Remaining Access Paths

**Post-use revocation** in **Emergency Access** is the process of **terminating activated emergency access privileges**, blocking sessions and credentials that could continue working, revoking entitlements that no longer have a basis, **verifying outcomes at target systems**, and completing post-incident review. This activity is especially critical for *break-glass access*, emergency administrative accounts, **Just-in-Time (JIT)** privileges, access used during IdP/PAM outages, and credentials disclosed during system rescue workflows.

For example, during a production incident, An is allowed to use temporary privilege `prod-operator` for 45 minutes to restore `order-api`. Once the service recovers, closing ticket `INC-482` or clicking "End session" in PAM **is not enough** to confirm An lost privileged access: an SSH session may remain open; a cloud or Kubernetes token may still be valid; a copied key may still authenticate; a local account may remain active. A reliable revocation process must address **each access path**, then verify **actual access has lost validity** per security requirements.

This lesson belongs to the **Emergency access** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. The module examines the **Joiner–Mover–Leaver (JML)** identity lifecycle from verification and account creation through provisioning, review, and revocation upon role changes; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**. Within that lifecycle, Emergency Access is a **controlled exception mechanism** for handling incidents, while post-use revocation ensures the exception **never turns into a standing privilege**.

After this lesson, you will be able to distinguish the kinds of emergency access requiring revocation; inventory related sessions, tokens, secrets, roles, and accounts; design the workflow **end → contain → revoke → rotate → verify → review → close**; handle failing systems or targets lacking readback; measure residual access duration; and integrate post-use revocation with PAM/JIT, JML, SoD, audits, and workload identities.

> **Core principle:** *Revoke requested*, *revoke applied*, and *revoke verified* are **three distinct tiers of evidence**. Never use a single `CLOSED` flag to hide unverified tiers.

## 1. Why Is Emergency Access Especially Prone to Leaving Residual Privileges?

Emergency privileges are typically granted under time pressure, while normal controls fail or work cannot wait. They carry heightened risk characteristics:

- **Broad privileges:** system recovery demands editing configurations, restarting services, changing routes, or restoring data.
- **Fallback paths:** local accounts or backup credentials operate when SSO/PAM/IdP are unavailable.
- **Unpredictable timing:** incidents may finish early or run past planned windows.
- **Multiple target systems:** cloud, databases, clusters, networks, vaults, and SaaS participate in recovery.
- **Shared evidence:** shift handovers, incident timelines, and independent reviews may be involved.
- **Secret exposure risk:** passwords/keys may be disclosed to operators via escrow; "returning the password" does not erase it from memory.

If not revoked after use, a timely emergency privilege can become an ungoverned **standing privilege**. This violates **least privilege** and magnifies blast radius if an identity or workstation is later compromised.

### 1.1. Three Commonly Misunderstood Events

| Event | What Is Known for Certain | What Remains Unproven |
| --- | --- | --- |
| Incident ticket turns `RESOLVED` | Operational task declared handled | PAM/JIT privileges, tokens, and sessions lost validity |
| PAM records `SESSION_ENDED` | PAM closed the session it managed | No other direct connections/sessions exist on targets |
| IAM removes role from IdP | Desired assignment/group changed | Cloud, SaaS, tokens/credentials, and APIs all deny access |
| Credential vault records "check-in" | Return/checkout-closure action logged | Previously disclosed secret no longer works |
| SCIM connector returns success | Request accepted/applied per target semantics | Old sessions and direct app grants disappeared |
| User logs out of SSO | One part of sign-in session ended | Access tokens or independent local accounts are invalidated |

**What matters is effective privilege**, not merely ticket or connector status.

## 2. What to Revoke? Inventory the Access Surface First

**Emergency Access** can span multiple layers. Each layer requires distinct termination and verification methods.

| Target | Example | Revocation Actions Potentially Needed | Expected Evidence |
| --- | --- | --- | --- |
| **JIT role activation** | `prod-operator` in PAM | End activation/assignment | Role no longer active |
| **PAM/bastion session** | SSH/remote admin session | Terminate session, block reconnects | No valid privileged sessions remain |
| **IdP/directory group** | `emergency-admins` | Remove membership/assignment | Readback shows group absent |
| **Cloud temporary credentials** | STS/session tokens | Expire, revoke/deny per platform capability | Privileged APIs stop accepting |
| **OAuth access/refresh token** | Token calling admin APIs | Revoke refresh tokens and handle access tokens per supported mechanism | API denies restricted actions |
| **API key/SSH key/certificate** | Key issued to enter target | Disable/revoke/rotate key or cert | Connection via old credential blocked |
| **Local break-glass account** | Backup account on host/DB | Reset credential, lock/restrict per policy | Old credential fails; account back at baseline |
| **Vault secret checkout** | Password disclosed to operator | Close checkout and rotate/replace | Old secret fails authentication |
| **Database grant** | Temporary `db_admin` | `REVOKE` roles/privileges or terminate sessions | DB roles and sessions verified |
| **Kubernetes RBAC/token** | `ClusterRoleBinding`/JIT kubeconfig | Remove binding, invalidate tokens if supported, block sessions | Kubernetes API denies out-of-baseline actions |
| **Network access path** | Temporary VPN/jump-host/tunnel | Remove route/firewall grant/remote session | No out-of-scope entry paths remain |
| **Workload service principal** | Emergency job using app-only token | Narrow API scope, revoke emergency credentials/roles | Workload cannot invoke emergency actions |
| **Temporary resource share** | Emergency dataset access | Remove share/direct ACL | Resource no longer open to subject |

**There is no single "revoke all" command that works across every platform.** Handling depends on credential type, caching, token lifetimes, target APIs, and risk tier.

### 2.1. Build the Inventory When Granting Access

A strong Emergency Access issuance workflow creates a **grant inventory** at activation time:

- `emergencyGrantId` and `incidentId`.
- Grantee: stable human/workload identity ID.
- Target account, target system, resource scope.
- Activated roles, permissions, or sessions/credentials.
- Grant source: PAM/JIT, IdP, local account, SCIM, manual grant.
- `activatedAt`, `validUntil`, rationale, and approver.
- Corresponding revocation path, dependencies, and owner.
- Immediate-blocking capability and target verification method.
- Audit/correlation data for the usage instance.

**You cannot reliably revoke a privilege the system does not know it opened.** If privileges were granted manually mid-incident, record them fully once stabilized and reconcile on targets.

## 3. Distinguishing Four Milestones: Task Completion, Expiry, Revocation, and Verification

These timestamps often differ:

| Milestone | Meaning | Example |
| --- | --- | --- |
| `workCompletedAt` | Emergency task finished operationally | 10:00 |
| `grantValidUntil` | Permitted time window expires | 10:15 |
| `revocationRequestedAt` | Workflow dispatches revocation operation | 10:01 |
| `revocationAppliedAt` | Target/connector confirms applying operation | 10:03 |
| `revocationVerifiedAt` | Readback/verification proves old privilege stopped working | 10:05 |
| `postUseReviewClosedAt` | Action review and case file completed | 15:30 |

**Privileges should end when the need ends**, without waiting out the full TTL if the incident finished and safe termination is feasible.

Residual exposure can be measured as:

```text
revocationLag = revocationVerifiedAt - revocationRequiredAt

Where revocationRequiredAt is typically the earliest point
when the grant expires or loses its justification basis,
per policy and authoritative events.
```

If access should have ended at 10:00 yet loss of access is verified only at 10:20, there is a **20-minute window without proof of full blockage**. That does not prove abuse occurred during those 20 minutes, yet it is a risk window that must be recorded clearly.

### 3.1. When Must Revocation Start?

One or more triggers:

- Incident commander confirms the emergency task **is complete**.
- User clicks end and the system verifies no permitted tasks remain.
- `validUntil`/TTL expires.
- Policy detects emergency privileges used out of scope.
- Reviewer/owner withdraws approval.
- Employee undergoes Mover/Leaver, or contract/on-call shift ends.
- Credential leak detected or account compromise suspected.
- Target/role/policy no longer satisfies grant conditions.
- IdP/PAM services recover, requiring break-glass closure per procedure.

**Use both event-driven triggers and periodic overdue sweeps**, because events can drop, callbacks lag, or schedulers fail.

## 4. State Model for Post-Use Revocation

A single `REVOKED` state rarely suffices for multi-target environments. Consider a reference state machine:

| State | Meaning |
| --- | --- |
| `ACTIVE` | Emergency privilege still effective |
| `CLOSURE_REQUESTED` | Request to end privilege received |
| `REVOKE_PLANNED` | Revocation path, targets, and owner identified |
| `REVOKING` | Blocking/removing privileges |
| `ROTATION_PENDING` | Disclosed secret/key still requires replacement |
| `VERIFYING` | Reading back target roles/sessions/tokens |
| `VERIFIED_REVOKED` | Mandatory blocking criteria verified |
| `PARTIAL` | Some targets handled; other mandatory targets still pending |
| `FAILED` | A revocation operation failed requiring intervention |
| `UNKNOWN` | Insufficient evidence to conclude target privilege state |
| `POST_USE_REVIEW_PENDING` | Privileges closed yet post-review unfinished |
| `CLOSED_WITH_EVIDENCE` | Revocation and post-review satisfy closure criteria |
| `REOPENED` | Residual access rediscovered or prior conclusion invalidated |

```mermaid
flowchart TD
    A[ACTIVE] --> B[CLOSURE_REQUESTED / TTL expired]
    B --> C[REVOKE_PLANNED]
    C --> D[REVOKING]
    D --> E[ROTATION_PENDING if credential exposed]
    D --> F[VERIFYING]
    E --> F
    F --> G{All mandatory criteria met?}
    G -- Yes --> H[VERIFIED_REVOKED]
    G -- No --> I[PARTIAL / FAILED / UNKNOWN]
    I --> J[Retry, containment, escalation]
    J --> D
    H --> K[POST_USE_REVIEW_PENDING]
    K --> L[CLOSED_WITH_EVIDENCE]
    L --> M[REOPENED if access path remains]
    M --> C
```

**This is an illustrative model, not a mandatory PAM or IAM standard.** Separate overall state from per-target state; never force the workflow to `CLOSED` while an emergency credential still works.

### 4.1. States Must Be Evidence-Backed

Workflows must not allow clients to send `PATCH status=CLOSED_WITH_EVIDENCE`. Only an authorized verification component may record verified outcomes, carrying **correlation ID, actor, timestamp, target evidence, and policy version**.

## 5. Standard Workflow: End → Contain → Revoke → Rotate → Verify → Review

A trustworthy workflow covers these steps.

### Step 1 — Confirm Task Completion

- Confirm the incident/task finished or was canceled.
- Identify active privilege holders, open sessions, active roles, targets, and issued credentials.
- Check for **unfinished safety-critical operations** or valid handover workflows.
- Record `revocationRequiredAt` from the event/approval/TTL.
- Block new activations or silent extensions during closure.

**Do not wait for all operational changes to be reverted before revoking emergency access.** Configuration restoration and access-path closure are related yet distinct activities.

### Step 2 — Containment: Prevent Further Risky Actions

- Halt new JIT activations for the closing grant.
- Block privileged actions at API/PDP/PEP per current policy.
- Restrict/terminate sessions and remote access paths where feasible.
- Prioritize blocking keys/tokens at risk of exposure or abuse.
- If immediate target revocation is impossible, consider **network isolation or controlled deny policies** to curb usability.

Containment **does not always mean deleting entire accounts or killing every process**. Measures must account for disruption risk and active recovery tasks, especially while systems are still stabilizing.

### Step 3 — Revoke: Remove Privileges and Access Paths

- End emergency role assignments/activations.
- Remove groups, target roles, direct permissions, and exceptions stemming from the grant.
- Revoke or block tokens/credentials per platform capability.
- Close related sessions and tunnels/remote connections.
- Restore **approved baseline privilege state**, rather than applying a blind "undo" across everything.

### Step 4 — Rotate: Replace Disclosed Credentials

If passwords, secrets, API keys, or private keys were seen by operators or passed into scripts during the incident, evaluate and execute **rotation/invalidation**. Closing a checkout never makes a disclosed secret safe.

When rotating secrets:
- Identify targets and legitimate dependencies actually using the credential.
- Replace the credential **without destroying the last-resort rescue path**.
- Update vaults/authorized consumers and test with the new credential.
- Invalidate the old credential and verify **it can no longer authenticate**.
- Protect audits; never write new or old secrets into tickets.

### Step 5 — Verify: Reconcile Every Target System

- Read back accounts, roles, groups, and direct grants.
- Check session/PAM activation states.
- Check token and key validity per supported mechanisms; for sensitive rights, run a **safe negative authorization test** at the API.
- Distinguish `ABSENT`, `BLOCKED`, `UNKNOWN`, and `STILL_PRESENT`.
- Record `verifiedAt`, evidence source, and verifier identity/system.

### Step 6 — Post-Use Review: Examine Entire Usage

- Compare executed actions against the ticket/approved scope.
- Reconcile approvals and timing.
- Review persistent changes left on systems.
- Investigate out-of-scope actions or anomalous sessions/commands.
- Update runbooks, policies, JIT scopes, and discovered gaps.
- Record acceptance/remediation decisions, owners, and review closure date.

### Step 7 — Close: Close with Evidence

Transition to closure only once mandatory criteria are verified and post-review finishes, or an **approved backlog/exception with owner and SLA** exists. Never label "fully revoked" if any target stays `UNKNOWN`.

## 6. Interaction Diagram Across Incident, PAM, IdP, and Targets

```mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant IAM as IAM / Revocation Orchestrator
    participant PAM as PAM / Vault
    participant IDP as IdP / Directory
    participant T as Target / API
    participant VER as Verification / Audit
    IC->>IAM: Emergency task completed / revoke required
    IAM->>IAM: Inventory all active grants, sessions and keys
    IAM->>PAM: Stop JIT and terminate managed sessions
    PAM-->>IAM: Session and grant status
    IAM->>IDP: Remove temporary role / group if applicable
    IDP-->>IAM: Assignment update result
    IAM->>T: Revoke target entitlements and block access
    T-->>IAM: Applied or ambiguous outcome
    IAM->>PAM: Rotate exposed secrets / invalidate keys
    PAM-->>IAM: Rotation status
    IAM->>VER: Verify target, sessions, tokens and credential reuse
    VER->>T: Readback / safe authorization check
    T-->>VER: Observed state
    VER-->>IAM: VERIFIED / PARTIAL / UNKNOWN
    IAM-->>IC: Revocation report and outstanding risk
    IC->>VER: Authorize post-use review / remediation follow-up
```

This diagram illustrates roles only. In some systems, PAM calls targets directly; some APIs lack instant token revocation; and some emergency accounts must **operate outside the IdP** to survive IdP outages. The crucial rule is **never assuming a single revocation path is always available**.

## 7. Closing PAM/JIT Sessions: Separate Sessions from Roles

**PAM/JIT** typically grants short-lived privileges. Yet several distinct concepts must be managed separately:

| Subject | Possible State | Risk If Handled Only Partially |
| --- | --- | --- |
| JIT eligibility | Eligible to request activation | User can reactivate if approval/rules stay unchanged |
| JIT activation | Role currently active | Privileges outlast an ended session |
| PAM managed session | SSH/RDP/DB session via broker | Other non-brokered sessions stay open |
| Target-side session | Session on host/DB/cloud | May outlive PAM window closure |
| Credential checkout | Vault disclosed secret | Old secret can still sign in |
| Direct target role | Application/OS/DB role | Bypasses PAM via direct path |
| JIT approval record | Time-bound decision | Stale callback may reactivate unless guarded |

Typical scenario:

```text
Grant: prod-operator / incident INC-482
JIT activation: EXPIRED
PAM session: ENDED
Cloud token: VALID UNTIL 11:00
Direct application role: PRESENT
Expected result: NOT FULLY REVOKED
```

Never rely on `JIT_EXPIRED` to mark privileges ended if **tokens or direct roles** still authorize the same action.

### 7.1. Never Auto-Extend Grants While Incidents Drag On

If the incident continues past `validUntil`, use a **dedicated extension workflow** (rationale, approval, scope, duration) or pre-designed emergency controls. Never let schedulers keep roles alive indefinitely just because a ticket remains open.

### 7.2. Revoke Before TTL

When tasks finish early, revoke privileges early whenever safe. TTL is a **maximum ceiling**, not a mandatory minimum hold time.

## 8. Revoking Tokens, Sessions, and Credentials: Why "Expire" Is Not Enough

Self-contained tokens, session cookies, refresh tokens, API keys, certificates, and passwords behave differently.

### 8.1. OAuth/OIDC: Tokens and SSO Sessions

- **ID tokens** convey authentication to Relying Parties; they are not API access tokens.
- **Access tokens** authorize APIs while valid with matching issuer/audience/scope; if APIs check only signature and `exp`, removing roles will not reject issued tokens immediately.
- **Refresh tokens** mint new access tokens; revoke/disable via IdP or authorization server mechanisms.
- **SSO sessions** may log out while local app sessions stay alive.
- **Back-channel logout/revocation** works only when apps/APIs actually implement and honor the supported specification.

Therefore, after Emergency Access:
1. Remove/reduce entitlements derived from the grant.
2. Revoke refresh tokens/sessions where supported.
3. Address unexpired access tokens and **API-side blocking**: introspection, server-side state, deny policies, session versioning, or risk-aligned TTLs.
4. Never claim access tokens lost validity instantly if the platform lacks direct revocation.

### 8.2. SSH Keys and Certificates

If an emergency flow issued keys/certificates:

- Revoke/remove from authorized lists or revoke via SSH/CA mechanisms.
- Check all targets/hosts trusting that key/certificate.
- Do not leave stale credentials accepted on overlooked hosts.
- Inspect sessions established prior to key revocation.
- Keep secrets and private keys out of audits.

### 8.3. Cloud Temporary Credentials

Short-lived credentials may not revoke identically across clouds. For urgent blocking, inspect **provider-supported invalidation methods**, such as updating policies/permissions or session constraints on relevant resources and accounts.

**Never assume "short-lived" credentials stop immediately when removing a role from a UI.** Understand policy/caching propagation and when APIs actually reject tokens.

### 8.4. Database Sessions

Removing a DB role may not terminate active sessions identically across engines. Check:
- Current DB roles/grants.
- Existing connection pools or previously opened sessions.
- Session termination capabilities.
- Impact on open transactions.
- Post-revocation privilege tests on sensitive objects.

### 8.5. Kubernetes

Access can stem from RBAC/`RoleBinding`/`ClusterRoleBinding`, service-account tokens, workload credentials, or cloud IAM linked to clusters. Removing one binding is incomplete if another token/key stays accepted. Verify **effective API permissions**, namespaces/resources, and paths outside emergency kubeconfigs.

## 9. Post-Break-Glass Secret Rotation: Never Merely "Return the Password"

An emergency password may be vault-managed yet **was disclosed** to a user or script during the incident. Closing the checkout leaves copies in clipboards, terminal history, logs, or human memory.

Thus, **rotation** is vital whenever an access pattern exposes secrets:

1. Identify all **exposed credentials**, including local passwords, API keys, and certificates/keys if private keys were issued.
2. Identify legitimate consumers/automation using each credential.
3. Generate or update the new credential in a trusted secrets manager.
4. Roll over consumers safely and verify continued operation.
5. Invalidate the old credential and verify it fails authentication.
6. Log **rotation references and verification**, never secret values.

### 9.1. Not Every JIT Privilege Needs Password Rotation

If using **federated identities or ephemeral credentials without shared secret disclosure**, ending grants/sessions is the primary action; do not rotate unrelated credentials merely because an emergency ticket closed.

Conversely, when a local break-glass account uses a long-lived password that was disclosed, **skipping rotation** leaves severe risk even if PAM marks the activation ended.

### 9.2. Preserving the Next Rescue Path

Systems may need **at least one usable emergency mechanism** for the next IdP/PAM outage. Never permanently lock/delete the sole rescue account without a verified replacement.

Usually the right path is **returning the account to its designed baseline, rotating credentials, and re-securing in vault/escrow**—not blindly deleting every emergency identity.

## 10. Emergency Access When IdP or PAM Is Down

This is the hardest revocation scenario: **the very channel used to grant rights or manage sessions may still be broken**.

For instance, an organization keeps a local emergency account to recover the IdP. Once the IdP recovers, handle the local account **via target-native mechanisms** rather than assuming SCIM/SSO will revoke it automatically.

### 10.1. Pre-Incident Design Rules

- Maintain **independently protected emergency access paths** aligned to architecture.
- Maintain clear owners and exact target lists for every emergency identity.
- Prepare **approved manual revocation/rotation procedures** if automation remains down.
- Provide evidence-recording and dual-control options outside failing systems when needed.
- Never rely entirely on the IdP to revoke an account built specifically to rescue that IdP.
- Periodically test both recovery and access closure in permitted environments.

### 10.2. When Automated Channels Have Not Recovered

Steps include:
1. Block or restrict the account on the target per runbook.
2. Rotate exposed credentials via local/target mechanisms.
3. Inspect sessions/permissions using operational target tools.
4. Record **manual evidence**, actor, timestamp, approver, and rationale.
5. Raise finding `AUTOMATED_VERIFICATION_PENDING` while waiting for IdP/PAM recovery to reconcile.
6. Once normal systems recover, sync and **read back** authoritative state.

**Manual fallback never means skipping audits.** Use out-of-band evidence procedures and ingest into audit systems post-recovery to preserve accountability.

### 10.3. Reducing Risk of Locking Out Rescue Capability

Before rotating/locking an emergency credential, confirm:
- No ongoing incident still requires that privilege.
- An alternate safe admin path exists if a step fails.
- The new credential is tested under approved, protected workflows.
- Closing privileges does not strip the organization's ability to handle the next outage.

**Safe revocation restores baseline safeguards without destroying designed response capabilities.**

## 11. Separating Privilege Revocation from Production Change Rollback

During Emergency Access, operators may have:
- Restarted or failed over services.
- Edited firewalls/routing.
- Shifted traffic.
- Modified database configurations.
- Created temporary accounts.
- Unlocked data or adjusted policies.

**Ending emergency privileges does not mean auto-rolling back all these changes.** Some edits must be **kept** to keep services stable; others are temporary workarounds requiring rollback.

| Subject | Proper Process | Example |
| --- | --- | --- |
| User privileges | Revoke/verify | Remove An's `prod-operator` |
| Disclosed secrets | Rotate/verify | Reset break-glass password |
| App/infra changes | Change review/rollback if needed | Narrow temporary firewall rule |
| Accounts created mid-incident | Owner review, govern, or properly delete | Temporary diagnostic account |
| Business data edits | Integrity reconciliation and audit | Repaired transactions |
| Temporarily relaxed monitoring | Restore/verify baseline | Re-enable alerts or log pipelines |
| Backups or restores | Verify results and access controls | Snapshots placed in protected zones |

**Never roll back mechanically**, as doing so can break freshly recovered services. Equally, never leave wide-open firewalls, temp accounts, or disabled security controls lacking owners and deadlines.

### 11.1. Post-Use Change Inventory

After an incident, list **every persistent change** from the emergency session: target, actor, time, rationale, state, owner, and decision **`KEEP_CHANGE` / `ROLLBACK` / `MODIFY` / `INVESTIGATE`**. This inventory is distinct from **revoked emergency privileges** yet linked via incident/correlation ID.

## 12. SoD and Dual Control During Revocation

Privilege revocation is itself sensitive: it can disrupt rescue rights, sever active services, or conceal out-of-policy acts.

For high-risk systems:
- The **privilege user** may request closure, yet should not be the sole party certifying their own rights vanished.
- **PAM/IAM automation** executes revocation per policy.
- **Target owners** verify target readbacks/states when needed.
- **Security/Incident Commander** reviews exceptions, exposed credentials, and audit anomalies.
- **Independent reviewers** conduct risk-based post-use reviews.

Example SoD separation:
- An uses an emergency account to repair IAM config.
- Binh, holding independent authority, verifies An no longer holds emergency rights and reviews changes.
- If Binh needs further edits, that requires a separate justified request, never borrowing An's old session.

**Never turn dual control into theater** using two accounts controlled by one person, or one service principal creating and self-approving all actions.

## 13. Emergency Privileges for Joiners

A new employee (**Joiner**) may join an incident response team without keeping full active emergency privileges.

Sound workflow:
1. HR/IAM verifies identity and effective date.
2. Grant baseline roles/eligibility aligned to duties upon approval.
3. Enforce MFA/PAM and activation readiness conditions.
4. Activate time-bound grants only during valid incidents.
5. Upon completion, **revoke activations and related credentials**.
6. Retain role eligibility if policy-appropriate, never active standing privileges.
7. Periodically review rescue accounts and owners.

**Eligible is not Active.** Listing a Joiner on a rescue roster does not justify keeping live admin sessions between incidents.

## 14. Revoking Emergency Privileges on Mover

**Mover** occurs when a user changes teams, projects, shifts, or roles. Emergency rights granted for **prior duties** must not follow them to a new role.

Example: An transfers from Platform Operations to Audit:

| Component | Before Mover | Expected After Mover |
| --- | --- | --- |
| PAM eligible `prod-operator` | Yes for on-call duties | Remove if no longer on-call |
| Active emergency grant | May remain from old incident | End/revoke per policy |
| Known backup SSH key | Yes | Revoke/rotate or handle per risk |
| Direct cloud role | Possibly present | Remove once basis ends |
| Open admin session | Possibly alive | Terminate/re-evaluate |
| Audit permission | None | Grant read-only per new role |

### 14.1. Order of Operations for SoD Conflicts

If an old role allows **production deploys** and a new role allows **approving changes**, holding both during Mover violates SoD. Execute **revoke old role → verify → grant new role** per policy, rather than adding new rights and waiting to clean up later.

### 14.2. Late-Arriving Events

If a stale "emergency activation approved" callback arrives post-Mover, the worker **must not re-activate** obsolete rights. Check event version, current HR/role status, and scope/expiry before altering privileges.

## 15. Revoking Emergency Privileges on Leaver

**Leaver** terminates the user's entitlement relationship; emergency privileges must be explicitly covered in offboarding.

A Leaver checklist requires:
- Blocking IdP/directory logins and associated accounts.
- Removing eligible/active PAM roles and emergency grants.
- Terminating privileged sessions, remote access, or credential checkouts.
- Revoking/rotating passwords, keys/certificates/secrets the person used.
- Removing direct grants across cloud, DB, Kubernetes, SaaS, and local systems.
- Handling tokens/refresh grants/sessions per actual capabilities.
- Handing over runbooks, vault ownership, and operated apps.
- Reconciling readback/effective access within risk SLAs.

**Disabling an IdP account is insufficient for break-glass accounts designed to operate outside the IdP.** This critical access path demands dedicated offboarding controls.

### 15.1. Leaver Occurs While an Incident Remains Open

Suppose An's contract ends at 17:00 while an incident continues. Never let An's rights stay open indefinitely just because "the incident isn't closed." **Hand over to another qualified responder**, revoke An's sessions/credentials, and issue fresh privileges to the successor via valid emergency workflows.

### 15.2. Rehires and Multiple Engagements

Never auto-restore prior emergency grants, secrets, or sessions upon rehire. If someone holds multiple active engagements, retain only entitlements backed by independent **valid sources and approvals**; never let another engagement sustain emergency access from an ended contract.

## 16. Workloads and Service Accounts Granted Emergency Privileges

Rescue jobs also receive elevated privileges: backup restore workers, deployment pipelines, incident diagnostics, or key-rotation automation.

| Workload | Potential Emergency Rights | Post-Use Revocation |
| --- | --- | --- |
| `restore-job` | Read sensitive backups, write restore target | Remove temp roles, keys, sessions; verify job finished |
| `incident-diagnostics` | Collect production logs/metrics | Narrow API scope, revoke temp credentials |
| `deploy-emergency` | Deploy approved artifacts | Block workflow outside change window and remove deploy rights |
| `db-repair-worker` | Execute DB repair tasks | Revoke DB roles, sessions, and temp secrets |
| `rotation-job` | Rotate secrets along a path | Remove read/edit access to unneeded secrets |
| `network-recovery` | Update specific network rules | Remove temporary network admin after checks |

### 16.1. Never Use Unbounded Shared Machine Accounts

Every workload needs:
- Stable service principal/workload ID.
- Owner/team and run ID.
- Action/resource scope.
- Dev/staging/prod environment bounds.
- Credential lifecycle and expiry.
- Approval/change/incident correlation.
- Audit showing who initiated and who approved.
- Decommissioning/rollback plan.

**A powerful app-only token does not prove the upstream user request was authorized.** Backends must verify the human initiator's rights when users trigger workflows, preventing *confused deputy* flaws.

### 16.2. Task Ends Yet Workload Remains Operational

Separate **ending emergency privileges** from **stopping critical workloads**. You can strip emergency roles/credentials post-task while keeping an essential service principal alive. However, if a workload was created **strictly for the incident**, decommission it under control to avoid orphaned service accounts.

## 17. Grant Provenance: Revoke by Basis Instead of Wiping All Rights

A permission can originate from multiple sources:

```text
An / iam-user-1042
  ├─ baselineRole: platform-observer ------> logs.read
  ├─ emergencyGrant: INC-482 -------------> service.restart
  └─ approvedTask: maintenance-221 -------> logs.read
```

When `INC-482` closes, remove the **emergency `service.restart` basis** without wiping needed observer rights for regular work. Conversely, if an emergency action persists via another **direct grant**, removing one group will not stop it.

### 17.1. Recomputing Desired Entitlements

1. Locate **all grants and sources** for the identity/target.
2. Mark the emergency grant expired/inactive.
3. Recompute **desired entitlements** from remaining valid bases.
4. Diff against **observed entitlements** at targets.
5. Revoke ungrounded rights; resolve SoD conflicts.
6. Test **effective access** for high-risk actions.
7. Reconcile once connectors and caches stabilize.

**Never run a generic `RemoveGroup` when a group serves multiple valid purposes** without checking provenance and side effects.

## 18. Desired, Observed, and Effective Access Post-Emergency

Three state layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Desired** | Post-task, what privileges **should** the user hold? | Only `platform-observer` |
| **Observed** | What privileges do target systems **record**? | `emergency-admins` group removed; DB role remains |
| **Effective** | What can the subject **actually execute**? | Stale token still calls production modification API |

Checking only the IdP misses:
- Direct SaaS roles.
- Local break-glass accounts.
- Issued cloud keys.
- Kubernetes service-account tokens.
- Open database sessions.
- Cached JWTs or session cookies.
- Access via secondary APIs not checking current rights.

**Removing rights in one system never suffices to prove emergency access is blocked everywhere.**

### 18.1. Do Not Mark FAILED When State Is Merely UNKNOWN

If a connector times out on revoke, the target might have succeeded without replying. **Read back before retrying** to avoid duplicate or erroneous operations. If unverifiable, mark `UNKNOWN`/`PENDING_VERIFICATION` with an owner rather than guessing success or failure.

## 19. Pseudocode Workflow for Controlled Revocation

**Design-oriented** algorithm example:

```text
onEmergencyAccessClose(grantId, reason):
    grant = loadEmergencyGrant(grantId)
    require(actorAuthorizedToClose(grant, reason))

    current = loadTrustedIdentityAndLifecycle(grant.principalId)
    targets = inventoryGrantTargetsAndCredentials(grant)

    markGrantNoLongerEligibleForActivation(grant)
    blockNewEmergencyActionsAtPEP(grant)

    for each target in targets:
        operation = planTargetSpecificRevocation(
            target, grant, current,
            desiredAccess = computeCurrentDesiredAccess()
        )
        dispatchWithIdempotencyKey(operation)
        recordOperationIdAndStatus(operation)

    if grant.exposedSecrets:
        scheduleCredentialRotationWithDependencyCheck(grant)

    markWorkflow(REVOKING)
    scheduleVerification(grantId)

verifyEmergencyRevoke(grantId):
    operations = loadAllTargetOperations(grantId)
    for each op in operations:
        observed = readBackTrustedTargetState(op.target)
        if observed.incompleteOrStale:
            markTarget(op.target, UNKNOWN)
            scheduleSafeRetryOrManualCheck(op)
            continue

        if op.secretWasRotated:
            verifyOldCredentialDisabledWithoutExposingSecret(op)

        if op.isHighRisk:
            verifySensitiveActionDeniedWhenSafe(op.target, op.principalId)

        markTargetFromEvidence(op.target, observed)

    if allMandatoryTargetsVerifiedRevoked()
       and exposedSecretsRotatedOrJustifiedNotNeeded()
       and allRequiredSessionsClosedOrBlocked():
        markWorkflow(VERIFIED_REVOKED)
        openPostUseReview()
    else:
        markWorkflow(PARTIAL_OR_VERIFYING)
        assignOwnerAndEscalateByRisk()
```

**This is not production code.** Real implementations need transactions/outboxes where appropriate, deduplication, versioning against stale callbacks, actor authorization, retry/backoff, secret protection, and handling targets lacking instant revocation.

### 19.1. Idempotency and Concurrency

Revocation can trigger concurrently from:
- Incident commander closing the ticket.
- TTL scheduler.
- Security revoking over suspected abuse.
- HR emitting Leaver.

Triggers must **coalesce cleanly** instead of spawning four competing workflows. Use `grantId + target + operation + generation/version` to key tasks; update states with version/CAS checks; never allow stale "activate approved" callbacks to reopen revoked grants.

### 19.2. Never Re-Grant Because an Old Grant Still Holds Approval

If IAM replays a historically valid approval event after a grant closed, verify **active incident, time window, JML, and current policy**. Historical approval is never permission to resurrect closed privileges.

## 20. When Revocation Fails or Targets Are Unreachable

Some emergencies stem precisely from unstable targets. Revocation needs clear plans for **partial failures**.

| Failure | Risk | Recommended Handling |
| --- | --- | --- |
| PAM offline | Cannot close managed sessions | Use target-side controls per runbook; verify afterward |
| IdP offline | Cannot remove groups/refresh tokens | Block at target/PEP if available; manual evidence; retry |
| Cloud API rate limit | Revocation delayed | Back off per API guidance; avoid spamming |
| Target lacks readback | Cannot prove state programmatically | Owner-backed manual verification with evidence |
| Timeout after sending revoke | Unsure whether removed | Readback/idempotency prior to retry |
| Vault rotation failed | Old secret stays usable | Containment, escalation, prioritize rotation |
| Token unrevocable immediately | Access survives until expiry absent deny | Supplemental API/resource controls; record risk |
| Long-running data task in session | Hard kill risks corruption | Safe termination guidance and block new actions |
| Baseline config unclear | "Rollback" may break service | Preserve stability; owner confirms before editing |
| Late-arriving events | Privileges may re-grant | Versioning/revalidation; reject stale callbacks |

### 20.1. Fail-Closed and the Break-Glass Paradox

When blocking an emergency grant, never let policy-engine errors default to **Permit**. Yet locking out the sole rescue capability while infrastructure is broken can also cause severe harm. Maintain a **protected, time-bound, audited emergency admin path** rather than turning off all controls.

### 20.2. Manual Remediation

If manual target actions are needed, record:
- Who executed and who approved.
- Target and specific entitlement/credential.
- Timestamp and rationale.
- Applied changes per target semantics.
- Independent verification evidence where policy requires.
- Steps awaiting automated reconciliation post-recovery.

**Manual does not mean unverifiable.** If API readback is unavailable, gather approved UI/procedural evidence while disclosing evidentiary limits explicitly.

## 21. Post-Use Review: Evaluating Emergency Privilege Usage

Revocation is necessary; **post-use review** answers whether emergency privileges were used legitimately and closed safely.

A post-use review should inspect:
1. **Activation basis:** incident/change ID, requester, and approver.
2. **Executor:** identity ID, target account, human initiator/workload.
3. **Scope:** roles, resources, duration, and privileges exercised.
4. **Actions:** commands/APIs/transactions executed.
5. **Outcomes:** committed changes, successes/failures, or indeterminate actions.
6. **SoD:** did the executor self-approve or alter audits/policies?
7. **Telemetry:** were session recordings, command audits, and API logs complete?
8. **Persistent changes:** firewall rules, temporary accounts, disabled logging, service configs.
9. **Revocation:** were sessions, roles, keys, and secrets blocked/rotated?
10. **Lessons learned:** was scope too broad, did PEPs lack coverage, what runbook edits are needed?

### 21.1. Recording Alone Does Not Prove Compliance

Session recordings aid investigations yet **do not prove all actions were bounded**. An API call outside a bastion or a script running under a service principal may stay absent from transcripts. Reconcile target and business logs too.

### 21.2. Minimize Data in Audits

Never log **passwords, access/refresh tokens, API keys, private keys, session cookies, MFA seeds**, or unnecessary personal data. Use event IDs, resource references, and reason codes; enforce access controls, encryption, and retention.

## 22. Per-Grant and Per-Target Data Model Example

Illustrative **YAML schema**, not a PAM/SCIM standard:

```yaml
emergencyGrantId: bg-2026-0482
incidentId: INC-482
principal:
  identityId: iam-user-1042
  actorType: human
  relationshipStatus: ACTIVE
privilege:
  role: prod-operator
  scope:
    environment: production
    service: order-api
activation:
  approvedBy: platform-oncall-lead
  activatedAt: "2026-12-01T02:00:00Z"
  validUntil: "2026-12-01T03:00:00Z"
closure:
  requestedAt: "2026-12-01T02:32:00Z"
  reason: TASK_COMPLETED
  status: VERIFYING
targets:
  - targetId: pam-broker
    operation: END_ACTIVATION_AND_SESSION
    state: VERIFIED_REVOKED
    verifiedAt: "2026-12-01T02:33:00Z"
  - targetId: cloud-control-plane
    operation: REVOKE_TEMPORARY_PRIVILEGE
    state: VERIFIED_REVOKED
    verifiedAt: "2026-12-01T02:35:00Z"
  - targetId: emergency-local-host
    operation: ROTATE_EXPOSED_PASSWORD
    state: PENDING_VERIFICATION
    owner: platform-security
  - targetId: incident-network-exception
    operation: REMOVE_TEMPORARY_ACCESS
    state: VERIFIED_REVOKED
    verifiedAt: "2026-12-01T02:36:00Z"
postUseReview:
  status: PENDING
  owner: security-review
```

In this example, the workflow **cannot transition to `CLOSED_WITH_EVIDENCE`** because local password rotation stays unverified and post-use review is pending. It can report "PAM and cloud privilege revoked" within verified scope, **never "all emergency access safely closed."**

### 22.1. Audit Event

```json
{
  "eventId": "em-revoke-0098",
  "emergencyGrantId": "bg-2026-0482",
  "targetId": "cloud-control-plane",
  "eventType": "TARGET_REVOKE_VERIFIED",
  "actorType": "SYSTEM",
  "actorId": "iam-revocation-worker",
  "policyVersion": "emergency-access-v11",
  "reasonCode": "INCIDENT_TASK_COMPLETED",
  "verifiedAt": "2026-12-01T02:35:00Z",
  "evidenceRef": "audit-ref-2241",
  "correlationId": "incident-flow-INC-482"
}
```

Never add secrets or sensitive data into events just for debugging convenience.

## 23. Measuring Success: Go Beyond Counting Closed Sessions

Useful metrics:

| KPI | Meaning |
| --- | --- |
| **Time to revoke request** | Time from task completion/expiry until revocation starts |
| **Time to verified revoke** | Time from required revocation until privilege loss is verified |
| **Expired emergency grants still active** | Grants past deadline yet still effective |
| **Unverified credentials** | Secrets/keys issued without confirmed rotation/revocation |
| **Sessions remaining after incident closure** | Open privileged sessions |
| **Target coverage** | Share of targets supporting readback/effective checks |
| **Partial/UNKNOWN revocations** | Volume of unresolved risk |
| **Stale regrants after closure** | Callbacks/workers re-granting closed privileges |
| **Manual break-glass usage** | Reliance on non-SSO fallback paths |
| **Post-use review completion** | Reviews finished within SLA |
| **Out-of-scope privileged actions** | Operations exceeding emergency scope |
| **Credential rotation lag** | Window where exposed old secrets risked reuse |
| **JML residual emergency access** | Emergency rights lingering post-Mover/Leaver |
| **Temporary policy/network exceptions remaining** | Unclosed temporary security edits |
| **Reopen/recurrence rate** | Reported-closed grants/rights reappearing |
| **Verified restore of recovery capability** | Rescue path confirmed re-secured |

**Zero overdue tickets does not prove zero residual access.** Measure coverage and effective access evidence, particularly for APIs and local accounts outside IAM.

## 24. Integrated Scenario 1: Production Incident Resolved While Token Remains Valid

An received JIT `prod-operator` from 10:00 to 11:00 to recover OrderAPI. Work finished at 10:20.

| Time | Event | Assessment |
| --- | --- | --- |
| 10:00 | PAM grants JIT and opens session | Emergency privilege active |
| 10:20 | Incident commander confirms task complete | Revoke immediately |
| 10:21 | PAM closes session and removes activation | Verifies PAM only |
| 10:22 | IAM removes temporary role in IdP | Desired state updated |
| 10:23 | Cloud readback confirms role grant absent | Observed target privileges reduced |
| 10:24 | Test shows old token still calls privileged API | **Residual effective access** |
| 10:25 | Admin team applies appropriate deny/revocation control | Containment |
| 10:27 | Safe test confirms privileged API returns Deny | `VERIFIED_REVOKED` at API |
| 10:30 | Audit and post-review scheduled | Post-use review needed |

**Lesson:** Removing a role does not guarantee old JWTs/tokens stop working instantly. Systems need clear enforcement mechanisms and revocation SLAs.

## 25. Integrated Scenario 2: Break-Glass During IdP Outage

The IdP fails; operations uses a **local emergency account** stored in vault/escrow to recover. Later the IdP recovers.

### 25.1. Common Mistakes

- "IdP is back online" → assuming the local emergency account is automatically unusable.
- "Password checked back into vault" → skipping rotation because checkout closed.
- "Deleted the local account" → destroying the recovery path for the next IdP outage.
- "No PAM session existed" → ignoring direct SSH/RDP sessions opened during rescue.

### 25.2. Better Workflow

1. Identify everyone permitted to use the emergency credential and the timeframe.
2. Inspect direct target sessions and block non-task usage.
3. Rotate exposed local passwords/credentials.
4. Update vault/escrow securely and verify rescue path per approved runbook.
5. Confirm old credentials fail authentication.
6. Reconcile rights across hosts/DBs/SaaS and temporary exceptions.
7. Ingest manual evidence into IAM/audits once systems recover.
8. Post-use review commands and production changes made.

**Key rule:** the rescue account may persist per design, yet **old secrets and used sessions must not remain live access paths**.

## 26. Integrated Scenario 3: Emergency Privileges During Mover/Leaver

Binh is an on-call engineer with an eligible JIT role. During an incident, Binh receives `cloud-production-maintainer`, then transfers to Audit before the incident closes.

| Component | Risk | Handling |
| --- | --- | --- |
| Old team's eligible role | Mover could still self-activate | Revoke eligibility upon losing basis |
| Active JIT grant | Rights remain until TTL | Contain and revoke at handover |
| Cloud session/token | Continues calling APIs | Block via target mechanisms; verify |
| Temporary SSH key/cert | Still works on hosts | Revoke or rotate and read back |
| Ongoing task | May need another responder | Hand over task, never hand over credentials |
| SoD with Audit role | Holding admin and auditor concurrently | Enforce revoke-before-grant per policy |

If Binh becomes a **Leaver**, authoritative offboarding must block emergency rights **without waiting for the incident owner to remember closing the session**. If work continues, grant fresh privileges to a qualified replacement with proper approval.

## 27. Integrated Scenario 4: Emergency Workload Retains High-Privilege Service Principal

A restore job received application role `storage-admin` to restore a database. Restore completes, yet the pipeline retains the secret and admin role.

### What to Inspect

- Does the workload still need to run?
- Is the grant scoped strictly to the needed storage/bucket/database?
- Which tokens/secrets were issued; did secrets leak into logs?
- Can any job still invoke old credentials?
- Does the service principal have an owner and decommissioning plan?
- Were any resources given widened access during the restore?

### Expected Outcome

If the job continues serving normal backups, **retain the principal with narrow baseline rights**. Revoke the emergency admin role, rotate at-risk credentials, verify APIs reject out-of-baseline actions, and log post-review. If created strictly for the incident, decommission cleanly once dependencies end.

## 28. Post-Use Revocation Test Matrix

| Case | Mandatory Outcome |
| --- | --- |
| Incident closes before TTL | Revocation begins immediately without waiting out TTL |
| TTL expires while ticket stays open | Privileges end per policy; extensions require approval |
| PAM session closes while role remains active | Never report fully revoked |
| Role removed yet access token still works | Detect residual effective access |
| Refresh token still mints new tokens | Revoke/block per mechanism |
| Local break-glass password checked out | Rotate and verify old credential fails |
| Rescue account is sole recovery path | Do not blindly delete; restore safe baseline |
| IdP offline during revoke | Target-side/manual fallback with owner and evidence |
| SCIM/API returns 202 | Do not treat as verified before readback |
| Timeout after sending revoke | Check target before idempotent retry |
| Direct SaaS role granted outside IAM | Detect and revoke per grant provenance |
| IdP group removed while DB session stays open | Case remains incomplete |
| Stale SSH key lingers on one host | Report `PARTIAL`; fix overlooked host |
| Temporary cloud token unexpired | Evaluate deny/revocation controls and live API state |
| Credential rotated yet consumer un-updated | Operational safety not yet confirmed |
| Grant has both emergency and baseline sources | Remove emergency basis while preserving valid baseline rights |
| Stale callback tries to re-grant emergency role | Blocked via version/JML revalidation |
| Mover occurs while grant is active | Revoke per new role; resolve SoD |
| Leaver occurs mid-incident | Revoke departed person's rights; hand over to successor |
| Workload app-only token holds broad rights | Verify scope and credentials post-incident |
| Session recording contains secret | Protect/redact per policy; keep away from arbitrary reviewers |
| Temporary network exception still open | Change follow-up, owner, and expiry |
| Revoke succeeded yet target readback failed | `UNKNOWN`/`PENDING_VERIFICATION`; never fake `PASS` |
| Post-use review spots out-of-scope action | Open investigation/corrective action; retain audit |
| Ownerless emergency privilege grant | Escalate and remediate per risk policy |
| Target lacks auto-revoke support | Manual remediation with evidence and SLA |
| Negative auth test risks state mutation | Use safe non-destructive test or alternate verification |
| Long-running session actively writing data | Block new actions, stop gracefully, and verify |

**Test beyond workflow statuses.** Safely test sign-ins and sensitive APIs, inspect target sessions/tokens, test degraded IdP/PAM response, and verify ongoing readiness of the rescue mechanism.

## 29. Execution Checklist After Every Emergency Access Event

1. Recorded **`incident`/task ID, `principalId`, target, scope, and `grantId`**?
2. Identified **when privileges must end**, not solely scheduled expiry?
3. Inventoried all issued **roles, direct grants, groups, sessions, keys, tokens, certificates, and secrets**?
4. **Blocked new activations and privileged actions** outside task scope?
5. IAM/PAM removed JIT roles/activations at authoritative grant sources?
6. Sessions across bastions, hosts, databases, clouds, and apps handled?
7. For self-contained tokens, understood **TTLs and actual blocking methods**?
8. Disclosed secrets/passwords/keys **rotated/invalidated and verified**?
9. If IdP/PAM down, executed **target manual fallback** with audit?
10. Preserved a **safe rescue path** rather than deleting recovery accounts?
11. Temporary config changes, network rules, and temp accounts reviewed separately?
12. Recomputed desired entitlements across **all grant sources** to prevent accidental wipe or omission?
13. Revalidated Mover/Leaver/SoD prior to any retry or extension?
14. Workload service principals have clear owners, API scopes, and credential lifecycles?
15. Every mandatory target **read back** with timestamps and evidence?
16. Verified **effective access** on high-risk actions where needed?
17. `PARTIAL`/`FAILED`/`UNKNOWN` states assigned owners, SLAs, and containment?
18. Audits hold **policy version, actor, timestamps, target outcome, correlation** without secrets?
19. Post-use review compared actual actions against approved scope?
20. Marked "fully revoked" only after all mandatory verification criteria passed?

## 30. Self-Check Questions

**Question 1.** Ticket is closed and PAM logged `SESSION_ENDED`. Can we conclude emergency privileges are fully revoked?

**Answer:** No. Verify target roles/entitlements, tokens, keys, local accounts, and non-PAM sessions/access paths across actual scope.

**Question 2.** Break-glass password was checked back into the vault. Why still evaluate rotation?

**Answer:** Because the person to whom it was disclosed **may still remember or hold copies of the old value**. Check-in does not invalidate the secret; rotate/disable and verify per policy.

**Question 3.** A break-glass account rescues the IdP. After use, should that account always be deleted?

**Answer:** No. Depending on design, the account may need to remain as an independent recovery path. Restore baseline safeguards, rotate secrets, and verify rather than losing your rescue path.

**Question 4.** JIT role removed at 10:00 yet JWT stays valid until 11:00. Why check the API?

**Answer:** The API may verify only signature and `exp`, continuing to accept stale claims. Apply deny/revocation mechanisms or risk-aligned TTLs and **verify privileged actions are denied**.

**Question 5.** Emergency incident ends yet a temporary firewall rule stays open. Is this solely a user-provisioning issue?

**Answer:** No. It is also a **security configuration change requiring post-review**. Review/narrow/revert via change processes separately from user grant revocation.

**Question 6.** SCIM connector returns success, yet a local session still allows admin actions. What should the workflow record?

**Answer:** **`PARTIAL` or `PENDING_VERIFICATION`**, never fully revoked; terminate the session and re-verify at the target.

**Question 7.** An employee moves from Platform to Audit mid-incident. Can they keep emergency privileges until the ticket closes?

**Answer:** Not by default. Revalidate eligibility/SoD, hand over if needed, revoke old rights, and grant fresh privileges to an eligible successor under approval.

**Question 8.** Restore workload completes, yet the principal remains needed for routine backups. Should the principal be deleted?

**Answer:** Not necessarily. Remove **emergency privileges**, keep sufficient baseline rights if justified, review credentials, and verify; decommission only when truly obsolete.

**Question 9.** A connector times out sending revoke. Are privileges guaranteed still active?

**Answer:** No. Timeout may happen after the target processed the removal. Perform readback/idempotency checks prior to retry, logging `UNKNOWN` if evidence is incomplete.

**Question 10.** A grant originates from both a baseline role and an incident. When the incident ends, should all permissions of that name be removed?

**Answer:** No. Recompute desired entitlements across **all valid bases**; revoke the incident-created elevation without breaking needed baseline work access.

**Question 11.** Why is "revoke applied" insufficient to close post-use review?

**Answer:** Because **actual impact, exposed credentials, temporary config edits, audits, and out-of-scope actions** still need verification. Applied differs from Verified, and post-use review is an independent governance step.

**Question 12.** A system cannot revoke an access token immediately. Can we always report "revoked" when the IdP role is removed?

**Answer:** No. Disclose platform limits, apply compensating controls/risk-aligned TTLs, and measure the unverified revocation gap.

## Conclusion

**Post-use revocation is the decisive control ensuring Emergency Access never turns into residual standing privilege.** A reliable workflow begins when tasks finish or grants lose justification by **blocking new activations and actions**, revoking roles/entitlements, handling sessions, tokens, and keys, **rotating disclosed credentials**, inspecting temporary config changes, and **verifying effective privileges at every target**. Critically, logging out, closing a PAM session, removing an IdP group, or receiving a connector success **never proves all access paths are blocked**. Maintain clear evidence separating *requested, applied, and verified*, assign owners/SLAs to `PARTIAL`/`UNKNOWN` states, conduct post-use reviews, and protect the rescue path for the next incident. Tight integration across **Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM/JIT, workload identities, SoD, and audits** lets organizations close emergency privileges on time, within scope, and with minimal residual access risk.
