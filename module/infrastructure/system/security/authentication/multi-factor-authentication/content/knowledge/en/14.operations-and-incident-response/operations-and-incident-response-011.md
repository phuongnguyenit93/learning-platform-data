# Policy Review, Data Retention, Exception Expiration, and Support Training

MFA stays effective only when operated as an ongoing control. Policies must be reviewed whenever the threat landscape, identity systems, user cohorts, or compliance requirements change. Authentication data must be retained long enough for investigation and auditing without keeping authentication secrets or personal data longer than permitted purposes allow. Exceptions must carry a defined scope, approver, and expiration date. Support teams must be trained to help users regain access without accidentally creating an MFA bypass path.

This lesson belongs to the **Operations and Incident Response** chapter of the **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** module. It guides MFA operations across four interconnected activities: policy review, data retention management, time-bound exception control, and support training. Coverage includes policy lifecycles; authenticator enrollment/revocation; logging, retention, and privacy; exception approvals/expiry; helpdesk identity verification; handling lost devices and suspected compromise; incident response; training; auditing; metrics; and operational templates.

> **Principle:** MFA is part of the broader authentication and identity-governance system. Reviews must examine factor strength, enrollment/recovery workflows, admin privileges, telemetry, and support behavior. Never store usable OTPs, secret seeds, private keys, or recovery codes in logs. Never allow indefinite exceptions or let support workflows turn into MFA bypasses.

Policies, retention periods, approval thresholds, and roles in this lesson serve as a reference framework. Organizations must ground decisions in approved data classification, risk appetite, legal/contractual obligations, retention schedules, incident policies, and internal authorities. Security guidance here is general and applies independently of interface, documentation, or user language; translation/localization changes only presentation, never control requirements.

## 1. MFA Operational Objectives

A well-operated MFA program sustains these outcomes:

- Authentication policies match the risk levels of accounts, applications, and actions;
- Authenticators are enrolled, replaced, revoked, and recovered via trustworthy workflows;
- Audit data suffices for investigation without exposing authentication secrets;
- Exceptions have justification, scope, approval, owner, expiry, and reviews;
- Helpdesk assists users without granting unverified bypass requests;
- MFA-related incidents are detected, contained, and recovered under control;
- Users and operations know how to report lost devices, phishing, or signs of compromise;
- Controls are validated regularly through evidence, metrics, and drills.

MFA is not a "enable once and forget" setting. Threats, authenticator platforms, device lifecycles, identity architectures, and user populations evolve continuously.

## 2. MFA Policy Scope

Policy should clearly specify:

- In-scope systems, applications, APIs/admin consoles, and identity providers;
- User groups: workforce, privileged users, contractors, third parties, and service accounts;
- Actions requiring step-up authentication;
- Accepted authenticators/factors and conditions of use;
- Enrollment, replacement, recovery, revocation, and deprovisioning;
- Sessions, reauthentication, and risk-based controls;
- Exception criteria and approval authorities;
- Logging, monitoring, retention, and privacy;
- Support workflows and incident escalation;
- Control owners, review cadences, and version history.

Policy must distinguish interactive users from workload/service identities. Do not force interactive MFA onto service accounts inappropriately; instead use workload identities, certificate/key lifecycles, short-lived credentials, and commensurate controls.

## 3. Risk-Based Policy Reviews

### 3.1. Questions to Revisit

During each review cycle, ask:

- Which accounts can access critical data or functions?
- Do privileged accounts use appropriate phishing-resistant MFA?
- Do any applications or access paths remain password-only?
- Are enrollment and recovery weaker than everyday authentication?
- Are any authenticators legacy, unsupported, or high-risk?
- Are contractor/vendor cohorts governed consistently?
- Are any expired exceptions still active?
- Are logs sufficient to detect MFA fatigue, anomalous enrollments, and recovery abuse?
- Can helpdesk/admin staff change authenticators without dual control?
- Do session lifetimes and reauthentication align with risk?
- Have threats, architecture, regulations, or business processes changed?

### 3.2. Event-Driven Reviews, Not Just Calendar Reviews

