# Incident severity classification

> **Chapter:** Data Incidents and Breaches  
> **Context:** Privacy protection across the entire personal data lifecycle: purpose definition, data minimization, transparent notice, data subject rights, Privacy by Design, sharing management, retention, data deletion, and privacy impact assessments.

## 1. Why classify incident severity?

Not every security alert carries the same consequences. A failed query may be a simple technical glitch; a misdirected email may expose one person's address; whereas making health records of many individuals—including children—publicly accessible can pose severe risks to their privacy and safety.

**Incident severity classification** helps an organization decide priority levels, who must be involved, response scope, resources to mobilize, and when legal obligations must be evaluated. Good classification must reflect **impact on people and data**, not merely server damage or the number of error log lines.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the focus is on incidents involving **personal data**: data whose confidentiality, integrity, or availability may be compromised during collection, use, sharing, retention, and deletion. Severity is determined based on the actual situation and potential for harm, even when initial information is incomplete.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish among an anomalous event, an information security incident, and a personal data breach.
2. Gather minimum facts to assess severity without exposing additional data.
3. Apply criteria: data categories, sensitivity, number of affected individuals, identifiability, extent of unauthorized access, consequences, and mitigability.
4. Apply an illustrative severity matrix and identify cases requiring urgent escalation.
5. Distinguish **response priority** from **reporting/notification obligations** under applicable law.
6. Update classifications based on new evidence, document decisions, and coordinate across appropriate roles.

## 2. Concepts that must be distinguished

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event** | Something that occurs and is recorded by systems or people; not necessarily an incident. | Multiple failed logins or an access-permission alert. |
| **Information security incident** | An event or series of events affecting or threatening the confidentiality, integrity, availability, or secure operation of systems. | Compromised admin account, ransomware, service under attack. |
| **Personal data breach** | A security incident leading to or risking the destruction, loss, alteration, unauthorized disclosure of, or unauthorized access to personal data, as defined by applicable law. | Customer data file made public; an unauthorized person reads medical records. |
| **Near miss** | An event that nearly caused harm, but controls blocked it before a confirmed breach occurred. | Discovering overly broad file-sharing rules before sensitive files are uploaded. |
| **Severity** | Assessment of impact and urgency to guide response operations. | SEV-1 requires emergency response mobilization; SEV-3 follows tracked remediation workflows. |
| **Likelihood / evidence confidence** | Degree of certainty about a breach hypothesis, distinct from consequences if the breach is real. | Unverified whether anyone downloaded data, yet a sensitive file is publicly exposed online. |
| **Reporting/notification obligation** | Legal determination based on incident type, risk thresholds, scope, and applicable deadlines. | May require notifying competent authorities or affected individuals under regulations. |
| **Priority** | Order of resource mobilization, factoring in ongoing spread and time sensitivity to contain. | An active leaked credential requires immediate revocation even before counting exposed records. |

**Core note:** A security incident is not necessarily a personal data breach; conversely, a business error without malware can still cause a data breach—for instance, sending records through the right system to the wrong recipient. Preliminary classification must reflect uncertainty and be updated as evidence arrives.

### 2.1. Three forms of impact on data

- **Loss of confidentiality:** Unauthorized parties can read, copy, or receive data. For example, a bucket storing identity documents is opened publicly.
- **Loss of integrity:** Data is altered, mismatched, or corrupted. For example, lab test results are attached to the wrong patient's record.
- **Loss of availability:** Authorized parties cannot access data when needed. For example, malware renders treatment records inaccessible for a meaningful period.

An incident can affect all three simultaneously. **Privacy incidents are not limited to external data leaks**; loss or corruption of personal data can also harm the individuals involved.

### 2.2. Severity vs. handling status

`SEV-1` denotes impact level, whereas `investigating`, `contained`, `recovering`, and `closed` are handling statuses. Once a system is isolated, the incident may no longer spread, yet it retains a high severity level because consequences have already occurred. Do not downgrade severity merely to reflect remediation progress.

## 3. Information needed at initial classification

You do not need every answer before responding. Upon spotting concerning indicators, the on-call team must **stop ongoing risk and notify the right people** while gathering evidence.

