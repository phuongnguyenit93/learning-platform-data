# Escalation Policy

## 1. What is an Escalation Policy?

An **escalation policy** defines when an information security event or incident must be transferred from the current receiving team to a specialized tier, management tier, or response group with higher authority. The policy specifies activation criteria, recipients, deadlines, handover information, decision authority, and acknowledgement confirmation methods.

In incident governance, not every alert warrants calling executives, yet a high-impact incident must not remain on the front line when it exceeds that team's capability, authority, or handling time. Escalation brings the right people in at the right time to limit damage, coordinate resources, make broad-impact decisions, and fulfill notification obligations.

For example, SOC receives an anomalous login alert on an administrative account. The first-line shift verifies indicators, checks scope, and opens an incident record. If evidence shows the account was compromised or unauthorized administrative actions occurred on production systems, the incident must immediately escalate to the incident response team, system owner, and incident coordinator. If customer data faces access risk or critical services are affected, management, legal/privacy, and leadership paths must activate according to defined criteria.

In the **SECURITY_GOVERNANCE_RISK** module, the escalation policy links incident governance with accountability delegation, risk appetite, vendor management, communications, evidence, and risk acceptance decisions. The policy must ensure incidents escalate promptly, leave an audit trail, and are handled by authorized personnel.

## 2. Objectives and Principles

An effective escalation policy achieves these objectives:

- Early detection of cases exceeding the current tier's capability or authority.
- Reducing time from awareness to action by accountable personnel.
- Ensuring severe incidents receive prioritized resources and appropriate oversight.
- Clarifying the coordinator, decision-makers, and executors.
- Connecting technical, business, legal, communications, and leadership teams.
- Meeting internal deadlines, contracts, and applicable notification obligations.
- Maintaining consistent information, protecting evidence, and limiting over-sharing.
- Logging escalation rationale, decisions, timestamps, and outcomes.

Core principles:

1. **Escalate on indicators and impact:** do not wait for full root cause determination before alerting teams capable of mitigating damage.
2. **Prioritize safety and damage limitation:** address ongoing threats per playbooks and delegated authority.
3. **Do not delay due to uncertainty:** escalate with a "verifying" status when indicators are sufficiently serious.
4. **Single coordination point:** major incidents require a clear coordinator to prevent conflicting directives across teams.
5. **Authority accompanies responsibility:** escalation recipients must know what decision or action is expected of them.
6. **Information confidentiality:** share only necessary information through approved channels.
7. **Traceability:** every escalation and major decision must be recorded.

## 3. Distinguishing Event, Alert, Incident, and Crisis

Escalation begins with understanding the type of situation under handling:

| Concept | Meaning | Example |
|---|---|---|
| Event | Activity or state recorded by systems | User login, configuration change, process launch |
| Alert | Signal indicating investigation or action may be needed | Multiple failed authentications or login from an unusual location |
| Security incident | Event or series of events that has affected or may affect confidentiality, integrity, or availability of information and systems | Compromised account, unauthorized data access, malware disrupting services |
| Major incident | Incident whose impact, scope, spread speed, or coordination needs exceed routine thresholds | Multiple critical services disrupted or sensitive data exposed to compromise risk |
| Crisis | Situation severely threatening organizational objectives, operations, reputation, or survival requiring executive management | Prolonged widespread incident affecting many parties and requiring strategic decisions |

Not every alert is an incident, and not every incident is a crisis. Conversely, when credible indicators of severe impact exist, the organization may trigger escalation before all details are confirmed. Status and severity can be updated as new evidence emerges.

## 4. Scope of Policy Application

The escalation policy should apply to incidents involving:

- Organizational information systems, networks, cloud, platforms, and applications.
- Customer, employee, partner, financial data, or trade secrets.
- Identities, privileged accounts, keys, tokens, and credentials.
- Endpoints, servers, containers, network devices, and OT environments if in scope.
- Vendors, subcontractors, and outsourced services.
- Insider actions, unauthorized access, privilege abuse, or policy violations.
- Incidents affecting availability, integrity, or confidentiality.
- Incidents potentially creating obligations under contracts, laws, or customer commitments.

The policy must clearly state applicable legal entities, units, services, environments, and data types. If a service is vendor-operated, specify how vendor notifications are received, coordination contacts, and the organization's handling responsibilities.

## 5. Tiered Handling Model and Types of Escalation

A common model comprises the following tiers:

