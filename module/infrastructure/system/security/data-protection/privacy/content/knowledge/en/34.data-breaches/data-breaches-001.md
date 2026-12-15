# Privacy incidents and data breaches: Identifying, assessing, and responding to privacy incidents

## 1. Context: how a security incident can become a privacy incident

An employee mistakenly emails a customer spreadsheet to an external recipient. An API returns another account's information. An application collects precise location even though the user only enabled city-level weather. A device storing personal data is lost, or a system is hit by malware that makes data inaccessible.

These scenarios do not necessarily share the same mechanisms, severity, or handling obligations. However, they raise a common question: **are personal data, data subject rights, and processing purpose boundaries being affected?**

In the **Data Incidents and Breaches** chapter of the `SECURITY_DATA_PROTECTION_PRIVACY` module, the content focuses on two concepts:

- **Privacy incident:** an event or condition that may have violated, is violating, or will violate privacy protection requirements, personal data processing rules, stated commitments, or data subject rights. Within an organization, this concept is typically defined broadly enough to enable early intake and investigation.
- **Personal data breach:** as commonly used in privacy governance, a security incident leading to the accidental or unlawful destruction, loss, alteration, unauthorized disclosure of, or access to personal data. **Specific legal definitions may vary across jurisdictions and regulatory instruments**, so the applicable regulation must be verified when making a formal classification.

A privacy incident may be a data breach, but **not every privacy incident is a data breach**. Conversely, an event initially logged as a technical security incident may need to be managed as a data breach once personal data is determined to be affected.

This lesson emphasizes a **Privacy by Design** mindset: preparing detection and response capabilities in advance, minimizing the amount of data at risk, providing transparent notifications in accordance with applicable obligations, ensuring proper data retention and deletion, and supporting data subject rights.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish among a privacy incident, a data breach, and a security incident using concrete examples.
2. Identify types of impact on the confidentiality, integrity, and availability of personal data, as well as on data subject rights.
3. Perform intake, preliminary triage, risk containment, evidence preservation, and scope determination for an incident.
4. Assess the likelihood and severity of harm to individuals and determine the response and notification steps to be considered.
5. Maintain a decision log and coordinate across security, legal, privacy, and partner teams.
6. Connect incident response to data minimization, transparency, retention, deletion, and privacy impact assessments.

## 2. Distinguishing three commonly confused concepts

### 2.1. Security incident

An **information security incident (security incident)** is an event that compromises or threatens to compromise the security of systems, data, or services—such as a compromised account, malware, an exploited vulnerability, or an exposed configuration.

Not every security incident involves personal data. For example, a test machine containing purely aggregated data that cannot be linked to individuals and has no personal data in its logs suffers an outage due to an OS bug. This may be an operational/security incident, but not necessarily a privacy incident.

### 2.2. Privacy incident

A **privacy incident** is broader in scope than data theft. It can arise from:

- Collecting personal data beyond the stated purpose or beyond what is necessary.
- Using data for a new purpose without meeting the required conditions.
- Sharing data with an unauthorized recipient or beyond the agreed scope.
- Sending data to the wrong person, linking to the wrong account, or displaying someone else's information.
- Continuing tracking after the user has withdrawn an applicable choice.
- Failing to properly fulfill access, rectification, or erasure requests under applicable rights.
- Retaining data past its retention limit or using data when no valid purpose remains.
- Collecting and processing sensitive data without adequate controls or an appropriate basis.

Some situations **may** simultaneously constitute a data breach (for example, disclosing data to an unauthorized recipient). Situations involving purpose, notice, or retention limits may be privacy incidents even if no data security breach has been established.

### 2.3. Personal data breach

The concept of a personal data breach generally focuses on **a security breach leading to consequences for personal data**: accidental or unlawful loss, destruction, alteration, unauthorized access, or unauthorized disclosure. It may be an unintentional human error or a deliberate attack.

Evidence that an attacker exfiltrated data is not required for an event to warrant review. For example:

- Destruction of the sole backup of personal data may affect **availability**.
- A buggy script that bulk-overwrites contact addresses may affect **integrity**.
- An email containing a list of individuals mistakenly sent to an unauthorized recipient may affect **confidentiality**.

The risk level, reporting obligations, and legal classification of each case depend on the context and applicable regulations. A final legal label should never be assigned from a single log line.

### Comparison table

| Concept | Focus | Example | Handling question |
| --- | --- | --- | --- |
| Security incident | System and information security | Admin account compromised, service attacked | Which systems/assets are affected? |
| Privacy incident | Privacy protection and personal data processing | Collecting location beyond purpose, improperly rejecting an erasure request | Which rights, commitments, or processing principles are affected? |
| Personal data breach | Security incident causing consequences for personal data | Customer list exposed, records corrupted, primary data lost | How was personal data lost, altered, destroyed, accessed, or disclosed without authorization? |

To operate effectively, an organization should **accept reports broadly and refine classification progressively based on evidence**. Labeling an incident as "undetermined" is better than declaring "no breach" before an investigation is sufficient.

## 3. Three dimensions of impact: confidentiality, integrity, and availability

A data breach can affect one or more information protection properties.

