# Incident Classification: Risk- and Evidence-Based Security Incident Classification

## 1. What Is Incident Classification and Why Is It Important?

In **incident response**, *incident classification* is the process of determining whether a security situation constitutes an incident requiring response, which behavioral/risk category it belongs to, how it affects assets and security objectives, and what its severity and handling priority are. Classification outcomes drive **who is responsible, who must be notified, which playbook is activated, how evidence is collected, and when response must be escalated**.

For example, three "failed login" alerts can lead to three different outcomes:

- A user enters the wrong password a few times with no additional indicators: **security event** or alert closed with justified rationale.
- Thousands of authentication requests targeting multiple accounts: **suspicious activity**, requiring credential-attack investigation; nature and impact are still under verification.
- Unusual login succeeds, followed by unauthorized administrative privilege assignment and sensitive data reads: sufficient basis to **declare a security incident**, classify under compromise/privilege abuse, and assess impact.

In the **Incident response** chapter of the **SECURITY_SECURITY_ASSURANCE** module, classification skill is a link in *security assurance*: connecting risks, security requirements, and security controls to triage, response decisions, investigative evidence, audits, and remediation. A sound assurance process must prove **why a situation was classified a certain way at the time of decision**, rather than merely storing a "Critical" label in a ticket.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish between an event, alert, suspicious activity, security incident, major incident, and data breach based on available evidence.
2. Classify **category**, **impact**, **severity**, **urgency**, **priority**, and **confidence** without conflating these attributes.
3. Propose incident declaration criteria and a severity matrix based on risk, assets, impact, and scope.
4. Organize triage, escalation, and reclassification as evidence evolves, especially when compromise is not yet certain.
5. Establish decision records, scenario testing, and metrics to evaluate incident response program effectiveness.

## 2. Shared Vocabulary: Event, Alert, Incident, and Breach

| Term | Practical Meaning | What Cannot Be Automatically Inferred |
|---|---|---|
| **Security event** | A recorded security-relevant activity or state | Not necessarily malicious or a violation |
| **Detection alert** | A signal matching rule conditions requiring review | Does not prove a real incident |
| **Suspicious activity** | A sequence of behaviors showing suspicious signs requiring further inspection | Does not confirm actor or impact |
| **Security incident** | An event confirmed or sufficiently substantiated per organizational criteria to activate security response | Does not necessarily mean full cause/scope is known |
| **Major/critical incident** | An incident assessed as having severe impact or requiring special coordination mechanisms | Does not equate to all data being exposed |
| **Data breach** | An incident involving a data security violation (e.g., unauthorized access/disclosure) under applicable legal/policy definitions and scope | Does not automatically determine specific notification obligations or deadlines |
| **Near miss / attempted compromise** | An attack or defect capable of causing harm that was blocked or has no proven impact | Does not mean zero risk or no investigation needed |

**Declaring an incident does not require knowing every fact.** For high risks, an organization can activate investigation and containment measures based on sufficiently credible evidence, then continue confirming damage levels. Conversely, an `alert` label should not be escalated to `incident` by default when data is lacking.

A successfully blocked action may still be treated by the organization as an incident if it meets criteria—such as a widespread attack campaign causing disruption, or abuse requiring reporting. Definitions and thresholds must reside in an **approved response policy** with rules for handling uncertainty.

### 2.1. Two Separate Questions

When opening a case, always answer two questions:

1. **Is this case an incident under policy?** Based on control violations/threats, attack indicators, actual or potential impact.
2. **If it is an incident, what type is it and how urgent is it?** Based on impact, scope, speed of progression, critical assets, spread potential, and related obligations.

Not being able to conclude question (1) does not mean ignoring the case. It can be kept in `under_investigation` status with an assigned owner, review deadline, and evidence preservation actions.

## 3. Core Classification Dimensions

These attributes serve different decisions. An incident management system should store **each field separately**, even if the UI summarizes them into a single priority badge.

| Attribute | Question | Example |
|---|---|---|
| **Category** | What is the behavior/incident type? | `identity.compromise`, `malware`, `data.exposure` |
| **Impact** | Which objectives/assets are harmed or at risk, and at what scale? | Customer data across multiple tenants may have been accessed |
| **Severity** | What is the overall seriousness per organizational risk criteria? | `SEV-1` per internal matrix |
| **Urgency** | How quickly must decisions be made to limit consequences? | Token remains active, unauthorized access ongoing |
| **Priority** | How should responders sequence this case ahead of other work? | `P1` requiring on-call mobilization |
| **Confidence** | How strong and complete is the evidence? | `high` with independent audit events, `low` with only a single weak IOC |