| Tier | Roles | Primary Responsibilities |
|---|---|---|
| L1 – Intake and monitoring | Service desk, SOC analyst, or first-line on-call | Log, perform preliminary verification, classify, take permitted initial actions, and escalate when criteria are met |
| L2 – Response specialists | Incident responder, security engineer, cloud/network/application specialist | Deep investigation, determine scope, propose containment, recover, and perform technical remediation |
| L3 – Coordination and management | Incident manager, security manager, IT operations manager, business owner | Coordinate multiple teams, prioritize resources, decide within delegated scope, and update leadership |
| L4 – Executive / crisis management | Executive sponsor, executive committee, or crisis team | Make strategic decisions, accept major risks, allocate resources, and approve critical communications |

These tiers serve as a reference model. Small organizations may combine roles, yet must preserve clarity on recipients, decision authority, and alternates.

### 5.1. Functional Escalation

Transferring an incident to a team with needed expertise or tools—for example, from SOC to IAM, cloud platform, network, application, legal, or privacy. Functional escalation may occur in parallel if an incident spans multiple domains.

### 5.2. Hierarchical Escalation

Escalating up management chains when an incident exceeds decision authority, requires extra resources, risks impacting business objectives, or requires accepting risk beyond thresholds. Management does not replace technical investigation; they facilitate decisions and coordination.

### 5.3. External Escalation

Contacting vendors, incident response retainers, legal specialists, competent authorities, or external stakeholders per contracts and applicable obligations. External outreach requires authorized personnel, official channels, and vetted content.

### 5.4. Emergency Escalation

Activated when immediate action is needed to reduce damage—such as active abuse of a privileged account, signs of data exfiltration, or critical services under attack. Authorized personnel may be called directly rather than waiting in routine queues, with records completed afterward.

## 6. Severity Classification as an Escalation Basis

Organizations must define a consistent severity scale. Example:

| Level | General Description | Illustrative Example | Handling Tier |
|---|---|---|---|
| SEV-1 – Critical | Severe or spreading impact; affects sensitive data, critical systems, or multiple units; requires urgent coordination | Suspected widespread unauthorized access to customer data; multiple critical services unavailable | Activate incident manager, response team, leadership, and relevant functions immediately |
| SEV-2 – High | Significant impact, potentially expanding scope, or critical controls degraded | Privileged account shows signs of compromise; an important service is disrupted | Escalate to L2/L3 within priority SLA, notify risk owner and service management |
| SEV-3 – Moderate | Limited impact, manageable by specialist teams but requires monitoring | Single endpoint misconfigured with contained scope and no signs of exploitation | L1 escalates to specialist team; monitor and update on schedule |
| SEV-4 – Low | Low impact, unconfirmed impact, or handled via routine procedures | Single alert verified as legitimate activity or low-impact event | Log, handle via routine process, and upgrade if new indicators emerge |

This scale is not a mandatory standard across all organizations. Quantitative or qualitative criteria must be defined per context, services, data, and risk appetite. Do not rely solely on detection tool scores.

### 6.1. Severity Assessment Dimensions

When classifying, evaluate concurrently:

- **Impact:** effect on confidentiality, integrity, availability, people, finances, legal, and reputation.
- **Scope:** number of affected systems, users, legal entities, locations, and customers.
- **Data sensitivity:** data type, volume, sensitivity level, and personal identifiability.
- **Privilege:** privilege level of involved accounts or components.
- **Spread and persistence:** capability to spread, persist, and recur.
- **Exploitability:** signs of active exploitation, ease of exploitation, and prerequisites.
- **Business criticality:** criticality of the service and tolerable downtime.
- **Regulatory/contractual impact:** notification obligations, service terms, and stakeholder requirements.
- **Confidence:** reliability of current info; uncertainty must not delay escalation when potential impact is severe.

### 6.2. Severity Differs from Priority

Severity reflects the seriousness of the incident; priority reflects the handling order and speed given resource constraints and dependencies. An incident may have high severity yet require multi-team coordination before technical action; a moderate-severity incident may be prioritized immediately if it impacts a time-critical operation.

Organizations must record severity, priority, rationale, and confirmer separately. Do not lower severity simply because the response team is busy or unavailable.

## 7. Escalation Activation Criteria

The policy must specify concrete triggers. Escalation occurs when one or more indicators appear:

### 7.1. Impact Thresholds Crossed

- Critical systems or services disrupted.
- Sensitive data at risk of unauthorized access, modification, deletion, or disclosure.
- Multiple units, customers, or regions affected.
- Recovery time exceeds approved time objectives.
- Financial, legal, or reputational impact exceeds internal thresholds.

### 7.2. Exceeding Capability or Authority