| Dimension | Interpretation for personal data | Example | Impact on data subjects |
| --- | --- | --- | --- |
| **Confidentiality** | Unauthorized parties can view or receive the data | Public bucket, misaddressed spreadsheet, API leaking data | Fraud, harassment, impersonation, exposure of private life |
| **Integrity** | Data is altered or inferred inaccurately without authorization | Wrong address overwritten, consent/choice status altered | Wrong decisions, loss of benefits, erroneous data propagated to partners |
| **Availability** | Necessary data is lost or cannot be accessed legitimately | Ransomware encrypts data with no recovery, records accidentally deleted | Inability to receive services, financial loss, or disruption of care |

A single case may combine all three: malware can steal, alter, and encrypt data at the same time. Even so, **privacy protection is not just the CIA triad**. Excessive collection or behavioral profiling beyond the stated purpose can create privacy impacts even when data remains stored inside a highly secure system.

### Why does availability also relate to privacy?

Medical records, transaction data, or identity verification information that is lost or unrecoverable can cause real harm to individuals. Therefore, avoid concluding "nothing was stolen, so there is no personal data issue." At the same time, do not assume every system outage is a data breach; evaluate the actual consequences for personal data under the applicable definition.

## 4. From anomaly detection to incident determination

Many initial signals are only alerts, not conclusions. A typical handling flow:

```mermaid
flowchart TD
    A[Detect/report anomalous indicator] --> B[Log ticket and timestamps]
    B --> C[Preliminary investigation: personal data or individual rights involved?]
    C -->|Unclear| D[Keep status undetermined, continue collecting evidence]
    C -->|Likely| E[Escalate to privacy/security incident team]
    D --> E
    E --> F[Stop ongoing exposure and preserve evidence]
    F --> G[Assess data, data subjects, recipients, and impact level]
    G --> H{Basis to classify as a data breach?}
    H -->|Yes| I[Assess notification and remediation obligations]
    H -->|No or uncertain| J[Continue handling as privacy incident]
    I --> K[Track notifications, support, and recovery]
    J --> K
    K --> L[Close incident with evidence and post-incident review]
```

Triage and containment steps can run in parallel. If a data leak is ongoing, authorized teams should **stop the ongoing exposure as soon as possible** without waiting for classification to conclude. Preserving the scene and evidence must be coordinated to avoid accidentally destroying critical traces.

### Detection sources

- SIEM, DLP, EDR, cloud security posture alerts, and audit log monitoring.
- Unusual API data return volumes, large downloads/exports, and BOLA/IDOR authorization flaws.
- Reports from data subjects seeing another person's information.
- Employee reports of misdirected emails, mis-shared files, or lost devices.
- Findings from data processors, storage providers, or assessors.
- Configuration audits and privacy testing uncovering tracking or out-of-scope collection.
- Unprocessed erasure requests where systems continue retaining or using data past the deadline.

An accessible reporting mechanism must be provided for both technical and non-technical teams. Reporters do not need to prove the entire incident before raising an alert; triage is the responsibility of specialized teams.

## 5. Identification scenarios: do not classify by gut feeling

| Scenario | Potentially appropriate initial classification | What needs verification |
| --- | --- | --- |
| Employee emails a file with phone numbers to an unauthorized external address | Privacy incident and potential confidentiality data breach | Where it was sent, file contents, whether opened/downloaded, whether revocable |
| API returns customer B's record when A queries by ID | Privacy incident and potential data breach | How the authorization check failed, call count, fields, and data subjects |
| Website fires advertising pixels before processing conditions are met | Privacy incident | Purpose, legal basis, transmitted data, recipients, time range |
| Sole backup containing personal data is accidentally deleted | Potential availability data breach | Recoverability, lost data, impact on individuals |
| Laptop with strong disk encryption is lost | Security incident; privacy/data breach assessment required | Actual data on device, lock/encryption key status, accessibility, backups |
| Employee reads records unrelated to their job duties | Privacy incident and potential unauthorized-access data breach | Read permissions, access logs, purpose, data viewed |
| Privacy notice is missing required information but no unauthorized access evidence | Possible privacy incident | Purpose, commitments, processing scope, and transparency requirements |
| System mistakenly sends user data to another tenant then self-corrects | Potential data breach | What the recipient saw, whether data was copied, logs/caches |
| Bug corrupts customer balances/record statuses | Potential integrity data breach | Extent of alteration, recoverability, wrong decisions caused |
| Test server with synthetic data suffers an outage | Possibly only a security/availability incident | Is the test data truly unlinked from real individuals? |

This table provides **triage guidance**, not a final legal determination. Regulations in different jurisdictions may use different terminology and criteria. Formal classification should only occur with verified sources and approval from the accountable function.

## 6. Roles and responsibilities in response

A personal data incident usually cannot be handled by the security team alone. The organization must designate decision-makers and a coordination channel before an incident occurs.