| Question | Example facts to record | Why it affects severity |
| --- | --- | --- |
| What happened, and when? | Alert ID, first detection, suspected onset time | Determines urgency, exposure duration, and timeline for obligation review. |
| Which data is involved? | Medical records, contact details, location history, tokens | Sensitivity and misuse consequences differ significantly. |
| Who does the data belong to? | Customers, employees, children, specially protected persons | Vulnerable subjects may suffer greater harm. |
| How many people/records? | Estimated count, min–max range, confidence level | Scale of impact; unknown figures must be recorded as unknown. |
| Can individuals be identified? | Direct names, identifiers, linkability, decryption keys | Re-identification/linkability changes the risk profile. |
| Who accessed or could access it? | Misdirected recipient, internal account, external party, public Internet | Level of control over recipients and spread potential. |
| What evidence exists of use/copying? | Audit events, queries, requests, file downloads, partner notices | Determines actual scope, though missing logs do not prove zero access. |
| How was the data protected? | Encryption and key management, tokenization, authorization, TTL | Effective controls may lower exploitation risk; must be verified in practice. |
| Consequences for people? | Fraud, financial loss, tracking, stigma, delayed care | Central factor in privacy incident classification. |
| Is the incident ongoing? | Endpoint still public, account still active, mis-sending continues | Demands immediate containment priority. |
| Is data at third parties? | Analytics vendors, CRMs, delivery partners | May expand scope, reduce control, and add coordination duties. |
| What legal reviews are needed? | Jurisdictions/subjects involved, contracts, sector data | Notification duties may run on specific statutory timelines. |

**Do not copy all exposed data into the incident ticket to prove severity.** Use reference IDs, data categories, estimated record counts, sanitized examples, and controlled evidence locations. Original evidence must be protected per investigation procedures.

## 4. Criteria for determining severity

Never assess based on a single indicator. Few records do not imply low impact; many records do not automatically carry equal consequences if content, exploitability, and recipients differ.

### 4.1. Nature and sensitivity of the data

Data typically requiring stringent evaluation includes health records, financial details, identity documents, biometrics, passwords/tokens, precise location, intimate private-life details, and data capable of causing discrimination. Data concerning children or vulnerable individuals can also elevate impact.

For example, leaking a list of technical error codes containing no personal data differs from leaking a student roster with home addresses and counseling notes. Check **free-text fields, images, attachments, and inferred attributes** too, as they may hold sensitive information not obvious from the schema.

### 4.2. Scale, duration, and spread

Consider the number of affected individuals, number of fields, historical span, number of services/recipients involved, whether data was downloaded or copied, and revocability of copies.

For instance, an API bug displaying one customer's address to another user for a few seconds may have limited scope; a public link existing for months or data synced to multiple partners is harder to control. However, **brief public exposure can still be severe** if data is extremely sensitive or was downloaded.

### 4.3. Identifiability and exploitability

Emails, phone numbers, app IDs, and timestamps can be linked with other datasets. Evaluate whether recipients can identify individuals and use the data for phishing, tracking, account takeover, or other harm.

An export encrypted strongly with independently protected keys and no evidence of key exposure may carry lower risk than an equivalent plaintext export. Still, assessment must verify the algorithm, implementation, keys, logs, backups, and recipient readability. **An "encrypted" label does not automatically lower severity.**

### 4.4. Data subjects and real-world harm

Risk can rise sharply when involving children, patients, domestic-abuse survivors, individuals at risk of stalking, dependents, or data revealing sensitive personal circumstances. Harm may include financial loss, physical safety threats, stigma, reputational damage, loss of service access, or long-term effects.

### 4.5. Ongoing status and containability

Ongoing unauthorized access must be blocked immediately, even before affected counts are known. Exposed public endpoints, compromised accounts, or leaked API keys can cause an incident to escalate rapidly. Conversely, retrieved data with independent confirmation that the recipient ceased processing may reduce certain risks, though it does not erase past consequences.

## 5. Illustrative incident severity matrix

Many organizations use four levels; this lesson uses **SEV-1 through SEV-4** for illustration. This is an **operational reference framework**, not a standardized legal classification or fixed requirement for all organizations.

| Level | Typical characteristics | Initial actions | Participants |
| --- | --- | --- | --- |
| **SEV-1 — Critical/Emergency** | Indicators of massive harm to rights/interests or safety; highly sensitive data at severe risk of exploitation; large-scale and still-spreading exposure; active attack with major impact potential. | Trigger emergency response; stop spread, preserve evidence, engage privacy/legal leads and authorized leadership immediately per procedure. | Incident commander, security/IR, engineering, privacy/DPO, legal, communications as needed, system owner. |
| **SEV-2 — High** | Significant unauthorized access/disclosure of personal data; sensitive data or vulnerable subjects; high risk of harm, though relatively localized or without extreme impact observed yet. | High-priority handling; form investigation team, block source, analyze scope, and assess timely notification obligations. | Security/IR, owner, privacy/legal, and relevant teams. |
| **SEV-3 — Medium** | Limited scope, less sensitive data, manageable risk of harm; still shows breach indicators or uncertainty requiring investigation. | Remediate via prioritized workflow, monitor, collect evidence, conduct privacy review, and adjust level if new evidence emerges. | System owner, security, privacy per trigger criteria. |
| **SEV-4 — Low** | Minimal impact indicators, very narrow scope, effective risk-reduction controls verified, and no signs of notable harm. | Log, verify, fix root cause, monitor, and close once sufficient evidence is gathered. | Operations/owner teams and control leads per procedure. |

