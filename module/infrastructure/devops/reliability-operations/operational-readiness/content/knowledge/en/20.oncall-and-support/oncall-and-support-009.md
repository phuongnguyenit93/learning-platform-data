# Verifying Contact Directories and Emergency Channels

When a production service suffers a critical incident, the on-call team must know whom to call, which channel to use, who holds decision authority, and how to communicate if primary channels fail. A stale directory can route calls to someone who left the team; an unmaintained schedule may have no active responder; a chat workspace tied to the broken system itself may vanish right when needed. In that state, the organization has an incident process on paper yet cannot assemble the right people to execute it.

An **operational contact directory** is a governed source of roles, teams, contacts, on-call schedules, communication methods, and escalation paths. An **emergency communication channel** is a prepared medium for alerting, coordinating, and confirming ownership during rapid-response events. Verifying directories and emergency channels means confirming details are accurate, recipients are reachable, channels work, access rights are valid, and backup paths are genuinely independent.

In an Operational Readiness Review (ORR), teams must prove the directory has an owner and authoritative data source; critical roles have backups; phone numbers, emails, schedules, and contact groups are verified; primary and backup channels have been tested; and update workflows handle personnel, schedule, vendor, or architectural changes. A static list of names in a document never proves incident reachability.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, verifying contact directories and emergency channels connects on-call ownership, incident response, business continuity, and service handover. The objective is enabling coordinators to assemble the right roles at the right moment over a working medium with verifiable confirmation.

## 1. Distinguishing Directories, Schedules, Escalation, and Channels

These components complement each other with distinct duties:

| Component | Question answered | Example |
|---|---|---|
| Contact directory | Who is the point of contact for a role or team? | Service owner, security lead, database team |
| On-call schedule | Who is on duty right now? | Primary and secondary rotation |
| Escalation policy | When do we move to the next tier? | Unacknowledged after target window |
| Communication channel | Which medium delivers the message? | Pager, phone, email, chat |
| Incident bridge | Where do responders coordinate live? | Conference bridge or war room |
| Emergency contact tree | Whom do we call next if the front line fails to respond? | Primary, backup, manager, incident commander |
| Business continuity contact list | Who decides and coordinates business continuity? | Business owner, continuity lead |
| Vendor support directory | Which contractual contact reaches the vendor? | Support portal, hotline, escalation manager |

The directory supplies endpoints. The schedule names the active holder. Escalation defines next steps on silence. Channels carry messages. Bridges host coordination. If any single link breaks, communication can stall even if everything else works.

Never use one shared email distribution list for everything. A team email works for daytime discussions but cannot guarantee someone reads it at 03:00. Urgent alerts must route to active schedules over acknowledgement-tracked channels.

## 2. Defining Directory Purpose and Scope

Before building a directory, identify the scenarios it serves and their urgency tiers.

Typical scope includes:

- Service owners and technical owners.
- Primary and secondary on-call responders.
- Incident commanders and deputies.
- Platform, network, database, storage, and cloud operations teams.
- Security operations and security incident leads.
- Business owners authorized to decide business trade-offs.
- Data owners or privacy contacts when data is affected.
- Communications/PR or customer support leads.
- Business continuity and disaster recovery coordinators.
- Vendor support, account managers, and escalation managers.
- Facilities, physical security, or telecom providers for site-dependent services.
- Legal, compliance, or regulator liaisons per approved workflows.

Not every incident requires every role. Directories must allow targeted selection by incident type, severity, service, and affected region. Blasting every contact indiscriminately creates noise, leaks restricted context, and slows coordination.

### Classifying Contacts by Purpose

| Contact category | Used when |
|---|---|
| Operational/on-call | Technical restoration and alert response |
| Incident leadership | Major incident coordination, prioritization, and decisions |
| Security response | Security investigation and containment |
| Business decision | Service degradation trade-offs, business priority, customer notices |
| Communications | Drafting and issuing internal/external messages |
| Continuity/DR | Activating business continuity or disaster recovery |
| Vendor/provider | Addressing third-party dependencies or managed platforms |
| Legal/compliance/privacy | Assessing regulatory obligations and reporting |
| Executive escalation | Decisions exceeding responder team authority |

## 3. Establishing Authoritative Data Sources

The directory needs an authoritative source of truth—such as a service catalog, HR system, on-call platform, CMDB, or designated contact management tool. Multiple tools may feed distinct fields, provided precedence is explicitly defined per field.

Examples:

| Data field | Designated authoritative source |
|---|---|
| Name and employment status | HR directory or identity directory |
| Team membership | Team directory or identity groups |
| Service owner | Service catalog |
| Primary/secondary on-call | On-call scheduling platform |
| Emergency hotlines | Access-controlled contact management system |
| Vendor support entitlements | Contract/vendor management records |
| Incident bridges | Incident management platform |
| Channel access permissions | Identity/group management |
| Business decision authority | Delegation of authority or continuity plan |

Never let each runbook maintain a separate manual copy of phone numbers and names. Documents should reference official records or sync via an owned mechanism with verification dates. Any offline copy requires version numbers, generation timestamps, and expiration dates.