Additional fields may include **incident status**, **scope**, **data classification**, **regulatory/legal flags**, **business criticality**, **owner**, **environment**, **detection source**, **first observed**, and **time of declaration**.

**Severity and confidence are independent.** Potential loss of critical cryptographic material may require urgent handling even with partial intelligence; reports must state "severe potential impact, low/unclear confidence." Conversely, a minor event with high confidence need not be rated SEV-1.

**Severity and priority are also not identical.** Severity expresses impact/risk; priority coordinates resources based on urgency and context. Two organizations might assess the same severity yet prioritize differently due to remediation scope, ongoing operations, and escalation potential.

## 4. Taxonomy: Classifying Incidents by Behavioral Group

A taxonomy establishes a shared language across SIEM, tickets, dashboards, risk reports, and audits. It must have clear definitions, be version-controlled, and allow an incident to have **multiple related categories** while retaining a primary category if required by the system.

| Reference Category | Typical Signs / Cases | Evidence to Seek |
|---|---|---|
| **Identity / account compromise** | Unusual logins, exposed tokens, session hijack | Authentication audit, session/token history, MFA, associated devices |
| **Privilege misuse / escalation** | Self-granted permissions, unauthorized IAM policy changes | Actor/target, before/after role bindings, approval/change records |
| **Malware / ransomware** | Malicious code execution, file encryption, persistence | Endpoint telemetry, process tree, file changes, indicators and timeline |
| **Data access / exposure / exfiltration** | Unauthorized exports, public buckets, data flowing externally | Data audit, access path, object scope, outbound transfer, classification |
| **Application / API exploitation** | Vulnerability exploitation, authorization bypass, injection | Gateway/WAF, application logs, traces, evidence of data alteration |
| **Network intrusion / lateral movement** | Unauthorized access, host-to-host pivoting, remote execution | Flows, host authentication, privileged processes, EDR, network segmentation |
| **Denial of service / availability attack** | Overload attacks, critical service disruption | Traffic, error rates, service health, mitigation status |
| **Cloud / infrastructure misconfiguration abuse** | Exposed security groups, disabled auditing, abused service accounts | Control-plane audit, before/after configuration, access history |
| **Insider / third-party misuse** | Vendor or employee abusing privileges | Access logs, contracts/permission scope, approvals, work schedules |
| **Supply-chain / deployment compromise** | Modified artifacts, compromised pipelines, untrusted images | Build provenance, signing/checksums, CI/CD audit, deployment diffs |
| **Social engineering / phishing** | Phishing emails, credential theft, suspected BEC | Safely handled content, email headers, IdP, related transactions |
| **Policy/control violation** | Unauthorized logging disablement, bypassing required controls | Configuration, IAM, change tickets, exception register |

For example, a campaign of phishing → account takeover → privilege escalation → data export has a **primary category** of `identity.compromise` or `data.exfiltration` depending on policy and management goals; secondary tags capture the full chain of behavior. Do not create four separate incidents solely because four detection rules fired, unless evidence indicates separate events.

### Category Assignment Principles

- Label based on **evidenced behavior**, not merely the most aggressive hypothesis.
- Use `suspected`/`confirmed` or confidence indicators alongside unconfirmed categories.
- Separate **behavior type** from **consequence**: "ransomware" describes the method, while "loss of availability" describes the impact.
- Maintain taxonomy versions and a change process; do not mix old/new metrics without mapping.
- Allow `unknown` or `other_pending_review` during triage with a review deadline; avoid forcing data into the wrong category.

## 5. Assessing Impact via Assets and Security Objectives

First identify the affected **critical assets and security objectives**; then distinguish *confirmed* from *potential* impact.

### 5.1. Impact Dimensions

| Dimension | Question | Evidence |
|---|---|---|
| **Confidentiality** | Who could view/disclose what data without authorization? | Data access audit, data classes, access/export volume |
| **Integrity** | Were data, policies, or artifacts modified? | Diffs, checksums, version history, change audit |
| **Availability** | Is the service disrupted? How many users/tenants? | SLI/SLO, error rates, outage timeline, recovery |
| **Identity & control plane** | Were privileges and trust chains compromised? | IAM, key rotation, admin sessions, before/after permissions |
| **Business/operational** | Are transactions, revenue, critical services, or operational safety affected? | Business owner verification, halted services, broken workflows |
| **Privacy / contractual / legal** | Could personal data, contracts, or laws trigger obligations? | Data inventory, data categories, scope, legal/policy consultation |
| **Propagation / systemic risk** | Could it spread to other tenants, deployment regions, backups, or vendors? | Dependency graphs, lateral movement, shared controls, trusted integrations |

