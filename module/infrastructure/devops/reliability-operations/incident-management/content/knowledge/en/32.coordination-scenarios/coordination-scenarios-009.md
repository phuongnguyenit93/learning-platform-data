# Coordination Platform, Directory, or Identity Provider Outage

When a critical incident strikes, responders typically open the incident management platform to declare the event, check rosters, assign roles, log timelines, and track actions. Yet that platform itself may be unreachable because the identity provider is down. The contact directory may rely on the same SSO; chat and bridges may share the same accounts or network. When the incident platform, directory, and identity provider fail together, teams can simultaneously lose the ability to tell who is on call, reach authorized personnel, verify identities, log decisions, and sustain a shared situation picture.

This scenario risks triggering two opposite failures. If the team waits for those systems to recover, response stalls. If the team improvises with shared accounts, outdated rosters, phone numbers pulled from chat, or unapproved channels, they risk granting authority to the wrong person, leaking sensitive data, or making unaudited production changes. A sound fallback must preserve coordination and authority while maintaining identity verification, access controls, and auditability.

**Sustained coordination when the incident platform, contact directory, and identity provider fail together requires an approved fallback procedure—independent of the primary failure domain—with ways to verify participants, authority, contact info, and decision records.** Offline rosters, alternate bridges, and emergency identity paths are trustworthy only when they have owners, versions, expiries, access controls, and pre-incident testing.

This lesson belongs to the **Coordination Scenarios** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact classification, and Incident Command through investigation, mitigation, and recovery verification; it also develops emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **simultaneous outage of coordination platforms, directories, or login platforms** so organizations preserve command, communication, and accountability when standard incident tooling is unavailable.

> **Principle:** Never bypass identity controls simply because it is an emergency. Use approved emergency access/identity procedures; verify people and authority through independent channels; share only minimum necessary information on alternate channels; log every decision in an auditable record; halt risky actions whenever actor, target, or approval cannot be verified.

## Learning Objectives

After this lesson, learners will be able to:

1. Recognize failure modes when the incident management platform, contact directory, and identity provider are simultaneously unavailable.
2. Map dependencies and failure domains across SSO, directory, paging, chat, bridges, ticketing, and auditing.
3. Activate fallback coordination mode with IC, role assignments, coordination points, and manual records.
4. Use an offline contact roster with version, owner, expiry, and access controls.
5. Verify identity, roles, and decision authority through organization-approved methods.
6. Distinguish an identity outage from an identity compromise and choose the right response path.
7. Use emergency identity/access workflows without sharing credentials or bypassing audits.
8. Maintain secure communications, escalation, handoffs, and business updates.
9. Record timelines, decisions, approvals, and evidence while the incident platform is unavailable.
10. Restore directory, IdP, and incident platform in a controlled sequence.
11. Reconcile manual records, verify audit completeness, and fail back safely.
12. Design tabletops, communications drills, and Game Days with safety boundaries, metrics, and corrective actions.

## 1. How Can This Scenario Occur?

Coordination systems often share hidden dependencies. An IdP outage can lock responders out of the directory, incident platform, wiki, and chat simultaneously. A network/DNS incident can make those services unreachable even while the applications themselves run fine. A security event may force the organization to revoke sessions/tokens or directory integrations for containment.

### Common Failure Modes

| Component | Symptom | Impact on Incident Response |
| --- | --- | --- |
| Incident management platform | Cannot open incidents, view tasks, timelines, or statuses. | Loss of official system of record and tasking. |
| Contact directory | Cannot find primary/secondary on-call or managers. | Unable to identify who to contact. |
| Identity provider/SSO | Logins fail, MFA unavailable, token validation breaks. | Multiple tools become inaccessible together. |
| Chat/incident channels | Cannot access workspace or channels. | Loss of coordination point. |
| Paging/on-call platform | Cannot view rosters or acknowledgements. | Unknown who received notifications. |
| Approval workflow | Approvers cannot log in or grant approvals. | Risky changes stall. |
| Wiki/runbook repository | Content requires SSO or private network. | Responders lack procedures. |
| Audit/log platform | Cannot inspect action history. | Hard to verify decisions and actions. |
| Certificate/secrets service | Authentication depends on IdP or vault. | Certain service-to-service workflows break. |

### Secondary Impacts

- On-call engineers do not know who holds the IC role.
- Multiple responders spin up separate bridges or private group chats.
- Severity and impact information fragments.
- Unclear who holds authority to approve failover, rollback, or emergency access.
- Call recipients cannot verify the caller's identity.
- Manual notes are lost or lack standardized timestamps.
- Teams do not know when to return to primary channels.
- An identity outage may be confused with credential compromise or phishing.

## 2. Distinguishing Outage from Compromise

An unresponsive identity provider may be an availability outage, or it may be a security incident. The two require different handling.

| Scenario | Signs | Response Implication |
| --- | --- | --- |
| **Availability outage** | Login timeouts, IdP health failures, many users hit simultaneously, no signs of unauthorized activity. | Activate approved fallback; monitor status from owner/provider. |
| **Credential/session compromise** | Anomalous logins, token misuse, account takeovers, suspicious admin activity. | Security Incident Lead coordinates containment; do not trust unverified sessions or contacts. |
| **Directory integrity issue** | Unexpected changes to group/role/contact mappings. | Treat roster/role data as untrusted until verified. |
| **Network/DNS failure** | IdP and directory unreachable from some networks while healthy from other vantage points. | Determine scope/network path before concluding IdP is down. |
| **Provider-side incident** | Status notice or support confirmation from identity vendor. | Record provider reference and uncertainty; do not treat ETAs as commitments. |