Beyond scheduled reviews, trigger reviews upon:

- Any MFA-related incident or near miss;
- Adding an identity provider, application, or authentication method;
- Expanding privileged access or remote access;
- Major changes in workforce, contractor, or vendor access;
- Authenticator/provider vulnerabilities or support changes;
- Discovery of bypass paths, helpdesk abuse, or recovery weaknesses;
- Changes in data classification or compliance obligations;
- Long-running exceptions or clusters of exceptions in one group;
- Metrics showing anomalous enrollment, denial, or recovery trends.

## 4. Authenticator Lifecycle

MFA policy must span the entire authenticator lifecycle.

| Stage | Required Controls |
|---|---|
| Enrollment | Verify identity, bind authenticator to right account, emit audit event |
| Binding | Protect secrets/keys, identify device/authenticator and status |
| Use | Authentication policy, rate limiting, risk signals |
| Replacement | Re-verify identity, revoke old authenticator, notify user |
| Recovery | Commensurate-assurance workflow, approval, and auditing |
| Loss / theft | Rapid reporting, revoke/disable, and session evaluation |
| Revocation | Owner, reason, timestamp, and propagation checks |
| Deprovisioning | Revoke account, factors, recovery paths, and delegated access |

Never treat passing MFA once as proof that subsequent requests to change authenticators are safe. Enrollment and recovery are high-risk flows needing protection equal to or stronger than normal sign-in.

## 5. Defining Accepted Factors and Authenticators

Policy should define permitted authenticators by risk and use case rather than merely stating "MFA enabled."

Example control tiers:

- FIDO2/WebAuthn security keys or platform authenticators;
- Certificate-based authenticators;
- TOTP authenticator apps;
- Push-based approvals with number matching and anti-fatigue controls;
- SMS/voice OTP only where risk policy allows and alternatives exist;
- Recovery codes protected and managed as high-value secrets.

For privileged/high-impact accounts, prefer phishing-resistant methods strongly bound to origin/service. If legacy methods must be supported temporarily, record risk acceptance, scope, expiry, and deprecation plans.

Never allow support staff to pick a weaker factor just to close a ticket faster. Factor changes must follow policy and authority.

## 6. Reviewing Enrollment and Recovery Paths

Inspect these points:

- Enrollment occurs only after appropriate identity proofing;
- Users are notified whenever a new authenticator is added or removed;
- Adding a new factor cannot rely solely on a suspicious session;
- Recovery never relies solely on guessable details or public data;
- Helpdesk never asks users to read out OTPs, seeds, or recovery codes;
- Changes to recovery phone numbers/emails are protected;
- Old authenticators are revoked after replacement per proper flow;
- Existing sessions/tokens are evaluated and revoked upon signs of compromise;
- Audit trails capture actor, target account, method, and approval.

### 6.1. Anomalous Enrollment

Signals to examine:

- Multiple authenticators added in a short span;
- New factor registered from an unusual device, location, or risk context;
- Factor added immediately after password reset or suspicious login;
- Sudden spikes in helpdesk-assisted enrollment;
- One operator executing factor changes beyond baseline;
- Enrollment occurring after recovery without a verification record.

A single signal does not prove account compromise. Correlate with identity, session, device, network, helpdesk tickets, and change history.

## 7. Policy for Privileged and High-Impact Accounts

Privileged accounts have a wider blast radius than standard accounts. Policy should address:

- Mandatory phishing-resistant MFA where platforms support it;
- Separating daily-use accounts from admin accounts;
- Reauthentication/step-up prior to sensitive actions;
- Just-in-time or time-bound privileged access;
- Approval/dual control for factor resets or recovery;
- Alerts when admin authenticators are added or removed;
- Session revocation on suspected compromise;
- Controlled, post-reviewed break-glass identities;
- Periodic reviews of privileged user lists and exceptions.

Break-glass accounts must never become everyday accounts. Guard them with credential custody, access monitoring, controlled testing, clear ownership, and rotation/revocation procedures.