- L1 cannot verify or handle within target deadlines.
- Access, tools, or expertise required that the current team lacks.
- Required actions risk widespread disruption or data loss.
- Decisions needed on risk acceptance, service suspension, or external notification.
- Teams disagree on severity or handling approach and cannot resolve at the current tier.

### 7.3. Threat or Spread Indicators

- Signs of compromise on privileged accounts, service accounts, or identity systems.
- Signs of lateral movement, persistence, or unauthorized configuration changes.
- Multiple assets exhibiting correlated anomalous behavior.
- Signs of data accessed or exfiltrated outside approved processes.
- Critical logging, monitoring, or backup mechanisms disabled.

### 7.4. Obligations and Third Parties

- Potential notification obligations under law, contracts, or customer commitments.
- Vendor or subprocessor confirms an incident affecting the organization's data/services.
- Competent authorities, customers, or partners request information.
- Incident affects shared services or the supply chain.

### 7.5. Automated Triggers

Certain conditions may automatically generate alerts or page on-call personnel, for example:

- System detects anomalous privileged actions.
- Critical service exceeds outage threshold.
- Control plane logs drop outside maintenance windows.
- DLP or data protection tools generate high-severity alerts.
- Vendor sends an incident notice through official channels.

Automation initiates only pre-approved notifications or actions. Rules must address false positives, integration errors, lost notification channels, and verification owners.

## 8. Response Deadlines and Non-Waiting Rules

The escalation policy must establish deadlines for intake, acknowledgement, and action by severity. Deadlines must align with on-call capacity, risk level, obligations, and service objectives.

Illustrative internal SLA examples for organizational tailoring:

| Level | Acknowledge Receipt | Begin Assessment / Transfer | Status Updates |
|---|---:|---:|---|
| SEV-1 | Immediately via emergency channel | Mobilize response team immediately | Per cadence set by incident commander |
| SEV-2 | Within 15 minutes | Within 30 minutes | On agreed short cycle |
| SEV-3 | Within 1 business hour | Within 4 business hours | At milestones in incident record |
| SEV-4 | Within 1 business day | Standard queue | Upon changes or event closure |

These figures are examples only, not legal SLAs or universal standards. Organizations must approve realistic targets and distinguish business hours from 24/7 time.

### 8.1. No Response or Unreachable Recipient

If the recipient fails to acknowledge within the deadline:

1. Resend via the published backup channel.
2. Call the designated alternate or direct manager.
3. Escalate to the next tier per the escalation matrix.
4. Record timestamp, channel, contacted individuals, and outcome.
5. Never leave a severe incident waiting on a single individual.

For SEV-1, do not wait for routine SLAs to expire before escalating. On-call personnel must trigger emergency channels immediately per playbook.

### 8.2. Time-Based vs. Condition-Based Escalation

Escalation can be triggered by elapsed unresolved time or risk conditions. For instance, if a finding remains unverified past a deadline, escalate to L2; if signs of sensitive data exposure appear, escalate immediately even upon initial alert receipt. Both mechanisms must coexist.

## 9. Escalation Matrix and Handover Information

An escalation matrix is a table specifying whom to contact in which situation, via which channel, within what deadline, and who substitutes when primary contacts are unavailable.

### 9.1. Matrix Template

| Trigger | Primary Recipient | Next Recipient | Expected Action |
|---|---|---|---|
| Alert requiring verification | SOC / L1 | SOC Lead | Verify, create incident record, and classify |
| Signs of intrusion or account compromise | Incident Response / L2 | Security Manager | Investigate, contain per playbook, and assess scope |
| Critical service disrupted | Service Owner / Operations Lead | Incident Manager | Coordinate recovery, assess business impact |
| Risk of personal or customer data impact | Privacy / Legal contact and Risk Owner | Executive Sponsor per thresholds | Verify obligations, preserve evidence, and prepare notification decisions |
| Vendor confirms incident | Vendor Manager and Service Owner | Third-Party Risk Owner | Invoke clauses, gather facts, and coordinate response |
| Incident exceeds authority or requires major risk acceptance | Incident Manager | Authorized Leadership | Decide resources, operational limits, and handling approach |
| Risk of crisis or widespread impact | Crisis Lead / Executive Sponsor | Crisis Management Team | Activate crisis management and approved communications |

Actual role names and recipients must be maintained in controlled on-call directories. Matrices should not list generic team names without contact numbers, backup channels, alternates, and decision authority scopes.

### 9.2. Minimum Handover Contents

When escalating, the sender must provide:

- Incident ID and detection timestamp.
- Event summary, indicators, and current status.
- Severity, priority, and classification rationale.
- Affected systems, assets, data, users, and units.
- Collected evidence and evidence sources.
- Steps already taken, outcomes, and ongoing actions.
- Immediate risks, assumptions, and unverified information.
- Decisions or support currently needed from the recipient.
- Current owner and contact information.

Handover information must suffice for the recipient to continue work without starting over. Do not send passwords, tokens, secret keys, or sensitive data over unapproved channels.

## 10. Roles and Decision Authority

### 10.1. Incident Commander

The incident commander is the overall coordinator when an incident requires multiple teams. Responsibilities typically include:

- Confirming handling objectives and priorities.
- Assigning technical, business, and communications leads.
- Coordinating meetings, updates, and decisions within authority.
- Tracking risks, dependencies, and open actions.
- Escalating when thresholds are exceeded or higher decisions are needed.
- Ensuring decisions and timeline milestones are recorded.

The incident commander need not be the best technical investigator. They need coordination authority and the ability to align teams around a unified plan.

### 10.2. Security / Technical Lead

The technical lead is responsible for investigating and proposing containment, eradication, and recovery per playbook; evaluating evidence reliability; and stating technical limitations and risks. High-impact actions must follow delegated authority or seek approval.

### 10.3. Business / Service Owner

The business or service owner determines impact on customers, processes, services, commitments, and business priorities. They coordinate decisions on limiting functionality, switching to fallbacks, or halting operations within authority.

### 10.4. Legal, Privacy, and Compliance

These functions assess obligations, contracts, data protection, retention requirements, and notifications. They advise on deadlines, content, and recipients; external information release must follow approval mechanisms.

### 10.5. Executive Sponsor and Crisis Lead

Leadership decides on resources, risk appetite, suspending critical operations, accepting risk beyond thresholds, and activating crisis mechanisms. Alternates and delegation matrices are required when primary executives are unavailable.

### 10.6. Segregation of Duties Principle

The detector, investigator, approver of high-impact actions, and spokesperson may be distinct roles. In smaller organizations, one individual may wear multiple hats, yet major decisions require logging, review mechanisms, and clear accountability.

## 11. Communication Channels and Information Management

Escalation works only if communication channels are ready and protected. Organizations should define:

- Incident ticket or case management system as the primary record.
- Paging or hotline channels for emergencies.
- Access-controlled meeting/bridge channels.
- Backup channels when primary email, chat, or platforms are affected.
- On-call directories, alternates, and update procedures.
- Rules for information classification, sharing, and retention.

### 11.1. Backup Channels

If organizational email or chat systems are compromised, the response team needs tested alternative channels. Backup channels must enforce identity controls, access permissions, participant logging, and security rules. Do not switch unilaterally to personal accounts or public chat groups for sensitive details.

### 11.2. Update Cadence

The incident commander or designee must set an update cadence suited to severity. Each update should include:

- Current status and severity.
- Confirmed impacts and unclear scope.
- Actions in progress and outcomes.
- Risks, blockers, and decisions needing support.
- Next update milestone.

When no new facts exist, still inform recipients that assessment continues if a cadence was promised. Do not speculate on causes or state unsupported conclusions.

## 12. Escalation to Customers, Authorities, and External Parties

Not every incident requires external notification. Decisions depend on incident nature, data types, legal entity, jurisdiction, contracts, data processing role, and active obligations.

Groups that may need consideration:

- Affected customers or partners.
- Regulators or competent authorities.
- Cloud, telecom, SaaS providers, or subprocessors.
- Incident response retainers or independent specialists.
- Law enforcement when appropriate and approved.
- Insurers or underwriters per policy terms.

### 12.1. Notification Decision Process

1. Identify affected data, services, subjects, and regions.
2. Determine legal and contractual roles of the organization and vendors.
3. Escalate information to legal, privacy, and compliance.
4. Verify deadlines, criteria, and notification content under applicable obligations.
5. Identify authorized approvers.
6. Prepare content based on verified facts, distinguishing knowns from ongoing investigation.
7. Send via official channels, preserving sent copies and delivery receipts.
8. Update as new information emerges per requirements or commitments.

Internal policies do not replace determining specific obligations. Do not apply a single deadline across all incident types or jurisdictions. Legal/compliance must verify deadlines against active regulations and contracts.

### 12.2. Spokespersons and Public Communications

