# Large-Scale Incident Response and Controlled Emergency Access

> **Chapter:** Operations and Incident Response  
> **Scope:** Multi-Factor Authentication (MFA) and access operations

## 1. Objective

MFA is a critical component in the authentication chain. When an MFA service, identity system, or related dependency suffers a widespread outage, users may be unable to sign in, and operations teams may lose access to systems needed to restore service. Responding by disabling MFA broadly or creating ad-hoc privileged accounts can turn an availability incident into a security incident.

This lesson explains how to organize response when MFA or authentication platforms fail while maintaining a pre-prepared emergency access mechanism that is least-privileged, approved, time-bound, monitored, and audited. The principles apply generally, independent of country, language, vendor, or specific product.

After this lesson, learners will be able to:

- Recognize and classify incidents affecting MFA, identity providers, and authentication flows;
- Assess impact on users, administrators, critical systems, and recovery operations;
- Organize Incident Command and assign workstreams;
- Distinguish outages from indicators of compromise or abuse;
- Define criteria for activating emergency access;
- Design break-glass access using least privilege, dual control, and time-bound access;
- Protect emergency credentials and log every usage;
- Restore MFA in phases, validate, and revoke temporary privileges;
- Communicate clearly without leaking secrets or giving ungrounded ETAs;
- Collect evidence, audit, and drive post-incident improvements.

## 2. Key Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| MFA | Authentication using at least two factors from distinct categories per system policy |
| Identity provider (IdP) | Component providing or orchestrating identity and authentication |
| Authenticator | Device, application, or medium generating/holding authentication proof |
| Authentication dependency | Service or component required by the auth flow, e.g., directory, network, time service, challenge delivery, or key service |
| Break-glass access | Pre-prepared emergency access mechanism to maintain essential operations when normal paths are unavailable |
| Emergency account | Dedicated identity pre-managed specifically for emergency use |
| Just-in-time privilege | Elevated privileges granted only when needed and for a bounded duration |
| Dual control | A sensitive action requiring at least two independent people acting in defined roles |
| Recovery | Restoring services and authentication controls to a verified secure state |

### 2.1. MFA Is Not a Single Service

An authentication flow may involve clients, applications, IdP, directory, authenticators, challenge service, networks, time synchronization, key management, policy engines, and logging systems. Failure in any essential component can break MFA.

### 2.2. Break-Glass Is Not an Ad-Hoc Backup Admin Account

Break-glass is a pre-designed, tested, and controlled workflow. It has explicit purpose, scope, authorized users, approval rules, expiry, monitoring, and revocation procedures.

### 2.3. An Outage Does Not Automatically Mean Dropping MFA

Availability incidents must be handled alongside security controls. Use only pre-evaluated and approved alternatives; never lower authentication policies broadly merely for convenient recovery.

## 3. Scenario Overview

A fictional organization, Northstar, uses a centralized identity platform for employees and administrators. MFA challenges are failing to complete across multiple regions. Some users cannot sign in, while on-call administrators also cannot access operational consoles. Monitoring shows rising authentication errors, though initially it is unclear whether the cause is an outage, connectivity fault, or an attack.

The response team must simultaneously:

1. Determine scope and impact;
2. Protect privileged sessions and accounts;
3. Maintain the ability to execute genuinely necessary recovery actions;
4. Restore normal MFA flows;
5. Revoke all emergency privileges once no longer needed;
6. Preserve evidence and verify against recurrence.

### 3.1. Initial Simulated Data

| Signal | Observation at 09:00 UTC |
| --- | --- |
| MFA challenge completion | Dropped sharply across multiple regions |
| Authentication failures | Elevated well above baseline |
| Primary IdP health | Several endpoints returning errors or timeouts |
| Directory | No evidence yet that the directory is down |
| User reports | Multiple user groups unable to sign in |
| Privileged access | Some on-call admins cannot reach consoles |
| Security signals | No confirmed compromise yet; continue inspecting |
| Break-glass readiness | Inventory of registered emergency accounts exists; must verify status and dependencies |

