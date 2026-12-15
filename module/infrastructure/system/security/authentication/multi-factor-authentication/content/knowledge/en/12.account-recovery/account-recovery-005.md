# Emergency Access Accounts and Usage Controls

The central identity management system goes down. Employees cannot sign in, and administrators cannot access the configuration portal to fix the error because that portal itself requires MFA through the failing system. The organization may need an **emergency access path** to restore operational capability. However, if this path relies solely on a password known to multiple people, with no alerts or revocation procedure, it becomes a high-value backdoor for attackers.

An **emergency access account** (often called a *break-glass account*) is an identity or access mechanism prepared in advance for situations where normal administrative workflows cannot be used. The goal is not to “bypass all security,” but to **maintain a bounded, protected, monitored, and verifiable recovery path** even when a critical authentication component is unavailable.

This lesson belongs to the **Access Recovery** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — understanding the nature of multi-factor authentication and related factors. The scope is **general security**, independent of programming languages, platforms, or identity providers.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish emergency accounts from daily administrative accounts, temporary privilege elevation, and personal account recovery.
2. Identify **common failure points** that render an emergency plan useless when the IdP, MFA, network, or secrets vault suffers an outage.
3. Select privileges, authentication methods, and secret custody approaches based on the risk model.
4. Design the lifecycle **activation → usage → monitoring → access closure → post-incident review**.
5. Prevent abuse using separation of duties, independent alerts, audit trails, and post-use session/credential handling.
6. Plan drills and realistic testing without introducing extra backdoors or unintended impact.

## 2. Emergency Access Differs from Routine Account Recovery

| Mechanism | Objective | Scenario | Control characteristics |
| --- | --- | --- | --- |
| **Personal account recovery** | Return access to the right person who lost authenticators | Lost phone, forgotten password, lost passkey | Verify account owner, enroll new factor, revoke old factor |
| **Backup MFA method** | Sign in with another already-registered authenticator | Primary key broken, phone battery dead | Should satisfy assurance requirements; does not necessarily create an exception |
| **On-demand elevation** (*JIT/PAM*) | Use privileged access for a limited time | Planned administrative work | Approval, MFA, expiration, monitoring under normal systems |
| **Emergency access account** | Restore systems when normal admin paths are unavailable | IdP/MFA outage, IAM misconfiguration locking out admins | Sufficiently independent of failure point, secret custody, strictly scoped usage, alerts, and post-review |

Someone who loses a phone while keeping a backup FIDO2 key should normally **use the backup key**, not activate a break-glass account. Conversely, when the entire IAM system cannot issue access or JIT approvals, evaluate whether the emergency mechanism can operate **without depending on the very failing system**.

**Break-glass does not mean “disable MFA.”** Emergency paths can be designed using independent authenticators with strong protection. If a system is forced to use a weaker method during an outage, record the risk decision and apply compensating controls; never treat that method as automatically equivalent to phishing-resistant MFA.

## 3. Map Dependency Boundaries Before Creating Accounts

An emergency account is useless if using it requires signing into a password vault sitting behind the failing IdP, receiving an OTP on a phone with no signal, or awaiting approval from an app only reachable over the disrupted network.

```mermaid
flowchart TD
    I["Incident: primary IdP/MFA unavailable"] --> N["Normal administrative path blocked"]
    N --> R["Need to restore essential admin access"]
    R --> A{"Does emergency path depend on same IdP/MFA?"}
    A -->|Yes| F["Risk of being unusable when needed"]
    A -->|No, tested| B["Emergency auth via appropriate independent mechanism"]
    B --> C["Access only recovery endpoints and needed privileges"]
    C --> D["Monitor via independent channel"]
    D --> E["Restore service, revoke sessions/credentials, and post-review"]
```

### Common Failure Point Checklist