### Authoritative Does Not Mean Single Monolith

Organizations often combine tools. What matters is specifying which source wins during conflicts, who resolves mismatches, and how syncing works. For example, the service catalog governs team ownership; the on-call platform governs active shift holders; HR confirms active status. Consolidated views must show source and last-sync timestamps.

## 4. Minimum Data Fields per Contact Record

Each record must carry enough context for responders to identify the role and make contact without guessing.

| Field | Purpose |
|---|---|
| Contact ID | Stable identifier for a person or contact endpoint |
| Display name | Readable label |
| Role | Role in incidents or operations |
| Team/organization | Responsible group |
| Service/scope | Covered service, region, or function |
| Primary method | Primary contact method |
| Secondary method | Backup contact method |
| On-call schedule | Linked schedule if applicable |
| Escalation target | Next-tier contact |
| Availability window | Support hours and time zone |
| Language/region | Regional communication support if needed |
| Authorization/authority | Scope of decisions or approvals |
| Manager/deputy | Alternate when unreachable |
| Source record | Authoritative source link |
| Last verified | Timestamp of latest verification |
| Verification owner | Person responsible for verification |
| Effective/expiry | Validity start and end timestamps |
| Status | Active, inactive, pending verification, or retired |

Avoid storing excessive personal data. Use contact IDs or role IDs in configs and logs; restrict personal names and phone numbers to authorized viewers.

## 5. Bind Directories to Roles, Not Just Individuals

People rotate across shifts, take leave, switch teams, or exit the company. Hardcoding personal names in runbooks causes immediate rot.

Prefer this model:

- Roles or teams act as stable identifiers.
- On-call schedules resolve who currently holds the role.
- Secondary or deputies supply immediate backup.
- Managers or incident commanders handle escalations.
- Directories hold verified contact endpoints.
- Runbooks specify required roles rather than relying on one individual.

For instance, a runbook should say “page Security Incident Lead via security on-call schedule” instead of listing an unbacked personal cell number. Where authority binds to a specific individual, designate an authorized deputy and handover workflow.

## 6. Separating Contact Points from Decision Authorities

Someone who answers a call may lack authority to approve actions. For example, a service desk agent answers initial calls yet cannot authorize prolonged downtime; a technical lead fixes systems yet cannot approve external customer statements.

Directories should distinguish:

- Information recipients.
- Action executors.
- Coordinators.
- Risk acceptors or approvers.
- Spokespeople authorized for external messaging.

When an incident commander is unreachable, the directory must show the deputy authorized to step in. When a business owner fails to reply, identify which escalation tier assumes decision rights per policy. Never let responders infer decision authority from job titles or tenure.

## 7. Designing an Emergency Contact Tree

An emergency contact tree specifies calling order and escalation criteria. Trees should follow role and severity, enforce retry caps, and stop once accountability is claimed.

Example:

~~~text
Major incident detected
        |
        v
Incident Commander / Primary On-call
        |
        +-- acknowledged? -- yes --> open incident bridge
        |                              |
        |                              v
        |                       assign technical leads
        |
        no
        |
        v
Secondary On-call
        |
        +-- acknowledged? -- yes --> take incident lead
        |
        no
        |
        v
Duty Manager / Escalation Manager
        |
        v
Executive / Business Continuity escalation
~~~

This diagram illustrates logic only. Exact timers, retry counts, channels, and takeover rights must be defined in the escalation policy. Avoid deep trees with excessive tiers that stall urgent mobilization.

### Conditions to Specify

- Which severity or trigger activates the contact tree?
- Who is authorized to initiate the tree?
- Is caller identity verification required?
- How long without acknowledgement before moving down the tree?
- How many retries per method?
- When to switch to the secondary method?
- When to invoke deputies or managers?
- Who holds authority to declare a major incident?
- Who halts or updates outreach once resolved?
- What happens if both primary and secondary go silent?

## 8. Defining Primary, Backup, and Out-of-Band Channels

A backup channel only helps if it survives the failure mode knocking out the primary channel.

Examples:

| Channel | Purpose | Limitations to evaluate |
|---|---|---|
| Pager/on-call app | Wake responders and track acknowledgements | May depend on Internet, push services, or identity providers |
| Mobile phone/voice call | Direct outreach for urgent response | Carrier coverage, roaming, battery, SIM, or network failures |
| SMS | Short message delivery to devices | Character limits, latency, unreliable delivery receipts |
| Email | Notifications and audit trail | Delays, spam filters, or mailbox outages |
| Chat collaboration | Team coordination and updates | Often shares SSO, DNS, or cloud tenant dependencies |
| Conference bridge | Multi-party live discussion | Requires working dial-in numbers and access codes |
| Out-of-band channel | Communication when primary IT systems fail | Requires separate device, list, and access management |
| Vendor hotline | Third-party platform support | May require contract IDs or support PINs |

Never treat two apps with different names as independent channels if they share one identity provider, carrier, or network path. Map failure domains across channels.

