# Policy Exceptions with Owner, Expiration, and Compensating Controls

A Multi-Factor Authentication (**MFA**) policy establishes a baseline level of protection for accounts and resources. However, organizations may encounter devices that do not support the chosen method, legacy apps not yet integrated with the identity provider, users who lost authenticators, or outages disrupting sign-in. In those moments, the right choice is not **disabling MFA indefinitely** or "granting an exception via email," but managing **policy exceptions** as auditable risk decisions.

A sound exception must answer four questions: **Who is accountable? Where is deviation from policy allowed? Until when? How is risk reduced and monitored in the meantime?** Missing any of those answers lets an exception turn into a weak access path that outlives the original reason.

This lesson belongs to the **Method Selection and Policy** chapter of the **multi-factor authentication security** topic. The knowledge applies generally to personal accounts, employees, contractors, administrative systems, and online services; it is independent of any programming language, operating system, or MFA vendor.

> **Principle:** An exception is a **bounded acceptance of residual risk**, not proof that a weak method has become strong MFA. Compensating controls can reduce risk, yet do not automatically turn a single-factor flow into one meeting multi-factor requirements or a standard assurance level.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **baseline policy**, **valid alternative methods**, **exceptions**, **indefinite waivers**, and **emergency response workflows**.
- Identify when an exception should be granted, when it must be denied, and when **another MFA method still compliant with policy** can be used.
- Design an exception record with a **risk owner, approver, scope, duration, exit criteria, and compensating controls**.
- Choose mitigations tailored to the root cause: restricting privileges, network, device, session, data, monitoring, and manual controls.
- Evaluate real-world cases: lost authenticators, legacy apps, users needing accessibility support, unready partners, IdP outages, and emergency accounts.
- Handle **expiration, renewal, early revocation**, compensating control failures, and audit requirements.
- Understand why **SMS/voice restricted per NIST** requires risk assessment and migration plans rather than being described as phishing-resistant.
- Create an **exception request template** and checklist detailed enough for others to review, test, and close records.

## 2. Baseline Policy Is the Starting Point

Exceptions only make sense once an organization defines its **default protection level**. For instance:

| Access Group | Illustrative Baseline Policy | Purpose |
| --- | --- | --- |
| Regular employee accounts | MFA on services protected via central identity system | Reduce risk from compromised passwords |
| Administrative accounts | **Phishing-resistant** methods such as properly verified FIDO2/WebAuthn | Protect rights to modify critical systems |
| Sensitive operations | Reauthentication / step-up at required assurance level | Curb abuse of stale login sessions |
| Contractors / partners | Equivalent MFA at specified level, least-privilege scope | Reduce risks from external devices and managed domains |
| Account recovery | Strong verification, audited, protecting factor add/remove | Prevent MFA-bypass backdoors |
| Non-human accounts | Machine authentication mechanisms, proper key/secret management | Protect workloads without mechanically applying human MFA flows |

The rows above are **policy examples**, not mandatory defaults for every organization. Each organization must define its resources, assurance levels, legal mandates, permitted methods, and approval authorities before establishing exception mechanisms.

**Common mistake:** writing "Everyone must enable MFA" without specifying which apps, who approves special cases, how lost devices are recovered, and how legacy login paths are checked. Without clear definitions, exceptions are decided arbitrarily.

## 3. Exceptions Differ from Valid Alternative Methods

Not every situation using a different method from the preferred one is a **policy exception**.

| Situation | Proper Classification | Handling |
| --- | --- | --- |
| User unable to use biometrics switches to passkey with PIN, still meeting required assurance | **Valid alternative method** | Support usage, no policy downgrade needed |
| Work machine cannot use synced passkeys, uses qualifying hardware FIDO key | **Equivalent method** | Permit via approved-methods catalog |
| Temporarily using TOTP when policy mandates phishing-resistant MFA | **Policy deviation** | Requires exception assessment, compensating controls, transition deadline |
| App allows password-only login despite mandatory MFA policy | **High-risk or unacceptable exception** | Prioritize blocking direct path / integrating MFA; consider exception only if policy permits |
| Lost key, using approved recovery flow meeting commensurate assurance | **Valid recovery process** | Execute per procedure without self-downgrading standard |
| Lost key, support suggests disabling MFA for months | **Unbounded and dangerous exception** | Deny; provide safe, time-bounded recovery path |
| Machine-to-machine app uses certificates/managed identity | **Separate non-human identity policy** | Do not label every machine not using OTP an "MFA exception" |