Impact can be recorded at two levels: `observed_impact` and `potential_impact`, with certainty levels. Example: **"No evidence of data access yet; admin key exposed and still active, so potential impact is very high."** This phrasing avoids both underplaying the situation and falsely asserting data theft.

### 5.2. Blast Radius and Time

Questions to answer during triage:

- How many accounts, devices, customers, tenants, environments, or regions show signs of impact?
- Does a compromised account only hold standard read permissions or full system administration rights?
- Is the activity ongoing, blocked, or unknown?
- Could shared assets such as secret stores, backups, IdP, CI/CD, or the control plane expand the scope?
- Does evidence cover sufficient observation time, or are log sources missing/disabled? If missing, uncertainty must be documented.

In multi-tenant systems, **a single account capable of affecting multiple tenants** may be more severe than multiple accounts restricted to sandboxes. Do not use event counts or alert counts as a direct proxy for blast radius.

## 6. Designing a Severity and Priority Matrix

**There is no single mandatory SEV-1…SEV-4 table for every organization.** The table below is an *internal policy example* for a customer-facing service system; security, operations, business, and compliance owners must approve appropriate criteria before use.

| Illustrative Severity | Qualitative Criteria | Example |
|---|---|---|
| **SEV-1 — Critical** | Severe impact on critical assets, multiple tenants, actively spreading incident, or significant risk of losing control | Control-plane admin compromised with ongoing unauthorized access |
| **SEV-2 — High** | Significant impact on critical data/services, bounded scope, requiring rapid coordinated response | One production tenant compromised with sensitive data access |
| **SEV-3 — Medium** | Limited impact, mitigations in place or no major consequences seen, still requires investigation/remediation | A low-privilege account compromised but quickly disabled, limited scope |
| **SEV-4 — Low** | Bounded situation, minimal impact, handled via standard workflow | Blocked exploitation attempt, no sign of intrusion and no disruption |

Assign a **final level** only after weighing confirmed or reasonably inferred risk from available data. If a scenario has no observed consequences yet but carries high propagation risk, severity may still be high; state the `potential_impact` basis clearly.

### 6.1. Illustrative Impact × Urgency Matrix

An organization can use this table as a starting point to determine **operational priority**:

| Impact \ Urgency | Immediate (ongoing / escalating) | Soon (risk of recurrence or containment needed) | Scheduled (stabilized / controlled) |
|---|---|---|---|
| **High** | P1 | P1/P2 per approved rules | P2 |
| **Medium** | P2 | P2/P3 | P3 |
| **Low** | P3 | P3/P4 | P4 |

Cells like `P1/P2` or `P2/P3` require supplemental criteria (e.g., privileged accounts, data volume, critical vendors, notification obligations). Do not leave analysts guessing case-by-case without guidance. **Priority is an input to coordination**; triage, response, and notification deadlines must be issued separately by the organization, not extrapolated from an example table.

### 6.2. Automatic Escalation Triggers

Policies may establish **escalation triggers**, for example:

1. Platform privileged account compromised and not yet revoked.
2. Signs of unauthorized access to or transfer of sensitive data.
3. Actively spreading malware or ransomware affecting recoverability.
4. Activity capable of affecting multiple tenants or shared infrastructure.
5. Disabling, tampering with, or loss of core audit sources during suspicious activity.
6. Risks to human safety, essential services, key partners, or urgent contractual/legal obligations.

Triggers must be codified in policy with owners and recorded rationales. **A low-confidence signal with massive potential consequences** should be escalated to authorized decision-makers rather than automatically downgraded due to lack of evidence.

## 7. Triage and Incident Declaration Workflow

A foundational workflow deployable in a SOC or SRE/SecOps team:

```mermaid
flowchart TD
    A["Alert, user report, threat intel, or audit finding"] --> B["Create case and preserve raw data"]
    B --> C["Verify source, signal, and preliminary scope"]
    C --> D{"Meets incident criteria or risk requiring response?"}
    D -- "Unclear" --> E["Under investigation: owner + review deadline + protect evidence"]
    D -- "No, substantiated" --> F["Benign / informational; close with rationale"]
    D -- "Yes" --> G["Declare incident + timestamp + decision-maker"]
    E --> C
    G --> H["Category, impact, severity, urgency, priority, confidence"]
    H --> I["Escalation + coordination + playbook"]
    I --> J["Verify scope, containment, recovery"]
    J --> K{"Did evidence or impact change?"}
    K -- "Yes" --> H
    K -- "No" --> L["Track to closure and post-incident review"]
```

### 7.1. Step 1 — Intake and Source Verification

Receive cases from SIEM/EDR, alerting systems, employees, customers, vendors, bug reports, threat intelligence, or audits. Record `case_id`, intake timestamp, source, contact, preliminary assets/scope, and raw information per security policy.

Verify whether the signal is synthetic data, a duplicate, or a pipeline error. Also examine whether the event could be **under active exploitation**, not just whether the rule syntax is valid.

### 7.2. Step 2 — Minimum Evidence Collection

Cross-reference sources of varying trustworthiness:

- Authentication/authorization audits and permission change history.
- Application, endpoint, network, and cloud control-plane logs.
- Resource state, configuration versions, data changes, and service impact.
- Approval/change tickets, asset ownership records, business impact.
- Telemetry freshness, data loss points, and clock skew.

Client-asserted events (e.g., an `X-User-Id` header or an arbitrary IP address in a payload) must not be treated as verified identity. Investigation may proceed with incomplete evidence, but source quality must be explicitly noted.

### 7.3. Step 3 — Declaration Decision

Define **declaration criteria** for each risk group, for example:

> Declare an incident when there is evidence of unauthorized access to a production account, an unapproved effective privilege change, malicious code execution on a critical asset, or when combined signals strongly indicate a serious compromise requiring immediate containment.

Do not use a weak IOC or raw alert count as the sole criterion. At the same time, do not wait for full forensics if delaying containment could significantly increase impact.

Specify **who has declaration authority**, who can raise severity, who confirms closure, and on-call backup mechanisms when authorized personnel are unavailable. This workflow must be documented in the incident response policy and exercised.

### 7.4. Step 4 — Classify and Coordinate

Record category, `observed_impact`, `potential_impact`, severity, urgency, priority, confidence, and scope. Link the corresponding playbook; assign an incident commander/coordinator and technical owners. If personal data or notification obligations may be involved, bring legal/privacy in early per policy; do not let a `data_breach=true` field automatically create a legal conclusion.

### 7.5. Step 5 — Controlled Reclassification

Reassess upon significant events: discovering a second compromised admin account, proving data export, regaining key control, or narrowing scope via new evidence. Record **change history** instead of silently overwriting the prior severity; this preserves auditability and response-time measurement.

## 8. Uncertainty and Confidence in Incident Classification

Initially, much information is hypothetical. Clearly separate:

- **Observed fact:** an action/event from a verified source; e.g., an API key was used from an unapproved workload.
- **Analyst inference:** deduction based on facts; e.g., the key was likely stolen.
- **Unknown:** insufficient telemetry to verify who acted or what data was accessed.
- **Competing hypotheses:** legitimate un-ticketed action; compromise; permission sync bug.

Confidence levels `low`, `medium`, `high` can be used if consistently defined:

| Reference Confidence Level | Basis |
|---|---|
| **Low** | Single weak signal, source lacking context or unverified |
| **Medium** | Multiple consistent indicators, though legitimate explanations remain or sources are incomplete |
| **High** | Trusted source data, independent corroboration, and clear behavioral indicators |

**High confidence does not mean absolute certainty.** For events that do not prove whether data was exported, record `exfiltration=unconfirmed` alongside reviewed evidence; do not turn "no export logs" into "proven no export," especially when retention or logging coverage is insufficient.

A concise yet rigorous record might read:

> 14:20 UTC, confirmed role `platform-admin` was granted to an account outside the approval workflow; control-plane audit shows the change took effect. Not yet determined whether this privilege was used to access data. Category `privilege_escalation`; observed impact: IAM integrity; potential impact: multi-tenant; confidence on role grant: high; confidence on data access: unknown. Recommend SEV-1 per policy because the privilege remains active.

This phrasing enables early response and updates as new evidence emerges.

## 9. Structured Classification Record Example

The following YAML example is an **illustrative model** for internal communication, not a mandatory format of any specific incident management tool:

```yaml
case_id: IR-2026-018
status: declared
declaration:
  at: "2026-11-28T07:42:00Z"
  authorized_by: "on_call_incident_lead"
  rationale: "Unapproved privileged role grant confirmed in control-plane audit"
classification:
  taxonomy_version: "security-incident-v1"
  primary_category: "identity.privilege_escalation"
  related_categories:
    - "cloud.iam_change"
  severity: "SEV-1"
  urgency: "immediate"
  priority: "P1"
  confidence:
    privilege_grant: "high"
    data_exfiltration: "unknown"
scope:
  environment: "production"
  affected_tenants: "unknown"
  affected_assets:
    - "shared-identity-service"
impact:
  observed:
    - "Unapproved administrative role binding"
  potential:
    - "Cross-tenant administrative access"
  not_yet_confirmed:
    - "Data access or export"
response:
  incident_commander: "security_on_call"
  playbook: "privileged-account-compromise"
  review_due: "As required by internal incident policy"
evidence:
  - "iam-audit-event-id-82"
  - "role-binding-diff-17"
history:
  - at: "2026-11-28T07:42:00Z"
    action: "Declared and classified SEV-1"
    reason: "Privileged grant without approval, active production access"
```

In real systems, `evidence` should point to records/objects in an access-controlled repository rather than attaching secrets, tokens, or raw personal data to broadly distributed tickets. `review_due` and SLAs must be replaced with concrete values from approved policy, never letting pseudocode run into automated workflows.

### Fields That Must Not Be Omitted

| Field | Why Needed |
|---|---|
| **First-seen**, detected, alert received, declared, containment timestamps | Measure latency and reconstruct timeline; never substitute one milestone for another |
| Actor/target/asset/tenant, with verification status | Avoid investigating the wrong subject and misjudging scope |
| Rule ID, rule version, data source, query/snapshot ID | Enable detection reproduction and false-positive checks |
| Observed and potential impact | Separate actual damage from potential risk |
| Category, confidence, severity, priority, rationale | Explain the response decision at that point in time |
| Approvers and change history | Audit accountability and escalation decisions |
| Communication channels, stakeholders, playbook, owner | Operate coordinated response effectively |
| Data/retention/legal flags | Route to appropriate teams to assess obligations when needed |

## 10. Three Practical Classification Scenarios

### Scenario A — Blocked Password Spraying

**Initial data:** IdP records hundreds of failed authentications targeting multiple accounts from a group of network addresses. No successful logins observed; MFA/lockout functioned normally.

**Assessment:**

- Category: `identity.credential_attack` (suspected/observed attempts).
- Observed impact: increased authentication load, no account compromise observed.
- Potential impact: compromise if valid credentials exist or sources are incomplete.
- Confidence: high regarding *login attempts occurred*, lower on attribution and attacker objective.
- Classification decision: may be a suspicious campaign or low/medium security incident depending on policy thresholds, impact, and whether the campaign is ongoing.

**Assurance point:** verify completeness of IdP sources, false negatives due to distributed IPs, MFA protection strength, and post-campaign successful logins. Do not claim "completely safe" solely from a window with no observed successes.

### Scenario B — Cloud Data Store Accidentally Set Public

**Initial data:** IaC drift reports a bucket had public-read permissions for 12 minutes before being fixed. No corresponding cloud access logs exist for those 12 minutes.

**Assessment:**

- Category: `data.exposure` or `cloud.misconfiguration`; do not assert `data.exfiltration`.
- Observed impact: misconfigured access control took effect; data objects were potentially publicly readable.
- Potential impact: seriousness depends on data type, actual access path, breadth of potential readers, and exposure duration.
- Confidence: high regarding configuration state; unknown whether external parties accessed it.
- Priority: elevated if containing sensitive data, currently public, or lacking logs to verify.
- Escalation: privacy/legal evaluates obligations per applicable data and regulations if a breach may have occurred.

**Assurance point:** preserve the change diff, exposure window, data inventory, test external access permissions in an appropriate environment, assess logging gaps, and plan remediation. **"No access logs" when logging was disabled does not prove no access occurred.**

### Scenario C — Admin Token Exposed in CI/CD

**Initial data:** secret scanning finds an active token in a build artifact downloadable by a broad group. Logs also show several uses of the token from legitimate runners; no access from unfamiliar devices observed.

**Assessment:**