### Out-of-Band Communication

An out-of-band channel is prepared specifically for when main collaboration tools or core IT infrastructure fail. Examples include an independent phone hotline, an externally hosted bridge, dedicated backup devices, or verified direct-calling trees.

Out-of-band never means an unmanaged personal chat group. It still requires an owner, access rules, authentication, member lists, data classification rules, and regular testing.

## 9. Analyzing Channel Independence

To confirm a backup channel works during crisis, map dependencies per channel:

- Identity provider and SSO.
- DNS and certificates.
- Network paths and ISPs.
- Mobile carriers and roaming.
- Cloud regions or SaaS providers.
- Endpoint/device management.
- MFA methods and recovery workflows.
- Power supply and physical devices.
- Contact directories and sync jobs.
- Authorized operators.

For example, if chat, email, and the paging app share one SSO, an identity outage kills all three. A PSTN hotline is more independent yet still relies on mobile carriers and charged phones. Test out-of-band channels during simulated SSO or office-network outages to verify real independence.

## 10. Verifying Each Communication Method

Never rely solely on syntax checks or a “verified” badge in UI settings. Prove messages physically reach the right person and they know how to respond.

### Voice and SMS

- Verify international formatting and country/area codes.
- Place test calls or SMS during announced windows.
- Confirm the right person/role answered.
- Check voicemail behavior and alternate recipients.
- Verify reachability while roaming or after hours.
- Verify update processes when staff change phones or SIMs.
- Never transmit secrets or sensitive data inside SMS text.

### Email

- Send tests to mailboxes and distribution lists.
- Verify actual recipients and group memberships.
- Check spam/quarantine filters and forwarding rules.
- Confirm whether mailboxes are monitored after hours if used for incidents.
- Check for bounces, full quotas, and disabled accounts.
- Never rely on email alone for wake-up alerts.

### Pager/On-Call Applications

- Send test pages explicitly tagged as tests.
- Confirm devices receive push alerts and phone calls.
- Test acknowledgement and escalation timers.
- Verify live schedule, time zone, and handover behavior.
- Confirm backup recipients.
- Test fallback paths when push notifications are suppressed.

### Chat and Conference Bridges

- Check links, channel IDs, memberships, and permissions.
- Post test messages or host scheduled test bridges.
- Confirm responders can join from backup devices.
- Verify dial-in numbers, PINs, host privileges, and participant limits.
- Ensure the bridge does not depend on the very service being debugged if that creates a single point of failure.

## 11. Step-by-Step Contact Verification Process

A contact counts as verified only with evidence matching its intended purpose.

Reference process:

1. Pull records from authoritative sources.
2. Verify role, team, service scope, and manager/deputy.
3. Confirm active employment and account status.
4. Check on-call schedule and availability window.
5. Verify primary contact method.
6. Verify secondary contact method.
7. Execute pre-announced test or approved drill.
8. Log outcome: delivered, reached, acknowledged, or failed.
9. Record timestamp, tester, and evidence reference.
10. Fix bad records and require owner sign-off.
11. Mark verified, pending, or failed per criteria.
12. Schedule next re-verification by criticality.

Never mark verified simply because an email did not bounce. Mailbox delivery proves nothing about human attention. Critical contacts require confirmed human acknowledgement over an appropriate channel.

### Verification Statuses

| Status | Meaning |
|---|---|
| Verified | Confirmed right person/role and reachable method |
| Delivered only | Provider confirmed handoff; no human acknowledgement yet |
| Acknowledged | Recipient confirmed receipt and accountability |
| Pending | Verification incomplete |
| Failed | Wrong info, unreachable, or holder left role |
| Temporarily unavailable | Valid contact currently off-duty; use backup |
| Retired | Expired record retained solely for audit |

Never merge Delivered and Acknowledged. That distinction is crucial when measuring real incident mobilization capability.

## 12. Checking Primary, Secondary, and Coverage

Every critical role needs continuous coverage over time. Check:

- Primary on-call assigned across all supported hours.
- Secondary scheduled or covered by clear backup rules.
- Zero handover gaps between shifts.
- Correct time zone and holiday configurations.
- Assigned responders confirmed their shifts.
- Responders hold required devices and access rights.
- Managers and escalation contacts remain valid.
- Ad-hoc swap procedures exist.
- Coverage accounts for vacations, holidays, and off-hours.
- Takeover rules handle incidents spanning shifts.

A populated schedule does not guarantee responders can act. Verify they receive alerts, can enter bridges, and hold operational access. For approval roles, verify substitutes hold equivalent authority during handoffs.

## 13. Verifying Vendors and Third Parties

Production services often rely on cloud providers, ISPs, DNS hosts, payment processors, SaaS tools, or managed services. Vendor directories must reflect actual contracts and entitlements.

Include:

- Legal/vendor name and covered product/service.
- Contract ID or customer/account reference.
- Support entitlement and tier.
- Portal URL and authentication instructions.
- Hotline numbers and operating hours.
- Vendor severity definitions.
- Contractual SLAs/response targets.
- Support PINs or account verification tokens stored safely in vaults.
- Technical escalation manager.
- Account manager or service delivery contact.
- Major incident procedures and status pages.
- Fallback contacts when the vendor portal or SSO is unreachable.
- Last verification date and internal record owner.

Never write support PINs, passwords, or tokens into plain-text directories. Store references to secret vaults or controlled auth flows. Never assume “24x7 support” when contracts cover only select incident types or severities.

### Testing Vendor Escalation

- Open a test case if contract and vendor rules permit.
- Confirm account recognition.
- Verify severity escalation workflows.
- Verify hotline reachability after hours.
- Check fallback paths when the support portal is inaccessible.
- Log actual response times separately from contractual SLAs.
- Never file fake tickets that trigger real vendor incident mobilization.

## 14. Channels by Incident Severity

Each severity needs defined methods, recipients, and response expectations.

| Severity | Initial channel | Recipients | Action |
|---|---|---|---|
| Critical/major | Pager/voice call and incident bridge | Primary on-call, incident commander | Acknowledge, mobilize team, and coordinate |
| High | Pager or on-call app per policy | Service on-call and specialists | Investigate and respond within target |
| Warning | Team ops channel or ticket | Service operations | Monitor and resolve within support hours |
| Informational | Dashboard, digest, or email | Owning team | Review periodically |

This table is a sample. Severities, response targets, and channels follow organizational policy. Never route critical alerts solely to an unacknowledged chat room.

## 15. Caller Verification and Anti-Spoofing

During incidents, callers may ask for access, credential resets, or emergency config changes. Attackers can also impersonate vendors, staff, or executives to pressure responders.

Verification rules must enforce:

- Call back using internal directories or pre-registered numbers.
- Never trust caller ID on incoming calls.
- Never authenticate using shared secrets over chat.
- Use approved challenge/response or identity verification workflows.
- Enforce two-person confirmation for privileged emergency steps per policy.
- Check roles and rights inside the identity system.
- Log requester and approver.
- Escalate whenever contact details mismatch.

Never let emergency directories become a bypass around access controls. A call from a senior executive does not grant bypass authority over production safeguards.

## 16. Activating Emergency Channels

Runbooks must specify when emergency channels activate. Example triggers:

- Incident classified as major/critical.
- Primary collaboration tools unavailable.
- Identity provider or email outage.
- Threat to human safety or physical facilities.
- Multi-service outages requiring cross-team command.
- Security incidents requiring restricted coordination.
- Broad carrier, ISP, or cloud disruptions.

Activation procedure:

1. Authorized person declares emergency communication activation.
2. Select incident bridge or out-of-band channel per playbook.
3. Verify coordinator and participant identities.
4. Send initial notice with incident ID, severity, timestamp, and join instructions.
5. Contact primary and backup responders per contact tree.
6. Log acknowledgements and accountable owners.
7. Assign status update owner and cadence.
8. Enforce content, access, and sensitive-data controls.
9. Fail over to the next backup channel if the active one breaks.
10. When concluded, announce channel closure and archive audit records.

First messages must stay crisp, actionable, and free of unverified claims. Example: “INC-2041 / SEV1: Order API experiencing widespread errors. Incident bridge: [managed reference]. Primary service on-call acknowledge immediately; other teams await assignment from the incident commander.”

## 17. Managing Messaging Inside Emergency Channels

Emergency channels must support clear, disciplined communication.

Each update should specify:
- Incident ID and severity.
- Timestamp and time zone.
- Author and role.
- Verified status.
- Known impact.
- Decisions or next actions.
- Owner and next update deadline.
- Link to verified incident record or bridge.

Rules:
- Designate the incident commander or authorized person to issue official updates.
- Separate confirmed facts from hypotheses.
- Never post credentials, tokens, personal data, or unnecessary exploit details.
- Keep internal details off public channels.
- Log key decisions in the incident record.
- Maintain update cadence even when nothing changed.
- Move security incidents to restricted channels whenever audience limits apply.

Chat facilitates live coordination; the incident record remains the official home of status, decisions, and timelines.

## 18. Directory Security and Privacy

Directories often hold personal phone numbers, emails, shift schedules, roles, and escalation trees. Protect this data rigorously.

Controls:
- Limit directory details strictly to operational need-to-know.
- Separate view, edit, export, and admin privileges.
- Reference role/group IDs instead of personal numbers inside automation configs where possible.
- Never commit full contact lists into public repos or broadly accessible docs.
- Strip personal numbers from alert logs unless necessary.
- Keep credentials and support PINs out of directory records.
- Audit views and edits.
- Enforce retention and deletion/anonymization when staff leave.
- Encrypt offline copies and govern distribution.
- Never email full contact lists unencrypted.

### Emergency Offline Copies

An offline copy may be needed if identity, network, or directory systems go dark. It must:
- Contain only minimum fields needed for emergencies.
- Be encrypted at rest and in transit.
- Be restricted to authorized roles.
- Carry version, `created_at`, and `expiry`.
- Have an owner for issuance and revocation.
- Support urgent updates when numbers or holders change.
- Be tested to confirm it opens when primary systems are down.