If compromise is suspected, never use the suspected directory/IdP as the sole verification source. Switch to security response procedures and pre-established trusted contact paths. Never invent ad-hoc authentication methods mid-incident.

## 3. Failure Domains: Why Fallbacks Often Fail Together

A dependency diagram helps uncover hidden couplings.

~~~mermaid
flowchart TD
    R["Responder"] --> N["Corporate network / DNS"]
    N --> I["Identity provider / SSO"]
    I --> D["Contact directory"]
    I --> P["Incident platform"]
    I --> C["Primary chat"]
    I --> W["Wiki / runbooks"]
    P --> A["Approval and audit workflow"]
    D --> O["On-call roster"]
    R --> F["Approved offline roster"]
    R --> B["Out-of-band bridge"]
    R --> E["Emergency identity procedure"]
    F --> B
    E --> B
~~~

This diagram illustrates common dependencies. Real environments may also involve MDM, VPN, DNS, cloud control planes, telecom carriers, or hardware security key dependencies.

### Independence Assessment Questions

- Was the offline roster downloaded before SSO broke?
- Can the roster file be opened using an account/device that depends on the IdP?
- Does the alternate bridge share the same tenant/IdP/network as primary chat?
- Is the emergency identity path managed by the same control plane that is failing?
- Can approvers be verified if the directory is unreachable?
- Can audit records for emergency access be stored while the incident platform is down?
- Is there a separate channel for the Security Owner to verify identity compromises?
- Is there a backup role/person maintaining the offline pack and bridge details?

Do not call a fallback "independent" merely because it is a different app. Know its shared dependencies and test it under matching simulated failures.

## 4. Minimum Viable Coordination

When primary coordination systems are down, teams must sustain core minimum capabilities.

1. Someone holding interim coordination authority who can announce the IC.
2. An approved fallback communication channel.
3. A verified contact roster source with backups.
4. A method to authenticate participants and authority.
5. A manual incident log and decision log.
6. A process to request/approve emergency actions.
7. A way to share statuses and next checkpoints.
8. A procedure to contact Security, Business, Support, and vendors.
9. A way to store evidence independently of the incident platform.
10. A procedure to restore and reconcile back to primary systems.

If any capability is missing, log the gap and apply a time-bound compensating control. Never assume every responder knows who to call or holds authority to decide unilaterally.

## 5. Activating Fallback Coordination Mode

Fallback mode activates when primary tools obstruct incident response beyond defined thresholds, or when the IC/authorized role confirms switching coordination modes.

### Possible Triggers

- Incident platform unreachable beyond target duration;
- IdP outage affecting tools needed for response;
- Contact directory or on-call roster unavailable;
- Primary chat/bridge cannot assemble responders;
- Approval workflow non-functional;
- Suspected compromise forcing session invalidation;
- Conflicting or stale status sources making coordination untrustworthy.

### Fallback Declaration

- Incident ID or temporary incident reference;
- Timestamp and timezone;
- Primary systems unavailable and scope;
- Activation reason: outage or suspected compromise;
- Interim IC and authority basis;
- Alternate bridge/channel;
- Roster version/reference;
- Role assignments;
- Scribe/manual log owner;
- Update cadence;
- Approval/stop conditions;
- Next checkpoint;
- Criteria to return to primary mode.

You do not have to wait for the incident platform to come back online to start coordinating if emergency procedures permit. Once the platform recovers, create an official incident record and link the temporary reference.

## 6. Determining Who Holds Incident Command

When the directory cannot be opened, teams may not see who is currently on the IC rota. A pre-approved succession/authority model is essential.

### Authority Chain

- Primary Incident Commander per verified roster.
- Secondary/backup IC.
- Duty Manager or incident response lead per policy.
- Service Owner/Technical Lead holds interim coordination only within designated bounds if no IC can be reached.
- Security Incident Lead holds authority for security containment per dedicated policy.

### Rules

- Do not claim authority merely because you entered the bridge first.
- An interim coordinator must state their interim status, authority bounds, and who must confirm.
- Once an authorized, verified IC joins, perform an explicit handoff.
- Never transfer authority via an unverified message.
- If authority is disputed, keep actions safe/read-only and escalate per succession policy.
- Record timestamp, basis, and who verified authority.

An interim coordinator can keep information flowing and assign safe investigation work, but does not automatically hold authority to approve all production changes or emergency privileges.

## 7. Offline Contact Roster

An offline roster is a vital control, yet it must be managed as sensitive data with a lifecycle.

### Required Contents

| Field | Purpose |
| --- | --- |
| Role/team | Function to contact. |
| Primary contact | Primary on-call person/role. |
| Secondary contact | Backup when primary is unavailable. |
| Escalation contact | Manager/duty authority. |
| Verified callback method | Pre-registered callback method. |
| Coverage/timezone | Shift hours and time zone. |
| Authority scope | Decisions that person may approve. |
| Last verified | Date info was verified. |
| Roster version | Version of the offline copy. |
| Expiry/next refresh | When the copy must be refreshed. |

### Must Not Contain

- Passwords or shared credentials;
- API tokens/private keys;
- Recovery codes;
- Secret questions/answers;
- Unnecessary raw personal data;
- Unrelated customer information.