- Category: `credentials.exposure`; if unauthorized use is seen, add `identity.compromise`/`supply_chain`.
- Observed impact: broadly scoped token placed in an improper location.
- Potential impact: an attacker could use administrative privileges in production.
- Confidence: high regarding exposure; unknown whether token was copied/abused.
- Urgency: high if the token remains active, with high impact even before malicious use is observed.
- Response: revoke/rotate token per playbook, identify dependent systems, review access logs, investigate exposure window and scope.

**Assurance point:** do not wait for proof of exfiltration before handling an exploitable token. At the same time, do not report "the attacker accessed production" without evidence.

## 11. Escalation, Roles, and Communication

An incident classification is valuable when immediately tied to a response path. For severe situations or those involving multiple teams, clear assignments are required:

| Role | Primary Responsibilities |
|---|---|
| **Triage analyst/on-call** | Intake, source verification, preliminary classification, record decisions, raise escalation |
| **Incident commander/lead** | Determine coordination cadence, severity within authority, mobilize teams, provide status updates |
| **Technical responders** | Verify indicators, contain, collect forensic evidence, execute controlled recovery |
| **Service/business owner** | Identify assets, customer scope, business damage level, recovery priorities |
| **Privacy/legal/compliance** | Assess affected data, contractual/legal obligations, notification content/timing |
| **Communications/stakeholder lead** | Align internal, customer, and partner messaging via authorized spokespersons |
| **Security assurance/risk owner** | Verify classification basis, control effectiveness, remediation evidence, improvement lessons |

Job titles may vary across organizations; the core requirement is **unambiguous authority**. Backups must exist when on-call personnel are absent, along with functional escalation channels if primary chat/email systems are affected.

### 11.1. Communication Milestones to Distinguish

- **Initial notification:** what is being investigated, which source is trusted, and who is handling it.
- **Incident declaration:** which criteria were met, timestamp, category, and current severity/priority.
- **Material change:** additional affected assets, evidence of data access, containment steps, or severity change.
- **Situation update:** verified facts, unknowns, next actions, next update time.
- **Resolution/post-incident:** containment/recovery criteria met, residual risks, required remediations.

When personal data impact is suspected, **do not assign generic reporting deadlines or notification requirements across all jurisdictions**. Obligations depend on applicable location, data, organization type, time of awareness, and contracts; legal/privacy must determine and document substantiated decisions.

## 12. Reclassification Based on New Evidence

Incidents can expand or narrow during investigation. Adjusting severity is normal, provided history and rationale are preserved.

```mermaid
sequenceDiagram
    participant SOC as SOC / Analyst
    participant IC as Incident lead
    participant ENG as Engineering / IR
    participant REG as Privacy / Legal
    SOC->>IC: Alert and preliminary classification
    IC->>ENG: Verify scope, source, and impact
    ENG-->>IC: Evidence: admin privileges are active
    IC->>SOC: Declare incident; SEV-1 per policy
    ENG-->>IC: New evidence: privileges revoked, no data access seen
    IC->>REG: Request assessment of data scope and obligations
    REG-->>IC: Conclude verified scope and unknowns
    IC->>SOC: Reclassify if policy criteria are met
    SOC->>SOC: Preserve original history of milestones/sources/rationale
```

Key principles:

1. **Preserve before/after values:** category, severity, priority, scope, confidence.
2. **Record new evidence:** records, hashes, evidence repository links, authorized decision-maker.
3. **Controlled re-notification:** stakeholders who received prior escalation must be updated on material changes.
4. **Do not alter old timelines:** keep `first_seen`, `declared_at`, `reclassified_at`, `contained_at` true to the facts at the time.
5. **Do not downgrade prematurely:** only lower severity when criteria genuinely change and an authorized person confirms; missing logs are not grounds for downgrading.
6. **Allow case reopening:** when new indicators emerge or prior conclusions are refuted.

To avoid mismeasuring effectiveness, organizations must decide whether to report by **initial severity**, **peak severity**, **final severity**, or multiple fields, rather than keeping only the final level and erasing the fact that a SEV-1 occurred.

## 13. Evidence Preservation and Chain of Custody

Incident classification ties directly to investigative decisions and evidence. If a system is expected to demonstrate security assurance, every major conclusion must trace back to **source, timestamp, collector, and method**.

### 13.1. Evidence Quality