Never rely on an old PDF downloaded months ago as your backup. Offline copies require version tracking and hard expiration dates.

## 19. Joiners, Movers, Leavers, and Shift Changes

Directories drift fastest during personnel churn. Tie updates directly to HR and operational workflows.

### Joiner
- Confirm role assignment.
- Provision access to on-call tools, bridges, and runbooks.
- Verify devices and contact endpoints.
- Train on acknowledgement/escalation workflows.
- Execute a test contact before adding to active rotation.

### Mover
- Update team, service scope, and authority.
- Remove old roles once duties end.
- Grant new roles per approval.
- Check on-call schedules and escalation trees.
- Hand over open incidents and access grants.

### Leaver
- Remove from rotations and contact groups.
- Revoke access tokens, app sessions, and managed devices.
- Transfer ownership of records and docs.
- Update contact trees, deputies, and vendor authorizations.
- Verify no alert routes point to departed staff.

### Shift Change
- Confirm incoming responder.
- Hand over open incidents and follow-ups.
- Check incoming responder’s contact methods.
- Activate schedule transition at exact timestamp.
- Leave zero gaps between outgoing and incoming shifts.

## 20. Periodic Review and Verification Cadence

Directories require review schedules scaled to criticality and churn. Never wait for an incident to discover broken numbers.

Reference cadences to set per organizational policy:
- Critical roles/on-call contacts: verify on every schedule change plus regular periodic audits.
- Service owners and escalation managers: review on service governance cycles.
- Vendor hotlines and entitlements: verify on contract renewals and vendor changes.
- Business continuity contacts: test during continuity drills.
- Out-of-band channels: test on drill schedules and after dependency changes.

Events triggering immediate review:
- Owner or team changes.
- Staff departures.
- Phone number, email, or device changes.
- Schedule or time zone updates.
- Vendor or contract changes.
- Identity provider, collaboration platform, or network changes.
- Incidents exposing bad contacts or broken channels.
- Authority or delegation changes.

Log reviewer, scope, outcomes, exceptions, and fix deadlines for every audit.

## 21. Designing a Contact Verification Campaign

Run structured campaigns with clear scope and evidence:

1. List critical roles and covered services.
2. Pull records from authoritative sources.
3. Cross-check against on-call schedules, service catalog, and vendor records.
4. Build a test plan by channel and severity.
5. Announce test windows and how to spot test messages beforehand.
6. Send test alerts to each role or rotation.
7. Measure time to deliver and time to acknowledge.
8. Test no-response escalation inside a controlled test environment.
9. Test backup channels and bridges.
10. Log results and classify failures.
11. Assign owners and due dates for broken records.
12. Retest after fixes.
13. Store evidence in ORR or operational readiness records.

Never test by triggering fake major incidents in production if doing so risks disruption or real vendor mobilization. Use test flags, staging, test schedules, or approved drills. Participants must easily tell tests apart from real incidents.

## 22. Measuring Contact Speed and Quality

Metrics catch directories that look complete on paper yet fail in practice.

| Metric | Meaning |
|---|---|
| Contact verification coverage | Percentage of critical contacts verified |
| Successful reach rate | Percentage of tests reaching the right human |
| Acknowledgment rate | Percentage of tests acknowledged by recipients |
| Time to acknowledge | Elapsed time from dispatch to recipient acknowledgement |
| Escalation success rate | Percentage of escalations finding an accountable owner |
| Invalid contact count | Count of wrong or expired records |
| Stale record age | Time since last review |
| Channel availability | Uptime rate of emergency channels |
| Backup channel success | Pass rate of backup channel tests |
| Vendor response performance | Actual vendor case response times |
| Coverage gap duration | Time windows lacking valid contacts/on-call |
| Offline directory freshness | Age of current offline copy |

Define denominators and windows explicitly. For example, campaign acknowledgement rates count only contacts asked to acknowledge—exclude informational blasts. Never equate delivery success with successful human reach.

### Setting Thresholds

Thresholds depend on criticality, severity, and internal commitments. Major incident commanders may need acknowledgement within minutes, while business support contacts allow longer windows. Never apply one SLA across every role and channel.

## 23. Testing Backup Channels and Failure Modes

Happy-path tests only prove channels work when everything else is healthy. Test failure modes that break primary channels.

Scenarios:
- Identity provider/SSO unavailable.
- Email or collaboration SaaS outage.
- DNS or certificate failure.
- Office internet outage.
- Mobile carrier disruption or zero signal.
- Push notifications disabled.
- Pager provider outage.
- Empty on-call schedule.
- Contact directory inaccessible.
- Primary responder silent.
- Bridge link expired or host unable to launch.
- Vendor support portal unreachable.
- Offline copy unreadable or expired.

For each scenario, verify:
- Which channel stays up?
- Who activates the fallback?
- Is re-authentication required?
- Which contacts get called?
- What is the minimum message?
- Who logs acknowledgements?
- When to fall back to the next option?
- When can teams safely return to primary channels?
- What evidence proves the fallback worked?