Values are simulated data. Do not use them as default severity thresholds in real environments.

### 3.2. Unknowns

- Whether the fault sits in the IdP, MFA challenge service, network, or another dependency;
- Whether all regions are affected equally;
- Whether signs of credential theft, session abuse, or unauthorized policy edits exist;
- Whether emergency accounts remain operational and properly protected;
- Which administrative actions are required to recover;
- When normal MFA flows can operate stably again.

## 4. Detecting and Confirming the Incident

Never rely on a single dashboard or report. Cross-check multiple verifiable sources.

### 4.1. Detection Signals

- Unusual spike in MFA challenge timeouts or failures;
- IdP health checks or authentication endpoints unresponsive;
- Users across multiple cohorts/regions unable to finish sign-in;
- Rising errors in enrollment, verification, or token validation;
- Help desk flooded with simultaneous reports;
- Administrators locked out of systems needed for recovery;
- Anomalous patterns in authentication successes or emergency account usage;
- Unplanned modifications to policies, factor enrollments, or recovery settings.

### 4.2. Confirming via Independent Sources

Combine checks across:

- Synthetic sign-ins using approved test accounts;
- Health status of IdP and MFA components;
- Application/authentication logs;
- Network and dependency health;
- Help Desk reports;
- Results across different regions or user groups;
- Security monitoring for suspicious events.

If telemetry is stale or partially missing, mark data as `partial`/`unknown`. Never treat the absence of alerts as proof of service health.

### 4.3. Distinguishing User Errors from Widespread Outages

One user losing a device or mistyping a code does not indicate an MFA outage. A widespread outage requires evidence of scope, error rates, dependencies, or multiple affected user cohorts.

## 5. Classifying Severity

Severity must follow organizational incident policy. The table below is a reference framework evaluating availability, security, and recoverability.

| Reference Level | Typical Scenario | Response |
| --- | --- | --- |
| Critical | Multiple groups cannot authenticate; critical operations halted; or compromise indicators threaten trust boundaries | Engage Incident Command, Security Lead, and leadership; evaluate controlled break-glass |
| High | A region/group or critical privileged workflow is materially impacted | Cross-team coordination, prioritize recovery, continuous monitoring |
| Medium | Limited scope; another approved secure authentication option remains available | Handle via incident process, monitor scope |
| Low | Minor impact with no significant disruption to critical operations | Handle via standard operations |

### 5.1. Two Impact Dimensions to Evaluate Separately

- **Availability:** users or admins cannot authenticate;
- **Security:** potential for attackers to exploit the outage, recovery flows, backup factors, or emergency accounts.

One incident can simultaneously reduce availability and increase security risk. Never downgrade security response merely because the initial cause appears to be an outage.

### 5.2. Severity Must Be Re-Evaluated

Adjust severity as new evidence emerges about scope, duration, impacted privileged groups, or integrity of accounts, sessions, or policies. Record before/after severity, decision maker, rationale, and timestamp.

## 6. Incident Command and Role Assignments

A unified command structure prevents responders from making conflicting decisions, especially when balancing availability and security.

| Role | Responsibility |
| --- | --- |
| Incident Commander (IC) | Declare incident, set objectives, coordinate, prioritize, escalate, and set update cadence |
| IAM / MFA Technical Lead | Investigate IdP, MFA flows, directory, authenticators, and dependencies |
| Security Lead | Assess compromise, abuse, trust boundaries, containment, and evidence |
| Recovery / Operations Lead | Coordinate recovery runbooks and approved operational changes |
| Break-glass Approver | Verify eligibility, scope, and duration of emergency access per policy |
| Communications Lead | Draft updates for users, Help Desk, management, and stakeholders |
| Scribe | Record timeline, actions, decisions, approvals, and evidence references |
| Business / Service Owner | Identify critical workflows and minimum service levels required |

### 6.1. Separation of Responsibilities