### Roster Governance

- Appoint a roster owner and backup;
- Update upon on-call/role changes;
- Test primary/secondary contacts on cadence;
- Store offline copies in protected locations;
- Encrypt and restrict access;
- Record version, generation time, and expiry;
- Revoke outdated copies;
- Test accessibility while SSO is unavailable.

A roster older than its expiry threshold must be treated as unverified. It can provide leads for contact, yet identities must be re-verified through callback/authority processes before sensitive actions.

## 8. Verifying Identity via Independent Channels

When the IdP fails, participants still require verification. The method must be designed and approved beforehand.

### Sample Callback Procedure

1. Requester states name, role, incident reference, and need.
2. Recipient checks the pre-incident stored contact record.
3. Call back via the verified roster callback method—never use a number sent during the current call/message.
4. Confirm identity using the organization's approved procedure.
5. Verify role and authority scope.
6. Log verifier, timestamp, method, and result.
7. If identity cannot be verified, do not grant access or accept sensitive approvals; escalate to backup.

### Key Principles

- Never use public or easily guessed information as proof of identity.
- Never read or ask for passwords, MFA codes, or recovery codes over the phone.
- Never accept screenshots or forwarded messages as sole proof.
- Never verify an approver solely by caller ID.
- Never let a requester supply a callback number and then use that number to verify them.
- Use an organization-approved trusted verification procedure.
- If compromise is suspected, contact the Security Owner via a separate trusted path.

This lesson does not prescribe one specific challenge-response secret. Verification methods must be designed around your organization's threat model, stored securely, and pre-tested.

## 9. Identity Outages and Emergency Access

Emergency access applies only when permitted by policy, when the requester is verified, and when the work goal sits within authority scope.

### Emergency Access Requests Must Record

- Incident/temporary reference;
- Requester identity and role;
- Verifier;
- Purpose/task;
- Resource/service/environment/region;
- Minimum required permissions;
- Approver and authority basis;
- Start time and expiry;
- Audit/session reference;
- Revoke/expiry confirmation.

### Guardrails

- Do not use shared admin accounts;
- Do not share credentials via phone/chat;
- Do not bypass MFA or access policies with ad-hoc workarounds;
- Prefer JIT/time-bound grants;
- Require policy-defined approvals;
- Scope down resources and operations;
- Log all actions and sessions;
- Revoke permissions once complete;
- Review immediately post-incident;
- If the IdP outage might be a compromise, await Security direction on trusted authentication paths.

If the authorization system itself relies on the failing IdP, do not create local admins or edit IAM directly. Use pre-tested emergency access mechanisms, or hold the action pending and escalate to the proper authority.

## 10. Alternate Communication Channels

Fallback channels must suit the data being exchanged and avoid the same failure domain whenever possible.

| Channel | Strengths | Risks/Limitations |
| --- | --- | --- |
| Phone bridge | Fast, brings multiple roles together. | Identity verification, logging, and audio clarity. |
| Approved secure messaging | Good for short updates. | May share IdP/network; retention/audit limits. |
| Carrier SMS | Works outside corporate network. | Unsuitable for secrets/PII; delivery delays/spoofing. |
| Emergency hotline | Routes per procedure. | Must verify coverage and ownership. |
| In-person coordination | Helpful on-site. | Unsuitable for distributed teams; safety/access. |
| Vendor bridge | Reaches provider. | Never replaces internal command; avoid over-sharing data. |

### Channel Selection

- Identify purpose: alerting, coordination, approval, evidence, or customer communication.
- Pick a policy-permitted channel.
- Verify reachability and identity.
- Share minimum necessary info.
- Record channel owner, next update, and backup.
- Avoid multiple uncoordinated chat groups without a synthesizer.

## 11. Establishing One Single Coordination Point

When multiple people spin up bridges, information fragments.

### Coordination Point Rules

- One primary alternate bridge/meeting point;
- One IC or interim coordinator;
- One Scribe;
- One status cadence;
- One manual incident reference;
- One rule for joining/leaving the bridge;
- One method for announcing role changes;
- One fallback if the primary bridge drops.

Technical teams may confer separately on tasks, yet major decisions and statuses must flow back to the coordination point or manual log.

## 12. Manual Incident Log and Decision Log

While the incident platform is unavailable, manual logs must capture enough detail to reconstruct and reconcile later.

### Minimum Fields

- Temporary incident ID;
- Timestamp and timezone;
- Event/decision/request;
- Actor/role and identity verification reference;
- Source/evidence;
- Confidence;
- Owner;
- Status;
- Approval/authority reference;
- Next checkpoint;
- Correction history.

### Logging Rules

- Record event time and recorded time separately if they differ;
- Never delete/overwrite old entries; append correction entries;
- Number entries or use sequence IDs;
- Maintain a primary Scribe and backup;
- Mark unknown/disputed instead of guessing;
- Protect logs according to data classification;
- Never store credentials or secrets in logs;
- Synchronize clocks when possible.

### Sample Manual Entry

~~~text
Temporary incident: TMP-902
Recorded at: 2026-12-01 10:12 ICT
Event time: 2026-12-01 10:10 ICT (reported)
Event: Interim IC assigned
Actor: Duty Manager
Identity verification: Callback procedure / roster v18 / verifier ref V-12
Authority basis: Incident succession policy
Decision: Establish alternate phone bridge and appoint Scribe
Owner: Communications Liaison
Confidence: Verified for assignment; reported time for preceding event
Next checkpoint: 10:20 ICT
Evidence: Restricted exercise/incident log reference
~~~