## 8. Sessions and Step-Up Authentication

Succeeding at MFA at login does not guarantee every later action carries the same risk.

Policy must specify:

- Session lifetimes and idle timeouts;
- Reauthentication after risk events or context changes;
- Step-up before modifying payments, access, recovery, or security settings;
- Session/token revocation when a factor is revoked or an account is compromised;
- Device trust and risk signals;
- Handling sessions on lost or old devices;
- SSO scope and downstream applications.

Do not lengthen session durations to compensate for poor UX without assessing risk. Conversely, avoid pointless repeated MFA prompts that add no assurance; balance security and usability.

## 9. Time-Bound Exception Management

Exceptions are acceptable only with valid rationale, assessed risk, and clear compensating controls. An exception without an expiration becomes an ungoverned shadow policy.

Every exception needs:

- Exception ID;
- Account / user group / application / resource scope;
- Rationale and business need;
- Specific factor/control not met;
- Threat/risk assessment;
- Compensating controls;
- Requester and accountable owner;
- Authorized approver;
- Start time and expiration time;
- Review cadence;
- Remediation plan and target date;
- Evidence, notifications, and closure record.

Never grant exceptions for convenience or incomplete onboarding when safe enrollment paths exist. Keep exceptions as narrow as possible across user, resource, action, and duration.

## 10. Exception Categories and Compensating Controls

| Situation | Handling |
|---|---|
| Authenticator device temporarily broken | Verified recovery, time-bound replacement factor |
| User lacks a suitable device | Issue a policy-permitted alternative method or restrict access |
| Legacy application lacks MFA support | Network/application isolation, least privilege, migration plan |
| Vendor / contractor access | Federated identity, sponsor, time-bound account, and reviews |
| Service / workload identity | Apply appropriate workload identity/certificate/key controls |
| Emergency access | Break-glass process, strong auditing, alerts, and mandatory review |
| Accessibility / accommodation need | Design alternative preserving assurance, with owner and review |

Compensating controls must mitigate concrete risks. Writing only "monitor closely" is insufficient; specify signals, alert recipients, response times, and containment actions.

## 11. Approval and Separation of Duties for Exceptions

For exceptions carrying material risk:

- Requester never self-approves;
- Approver holds authority commensurate with resource/risk;
- Security/IAM owner reviews when policy or assurance changes;
- Business owner confirms need and duration;
- High-risk exceptions require dual approval per policy;
- Emergency exceptions require post-use review and short policy-bound expiry;
- Approval binds to scope, controls, start/end dates, and policy version.

Never use vague approvals like "approved MFA bypass for this user." Record the exact account, application, action, reason, and compensating controls.

## 12. Tracking Expiration and Renewal

### 12.1. Expiration Is a Controlled Action

Prior to expiry, the system or owner must:

1. Notify owner and approver ahead of the review milestone;
2. Verify whether remediation is ready;
3. Confirm whether the user/resource still needs the exception;
4. Reassess risk and compensating controls;
5. Revoke the exception or request renewal per policy;
6. Record decision and evidence.

Never auto-renew merely because the requester did not respond. If auto-expiry would disrupt critical operations, execute a transition plan ahead of expiration rather than silently extending exceptions.

### 12.2. Renewals Must Be Fresh Decisions

Renewals require current rationale, evidence, owner, approver, new duration, and remediation status. Re-evaluate risk tier/authority if risk has changed. Retain renewal history to catch exceptions turning into permanent workarounds.

## 13. Data Retention: Classify Before Setting Durations

No single retention period suits all MFA data. Segment data by purpose, sensitivity, legal obligations, and investigative utility.