Only authorized spokespersons or delegated roles may release public statements. Content must be reviewed by the incident commander, legal, privacy, and leadership per organizational governance. Do not share technical details, personal data, or unverified hypotheses without basis and authority.

## 13. Escalation in Vendor-Related Incidents

When a vendor detects or reports an incident, the organization must:

- Confirm receipt timestamp and the vendor's incident ID.
- Identify related services, data, systems, and subprocessors.
- Activate the vendor manager, service owner, and third-party risk owner.
- Cross-check contractual notification, support, evidence, and audit clauses.
- Request information on impact, scope, containment measures, and update times.
- Assess impact on integrated systems and organization-managed data.
- Decide whether to restrict connections, pause processing, or switch to fallbacks if needed.
- Link with the internal incident record and manage decisions.

Do not assume that once a vendor finishes handling an incident, the organization's risk is resolved. The organization must verify its share of responsibility, evaluate residual risk, and determine whether independent notification obligations exist.

## 14. De-escalation and Downgrading Severity

Downgrading severity or returning an incident to routine handling requires rationale. Conditions may include:

- Malicious activity has been stopped or contained.
- Impact scope is sufficiently understood to manage.
- No further signs of spread or immediate threat per criteria.
- Services restored or stabilized with workarounds.
- Relevant teams have confirmed status.
- Notification obligations and remaining actions are assigned.
- Incident commander or authorized person approves the downgrade.

Downgrading does not mean closing the incident. The incident may continue in monitoring, recovery, or follow-up status. If new evidence emerges that increases impact, re-escalate immediately.

## 15. Escalation During Disagreements or Unclaimed Ownership

Teams may disagree on severity, decision authority, or ownership. The policy must define:

- Who coordinates on an interim basis and how protective actions continue.
- Which authority arbitrates severity and priority.
- How differing viewpoints and supporting evidence are recorded.
- Escalation paths if an authorized person fails to respond.
- Alternates when a role owner is absent.

When disagreeing on severity, apply a cautious assessment aligned with potential impact while verifying. Never let ownership disputes delay damage-limiting actions.

If a team refuses an incident believing it belongs elsewhere, the incident manager retains coordination authority, assigns a temporary owner, and escalates to management for arbitration. Post-incident, update RACI and procedures where boundaries were unclear.

## 16. Escalation Process Across the Incident Lifecycle

### Step 1. Intake and Logging

Record timestamp, detection source, indicators, assets, reporter, and initial evidence. Create an Incident ID so all teams reference the same record.

### Step 2. Preliminary Verification and Classification

Check alert validity, determine if the event is an incident, and make a preliminary severity assessment. Clarify what is confirmed versus hypothetical.

### Step 3. Compare Against Triggers

Compare impact, scope, data, privileges, obligations, time, and handling capacity against escalation criteria. If a trigger is met, escalate immediately.

### Step 4. Notify Recipients and Request Acknowledgement

Send an incident summary via primary channel, using emergency channels if severity requires. State clearly what action or decision the recipient must execute.

### Step 5. Handover and Ownership Confirmation

The recipient acknowledges receipt, assigns an owner, and agrees on next steps. The sender records the handover time and retains responsibility until acceptance is confirmed.

### Step 6. Activate Coordination Teams

The incident commander convenes relevant technical, business, legal, privacy, vendor, and communications teams. Avoid over-inviting unnecessarily or sharing data beyond scope.

### Step 7. Monitor and Escalate Further

Re-evaluate severity, impact, resources, and time. If exceeding authority or targets, escalate higher per the matrix.

### Step 8. Downgrade or Close Escalation

Downgrade only when conditions are met and approved. Record open actions, owners, and update schedules.

### Step 9. Post-Incident Review

Review response times, handover quality, severity accuracy, communication channels, and bottlenecks. Update policies, rosters, and playbooks as needed.

~~~mermaid
flowchart TD
    A[Receive event or alert] --> B[Log and perform preliminary verification]
    B --> C{Is it an incident?}
    C -- No --> D[Log and close per alert procedure]
    C -- Yes --> E[Classify severity and impact]
    E --> F{Escalation trigger met?}
    F -- No --> G[Handle at current tier and monitor]
    F -- Yes --> H[Notify specialist / management tier]
    H --> I{Recipient acknowledges?}
    I -- No --> J[Backup channel and next escalation tier]
    J --> H
    I -- Yes --> K[Handover and activate coordination]
    K --> L[Re-evaluate impact and actions]
    L --> M{Higher escalation or crisis needed?}
    M -- Yes --> N[Activate executive tier / crisis team]
    N --> L
    M -- No --> O{Eligible to downgrade?}
    O -- No --> L
    O -- Yes --> P[Downgrade, monitor, and post-review]