| Role | Primary responsibilities | Outputs |
| --- | --- | --- |
| Incident commander | Coordinate priorities, make authorized technical decisions, maintain timeline | Response plan, assignments, status |
| Security/incident response | Detection, containment, technical investigation, evidence preservation | Root cause description, exposure path, access scope |
| Privacy/DPO or data protection lead | Assess privacy impact, data categories, data subjects, and risk | Privacy classification, impact assessment |
| Legal/compliance | Determine legal obligations, authorities, and notification deadlines by jurisdiction | Legal opinion, reporting decision |
| System owner/data owner | Provide data map, scope, and remediation options | Source inventory, consumers, copies |
| Engineering/SRE/IT | Isolate bug, restore service, deploy fix | Remediation and re-test evidence |
| Communications/customer support | Draft consistent messaging, support affected individuals | Approved notice content, intake channels |
| Procurement/vendor management | Work with processors, partners, and suppliers | Partner investigation details and remediation confirmation |
| Leadership/risk lead | Approve decisions outside the response team's authority | Decisions, resources, and residual risk review |

Titles may be combined in smaller organizations. What matters is having **clear accountable owners**, well-defined decision authority, secure communication channels, and backup procedures when primary owners are absent.

### Distinguishing controller and processor

In many data protection frameworks, **the party determining the purposes and means of processing** and **the party processing on its behalf** carry different obligations. When an incident occurs at a vendor, contracts and laws may require the vendor to notify the data controller, provide evidence, and cooperate in handling the incident.

Do not assume by default that **only one party** bears all obligations, nor wait for a partner to finish its investigation before starting your own obligation tracking clock. Review the contract, each party's role, and actual legal requirements.

## 7. First step: disciplined intake and triage

When an incident indicator is received, open a ticket/case with restricted access. Initial information to record:

- **Detection source:** automated alert, customer, employee, or partner.
- **Timestamps:** when the event may have occurred, when it was detected, and when the accountable team became aware.
- **System and environment:** production/staging, tenant, application, API, storage, or device.
- **Initial evidence description:** observed behavior, protected URL or reference ID, verification status.
- **Potentially affected data:** data types, sensitivity, estimated subject count with confidence level.
- **Whether the incident may still be ongoing:** is immediate containment needed?
- **Owner and priority:** who is accountable, decision deadline, next update checkpoint.

Do not paste passwords, secret keys, full record contents, or sensitive data files directly into a general ticket. If sample evidence is needed, store it in a controlled evidence repository and reference it in the ticket.

### Do not confuse "no evidence" with "did not happen"

If logs are retained for only 7 days but a vulnerability existed for a month, you cannot conclude there was no unauthorized access during the days without logs. Distinguish among:

- **Confirmed:** backed by reliable evidence.
- **Likely:** supported by indicators, though incomplete.
- **Unknown:** insufficient data to conclude.
- **Ruled out:** reasonable evidence excluding it within the examined scope.

This status must accompany every figure regarding affected individuals, exposed data, and duration.

## 8. Containment: stopping impact without destroying evidence

**Containment** refers to measures taken to stop ongoing leakage, improper access, or unauthorized alteration. It must be executed by authorized personnel in coordination with the investigation.

| Incident type | Potentially appropriate initial containment action | Points to watch |
| --- | --- | --- |
| Public bucket or sharing link | Revoke public access, disable links, restrict credentials | Record prior configuration, audits, and concurrent/prior changes |
| API with authorization flaw | Temporarily disable faulty endpoint or rule, fix authorization | Check consumers and other API paths sharing the same policy |
| Exposed token/credential | Revoke, rotate, restrict permissions and sessions | Check impact on services and dependent tokens |
| Misdirected email | Contact via approved process to request non-use/deletion | Do not assume "email recall" succeeded or recipient did not copy it |
| Lost device | Lock/revoke sessions, remote wipe if feasible, check MDM | Offline devices may not receive commands; assess encryption and cache |
| Ransomware | Isolate affected systems, stop lateral spread, activate DR | Preserve disk images/logs/evidence before recovery where appropriate |
| Out-of-purpose tracking | Stop tags/SDKs and data transmission, close sharing permissions | Review already-sent data, server-side events, and partners |

**Do not immediately delete all suspicious records** if doing so destroys the ability to determine impact or destroys evidence that must be preserved validly. Snapshot or collect necessary records into a separate restricted-access evidence vault first, then apply deletion or remediation per policy.

Containment must be verified: for example, no further requests reaching the exposed endpoint, bucket no longer public, old tokens rejected, and tenant filters tested. "Deployed a fix" is not sufficient proof that all leakage paths are blocked.

## 9. Scoping: what data, who, when, and where?

The goal of scoping is to build a sufficiently reliable picture of impact to support necessary decisions. Core questions:

1. **Data sources:** DB tables, object storage, logs, backups, caches, analytics, attachments, third-party data?
2. **Data categories:** name, email, phone number, address, identifiers, financial, health, behavioral history, location, children's data, or other contextually sensitive information?
3. **Data subjects:** users, employees, customers, partners; how many records and how many distinct individuals?
4. **Parties with potential access:** mis-permissioned employees, compromised accounts, unauthorized partners, public access, or cross-tenant clients?
5. **Timeframe:** when the vulnerability started, confirmed access times, containment time, log gap periods?
6. **Technical outcome:** merely accessible, viewed, downloaded, modified, deleted, or rendered unavailable?
7. **Copies and downstream flows:** logs, exports, CDN, search indexes, queues, caches, SDKs, recipient systems?
8. **Effective controls:** were encryption, key exposure protections, masking, tokenization, authorization, DLP, and rate limits actually working?

### Data and impact matrix