| Data Class | Examples | Retention Guidance |
|---|---|---|
| Authentication audit events | Success/failure, factor type, timestamp, outcome | Per audit/security retention schedule |
| Enrollment / revocation events | Factor added/removed, actor, target account | Per identity audit and investigation needs |
| Risk / security events | MFA fatigue signals, suspicious recovery, admin edits | Per incident/security monitoring policy |
| Support records | Tickets, verification outcomes, approval references | Per support/legal retention and minimization |
| Exception records | Scope, rationale, approver, expiry, reviews | Per governance/audit requirements |
| Aggregated metrics | Enrollment coverage, failure rates, exception counts | May be kept longer if properly aggregated/anonymized |
| Authenticator secrets | TOTP seeds, private keys, recovery codes | Never place in logs; protect in dedicated stores or do not retain post-issuance per design |
| Sensitive session material | Tokens, cookies, bearer credentials | Never store in telemetry; handle per secret/session security policy |

Define retention by data class, system of record, and purpose. Never infer retention solely from a logging platform's default retention window.

## 14. Data That Must Never Be Logged

Never log plaintext values or data directly usable for authentication:

- Current OTPs or one-time verification codes;
- TOTP shared secrets/seeds;
- Private keys or key material;
- Recovery codes;
- Passwords;
- Session cookies, bearer tokens, or refresh tokens;
- Full authentication assertions if containing unnecessary secret/sensitive claims;
- QR enrollment payloads;
- Credential reset links/tokens;
- PII exceeding audit needs.

When debugging enrollment, log event metadata such as event type, actor, target account reference, authenticator type, timestamp, outcome, and correlation ID. Never log secret contents.

### 14.1. Redaction and Validation

- Use field allowlists for telemetry;
- Redact secrets at application and ingestion layers;
- Test redaction using synthetic secrets;
- Scan logs, traces, and ticket attachments for accidental leakage;
- Restrict read and export permissions;
- Maintain an incident process if secrets are logged;
- Delete/rotate per incident/data-handling policy while preserving required evidence.

Never assume "internal logs" are safe places to store authentication secrets.

## 15. Data Retention Lifecycle

A retention policy must specify:

- Purpose and data owner;
- Classification/sensitivity;
- Authoritative source;
- Retention start trigger;
- Duration per approved schedule;
- Storage locations and access roles;
- Encryption/integrity controls;
- Search/export/audit process;
- Legal hold mechanism;
- Deletion/anonymization method;
- Backup/replica lifecycle;
- Evidence of deletion;
- Exception/extension authority.

Deleting data from primary stores while keeping it indefinitely in backups or exports is incomplete deletion. Design must cover replicas, archives, and backups.

### 15.1. Legal Hold and Investigation Hold

When legal holds or active investigations apply, pause deletion within the authority-approved scope. Record scope, owner, basis, start, reviews, and release conditions. Never use holds as an excuse to retain unrelated data indefinitely.

## 16. Privacy and Data Minimization

MFA telemetry can expose devices, locations, work schedules, and account habits. Collect only attributes necessary for authentication, security monitoring, support, and auditing.

- Limit precise location/device fingerprints unless required;
- Use pseudonymous account references in analytics where suitable;
- Enforce need-to-know log access;
- Audit log reads and exports;
- Set separate retention for raw events vs. aggregates;
- Maintain clear purpose limitation and notices;
- Never repurpose telemetry for unauthorized employee tracking;
- Conduct privacy impact assessments when adding new risk signals.

Data minimization does not mean deleting essential evidence during an incident. Balance privacy, investigation, and legal holds per policy.

## 17. Audit and Evidence for MFA Operations

A useful audit record should include:

- Event ID and UTC timestamp;
- Actor identity and role;
- Target account/resource reference;
- Action: enroll, remove, reset, recover, revoke, exception approve;
- Authenticator type without secrets;
- Outcome/result and reason code;
- Approval/change/incident reference;
- Source system and correlation ID;
- Policy version;
- Prior/new state at safe metadata level;
- Evidence link and retention class.

Audit records must resist unauthorized tampering, enforce access controls, and have integrity monitoring. For sensitive actions, record both requesting actor and approver identities.

## 18. Helpdesk: Identity Verification Before MFA Support

Helpdesk sits inside the security boundary. Attackers impersonate users to request factor resets, change recovery contacts, or temporarily disable MFA.

### 18.1. Support Principles