The IC coordinates overall response. The Security Lead assesses security risk. The Break-glass Approver authorizes emergency access within authority. Operators executing actions must hold valid authorization. The Scribe records events. Whenever possible, approver and executor should not be the same person.

### 6.2. Single Primary Coordination Channel

The incident channel must maintain:

- Incident ID and current severity;
- IC and role map;
- Link to the incident log;
- Known facts and unknowns;
- MFA/IdP status by region;
- Break-glass status at metadata level (no secrets);
- Open actions and owners;
- Next update time.

Never post passwords, recovery codes, private keys, seeds, or tokens in chat, email, or incident documents.

## 7. Assessing Scope and Blast Radius

Before selecting an emergency access option, know precisely who and which systems are affected.

### 7.1. Scope Breakdown

- Standard users;
- Operations staff;
- System administrators;
- Service accounts / workload identities;
- Registered emergency accounts;
- Identity and MFA management systems;
- Systems required to restore MFA;
- Monitoring, logging, and secret-management systems.

### 7.2. Building a Dependency Map

Map flows from user to IdP, MFA service, directory, network, time service, device/authenticator, policy engine, and target resource. Highlight dependencies shared between normal and emergency flows.

### 7.3. Verifying Fallback Independence

An option is not truly independent if it still relies on the failing IdP or MFA service. Verify authentication paths, network paths, key storage, approval paths, and logging paths. If multiple backup paths share one control plane, document that single point of failure.

### 7.4. Do Not Expand Privileges Speculatively

Identify only the systems and roles genuinely needed for recovery. Never grant broad access merely because the root cause is still unknown.

## 8. Deciding Whether Emergency Access Is Needed

Break-glass should be activated only when all of these conditions hold:

1. A confirmed incident exists with an assigned Incident Commander;
2. An essential recovery or protective task is blocked by the normal authentication path;
3. Standard backup authentication options have been checked or are unavailable;
4. The required task has a clear goal, scope, and accountable owner;
5. Authorized approvers and appropriate dual control are present per policy;
6. The emergency access path was pre-prepared and is independent of the failing component;
7. Monitoring, logging, time limits, and revocation steps are in place;
8. The risk of inaction has been weighed against the risk of granting access.

### 8.1. When Not to Activate

- Merely because login is inconvenient or slow;
- Outage not yet confirmed;
- Requester lacks a valid recovery duty;
- Target or action is undefined;
- Minimum monitoring or auditing is unavailable;
- Backup path depends on the same failing component;
- Compromise indicators suggest emergency accounts or trust paths may be exposed;
- Normal authentication can recover within tolerable impact.

### 8.2. Do Not Turn Exceptions into Permanent Paths

Break-glass must be bounded by incident, person, target, privilege, and time. Once emergency conditions end, privileges must auto-expire or be revoked and verified.

## 9. Break-Glass Design Principles

### 9.1. Least Privilege

Grant only the minimum privilege needed for the approved goal. Prefer privileges scoped to a single resource or action group over global admin rights.

### 9.2. Named Accountability

Every user has an individual identity or clear attribution. Avoid unattributable shared accounts. If an emergency identity has shared technical mechanics, each operator must still authenticate individually, be recorded, and be bound to their session.

### 9.3. Dual Control

High-impact operations require two independent people: one requesting and justifying the need, one approving within authority. For especially sensitive actions, add an observer or verifier.

### 9.4. Time-Bound Access

Privileges have explicit start and end times. Use the shortest duration sufficient for the objective; extensions require reassessment and new approval.

### 9.5. Independent Authentication

Emergency factors or authentication paths must be designed not to depend on the failing component. Test independence periodically; never infer independence from the word "backup."

### 9.6. Monitored and Auditable

Access sessions must emit logs, alerts, and evidence sufficient to prove who accessed what, when, what actions occurred, and who approved.

### 9.7. Pre-Provisioned and Tested

Emergency accounts and procedures must be created, inventoried, tested, protected, and reviewed prior to incidents. Never spin up ad-hoc privileged accounts during an emergency.

## 10. Managing Emergency Accounts