**Decision question:** Does the alternative method **genuinely meet the policy's assurance requirement**, or is it merely more convenient? If it meets the requirement, support it as an official option. If it does not, treat it as accepting **residual risk**, never labeling it "compliant."

## 4. Three Non-Negotiable Conditions

An exception may be considered only when all three exist simultaneously:

1. **Legitimate, verifiable justification:** technical limitation, temporary outage, accessibility requirement, or operational constraint; never merely because a user finds MFA inconvenient.
2. **Bounded scope and duration:** tied to a specific account, app, permission group, device, method, or time window.
3. **Approval authority and risk controls:** an authorized person accepts the risk, compensating controls work operationally, and an exit plan exists.

Additionally, verify that no law, contract, or compliance requirement **prohibits lowering assurance**. An internal approver cannot "approve" a non-compliant flow into meeting a mandatory external requirement.

**If residual risk is unacceptable, the right decision is to deny the exception**, regardless of urgent business pressure. In that case, change how the service is delivered: restrict resources, use an alternative system, or delay launch.

## 5. Who Is Accountable for an Exception?

Saying "Security agreed" is not enough. Every exception needs an **assigned risk owner** and clear accountability in the approval workflow.

| Role | Responsibility |
| --- | --- |
| **Requester** | Describes blocker, needed access scope, and why standard methods cannot be used |
| **System / resource owner** | Confirms business need, data classification, and minimum required permissions |
| **Risk owner** | Accountable for business impact; decides risk acceptance within authority |
| **Security team** | Assesses threat model, proposes controls, and states residual risk clearly |
| **Identity / ops team (IAM/IT)** | Implements exact-scope config, sets expiration, and verifies enforcement |
| **Authorized approver** | Approves/denies per risk threshold and policy; may coincide with risk owner if defined by organization |
| **Audit / compliance** | Reviews evidence, cadence, and overdue exceptions independently |

**Do not let the exception beneficiary self-approve entirely** when conflicts of interest exist. For privileged accounts or highly sensitive systems, require separate approval between the system owner and security/risk authority.

The owner must be a **specific contactable role or individual accountable for action**. A generic group mailbox with no named handler is inadequate to ensure timely revocation.

## 6. Minimum Required Contents of an Exception Record

| Field | Content Requirement | Check Question |
| --- | --- | --- |
| **Exception ID** | Unique code linked to ticket/change | Traceable from the policy system? |
| **Baseline policy** | Standard MFA clause being deviated from | Exactly which rule is waived? |
| **Reason** | Evidenced technical/business blocker | Why can't the standard method apply? |
| **Scope** | Identity, group, resource, rights, location/device if applicable | Narrowed to the minimum necessary? |
| **Risk owner** | Name/role and accountable unit | Who bears consequences and makes remediation decisions? |
| **Review & approval** | Reviewer, approver, timestamps | Proper authority and no self-approval? |
| **Impact & threat** | Threat scenario when lowering MFA | Which assets could be compromised? |
| **Residual risk** | Risk remaining after controls | Within acceptable threshold? |
| **Compensating controls** | Specific controls, operator, evidence | Active and tested, or merely planned? |
| **Start / expires at** | Effective and end times, with time zone | Automated expiration/revocation mechanism exists? |
| **Early revocation triggers** | Incident, role change, anomalous behavior | When must it terminate early? |
| **Exit plan** | Fix system, issue device, migrate method | What eliminates the need for the exception? |
| **Monitoring & evidence** | Alerts/logs/review records | Who checks during the active window? |

**Separate request from approval.** The requester may fill out the form, yet the risk-accepting authority must review and record their own decision.

### Sample Record – For Learning Purposes Only

```text
Exception ID: MFA-EX-2030-014
Policy deviation: Mandatory FIDO2 for administrative access
Reason: Unable to provision replacement key yet after old device broke
Scope: 01 identity admin account; internal reporting system only
Access rights: Read-only, no bulk data export, no permission edits
Compensating controls:
  - Managed access environment with device health verification
  - Connects solely via controlled gateway; no direct login path
  - Temporary privileges, login monitoring, and anomalous-action alerts
Risk owner: Reporting System Owner
Security reviewer: Identity Security Team
Approver: Authorized Risk Approver
Valid from: 2030-04-02 08:00 UTC
Expires at: 2030-04-04 08:00 UTC
Exit criterion: Enroll new FIDO2 key, test successfully, revoke temporary policy
Early revoke: Incident detected, device posture mismatch, role change, or loss of control
Evidence: Approval ID, actual config, access test, logs, closure ticket
```