| Source | Data categories | Estimated volume | Recipient/access possibility | Evidence | Confidence |
| --- | --- | --- | --- | --- | --- |
| `customer_profile` | Email, phone | 1,200 records | Cross-tenant read flaw present | API audit, reproduction | High |
| `order_summary` | Order ID, status | Undetermined | Same endpoint | Access logs partially missing | Medium |
| `support_notes` | Free-text notes | Unknown | Access not proven | Checking serializer | Low |

Figures are illustrative only. **Record count does not always equal subject count**: one individual may have multiple transactions, and one document may contain data about multiple people. When not fully determined, express estimates and bounds rather than presenting false precision.

### Connecting to data mapping and retention

Investigation becomes far harder if an organization does not know where data has been shared or how long it is kept. This is why data inventory, data flow mapping, retention periods, partner lists, and deletion mechanisms must be established from the design phase.

## 10. Assessing impact on affected individuals

A severe infrastructure alert does not always equate to high risk for individuals; conversely, a small file containing highly sensitive data can create major impact. Assessment is based on the **likelihood and severity of consequences for people**, not merely byte volume or technical priority.

### Factors to consider

| Factor | Guiding questions |
| --- | --- |
| Data sensitivity | Does it include health, financial, identity documents, location, children's data, or private personal matters? |
| Identifiability | Do names/emails directly identify? Can tokens be decoded or linked with other data? |
| Volume of people and data | How many individuals, how many fields, geographic/system scope? |
| Unauthorized recipient | Is the recipient known, trustworthy, motivated to misuse, or open to the public internet? |
| Extent of exploitation | Only misconfigured, signs of reading, downloaded/copied, or publicly disseminated? |
| Duration and ongoing risk | How long was it exposed? Has it been completely stopped? |
| Effective safeguards | Is data strongly encrypted, keys kept secret, or appropriately masked? |
| Mitigability | Is revoking access, deleting copies, restoring data, or supporting victims feasible? |
| Vulnerable groups | Are there groups at heightened risk if data is disclosed? |
| Specific harm | Fraud, impersonation, discrimination, financial loss, reputational harm, loss of service? |

**Potential readability does not equal confirmed reading**, yet the absence of traces in logs does not equal safety. Clearly distinguish what is known from what is only possible.

### Example internal assessment matrix

| Likelihood of impact | Low consequence | Medium consequence | High consequence |
| --- | --- | --- | --- |
| Low | Routine monitoring/handling | Privacy review and decision | Prioritize investigation, consider risk-reduction measures |
| Medium | Remediate with verification | High priority, consider notification | Urgent escalation to leadership and legal |
| High | Increase priority and check scope | Activate major incident response | Emergency coordination, assess notification duties immediately |

This is an **internal prioritization tool**, not a formula replacing legal reporting criteria. Legal/privacy teams must evaluate against applicable laws and guidance. Notification may still be required even if internal processes rank technical severity as low, depending on nature and legal conditions.

## 11. Notification obligations: who is notified and when?

When a data breach is confirmed or reasonably suspected, a key task is determining whether to notify **competent authorities, data subjects, data controllers, partners, or sector regulators**.

Regulations may differ on:

- Event definition and when the obligation begins.
- Criteria for risk, data types, and notification recipients.
- Notification deadlines and conditions for extension/supplementation.
- Minimum content, method, language, and submission destination.
- Obligations of controllers, processors, and third parties.
- Exemptions or confidentiality mechanisms during investigations.
- Documentation requirements even when notification is ultimately not required.

**There is no single notification timeline universal across all countries or all incident types.** Under specific frameworks, deadlines may run from the time a party becomes "aware" of the incident as legally defined, not necessarily from when every investigative detail is found. Therefore, log both detection and awareness timestamps, engage legal points of contact early, and check currently effective regulations and contractual duties.

In Vietnam, organizations must verify currently applicable regulations governing the data processing activity, incident type, and party roles at the time of the incident; do not rely on word-of-mouth deadlines or copy foreign deadlines as commitments. Multi-jurisdictional operations may carry multiple parallel obligations.

### Distinguishing notification streams

| Recipient | Purpose | Practical requirements |
| --- | --- | --- |
| Internal response team | Trigger isolation, investigation, and decisions | Priority channels, restricted access, decision log |
| Data controller/relevant partners | Enable them to fulfill obligations and remediate | Per law/contract, provide properly scoped information, confirm receipt |
| Competent authorities | Fulfill reporting duties when applicable | Verify criteria, deadlines, format, content, and submission channel |
| Affected individuals | Help them understand risk and protect themselves, fulfill duties | Clear language, concrete actions, support channels |
| Insurers/auditors or sector bodies | Fulfill additional duties if any | Review terms and independent requirements, avoid oversharing data |

### When investigation information is still incomplete

Preliminary reporting may be required by law, followed by supplemental updates as new findings emerge. Content must **distinguish confirmed facts from matters under verification**, avoiding assurances such as "no one was affected" or "all data has been deleted" without sufficient basis. When uncertain, legal and privacy leads determine appropriate phrasing and update milestones.

## 12. Transparency and communication with affected individuals

Effective notification must help readers understand what happened and know what reasonable actions to take. It should not consist solely of legalistic boilerplate or a generic claim that the company "takes security seriously."