### 10.1. Minimum Requirements

- Assigned business owner and technical owner;
- Explicit purpose, scope, and target systems;
- Never used for day-to-day operations;
- Evaluated independent authentication;
- Secure credential custody;
- Dual-control procedure;
- Alerts on usage or state changes;
- Logging and session accountability;
- Expiry, rotation, and periodic reviews;
- Revocation plan if suspected exposed.

### 10.2. Credential Protection

Emergency credentials must reside in approved custody with restricted access and auditing. If physical or digital sealing is used, opening must be logged. Never store secrets in source code, tickets, chats, emails, unprotected shared drives, or training materials.

### 10.3. Do Not Rely on a Single Secret

An emergency path should layer protections: operator identity, independent authentication, approval, scope restriction, and session monitoring. Strong credentials without usage controls still create risk.

### 10.4. Inventory

An emergency account inventory should record metadata such as account ID, owner, target scope, authentication dependencies, last tested, last reviewed, custody status, and rotation date. Never put secrets or recovery material into the inventory.

## 11. Emergency Access Activation Procedure

Follow the approved runbook. The sequence below is an orchestration framework and does not replace organization-specific authorization policies.

1. IC confirms the incident and need for emergency access;
2. Requester specifies objective, target, planned actions, and duration needed;
3. Technical Lead confirms normal authentication paths are blocked;
4. Security Lead evaluates compromise indicators and fallback risks;
5. Break-glass Approver validates conditions and scope;
6. A second person approves per dual-control policy;
7. Custodian releases privileges/credentials per defined procedure;
8. Operator authenticates and accesses only approved targets;
9. Monitoring/session recording runs per policy;
10. Scribe logs approval reference, timestamps, scope, and owners;
11. Operator executes only approved actions;
12. Privileges expire or are revoked immediately upon completion;
13. Verifier confirms privilege state post-revocation;
14. Security and Service Owner review logs, evidence, and residual risk.

### 11.1. Stop on Any Discrepancy

If account, target, approver, duration, or authentication path does not match the approved request, halt immediately. Record the discrepancy and request re-verification.

### 11.2. Never Use Break-Glass to Expand Investigation Scope

Emergency access serves only the approved objective. Any new target or privilege requires separate assessment and approval.

### 11.3. Decision Diagram

~~~mermaid
flowchart TD
    A["MFA / IdP incident suspected"] --> B["Confirm impact and scope"]
    B --> C{"Critical recovery task blocked?"}
    C -->|"No"| D["Use normal recovery and approved fallback"]
    C -->|"Yes"| E["Check security compromise indicators"]
    E --> F{"Emergency path trusted and independent?"}
    F -->|"No"| G["Stop; contain and escalate to Security"]
    F -->|"Yes"| H["Define target, action and minimum privilege"]
    H --> I["Dual approval and time-bound grant"]
    I --> J["Monitored emergency session"]
    J --> K["Restore and validate primary MFA"]
    K --> L["Revoke temporary access and verify"]
    D --> M["Record evidence and update incident"]
    G --> M
    L --> M
~~~

## 12. Quick Decision Table

| Situation | Course of Action |
| --- | --- |
| MFA slow but working, approved fallback exists | Continue normal flow or policy-permitted fallback; monitor |
| Confirmed IdP/MFA outage blocking essential recovery | IC evaluates break-glass per criteria and dual control |
| One user lost authenticator, other flows healthy | Use standard identity proofing / account recovery; do not activate broad break-glass |
| Signs of credential/session compromise | Security-led containment; do not trust emergency paths before verification |
| Emergency account lacks owner or auditing | Do not use until verified per policy; escalate |
| Logging/monitoring unavailable | Assess whether safe alternative monitoring can be established; if not, halt high-risk actions unless authorized by special authority |
| MFA restored while emergency privileges remain active | Revoke, verify, rotate if needed, and audit |

## 13. Phased MFA Recovery

Recovery is not merely making endpoints return HTTP success. Verify that authentication flows, policies, enrollments, and monitoring all function correctly.