- Follow approved identity verification procedures;
- Use multiple independent signals suited to risk, never solely public data;
- Never ask for or accept OTPs, passwords, seeds, recovery codes, or session tokens;
- Never verify by calling back a phone number or email newly changed in the same request;
- Never treat urgency pressure or seniority as justification to skip controls;
- Escalate privileged/high-risk accounts to specialists/dual control;
- Log ticket, actor, verification method, and approval reference;
- Notify via an independent registered channel when factors change;
- Escalate upon indicators of social engineering.

Do not publish exact verification questions or internal signals to unauthorized people. Design and test steps against organizational policy.

### 18.2. Requests Requiring Strengthened Verification

- Resetting MFA after device loss;
- Adding a new authenticator when no old factor remains;
- Changing recovery email/phone;
- Temporarily disabling MFA;
- Recovering privileged/admin accounts;
- Factor changes immediately after password reset or suspicious sign-in;
- After-hours requests or approval-bypass requests;
- Multiple tickets from the same source/target in a short span.

## 19. Lost-Device Support Workflow

A safe workflow:

1. Open ticket and confirm target account/resource;
2. Perform identity verification matching the assurance level;
3. Assess indicators of theft/compromise versus simple loss of access;
4. If risk exists, revoke affected authenticators/devices/sessions;
5. Identify access requiring restriction during recovery;
6. Issue a policy-permitted recovery method;
7. Enroll the new authenticator through a verified flow;
8. Send notifications to registered channels not suspected compromised;
9. Confirm old factors no longer work;
10. Close ticket with audit evidence and user guidance.

If identity verification fails, never reset a factor just to meet ticket SLAs. Follow support/security escalation paths.

## 20. Training Support and Operations Teams

Training should match roles and risks rather than distributing a single generic slide deck.

| Group | Required Capabilities |
|---|---|
| Helpdesk / frontline | Identity verification, lost-device workflows, red flags, escalation |
| IAM / security operations | Enrollment/revocation, policies, auditing, exceptions, incident triage |
| Service desk leads | Approval authority, quality reviews, staffing, and escalation |
| Incident responders | Containment, evidence preservation, session/factor revocation |
| Administrators | Privileged MFA, break-glass, change controls |
| Managers / business owners | Risk acceptance, exception accountability, user communication |
| End users | Phishing awareness, reporting, device loss, push fatigue |

Training must include scenario practice and competency checks. Completing a course alone does not prove staff can handle reset requests safely.

## 21. Helpdesk Training Curriculum

Hands-on modules:

- Recognizing social engineering indicators in factor reset requests;
- Verifying identity per policy without asking for secrets;
- Distinguishing lost devices, device replacements, and suspected compromises;
- Applying approvals/dual control matching risk tier;
- Inspecting account/session states and notification channels;
- Never permanently disabling MFA to resolve tickets;
- Recording minimum required audit evidence;
- Escalating when requesters exert pressure, details mismatch, or bypasses are requested;
- Protecting personal data in tickets and chats;
- Executing cross-shift handoffs during ongoing incidents.

### 21.1. Practice Scenarios

**Scenario A — Lost Phone:** User no longer has their authenticator device. Staff must follow identity verification and recovery workflows.

**Scenario B — Manager Demands Bypass:** Requester claims an urgent meeting and demands immediate MFA disablement. Staff must hold approval boundaries and provide the escalation route.

**Scenario C — Privileged Account:** Admin loses a security key. Team must apply recovery assurance and dual control per policy.

**Scenario D — Suspected Phishing:** User receives unsolicited push prompts. Helpdesk instructs the user to deny prompts, report, and escalate to security operations.

**Scenario E — Recovery Contact Recently Changed:** Requester asks to reset MFA and change contact phone number in the same ticket. Staff must spot the risk and require independent verification.

## 22. MFA Incident Response

MFA incidents may involve:

- Account takeover after phishing/credential theft;
- MFA fatigue or push bombing;
- SIM swap / phone number takeover;
- Lost or stolen authenticators/devices;
- Recovery/helpdesk social engineering;
- Unauthorized authenticator enrollment;
- Admin account compromise;
- IdP outages or federation misconfigurations;
- OTP delivery/provider failures;
- Secret/seed/recovery-code leakage;
- Exception abuse or bypass paths;
- Logging/retention misconfigurations leaking data.