~~~

## 17. Practical Example: Suspected Privileged Account Compromise

### 17.1. Scenario

SOC receives an alert that a cloud administrative account logged in from an unmanaged device and modified permissions on several production resources. The account owner has not confirmed this activity. Some logs are incomplete, leaving full scope undetermined.

### 17.2. Escalation Decision

This involves indicators on a privileged account and production changes. Even without confirmed data access, the organization must escalate immediately to incident response and the cloud platform owner per defined triggers. If signs point to widespread permission changes, sensitive data access, or service disruption, elevate to SEV-1/SEV-2 per the internal matrix and activate an incident commander.

### 17.3. Handover Information

- Incident ID, alert timestamp, and detection source.
- Account, role, cloud account, and related resources.
- Observed changes and available logs.
- Account owner's confirmation status.
- Undetermined scope and log gaps.
- Initial actions taken per playbook.
- Support needed from IAM, cloud, SOC, and risk owner.

### 17.4. Escalation Receiving Teams

| Team | Responsibility |
|---|---|
| Incident commander | Coordinates, sets update cadence, and makes escalation decisions |
| Incident response / SOC | Investigates, preserves evidence, and proposes containment |
| IAM / cloud platform | Checks identities, sessions, permissions, and configuration changes |
| Service / data owner | Identifies assets, data, and business impact |
| Risk owner | Assesses risk, residual risk, and escalation needs |
| Legal / privacy | Reviews obligations if data impact is possible |
| Executive sponsor | Decides on resources or operational limits if exceeding authority |

### 17.5. Outcome and Lessons

Upon verification, if activity is confirmed unauthorized, the incident commander maintains appropriate severity, assigns remediation actions, and updates stakeholders. If the alert turns out to be legitimate activity, still investigate why the device or workflow went unrecognized and update rules if needed.

Lessons may include improving device inventory, administrative verification workflows, log coverage, and on-call rosters. Do not downgrade solely because the account owner replies slowly or because no data exfiltration evidence has been found yet.

## 18. Escalation Message Template

Escalation messages should be concise, factual, and state requested actions clearly. Example:

~~~text
Subject: [SEV-2] Incident INC-2026-014 – Suspected unauthorized access on administrative account

Incident ID: INC-2026-014
Detected at: 2026-12-03 09:15 (organization time zone)
Current severity: SEV-2 – High
Status: Verifying

Summary:
SOC observed an anomalous login using a cloud administrative account and
permission changes on production resources. Account owner has not confirmed
the activity. Full impact scope is not yet determined.

Known impact:
- Account and several production resources are involved.
- No conclusion yet regarding data access.
- Some logs require supplemental collection.

Actions completed:
- Opened incident record and preserved initial evidence.
- Notified SOC lead and cloud platform on-call.

Requested action:
- Incident response to assume investigation.
- IAM/cloud to verify sessions and permission changes.
- Service owner to identify related data and services.

Next update: Per incident commander update cadence.
Contact: Incident coordinator via approved on-call channel.
~~~

The template above illustrates structure only. Do not include credentials, customer data, or unnecessary sensitive details in subject lines or broad notification channels.

## 19. Escalation Matrix and Policy Configuration Example

The YAML below illustrates how to represent triggers, levels, recipients, and deadlines. Roles, deadlines, and thresholds must be tailored and approved by the organization.

~~~yaml
policy:
  policy_id: SEC-INC-ESC-01
  title: Incident escalation policy
  version: 1.0
  owner: Security governance
  effective_date: 2026-12-03
  review_frequency: Annual and upon major incident

severity_levels:
  - id: SEV-1
    name: Critical
    criteria:
      - Multiple critical services affected
      - Sensitive data at risk of widespread unauthorized access
      - Immediate executive decision required
    escalation_target:
      - Incident commander
      - Security executive
      - Crisis lead
    acknowledgement_target: Immediate

  - id: SEV-2
    name: High
    criteria:
      - Privileged account shows signs of compromise
      - Important service significantly affected
      - Critical control disabled or showing signs of bypass
    escalation_target:
      - Incident response lead
      - Security manager
      - Service owner
    acknowledgement_target: 15 minutes

  - id: SEV-3
    name: Moderate
    criteria:
      - Limited scope and manageable by specialist team
      - No signs of severe impact yet
    escalation_target:
      - SOC lead
      - Relevant technical owner
    acknowledgement_target: 1 business hour

  - id: SEV-4
    name: Low
    criteria:
      - Low impact or verified alert
    escalation_target:
      - SOC queue
    acknowledgement_target: 1 business day