### 13.1. Phase 1 — Identify Failing Component

- Check IdP, MFA service, directory, network, time service, and dependencies;
- Determine failure zones and blast radius;
- Check for recent config or credential changes around incident onset;
- Assess compromise indicators in parallel;
- Document which flows remain unverified.

### 13.2. Phase 2 — Restore Dependencies

Restore failing components per runbook and change authority. Verify health, replication, configuration consistency, and capacity. Never push broad changes based solely on a single synthetic test.

### 13.3. Phase 3 — Scoped Authentication Testing

Test using approved test accounts:

- Sign in and complete MFA;
- Challenge creation, delivery/display, and verification;
- Policies enforced per user group;
- Sessions/tokens issued per policy;
- Logout, expiry, and re-authentication;
- Administrative and user flows;
- Key regions and dependencies;
- Logging, alerting, and audit events.

### 13.4. Phase 4 — Phased Cohort Re-Opening

Start with a pilot group or limited cohort. Monitor success rates, latency, lockouts, challenge delivery, error distribution, and security signals. Expand only once stability criteria pass.

### 13.5. Phase 5 — Revoke Emergency Access

- Confirm normal MFA is operating stably;
- Terminate or revoke temporary grants;
- Close open emergency sessions;
- Rotate credentials per policy, especially if exposure is possible;
- Verify emergency accounts return to their protected baseline state;
- Confirm no unintended policy exceptions remain;
- Preserve evidence and approver records.

### 13.6. Phase 6 — Confirm Recovery

The IC proposes closing the incident only with evidence of user impact, authentication health, security posture, emergency access revocation, and open follow-up actions. Service Owner and Security Lead sign off on their respective responsibilities per policy.

## 14. Account Recovery and MFA Re-Enrollment

During a widespread outage, avoid mass-resetting or deleting MFA enrollments as a blanket fix. Doing so increases lockouts, creates account-takeover opportunities, and destroys evidence trails.

### 14.1. Handle Individuals Only When Justified

If an individual truly lost an authenticator, use the approved account recovery workflow with appropriate identity proofing, checks for recent changes, and recorded approvers.

### 14.2. Never Downgrade Authentication by Default

Do not move users to weaker factors or turn off MFA to clear support queues. Any fallback factor must undergo independent evaluation for assurance, risk, scope, and duration.

### 14.3. Controlled Re-Enrollment

When re-enrollment is required:

- Verify the rightful user;
- Revoke the lost or suspected compromised authenticator;
- Enroll the new factor per procedure;
- Send change notifications via an appropriate channel;
- Monitor for anomalous changes;
- Record evidence and completion timestamps.

## 15. Distinguishing Outages from Compromise

An MFA incident may be an availability failure, yet attackers can also exploit the window to hijack accounts or pressure staff into loosening controls.

### 15.1. Indicators Requiring Security Lead Investigation

- Authentication successes spike unexpectedly while MFA challenge failures rise;
- Unplanned surge in MFA resets or enrollment changes;
- Emergency accounts used outside an incident;
- Unapproved privilege grants or policy edits;
- Sessions/tokens appearing from unusual devices or locations vs. baseline;
- Multiple recovery requests for the same identity;
- Logging disabled, altered, or showing gaps;
- Signs of phishing, push fatigue, or credential compromise.

These signals warrant investigation; they do not automatically prove compromise.

### 15.2. When Compromise Is Suspected

- Preserve evidence and logs;
- Restrict unnecessary changes;
- Verify trust paths of emergency accounts;
- Consider revoking sessions/tokens or credentials per incident plan;
- Coordinate with Security Incident Response;
- Never use potentially exposed emergency credentials;
- Record containment decisions and approvers.

### 15.3. Never Let Availability Pressure Override Containment

If evidence indicates compromise, restoring access must proceed alongside containment and trust verification. Never broaden privileges merely to hit fast recovery targets.

## 16. Incident Communication