**Warning:** "We don't know if anyone read it" is not evidence for assigning SEV-4. If scope and impact remain unverified, record a **provisional classification** and err on the side of caution based on risk indicators, especially when sensitive data may be publicly exposed.

### 5.1. When to escalate immediately

The following indicators should trigger immediate notification workflows and higher-tier review without waiting for scoring calculations:

- Evidence or credible indicators that sensitive records of many people—especially children—were made public or taken without authorization.
- Active credentials/keys leaked with potential to unlock bulk access to personal data.
- Incident could pose a direct threat to physical safety, location tracking, coercion, or severe stigma.
- Attackers retain an access path and data extraction may still be ongoing.
- Altered/lost data risks causing users to receive wrong decisions, delayed medical care, or loss of essential services.
- Multiple systems, vendors, or markets are involved such that scope can expand rapidly.

These are **mobilization and assessment triggers**, not an automatic conclusion that an incident is definitely SEV-1 or legally notifiable under every law.

### 5.2. Cases where record count should not be the sole criterion

A single record containing the name and shelter address of someone facing violence can create grave danger even though only one person is affected. Meanwhile, a large volume of encrypted records with truly independent, uncompromised keys may present a different exploitation risk. Both require evidence-based evaluation of **data type, recipients, usability, consequences, and actual controls**.

## 6. Triage and initial classification workflow

### 6.1. Decision flow

```mermaid
flowchart TD
    A[Detect alert or report] --> B[Check immediate safety and log timestamps]
    B --> C{Indicators of impact on personal data?}
    C -->|Unclear| D[Mark suspected; investigate with priority]
    C -->|Yes| E[Gather data types, subjects, scope, accessibility]
    D --> E
    E --> F{Signs of major harm or ongoing spread?}
    F -->|Yes| G[High priority; engage accountable owners]
    F -->|No or insufficient| H[Evaluate matrix, assign provisional level]
    G --> I[Contain, preserve evidence, assess obligations]
    H --> I
    I --> J[Re-evaluate upon new evidence]
    J --> K{Impact or scope changed?}
    K -->|Yes| E
    K -->|No| L[Document decision, continue remediation]
```

This diagram reflects two principles: **containing active risk does not wait for final classification**, and **classification can always be updated**. A system lacking sufficient logs must be investigated further rather than assumed safe.

### 6.2. Execution steps

1. **Intake and assign incident ID:** Record reporting source, awareness time, involved systems, on-call responder, and a brief description free of raw personal data.
2. **Check ongoing impact:** If data remains public, accounts are abused, or mis-sharing continues, execute authorized containment per runbook.
3. **Separate hypotheses from evidence:** Record "suspected access," "confirmed access," "confirmed download," or "no evidence yet" using consistent terminology.
4. **Identify data and subjects:** Select data categories, subject groups, identifiability, estimated headcount, and relevant countries/regions.
5. **Assess impact and escalation triggers:** Examine confidentiality, integrity, availability, human harm, spread scope, and active status.
6. **Assign provisional severity:** Record SEV level, rationale, confidence, decision-maker, and next review checkpoint.
7. **Engage leads:** Security, privacy/legal, owners, vendors, and leadership according to level/conditions.
8. **Monitor and reclassify:** Upgrade/downgrade as evidence evolves; maintain decision history and obligation tracking.

### 6.3. A concise intake assessment record ready for immediate use

```yaml
incident_id: INC-DEMO-001
discovered_at: 2026-11-30T03:20:00Z
event_type: suspected_unauthorized_access
data_categories: [customer_contact, shipping_address]
data_subject_group: customers
estimated_subjects: unknown
access_evidence: under_investigation
exposure_status: potentially_ongoing
privacy_harm: potential_fraud_or_targeted_contact
provisional_severity: SEV-2
confidence: low
assigned_owner: incident_commander
legal_notification_review: required
next_review_reason: confirm_public_access_and_download_logs
```