| Component | Verification question |
| --- | --- |
| **IdP or identity federation** | Does the emergency account depend on the failing federated login? |
| **MFA** | If OTP/push services or phones become unavailable, is there an independent authentication method? |
| **Password/secrets vault** | Can authorized staff retrieve credentials if SSO, Internet, or the vault fails? |
| **PAM/JIT** | Does the privilege request mechanism require the exact system currently down? |
| **Admin devices** | Are compliant devices and connection methods available when ops teams work remotely? |
| **Network and DNS** | Is there a properly designed recovery access path when normal routes fail? |
| **Approval channels** | Might approvers or the ticketing system be unreachable during an outage? |
| **Logging/alerting** | Can usage still be recorded even if the primary IdP/SIEM is down? |
| **Human resources** | If only one person holds a key and is absent, does the plan still work? |

**Independence here means independence from the failure point being remediated**, not discarding all protections. A cloud-local account can help resolve one system's federation failure, yet will not help if the cloud provider's control plane itself goes down. Define which scenarios each emergency path actually covers.

## 4. Clearly Define Permitted Activation Scenarios

Not every login error qualifies for opening emergency access. Organizations should define eligible scenarios, for example:

- Full or partial centralized authentication outage preventing admins from recovering via normal privileges.
- IAM/permission misconfiguration wiping out all valid administrative paths.
- MFA service or privileged approval mechanism outage lacking a backup of sufficient assurance.
- Emergency situations requiring essential recovery actions after normal paths have been evaluated as unusable within operational deadlines.

Never use it merely to **save time**, avoid retrieving a personal passkey, skip requesting JIT, or evade logging systems.

### Recovery-Mission-Driven Decisions

Before use, responsible personnel should identify:

1. **What is the incident?** Incident ID, symptoms, and blast radius?
2. **What functionality needs restoration?** Re-enabling IdP, fixing federation bindings, restoring admin groups, or recovering a secrets vault?
3. **Which normal paths are unavailable?** Is any other sufficiently strong fallback available?
4. **Who is authorized to act?** Is there an authorized list of trained staff and a mechanism to verify authority?
5. **How should expected scope and duration** be bounded? When must usage stop?
6. **What steps comprise the plan to return to a secure state?**

The goal is opening **the exact path needed to rescue the system**, not opening full administrative privileges for arbitrary work.

## 5. Threat Model for Emergency Accounts

Emergency accounts are attractive targets because they can exist long-term, are rarely used, and hold system-recovery privileges. Common attack paths involve:

| Risk | How it occurs conceptually | Primary controls |
| --- | --- | --- |
| **Credential exposure** | Password/seed left in docs or chat, known by many | Tight secret custody, RBAC, access audits, rotate after exposure |
| **Insider abuse** | Authorized person uses account outside valid incidents | Separation of duties, reason required, instant alerts, post-review |
| **Forgotten unused account** | Permissions drift unchecked, credentials expire or become inaccessible | Clear owner, inventory, and periodic drills |
| **Non-independent MFA** | Authenticator depends on the same failing IdP/MFA | Examine failure domains and test under outage scenarios |
| **Single-person dependency** | The sole key holder is unavailable | Controlled backups, avoiding untracked shared secrets |
| **Overly broad privileges** | Can alter any data, create accounts, and disable audits | Least privilege sufficient to rescue, action controls, change investigation |
| **Surviving post-incident sessions** | Cookies/refresh tokens remain alive after locking the key away | Revoke sessions and review newly created tokens/permissions |
| **Monitoring bypass** | Logging only runs inside the failing system | Independent alert channels, capture evidence securely as feasible |
| **Emergency path becomes routine** | Staff use break-glass instead of PAM/JIT | Monitor frequency, audit incidents, apply governance/remediation |

**The biggest threat is not always password guessing.** An account might have a strong key while the key-retrieval process is overly lax, privileges are too broad, or nobody notices an anomalous activation.

## 6. Identity Design and Privilege Scoping

### 6.1. Separate from Everyday Work Accounts

Do not use a personal admin account as the sole emergency path if that account depends wholly on the system being recovered. Also never use a break-glass account to check email, browse the web, or do routine work.

A design may include:

- **Dedicated emergency account/identity** in the exact system needing rescue.
- **Documented permissions** to execute specific recovery actions.
- **Separate records for owner, credential custodian, and monitor** where possible.
- **Multiple independent options** in case a key is lost or someone is absent, avoiding single points of failure.
- **Closure and session-inspection workflows** after every use.

Some organizations prepare **two independent emergency access options** for redundancy. This is a practice model to assess per environment, **not a mandatory count for every system**. Redundancy boosts availability yet increases credentials and entry paths requiring protection.

### 6.2. Least Privilege Yet Sufficient for Recovery

The **least privilege** principle in emergencies does not mean stripping permissions until IAM cannot be repaired. It means **retaining only permissions truly required for defined recovery scenarios**.

For example:

| Task | Potentially needed permissions | Permissions to avoid unless required for recovery |
| --- | --- | --- |
| Repair IdP/federation config | Required identity configuration admin | Reading business data contents across all apps |
| Restore admin groups | Managing a specific set of roles/groups | Minting uncontrolled bulk API keys |
| Recover key management service | Defined service recovery permissions | Mass-exporting secrets outside incident scope |
| Re-open an admin path | Actions to restore normal mechanisms | Leaving expanded emergency privileges permanently |

If a system offers only a **very broad admin role** for recovery tasks, identify that as residual risk and strengthen credential protection, monitoring, and usage boundaries. **Never pretend a full-privilege account is “low-privilege” just because it rarely signs in.**

### 6.3. Avoid Uncontrolled Shared Identities

In support systems, prefer **individual emergency identities for responsible personnel** to preserve accountability. If platform limits force using a shared account, establish external tracking recording **who was authorized to retrieve credentials, who acted, timestamps, sessions, and tickets** outside that account.

Never store shared passwords in wikis or chats for all staff to log in freely. Shared credentials do not produce attribution automatically; audit logs showing only an account ID cannot identify who used it.

## 7. Selecting Emergency Authentication Methods and Independence

**MFA should still be prioritized when it can operate independently of the failed system.** The key is assessing actual dependency paths:

| Option | Strengths | Risks / conditions |
| --- | --- | --- |
| **FIDO2 security key bound to emergency account** | Phishing-resistant cryptographic auth, can require touch/PIN | Must be supported on emergency login path; must safeguard keys and cover loss/damage |
| **Passkey bound to recovery device** | Can leverage hardware key protection and local user verification | Platform/device dependent; device might not be on hand when needed |
| **Registered offline TOTP** | Needs no network to generate codes | Still relies on seed and verifier, phishable; not equivalent to FIDO2 |
| **Long, random, strictly safeguarded password** | May support some local paths when MFA is down | **Single-factor only**; needs compensating controls and transparent risk decision |
| **Controlled offline-stored recovery material** | Can reduce dependence on online vaults | Needs protection against leaks, loss, unauthorized opening, and usage drills |

Never use an SMS code or push approval from the **exact disrupted MFA system** as the sole prerequisite to rescue that system. Similarly, if retrieving a key from a password manager enforces SSO through the failing IdP, the emergency path remains blocked.

A FIDO2 key with proper user verification offers strong assurance, yet **actual capabilities of the authenticator and verifier** must be verified. Merely “having a hardware key” does not automatically prove a system meets every MFA/standard requirement.

### If Exceptions from Normal MFA Are Unavoidable

For some legacy systems, the recovery path only allows password/local login. When so:

1. Record this as a **risk-accepted exception**, not claiming equivalent MFA assurance.
2. Protect credentials via strong custody and access controls.
3. Restrict entry points, networks/devices, and actions as platform capability permits.
4. Apply real-time monitoring, reason/approval requirements, or independent post-review.
5. Minimize usage duration and clean up all generated sessions/permissions.
6. Plan improvements or replacements for weak recovery paths when feasible.

**Bypassing MFA is not automatically permissible:** regulated systems may forbid this exception type. In such cases, adopt recovery solutions meeting mandatory rules rather than assuming a compensating control suffices for compliance.

## 8. Safeguarding Emergency Credentials