The dates and IDs above **are illustrative placeholders**, not universal duration standards. In real operations, record exact dates/times per organizational policy.

## 7. End-to-End Exception Handling Workflow

```mermaid
flowchart TD
    A["Exception request"] --> B{"Compliant alternative method exists?"}
    B -->|"Yes"| C["Provide compliant method; no downgrade"]
    B -->|"No"| D["Define scope + threat + expiration"]
    D --> E{"Permitted by risk and law?"}
    E -->|"No"| F["Deny / change business approach"]
    E -->|"Yes"| G["Select compensating controls + owner"]
    G --> H{"Authorized approval?"}
    H -->|"No"| F
    H -->|"Yes"| I["Deploy narrow scope + verify"]
    I --> J["Monitor, review, pre-expiry alert"]
    J --> K{"Exit criterion met or expired?"}
    K -->|"Not yet"| J
    K -->|"Yes"| L["Revoke exception, verify, close record"]
```

Practical steps:

1. **Intake:** receive requests via auditable channels, never via untraceable private messages.
2. **Check standard options:** prioritize backup keys, PIN-based passkeys, other **policy-compliant** MFA methods, or formal recovery.
3. **Risk analysis:** identify assets, abuse scenarios, and blast radius.
4. **Design mitigations:** choose controls countering the central threat, not checkbox formalities.
5. **Approval:** risk-accepting authority signs/records decision stating mandatory conditions.
6. **Implementation:** create a dedicated time-bounded group/policy/grant; avoid editing baseline policy for all users.
7. **Verification:** test that only the approved scope receives the exception; everything else still requires MFA.
8. **Monitoring:** capture events, watch for anomalies, and prepare standard replacement methods.
9. **Closure:** expire/revoke early, verify weak path is closed, confirm user works under standard policy.

**Exceptions should not take effect before critical compensating controls are deployed and verified**, except in pre-defined emergency workflows with explicit authority.

## 8. Least Scope Is the Only Reasonable Scope

A sound exception can be narrowed across multiple dimensions:

| Dimension | Scope to Define |
| --- | --- |
| **Identity** | Specific account, not an entire department when one person has an issue |
| **Role** | Read-only or minimal functions, not full admin rights |
| **Resource** | Specific app/business page, not all SSO systems |
| **Device** | Organization-managed devices with verified security posture where possible |
| **Network** | Through a protected access proxy or isolated environment when appropriate |
| **Time** | Only within the needed window, with an end hour |
| **Actions** | Block MFA changes, email changes, user creation, or data export if unneeded |
| **Channels** | Do not open direct login paths or legacy protocols outside controls |

**Restricting by IP or device does not replace MFA.** Signals can change, be spoofed, or be compromised together. They are a risk-reduction layer, not strong identity proof.

Granting an exception for the **entire sign-in policy** because of one legacy app creates a far wider attack surface than actually needed.

## 9. Duration: Expiration Dates Must Have Real Teeth

A **time-boxed exception** has at least three timestamps:

- **Start:** when the exception may take effect after approval and technical verification.
- **Review reminder:** checkpoint before expiry so the owner completes the replacement plan.
- **End:** when temporary policy expires and access returns to baseline, or is blocked if incomplete.

There is no "global standard" duration. Organizations may set tiers by risk: e.g., a **short incident** lasts hours, a **migration wave** has weekly checkpoints, and a **legacy app** has phased milestones. These durations must be set by policy and authority.

### What Happens at Expiration?

1. **Deactivate the exception** via configuration/automation; never merely change a ticket label to "expired."
2. Verify the identity is no longer in bypass groups, temporary policies, or allowlists.
3. If the user still lacks a compliant method, **block risky access** while offering an approved support/recovery channel.
4. Record closure event, implementer, access status, and evidence.
5. Check for active sessions/tokens issued during the exception; revoke or force reauthentication per policy.

**Never allow exceptions to auto-renew indefinitely.** Extending requires a **fresh risk decision** examining actual progress, prior extensions, and exit-plan execution.

## 10. What Compensating Controls Are—and Are Not

A **compensating control** is a supplemental or alternative control intended to **reduce a specific risk** when the standard control cannot yet be applied. In MFA exceptions, they can reduce the likelihood or impact of account takeover, yet **do not necessarily create a second authentication factor**.