All values above are **illustrative mock examples**. The field `legal_notification_review: required` means obligations must be reviewed; **it does not assert that a notification duty already exists**. Do not store real names, emails, or record copies inside the assessment sheet unless necessary.

## 7. Decision-support scoring: benefits and limits

When multiple teams classify together, a qualitative scoring rubric helps avoid overlooking criteria. However, **scores do not replace expert judgment**: an extreme risk to one individual may still demand urgent priority despite a modest total score.

### 7.1. Illustrative scoring scale

Score each axis 0–3, where 0 represents low risk backed by verified evidence and 3 represents very high risk. A "?" means **insufficient facts**, never scored as 0.

| Axis | 0 points (verified low risk) | 1–2 points (increasing) | 3 points (very high) |
| --- | --- | --- | --- |
| **Data sensitivity/consequence** | No personal data identified or no harmful content per evidence | Contains identifiers, addresses, financial, or sensitive data of varying scope | Risk of especially severe harm from health, identity, location, or similar data |
| **Subjects and human harm** | No affected individuals identified per evidence | May cause nuisance, fraud, or notable impact | Risk to physical safety, severe stigma, or long-term harm to vulnerable persons |
| **Scope/spread potential** | No data left controlled boundaries per evidence | Limited access, small count, or copying extent unclear | Public exposure, bulk download, or multiple recipients/copy points |
| **Usability and identifiability** | Data unexploitable under verified safeguards | Linkable or identifiable with moderate effort | Plaintext data, directly identifying and readily misused |
| **Ongoing nature/difficulty to remediate** | Containment verified, high recoverability | Access still possible or some copies hard to recall | Active extraction, ongoing spread, or hard-to-reverse consequences |

Assuming all axes have supporting evidence, a `0–15` total can act as a **reference signal**:

| Illustrative total score | Initial reference level |
| --- | --- |
| 12–15 | Consider SEV-1 immediately |
| 8–11 | Consider SEV-2 or higher based on indicators |
| 4–7 | Consider SEV-3 while checking escalation triggers |
| 0–3 | Consider SEV-4 if low scope and low impact are verified |

**Do not treat this formula as a legal rule or automated decision algorithm.** If any critical indicator from Section 5.1 is present, escalate for review regardless of a low total score. When multiple axes are unknown, never manufacture a "low score" by filling in 0 for missing data.

### 7.2. Rules for handling uncertainty

An assessment should record separately:

- **Confirmed:** which data, systems, timeframes, and records have hard evidence.
- **Reasonably suspected:** access indicators, recipients, data paths, exploitability.
- **Unknown:** scale, download count, post-receipt usage, data in replicas.
- **Assumptions and rationale:** why the provisional SEV was assigned.
- **Reclassification conditions:** evidence needed, accountable owner, when to review next.

This separation prevents "no access seen in logs" from being restated as "definitely no one accessed it," particularly when logs are missing or retention has expired.

## 8. Scenarios and preliminary classifications

The examples below are **not default conclusions**. Final levels must rest on evidence, scope, and consequences in the actual system.

| Scenario | Initial facts | Illustrative level | Why attention is needed |
| --- | --- | --- | --- |
| Misdirected invoice email | One invoice with name/address sent to one external recipient who confirms receipt | Provisional SEV-3; may rise if special details present | Misdirected disclosure occurred; evaluate sensitivity, recall feasibility, and onward sharing. |
| Public ID document bucket | Multiple customer identity files downloadable from the Internet | Urgent SEV-1/SEV-2 review | Risk of identity fraud and unrestricted access; block first and verify scope. |
| Lost encrypted laptop | Device with customer data lost; strong encryption, uncompromised keys, and proper device lock verified | Potentially SEV-3/SEV-4 after verification | Exploitation risk depends on actual encryption, keys, permissions, and copies. |
| Access token leaked in logs | Valid token with read permissions across many records | At least high priority to revoke; potentially SEV-1/2 | Must invalidate credential and inspect traces; unknown which data was accessed. |
| Single child's record misdirected | File with home address and health details sent to a stranger | Potentially SEV-1/SEV-2 | Small headcount, yet harm and subject group can be exceptionally severe. |
| Internal authorization abuse | An employee views customer profiles outside assigned duties | SEV-2/SEV-3 depending on data, count, and misuse | Internal access rights do not make out-of-scope activity valid. |
| Ransomware locking data | Clinical system loses access to records during a critical period | Potentially SEV-1 even without visible exfiltration | Loss of availability can harm patient care; still investigate data leak risk. |
| Wrong test-result update | Person A's lab result attached to Person B's record | SEV-1/SEV-2 depending on consequences | Impacts integrity, confidentiality, and clinical decisions simultaneously. |
| Analytics receives excess location | SDK sends precise coordinates and user IDs to vendor beyond stated notice | SEV-2/SEV-3; higher if large scale/history | Violation may persist silently and expand via third-party data. |
| False alarm | Check shows purely synthetic test data, no personal data affected | May close as false positive/near miss | Still record control improvements; do not label a confirmed breach without basis. |