You do not need to break live systems to test. Simulate dependency failures or use isolated test tenants/bridges, provided communication paths get realistic exercise.

## 24. Emergency Communication Drills

Tabletops or live drills test coordination across people and tools.

A drill should specify:
- Objectives and scope.
- Scenario, severity, and trigger.
- Facilitator and observers.
- Participating roles.
- Primary and backup channels tested.
- Start/end times.
- Expected acknowledgements and escalations.
- Stop rules if testing threatens live systems.
- Result logging and follow-ups.

Example scenario: SSO and primary chat go down while Order API fails broadly. The coordinator must page primary via pager/voice, spin up the backup bridge, gather database and platform leads, brief the business owner, and track acknowledgements. Observers record timings, communication errors, and shared dependencies.

### Success Criteria

- Right people receive notifications.
- Recipients acknowledge within target windows.
- Secondary is paged when primary fails to respond.
- Incident commander or deputy takes charge.
- Backup bridge opens cleanly.
- Business contacts receive scoped updates.
- Channels leak zero unauthorized details.
- Timeline and decisions are recorded.
- Failures become action items with owners and deadlines.

## 25. Bridge Access and Participation Readiness

Being notified means nothing if the responder cannot enter the bridge or dashboard.

Verify:
- Participants hold active accounts.
- Group memberships match current roles.
- MFA and authenticators are ready.
- Permissions allow joining bridges, channels, and incident records.
- Access works for required runbooks and dashboards.
- External vendor participants enter via approved invite workflows.
- Temporary grants carry expiries and audits.
- Permissions revoke once roles end.

Never post bridge PINs or admin links in public lists. For emergency bridges, designate hosts/backup hosts and explain how access works when the identity system is down.

## 26. Securing Communications During Security Incidents

Security incidents often demand restricted channels to protect forensic data and containment plans.

Specify:
- Security incident commander and deputy.
- Security operations contacts.
- Forensics/IR provider contacts.
- Legal/privacy/compliance contacts.
- Required service and platform owners.
- Approved, access-controlled coordination channels.
- Participant identity verification methods.
- Evidence preservation and export restrictions.
- Alternate comms if the primary collaboration tenant is compromised.

Never rely solely on a potentially compromised tenant, mailbox, or endpoint to coordinate a security breach. Use out-of-band channels per the incident response plan and verify identities before sharing sensitive details.

## 27. Ensuring Communications During Disaster Recovery or Infrastructure Loss

When a region, office, or network fails, directories and bridges must remain reachable from an independent failure domain.

Verify:
- Directories are accessible from outside office networks.
- Channels do not rely on the impacted region.
- Independent hotlines or bridges exist.
- Participants have backup power and devices as needed.
- Vendors and continuity contacts can join.
- Identity verification works if primary identity systems fail.
- Encrypted offline directories remain accessible.
- Roles authorized to invoke DR are documented.
- Plans exist to reach staff inside impacted regions.

Business continuity plans must link directly to incident communication plans. A system may recover technically yet remain paralyzed without authorized decision-makers or external partner contact.

## 28. Runbook When Primary Contact Is Unreachable

1. Confirm incident ID, severity, service, and target role.
2. Inspect active on-call schedule for the current timestamp.
3. Check contact methods and delivery status.
4. Retry according to policy retry counts and intervals.
5. Switch to secondary contact method.
6. Page secondary on-call or deputy.
7. If unacknowledged, escalate to duty manager/escalation manager.
8. Activate incident commander or business continuity escalation when triggered.
9. Use out-of-band channels if primary channels malfunction.
10. Record timestamps, methods, outcomes, and takeover owner.
11. Post-incident, repair the contact record and re-verify.

Never call random colleagues or broadcast sensitive details to wide groups. Follow the approved contact tree and access boundaries.

## 29. Runbook When Primary Emergency Channel Fails

1. Identify broken channel and suspected dependency.
2. Determine if the failure sits at provider, identity, network, or endpoint level.
3. Switch to the designated backup channel.
4. Broadcast incident ID, severity, bridge reference, and join steps.
5. Confirm participant receipt and verify identities.
6. Assign one person to track attendees and acknowledgements.
7. If the backup fails too, move to the next out-of-band tier.
8. Keep incident records or timelines in an accessible location.
9. Announce once the primary channel recovers.
10. File post-incident actions to fix dependencies or swap providers.

Never rely on a failing SaaS platform to announce its own outage. Store fallback instructions where they remain reachable during the targeted failure mode.

## 30. Runbook When a Directory Record Is Wrong or Stale

1. Flag the record as failed/pending verification per rules.
2. Identify affected roles/services and potential coverage gaps.
3. Check authoritative sources for the true owner or substitute.
4. Contact the manager/team owner to confirm the current holder.
5. Update contact methods and schedules in authoritative systems.
6. Check downstream copies in runbooks, offline directories, and vendor records.
7. Send a test notification to the corrected contact.
8. Confirm acknowledgement and tool access.
9. Close the action item with evidence and timestamp.
10. Audit whether recent alerts or incidents were dropped due to the bad record.