Severity reflects account privilege, scope, data access, persistence, confidence, and business impact. Never grade severity solely on failed MFA attempt counts.

## 23. Playbook: Suspected Account Takeover / MFA Compromise

### 23.1. Triage

- Identify account, privilege, applications, and last known good state;
- Inspect sign-in/MFA events, enrollment/recovery changes, and session activity;
- Check IP/device/risk signals within privacy bounds;
- Identify active sessions/tokens and downstream access;
- Hunt for other accounts sharing the same indicators;
- Preserve evidence and incident timelines.

### 23.2. Containment

Within policy and authority:

- Disable/restrict accounts or revoke sessions/tokens where warranted;
- Revoke suspected compromised authenticators;
- Block or restrict risky access paths;
- Protect privileged accounts and sensitive applications;
- Close unsafe exceptions;
- Coordinate security/IAM/application owners;
- Notify users via trusted channels.

Never delete audit evidence or mass-reset all factors before assessing blast radius and recovery impact.

### 23.3. Eradication and Recovery

- Determine root cause and persistence mechanisms;
- Reset/re-enroll factors via strong identity verification;
- Rotate/revoke related credentials where needed;
- Revoke sessions, refresh tokens, and delegated access;
- Audit recovery contacts, forwarding rules, and account settings;
- Confirm all unauthorized authenticators are removed;
- Monitor sign-ins, enrollments, and risky events post-recovery;
- Document residual risk and user notifications.

## 24. Playbook: MFA Fatigue or Push Bombing

When users receive unsolicited push prompts:

1. Instruct them to deny prompts and never approve just to "make them stop";
2. Report via the designated security channel;
3. Inspect sign-in attempts, source patterns, and session events;
4. Assess password/credential compromise;
5. Revoke sessions or reset credentials per incident policy;
6. Audit enrollment/recovery changes;
7. Consider migrating to phishing-resistant methods;
8. Monitor repeat attempts and related accounts;
9. Provide user communication and support guidance.

Never ask users to send screenshots containing OTPs, recovery codes, or sensitive details.

## 25. Playbook: IdP Outage or MFA Provider Failure

When the IdP or MFA provider is unavailable:

- Confirm impacted scope and dependencies;
- Separate authentication outages from network/application outages;
- Identify critical services and user groups;
- Check pre-approved failover / alternative authenticator paths;
- Never disable MFA globally for availability without explicit risk authority;
- Use emergency access under break-glass policy with minimal scope and auditing;
- Communicate status/ETA transparently as confirmed/unknown;
- Monitor backlogs and session expirations;
- Once providers recover, verify sign-ins, factor validation, and audit events;
- Revoke emergency access and run a post-incident review.

Fallbacks must be pre-designed and rehearsed. Never invent ad-hoc bypasses mid-outage without approvals, guardrails, and expiry.

## 26. Change Control for MFA Policy

Changes to MFA policies, supported factors, session lifetimes, or recovery workflows require:

- Change request and risk assessment;
- Defined scope/user cohort;
- Compatibility and dependency review;
- Pilot/staging testing;
- User/support communication;
- Rollback/disable plan;
- Approval per authority;
- Post-rollout monitoring;
- Exception handling for impacted users;
- Post-change validation and review.

Never edit policies directly mid-incident without recording decisions, approvers, and scope. Emergency changes must follow break-glass/change policies.

## 27. Metrics and Indicators