Where appropriate, a notification typically needs to explain:

1. **What happened** and the known date or time range.
2. **Which categories of data** may have been or were affected, to the extent confirmed.
3. **Potential risks** to the individual, neither exaggerated nor downplayed.
4. **Measures taken** to stop, investigate, and mitigate impact.
5. **Recommended actions** for recipients, if any (e.g., monitoring transactions, watching for phishing, changing credentials via official channels when needed).
6. **Contact channels**, how to receive updates, and how to exercise relevant rights.
7. **Unverified points** and when or how additional information will be provided if required.

### Example preliminary notice template

> We identified an authorization flaw that may have allowed certain customer contact information to be viewed by unauthorized accounts during a timeframe currently under verification. We have blocked the affected access path and are reviewing logs to determine the exact scope of impact. If your data is within the affected group, we will contact you through official channels with specific guidance. You may contact our privacy support team via the channel published on our website.

This is **illustrative wording only**, not content ready to be sent without a real incident, evidence, and approval. Final notices must be grounded in verified facts and applicable obligations.

Avoid including others' personal data in notification emails, placing recipients in To/CC fields when individual delivery is needed, or asking affected individuals to send sensitive identity details over insecure channels. Use appropriate contact verification so attackers cannot exploit the incident for phishing.

## 13. Preserving evidence and protecting investigation data itself

Evidence may include:

- Access logs, audit logs, authentication logs, API gateway logs.
- IAM/bucket configurations, infrastructure change records, deployment history.
- Database queries or access statistics.
- File copies or data samples proving exposed content.
- Events from DLP, EDR, WAF, proxies, CDNs, or vendors.
- Email/headers, attachments, or correspondence logs with misdirected recipients.
- Records of containment decisions, remediation timestamps, and test verification.

### Chain of custody

Each piece of evidence should record **who collected it, source, timestamp, collection method, integrity, and access history**. Where files must remain unaltered, store integrity checksums such as hashes and keep the original securely so immutability can be verified. Synchronize clocks and state time zones clearly in the timeline.

However, an evidence vault may contain **personal data more sensitive than the affected system itself**. Restrict viewers on a need-to-know basis, store only the minimum necessary for verification, encrypt and control exports, and set retention aligned with investigation and audit/legal duties. Do not drop entire leaked files into group chats, public tickets, or external AI tools just for quick summarization.

### Do not log extra sensitive data indefinitely for investigation

Enabling full request/response debug logging in production can create a new exposure. Use queries returning only necessary metadata, apply masking/redaction, use short scopes, obtain approvals, and enforce TTLs on supplemental logs. If samples must be extracted, apply controls per evidence-protection policy.

## 14. Actions with third parties and data-sharing flows

In modern systems, data may traverse cloud providers, CRMs, email services, analytics, payment systems, customer support partners, and observability tools. A bug in a source application may have sent data to these parties.

When an incident occurs:

1. Identify **who holds or can access** the relevant data.
2. Check contracts, liabilities, incident notification terms, timelines, and coordination mechanisms.
3. Request partners to check logs, containment, exports, caches, and backups within a justified scope.
4. Check for subprocessors or onward transfers to other systems.
5. Agree on evidence preservation, usage restrictions, and deletion of unauthorized data.
6. Obtain verifiable confirmation of completed actions, not merely verbal assurances.
7. Reassess risk and notification obligations when partner-related scope changes.

**Do not automatically send the entire exposed dataset to a partner to ask them to check.** If they only need a list of reference IDs, timestamps, and event types, provide only those fields. Partner access to investigation data must also be controlled and audited.

### Example: analytics pixel sending wrong data

A website discovers that a pixel received emails and sensitive page URLs due to a tag manager misconfiguration. The issue does not end with turning off the pixel. You must determine when it started, what data and for what purpose it was sent, who was affected, recipients and subprocessors, usage/retention policies, and the ability to delete or restrict use of already-sent data. This can be a serious privacy incident; whether it constitutes a data breach under applicable law must be evaluated separately.

## 15. Illustrative response plan

A playbook can be structured by stage, with each stage having an owner and transition criteria:

```yaml
incident_playbook:
  incident_type: privacy_or_personal_data_breach
  default_classification: undetermined
  required_roles:
    - incident_commander
    - security_response
    - privacy_owner
    - legal_compliance
    - system_owner
  stages:
    - intake_and_triage
    - containment_and_evidence
    - scope_and_impact_assessment
    - notification_decision
    - remediation_and_recovery
    - post_incident_review
  decision_log_required: true
  preserve_evidence_with_restricted_access: true
  legal_deadline_rule: verify_current_applicable_law
  user_notification_rule: verified_facts_and_applicable_duties
  closure_requires:
    - confirmed_containment
    - assessed_scope_and_impact
    - documented_notification_decision
    - remediation_validated
    - outstanding_actions_owned
```

This configuration is an **illustrative process document**, not a legal rule or deployed software.

### Coordination pseudocode example