Never patch a local copy while leaving the authoritative source broken. Fix the source of truth and let references sync properly.

## 31. Sample Contact Verification Message

Test messages must stand out clearly from real incidents while still exercising real routing and acknowledgement paths.

~~~text
[TEST - DO NOT OPEN INCIDENT]
Test ID: CONTACT-DRILL-2026-014
Role: Order API Primary On-call
Channel: Pager + backup voice
Sent at: 2026-12-01 09:00 UTC
Action: Acknowledge this test using the approved test workflow.
No production action is required.
Coordinator: Operational Readiness Team
~~~

Never craft deceptive messages that trick responders into believing a real outage started. Test tags must integrate cleanly across notifications, dashboards, and incident workflows. Post-test, ensure test alerts auto-resolve and zero fake tickets remain open.

## 32. Sample Contact Directory Record

The YAML below illustrates record structure. Values are placeholders; never put real phone numbers, personal emails, or live secrets in examples.

~~~yaml
contact_record:
  contact_id: role-order-api-primary
  display_name: Order API Primary On-call
  role: primary_on_call
  team_id: commerce-platform
  service_ids:
    - order-api
  environment: production
  schedule_ref: commerce-platform-primary
  primary_channel:
    type: pager
    target_ref: oncall-schedule-commerce-primary
  secondary_channel:
    type: voice
    target_ref: restricted-contact-vault-ref
  escalation:
    next_role: order-api-secondary-on-call
    policy_ref: order-api-critical-escalation
  availability:
    coverage: 24x7
    timezone: UTC
  authority:
    may_acknowledge: true
    may_declare_major_incident: false
  verification:
    status: verified
    last_verified_at: "2026-12-01T09:00:00Z"
    verified_by: operational-readiness-owner
  lifecycle:
    effective_at: "2026-12-01T00:00:00Z"
    expires_at: null
    source_ref: service-catalog-and-oncall-platform
~~~

In real deployments, never put personal numbers or secrets inside broadly readable YAML repos. Reference protected contact vaults or identity systems. Coverage and time zones must reflect live schedules.

## 33. Emergency Channel Verification Template

| Field | Value to record |
|---|---|
| Test ID | Unique identifier |
| Service/role | Tested service and role |
| Scenario | Simulated failure scenario |
| Primary channel | Primary medium |
| Backup channel | Backup medium |
| Dependency under test | Identity, network, carrier, provider |
| Expected recipient | Role or schedule |
| Sent timestamp | Dispatch time |
| Delivery result | Success/failure |
| Acknowledgement | Responder and timestamp |
| Escalation result | Triggered tier |
| Bridge result | Join/host/backup host status |
| Evidence reference | Logs, ticket, or drill report |
| Finding | Wrong info, permissions, latency, or dependency |
| Owner/due date | Remediation owner and deadline |
| Retest result | Verification post-fix |

Every test needs a conclusion. “Sent” is merely a technical step; document whether the right human received and acknowledged it.

## 34. Managing Changes to Directories and Channels

Changes to contacts, channels, providers, or bridges can break incident response. Major changes require:
- Requester and justification.
- Impacted roles/services.
- Authoritative sources requiring updates.
- Security/access review.
- Transition plan and effective timestamp.
- Pre- or post-change testing.
- Runbook and offline copy updates.
- Owner sign-off.
- Rollback/fallback if the new channel fails.

Never decommission an old channel before testing the new one and notifying affected teams. When swapping vendors, verify entitlements and hotlines prior to cutover. When changing identity providers, test both primary and out-of-band paths.

## 35. Monitoring Directory and Channel Health per Service

Dashboards can track:
- Unverified critical contacts.
- Roles missing primary or secondary.
- Schedules with coverage gaps.
- Bouncing or failing contact endpoints.
- Acknowledgements slower than targets.
- Untested backup channels.
- Vendor contracts nearing entitlement expiry.
- Expiring bridge links or PINs.
- Stale offline directories.
- Records missing owners or verification dates.
- Overdue post-drill findings.
- Services suffering delayed incident coordination.

Slice views by service criticality and severity. One broken record for a business continuity role outweighs dozens of unreviewed informational contacts. Never let high overall averages hide a critical role lacking coverage.

## 36. Evidence Required in ORR

Readiness records must prove data accuracy, human availability, working channels, and failure resilience.