- **Authenticity:** which system emitted the event, and could it be spoofed or altered?
- **Integrity:** are originals protected; are copies/exports checksummed/hashed where appropriate?
- **Completeness:** are any time windows, endpoints, tenants, regions, or log sources missing?
- **Correlation:** do `event_id`, `request_id`, actor, asset, and correlation connect accurately on the timeline?
- **Timing:** are clocks synchronized, source/ingest timestamps captured, and any clock skew documented?
- **Access restriction:** who is permitted to view PII, secrets, customer data, or forensic images?

**Chain of custody** is especially important for sensitive investigations: record who created/received/transferred evidence, timestamp, purpose, storage location, appropriate integrity hashes, and access permissions. Do not treat a hash alone as proof of source authenticity; if the source was compromised, the hash of a forged record will still match.

### 13.2. Auditable Decision Recording

Example decision table:

| UTC Time | Fact | Impact on Classification | Decision-Maker |
|---|---|---|---|
| 09:10 | EDR alerts on unusual commands on a host | Open `under_investigation`, confidence medium | SOC on-call |
| 09:18 | Process tree and IAM audit show unauthorized admin token use | Declare `identity.compromise`, raise to P1 | Incident lead |
| 09:32 | Same token found accessing 3 tenants | Expand scope, retain SEV-1 | Incident lead |
| 10:05 | Token revoked, no remaining active sessions confirmed via available sources | Ongoing impact reduced; data inconclusive | IR lead |
| 11:20 | Data audit verifies customer data access | Add category `data.access`, privacy/legal review | Incident lead + privacy |

These milestones are fictional examples. In practice, link each row to an event ID and evidence source, and clearly record *what cannot yet be concluded*.

## 14. Testing and Demonstrating That Incident Classification Works

A policy packed with SEV labels that is never exercised, lacks on-call coverage, or fails to record decisions is insufficient to prove incident response capability.

### 14.1. Assurance Requirements Matrix

| ID | Testable Requirement | Evidence to Retain | Test |
|---|---|---|---|
| **IC-01** | Incidents are distinguished from alerts per approved criteria | Incident declaration policy, triage records | Generate benign alert and compromise alert; verify different decisions |
| **IC-02** | Categories follow a defined, versioned taxonomy | Taxonomy, sample tickets/cases | Classify phishing → account takeover → data access sample |
| **IC-03** | Severity/priority reflect impact and urgency | Matrix, severity rationale, impact assessment | Compare single sandbox host case vs production control-plane case |
| **IC-04** | Incomplete-data cases retain an owner and review | `unknown`/`inconclusive`, timeline, review due | Simulate missing IdP logs; still escalate when risk is high |
| **IC-05** | Valid escalation paths and decision-makers exist | On-call roster, escalation log | After-hours P1 tabletop exercise |
| **IC-06** | Classification changes are logged and communicated | Audit history, stakeholder updates | Inject multi-tenant impact evidence and check reclassification |
| **IC-07** | Incident evidence is protected | Evidence inventory, access audit, chain of custody | Attempt access with unauthorized account and verify sample hashes |
| **IC-08** | Privacy/legal obligations are assessed when relevant signs appear | Assessment memo, authorized decision | Simulate public bucket containing sensitive data |
| **IC-09** | Case closure conclusions have criteria and evidence | Closeout report, corrective actions, owner | Attempt closing case while token remains active, check block/approval controls |

### 14.2. Recommended Tests

**Tabletop exercise:** simulate an incomplete-information scenario. SOC, engineering, legal, and business owners practice decision authority, severity, priority, communication channels, and unresolved risks.

**Detection-to-incident drill:** generate safe test signals in an appropriate environment, measuring `event_time → alert_time → triage → declaration → escalation`. Verify categories and evidence carry through without getting lost.

**Scenario replay:** give anonymized/labeled case records to different analysts. Two independent analysts should arrive at reasonably consistent classifications per the rubric; if they diverge, review definitions/thresholds or escalation criteria.

**Missing-data test:** intentionally simulate unavailable log sources or approval records. Verify `unknown` status, assigned owner, and visibility-degradation alerting; do not auto-classify as benign.

**Reclassification exercise:** after declaration, inject new evidence of multi-tenant and sensitive data impact. Verify change history, notifications, and new decisions issued by owners.

### 14.3. Quality Measurement