### 8.1. Why incidents affecting few people can still demand high priority

Suppose just one record containing the name, shelter address, and contact details of a person facing domestic violence is sent to an inappropriate party. The metric "count = 1" cannot represent the risk of tracking and physical harm. Classification must weigh **consequences to the specific individual**, control over the recipient, and ability to prevent spread.

### 8.2. Why high-record-count incidents are not all the same severity

Losing a device storing an encrypted backup does not mean all that data was read. If proper algorithms, separate key storage, absence of plaintext, and locked sessions are proven, data-reading risk may be reduced. Still, assess data recoverability, keys on the machine, backups, related incidents, and legal duties. **Never conclude "no breach" solely because storage is described as encrypted.**

## 9. Incident severity vs. reporting/notification obligations

One of the most dangerous mistakes is treating **SEV-1 as synonymous with mandatory notification** and **SEV-4 as synonymous with no notification needed**. These are two independent decisions, even though they share evidence.

| Question | Severity classification | Reporting/notification assessment |
| --- | --- | --- |
| Purpose | Mobilize and prioritize response, reduce harm | Determine obligations under applicable laws, regulations, and contracts |
| Who decides? | Incident commander with security, owner, and privacy per policy | Privacy/legal teams with authorized decision-makers per regulation |
| Inputs | Impact level, ongoing spread, sensitivity, consequences | Legal breach definition, risk thresholds, subject scope, processing location, timelines, exemptions |
| Outputs | SEV level and mobilization plan | Yes/no/insufficient facts to report; recipients; content and deadline if applicable |
| When to review? | When new evidence arrives or status changes | When new information alters legal obligations or statutory deadlines |

### 9.1. Legal timelines must be tracked separately

Rules for reporting to authorities and notifying data subjects **vary by jurisdiction, organizational role, data type, incident type, risk level, and time of awareness or confirmation**. This lesson does not prescribe a universal hour/day figure.

From the moment an incident shows signs of involving personal data, log the awareness timestamp, evidence, and relevant subjects, and engage legal/privacy leads to establish **actual deadlines**. A SEV-3 incident may still require statutory reporting under specific rules; a severe operational outage involving no personal data may carry entirely different obligations.

### 9.2. Content to prepare for notification assessment

Depending on applicable requirements, teams typically assemble:

- Summary of incident nature and detection/occurrence timestamps.
- Categories of personal data, subject groups, and estimated scale, with confidence levels for each figure.
- Likely consequences for affected persons and existing safeguards.
- Measures taken to stop spread, remediate, and mitigate impact.
- Contact point, explanation plan, and self-protection guidance if individuals must be notified.
- Unclear items, update plan, and decision rationale.

Do not delay escalating information to authorized teams simply because final counts are incomplete. At the same time, **never publicly disclose identities, personal data, details that hinder investigation, or unverified claims** in public notices.

## 10. Who is accountable during classification?

Specific roles vary by organization, but classifying a privacy incident generally requires multiple perspectives. Do not leave an on-call engineer to decide single-handedly all impacts on data subject rights and legal duties.

| Role | Key contribution |
| --- | --- |
| **Reporter/operations team** | Report promptly, preserve initial facts, execute authorized blocking actions. |
| **Incident commander / coordinator** | Set provisional operational severity, assign tasks, coordinate, track milestones, and trigger reclassification. |
| **Security/Incident Response** | Investigate root cause, access evidence, affected systems, exploitation scope, and containment. |
| **System/data owner** | Explain data field meanings, impacted users, business flows, and impact-reduction options. |
| **Privacy/DPO or data protection lead** | Assess risk to individuals, processing purpose, vulnerable groups, subject rights, and notification requirements. |
| **Legal/compliance** | Determine specific laws, contracts, thresholds, and reporting/notification deadlines. |
| **Third parties/vendors** | Provide facts on data, timing, blocking actions, logs, and contractual cooperation. |
| **Communications/customer support** | Prepare approved messaging, assist affected users, and avoid disclosing sensitive data. |

### 10.1. Internal escalation by severity

Example operational rules (adapt to organization):