| Evidence | What it must prove |
|---|---|
| Contact directory inventory | Roles, owners, authoritative sources, scope, statuses |
| Ownership mapping | Service/team owners and deputies |
| On-call schedules | Primary/secondary, time zones, handovers, coverage |
| Escalation trees | Calling order, triggers, timeouts, authority |
| Contact verification results | Tests reaching right humans with acknowledgements |
| Channel inventory | Primary/backup channels, owners, dependencies |
| Out-of-band plan | Procedures when identity/network/collaboration fails |
| Bridge instructions | Links, dial-ins, hosts, backup hosts, permissions |
| Vendor support records | Entitlements, hotlines, escalations, contracts |
| Access reviews | Participants hold needed access and stale rights are revoked |
| Privacy/security controls | View/export permissions, retention, personal data protection |
| Drill reports | Scenarios, timelines, participants, results, actions |
| Offline directory evidence | Versions, expiries, encryption, distribution |
| Update/change records | Joiner/mover/leaver, schedule, and channel edits |
| Runbooks | No-response, channel outage, stale contact, fallback procedures |
| Metrics/dashboards | Coverage, reach, acknowledgement, finding aging |

A screenshot of a contact list is insufficient. Supply live test evidence covering no-response escalations and primary-channel outages.

## 37. Readiness Checklist

| Question | Acceptable condition |
|---|---|
| Does the directory have an authoritative source? | Source of truth and owners defined per field |
| Does every service have an owner and deputy? | Roles and substitutes specified |
| Does the schedule provide continuous coverage? | Primary/secondary and handoffs verified |
| Are contact methods verified? | Reach and acknowledgement outcomes logged |
| Are primary and backup emergency channels defined? | Owners, dependencies, and tests documented |
| Are backup channels failure-domain independent? | SSO, network, carrier, and provider analyzed |
| Is there an out-of-band channel? | Guides and access work when core IT fails |
| Do vendor contacts match entitlements? | Hotlines, contract IDs, and escalations confirmed |
| Can participants enter the bridge? | Access and backup hosts tested |
| Is caller verification enforced? | Callbacks and identity checks defined |
| Is the directory secured? | Least privilege, auditing, and retention active |
| Do joiners/movers/leavers trigger updates? | Workflow and retesting active |
| Are drills conducted periodically? | Reports, action owners, and retests logged |
| Is a valid offline copy maintained? | Versioned, encrypted, and within expiry |
| Do runbooks cover unresponsive contacts/broken channels? | Fallbacks and escalations tested |
| Does ORR have end-to-end evidence? | Delivery, acknowledgement, escalation, and bridge tests logged |

If a critical role lacks a substitute, contacts are unverified, or backup channels share the same failure domain as primary channels, that is a readiness gap requiring remediation prior to handover.

## 38. Common Mistakes

**Storing only names and emails in runbooks.** Fails to show who is currently on call or holds decision rights. Bind directories to roles, schedules, and authority.

**Using one personal phone as a single contact point.** That person can be off-grid, sick, or change numbers. Maintain confirmed secondary and deputy roles.

**Equating email delivery with human awareness.** Inboxes go unread after hours. Measure acknowledgements and escalations.

**Running every channel on the same platform.** One SSO or SaaS outage disables everything. Map failure domains and keep out-of-band options.

**Never testing backup channels.** Hotlines go dead, bridge links expire, or responders lack join rights. Drill periodically.

**Keeping offline lists without versions or expiries.** Outdated lists persist during emergencies. Encrypt, version, expire, and recall stale copies.

**Exposing sensitive data inside directories.** Personal numbers, support PINs, or secrets leak. Minimize data and reference vaults.

**Failing to update on staff departures.** Alerts route to departed employees. Integrate directories with joiner/mover/leaver workflows.

**Blurring contacts with risk/incident authority.** The responder answering the phone may lack approval rights. Specify permissions and deputies clearly.

**Calling vendors on wrong entitlement hotlines.** Tickets get rejected or downgraded. Verify contract IDs, tiers, and escalation paths.

**Skipping drill documentation.** Teams forget what broke and who owns fixes. Log evidence, owners, due dates, and retests.

**Flooding every channel with everyone.** Creates noise and leaks restricted data. Scope participants by role, incident type, and need-to-know.

## 39. Completion Criteria for Directory and Channel Verification

Verification is complete when:

- Every service has a contact directory linked to authoritative sources and accountable owners.
- Critical roles maintain primary, secondary, or deputies with takeover authority.
- On-call schedules enforce clear coverage, time zones, and handovers.
- Contact methods are tested with confirmed acknowledgement from the right holders.
- Escalation trees specify triggers, timeouts, calling order, and stop rules.
- Primary, backup, and out-of-band channels have owners and mapped dependencies.
- Channel failure domains are analyzed with contingencies for identity, network, carrier, or provider outages.
- Vendor contacts and support entitlements are verified.
- Bridges, participant access, hosts, and backup hosts are tested.
- Directories are protected by least privilege, auditing, retention, and privacy rules.
- Joiners/movers/leavers and schedule edits update directories via workflow.
- Drills covering primary, secondary, escalation, and fallbacks produce reports and owned actions.
- Offline copies are encrypted, versioned, time-bound, and accessible in target failure modes.
- Runbooks handle unresponsiveness, stale contacts, and emergency channel outages.
- ORR archives evidence, metrics, owners, and residual risks.

Only when coordinators can look up the exact role in a governed source, reach the active responder, capture acknowledgement, escalate on silence, and coordinate via an independent channel if core systems fail do directories and emergency channels satisfy ORR evidence standards.