A worthwhile control must define:

- **Target threat:** which attack step does it obstruct?
- **Mechanism:** which system/process enforces it, and where?
- **Accountable operator:** who enables, monitors, and handles failures?
- **Test evidence:** did the control actually block the test scenario?
- **Limitations:** what does it fail to protect against?

For instance, "VPN only" is **insufficient** if the VPN also uses only a password or compromised account; the attacker can enter along the same path. "Log monitoring" is a **detective** control; it does not prevent unauthorized login by itself.

## 11. Catalog of Compensating Controls by Defense Layer

| Layer | Controls to Consider | Effect | Limitation |
| --- | --- | --- | --- |
| **Authentication method** | Use another accepted MFA method; stronger auth at gateway | Maintains or raises assurance at entry gate | If fully compliant with policy, exception may not be needed |
| **Identity** | Dedicated short-lived accounts, ban shared accounts, no unneeded privileges | Narrows compromise blast radius | Account can still be compromised |
| **Access rights** | Minimal RBAC, read-only, JIT/JEA, sensitive-action approvals | Reduces impact when abused | Does not itself prove who the user is |
| **Device** | Org-managed devices only, disk encryption, screen lock, posture checks | Reduces risk from unmanaged devices | Valid devices can still harbor malware |
| **Connection path** | Authenticated access proxy, network segmentation, source restrictions | Reduces direct Internet exposure | Multiple login paths can bypass the proxy |
| **Session** | Shorter sessions, reauth for sensitive steps, session revocation | Shrinks session-exploitation window | Does not block all abuse within a live session |
| **Data** | Block exports, throttle bulk downloads, mask sensitive fields | Reduces damage | Does not fix root authentication gap |
| **Detection** | Monitor logins, admin actions, anomaly alerts, on-call response | Shortens detection and response time | Delayed alerts still allow losses |
| **Process** | Dual approval, manual checks, expiry reminders, daily reviews | Curbs mistakes/abuse | Depends on humans; requires execution proof |

**Choose per threat model** rather than forcing every account through the exact same "mitigation combo." A read-only reporting portal account needs different compensating controls than an account authorized to modify IdP configurations.

## 12. Matching Risks to Verifiable Compensating Controls

| Exception / Risk | Better-Suited Compensating Controls | What to Verify |
| --- | --- | --- |
| Temporarily unable to use FIDO key, using TOTP | Restrict permissions, managed device, login monitoring, short expiry, issue new key | TOTP is still enforced, not dropped to password-only |
| Legacy app lacks MFA | SSO/access gateway with MFA, **close direct access**, segment and log | Zero bypass routes around gateway |
| Account temporarily single-factor only | Very tight scope, controlled access, monitoring, exit date; deny if high risk | Cannot reach resources outside scope |
| SMS due to device lacking FIDO support | Provide unrestricted option, guard against unauthorized number changes, alert on SIM-swap signals | Migration plan exists; do not call SMS phishing-resistant |
| Vendor needs brief access | Dedicated identity, JIT rights, access proxy, appropriate session recording, logs | At expiry, permissions and sessions terminate |
| IdP outage | Approved BCP/recovery plan, tightly controlled emergency accounts, alerts | Do not leave org-wide bypass open |
| User cannot use biometrics | Passkey with PIN / equivalent hardware key | Meets policy without downgrading |
| Helpdesk needs to reset MFA | Independent verification workflow, restricted permissions, approval, notifications | Cannot reset solely on public personal info |

**Without real or verifiable compensating controls**, never label a case "risk mitigated." Explicitly document residual risk or deny the exception.

## 13. SMS, Voice, and Restricted Methods

Per **NIST SP 800-63B-4**, using the public switched telephone network (**PSTN**, such as SMS/voice) for out-of-band authentication is a **restricted authenticator**. *Restricted* **does not mean all SMS is banned**, yet organizations accepting it must perform a risk assessment, offer an **unrestricted** method meeting the required AAL, inform users of the risks, and maintain a **migration plan**.

Characteristic risks: SIM swap, number porting, number reassignment, real-time phishing, and telecom infrastructure dependency.

### Lessons for Exception Managers