| Metric | Purpose | Interpretation |
|---|---|---|
| MFA coverage | Share of in-scope accounts enrolled in appropriate MFA | Segment by privilege/app, not just org-wide |
| Phishing-resistant coverage | Share of high-risk accounts using phishing-resistant factors | Prioritize privileged/high-impact accounts |
| Enrollment failure rate | Factor registration errors | Separate UX, device, and identity proofing issues |
| MFA challenge failure rate | Failed challenges | Segment by method and risk context |
| Recovery / reset volume | Frequency of recovery/reset | Spikes may signal UX issues or attacks |
| Unauthorized factor change attempts | Invalid factor modification attempts | Correlate with helpdesk/identity events |
| Exception count and age | Quantity and age of exceptions | Track overdue/renewals |
| Expired exceptions still active | Exceptions remaining active past expiry | Control enforcement gap requiring resolution |
| Helpdesk verification compliance | Tickets meeting identity verification standards | Audit samples, not just checkboxes |
| MFA incident rate | Incidents by account/method/failure mode | Pair with appropriate denominators |
| Time to revoke compromised factors | Time from confirmation to revocation | Segment by severity and propagation coverage |
| Audit completeness | Events containing actor, target, outcome, approval | Supports investigations |
| Secret leakage findings | Secrets appearing in logs/tickets | Track containment and deletion evidence |
| Training assessment pass | Competency by role after hands-on drills | Pair with retesting and quality reviews |

Metrics must not incentivize cutting recovery volume by making recovery inaccessible. Balance security, accessibility, support quality, and user impact.

## 28. Governance and Review Cadence

| Cadence | Activity | Output |
|---|---|---|
| Continuous | Monitor enrollments, factor changes, risky sign-ins, and exception expiry | Alerts/cases |
| Weekly | Review suspicious MFA events and overdue exceptions | Triage/actions |
| Monthly | Review helpdesk reset quality, training gaps, and audit samples | Corrective actions |
| Quarterly | Review MFA policies, factor coverage, retention, and recovery controls | Policy decisions/roadmap |
| Post-incident | Postmortem, evidence/retention review, and control updates | Verified actions |
| Major changes | Triggered policy/security/privacy review | Updated risk assessment |

Frequency should match risk and obligations. Critical/privileged environments may require more frequent reviews; data and policy owners must define cadences.

## 29. MFA Policy Review Record Template

```markdown
# MFA Policy Review Record

- Review ID:
- Policy name/version:
- Review date:
- Accountable owner:
- Security/IAM reviewer:
- Scope/apps/user groups:
- Trigger: scheduled / incident / architecture change / audit

## Current controls
- Required factors:
- Privileged account requirements:
- Enrollment/recovery controls:
- Session/step-up controls:
- Exception policy:
- Logging/retention:
- Helpdesk workflow:

## Findings
| Finding | Evidence | Risk | Recommendation | Owner |
|---|---|---|---|---|

## Decisions
- Approved changes:
- Deferred items:
- Risk accepted by:
- Approval reference:
- Effective date:

## Follow-up
- Training updates:
- Runbook changes:
- Metrics:
- Next review:
```

## 30. Exception Register Template

```yaml
exception_id: MFA-EX-EXAMPLE-001
status: approved
scope:
  account_reference: user-reference
  application: admin-console
  actions:
    - sign_in
reason: approved accessibility/accommodation need
risk:
  level: reviewed
  assessment_reference: RISK-EXAMPLE-001
compensating_controls:
  - restricted_network_access
  - enhanced_sign_in_monitoring
  - limited_privilege_scope
ownership:
  requester_role: business-owner
  accountable_owner: service-owner
  approver_role: security-authority
lifecycle:
  start_utc: "2026-12-01T00:00:00Z"
  expiry_utc: "2026-12-08T00:00:00Z"
  review_before_expiry: true
remediation:
  plan: enroll_policy_approved_authenticator
  target_date: "2026-12-07"
audit:
  ticket_reference: TICKET-EXAMPLE-001
  approval_reference: APPROVAL-EXAMPLE-001
```

This example uses dummy data. Never copy sample account references, dates, or roles into production without policy and approval.

## 31. Retention Schedule Entry Template