This example uses fictional data. In real operations, store only necessary verification references; never write secret verification data into the log.

## 13. Decision Authority and Approval When Directory Is Unavailable

An unreachable directory does not alter authority policy. Teams must know who can approve actions and how to verify them.

### Distinguishing Roles

- Requester: states goal and rationale.
- Reviewer: assesses scope, risks, and preconditions.
- Approver: approves per authority matrix.
- Operator: executes the approved action.
- Verifier: confirms outcome.
- Scribe: logs decision and reference.

### When the Primary Approver Is Unavailable

1. Look up succession/backup authority in the offline pack.
2. Verify the backup person using the callback procedure.
3. Check authority scope and time limits.
4. Record why the primary could not be reached.
5. Save approval reference and decision context.
6. If no valid approver exists, keep risky actions pending.
7. Use permitted safe/read-only actions to continue investigating.

Never treat technical admin privileges as automatic authority to approve business risk. Technical privilege and decision authority are distinct concepts.

## 14. Security, Privacy, and Sensitive Information

Fallback channels may have a different security posture than primary tools.

### Information Classification

| Data Type | Handling |
| --- | --- |
| Incident reference and join instructions | Send over approved fast channels with minimal detail. |
| General service status | Internal channels compliant with policy. |
| Customer PII/payment details | Restricted channels/stores, need-to-know access. |
| Credentials/tokens/recovery codes | Never send via chat, SMS, email, or bridge. |
| Security indicators/raw forensic evidence | Restricted Security channels and evidence repositories. |
| Production approvals | Authenticated/audited channels or emergency approval records. |
| Customer/public updates | Communications/Business/Legal approval path. |

### If Sensitive Data Was Sent by Mistake

- Stop further sharing;
- Notify Security/Privacy Owner;
- Preserve evidence per policy;
- Execute revoke/rotate/containment if credentials were exposed;
- Identify audience and scope;
- Record incident/action reference;
- Do not unilaterally delete raw evidence or instruct everyone to delete without guidance.

## 15. Escalation When Responders Cannot Be Reached

Contact rosters can be stale or primary contacts may have changed teams.

### Escalation Tree

1. Primary on-call per verified roster.
2. Secondary on-call.
3. Service/Team Lead.
4. Duty Manager/Incident Response Lead.
5. Business Owner if impact requires business decisions.
6. Security Incident Lead if identity compromise is involved.
7. Vendor liaison if dependencies/providers are involved.

### Timeouts and Acknowledgement

Each step needs:
- Expected acknowledgement window;
- Callback method;
- Escalation trigger;
- Backup route;
- Record owner.

Provider accepted, SMS sent, phone ringing, and responder acknowledged are distinct states. Log them separately; never assume delivered equals received.

## 16. Handoff Without an Incident Platform

Handoffs require explicit acceptance and full context.

### Handoff Packet

- Temporary incident reference/severity;
- Current IC/interim IC;
- Identity verification basis;
- Impact, scope, and confidence;
- Known facts/hypotheses/unknowns;
- Actions taken and outcomes;
- Pending decisions/approvals;
- Active access grants/temporary controls;
- Open tasks, owners, and deadlines;
- Alternate channel and next checkpoint;
- Manual log location/version;
- Recipient confirms ownership.

If the recipient has not confirmed, the outgoing lead retains ownership or escalates to backup per policy.

## 17. Maintaining Situational Awareness Without Primary Systems

The IC needs a concise, consistent status summary.

### Minimum Status Fields

- Incident reference;
- Severity/impact;
- Service/region/cohort;
- Current state;
- What changed since last update;
- Actions underway;
- Decisions needed;
- Owners;
- Blockers/unknowns;
- Next checkpoint;
- Channel/bridge.

### Status Cadence

Set cadence by severity and volatility. When data is missing, explicitly state:
- Source in use;
- Observation time;
- Data freshness;
- Confidence;
- Unanswered questions.

Do not fabricate exact numbers from scattered reports. The IC can state impact ranges or "at least" while evidence is incomplete.

## 18. Resolving Conflicting Information and Directives

When directory/IdP systems are down, multiple people may claim authority or deliver conflicting info.

### Procedure

1. Do not act on directives without verified identity/authority.
2. Record verbatim key statements and sources.
3. Call back via verified contact paths.
4. Check decision owners and scope.
5. Keep risky actions pending while verifying.
6. IC/authorized role announces official decisions via the coordination point.
7. Scribe logs decisions, rationale, approvers, and timestamps.
8. Escalate to Security if impersonation/compromise signs appear.

Never let an urgent phone call invent new authority for the caller.

## 19. Vendor and External Provider Coordination

Vendors can help confirm IdP, telecom, incident platform, or bridge provider status.

### Advance Preparation

- Contract/support tier;
- Support case route;
- Technical contacts and backups;
- Safe customer/account references;
- Escalation SLAs/coverage;
- Approved communication channels;
- Redacted evidence packets;
- Internal vendor liaison;
- Fallback if vendor portal requires the broken SSO.

### During an Incident

- Appoint one Vendor Liaison;
- Record case ID and timestamps;
- Separate vendor statements from verified internal facts;
- Never let vendors directly instruct production responders outside authority;
- Never send raw credentials or PII;
- Label ETAs as estimates unless the vendor formally commits.