triggers:
  - trigger_id: TRG-PRIV-01
    description: Signs of unauthorized access to sensitive data
    minimum_severity: SEV-2
    immediate_escalation: true
    notify:
      - Incident response
      - Data owner
      - Privacy and legal contact

  - trigger_id: TRG-PRIV-02
    description: Widespread impact or multiple critical services
    minimum_severity: SEV-1
    immediate_escalation: true
    notify:
      - Incident commander
      - Executive sponsor
      - Crisis lead

  - trigger_id: TRG-VENDOR-01
    description: Vendor reports incident affecting services or data
    minimum_severity: SEV-2
    immediate_escalation: true
    notify:
      - Vendor manager
      - Service owner
      - Third-party risk owner

escalation_rules:
  no_acknowledgement:
    action:
      - Retry through approved backup channel
      - Contact designated alternate
      - Escalate to next management level
    log_required: true
  disagreement:
    interim_severity: Use cautious assessment based on potential impact
    decision_owner: Incident commander or delegated authority
  downgrade:
    approval_required: true
    evidence_required: true

communication:
  primary_record: Incident management system
  emergency_channel: Approved on-call paging service
  backup_channel: Approved emergency contact procedure
  external_statement_approval:
    - Legal
    - Privacy or compliance
    - Authorized executive or spokesperson

records:
  required_fields:
    - incident_id
    - detected_at
    - severity_and_rationale
    - escalation_trigger
    - sender_and_recipient
    - channel_and_acknowledgement_time
    - information_handed_over
    - decisions_and_approvals
    - next_update

review:
  next_review_date: 2027-12-03
  triggers:
    - Major incident
    - Failed escalation or missed acknowledgement
    - Organizational or service change
    - Regulatory or contractual change
~~~

Do not directly use illustrative deadlines as operational commitments. Directories, contact numbers, emergency channels, and alternates must be managed in internal access-controlled systems.

## 20. Evidence to Retain for Escalation Activities

To demonstrate policy execution, organizations should retain:

- Incident record and detection timestamp.
- Severity, rationale, and severity change history.
- Trigger activated and assessment rationale.
- Send timestamp, sender, recipient, channel, and acknowledgement confirmation.
- Handover contents and referenced evidence.
- Retries, backup channels, and escalations upon non-response.
- Decisions, approvers, and rationale.
- Meeting minutes, update cadence, and action owners.
- Notifications to vendors, customers, or authorities per procedure.
- Downgrade decisions, escalation closure, and post-incident review.

Records must have consistent timestamps or explicit time zones, access controls, and retention periods. Evidence requires integrity protection and chain of custody for investigative or legal requests.

## 21. Testing and Maintaining the Escalation Policy

A policy is only useful if on-call staff can apply it under realistic conditions. Organizations should test:

- Are on-call rosters accurate and current?
- Do recipients acknowledge via primary and backup channels?
- Do alternates have sufficient permissions and information?
- Are triggers easy to understand and consistently applied?
- Do teams understand their roles and decision authority?
- Do communication channels work when primary systems are affected?
- Is handover information sufficient for receiving teams to act?
- Do external notification workflows reach the right approvers?

Testing formats:

- Tabletop exercises with hypothetical scenarios.
- Periodic roster checks and on-call confirmations.
- Controlled technical drills following playbooks.
- Testing backup channels and paging mechanisms.
- Reviewing records after real incidents.

Never run production-impacting exercises without approval, scope, safety plans, and halt procedures. Testing results must generate actions to fix rosters, triggers, deadlines, RACI, or playbooks.

### 21.1. Evaluation Metrics

- **Time to acknowledge:** time from sending escalation to recipient acknowledgement.
- **Time to engage:** time until specialist teams begin participating.
- **Escalation compliance:** percentage of escalations meeting internal rules and deadlines.
- **Missed escalation:** number of cases where a trigger was met without timely escalation.
- **False escalation:** number of unnecessary escalations under defined criteria; analyze causes without encouraging arbitrary downgrades.
- **Unreachable contact:** number of times recipients or channels were unreachable.
- **Handover completeness:** percentage of handover records containing required fields.
- **Repeated escalation failure:** count of recurring escalation errors.

Metrics should be segmented by severity and operating hours. Do not use KPIs in ways that incentivize teams to delay escalation or lower severity to hit targets.