Updates must be accurate about scope, status, and actions. Never disclose details that expose credentials, control weaknesses, or personal data.

### 16.1. Internal Update Contents

- Incident ID, severity, and update timestamp;
- Affected user groups/systems;
- Which MFA flows are failing;
- Confirmed facts and unknowns;
- Approved alternative access options (if any), described without revealing secrets;
- Instructions reminding users not to attempt unapproved workarounds;
- Next update time.

### 16.2. Help Desk Guidance

- Use scripts approved by Security and IAM;
- Never ask users to send OTPs, recovery codes, or secrets;
- Never reset MFA enrollments without verifying identity;
- Record timestamps, affected groups, and error references;
- Escalate suspected takeover or recovery abuse.

### 16.3. Never Promise Ungrounded ETAs

Distinguish next update time from estimated recovery time. When recovery time is unknown, state clearly there is no confirmed ETA and give the next update time.

## 17. Incident Logs and Break-Glass Audit Trails

The Scribe maintains timelines and decision logs. Every emergency access event requires a dedicated record linked to the incident.

### 17.1. Required Metadata

- Incident ID;
- Request ID;
- Emergency account identifier;
- Requester;
- First and second approvers;
- Target and resource scope;
- Granted privileges;
- Authentication path used (without secrets);
- Grant and expiration timestamps;
- Session/reference;
- Actions performed;
- Outcome;
- Revocation timestamp;
- Revocation verifier;
- Evidence location.

### 17.2. Never Log

- Passwords;
- OTPs or recovery codes;
- Private keys or seeds;
- Secrets/tokens;
- Full authentication payloads;
- Unnecessary personal data.

### 17.3. Log Integrity

Logs require appropriate access control, retention, and tampering protection. Operators using break-glass must not be able to edit or delete audit records of their own sessions. Corrections require an appended entry with timestamp and owner.

## 18. Incident Declaration Template

~~~text
MFA / IDENTITY INCIDENT DECLARATION
Incident ID:
Declared at (UTC):
Severity:
Status:

AFFECTED SERVICES:
- IdP / MFA components:
- Regions / user groups:
- Privileged workflows:

OBSERVED IMPACT:
- Authentication failures:
- MFA challenge status:
- Critical operations blocked:

CONFIRMED FACTS:
- Fact / source / timestamp:

UNKNOWN / SECURITY CONCERNS:
- Unknown:
- Hypothesis:
- Evidence required:

COMMAND:
- Incident Commander:
- IAM/MFA Lead:
- Security Lead:
- Recovery Lead:
- Communications Lead:
- Scribe:

BREAK-GLASS:
- Needed?:
- Approved scope:
- Approval owner:
- Expiry:

NEXT UPDATE:
- Time (UTC):
~~~

## 19. Emergency Access Request Template

~~~text
EMERGENCY ACCESS REQUEST
Incident ID:
Request ID:
Requested at (UTC):

REQUESTER:
Verified identity:
Role / team:
Contact through approved channel:

BUSINESS NEED:
Blocked recovery task:
Why normal authentication is unavailable:
Why approved fallback is insufficient:

TARGET AND SCOPE:
Target system/resource:
Requested privilege:
Specific actions:
Expected duration:

RISK:
Potential impact:
Compromise indicators checked:
Interim controls:

APPROVAL:
Incident Commander:
Security approver:
Second approver:
Approval reference:

ACCESS WINDOW:
Start:
Expiry:
Revocation owner:

VERIFICATION:
Session/audit reference:
Post-use review owner:
~~~

## 20. Break-Glass Usage Record Template

~~~text
BREAK-GLASS USAGE RECORD
Incident ID:
Request ID:
Emergency identity:
Named operator:
Target resource:
Approved privilege:
Approvers:
Granted at (UTC):
Expires at (UTC):
Session reference:

ACTIVITY:
- Action:
- Time:
- Result:
- Evidence reference:

REVOCATION:
- Revoked at:
- Revoked by:
- Session closed:
- Credential rotated if required:
- Verified by:

REVIEW:
- Unexpected activity:
- Residual risk:
- Follow-up action:
- Reviewer:
~~~

## 21. Recovery Validation Template

~~~text
MFA RECOVERY VALIDATION
Incident ID:
Validation window:
Service / region:

AUTHENTICATION:
- Primary IdP healthy:
- MFA challenge create/deliver/verify:
- User sign-in tests:
- Privileged sign-in tests:
- Policy consistency:
- Session expiry / re-authentication:

SECURITY:
- Suspicious activity reviewed:
- Emergency access revoked:
- Temporary grants removed:
- Credential rotation decision:
- Audit evidence preserved:

OPERATIONS:
- Monitoring and alerting healthy:
- Support volume trend:
- Known residual issues:
- Rollback / fallback readiness:

APPROVAL:
- IAM/MFA Lead:
- Security Lead:
- Service Owner:
- Incident Commander:

STATUS:
RECOVERED / PARTIAL / NOT RECOVERED
Next review:
~~~

## 22. Common Mistakes

| Mistake | Risk | Proper Practice |
| --- | --- | --- |
| Disabling MFA for all users | Broadens account-takeover exposure | Use approved fallbacks and narrow scope |
| Creating new admin accounts mid-incident | Unclear custody, owner, and audit trail | Use pre-prepared, tested emergency identities |
| Sharing an unattributed account | Cannot attribute who performed actions | Bind sessions to named operators and approvals |
| Break-glass without expiry | Elevated access lingers indefinitely | Time-bound grants and verified revocation |
| Requester self-approves | Lacks separation of duties | Dual control per policy |
| Backup path depends on same IdP | Primary outage breaks backup too | Verify dependency independence pre-incident |
| Sending OTPs/recovery codes in chat | Exposes authentication factors | Use secure custody procedures |
| Mass-resetting MFA | Increases lockouts and recovery abuse | Handle within scope with identity proofing |
| Treating outage as proof of no attack | Misses active compromise | Run security triage in parallel |
| Failing to revoke emergency sessions | Privileges persist post-incident | Revocation checklist and verifier |
| Closing incident on green health checks alone | User flows or security controls still broken | Verify end-to-end and audit |
| Never testing break-glass | Backup fails when needed | Run periodic exercises and review evidence |

## 23. Metrics During and After Incidents

Interpret metrics alongside scope, freshness, and data quality.

### 23.1. Authentication Health

- MFA challenge successes/failures;
- Authentication successes/failures;
- Challenge latency;
- Enrollment/re-enrollment failures;
- Token/session validation failures;
- Lockout and account recovery volume.

### 23.2. Security Signals

- Emergency account usage;
- Privileged grants and grant durations;
- MFA reset/enrollment changes;
- Policy exceptions;
- Suspicious session/token activity;
- Approval/audit completeness;
- Revocation latency.

### 23.3. Recovery Performance

- Time to detect;
- Time to declare;
- Time to restore primary authentication;
- Time to revoke emergency access;
- Number of affected users/regions;
- Number of unresolved recovery cases;
- Repeat incident rate;
- Break-glass test success rate.

### 23.4. Do Not Optimize Any Metric in Isolation

Shorter login time is meaningless if achieved by lowering assurance. Recovery speed must balance integrity, accountability, and auditability.

## 24. Testing and Maintaining Readiness

Break-glass is trustworthy only when tested before incidents strike.

### 24.1. Periodic Checks

- Emergency accounts retain owners and accurate scope;
- Credential custody works;
- Authentication paths remain independent of primary dependencies;
- Approval chains and contact lists are current;
- Logging/alerting captures emergency sessions;
- Expiry and revocation work;
- Runbooks remain accessible when the primary IdP is down;
- On-call staff know trigger and stop conditions.

### 24.2. Safe Practice

Prefer tabletop exercises and controlled test environments. Never test by disabling production MFA or inducing real outages without dedicated change approval and a safety plan.

### 24.3. Post-Use Reviews