Emergency account secrets must be both **hard to leak** and **retrievable when normal infrastructure is down**. This balances security and availability.

### Principles

- Maintain an **authorized personnel list** allowed to retrieve or use credentials, reviewed upon staff changes.
- Grant access only for valid reasons; log retrieval and handover history.
- Place secrets in appropriate **protected vaults or media**: secrets managers with independent emergency paths, sealed devices/keys, or controlled offline storage.
- Never store passwords, OTP seeds, recovery codes, or private keys in emails, tickets, shared spreadsheets, or source code.
- Split required information/media where appropriate so one person cannot silently activate access unnoticed.
- Maintain **backup credentials** if one medium fails/is lost or a custodian is absent.
- Periodically verify retrieval rights, media condition, and **real usability**, rather than merely seeing “it's documented.”

### Two-Person Control

**Two-person control** can require two authorized individuals to participate in unsealing, approving, or receiving secrets. This lowers unilateral abuse risk, yet if a process demands two people and both are unreachable during an outage, recovery will fail.

Therefore define:

- When **pre-approval** is mandatory; when emergency activation with **immediate post-review** is allowed because waiting creates severe operational risk.
- Approval/communication channels **independent of failing infrastructure**.
- How to record the executor's identity even when ticketing/SSO services are down.
- Notification deadlines and alert recipients.

No single rule of “every outage requires two signatures prior to login” fits every environment. The aim is curbing abuse **without disabling the system rescue path**.

## 9. Usage Workflow: From Activation to Privilege Closure

```mermaid
flowchart TD
    A["Detect incident blocking normal admin access"] --> B["Classify severity and permitted scenario"]
    B --> C{"Valid normal/backup path available?"}
    C -->|Yes| N["Use normal workflow, do not activate break-glass"]
    C -->|No| D["Activate emergency procedure, verify executor"]
    D --> E["Approve/record per capability and policy"]
    E --> F["Controlled credential retrieval"]
    F --> G["Sign in via authorized emergency path"]
    G --> H["Monitor and execute recovery tasks only"]
    H --> I["Verify normal services restored"]
    I --> J["End session, revoke/rotate credentials and temp rights"]
    J --> K["Review logs, changes, sessions/tokens, report, and drill improvements"]
```

### 12-Step Runbook

**Step 1 — Declare incident and scope.** Create an incident ID when the incident management system is available; otherwise use an approved alternative recording mechanism. Clearly state impact, incident commander, and recovery objective.

**Step 2 — Confirm activation criteria.** Prove normal admin paths are unavailable or insufficient for recovery, avoiding break-glass usage out of convenience.

**Step 3 — Verify the executor.** Verify the person against the authorized roster via an independent mechanism; never rely solely on a call or email claiming to be an admin.

**Step 4 — Execute required approval/recording.** Apply pre-defined approvals, two-person control, or post-review procedures for the incident severity; record justification if using a fallback path.

**Step 5 — Retrieve credential.** Fetch from protected vault/media per handover rules. Never copy secrets into broadly visible tickets.

**Step 6 — Verify destination.** Sign in only to pre-defined administrative endpoints via compliant connections and devices. Avoid links sent by strangers amidst chaos.

**Step 7 — Start monitored session.** Record timestamp, account, operator, target system, and incident ID; emit alerts via independent channels where feasible.

**Step 8 — Execute recovery tasks only.** Prioritize fixing config/restoring normal privileges. Never leverage emergency rights for unrelated business changes.

**Step 9 — Verify service health.** Confirm at least one normal administrative path and required MFA methods work again. Never declare “recovered” merely because the break-glass account logged in.

**Step 10 — Terminate emergency access.** Sign out, revoke associated sessions and refresh tokens where applicable; delete temporary rights/credentials and reconcile out-of-scope config changes.

**Step 11 — Re-secure credentials.** Assess exposure during usage; rotate passwords or secret material when policy dictates, ensuring backups and docs stay updated. **Never disable the sole emergency path before verifying the replacement works.**