- **SEV-1:** Spin up emergency response bridge, incident commander, security, data owner, and privacy/legal; escalate through authorized governance paths.
- **SEV-2:** Assign high-priority investigation team; engage privacy/legal leads early.
- **SEV-3:** Assign owner, remediation SLA, evidence requirements, and escalation conditions; privacy review per specific criteria.
- **SEV-4:** Document root cause, preventive actions, and verified closure decision.

Escalation must be driven by **residual risk** and **urgency**, not constrained by business hours if an incident is actively causing harm.

## 11. Reclassifying upon new evidence

Classification is a **point-in-time assessment**, not an immutable label. Initially you may know only of a mis-permissioned storage link; later you discover the file holds health data, was downloaded externally, and affects many people. Severity must be revisited immediately.

### 11.1. Signals requiring reclassification

**Consider upgrading when:**

- Additional sensitive data categories, children's data, or vulnerable groups are discovered.
- The number of affected individuals or systems increases significantly.
- Evidence emerges of unexpected downloads, sharing, or data usage.
- Encryption safeguards turn out ineffective or keys were also compromised.
- Real-world harm materializes, such as fraud, stalking, or clinical errors.
- Endpoints/permissions continue to be abused after initial blocking.

**Consider downgrading only when:**

- Reliable evidence proves actual scope is narrower than initial hypotheses.
- Effective protective controls are verified and exploitation risk is reduced.
- No signs of continued spread remain and consequences are fully evaluated.
- Authorized decision-makers approve the downgrade alongside rationale and supporting documentation.

Never downgrade merely because systems are back up, the response team is busy, or no new alerts fired.

### 11.2. Sample classification decision log

| Illustrative time | New information | Level/confidence | Decision and rationale |
| --- | --- | --- | --- |
| 09:10 | Endpoint found allowing unexpected access; data unknown | SEV-2, low confidence | Block endpoint, mobilize owner/security/privacy to verify. |
| 09:30 | Confirmed endpoint returns addresses and phone numbers; multiple unauthorized requests | SEV-2, medium confidence | Analyze record count and download likelihood; assess notification duties. |
| 10:05 | Subset of records found to contain health histories with external access | SEV-1, higher confidence | Upgrade due to data sensitivity and harm potential; trigger emergency response. |
| 13:00 | Source isolated, determining affected headcount | Maintain SEV-1 | Stopping spread does not erase past impact; continue scoping and subject rights review. |

Timestamps and SEV levels in this table are **illustrative**, not fixed minute-based response SLAs. Maintaining a decision history explains why severity evolved as facts changed.

## 12. Preserving evidence and reducing leak risk during investigation

Investigating a data breach can easily cause a **secondary breach** if staff copy raw data into tickets, emails, chats, spreadsheets, or personal devices.

### 12.1. Principles of minimal, controlled evidence

1. Record incident ID, system IDs, data categories, estimated counts, and timestamps in structured fields.
2. Keep originals via appropriate preservation mechanisms, restricting access and logging viewers and edits.
3. Use synthetic data, sanitized excerpts, or reference IDs for illustration; do not attach raw sensitive records in routine reports.
4. When real data analysis is necessary, use approved environments and privileges; restrict bulk exports.
5. Record assumptions, evidence sources, and certainty levels; avoid presenting inferences as facts.
6. Coordinate deletion, retention limits, and evidence preservation so materials needed for investigation or legal obligations are not lost.

### 12.2. Confidentiality in notifications and coordination

Internal updates may contain system diagrams, exploitation details, or affected user cohorts. Share strictly on a need-to-know basis through secure channels. When vendors are involved, verify authorized contacts, transfer methods, and data processing agreements; never send sprawling personal data exports just to "help them check."

## 13. Privacy by Design and incident classification across the lifecycle

Incident severity cannot be viewed separately from how the system collected and processed data in the first place. Prior architectural choices directly increase or reduce consequences during an incident.

| Lifecycle stage | Factors affecting severity during an incident | Privacy by Design measures |
| --- | --- | --- |
| **Purpose definition** | Data collected without necessary purpose enlarges impact surface | Eliminate unnecessary processing; segregate purposes and recipients. |
| **Collection** | Forms/SDKs pulling unneeded identifiers, location, or health data | Collect fewer fields; prefer coarse/aggregated data. |
| **Use/access** | Broad permissions let one compromised account view many records | Least privilege, role/purpose checks, bulk query limits. |
| **Sharing** | Data sent to many partners obscures who received/copied it | Inventory recipients, minimal transfers, contracts, and control gates. |
| **Storage** | Logs, backups, and export files create extra hard-to-protect copies | Encryption with key management, access control, monitoring, risk classification. |
| **Retention** | Multi-year data stores inflate headcount if exposed | Purpose-bound retention, controlled deletion, copy reviews. |
| **Subject rights** | Inability to locate/correct/erase data prolongs harm | Data lineage, fulfillment workflows, representative verification where needed. |
| **Monitoring & response** | Missing detection prolongs exposure; excessive logging creates new risk | Minimal event logging, anomaly alerts, runbooks, evidence-based reclassification. |