```text
on_privacy_incident_report(report):
    case = create_restricted_case(report)
    record_detection_and_awareness_times(case)
    assign_incident_commander(case)
    notify_security_privacy_and_legal_owners(case)

    if report.indicates_active_exposure:
        execute_authorized_containment(case)
        preserve_relevant_evidence(case)

    classify_preliminarily(case, allow_unknown=True)
    assess_data_subjects_and_impacts(case)
    legal_owner.evaluate_applicable_notification_duties(case)
    record_decisions_and_uncertainties(case)

    implement_and_validate_remediation(case)
    track_partner_and_subject_communications(case)
    schedule_follow_up_and_postmortem(case)
```

This is governance pseudocode and does not replace real escalation, legal review, and investigation mechanisms. Every notification decision must be grounded in context, law, and known facts.

### Initial intake checklist

- [ ] Ticket/case ID and coordinator assigned.
- [ ] Detection and awareness times recorded with explicit time-zone timestamps.
- [ ] Security, privacy, and legal teams notified per trigger mechanism.
- [ ] Evaluated whether ongoing exposure risk requires immediate containment.
- [ ] Potentially affected personal data, sources, and initial recipients identified.
- [ ] Minimum evidence stored in a protected location with a designated custodian.
- [ ] List of unknowns and accountable owners to verify them established.
- [ ] Schedule set for notification obligation decision under applicable law/contracts.
- [ ] Measures in place to ensure consistent internal messaging and limit further data spread.

"Initial" here is operational guidance, **not a legal commitment or statutory deadline**.

## 16. Case study: tenant check flaw in an API

### Context

An API `GET /v1/orders/{id}` verifies that the caller is logged in, but fails to check which tenant owns the order. A customer reports that changing the ID in the URL reveals another person's order status and shipping address.

### Required progression

**Step 1 – Intake:** create a case, save the request ID, and document reproduction using controlled test accounts and test data. Avoid unnecessary continued querying of real data.

**Step 2 – Containment:** temporarily disable the endpoint or enforce owner/tenant constraints on the backend; protect logs and record exact deployment time. Check other APIs sharing the same authorization library or serializer.

**Step 3 – Scoping:** examine deployment history, access logs, and access paths. Determine the number of potentially exposed records, fields returned in responses, number of verified callers, and any log gap intervals.

**Step 4 – Impact assessment:** shipping addresses and recipient names can create harassment, phishing, or personal safety risks. Distinguish confirmed accesses from potential accessibility due to the bug.

**Step 5 – Obligation decision:** privacy/legal teams evaluate data breach classification, notification criteria, and contractual obligations within applicable jurisdictions; document the decision and rationale.

**Step 6 – Remediation:** test object-level and field-level authorization, multi-tenant isolation, minimal response field allowlists, pagination, and anti-enumeration. Review caches, exports, and logs containing old responses.

**Step 7 – Post-incident review:** add regression tests, review APIs under Privacy by Design, and audit endpoints sharing the same query pattern.

### Illustrative regression test example

```typescript
it("does not expose another tenant's order", async () => {
  const result = await clientForTenantA.get("/v1/orders/order-of-tenant-b");
  expect([403, 404]).toContain(result.status);
  expect(JSON.stringify(result.body)).not.toContain("recipient_address");
});

it("returns only allowed fields for an owned order", async () => {
  const result = await clientForTenantA.get("/v1/orders/owned-order");
  expect(result.status).toBe(200);
  expect(Object.keys(result.body).sort()).toEqual(
    ["id", "status", "total"].sort()
  );
});
```

This is a simple test example, insufficient on its own to verify an entire system. Real tests must provision tenant-separated data and identities, and cover roles, schemas, API versions, query parameters, and export jobs. Choosing status `403` vs `404` must align with policy/contracts.

## 17. Scenario: accidentally deleted or ransomware-encrypted data

A service storing personal profiles suffers a migration bug and alters or accidentally deletes a data table. There is no evidence of unauthorized reading, yet users cannot access their information or processing results are wrong.

Must check:

- Can data be fully restored from backups, transaction logs, or replicas?
- Were backups affected, too old, or untested for restoration?
- Was erroneously altered data propagated to partners or used in business decisions?
- Can the system restore **the right version** without losing valid updates made after the backup timestamp?
- Did the incident cause individuals to lose services, assets, opportunities, or critical information?
- Are there notification obligations under law/contract despite no evidence of exfiltration?

Do not blindly restore an old snapshot when relevant data was legitimately modified or deleted after the snapshot timestamp. Merge/reconciliation plans, checkpoints, and integrity verification are needed, while preventing legitimately erased data from reappearing via backup restoration.

If ransomware shows signs of data exfiltration, evaluate **confidentiality** separately alongside **availability** recovery.

## 18. Scenario: misdirected email and lost device

### 18.1. Misdirected email containing personal data

An employee sends a customer spreadsheet containing names, emails, and phone numbers to an unauthorized external address.

Reasonable actions may include: notifying immediately via internal channels, verifying the actual file sent, the recipient, and whether they opened, forwarded, or downloaded it, requesting deletion/non-use through an authorized process, revoking links if applicable, and recording evidence of steps taken. Do not attach the sensitive file again in handling threads.

**Safety cannot be claimed simply because the recipient says they have not read it**, nor can email recall be assumed to succeed. Assess risk based on content, recipient, usability, and actual evidence.

### 18.2. Lost phone containing offline data

An employee's device is lost while caching customer shipping addresses. Factors to check: screen lock enabled, sensitive data appropriately encrypted, key protection, cache TTL, session status, data visible on lock-screen notifications, remote wipe capability, and whether the device is online.