**Step 12 — Post-incident review and closure.** Reconcile actual activity against approved objectives, check new privileges, lingering sessions, audits, and alerts; document improvements for next time.

**Focus:** privileges used in an incident must have **an owner, a scope, and an end**. If a system cannot revoke immediately, specify bounds and compensating monitoring/mitigation until closure.

## 10. Independent Monitoring and Traceability

An emergency account is normally **almost never used**. Thus every usage or credential modification warrants attention as a security event.

### When Should Alerts Trigger?

- Unusual successful or failed login attempts to an emergency account.
- Credential changes, resets, or MFA factor additions/removals.
- Changes to privileges, scope, custodians, or account settings.
- Administrative sessions initiated outside recorded windows/scenarios.
- Creation of extra admin accounts, API keys, persistent access mechanisms, or log config changes.
- Account activity after the incident has been declared closed.

### Conditions for Trustworthy Monitoring

| Requirement | Meaning |
| --- | --- |
| **Independent alert reception channel** | If primary IdP or SIEM fails, usage is still recorded/detected where feasible |
| **Not wholly dependent on monitored account** | Break-glass users must not easily erase all traces of themselves |
| **Tamper-resistant logging** | Restrict log edits/deletions, enforce storage and integrity checks per architecture |
| **Executor attribution** | Linkage among incident, authorized person, and session; especially on shared accounts |
| **Privacy and secret hygiene** | Never log passwords, recovery codes, OTP seeds, session cookies, or raw tokens |
| **Mandatory post-review** | Every usage reconciled against the incident and executed changes |

Do not let monitoring controls create a **hard circular dependency**: if the alerting system is offline, it should not blindly block all system-rescue capability unless policy and risk strictly demand it. Maintain fallback event recording when primary channels fail.

## 11. Handling Lingering Sessions and Privileges After Use

Closing an app or locking away a security key **does not automatically terminate all granted privileges**. Systems may retain:

- Cookies/session IDs from the emergency admin session.
- Unexpired refresh tokens and access tokens.
- Newly minted API keys or credentials created during recovery.
- Temporary administrative accounts or groups.
- MFA exceptions, firewall/network access rules, or out-of-band access policies.
- Other SSO/application sessions if the emergency path traversed multiple systems.

### Termination Controls

| Object | Post-condition to verify |
| --- | --- |
| Active sessions | Cannot keep accessing via terminated session IDs |
| Refresh tokens | Cannot exchange for new access tokens post-revocation per policy |
| Self-contained access tokens | Understand remaining lifetime and early-blocking options; don't rely solely on logout |
| Emergency credentials | Re-secured, rotated if needed, and a **tested path remains for the next incident** |
| Temporary permission groups | Incident-only elevated rights removed |
| API keys and auxiliary accounts | No persistent access paths remain outside recovery goals |
| Security configuration | Logs, MFA, alerts, and network rules restored per policy |

In federated login systems, **IdP sessions and RP applications may be independent**. Revoking in one place does not automatically prove sessions ended everywhere. Inspect exact product and architectural behavior.

## 12. Sample Emergency Policy (Product-Agnostic)

```yaml
# Illustrative policy model; NOT an IdP default configuration
emergency_access_policy:
  purpose:
    - restore_identity_service
    - restore_authorized_administration
  eligibility:
    normal_administration_unavailable: true
    incident_record_or_approved_offline_record: required
    authorized_personnel_only: true
  design:
    independent_from_failed_authentication_dependency: true
    no_everyday_use: true
    recovery_rights_only_when_feasible: true
    redundant_access_path: risk_assessed
  credential_custody:
    secured_storage_with_offline_contingency: true
    authorized_custodians: reviewed
    access_recorded: true
  activation:
    reason_required: true
    approval_or_emergency_override: predefined
    independent_notification: required_when_available
  session:
    monitor_all_emergency_use: true
    prohibit_unrelated_changes: true
    review_temporary_privileges: true
  closure:
    verify_normal_access_restored: true
    revoke_affected_sessions_and_tokens: true
    review_created_credentials_and_accounts: true
    rotate_exposed_material_and_reseal: true
    post_incident_review: required
  readiness:
    periodic_controlled_drill: true
    dependency_and_owner_review: true
```