For instance, a system retaining delivery records only as long as strictly necessary will expose far fewer records if a database leak happens years later. This is the direct effect of **minimization and retention limitation** on incident severity.

### 13.1. Incident classification and Privacy Impact Assessment

Privacy impact assessments (PIA/DPIA or equivalent processes) help anticipate scenarios upfront: what data could leak, who could be harmed, what high-severity triggers look like, and which controls are mandatory. Post-incident, investigation findings should feed back into design to update data classifications, access controls, retention, vendors, and preventive tests.

This is a bidirectional cycle: **prior risk assessment speeds up classification; real incidents refine future risk assessments and design**.

## 14. Pseudocode example supporting severity triage

The code below illustrates how a system can **suggest a provisional level and require authorized human review**. Tools never replace legal evaluation, incident commander judgment, or factual evidence.

```ts
type Severity = "SEV-1" | "SEV-2" | "SEV-3" | "SEV-4";
type Confidence = "low" | "medium" | "high";

interface PrivacyIncidentSignals {
  personalDataPossiblyAffected: boolean;
  sensitiveData: boolean | null;       // null = undetermined
  vulnerableSubjects: boolean | null;  // children/vulnerable individuals
  exposedToUntrustedParty: boolean | null;
  ongoingAccess: boolean | null;
  largeOrExpandingScope: boolean | null;
  severeHumanHarmPossible: boolean | null;
  effectiveEncryptionVerified: boolean | null;
}

interface TriageRecommendation {
  provisionalSeverity: Severity | "NEEDS_REVIEW";
  confidence: Confidence;
  urgentEscalation: boolean;
  reasons: string[];
}

function triageIncident(s: PrivacyIncidentSignals): TriageRecommendation {
  const unknowns = [
    s.sensitiveData,
    s.vulnerableSubjects,
    s.exposedToUntrustedParty,
    s.ongoingAccess,
    s.largeOrExpandingScope,
    s.severeHumanHarmPossible,
    s.effectiveEncryptionVerified
  ].filter(v => v === null).length;

  const reasons: string[] = [];

  if (!s.personalDataPossiblyAffected) {
    return {
      provisionalSeverity: "NEEDS_REVIEW",
      confidence: "low",
      urgentEscalation: false,
      reasons: ["Need to verify whether personal data is involved"]
    };
  }

  if (s.severeHumanHarmPossible === true) {
    reasons.push("Indicators of potential severe harm to individuals");
    return {
      provisionalSeverity: "SEV-1",
      confidence: unknowns ? "medium" : "high",
      urgentEscalation: true,
      reasons
    };
  }

  if (
    s.ongoingAccess === true ||
    (s.exposedToUntrustedParty === true &&
      (s.sensitiveData === true || s.largeOrExpandingScope === true))
  ) {
    reasons.push("Potential ongoing spread or exposure of sensitive/large-scale data");
    return {
      provisionalSeverity: "SEV-2",
      confidence: unknowns ? "low" : "medium",
      urgentEscalation: true,
      reasons
    };
  }

  if (unknowns >= 3) {
    return {
      provisionalSeverity: "NEEDS_REVIEW",
      confidence: "low",
      urgentEscalation: true,
      reasons: ["Multiple facts missing; verification needed before lowering level"]
    };
  }

  if (
    s.sensitiveData === true ||
    s.vulnerableSubjects === true ||
    s.exposedToUntrustedParty === true
  ) {
    return {
      provisionalSeverity: "SEV-3",
      confidence: unknowns ? "low" : "medium",
      urgentEscalation: true,
      reasons: ["Sensitive data/subjects or exposure potential requiring review"]
    };
  }

  return {
    provisionalSeverity: "SEV-4",
    confidence: unknowns ? "low" : "medium",
    urgentEscalation: false,
    reasons: ["Current indicators suggest low impact; verification required"]
  };
}
```

**Limitations:** This illustrates how not to treat `unknown` as `false`. It does not cover all incident types, timeframes, integrity/availability, regional obligations, evidence, or other escalation triggers. Never use it to auto-close incidents or auto-decide notifications. Real deployments require approved policy configuration, periodic review, edge-case testing, and escalation paths for any serious suspicion.