| Metric | Purpose | Limitations to State |
|---|---|---|
| Time to triage/declaration | Reflects decision speed | Must clarify start milestones and case types |
| Rate of cases missing owner/category/rationale | Measures record quality | Does not indicate whether decisions were right or wrong |
| Rate of reclassification with rationale and evidence | Auditability | High reclassification is not necessarily bad |
| Inter-analyst consistency in simulations | Reflects rubric quality | Depends on scenario difficulty and training level |
| Rate of severity revised after post-incident review | Identifies classification issues | Must separate new information from initial misclassification |
| Escalation time per policy | Verifies on-call execution | Depends on priority level and organizational conditions |
| Rate of cases with data/legal assessment when needed | Ensures proper routing | Metric depends on accurate trigger conditions |
| Rate of alerts closed with evidence-backed rationale | Triage quality | Cannot infer recall for undetected incidents |

Target timeframes should be set by the organization itself based on risk, on-call capacity, and service commitments. Do not publish an arbitrary SLA as a "mandatory standard." Measuring by severity and asset type avoids letting averages obscure critical cases.

## 15. Common Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Calling every alert an incident | Reporting noise, escalation overload | Separate declaration criteria and investigation states |
| Waiting for 100% proof before reacting | Lost containment time | Rules for handling high-impact uncertainty |
| Severity = alert count | Misjudges blast radius and CIA impact | Base on assets, impact, spread potential, time |
| Confusing confidence with severity | Unjustified downgrades when logs are missing | Record confidence separately per hypothesis |
| Recording one category for multi-step campaigns | Loses attack chain and cause | Primary + related categories |
| Recording data exposure = data exfiltration occurred | Misreports consequences | Separate exposure, access, and confirmed exfil |
| Relying on one potentially disabled audit source | Insufficiently evidenced conclusions | Independent corroboration, record logging gaps |
| Storing only final severity | Cannot reconstruct decisions and latency | Audit history of initial/peak/final severity |
| Lacking clear owner and declarer | Delayed escalation, ambiguous authority | RACI/on-call and backup paths |
| Lowering severity after containment without checking residual risk | Misses impact that already occurred | Distinguish ongoing risk from confirmed impact |
| Concluding notification obligations from a label alone | Legal/contractual errors | Route to privacy/legal to assess per scope |
| Closing cases without tracking corrective actions | Weak controls recur | Post-incident review, owner, deadline, and verification |

## 16. Practice Exercise

A multi-tenant SaaS platform receives three pieces of information within 20 minutes:

1. SIEM reports a successful login to a service admin account from an unrecognized workload.
2. IAM control-plane audit records a role change for a new account with no corresponding approval found.
3. The data access dashboard shows no exports, yet the audit source experienced a gap during the suspicious window.

Operations verifies the new role has taken effect on shared production infrastructure; the admin token remains active. An engineer claims this is a legitimate test but has not provided a change ticket.

**Tasks:**

1. Identify each fact, inference, unknown, and competing hypothesis. Do not label as malicious based on unsubstantiated claims, nor treat the "legitimate test" statement as confirmation.
2. State the decision on whether to declare an incident based on **proposed criteria**; document policy assumptions if needed.
3. Assign primary/related categories, observed/potential impact, severity, urgency, priority, and independent confidence. Explain why.
4. Sketch a decision timeline with `first_seen`, `detected_at`, `declared_at`, at least one plausible reclassification milestone, and who holds decision authority.
5. List evidence to preserve: IAM event IDs, authentication audit, role diff, change approval, logging health, token privileges, data access, and business owner verification.
6. Propose a playbook and escalation to IAM, cloud, IR lead, business owner, and privacy/legal if data-related signs appear.
7. Write at least two tests to prove the classification process works: one benign case with a valid change ticket and one unauthorized admin privilege grant; add one missing-log test.
8. Write a one-sentence **assurance claim** with scope and evidence limitations, such as: "At time X, the process classified and escalated an anomalous IAM change per rubric Y; data access scope remains unconfirmed due to missing logs during window Z."

**Evaluation criteria:** the answer explains **why the decision was made**, what data supports it, what is unknown, what response was triggered, and what information could alter the classification. A standalone SEV/P1 label is not a complete classification.

## 17. Takeaways

Incident classification is an **accountable security decision**, built from evidence and risk assessment at each point in time. Reliable incident response requires distinguishing alerts from incidents; managing category, impact, severity, urgency, priority, and confidence separately; tying them to authorized owners and playbooks; preserving reclassification history; and verifying the process through exercises and evidence audits. This is how real incidents connect back to security controls, risk management, and **continuous security assurance** across development and operations.