- If policy mandates **phishing-resistant FIDO2**, temporarily using SMS or TOTP **must not be described as meeting that policy**.
- If a restricted method is permitted within a risk-assessed authentication architecture, govern it per **exact standard requirements** and organizational authority rather than granting automatic exceptions whenever seeing "restricted."
- When assurance levels or regulations prohibit it, **do not approve an exception** merely because the user lacks a compatible device.
- Provide accessible compliant alternatives, such as PIN-enabled security keys or suitable passkeys.

See [NIST SP 800-63B-4 – Restricted Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#restricted-authenticators).

## 14. Case 1: Lost FIDO2 Key or Device Replacement

**Scenario:** an employee with critical access loses their FIDO key and cannot sign in. Policy requires phishing-resistant authentication.

**Preferred order of solutions:**

1. Use a **pre-registered backup key or passkey** meeting requirements.
2. If unavailable, follow an approved **identity recovery / ownership proof workflow** with commensurate protection.
3. Issue a new authenticator; have the user verify, enroll, test login, and **revoke the old key** when loss/compromise is suspected.
4. Only when strictly necessary and allowed by policy, open a **temporary exception** for partial permissions with monitoring and explicit expiration.

**Do not:** send an email saying "turn off MFA for this account until the new device arrives," grant full privileges, or allow self-enrolling a new key using only an old low-assurance session.

### Decision for High-Privilege Accounts

For rights to change identity policies or sensitive data, using a weaker method may pose unacceptable risk. The solution may be **temporarily reassigning work to someone who has compliant MFA**, rather than lowering authentication requirements for the person who lost their key.

## 15. Case 2: Legacy App Lacking MFA Support

**Scenario:** an internal tool only supports username/password and lacks SSO integration. The business team requests a "permanent exception because the app cannot be modified."

### Options in Priority Order

1. **Retire or upgrade the app** to a version supporting modern security integration.
2. Place the app behind an **access gateway / identity-aware proxy** enforcing MFA before opening access, if architecture permits.
3. **Close direct access paths**; if still reachable via an internal URL/port bypassing the gateway, gateway MFA provides incomplete protection.
4. If neither upgrade nor gateway is possible, **narrow users and privileges**, allow access only from controlled environments, heighten monitoring, and plan retirement.
5. Deny access to sensitive resources if residual risk exceeds threshold.

### Specific Record Requirements

- End-of-support date of the app, upgrade/replacement plan, and accountable owner.
- Data types and privileges the app can reach.
- Direct login protocols or endpoints still active.
- Evidence that the gateway genuinely **enforces MFA** with zero bypass.
- Migration milestones, review dates, and exception revocation date.

**A legacy exception does not mean "leave it until a new project comes along."** Measurable, auditable milestones are required.

## 16. Case 3: Emergency Accounts (*Break-Glass*)

**Break-glass** provides emergency access when centralized identity management or standard authentication paths suffer severe failure. It **is not an "MFA-free account for convenience."**

A design should consider:

- **As few emergency accounts as possible**, strictly for recovery purposes.
- Authentication methods available when normal components fail, yet still strongly protected where technically feasible.
- **Credential and device custody** under dual control or separation of duties when appropriate.
- Access through an approved workflow naming both activator and monitoring recipient.
- **Immediate alerts on use**, centralized logs, and post-event review.
- Limited usage duration; revoke sessions, return to standby state, rotate secrets if exposure risked.
- **Periodic drills** to ensure usability during real incidents.

If existential continuity requires maintaining an emergency path differing from standard MFA, treat that path as a **continuously monitored, specially approved risk**, not a general exception template for many employees.

## 17. Case 4: Account Recovery and Helpdesk

**Account recovery** is an attack target because users may no longer hold active factors. Yet helpdesk verification must never turn into an unbounded exception.

### Sound Workflow

- Identify situation: forgotten PIN, lost device, broken key, lost phone number, or suspected takeover.
- Use backup methods and **published verification procedures**, not merely date of birth, department name, or public info.
- Restrict privileges of personnel able to reset MFA, requiring separate approval for sensitive accounts when needed.
- Record ticket, timestamp, handler, and reason; never log OTP codes, seeds, or recovery codes.
- After reset, **enroll new factors**, notify via trusted channels, and review old sessions/tokens.
- If temporary access is unavoidable, create a separate **bounded exception with owner and compensating controls**, rather than disabling MFA on subsequent logins by default.

**Distinction:** policy-compliant recovery can finish **without an exception**. Only when the process must accept protection below baseline are an exception record and formal risk decision required.

## 18. Case 5: Users with Special Accessibility Needs

An MFA requirement should not assume every user **owns a smartphone or can use fingerprints**.

Methods meeting the same policy without lowering assurance:

- FIDO2 security keys with a **PIN**, requiring no fingerprint sensor.
- Passkeys activated via PIN or supported local methods.
- Organization-supplied hardware authenticators.
- Workflows adapted for users with difficulty using small screens or lacking mobile connectivity.

**Prioritize designing equivalent, inclusive methods** rather than forcing users to apply for "weaker exceptions." If no method truly satisfies policy and a time-bounded exception is needed, pick the strongest feasible protection, provide assistance, avoid exposing sensitive user medical info, and plan barrier removal.

**Never treat a personal trait as a default reason to lower security or deny access.** The goal is sustaining both **safety and usability**.

## 19. Case 6: Contractors/Partners and Non-Human Accounts

### Partners with Human Identities

Contractors still need **individual identities, MFA at the agreed assurance level, and least privilege**. If the partner's systems do not yet meet standards:

- Consider issuing managed identities within your organization's domain or routing access via an MFA-enforcing gateway.
- Constrain systems, duration, and actions; use JIT access where feasible.
- Assign an internal sponsor accountable for risk acceptance and timely revocation.
- Never share a single human account to avoid issuing individual factors.

### Service Accounts and Workloads

**Non-interactive** identities cannot follow a "type OTP from phone" flow like humans. They need **dedicated machine authentication policies**: managed identities, cryptographic certificates/keys, workload identities, secret lifecycles, least privilege, and monitoring.

Do not lump "service accounts without human MFA" into an employee MFA exception list and skip protections. Instead, maintain a **dedicated policy with equivalent controls for non-human identities**; deviations from *that* policy are what count as its exceptions.

## 20. Widespread Outages: When Broad Bypasses Are Most Tempting

When an IdP, push service, or device registration system goes down, business recovery pressure can tempt operations to **temporarily disable MFA everywhere**.

That is a massive risk decision because it simultaneously opens the door to **all previously stolen passwords** and previously blocked attacks.

### Response Approach

1. Verify incident scope and check fallback options that still meet assurance levels.
2. Activate the approved **business continuity plan**, avoiding ad-hoc bypasses created in chaos.
3. Prioritize restoring core services via protected emergency accounts/devices.
4. If reduced-assurance access is unavoidable and policy allows, keep it **as narrow as possible**, with clear end times, least privilege, and continuous monitoring.
5. Record decisions by the incident commander and risk owner; link the event to an exception record.
6. Once services normalize, **revoke exceptions, inspect issued sessions, investigate logs, and conduct a post-incident review**.

**Never use "active incident" as an excuse to skip approval and traceability**; merely switch to pre-defined out-of-band emergency approval per runbook with post-hoc oversight.

## 21. Exceptions Must Be Monitored Like Privileged Access

While an exception is active, monitor **behavior and state**:

- Which accounts were just added to bypass groups, and by whom?
- From which devices, networks, and times do logins occur during the exception?
- Are there bursts of failed logins or unusual IP/device shifts?
- Is the user attempting to **add authenticators, change recovery email, or elevate privileges**?
- Are any permissions exercised **outside approved scope**?
- Are compensating controls (gateway, managed device, session recording, alerts) still operational?
- Is the review/closure deadline approaching, or did the owner change roles / leave?

**Device and location signals are not definitive proof of identity**, yet help spot risk when paired with proper controls.

### If Compensating Controls Fail

An exception is approved **conditionally**. If the access gateway fails, logging stops, a device loses managed status, or permissions expand beyond approval:

1. Alert the accountable owner.
2. Evaluate **temporary revocation or access blocking** per approved policy.
3. Remediate/test controls before re-enabling.
4. Document the decision and rationale; never silently leave the exception running.

**Approval is not a license to continue operating once the conditions of approval no longer hold.**

## 22. Renewals Are Not Automatic Administrative Chores

If an exception nears expiration before its exit plan finishes, the requester must explain:

- **Why wasn't the prior commitment met?** Technical dependency, hardware delay, or resource gap?
- **Actual duration and usage volume** of the exception.
- How have compensating controls performed and been tested?
- Have any incidents, alerts, or threat-landscape changes occurred?
- Can **scope be narrowed** or partial privileges removed?
- What justifies the new end date? Who will be accountable?
- Does residual risk stay within approved thresholds?

**Each renewal requires a fresh decision** while preserving prior approval history. Repeated renewals for the same cause signal **security debt or governance failure**, requiring escalation to appropriate decision-makers rather than quietly pushing out the end date.

When an owner is no longer suitable, transfer accountability **on the record**; never leave "orphaned" exceptions active simply because the account still runs.

## 23. Testing Controls Before, During, and After Exceptions

| Timing | Test Check | Expected Result |
| --- | --- | --- |
| **Before enabling** | Account outside scope tries weak-method access | **Denied** |
| **Before enabling** | Account inside scope accesses unapproved resources | **Denied** |
| **After enabling** | Approved account uses designated path | Accesses minimum defined permissions only |
| **After enabling** | Attempt direct app access bypassing gateway | **Blocked** |
| **While active** | Anomalous activity occurs | Alert / responder triggered |
| **While active** | Critical compensating control disabled | Alerted and handled per policy |
| **Before expiry** | Remind owner and check exit criterion | Clear migration schedule exists |
| **After expiry** | Reuse temporary privileges/methods | **Denied** |
| **After expiry** | Test sessions/tokens issued during exception | Handled per revocation/reauth policy |
| **Early revocation** | Owner/role changes, or incident detected | Exception invalidated, audited |

**Test on authorized accounts/devices** and avoid impacting production outside approved schedules. Never test by trying to access someone else's account or dropping live protections during business hours.

## 24. Closing an Exception Is an Evidenced Technical Change

A record should transition to **CLOSED** only with evidence that:

1. **Original reason no longer exists**: key issued, SSO migrated, app fixed, IdP restored, or committed action completed.
2. **Temporary groups/policies removed** and no bypass paths remain.
3. **Account reauthenticated successfully** with the standard method, when applicable.
4. **Related sessions/tokens** handled per policy.
5. **Temporary controls** cleaned up if unneeded, avoiding lingering secondary access paths.
6. **Audit trail** complete: expiry/revocation date, implementer, evidence, and closure reason.
7. System owner and risk trackers notified.

**Paper expiration does not mean technical revocation.** Conversely, technical revocation with an open ticket can mislead auditors into thinking bypass rights persist. Keep **record state aligned with real system state**.

## 25. Measuring to Catch Exceptions Becoming the "New Normal"

Useful metrics:

| Metric | What to Spot |
| --- | --- |
| **Active exception count** | How many policy-downgrade paths remain open? |
| **Percentage overdue yet still effective** | Are automated revocations failing? |
| **Exception age and renewal count** | Are long-term backlogs building up? |
| **Percentage missing owner/approval** | Are there unaccountable risk decisions? |
| **Distribution by method and system** | Which apps generate the most exceptions? |
| **Percentage with exit plans on schedule** | Are exception-reduction plans genuine? |
| **Compensating control failure/disable count** | Are approved controls reliable? |
| **Incidents and alerts during exceptions** | Is residual risk higher than expected? |
| **Migration rate to standard methods** | Are root causes fixed or merely renewed? |

Metrics need **explicit denominators and time windows**, e.g., active exceptions divided by total accounts in policy scope, rather than citing raw totals alone. Never use metrics to unfairly blame people with special accessibility needs; prioritize fixing technical barriers and providing compliant methods.

## 26. Scenario Exercises

### Exercise A — Requesting a 90-Day FIDO2 Exemption

An admin team requests using **password + TOTP** for 90 days because they have not received enough FIDO2 keys. Policy requires phishing-resistant methods.

**Question:** Should this be marked "compliant with phishing-resistant MFA policy"?

**Answer:** **No.** TOTP provides MFA yet lacks phishing resistance equivalent to FIDO2. If risk acceptance is allowed, require an owner, narrow scope, appropriately short duration, compensating controls, key-delivery schedule, and proper approval. Highly sensitive admin rights may require denying the exception or reassigning work to staff who already have keys.

### Exercise B — Lost Phone

A user loses their phone yet has a registered second security key meeting the assurance level.

**Question:** Does this require creating an exception?

**Answer:** Normally **no**. Use the valid fallback method, revoke the lost device, and review sessions. No policy downgrade is needed just because the primary device is unavailable.

### Exercise C — Legacy App Behind Access Gateway

An app was placed behind an MFA gateway, yet still permits direct login via an internal URL with password only.

**Question:** Has the MFA gateway resolved the risk?

**Answer:** **Not yet.** A direct bypass path remains. Close that path, segment the network, or re-architect and test before concluding the gateway enforces MFA for all access flows.

### Exercise D — Expired Exception

A ticket shows status **EXPIRED**, yet the account remains inside the MFA-exempt group.

**Question:** Is closure complete?

**Answer:** **No.** Ticket status does not replace technical enforcement. Remove the group/policy, verify access and sessions, log evidence, and only then close the exception.

### Exercise E — Emergency Account

An organization has a recovery account independent of the primary IdP, yet only one employee knows the password and there is no logging on use.

**Question:** What is the main risk?

**Answer:** Single point of failure, risk of abuse, and zero auditability. Address credential custody, separation of duties, immediate alerting, logging, and drills in the break-glass process.

### Exercise F — User Cannot Use Fingerprint Sensors

An employee cannot use fingerprints; a PIN-enabled FIDO2 key satisfies the organization's assurance level.

**Question:** Should an MFA exception be logged?

**Answer:** **No**, if PIN + key meets policy. This is an **equivalent accessible method**, which should be officially supported rather than treated as an exemption.

## 27. Checklist Before Approving and Closing Exceptions

### Before Approval

- [ ] Specified exact **MFA policy clause being deviated from**.
- [ ] Checked compliant alternative methods and accessibility options before requesting a downgrade.
- [ ] Documented **reason, evidence, and minimal account/resource/permission scope**.
- [ ] Assigned **risk owner** and properly authorized approver.
- [ ] Assessed sensitive resources, legal obligations, and **non-exceedable risk thresholds**.
- [ ] Defined **threat-aligned compensating controls**, how they work, owner, and test evidence.
- [ ] Defined **start, end**, review reminder, and early-revocation conditions.
- [ ] Defined **exit plan**, implementer, and achievable milestones.
- [ ] Tested that out-of-scope access still enforces MFA with no alternate bypasses.

### While Active

- [ ] Exception applies strictly to approved scope; no broad MFA shutdown.
- [ ] Compensating controls stay active; alerts fire on failure.
- [ ] Logins, privilege changes, factor edits, and anomalies monitored appropriately.
- [ ] Owner remains valid, accountable, and exit-plan progress updated.
- [ ] Any needed renewal goes through **fresh risk review and approval**, never auto-repeating indefinitely.

### At Closure or Revocation

- [ ] Expiration/revocation took **technical effect**, not just a ticket status edit.
- [ ] Verified standard login works or required access restrictions applied.
- [ ] Sessions/tokens and temporary privileges handled per policy.
- [ ] Retained logs, test evidence, and completion sign-off.
- [ ] Notified stakeholders and confirmed zero orphaned exceptions remain.

## Key Takeaways

- **MFA policy exceptions are not permanent access rights**: they require owner, scope, expiration, compensating controls, and exit criteria.
- **Prioritize alternative methods still meeting the standard** before accepting a weaker flow.
- **Risk acceptance is not compliance certification**; never mark MFA or AAL achieved when mandatory elements are missing.
- **Compensating controls must mitigate specific risks with verifiable execution proof**, not slogans.
- **Least privilege, minimal duration, detection, and technical revocation** matter more than an email saying "approved."
- **Renewals are fresh decisions**; repeatedly extended exceptions signal a root cause needing remediation.
- **Break-glass, accessibility, and recovery** need dedicated protected workflows, never becoming excuses to drop MFA indefinitely.
- **Closing an exception requires verifying live access**: baseline policy re-applied, bypass paths blocked, related sessions handled.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authenticator requirements, assurance levels, reauthentication, lifecycle, and **restricted authenticators**.
- [NIST SP 800-63B-4 – Restricted Authenticators](https://pages.nist.gov/800-63-4/sp800-63b.html#restricted-authenticators): risk evaluation/acceptance conditions for PSTN, unrestricted methods, and migration plans.
- [CISA – Implementing Phishing-Resistant MFA](https://www.cisa.gov/resources-tools/resources/implementing-phishing-resistant-mfa): roadmap for raising protection, legacy cases, and transition controls.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, method downgrades, factor edits, recovery, and monitoring.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, access policies, and login risks.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): managing sessions/tokens across assurance changes.
- [NIST SP 800-53 Rev. 5 – Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): control families for identification/authentication, account management, auditing, and risk assessment.

**Note:** Permission tables, duration examples, and roles in this lesson are **practice templates**, not substitutes for organizational rules. When standards, contracts, or laws forbid a protection downgrade, internal approvers cannot make it compliant merely by labeling it an "exception with compensating controls."