### 14.1. Do not let automated tools create new privacy risks

When building a triage dashboard, send only **necessary signals and metadata**, such as incident ID, data categories, estimated counts, exposure status, and evidence IDs. Never push complete medical records, children's data, or tokens into an automated triage pipeline for "scoring." If using AI services or third-party analysis tools, independently evaluate purpose, outbound data, retention capability, and recipient obligations.

## 15. Case exercise

An online learning platform for students has a feature for submitting academic support profiles. An update causes an API to return another student's result when querying a profile ID. Operations initially observes 12 anomalous requests and does not yet know how many returned content. Profiles contain names, classes, guardian emails, teacher comments, and may include health or family circumstance details. Engineering disabled the endpoint within 20 minutes; the APM vendor still holds several sample responses for debugging.

**Tasks:**

1. Distinguish what is known, suspected, and unknown.
2. Identify the criteria making this incident high priority despite only 12 initial requests.
3. Propose a **provisional** SEV level, required participants, and immediate actions.
4. Explain why disabling the endpoint is not enough to declare the incident resolved.
5. Identify which team must evaluate reporting/notification obligations and what facts they need.

### Reference solution guide

**(1) Evidence and gaps:** It is known that the API had an authorization flaw, anomalous requests occurred, and the endpoint is closed. Unknowns include actual affected people/records read, caller identities, response payloads per request, whether data was downloaded/spread, and what data the APM stored. Record each separately without asserting "only 12 people" or "everything leaked."

**(2) Escalation factors:** Subjects are children; free-text notes may hold health/private family details; cross-profile access occurred; copies likely exist in APM; consequences for students can extend well beyond technical impact.

**(3) Provisional classification:** Grounds exist to consider **SEV-2**, ready to escalate to **SEV-1** if particularly sensitive data exfiltration or severe harm is confirmed. Engage security/IR, system owner, privacy/legal, and vendor contacts. Block access paths, protect evidence, review permissions, and inspect similar endpoints.

**(4) Remaining work:** Analyze actual queries, returned data, log/APM states, copies, and external access potential; restrict access to stored samples; review data retention/deletion needs; and update classification. Disabling the endpoint does not retrieve copies already downloaded.

**(5) Reporting/notification:** Privacy/legal teams and designated accountable roles must evaluate under applicable regulations: awareness time, data categories, subject count, impact, evidence, mitigations, and specific obligations. SEV only guides priority and never replaces legal judgment.

## 16. Incident severity classification checklist

- [ ] Incident ID, accountable owner, detection time, and progression timestamps recorded.
- [ ] Events, suspected incidents, and confirmed data breaches distinguished.
- [ ] Impacts on confidentiality, integrity, **and** availability of data evaluated.
- [ ] Data types, identifiability, and sensitive data potentially hidden in notes, files, or copies identified.
- [ ] Children, vulnerable individuals, and concrete human harm considered.
- [ ] Affected headcount, system scope, exposure duration, access/download likelihood, and confidence estimated.
- [ ] Actual risk-reduction controls such as encryption, keys, and authorization verified rather than relying on configuration names.
- [ ] Checked whether incident is ongoing and executed appropriate containment before awaiting final conclusions.
- [ ] Provisional SEV assigned with rationale, evidence sources, unknowns, and review checkpoint.
- [ ] Appropriate roles—security, owner, privacy/legal, leadership, or vendors—engaged per scenario.
- [ ] Reporting/notification obligations evaluated independently and applicable legal timelines tracked.
- [ ] Evidence protected, restricting logging/export of real data into tickets, chats, or third-party tools.
- [ ] Incident severity distinguished from handling progress; level not lowered simply because an endpoint was closed.
- [ ] Reclassification mechanism ready when new evidence on sensitive data, scope, or harm emerges.
- [ ] Incident outcomes linked to Privacy by Design improvements across minimization, sharing, retention, and data subject rights.

## 17. Key takeaways

**Incident severity classification is an impact and urgency assessment grounded in available evidence**, especially regarding the rights and interests of affected individuals. Look beyond record counts, downtime duration, or alert volume: examine data categories, sensitivity, affected subjects, identifiability and exploitability, ongoing spread, integrity/availability, and potential real-world harm. Initial SEV levels can shift as new information arrives and must be documented transparently. **Reporting/notification obligations are separate legal decisions** evaluated under applicable rules. Accurate classification helps organizations protect users faster while improving system design under **Privacy by Design** principles.