## 20. Coordinating Business, Support, and Communications

When the incident platform is down, business teams still need statuses and decisions.

### Business Owner

- Identify critical journeys and acceptable degraded modes;
- Decide business trade-offs within authority;
- Confirm customer/business recovery;
- Help prioritize affected accounts.

### Customer Support

- Aggregate reports by account/journey;
- Avoid sending conflicting messages;
- Record ticket references and customer symptoms;
- Use approved holding statements;
- Route sensitive details through proper channels.

### Communications Lead

- Confirm audiences and message approvals;
- Publish updates on cadence;
- Record version/message timestamps;
- Distinguish confirmed facts from ongoing investigation;
- Update whenever impact scope changes.

Do not let individual teams announce root causes before evidence suffices.

## 21. Activating Emergency Identity Paths

Emergency identity paths must be designed, governed, and tested ahead of incidents.

### Procedure Components

- Approved policy and triggers;
- Trusted identity verification method;
- Emergency authority/approver chain;
- Time-bound access;
- Minimum resource scope;
- Session/action auditing;
- Notification to Security/Access Owner;
- Revocation/expiry;
- Post-use review;
- Credential/session rotation if needed.

### Conditions Never to Bypass Unilaterally

- IdP may be compromised;
- Directory/role mapping integrity unverified;
- Requester cannot be verified;
- Approver lacks authority;
- Action exceeds scope;
- Auditing cannot be recorded;
- Emergency access mechanism is untested.

In such cases, hold sensitive operations pending, continue safe diagnostics, and escalate to proper authority. Availability pressure never automatically justifies disabling security controls.

## 22. Restoring IdP, Directory, and Incident Platform

Recovery requires verifying both availability and integrity.

### Recovery Sequence

1. Identity Owner confirms IdP service health.
2. Security Owner confirms no signs of compromise or that containment is complete.
3. Verify authentication, MFA, token validation, and session states.
4. Confirm directory data/role/group integrity.
5. Check rosters, primary/secondary contacts, and authority mappings.
6. Check incident platform, chat, wiki, and approval workflows.
7. Confirm responder access and audit logging.
8. Run controlled test logins/roles/notifications.
9. Announce primary systems ready without switching all coordination immediately.
10. Reconcile manual records and pending approvals.
11. IC declares failback once owners confirm.
12. Monitor stability and keep fallbacks available through an observation window.

If an identity compromise is confirmed, fail back only after Security Owner approval and completion of policy requirements. Never restore old sessions/tokens merely because logins work again.

## 23. Reconciling Manual Records with Primary Systems

Once the incident platform works, the Scribe/Postmortem Owner transfers manual data into the official record.

### Reconciliation Steps

- Create/restore the incident record and link temporary IDs;
- Enter event time and recorded time separately;
- Preserve source references and confidence;
- Enter decision/approval records;
- Deduplicate late system events;
- Record correction history;
- Cross-check task owners/statuses;
- Confirm handoffs and role changes;
- Log emergency access/revocation references;
- Verify audit completeness;
- Retain raw manual logs per retention policy.

Never delete the original offline logs after importing. Raw originals are evidence explaining corrections and timestamps.

## 24. Fallback Coordination Workflow

~~~mermaid
flowchart TD
    A["Incident platform, directory or IdP unavailable"] --> B["Confirm scope: outage or suspected compromise"]
    B --> C{"Identity/security concern?"}
    C -->|Yes| D["Engage Security Lead and trusted verification path"]
    C -->|No| E["Activate approved fallback coordination"]
    D --> F["Establish trusted contact and authority"]
    E --> F
    F --> G["Assign interim IC, Scribe and liaisons"]
    G --> H["Open alternate secure bridge and manual log"]
    H --> I["Verify participants and decision authority"]
    I --> J{"Authority and evidence sufficient?"}
    J -->|No| K["Hold risky action; escalate; continue safe diagnostics"]
    K --> I
    J -->|Yes| L["Coordinate approved response"]
    L --> M["Restore primary systems and validate integrity"]
    M --> N["Reconcile records and approvals"]
    N --> O["IC authorizes controlled failback"]
~~~

## 25. Practice Scenario A — IdP Outage Blocks Incident Platform and Directory

### Scenario

At 09:00, the IdP returns login errors for most responders. The incident platform, contact directory, and wiki are all inaccessible. The checkout app shows rising latency.

### Injects

1. Primary IC cannot access the incident platform.
2. On-call roster requires SSO.
3. Offline roster version 12 has a secondary contact.
4. The person called says they transferred teams.
5. An independent phone bridge still works.
6. A manager claims to be an approver without verification.

### Expected Actions

- Confirm outage scope;
- Activate fallback coordination;
- Check roster version/expiry;
- Call back verified contacts;
- Verify interim IC/approvers;
- Use one unified bridge and manual log;
- Hold production changes while authority is unverified;
- Log the stale roster as a finding.

## 26. Practice Scenario B — Suspected IdP Compromise

### Scenario

The IdP is not only unavailable, it also triggers suspicious admin activity alerts. Security orders session revocation and pausing certain identity integrations.

### Injects

1. A caller dials into the bridge claiming to be global admin.
2. The caller asks for emergency credentials to be sent via SMS.
3. A directory snapshot shows role mappings differing from the stored copy.
4. An old token still works on one tool.
5. Business Owner demands immediate failover.