Sessions can be revoked and wipe commands issued via device management, but remote commands **are not guaranteed to execute while the device is offline**. Before an incident, organizations must minimize local data, set TTLs, and protect keys; after an incident, do not claim "no impact" without verification.

### 18.3. Accidentally granting broad permissions to a contractor

A contractor account had access to logs containing emails and user IDs across all tenants for several months. There is no evidence the account exploited the data.

This indicates excessive access beyond need; revoke permissions immediately, assess actual access and log limitations, and classify as an appropriate privacy/security incident. If there is only a misconfiguration without evidence of access or disclosure, any data breach determination must rely on criteria and factual evaluation rather than intuition.

## 19. From incident response to prevention via Privacy by Design

A serious incident should drive design changes, not just a single configuration tweak. Preventive measures should tie directly to observed root causes and impacts.

| Data lifecycle stage | Measures to reduce likelihood/impact |
| --- | --- |
| Purpose definition | Do not collect data not serving the task; segregate purposes and recipients |
| Collection | Minimize sensitive fields, provide transparent notice, establish appropriate processing basis |
| API design | Minimal DTOs/responses, check owner/tenant/field, block mass export |
| Storage | Data classification, encryption, key management, trust boundary separation, tested backups |
| Internal access | Least privilege, MFA, JIT, separation of admin duties and data access |
| Logging | Redact at source, do not log secrets, reliable audit trails, log access control |
| Partner sharing | Minimal data contracts, permission monitoring, SDK/tag and subprocessor reviews |
| Retention/deletion | TTLs, purge mappings/caches/exports, prevent resurrection of expired data |
| Subject rights | Clear access/rectification/erasure workflows, propagate to auxiliary systems when appropriate |
| Impact assessment | Identify and mitigate risk before deploying tracking, sensitive data, or large-scale processing |

### Early detection controls

- Monitor changes to public ACLs, bucket policies, API permissions, and anomalous downloads.
- Test for BOLA/IDOR, multi-tenant isolation, and response schemas.
- Test rollback/restore and post-restore data deletion.
- Detect sensitive access outside role/purpose or large-scale exports.
- Review changes to partners, SDKs, and processing purposes.
- Maintain a data inventory and data flow map.

Less data, narrower permissions, and shorter retention generally **reduce the number of individuals and scope of impact** if an incident occurs. However, controls must be verified in practice, not merely documented on paper.

## 20. Post-incident review: root causes and response quality metrics

A post-incident review aims to improve systems and processes rather than assign blame based on speculation. It should cover:

1. Timeline: onset, detection, intake, containment, scoping, notification (if any), recovery, closure.
2. Direct causes and systemic factors: missing tests, overly broad permission policies, unreviewed changes, missing data inventory?
3. Controls that could have prevented or reduced impact, and how effectively they operated in practice.
4. Final impact scope and remaining unknowns.
5. Notification decisions and rationale, plus continuing obligations.
6. Remediation actions with owners, target dates, and verification methods.
7. Lessons for privacy design, product, operations, vendors, and customer support.

### Tracking metrics

| Metric | Meaning | Caveat when interpreting |
| --- | --- | --- |
| Time to detect | Interval from indicator onset to detection | Incidents with unknown start times cannot be measured precisely |
| Time to contain | Interval from detection to blocking the primary leak path | Fast containment does not guarantee all access paths are closed |
| Time to scope | Effectiveness of data inventory and evidence sources | Do not rush timelines into unsupported conclusions |
| Percentage of endpoints with auth tests | BOLA/field/tenant test coverage | Test count does not guarantee test quality |
| Recurring incidents with same root cause | Effectiveness of root-cause remediation | Requires consistent root-cause categorization |
| Percentage of post-mortem actions verified | Sustainable improvement capability | Do not treat "ticket closed" as an effective control |
| Partner SLA compliance rate | Coordination capability | Evaluate both timeliness and quality of evidence provided |

The goal is not to drive down "reported incident counts" by discouraging employees from reporting. **Encouraging early detection and reporting** may raise ticket volume in the short term while reducing exposure duration and harm.

## 21. Tabletop exercises before a real incident occurs

Organizations can run **tabletop exercises** and test procedures using synthetic data without creating a real leak.

### Exercise scenario: 24-hour public storage

Suppose an object storage bucket containing a contact list was configured publicly for 24 hours; logs only prove several downloads from unidentified addresses. The exercise team must answer:

- Who receives the report and activates the response team?
- What measures stop public access while preserving configuration/log evidence?
- Which records were actually within the exposure boundary?
- How do we distinguish download counts, record counts, and subject counts?
- Which regulations and contracts may trigger notification duties?
- If downloaders are unknown, how is the risk level articulated?
- If data propagated to a CDN/partner, how is it checked and deletion requested?
- Who verifies the configuration is fixed across all environments?
- Which post-incident actions prevent public misconfigurations from recurring?

### Process verification