```yaml
data_class: mfa_authentication_audit
purpose:
  - security_monitoring
  - incident_investigation
  - access_audit
data_owner: identity-security-owner
classification: security-sensitive
fields_allowed:
  - event_timestamp
  - actor_reference
  - target_account_reference
  - authenticator_type
  - event_type
  - result_code
  - source_system
fields_prohibited:
  - otp_value
  - authenticator_seed
  - private_key
  - recovery_code
  - session_token
retention:
  schedule_reference: approved-security-retention-schedule
  duration: policy-defined
  legal_hold_supported: true
deletion:
  method: approved_secure_deletion
  backup_lifecycle_defined: true
  evidence_required: true
access:
  roles:
    - authorized_security_operations
    - approved_auditors
  access_audited: true
```

The `policy-defined` duration must be replaced with the approved schedule per jurisdiction, purpose, and data class. This is an example structure, not a mandate to retain data indefinitely.

## 32. Helpdesk Verification Checklist Template

```markdown
# MFA Support Verification Record

- Ticket ID:
- Request time:
- Target account reference:
- Request type: lost device / replacement / recovery / suspected compromise
- Risk tier:
- Verification procedure/version:
- Verification outcome:
- Independent signals checked:
- Signals that remain uncertain:
- Approver/reference if required:
- Factor/session action:
- User notification channel:
- Audit event reference:
- Escalation:
- Support agent:
- Reviewer:
```

Never record secret answers, OTPs, recovery codes, or unnecessary sensitive ID documents inside tickets. Store results and references per support policy.

## 33. Drills and Competency Assessment

Tabletop/functional exercises should test:

- User reporting a lost device;
- Helpdesk receiving a reset request from an impersonator;
- Privileged account losing a security key;
- Active MFA push fatigue;
- New authenticator enrolled after a suspicious login;
- Expired exception where the account still retains access;
- Logs revealing accidental secret leakage;
- IdP outage and emergency access;
- Compromised factor needing revocation/re-enrollment;
- Support team executing handoffs across multiple shifts.

Assess observable behaviors: accurate identity verification, never asking for secrets, proper role escalation, scoped revocation, evidence preservation, audit logging, and recovery validation. After exercises, assign corrective actions with owners, deadlines, and retest criteria.

## 34. MFA Operations Implementation Checklist

- [ ] Policy defines owner, version, scope, and review triggers.
- [ ] Required factors are tiered by account/application risk.
- [ ] Privileged accounts enforce commensurate assurance.
- [ ] Enrollment, replacement, recovery, and revocation are controlled.
- [ ] Session/step-up policies are defined.
- [ ] Exceptions carry rationale, scope, compensating controls, approver, and expiry.
- [ ] Renewals require fresh decisions and remediation plans.
- [ ] Expired exceptions are detected and remediated.
- [ ] Retention schedules are segmented by data class and purpose.
- [ ] OTPs, seeds, private keys, recovery codes, and tokens never appear in logs/tickets.
- [ ] Redaction is tested and secret leakage has an incident path.
- [ ] Legal hold, backup, and deletion lifecycles are documented.
- [ ] Privacy/data minimization and access audits are reviewed.
- [ ] Helpdesk identity verification is standardized and audited.
- [ ] Support never asks users to share secrets or approve unrecognized prompts.
- [ ] Privileged resets/factor changes require approval/dual control per policy.
- [ ] MFA incident playbooks cover takeovers, fatigue, loss, and provider outages.
- [ ] Containment/recovery includes session revocation, factor revocation, and validation.
- [ ] Break-glass enforces scope, expiry, auditing, and post-use review.
- [ ] Role-based training includes hands-on practice and assessment.
- [ ] Metrics include denominators, segmentation, and owners.
- [ ] Governance cadence and triggered reviews exist.
- [ ] Findings from incidents, audits, and exercises have corrective actions and verification.

**Remember:** Sustainable MFA operations require regularly reviewed policies, purpose-bound data retention, time-bound exceptions, and support teams trained to protect recovery workflows. Keep audit metadata sufficient for investigation without logging authentication secrets; mandate approvals and expirations for exceptions; verify identity before resetting factors; and drill scenarios for compromise, fatigue, device loss, and IdP outages. These principles apply independently of interface or documentation language; localization must never alter assurance or controls.