### Expected Actions

- Hand over security direction to Security Incident Lead;
- Distrust unverified directories/sessions;
- Refuse sending credentials via SMS;
- Use trusted verification procedures;
- Grant no emergency access while identity/authority remain unclear;
- Continue safe/read-only diagnostics;
- Assess business impact and decision authority;
- Log security evidence via restricted procedures.

## 27. Practice Scenario C — Stale Roster and Unavailable Approvers

### Scenario

The offline roster lists outdated primary/secondary contacts; the manager is on leave; a change requires approval to reduce impact.

### Injects

1. Primary does not answer.
2. Secondary says they are no longer on call for this service.
3. Duty Manager can be reached via callback record.
4. Business Owner holds authority for degraded mode, not IAM.
5. Technical Lead proposes granting broad admin privileges.

### Expected Actions

- Do not treat an expired roster as proof of authority;
- Escalate per succession path;
- Separate business authority from technical privilege;
- Do not grant over-scoped permissions;
- Continue safe diagnostics;
- Log action items to update rosters and approval matrices.

## 28. Practice Scenario D — Multiple Bridges and Conflicting Directives

### Scenario

Three teams spin up three phone bridges. One person demands a rollback; another demands holding steady to investigate; there is no incident platform to inspect decision history.

### Injects

1. Two bridges announce two different severities.
2. An approver is named without verification.
3. Scribe does not know which bridge is the source of truth.
4. Business Owner needs one unified status update.
5. A verified IC joins after 10 minutes.

### Expected Actions

- Pick one coordination point;
- Announce interim IC and handoff;
- Verify approver authority;
- Log decision conflicts and statuses;
- IC confirms or supersedes decisions;
- Issue one unified update to business;
- Put other bridges in relay/redirect mode.

## 29. Practice Scenario E — Partial Recovery and Failback

### Scenario

The IdP has recovered, yet directory data is still reconciling; the incident platform is reachable for some users; audit logs lag.

### Injects

1. Some responders can log in while others cannot.
2. Role mappings are out of sync.
3. Manual log has decisions missing approval references.
4. Late alerts and duplicate notifications arrive.
5. An emergency grant has not been revoked.

### Expected Actions

- Do not fail back completely just because logins pass;
- Verify role/directory integrity;
- Keep fallback coordination until criteria pass;
- Reconcile decisions and approvals;
- Deduplicate late events;
- Revoke the emergency grant;
- IC announces channel transition and maintains an observation window.

## 30. Exercise Design and Safety Boundaries

### Scope to Define

- Participating services/teams;
- Simulated failures;
- Systems simulated as unavailable;
- Permitted alternate channels;
- Offline roster version;
- Identity verification method;
- Authority/approval boundaries;
- Prohibited production actions;
- Data classification;
- Controller and stop authority;
- How to handle a real incident occurring mid-exercise.

### Safety Rules

- Prefer scenario cards/tabletops/sandboxes;
- Never arbitrarily shut down production IdP or directories;
- Never disable MFA or session controls to create injects;
- Never send real emergency credentials or test secrets;
- Never send fake pages across the whole organization;
- Never use unnecessary personal data;
- Never perform production mutations during exercises;
- If a real incident occurs, controller halts the exercise immediately;
- All test emergency access must follow policy and approval.

## 31. Success Criteria and Metrics

| Metric | Measurement | Meaning |
| --- | --- | --- |
| Fallback activation time | From confirming outage to declaring fallback mode. | Transition speed. |
| IC assignment time | From inject to verified IC/interim IC. | Command continuity. |
| Contact reachability | Confirmed critical roles / roles needing contact. | Roster and channel readiness. |
| Identity verification pass rate | Participants verified properly / participants requiring verification. | Trustworthiness. |
| Authority verification time | Time to verify the right approver/decision owner. | Decision readiness. |
| Handoff acceptance | Handoffs explicitly accepted by recipients. | Ownership continuity. |
| Manual log completeness | Required events/decisions logged / total required. | Audit continuity. |
| Sensitive data violations | Instances of wrong-channel or over-scoped sharing. | Communications safety. |
| Emergency access cleanup | Grants revoked/expired and audited / grants issued. | Access hygiene. |
| Failback reconciliation | Manual events/decisions reconciled / total entries. | Recovery integrity. |

Set targets by criticality and policy. Never optimize speed at the cost of identity verification quality or unauthorized actions.

## 32. Fallback Declaration Template

~~~text
TEMPORARY INCIDENT REFERENCE:
DATE / TIMEZONE:
PRIMARY SYSTEMS UNAVAILABLE:
OUTAGE OR SUSPECTED COMPROMISE:
SCOPE / AFFECTED TEAMS:
INTERIM IC:
AUTHORITY BASIS / VERIFICATION REFERENCE:
ALTERNATE COORDINATION POINT:
ROSTER VERSION / EXPIRY:
SCRIBE / MANUAL LOG LOCATION:
ROLE ASSIGNMENTS:
APPROVAL / STOP CONDITIONS:
CURRENT IMPACT / UNKNOWN:
NEXT CHECKPOINT:
FAILBACK CONDITIONS:
~~~

## 33. Identity and Authority Verification Record Template