- [ ] Contact lists for security, privacy, legal, and communications are current.
- [ ] After-hours escalation channels and delegation mechanisms exist when owners are away.
- [ ] Sources exist to retrieve data inventory, partner contracts, and sensitive data types.
- [ ] Consistent methods exist for recording timestamps and evidence decisions.
- [ ] Playbooks cover misdirected email, public storage, API data leaks, and ransomware.
- [ ] Restricted-access evidence vault, retention rules, and access revocation exist.
- [ ] Designated roles determine notification requirements under effective legal texts.
- [ ] Preliminary communication templates avoid unverified assertions.
- [ ] Procedures verify fixes, check caches/backups/exports, and test against regression.
- [ ] System tracks post-incident actions until verified complete.

## 22. Common mistakes

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Investigating only if data exfiltration is proven | Misses data loss/alteration or unauthorized access | Evaluate confidentiality, integrity, availability, and purpose violations |
| Assuming every privacy incident is a data breach | Misclassifies legal conditions and obligations | Triage broadly, distinguish concepts, and verify bases |
| Concluding "no one was affected" when logs are missing | Turns lack of evidence into a claim of zero risk | Record undetermined status and investigation limits |
| Waiting for full investigation before consulting legal/privacy | Risk missing deadlines and reporting mechanisms | Activate early and track obligation clocks |
| Fixing only the endpoint without checking caches/exports | Copies of data remain in other systems | Inventory all flows and recipients |
| Putting real data files into general tickets/chats | Expands the data exposure scope | Store evidence in a dedicated vault and use reference IDs |
| Deleting all logs immediately after containment | Destroys ability to investigate and prove scope | Preserve under controlled access, retain per purpose and obligations |
| Claiming remote wipe erased a lost device immediately | Device may be offline or miss the command | Rely on encryption, minimize caches, set TTLs, and confirm status |
| Treating encryption as sufficient even when keys leaked | Data may still be readable | Assess keys, algorithms, decryption points, and recipients |
| Writing post-mortems without verifying fixes | Root cause can recur | Close actions only with evidence of effectiveness |
| Copying one country's notification deadline for every case | Incorrect legal compliance | Determine currently effective law, role, timing, and criteria |
| Using an incident as a pretext for unlimited surveillance data collection | Creates out-of-purpose processing and new risks | Minimize logs, control access, set TTLs, and assess purpose |

## 23. Response checklist across the data lifecycle

**When designing before an incident**

- [ ] Know what personal data is collected, its purpose, and recipients.
- [ ] Maintain data classification, retention limits, deletion policies, and data flow maps.
- [ ] Enforce least-privilege access, encryption, and monitoring across APIs, storage, and logs.
- [ ] Provide an easy-to-use privacy incident reporting process for all teams.
- [ ] Maintain rosters for security, privacy, legal, communications, and partner contacts.
- [ ] Prepare templates for timelines, impact assessments, and decision logs.
- [ ] Run exercises testing backups, recovery, access revocation, and notifications.

**When an incident is detected**

- [ ] Create a secured case and record timestamps.
- [ ] Determine status: "ongoing," "contained," or "unclear."
- [ ] Stop ongoing impact as authorized while preserving evidence under controlled access.
- [ ] Identify data categories, data subjects, potentially accessing parties, and related copies.
- [ ] Assess impact on individual rights, severity, and confidence in conclusions.
- [ ] Verify notification duties and actual legal/contractual deadlines.
- [ ] Coordinate consistent, transparent messaging and appropriate protective guidance.

**After remediation**

- [ ] Verify the flaw is blocked across all related paths.
- [ ] Restore data accuracy/availability as needed and prevent deleted data from resurfacing.
- [ ] Track partner actions and data subject requests to completion.
- [ ] Store incident records and evidence per policy, with restricted access and proper TTLs.
- [ ] Update privacy impact assessments and data maps if flows changed.
- [ ] Conduct root-cause post-mortem, assign owners, and verify corrective measures.

### Self-check questions

1. A system collects precise location beyond its stated purpose, with no unauthorized third-party access. What type of incident might this be?
2. If the only copy of personal data is destroyed, why shouldn't one conclude "no data breach because no data was leaked"?
3. What is the difference between "no evidence of exfiltration" and "verified no exfiltration"?
4. What minimum details should be logged at incident intake without creating another leak inside the ticket?
5. When should the privacy/legal team be engaged, and why not wait until all facts are known?
6. An encrypted laptop is lost: what factors must be verified before assessing risk to individuals?
7. Why can restoring an old backup reintroduce data that was validly erased upon request?
8. After fixing a public bucket configuration, what data paths and evidence still need checking?
9. Do notifications to competent authorities and affected individuals always share the same criteria, deadlines, and content?
10. Should a post-incident action item be considered complete when the ticket closes or when the new control is verified operating?

## 24. Conclusion

A **privacy incident** is a signal that an activity may cause harm or violate privacy protection requirements. A **personal data breach** is a specific category of incident involving security consequences for personal data, including loss of confidentiality, integrity, or availability depending on the applicable definition. Effective handling requires early intake, evidence-based triage, containment, scoping, individual impact assessment, evaluation of legal notification obligations, and verified remediation.

Protecting privacy before and after an incident is a continuous process: **data minimization, purpose limitation, transparency with data subjects, sharing controls, retention and deletion, fulfillment of subject rights, and privacy impact assessments**. Systems prepared with detection and response capabilities reduce exposure duration, prevent secondary spread during investigation, and learn from root causes to keep incidents from recurring.