Strings like `required`, `reviewed`, and `risk_assessed` are **placeholders where the organization must specify concrete decisions**. This YAML merely structures policy checks; it is **not directly executable** and does not self-certify compliance with any standard.

### Sample Usage Record

```text
Incident ID:      INC-EXAMPLE
Reason:           IdP configuration error; normal admin login unavailable
Recovery target:  Restore authorized admin access
Emergency path:   Documented independent administrator identity
Authorized user:  Named trained operator
Approval/record:  Reference to authorized emergency procedure
Start/end:        Server-verified or reliable recorded timestamps
Actions:          Essential changes only, with review references
Closeout:         Session revoke + credential custody + audit review
```

Do not include raw passwords, OTPs, recovery codes, private keys, session tokens, or secret-bearing screenshots in records. When credential retrieval needs evidence, record **the retrieval event and responsible person**, without copying the credential itself.

## 13. Three Applied Scenarios

### Scenario A — IdP Outage While Control Plane Remains Operational

**Context:** all admins use federated login through the IdP. A federation configuration error locks out users, including the admins who fix configs.

**Prepared plan:** an emergency identity independent of the broken federation, holding permissions to fix the recovery config, with safeguarded credentials and control-plane alerts.

**Handling:** activate per incident, access official admin endpoint, restore federation, test routine login, terminate session, review logs and credentials. If the primary IdP is down while the cloud control plane stays up, this emergency path helps; if the control plane itself fails, another plan is needed.

**Lesson:** emergency-path availability depends on **the right failure domain**, not just the name “emergency admin.”

### Scenario B — Sole On-Call Admin's MFA Device Lost

**Context:** the on-duty operator loses their personal phone, yet other admins and JIT mechanisms remain healthy.

**Proper handling:** use another authorized admin, a backup MFA method, or personal recovery workflows. Never open break-glass just to avoid processing a lost-device account issue.

**Lesson:** break-glass is a **last resort for system recovery**, not an everyday help shortcut.

### Scenario C — Emergency Credential Retrieved Outside Any Incident

**Context:** the system detects an unsealing/opening of the emergency credential vault without an active incident or valid request.

**Handling:** classify as a security event, verify who accessed and why, inspect resulting logins/sessions, revoke or rotate credentials if exposure is possible, check privilege changes, and audit custody processes.

**Lesson:** do not wait for a successful login before monitoring. **Credential retrieval or modification itself** is a vital signal.

## 14. Drills and Readiness Verification

An account named `emergency-admin` on a list is not yet a recovery plan. Prove that **authorized people can use it on time, and unauthorized people cannot easily abuse it**.

### Control Testing

| Scenario | Expected result |
| --- | --- |
| Primary IdP unusable during drill | Recovery path can still authenticate if required by design scope |
| Primary MFA push/OTP unavailable | Not stuck on the exact failing factor system |
| Online secrets vault unreachable | Approved backup retrieval path exists, not fetched from wiki/chat |
| Primary custodian absent | Authorized backup custodian can follow the workflow |
| Unauthorized person tries requesting access | Denied, logged, and alerted appropriately |
| Successful login via emergency path | Audit trail and alerts emitted over designed channels |
| Account used without valid incident | Alert triggered and investigation process initiated |
| Scoped solely to recovery config edits | Unneeded functions blocked where platform RBAC supports it |
| After session termination | Old sessions/refresh tokens cannot keep granting out-of-policy access |
| Credential must rotate post-use | Old secret rejected, new secret safeguarded and **verified** |
| Temporary keys/rights created during outage | Reviewed and revoked once unneeded |
| Emergency authenticator or backup device fails | Replacement plan exists to prevent losing the recovery path |

### Frequency and How to Drill

No single fixed schedule fits every environment. Choose cadence based on risk, rate of system change, and compliance obligations; add checks after:

- Changing IdPs/MFA, federation domains, or admin provisioning models.
- Migrating secrets vaults or changing custodians.
- Updating devices, security keys, network rules, or session protection policies.
- Real incidents showing process friction or failing controls.

**Drills require authorized scope:** test authentication, credential retrieval, and alert capture under controlled conditions, avoiding destructive production changes merely to prove a break-glass path exists. Simulated recovery edits should favor test environments or carefully approved production scripts.

### Test the Human Factor Too

Beyond tech, ask:

- Do on-call staff know **when NOT to** use break-glass?
- Can instructions be found when wikis/SSO are down?
- Who holds incident command, who executes, who post-reviews?
- Are backups designated when primary staff are absent?
- Do alert channels actually reach the people who need to know?
- Post-incident, is someone accountable for finishing rotation and privilege revocation?

Testing only “can log in” without checking monitoring, closure, and staffing leaves the plan unverified.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing emergency account behind same failing IdP/MFA | Recovery path unavailable when needed | Analyze dependencies/failure domains and test outages |
| Using break-glass for daily tasks | Creates an off-process backdoor | Prioritize individual admin accounts, JIT/PAM, routine MFA |
| Shared password in broadly readable doc | Secret leak, zero attribution | Secure custody, log retrievals, restrict authorized personnel |
| No backup for key holder | One absence halts recovery | Controlled backups, drilled |
| Waiting for approvals through the broken system | Stuck in circular dependency | Independent approval/recording steps or defined override |
| Permanently disabling MFA “just in case” | Lowers standing protection | Build protected independent path; transparent exceptions if forced |
| No alerts on emergency access | Abuse can persist unnoticed | Out-of-band alerts, audits, mandatory post-reviews |
| Resetting password without handling sessions | Old cookies/tokens stay usable | Revoke sessions, refresh tokens, and related rights |
| Simply putting the key back post-incident | Unaware of rogue accounts/API keys created during use | Audit changes, temp rights, logs, and post-incident actions |
| Rotating credentials before testing new option | Self-locks the emergency path | Prepare, test, and store replacements via safe workflow |
| Never drilling for fear of production impact | Account may fail in a real outage | Scoped, controlled testing with clear evidence |
| Storing OTPs/seeds/tokens in investigation tickets | Incident records become secret leaks | Log IDs/events/states, never secrets |

## 16. Scenario Exercises

**Question 1 — Circular Dependency.** The emergency password vault only accepts SSO logins via the failing IdP. Is the emergency account truly ready?

**Hint:** Not in that scenario. An approved, tested independent credential retrieval path is needed.

**Question 2 — User Lost Phone.** An admin loses their personal phone yet keeps a backup FIDO2 key; the IdP is healthy. Should break-glass be used?

**Hint:** No. Use the backup method or routine recovery flow instead of unnecessarily invoking emergency privileges.

**Question 3 — Single Key Holder.** The emergency authenticator sits in the safe of an individual currently abroad and unreachable. What is the main risk?

**Hint:** Human and custody single point of failure. Need protected, drilled backup arrangements without widely sharing secrets.

**Question 4 — Omitting MFA on Emergency Account.** A legacy system only allows password login. Can it be treated as equivalent to an MFA account because the password is long?

**Hint:** No. That remains single-factor authentication; assess the exception and compensating controls while respecting mandatory requirements.

**Question 5 — Lingering Sessions.** An admin uses break-glass to repair the IdP and closes their laptop without signing out. Is access closed?

**Hint:** Not yet. Clean up sessions, refresh/access tokens, temporary permissions, and audits per runbook.

**Question 6 — Over-Privileged Account.** Break-glass can read all customer data even though the task is solely fixing federation. Does this meet least privilege?

**Hint:** Contains excessive privileges. Restrict per platform capability; where impossible, document residual risk and enhance protections/monitoring.

**Question 7 — No Ticket Because Ticketing Is Also Down.** Can the emergency account still be used?

**Hint:** Follow pre-prepared procedures: offline logs and post-review if policy allows, never skipping recording entirely.