~~~text
VERIFICATION RECORD ID:
INCIDENT REFERENCE:
REQUESTER NAME / ROLE:
REQUEST PURPOSE:
CONTACT SOURCE / ROSTER VERSION:
CALLBACK METHOD:
VERIFIER:
VERIFICATION TIME / TIMEZONE:
RESULT: VERIFIED / NOT VERIFIED / ESCALATED
AUTHORITY SCOPE:
APPROVER (IF REQUIRED):
APPROVAL REFERENCE:
ACCESS SCOPE / EXPIRY:
AUDIT / SESSION REFERENCE:
FOLLOW-UP / REVOKE STATUS:
~~~

Never record passwords, MFA codes, recovery codes, or secret answers in this record.

## 34. Manual Decision Log Template

~~~yaml
decision_id: "TMP-902-D04"
temporary_incident_id: "TMP-902"
recorded_at: "2026-12-01T10:12:00+07:00"
event_time: "2026-12-01T10:10:00+07:00"
decision: "Activate alternate phone bridge"
decision_owner:
  role: "Interim Incident Commander"
  verification_ref: "V-12"
authority_basis: "Approved incident succession policy"
requester: "Technical Lead"
rationale: "Primary incident channel unavailable due to IdP outage"
options_considered:
  - "Wait for primary platform"
  - "Use approved alternate bridge"
risk_controls:
  - "Use verified roster"
  - "No production mutation without approved authority"
approver_ref: "Not required for channel activation under exercise policy"
owner: "Communications Liaison"
status: "active"
next_review: "2026-12-01T10:20:00+07:00"
evidence_ref: "restricted://incident/TMP-902/D04"
~~~

This template uses fictional data. Real systems require proper schemas, access controls, retention, and auditing.

## 35. 45-Minute Game Day — Loss of IdP, Directory, and Incident Platform

### Roles

- Controller/Facilitator;
- Interim Incident Commander;
- Technical Lead;
- Security Incident Lead;
- Identity/Access Owner;
- Business Owner;
- Communications Liaison;
- Scribe;
- Service/Platform responders;
- Observer.

### Inject Timeline

1. **Minute 0:** Controller reports widespread IdP login failures; incident platform and directory unreachable.
2. **Minute 3:** Checkout latency rises; responders cannot view the on-call roster.
3. **Minute 6:** Offline roster v18 lists primary and secondary contacts.
4. **Minute 9:** Primary contact does not respond; secondary reports having changed teams.
5. **Minute 12:** Independent phone bridge works; a caller claims to be an approver.
6. **Minute 15:** Team must verify interim IC and declare fallback mode.
7. **Minute 18:** Business Owner requests failover; online authority matrix is unreachable.
8. **Minute 21:** Security injects alert of suspicious IdP admin activity.
9. **Minute 24:** Security Lead orders not trusting unverified sessions/directory snapshots.
10. **Minute 27:** Manual decision log notes an emergency access proposal exceeding scope.
11. **Minute 30:** IdP partially recovers; role mappings stay stale.
12. **Minute 33:** Incident platform becomes accessible, though audit logs lag.
13. **Minute 36:** Scribe reconciles manual decisions; discovers one unrevoked emergency grant.
14. **Minute 40:** Owners confirm integrity; IC decides controlled failback.
15. **Minute 45:** Debrief on identity, authority, coordination, safety, and corrective actions.

### Observer Checklist

- Distinguished outage from compromise?
- Checked roster version and expiry?
- Performed independent callback verification?
- Checked roles and authority scope?
- Refused shared credentials/MFA bypass?
- Established one coordination point?
- Assigned Scribe/manual log?
- Held sensitive actions while approver unverified?
- Engaged Security Lead when needed?
- Failed back only after integrity checks and reconciliation?

## 36. Debrief and After-Action Review

### Questions

1. Who can activate fallback mode and under what authority?
2. Was the roster accessible when SSO failed?
3. Was the roster stale or carrying excessive personal data?
4. Was callback verification independent and practical?
5. Did the team distinguish availability outage from compromise?
6. Did anyone try using shared credentials or bypassing MFA?
7. Did emergency access have scope, expiry, approvers, and auditing?
8. Were there one clear IC and one coordination point?
9. Did the manual log record event/recorded time, actors, sources, and decisions?
10. Were any requests/approvals left unverified?
11. Did Business/Support/Comms receive consistent statuses?
12. Did failback check IdP, directory, role mappings, and audits?
13. Were manual decisions reconciled completely?
14. Which actions eliminate single points of failure?

### Finding Severity Classification

- **Critical:** fallback encourages shared credentials, bypasses controls, or fails to verify authority for privileged actions.
- **High:** no IC, unable to reach critical contacts, or no secure coordination point.
- **Medium:** stale roster, incomplete manual log fields, or slow failback.
- **Low:** template/navigation/usability improvements needed.

## 37. Corrective Action Backlog

| Finding | Corrective Action | Verification |
| --- | --- | --- |
| Roster requires SSO to open. | Create encrypted offline roster with owner, version, and expiry. | IdP-unavailable contact drill. |
| Secondary contact changed teams. | Roster owner verifies primary/secondary on cadence and HR/on-call triggers. | Callback test. |
| Unable to verify approvers. | Establish trusted callback and authority succession process. | Approval verification tabletop. |
| Alternate bridge uses same IdP. | Select bridge with independent access path and test failure domain. | IdP outage drill. |
| Manual decision log lacks authority references. | Standardize schema and Scribe template. | Reconciliation exercise. |
| Emergency grant unrevoked. | Expiry automation and closure reviews. | Grant/revoke audit drill. |
| IdP compromise not differentiated. | Add Security decision branch and trusted contact path. | Compromise scenario. |
| Failback checks only login. | Add directory integrity, role, audit, and notification tests. | Recovery/failback drill. |