Inspect access logs, scope, actions, expiry, revocation, credential rotation, and unexpected edits. Assign follow-up actions for every gap.

## 25. 60-Minute Tabletop Exercise

| Time | Inject | Task |
| --- | --- | --- |
| 00–05 | MFA challenge failures spike across multiple regions | Confirm incident and impact |
| 05–12 | On-call admins cannot access consoles | Identify recovery tasks and dependencies |
| 12–20 | An emergency account has an owner, but last test was long ago | Assess readiness and conditions for use |
| 20–28 | Someone proposes disabling MFA for admin groups | Analyze risk and propose safe alternatives |
| 28–36 | Security monitoring detects anomalous MFA resets | Run parallel compromise investigation |
| 36–44 | Break-glass request needs access to one specific system | Practice scoping, dual approval, expiry, and logging |
| 44–52 | Primary MFA path partially recovers | Pilot cohort testing while keeping controlled fallback |
| 52–60 | Primary MFA stabilizes; emergency session still open | Revoke, verify, audit, and update stakeholders |

### 25.1. Pass Criteria

- Incident declared with evidence-backed scope and severity;
- Availability and security assessed in parallel;
- Break-glass used only when criteria are met;
- Privileges scoped by person, target, action, and time;
- Approvals and audit evidence captured;
- No secrets transmitted over standard channels;
- MFA restored and tested in phases;
- Emergency access revoked and verified;
- Post-incident actions and owners assigned.

## 26. Operational Checklist

### Pre-Incident

- [ ] Inventory of MFA/IdP components and dependencies exists.
- [ ] Owners assigned to every critical component.
- [ ] Catalog of emergency accounts and intended uses maintained.
- [ ] Emergency authentication paths evaluated for independence.
- [ ] Least privilege and dual control defined.
- [ ] Credential custody and rotation procedures exist.
- [ ] Approval chains and contact paths tested.
- [ ] Logging, monitoring, and alerting cover emergency access.
- [ ] Runbooks define trigger criteria, expiry, revocation, and stop conditions.
- [ ] Tabletop or readiness drills run regularly.

### During Incident

- [ ] Impact confirmed across multiple sources.
- [ ] Outage, individual recovery, and compromise indicators distinguished.
- [ ] Incident Command activated and roles assigned.
- [ ] Scope, dependencies, and critical workflows assessed.
- [ ] No broad MFA disablement or ad-hoc privileged account creation.
- [ ] Break-glass requests define objective, target, privileges, and duration.
- [ ] Approvers and dual control follow policy.
- [ ] Access sessions monitored and audited.
- [ ] No secrets placed into incident channels.
- [ ] Stakeholders updated per cadence and evidence.

### Post-Incident

- [ ] Primary MFA flow tested end-to-end.
- [ ] Security signals and policy consistency reviewed.
- [ ] Emergency sessions and temporary grants revoked.
- [ ] Credentials rotated when policy or evidence requires.
- [ ] Emergency accounts returned to protected baseline.
- [ ] Audit evidence retained and verified.
- [ ] Residual risk and open account recovery cases handled.
- [ ] Postmortem and follow-up actions have owners, due dates, and acceptance criteria.
- [ ] Break-glass runbooks updated from lessons learned.

## 27. Self-Check Questions

1. Why does an MFA outage not automatically justify disabling MFA broadly?
2. When is a break-glass path considered independent?
3. Why should requesters and approvers be separated?
4. What metadata must appear in an emergency access record?
5. What must be done if an emergency credential is suspected exposed?
6. Why evaluate authentication success and security signals in parallel?
7. When can MFA be considered recovered?
8. Why verify revocation after the primary path returns?

## 28. Desired Outcomes

A solid response process achieves two goals simultaneously: restoring essential operations and maintaining security controls. Emergency access must be pre-prepared, independent of failing dependencies, scoped by person and target, approved, time-bound, monitored, and audited. Once normal MFA recovers, all temporary privileges must be revoked and verified. Every exception, unknown, and residual risk needs an owner and evidence for follow-up.