**Question 8 — Alerting Through the Failing IdP.** The organization alerts on every break-glass event, yet alerting stops when the IdP fails. What is missing?

**Hint:** Monitoring or recording/alerting paths independent of the failure point.

**Question 9 — Unauthorized Credential Retrieval.** Audit logs show the emergency vault opened on a day with no incident, though no login occurred yet. What should be done?

**Hint:** Investigate and assess potential secret exposure; handle access rights, alert, rotate credentials, and inspect sessions as needed.

**Question 10 — Botched Rotation.** After a drill, operations rotates the password without updating the offline backup copy. During a real outage, the credential fails. Lesson?

**Hint:** Rotation must accompany custody updates and usability verification of the new secret, not just updating the system password.

**Question 11 — Emergency Account Creates API Key.** During recovery, an operator creates an API key and forgets to delete it. Residual risk?

**Hint:** Persistent access surviving outside the break-glass session. Audit tokens, accounts, permissions, and changes made during the incident.

**Question 12 — Untested Backup Plan.** An organization maintains two emergency accounts, both relying on the same MFA vendor method. Are these two independent paths?

**Hint:** Not necessarily. Account count differs from failure-domain independence; test scenarios where that MFA service fails.

## 17. Emergency Account Assessment Checklist

| Category | Passing criteria |
| --- | --- |
| **Purpose** | Specific activation criteria exist; never used for daily administration |
| **Failure domain** | Access path does not depend on the exact component requiring recovery |
| **Privilege scope** | Capable of essential recovery tasks while curbing excess rights where possible |
| **Identity** | Clear owner, authorized user roster, and accountability mechanisms |
| **MFA** | Appropriate protection independent of incident; single-factor exceptions separately evaluated if unavoidable |
| **Custody** | Secrets/keys protected, backup retrieval paths and handover records exist |
| **Approval** | Pre/post-event rules exist, unblocked by failing systems |
| **Monitoring** | Alerts on credential usage/retrieval and sufficiently independent audits |
| **Incident** | Records of executor, purpose, timestamps, scope, and changes |
| **Sessions/tokens** | Mechanisms for logout, revocation, and post-review of live sessions |
| **Credentials** | Rotation/revocation workflows without inadvertently deleting the sole emergency path |
| **Derived rights** | Newly created API keys, admin groups, accounts, and configs reviewed post-incident |
| **Redundancy** | Does not hinge on one person, one device, or a common failure channel |
| **Drills** | Outage-scenario testing covering both activation and privilege closure |
| **Compliance** | Exceptions evaluated against applicable rules/standards, never implicitly waiving MFA |

## 18. Key Takeaways

1. **Break-glass is a recovery path when normal admin fails**, not a convenient shortcut or universal user recovery path.
2. **Independence from failure points** is a prerequisite: IdP, MFA, vault, network, approvals, and monitoring can all create circular dependencies.
3. **Use the strongest protection still usable during outages.** Neither treat dropping MFA as default design nor build MFA reliant on the exact broken system.
4. **Least privilege yet sufficient to rescue**, preventing emergency rights from becoming everyday operational privileges.
5. **Credential custody and staff backups are part of security**, not merely ops trivia.
6. **Every usage requires recording, alerting, and post-review**, via sufficiently independent channels with zero secrets in logs.
7. **Closing access goes beyond logout:** clean up sessions, tokens, credentials, temp accounts/rights, and altered configs.
8. **Controlled drills prove readiness;** an emergency account existing on paper does not prove systems can be recovered.

### References

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticators, assurance levels, recovery, and session management.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): principles of access control, account management, auditing, and incident response; apply controls per organizational profile.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): protecting authentication and sensitive actions.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA methods, fallbacks, recovery, and factor-bypass risks.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, expiration, logout, and revocation.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa): role and benefits of MFA, especially phishing-resistant auth where available.

Choices regarding **account counts, permissions, MFA methods, approvals, expirations, and drill cadence** must be tailored to real recovery scenarios, risks, and compliance needs. No single break-glass template fits every infrastructure.