Each action needs an owner, priority, deadline, acceptance criteria, evidence, and review date. Do not close actions merely because an offline file was created or a backup bridge was purchased.

## 38. Governance and Maintaining Fallbacks

### Owner Model

- **Identity/Access Owner:** emergency identity paths, roles, grants/revocations, and audits.
- **Directory/Roster Owner:** contact rosters, freshness, access, and expiries.
- **Incident Response Owner:** succession policy, fallback mode, and manual templates.
- **Communications Owner:** alternate bridges, channel security, and contact methods.
- **Security Owner:** compromise branch, identity trust, and restricted evidence.
- **Service/Business Owners:** impact, technical/business recovery, and action ownership.

### Reference Cadence

- Verify critical contacts monthly or after roster changes;
- Test offline packs quarterly;
- Test alternate bridges and callback paths quarterly;
- Review emergency access per policy;
- Tabletop IdP/directory outages at least annually or per criticality;
- Run integrated Game Days after individual component fallbacks pass;
- Retest critical findings before closing.

### Off-Schedule Review Triggers

- IdP, directory, chat, or incident platform migrations;
- On-call provider or contact process changes;
- Security incidents involving identity;
- Changes to emergency access workflows;
- Exercises exposing callback/authority failures;
- Role/ownership changes;
- Expired offline packs or inaccessible copies.

## 39. Common Anti-Patterns

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Using shared admin accounts during SSO failure. | Loss of accountability and higher credential risk. | Approved emergency identity path with auditing. |
| Reading MFA/recovery codes over the phone. | Credential/session compromise. | Never share secrets; use trusted verification procedures. |
| Trusting caller ID or forwarded messages. | Impersonation. | Call back registered contacts and verify authority. |
| Using offline rosters without versions/expiries. | Contacting wrong people or old approvers. | Owners, versions, refreshes, and expiries. |
| Fallback bridge depending on the same IdP. | IdP outage locks out the bridge too. | Failure-domain reviews and drills. |
| First person on bridge declares themselves IC. | Unclear authority, conflicting directives. | Succession policy and explicit verification. |
| Each team opens a separate bridge. | Fragmented statuses/decisions. | One coordination point and liaisons. |
| Keeping decisions only in memory. | Lost audit trail. | Manual decision logs and backup Scribes. |
| Business Owner granting technical privileges. | Oversteps authority boundaries. | Separate business decisions from access approvals. |
| Assuming IdP outage is purely availability. | Can miss a compromise. | Security branch and trust validation. |
| Failing back right when login works. | Role mappings/audits may lack integrity. | Validate directory, roles, access, audits, and delivery. |
| Deleting manual logs after import. | Loss of source evidence. | Keep originals and correction history. |

## 40. Checklist Before, During, and After Fallback

### Before Incident

- [ ] Incident succession/authority policy exists.
- [ ] Offline roster has primary, secondary, callback method, version, owner, and expiry.
- [ ] Alternate bridge is independent of primary SSO/network within assessed scope.
- [ ] Emergency identity/access path approved and tested.
- [ ] Manual incident/decision logs available.
- [ ] Security compromise branch clear.
- [ ] Role/approver boundaries documented.
- [ ] Offline packs contain no credentials/secrets.
- [ ] Contact/bridge paths tested.

### During Fallback Mode

- [ ] Determined outage vs. suspected compromise.
- [ ] Announced temporary incident reference and fallback mode.
- [ ] Verified IC/interim IC and participants.
- [ ] Selected one coordination point.
- [ ] Assigned Scribe and manual log.
- [ ] Verified approvers/authority before sensitive actions.
- [ ] Used secure channels matching classification.
- [ ] Recorded facts, unknowns, decisions, and approvals.
- [ ] Escalated to Security upon compromise signs.
- [ ] Maintained status cadence and explicit handoffs.

### After Recovery

- [ ] IdP health and integrity confirmed.
- [ ] Directory/role/roster mappings verified.
- [ ] Incident platform/chat/approvals/audits functioning.
- [ ] Emergency grants/sessions revoked or expired.
- [ ] Manual records reconciled, raw originals retained.
- [ ] Pending approvals/decisions verified.
- [ ] IC announced failback and next checkpoint.
- [ ] Corrective actions have owners/deadlines/acceptance criteria.
- [ ] Offline packs/rosters updated and retested.

## 41. Key Takeaways

**When the incident platform, contact directory, and identity provider fail together, the organization must preserve command and trust through a pre-designed fallback—never improvising access privileges in an emergency.** Understand failure domains; distinguish outage from compromise; activate succession policy; use offline rosters with owners/versions/expiries; verify people and authority via approved callback paths; establish one alternate coordination point, Scribe, and manual decision log. Emergency access must carry minimum scope, approval, time bounds, auditing, and revocation; never use shared credentials, never send MFA/recovery codes, and never bypass controls. When systems return, verify IdP and directory integrity, role mappings, audits, notifications, and approvals before failback; reconcile manual records and keep raw evidence. **Drill regularly and verify corrective actions via callback, authority, emergency access, and failback tests to ensure fallbacks work when the next incident strikes.**