## 22. Common Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Escalating only after full root cause is found | Loses time while impact can grow | Escalate early when serious triggers appear, clearly noting uncertainty |
| Severity based only on tool scores | Ignores data, business, and real scope | Assess multiple dimensions with human confirmation |
| Matrix lists only team names | Unclear whom to contact or who substitutes | Maintain on-call rosters, channels, and decision authorities |
| No rule for silent recipients | Incident stalls at one tier | Set acknowledgement deadlines, backup channels, and alternate paths |
| Confusing severity with priority | Inconsistent tiering | Record severity and handling order separately |
| Failing to designate an incident commander | Multiple teams issue conflicting directives | Designate a single coordination point |
| Over-sharing information | Increases data and evidence exposure risk | Apply need-to-know and approved channels |
| Letting technical teams decide external notices | May violate authority or obligations | Coordinate legal/privacy/compliance and spokespersons |
| Downgrading without sufficient evidence | Risk of missing remaining impacts | Set de-escalation conditions and require approval |
| Failing to log handover timestamps | Cannot prove SLA or accountability | Record timestamp, sender/recipient, and acknowledgement |
| Not testing rosters | Channels and on-call staff may fail when needed | Check periodically and exercise |
| Failing to update post-incident | Procedural errors repeat | Turn lessons into actions with owners and deadlines |

## 23. Practical Exercise

An organization receives notice from a cloud provider that an administrative service component shows signs of unauthorized access. The vendor is investigating and has not confirmed whether customer data is affected. Concurrently, internal SOC logs anomalous permission changes on an account integrated with this service. The service supports several critical business processes.

Design how to apply the escalation policy:

1. Identify whether each information source represents an event, alert, or incident, and why.
2. List triggers requiring immediate escalation.
3. Propose initial severity and facts needed to confirm or adjust it.
4. Identify L1, L2, L3 teams and leadership needed to participate.
5. Build handover contents across SOC, cloud team, vendor manager, and service owner.
6. Define how to handle non-response from the vendor or internal recipients by deadline.
7. List questions legal/privacy must verify before deciding external notifications.
8. Determine downgrade conditions, evidence, and approvers.
9. Propose lessons and metrics to evaluate post-incident escalation quality.

**Analysis Hints:** The vendor notice and anomalous permission changes are indicators that must be correlated into a potential incident assessment. Because the service is critical and signs involve access privileges, escalate immediately to incident response, cloud/IAM, vendor manager, service owner, and incident manager; do not wait for the vendor's full conclusion. Initial severity must consider service scope, changed permissions, accessible data, and disruption extent; clearly note unverified facts. If recipients fail to respond, use backup channels and escalate per the matrix. Legal/privacy determine roles, data, jurisdictions, contractual obligations, and applicable notification deadlines. Downgrade only when scope is understood, damage-limiting actions take effect, serious triggers are cleared, and an authorized person approves. Post-incident, evaluate vendor notification time, time to acknowledge, handover quality, and roster bottlenecks.

## 24. Checklist Before Publishing an Escalation Policy

- [ ] Scope of services, data, units, and vendors is defined.
- [ ] Event, alert, incident, major incident, and crisis are distinguished.
- [ ] Severity has criteria and examples tailored to the organization.
- [ ] Triggers by impact, capability, authority, and obligations are specified.
- [ ] Functional, hierarchical, external, and emergency escalation are defined.
- [ ] Deadlines for acknowledgement, start of handling, and updates are approved.
- [ ] Rules exist for non-responsive or unreachable recipients.
- [ ] Escalation matrix includes recipients, alternates, channels, and decision authority.
- [ ] Minimum handover contents are standardized.
- [ ] Incident commander and supporting roles are assigned.
- [ ] Customer/authority notification workflows are reviewed by legal/privacy/compliance.
- [ ] Primary and backup communication channels are protected and tested.
- [ ] Downgrade and escalation closure conditions are defined.
- [ ] Evidence, timestamps, and decision history are retained.
- [ ] Rosters, SLAs, playbooks, and policies have owners, versions, and review schedules.
- [ ] Exercise plans, metrics, and post-incident improvement mechanisms exist.

## 25. Conclusion

An escalation policy defines when an incident must escalate to specialist, management, or authorized executive tiers, who receives it, within what deadline they must respond, and what information must be handed over. An effective policy requires clear severity and trigger criteria, a matrix of recipients and alternates, rules for non-response, decision authority, secure communication channels, and traceable records. When the policy is tested, updated with organizational changes, and refined through incident lessons, organizations shorten response times, mobilize resources on time, and responsibly manage impacts and residual risks.
