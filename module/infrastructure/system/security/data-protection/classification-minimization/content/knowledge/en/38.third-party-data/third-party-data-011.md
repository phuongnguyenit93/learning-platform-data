# Third-party incident

## Learning objectives

After this lesson, learners can:

- Explain a **third-party incident** in the data processing chain, distinguishing **security incident, personal data breach, privacy incident, service outage, suspected incident**, and **contractual non-compliance** without equating every alert with a legal conclusion.
- Locate **processor, service, account, processing activity, data category, classification, purpose, tenant, region, subprocessor, and copy target** from the *data processor inventory* to scope impact.
- Organize an **intake -> source verification -> triage -> containment -> parallel investigation -> notification obligations -> remediation -> verification -> closure** workflow with clear ownership and timeline.
- Clarify responsibilities across **controller/processor/subprocessor/independent controller**, incident commander, privacy/legal, security, service owner, data owner, and communications; assess roles based on **actual processing activities**, not merely contract labels.
- Design a **notification clock** under applicable contracts and regulations: incident awareness timestamp, receipt of information, impact confirmation, and notification timing; avoid applying a single hour limit across all systems.
- Respond appropriately to **vendor data leak, compromised API key, support-access misuse, SaaS wrong-tenant disclosure, cloud storage exposure, log/trace PII leakage, OCR/AI/RAG routing, subprocessor incidents, backup/restore, and vendor unavailability**.
- Practice **data minimization during investigation**: do not download additional full customer dumps, do not paste raw PII into tickets/chat/email, and collect evidence with chain-of-custody, dedicated access controls, and retention.
- Use **runbooks, risk matrices, YAML policies, JSON Schema, SQL, Python, and Java/Spring Boot pseudocode** to manage incidents, inspect states, and prevent out-of-scope data egress.
- Design **acknowledgment vs verified remediation**, processor/subprocessor reconciliation, deletion/revocation/restoration gates, and how to report **VERIFIED/PENDING/UNKNOWN**.
- Run **tabletop exercises, negative tests, and synthetic canaries**, validate escalation timing, and report incidents without claiming beyond what is actually known.

This lesson belongs to the **Third-party** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module teaches how to design data classification and minimization policies spanning inventory, sensitivity labels, purposes, and sharing scopes through masking, collection limits, retention, deletion, and protection of logs, copies, and test data across the full lifecycle. **Third-party incident** is where those decisions must operate under emergency conditions: the organization no longer has full observability into the receiving system, yet must still know **what data went where, who is responsible for what, which privileges must be revoked, and what evidence suffices for each conclusion**.

> **Guiding principle:** A notice stating "the vendor has resolved the issue" does not by itself prove customer data was unaffected, does not prove subprocessors or backups were remediated, and does not waive responsibilities for notification assessment, usage restriction, or support for affected individuals under applicable obligations.

## 1. What is a third-party incident?

A **third-party incident** is an event or suspected event affecting the confidentiality, integrity, availability, or purpose alignment of data/systems when an **external recipient or service provider** is involved in processing or has access capability.

It may involve:

1. **Loss of confidentiality:** a vendor exposes files, logs, tokens, or contact information.
2. **Wrong recipient:** a webhook, email, file share, or API response sends tenant A's data to tenant B.
3. **Wrong purpose:** a processor uses prompts/tickets to train models outside the approved scope.
4. **Wrong location/recipient:** transferring data to an unapproved region or subprocessor.
5. **Loss of integrity:** a processor alters/misprocesses data or returns untrustworthy results.
6. **Loss of availability:** an outage or ransomware at a vendor disrupts deletion, update, or required access workflows.
7. **Loss of lifecycle control:** a vendor retains files/logs/backups past valid periods or fails to process deletion requests.
8. **Privilege abuse:** a support account, API token, OAuth grant, or integration credential is compromised.
9. **Supply-chain incident:** a subprocessor is breached even though the primary processor has not yet provided details.
10. **Unconfirmed signal:** suspected data exfiltration, anomalous egress, researcher report, or a synthetic canary appearing outside scope.

Not every incident is necessarily a **personal data breach**. Conversely, an "availability only" incident can still impact personal data if data is lost or becomes inaccessible relative to obligations. Events must be **classified based on facts and applicable regulations**, avoiding attaching a legal conclusion immediately upon receiving an alert.

## 2. Distinguishing incident, breach, violation, and near miss

| Type | Example | Recommended first step |
| --- | --- | --- |
| **Security incident** | Anomalous access detected on a vendor API key | Contain, preserve evidence, triage impact |
| **Suspected data breach** | Vendor states data may have been accessed without authorization | Verify scope; run obligation review under uncertainty state |
| **Confirmed personal data breach** | Evidence shows PII files were exposed to an unauthorized recipient | Incident response + notification decisions per law/contract |
| **Privacy/purpose violation** | Vendor uses data for AI features outside the approved purpose | Stop secondary use; review data copies, rights, and contract |
| **Service outage** | OCR processor is unavailable for 6 hours | BCP, backlog, integrity/retry checks, assess availability impact |
| **Integrity incident** | Vendor misprocesses verification statuses | Pause imports, reconcile, perform controlled correction/rollback |
| **Retention/deletion incident** | Data copies remain after the valid retention boundary | Restrict, build target inventory, run deletion/exception workflow |
| **Near miss** | Public bucket misconfiguration blocked before any transfer | Record, test guardrails, do not self-claim a data leak occurred |
| **Contractual deviation** | New subprocessor appears without proper prior notice | Review change, contractual obligations, and data already transferred |
| **Unknown alert** | A researcher sends a URL with unverified sample evidence | Do not open arbitrary URLs/raw data; verify source and scope |

A single event can span multiple categories. For example, a **leaked API key** is both a security incident and a potential data breach, and also requires **rotate/revoke** plus usage history inspection.

### "No evidence of exfiltration" is not "no exfiltration occurred"

Observability is limited if the vendor did not retain sufficient logs. Set the state to **NOT_CONFIRMED/UNKNOWN** and document the investigation methodology, rather than forcing a "No data affected" conclusion simply because no log match was found.

## 3. How does a vendor incident differ from an internal incident?

When an internal system suffers an incident, engineering teams can inspect accounts, networks, databases, logs, and backups directly. With a processor/vendor, much of the visibility depends on:

- Vendor incident contact and responsiveness.
- Contract/DPA and cooperation obligations.
- Logs the vendor chooses to provide.
- SaaS account/tier, configuration, and data residency.
- Subprocessor list and backup/replica semantics.
- Investigation/audit support rights under the agreement.
- Contractual notification timelines.
- Preservation, disclosure, and evidence restrictions.
- Region/country and applicable legal requirements.
- Access to forensic reports and third-party assessments.
- Conditions for retaining data for investigation while restricting further use.
- Risk that the vendor continues using data before scope is clear.

Therefore, the incident plan must already contain **verified contact channels, relationship inventory, approved data lists, and data flow diagrams**, rather than starting by asking "are we using this vendor?" after an incident has already occurred.

## 4. Data processor inventory is the starting point

Before responding, you must look up the exact **processing relationship**, not just the vendor name.

| Attribute | Incident response question |
| --- | --- |
| `processor_ref`/`legal_entity_ref` | Which legal entity is responsible? |
| `service_ref`/`product_tier_ref` | Which service/endpoint and which contract applies? |
| `account_ref`/`environment_ref` | Production or test, and which workspace? |
| `role_assessment_ref` | Processor or independent controller in this activity? |
| `activity_ref`/`purpose_ref` | What processing activity is permitted? |
| `source_asset_refs` | Which DB/file/event/log is transferred? |
| `data_category_refs` | Contact, identity, OCR, financial, metadata...? |
| `classification_refs` | PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED...? |
| `allowed_field_set_ref` | Which fields is the vendor permitted to receive? |
| `tenant_scope_ref` | Which tenants/subjects could be affected? |
| `region_and_support_refs` | Where do storage, processing, and remote support reside? |
| `subprocessor_edges` | Who else may receive the data downstream? |
| `retention_policy_ref` | How long does data remain in active/cache/log/backup stores? |
| `contract_ref`/`dpa_ref` | What are the notification/cooperation/return/delete terms? |
| `access_refs` | Which tokens, OAuth grants, or support roles must be handled? |
| `risk_review_ref` | Which risks/conditions were accepted? |
| `owner_and_escalation_refs` | Who holds decision authority? |
| `copy_target_refs` | Where might copies of the data exist? |

**Inventory can become stale.** Always cross-check against actual egress, IAM, contracts, and subprocessor notifications. Discovering an unrecorded vendor is an **incident discovery finding**, not a reason to ignore it.

## 5. Roles and responsibilities across parties

Roles must be assigned based on actual reality and applicable regulations:

- **Party determining the purpose (typically the controller):** assesses impact on data subjects, directs appropriate remediation measures, decides notifications under applicable obligations, and ensures lawful processing with evidence.
- **Processor:** detects/assesses incidents within its own systems, assists the instructing party, supplies information on time, and follows valid instructions under contract/law.
- **Subprocessor:** processes the delegated portion, may be required to notify/escalate to the primary processor, and participates in containment/remediation under contract.
- **Independent controller:** carries its own obligations for activities it independently determines; requires information coordination rather than assuming "only the originating controller has obligations."
- **Joint controllers:** obligations and coordination mechanisms follow the arrangement and applicable law; requires a dedicated role review per activity.
- **Business/data owner:** knows the purpose, records, affected populations, impact severity, and service continuity needs.
- **Security/incident commander:** coordinates technical response, containment, evidence, and timeline.
- **Privacy/legal:** determines notification triggers, affected individuals' rights, cross-border impacts, and contractual obligations.
- **Vendor relationship owner/procurement:** manages official channels, contracts, and vendor escalation.
- **Engineering/platform:** handles token/IAM/network controls, API/dataflow changes, and restore/verification.
- **Communications/customer support:** delivers consistent, reviewed messaging without leaking additional PII.

**Do not assume one person must approve everything.** Some containment actions are pre-authorized in runbooks; legal notifications and public disclosures require the proper authority.

## 6. Reference RACI matrix

R = Responsible, A = Accountable, C = Consulted, I = Informed. This is an **internal template** and may vary by organization and regulation.

| Task | Incident commander | Vendor owner | Privacy/legal | Security/engineering | Data owner |
| --- | --- | --- | --- | --- | --- |
| Intake and open incident | A/R | R | I | C | I |
| Verify vendor alert | A | R | C | R | C |
| Trace data flows/affected scope | A | C | C | R | R |
| Contain credentials/egress | A | C | C | R | I |
| Assess legal/contract notifications | C | C | A/R | C | C |
| Activate BCP/service fallback | A | C | C | R | C |
| Request forensic facts from vendor | A | R | C | C | I |
| Remediation/correction/deletion | A | R | C | R | R |
| Verify targets/copies | A | R | C | R | C |
| Approve closure | A | C | C | R | C |
| Post-incident review | A/R | R | C | R | R |

Do not use RACI to evade legal obligations of either the organization or the vendor. **Decisions may require multiple approvals** when affecting users, regulatory notifications, or data deletion/holds.

## 7. Input signals and intake channels

A third-party incident can originate from:

1. Official vendor email/API security notice.
2. Status page or service advisory.
3. Processor security contact.
4. Subprocessor notice forwarded by parent processor.
5. Cloud audit logs/IAM alerts.
6. Egress proxy/WAF/DLP alerts.
7. Synthetic canary appearing in an unapproved sink.
8. User reporting wrong account/tenant exposure.
9. Researcher disclosure or bug bounty submission.
10. Customer support evidence.
11. Contract/subprocessor change notice.
12. Relevant regulatory or public reports.
13. Internal monitoring detecting timeouts or response corruption.
14. Audit findings regarding data retention or model training.
15. AI prompt logs or analytics exports containing out-of-scope data.

### Authenticating notices

Do not blindly trust an "urgent security report" email containing a download or login link; it may be phishing. Use the **recorded official vendor contact**, verify the domain, and verify signatures or authenticated channels wherever possible. Never paste production credentials into a vendor incident form. You may **escalate rapidly** while verifying authenticity, but never let a spoofed request trigger destructive data actions.

### Do not treat a status page as the complete source of truth

A status page may only state that an API is down without listing affected tenants or data. Conversely, a targeted customer breach may never appear publicly. You must rely on **relationship-specific channels** and actual telemetry.

## 8. Minimum fields when opening an incident record

An initial record may contain:

```yaml
third_party_incident_intake:
  incident_ref: TPI-DEMO-2026-104
  source_notice_ref: VENDOR-NOTICE-DEMO-104
  vendor_relationship_ref: REL-OCR-DEMO-104
  initial_category: SUSPECTED_UNAUTHORIZED_ACCESS
  received_at: "2026-11-30T10:15:00+07:00"
  reporter_channel: VERIFIED_VENDOR_SECURITY_CONTACT
  claimed_event_window:
    start: "2026-11-29T22:00:00+07:00"
    end: UNKNOWN
  known_data_categories:
    - IDENTITY_IMAGE
    - OCR_DERIVED_TEXT
  initial_classification: RESTRICTED
  tenant_scope_ref: SCOPE-UNDER-REVIEW
  subprocessor_scope: UNKNOWN
  current_confidence: PARTIAL
  immediate_containment_ref: ACTION-RESTRICT-104
  incident_owner_role: SECURITY_INCIDENT_COMMANDER
  legal_notification_assessment_ref: PENDING_REVIEW
  public_status: NOT_CONFIRMED
```

This is **synthetic metadata**. In practice, keep **received_at, vendor_aware_at (if provided by the vendor), internally_assessed_aware_at, confirmed_at, and notification_sent_at** separate along with the source for each milestone. Never overwrite original timestamps when updates arrive.

### Do not put raw evidence in description fields

Instead of pasting document photos or affected individuals' emails into an incident ticket, use **restricted evidence refs**. An incident channel can include recipients from multiple teams, and ticketing/chat/log automations often have different retention policies from source data.

## 9. Incident state machine

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> AUTHENTICATING_NOTICE
  AUTHENTICATING_NOTICE --> TRIAGE: Source credible
  AUTHENTICATING_NOTICE --> DISMISSED_WITH_EVIDENCE: False / irrelevant
  TRIAGE --> CONTAINMENT_IN_PROGRESS
  CONTAINMENT_IN_PROGRESS --> SCOPE_INVESTIGATION
  SCOPE_INVESTIGATION --> REGULATORY_CONTRACT_REVIEW
  REGULATORY_CONTRACT_REVIEW --> REMEDIATION_IN_PROGRESS
  REMEDIATION_IN_PROGRESS --> VERIFYING
  VERIFYING --> RECONCILING: Missing targets / information
  RECONCILING --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: Approved closure and evidence
  TRIAGE --> SCOPE_INVESTIGATION: Already safely contained
  CLOSED_WITH_SCOPE --> [*]
  DISMISSED_WITH_EVIDENCE --> [*]
```

**The state machine does not have to execute strictly sequentially.** In real incidents, **containment, notification assessment, and forensic inquiry must run in parallel** so teams do not wait for the vendor to finish investigating before checking deadlines or revoking an exposed token. You can also add `REOPENED` if new evidence or a late subprocessor notice arrives.

### States must reflect evidence

- `RECEIVED`: alert received, not yet confirmed credible.
- `TRIAGE`: urgency and potential affected scope assessed.
- `CONTAINMENT_IN_PROGRESS`: actively blocking access, transfers, or routes.
- `SCOPE_INVESTIGATION`: identifying accounts, tenants, data/copies, and attacker window.
- `REGULATORY_CONTRACT_REVIEW`: evaluating obligations and clocks.
- `REMEDIATION_IN_PROGRESS`: fixing root cause/configuration and handling data.
- `VERIFYING`: obtaining verification from sources and recipients.
- `RECONCILING`: unknown/pending targets or conflicting evidence remain.
- `CLOSED_WITH_SCOPE`: closed against approved criteria with residual risks documented.
- `DISMISSED_WITH_EVIDENCE`: verified grounds exist showing out-of-scope, not merely because an alert stopped firing.

## 10. Triage: urgency and impact assessment

Priority does not depend solely on record counts. A single secret with full storage read access or one identity document image can be more severe than thousands of metrics records.

### Assessment axes

| Axis | Question |
| --- | --- |
| Data sensitivity | Does it involve identity, financial, health, contact, credentials, or derived sensitive data? |
| Scope | How many tenants/subjects/records/periods? Confirmed or estimated? |
| Exposure | Public/unauthorized access or internal misconfiguration only? |
| Duration | Since when, and is it still ongoing? |
| Attacker capability | Was there exfiltration, export, or admin access? |
| Service integrity | Were statuses/data corrupted or records modified? |
| Availability | Does vendor outage block access, deletion, or correction rights? |
| Recipient chain | Are subprocessors, CDNs, models, backups, or logs involved? |
| Re-identification | Is pseudonymous/aggregate data linkable? |
| Purpose deviation | Did the vendor use data outside the approved activity? |
| Geography | Were transfers, storage locations, or support access out of scope? |
| Evidence confidence | Are logs complete, partial, missing, or vendor-claim-only? |
| Reversibility | Can tokens be revoked, or has data already been downloaded/copied externally? |
| Vulnerable populations | Are high-risk groups affected in context? |
| Contract/notification | Are there contractual thresholds, deadlines, or immediate escalation clauses? |

### Assessment example

A vendor reports "read access was opened to 12 files": if those 12 files are identity document images exposed via public URLs for hours, risk can be **high** despite the small file count. If those 12 files are synthetic test cases in an isolated sandbox, the impact is different. **Do not apply a single numeric formula to determine legal severity.**

## 11. Scope investigation via the data graph

```mermaid
flowchart TD
  NOTE["Vendor notice / detector"] --> REL["Resolve relationship/service/account"]
  REL --> SRC["Source assets, fields and classification"]
  REL --> FLOW["Actual transfer/egress observations"]
  SRC --> SCOPE["Potential subjects, tenants, time window"]
  FLOW --> SUB["Processor + subprocessors + regions"]
  SUB --> COPY["Active, temp, log, cache, derived, backup copies"]
  SCOPE --> RISK["Impact & notification assessment"]
  COPY --> RISK
  REL --> ACT["Credential/access containment"]
  ACT --> CHECK["Verify access revoked / new transfers stopped"]
  RISK --> CASE["Incident evidence + unknowns + owners"]
  CHECK --> CASE
```

From the incident notice, trace back through **source revision, field allowlist, tenant scope, transfer jobs, message IDs, vendor endpoint/account, location, and time window**. Each edge can be classified as:

- **CONFIRMED:** evidence supports that the target received or processed the data.
- **PLAUSIBLE:** the access path could have occurred, without complete logs.
- **NOT_APPLICABLE:** checked and confirmed outside scope.
- **UNKNOWN:** lacking visibility or facing conflicting information.

Do not promote `PLAUSIBLE` to `CONFIRMED` just to finish a report quickly; nor ignore it simply for lack of evidence.

## 12. Investigating timelines: which timestamp is the source of truth?

An incident may involve multiple timestamps:

```text
T0  Attacker/vulnerability window begins (estimated)
T1  Vendor monitoring detects anomaly
T2  Vendor personnel establishes awareness per their process
T3  Vendor sends notice to official customer channel
T4  Customer incident team receives notice
T5  Customer assesses awareness/impact under applicable rules
T6  Technical containment is effective
T7  Updated scope/subprocessor facts arrive
T8  Contract/regulatory/affected-person notices, if required
T9  Remediation verified for stated targets
T10 Closure review and ongoing residual-risk tracking
```

**Do not automatically equate** `vendor_detected_at` with `customer_aware_at`, and do not anchor notification deadlines to when a ticket is closed. Legal milestones may differ from tool timestamps. Record **timestamp with timezone, event, source, verification method, confidence, and updater**; preserve correction history.

## 13. Notification obligations: contracts and applicable regulations

Incident notices may need to go to **controllers, upstream processors, customers, affected individuals, competent authorities, insurers, or partners**, depending on legal relationships, contracts, data, and impact.

### Do not enforce a single "universal deadline"

Multiple legal regimes exist. For example, **GDPR** sets distinct rules for a processor to notify the controller "without undue delay" after becoming aware of a personal data breach, and for a controller to notify the supervisory authority under specified conditions within a **72-hour** window where feasible from becoming aware of the breach. That rule **does not apply by default to every incident, organization, country, or recipient**. When Vietnamese law applies, relevant data protection and cybersecurity regulations as well as contracts must be verified by legal/privacy based on **current applicability, subject scope, and competent authorities**. Never infer a deadline solely from when a vendor sent an email.

### Decision flow

1. Identify the relevant **activity/role/jurisdiction**.
2. Classify the event: security incident, personal data breach, confidentiality/integrity/availability impact, or purpose deviation.
3. Determine the **awareness**/trigger point under the specific governing rule or contract.
4. Check thresholds, exemptions, risk levels, and required recipients.
5. Calculate deadlines by timezone/calendar and trigger; assign an authorized sign-off owner.
6. If facts remain incomplete, evaluate **phased/initial notification** where required—do not wait for full root cause before opening review.
7. Messages should contain minimal data, confirmed facts, unknowns, and an update schedule.
8. Store notice versions, recipients, timestamps, and transmission/receipt evidence.
9. Update notifications when scope changes or subprocessors are added.
10. Never disclose raw lists of affected subjects through unapproved channels.

### Operational rule

**Notification clocks may be running while the vendor is still investigating.** Security and privacy/legal must share timestamps and facts early; a vendor's "pending forensic report" status does not pause another party's obligations.

## 14. What should a vendor information request ask for?

A structured request avoids back-and-forth emails that waste critical time.

| Information group | Questions |
| --- | --- |
| Identity | Incident reference, contact, affected legal entity/service |
| Timeline | First observed, awareness, detection, containment times with timezone |
| Event | Unauthorized access, misrouting, encryption loss, ransomware, deletion failure? |
| Root cause | Known, suspected, unknown; do not force premature conclusions |
| Data | Categories, fields, counts, record/tenant scope refs |
| Exposure | Accessed, viewed, exported, altered, deleted, encrypted? Evidence confidence? |
| Product scope | Endpoint/account/tier/version/configuration |
| Geography | Storage, processing, support locations, cross-border flows |
| Subprocessors | Which child recipients may have been or were affected |
| Privileges | Affected accounts, tokens, IAM roles, support sessions |
| Current risk | Attacker still present? URLs public? Tokens valid? |
| Containment | What was blocked, since when, and with what evidence? |
| Logs | What exists, retention, integrity, visibility limits |
| Impact | Services, availability, integrity, tenant/subject effects |
| Copies | Active, cache, CDN, logs, AI derived, backups, DLQ |
| Mitigation | Rotations, patches, policy/ACL changes, restores |
| Notifications | Who has been notified, under which obligation, and when? |
| Assistance | Support for affected-person requests and forensic cooperation |
| Cadence | Next update time and emergency escalation channel |
| Evidence | Artifact refs, report version, attestations, limitations |

**Never ask a vendor to email full dumps or plaintext secrets to prove an incident.** Use secure evidence portals/refs, synthetic or redacted scoped samples where possible, and strict need-to-know controls.

## 15. Containment: stopping harm without destroying evidence

Actions may be needed depending on the threat model and granted authority:

- Revoke/rotate compromised API tokens, OAuth refresh credentials, and webhook signing keys.
- Disable integration service accounts or narrow IAM permissions.
- Block egress to wrong endpoints, accounts, or regions.
- Suspend production sync jobs, CDC connectors, and broker consumers.
- Remove public object access/presigned capabilities, and invalidate CDN caches where appropriate.
- Disable human support sessions or vendor console access.
- Quarantine suspicious payloads/outputs and block downstream replay.
- Block provider fallback to unapproved AI/model vendors.
- Switch to a read-only restricted mode to preserve business continuity.
- Restrict dashboards and exports for datasets suspected of exposure.
- Pause processing purposes that are no longer authorized.
- Apply hold/preservation requirements to evidence before destructive cleanup.
- Redirect email/SMS/payment/test traffic to safe endpoints if needed.

### Containment and forensic preservation can conflict

Immediately deleting all logs or VMs can destroy evidence. Yet leaving a compromised token active just to "observe" is also dangerous. Use **pre-authorized emergency actions, controlled snapshots/log preservation, and explicit owner plus incident commander decisions**, apply appropriate holds/retention, and then execute planned cleanup. Do not assume a "preservation hold" grants every analyst permission to inspect raw data.

## 16. Evidence chain-of-custody and minimization

Evidence may include:

- Vendor incident notice versions.
- Authenticated emails and receipt metadata.
- Access logs/audit trails within approved scope.
- API request/event refs instead of raw bodies.
- IAM grant/role policy snapshots checked to exclude secrets.
- Object ACLs, bucket policies, CDNs, and version IDs.
- Source/event revisions and outbox/CDC sequences.
- Screenshots redacted according to purpose.
- Artifact hashes/checksums where integrity verification is needed.
- Vendor forensic report refs and subprocessor attestations.
- Deletion/credential revocation receipts.
- Regulatory/customer notice versions and delivery records.

### Minimum evidence record

```yaml
incident_evidence:
  evidence_ref: EVID-DEMO-104
  incident_ref: TPI-DEMO-2026-104
  source_ref: VENDOR-PORTAL-RESTRICTED
  artifact_kind: ACCESS_LOG_EXTRACT_METADATA
  collected_at: "2026-11-30T10:30:00+07:00"
  collector_role: AUTHORIZED_IR_ANALYST
  source_window_ref: WINDOW-DEMO-104
  integrity_digest_ref: DIGEST-RESTRICTED-104
  classification: RESTRICTED_METADATA
  storage_ref: EVIDENCE-VAULT-104
  access_policy_ref: IR-NEED-TO-KNOW
  retention_policy_ref: INCIDENT-EVIDENCE-RETENTION
  processing_purpose: SECURITY_INVESTIGATION
  raw_subject_data_in_tickets: false
```

This YAML snippet is an **internal schema example**, not a guarantee of compliance with a specific chain-of-custody standard. Hashes/checksums only support integrity and **may themselves be linkable or require protection**. Evidence stored in the vault requires access control, access auditing, legal holds, expiry, and policy-compliant disposal.

### Do not expand data scope during investigation

An investigator **should not download 1 million customer rows** just to confirm a vendor only received 2 fields if **policy/field projection/event counters and synthetic samples** can verify it. When raw forensic evidence is genuinely required, it needs proper authority, minimal scope, and restricted recipients.

## 17. Protecting communication channels and contact lists

Third-party incidents frequently cause people to create unintended extra copies:

- Incident Slack/chat threads containing screenshots of identity documents.
- Emails CC'ing too many recipients with CSV attachments.
- SaaS tickets containing raw logs.
- Video call screen shares exposing data.
- AI meeting summaries automatically saving sensitive transcripts.
- Vendor portal attachments with unclear retention.
- Shared drive folders with public links.
- Live diagnostic documents containing credentials.
- Public status updates disclosing unverified affected tenants.

### Rules

1. Use authenticated incident channels and a restricted evidence vault.
2. Separate **fact summaries** from raw evidence.
3. Restrict recipients by role/need-to-know rather than blasting all teams.
4. Never put API tokens, passwords, or signed URLs in messages.
5. Redact/minimize customer identifiers to the recipient's authorized scope.
6. Disable/restrict external AI summarizers and recording bots unless approved for that processing.
7. Ensure chat/ticket tools' retention and access are also covered in the processor inventory.
8. When notifying affected users, use approved communications templates and secure channels.
9. Designate a spokesperson to avoid spreading unverified statements.
10. Audit shared incident files and links for post-incident cleanup.

## 18. Classifying impact across confidentiality, integrity, availability, and purpose

| Dimension | Vendor scenario | Required actions |
| --- | --- | --- |
| **Confidentiality** | Identity image made public/read without authorization | Contain access, check logs/exfiltration scope, evaluate notifications |
| **Integrity** | OCR returns mismatched subject/ref/status | Quarantine outputs, perform correction/reconciliation |
| **Availability** | SaaS outage prevents servicing data subject rights | Execute BCP, track backlog, handle recovery and assessment |
| **Purpose restriction** | Data used for AI training outside scope | Stop secondary use, review copies and model artifacts |
| **Minimization** | Email vendor receives full case notes | Narrow contract/field set, review historical copies |
| **Residency/transfer** | Subprocessor shifts processing to another region | Conduct location/legal review, block unauthorized path |
| **Retention** | Logs retained longer than approved | Restrict/erase/review exceptions |
| **Access control** | Vendor token holds wildcard access | Revoke, rotate, investigate actual usage |
| **Lifecycle** | Deletion request accepted but copies remain | Run pending target reconciliation |
| **Recovery** | Backup restore resurrects previously deleted data | Enforce restore gate, tombstones, and verification |

A single incident can simultaneously be a purpose violation and a security breach. Technical remediation alone does not discharge all data rights and obligations; a **cross-functional incident assessment** is required.

## 19. Scenario A: processor leaks an API key or OAuth token

### Scenario

A CRM SaaS reports that an integration token may have experienced anomalous access. The token carried read permissions for tickets and attachments, exceeding its intended purpose of updating statuses.

### Runbook

1. Verify the vendor notice through a trusted channel; do not click phishing links.
2. Check inventory: service/account, token ref, role, scope, data categories, tenants, and subprocessors.
3. Revoke the token, disconnect the connector, and preserve evidence under the emergency runbook.
4. Issue a replacement token only after reviewing need-to-know, purpose, and access boundaries; do not simply carry over wildcard permissions.
5. Inspect the exposure window and export/download events.
6. Use audit metadata, source refs, and data categories to identify potentially affected records; inspect raw records only with proper authorization.
7. Check logs, CI/secrets, support sessions, OAuth grants, and tokens sharing the same scope.
8. Review potential data access, notification obligations, and impact.
9. Request forensic facts, account usage, copies, child processors, and verification scope from the vendor.
10. Run a negative test using a synthetic resource to confirm the revoked credential is truly rejected.
11. Track all `PENDING/UNKNOWN` items; do not close the incident simply because the key was rotated.

**Revoking a token limits future access; it does not retrieve bytes already downloaded beforehand.** Never treat `ROTATED` as proving `NO_EXFILTRATION`.

## 20. Scenario B: vendor sends tenant A's data to tenant B

A webhook using `caseRef` without `tenantRef` causes tenant B's partner to receive tenant A's status or documents.

### Key questions

- Which recipient endpoint/account received the payload?
- Did the actual field set contain status only, raw OCR, or an identity image?
- Which records, tenants, and time windows were affected?
- Are there delivery retries, DLQ messages, or email/CDN/log/backup copies?
- Did the recipient view, store, forward, or use the data?
- Is the recipient a processor, independent controller, or another partner in this activity?
- To what extent can data be restricted, returned, or deleted and verified?
- What corrections/notifications are required by law and contract?
- Are there other tenant-boundary gaps in publishers, consumers, or joins?

### Containment

```text
Stop webhook route / pause affected consumer
  -> verify trusted tenant/resource ownership
  -> reject unapproved recipient mapping
  -> review old retries/outbox/CDCs
  -> contact unintended recipient via approved channel
  -> reconcile derived copies, backup and logs
  -> synthetic cross-tenant regression
```

Fixing a tenant SQL JOIN solves only one root cause. **You must also check action/purpose, field projection, authenticated recipient identity, and endpoint destination.** A valid mapping still does not authorize sending identity document images.

## 21. Scenario C: vendor object storage or CDN exposes documents

Data may reside in current objects, old versions, backups, replicated buckets, CDN caches, signed URLs, thumbnails, OCR outputs, filenames/metadata, support tickets, and subprocessor storage.

### Runbook

1. Resolve account, bucket/object, version refs, region, and vendor owner.
2. Block public access/misconfigured ACLs/policies and revoke capability links as appropriate.
3. Invalidate CDN caches or revoke edge access to the extent technically feasible.
4. Preserve authorized forensic evidence before destructive cleanup.
5. Check read/export events, log completeness, and exposure window.
6. Identify data classes, subjects, and tenants using metadata and authorized samples.
7. Inspect all versions, metadata, replication, backups, and OCR/search/RAG targets.
8. Assess notification obligations and mitigations based on actual impact, not file counts alone.
9. Create a per-target manifest with verification owners.
10. Test that public and cross-tenant access is denied after the fix using synthetic assets.

**A delete marker on the current object does not prove old versions or CDN/recipient copies have disappeared.** Immutable backups may be `CONTROLLED_PENDING_EXPIRY` with a restore gate.

## 22. Scenario D: observability processor records raw PII/secrets

An APM vendor accidentally captures `Authorization` headers, SQL bind values, and request bodies instead of metrics and route templates.

### Remediation

1. Disable full payload capture **immediately at the source agent/SDK** and verify the effective configuration.
2. Identify the vendor point of contact, workspace/region, impacted services, and earliest capture time.
3. Audit access to historical spans, dashboards, export links, and vendor support.
4. Revoke/rotate exposed tokens and signed URLs; monitor for misuse.
5. Restrict historical raw traces and execute deletion/contract review.
6. Check subprocessor logging/storage, backups, and actual retention.
7. Switch telemetry to route templates, reasonCode, latency, counters, and opaque refs.
8. Use a synthetic token/PII canary to test whether collectors and sinks still record sensitive values.
9. Track vendor ACKs, remaining copies, review deadlines, and owners.
10. Never equate "debug disabled" with "old raw traces deleted."

**Redaction at the collector is only a secondary layer; raw data may already have been emitted upstream.**

## 23. Scenario E: AI/OCR provider uses data outside approved purpose

An OCR processor approved for document classification later enables human quality review or routes requests to a new unapproved model/subprocessor.

### Details to clarify

- Exact product, endpoint, account, region, tier, and model version.
- Input prompts/files/metadata, and output OCR text/embeddings/summaries.
- Whether use is for inference, evaluation, fine-tuning/training, or abuse monitoring.
- Actual contract and account settings at the time data was received.
- Human review practices and subprocessor locations/access.
- Logs, files, derived model artifacts, vector stores, and retention.
- Return/delete/restriction capabilities and limits of model unlearning.
- Provider-initiated fallback routing during timeouts.
- Whether data was transferred before the team learned of the change.
- Purpose, contract, and notification review.

### Actions

Stop out-of-scope routes/features, constrain raw inputs, and review vendor product settings/terms and child recipients. Reconcile **active files, prompts, logs, annotations, checkpoints, and backups**; do not claim data was "unlearned" solely based on an API deletion receipt. Run regressions using synthetic prompts/documents instead of real data.

## 24. Scenario F: incident occurs at a subprocessor

The primary processor states its infrastructure is safe, but a subprocessor storing temporary images reports unauthorized access.

### Investigation

1. Map the subprocessor graph by **processing relationship**, not just legal entity.
2. Verify which data categories the parent actually transfers to the child and when.
3. Determine whether the child uses lower-tier subprocessors or remote support access.
4. Require coordinated facts from parent/child and enforce contractual notification chains.
5. Restrict affected paths, accounts, or regions to halt further data flow.
6. Check temporary storage, logs, backups, analysis artifacts, and downstream outputs.
7. Assess your own organization's role and obligations toward affected subjects.
8. Request scoped concrete evidence/attestations, marking inaccessible targets `UNKNOWN`.
9. Update inventory, data flows, and change review controls.
10. Never use "parent servers unaffected" to close an incident involving data at a child processor.

## 25. Scenario G: vendor outage, ransomware, and integrity incident

**Outage:** inspect backlogs, retry/dedup logic, RTO/RPO, pending correction/deletion requests, and data subject rights. If fallback is needed, select only a pre-approved recipient/processing scope or degrade features; **never unilaterally send raw profiles to a different vendor**.

**Ransomware:** verify whether the vendor suffered loss of availability/integrity or potential exfiltration. Missing logs must remain `UNKNOWN`, never concluded as "no leak." Protect backups/DR and the current deletion ledger; never restore straight into serving environments.

**Integrity:** if OCR/statuses were corrupted, quarantine outputs, identify affected source revisions, reconcile against authoritative sources, and inspect which downstream decisions/notifications relied on erroneous results. Audit corrections rather than overwriting history.

### Recovery checklist

- Govern access and credentials at both parent and child processors.
- Trust authoritative source revisions and record identities.
- Quarantine disputed outputs.
- Detect duplicate or out-of-order CDC/retries.
- Enforce current classification and retention.
- Validate recipients and regions before fallback.
- Test business continuity using synthetic traffic.
- Document residual integrity uncertainty.
- Verify no old bug or policy is resurrected upon restore.

## 26. Assessing impact risk to affected individuals

Consider:

- Direct/quasi-identifiers, documents, health/financial data, minors, or contextually vulnerable groups.
- Re-identification likelihood and data linkage potential.
- Number of subjects, without treating volume as the sole criterion.
- Recipient/attacker capability: whether data was accessed, downloaded, altered, or merely exposed.
- Whether encryption, keys, or mappings were actually compromised.
- Likelihood of phishing, identity fraud, financial harm, reputational harm, or discrimination.
- Exposure duration, whether access continues or has been blocked.
- Whether tokens can be revoked versus data already copied externally.
- Availability/integrity impact and resulting erroneous decisions.
- Completeness of source and vendor logs.
- Subprocessor, backup, and AI copies plus secondary use.
- Current restoration, notification, and correction mitigations.

Separate **technical severity (for action prioritization)** from **privacy/legal risk assessment (for determining obligations)**. A `SEV-2` label is not itself a legal threshold. Assessments may evolve as the vendor provides updated evidence.

## 27. Notification decisions when facts are incomplete

An internal tracking table:

| Attribute | Synthetic value | How to read it |
| --- | --- | --- |
| Incident | TPI-DEMO-2026-104 | Stable reference |
| Role | Processor-to-controller | Legal verifies by activity |
| Initial notice | 2026-11-30 10:15 +07 | Not automatically the legal trigger time |
| Awareness trigger | REVIEW_PENDING | Determined under the applicable rule |
| Data categories | Identity image, OCR | Sensitivity level |
| Affected subjects | UNKNOWN_SUBSET | Do not fabricate a count |
| Subprocessors | 1 known, 1 unknown | Requires investigation |
| Cause | Suspected token misuse | Root cause not yet confirmed |
| Containment | Token revoked | Verify per target |
| Notice decision | LEGAL_REVIEW_REQUIRED | Does not equal auto-notify |
| Draft notice | IN_REVIEW | Not yet sent |
| Next update | COMMANDER_ASSIGNED | Has a separate operational deadline |
| Evidence | Logs partial | Do not overclaim |

### Phased reporting

Where regulations or contracts require, an initial notice may be needed before a final forensic report is available. Content should cover known facts, affected data with confidence levels, containment, contact points, and update cadence. **Do not send raw customer lists or claim "none affected" when unknown.**

## 28. Coordinating information across parties

Primary communication flows: vendor <-> incident commander, subprocessor -> processor -> controller, security <-> privacy/legal, data owner <-> operations, and organization <-> regulator/affected persons/partners when applicable.

### Governance

1. One incident ID, a versioned fact table, and a timeline.
2. Tag facts: **CONFIRMED, SUSPECTED, DISPROVEN, UNKNOWN**.
3. Define sender/recipient roles, review authorities, and secure channels.
4. Updates must match the recipient, minimize fields, and distinguish confirmed vs. suspected facts.
5. Track prepared, approved, sent, and received/corrected notices with timestamps.
6. Do not rely on a public status page as the sole channel to affected customers.
7. Do not let AI meeting notes automatically replicate raw incident logs into out-of-scope SaaS tools.
8. When subprocessor scope changes, update affected recipients per obligations.
9. Establish escalation when a vendor misses response deadlines.
10. Record communication copies in the evidence inventory under retention controls.

## 29. Incident clauses to map from contracts

The processor/third-party inventory should map the exact **DPA/contract version and scope** to:

- Definitions of reportable incidents/breaches.
- Awareness/clock triggers and deadline calculation rules.
- Official contacts and 24x7 channels.
- Information requirements and update cadence.
- Forensic support, audit, and assessment cooperation.
- Evidence preservation, confidentiality, and access terms.
- Subprocessor flow-down incident obligations.
- Support for data subject requests and notifications.
- Return, restriction, or deletion obligations plus backup exceptions.
- Business continuity, RTO/RPO, and recovery terms.
- Incident access/credential revocation procedures.
- International transfer and location constraints.
- Termination/exit and post-contract data obligations.
- Contract dispute/liability matters handled by legal review.

**A contract signed with a parent vendor does not prove every child product, tier, or region is covered.** Legal terms and runtime configuration must be reconciled.

## 30. Processor acknowledgment is not remediation verification

| State | Concludable meaning |
| --- | --- |
| `NOTICE_RECEIVED` | Recipient received the notice |
| `INCIDENT_ACKNOWLEDGED` | Vendor acknowledged coordination request |
| `CONTAINMENT_CLAIMED` | Vendor claims blocking occurred |
| `CONTAINMENT_OBSERVED` | Observed directly on specific paths |
| `PATCH_DEPLOYED` | Technical change deployed |
| `PATCH_VERIFIED` | Regression test passed within scope |
| `DELETION_REQUEST_SENT` | Data handling request sent |
| `DELETION_ACK_RECEIVED` | Acknowledgment received |
| `ACTIVE_DATA_ATTESTED_DELETED` | Vendor attested within active scope |
| `BACKUP_PENDING_EXPIRY` | Backups remain under bounded policy |
| `SUBPROCESSOR_PENDING` | Child target not yet reconciled |
| `UNKNOWN_VISIBILITY` | Lacking capability to inspect target |
| `CLOSED_WITH_SCOPE` | Closed per criteria with residual risk |

Do not treat `HTTP 202` or `ticket resolved` as "all backups/subprocessors verified deleted."

## 31. Copy inventory during a third-party incident

```text
Production source
  -> Vendor API request/response
    -> Active processor data
    -> Temporary files and OCR/AI outputs
    -> Vendor logs / trace / support tickets
    -> Retries / DLQ / broker archive
    -> Subprocessor / human annotators
    -> CDN / index / vector features / caches
    -> Backup / replica / immutable retention
  -> Internal outbox, export, telemetry and backups
```

Each target needs `targetRef`, `processor/subprocessor`, `location`, `timeWindow/sourceRevision`, `dataCategories`, `classification`, `purpose`, `retention/hold`, `operationState`, `verificationState`, `evidenceRef`, `owner`, and `nextAction`.

If the vendor created unapproved additional storage or subprocessors, the inventory must capture the **new observed flow**, not merely copy desired state. **Lacking visibility into vendor backups** indicates a visibility limit, not an empty target.

## 32. Retention, legal hold, and deletion during an incident

An incident may simultaneously require:

- Deleting data whose purpose expired or that went to the wrong recipient.
- Retaining bounded forensic evidence under proper authority.
- Restricting data/copies pending investigation.
- Retaining immutable backups under approved retention.
- Supporting data subjects' deletion, correction, or restriction requests.
- Revoking vendor, support, or secondary-use permissions.
- Reconciling subprocessors and model/AI derived data.

### Workflow

1. Verify applicable policies, obligations, and holds.
2. Separate active business data from the incident evidence store.
3. Prohibit secondary-purpose use while data is retained.
4. Build a manifest across primary stores, logs, caches, AI systems, backups, and external recipients.
5. Halt new transfers and apply revocations plus tombstone/revision guards.
6. Execute delete/return/restrict per authorized target.
7. Verify receipts/attestations with explicit scope and method.
8. Set `CONTROLLED_PENDING_EXPIRY` for immutable copies where appropriate.
9. Do not unilaterally delete evidence required to be preserved under obligations.
10. Record `VERIFIED/PENDING/UNKNOWN`, owner, and next review date.

## 33. Post-incident restore gate

An older snapshot may still contain:

- Source revisions predating deletion.
- Previously revoked API tokens.
- Legacy IAM/ACL/cross-tenant bugs.
- Unpatched services and incorrect vendor endpoint routing.
- Outdated data classifications or out-of-purpose fields.
- Raw logs/traces and AI embeddings/feature indexes.

### Runbook

1. Restore into an isolated/quarantined environment.
2. Block public traffic, email/SMS/payments, and third-party APIs/webhooks.
3. Protect evidence and verify backup integrity and KMS grants.
4. Load **authoritative current deletion, classification, hold, and revocation ledgers**.
5. Remove/quarantine tombstoned data, and check source revisions and stale CDC.
6. Re-apply current tenant, purpose, processor approvals, and region constraints.
7. Verify revoked credentials and deny legacy unapproved endpoints.
8. Reconcile search/BI/RAG/AI outputs before serving.
9. Run synthetic canary and negative access tests.
10. Document verification scope, owner, and pending/unknown items.
11. Release only after the authorized gate approves.
12. Clean up restore copies and temporary grants according to retention policy.

**A successfully restored backup does not mean the incident or privacy state has been restored.**

## 34. Recovery fallback must not create a second incident

If an OCR, email, or AI vendor goes down, a team may want to switch to a new vendor.

Before rerouting production data:

- Has the new processor been onboarded for the specific activity, account, region, and contract?
- Is it authorized for the same data categories, purposes, and tenants?
- Do AI training, retention, and logging settings differ from the prior vendor?
- Can payloads be minimized or queued as metadata instead of sending raw data?
- Does the service identity enforce least privilege and auditing?
- Does the new provider carry subprocessor, backup, or transfer obligations?
- Is there a revocation/TTL when temporary fallback ends?
- What is the impact of retries, duplicate requests, and source revisions?
- What conditions apply to emergency approvals or exceptions?

**Degrading non-essential features or queuing safely** can be far safer than sending full profiles to an unapproved vendor. An emergency approval is never an indefinite wildcard grant.

## 35. YAML policy for third-party incidents

The following example is a **governance specification**, not a ready-to-run configuration:

```yaml
third_party_incident_policy:
  policy_id: THIRD-PARTY-INCIDENT-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: security-incident-response-owner

  intake:
    verified_vendor_security_channel: required
    inventory_relationship_ref: required_or_unknown
    unknown_vendor: ESCALATE_AND_RESTRICT
    no_raw_pii_in_general_tickets: true

  scope:
    activity_purpose_and_contract: required
    data_categories_classification: required_or_unknown
    tenants_and_subjects: required_or_unknown
    processor_and_subprocessor_graph: required_or_unknown
    event_time_window_and_confidence: required
    active_log_derived_backup_copy_targets: required_or_unknown

  containment:
    preauthorized_emergency_revoke_runbook: required
    stop_unapproved_egress: true
    no_unreviewed_vendor_fallback: true
    forensic_preservation_review: required

  notifications:
    legal_and_contract_assessment: required
    clock_source: APPLICABLE_RULE_OR_CONTRACT
    universal_deadline_hardcoded: false
    approved_sender_and_secure_channel: required
    factual_versioned_updates: required
    recipient_specific_minimization: required

  remediation:
    processor_ticket_closed_not_equivalent_to_verified: true
    credentials_and_policy_regression: required
    per_target_copy_verification: required
    subprocessor_and_backup_reconciliation: required
    restore_current_ledger_gate: required
    unresolved_owners_and_actions: required

  evidence:
    restricted_vault: required
    actor_source_time_zone_refs: required
    no_credentials_or_raw_pii_in_audit: true
    preservation_retention_review: required

  closure:
    affected_scope_review: required
    notification_obligations_review: required
    tests_and_target_outcomes: required
    residual_risk_decision: required
    processor_inventory_update: required
    post_incident_review: required

  governance:
    approval_ref: null
    reviewing_roles:
      - incident-commander
      - security-engineering
      - privacy-and-legal
      - data-owner
      - processor-relationship-owner
```

- `DRAFT_FOR_REVIEW` and `approval_ref: null` mean it is not yet approved.
- `required_or_unknown` forces explicit tracking of unknowns with an owner instead of defaulting to "none."
- `universal_deadline_hardcoded: false` prevents conflating different legal regimes.
- Enforcement requires mapping into trusted workflows, IAM/egress controls, incident management, contract registries, and evidence verification.

## 36. JSON Schema for incident update metadata

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ThirdPartyIncidentUpdateV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "incidentRef",
    "relationshipRef",
    "reportVersion",
    "reportedAt",
    "incidentState",
    "scopeConfidence",
    "sourceNoticeRef"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "incidentRef": {"type": "string", "maxLength": 100},
    "relationshipRef": {"type": "string", "maxLength": 100},
    "reportVersion": {"type": "integer", "minimum": 1},
    "reportedAt": {"type": "string", "format": "date-time"},
    "incidentState": {
      "enum": [
        "RECEIVED", "TRIAGE", "CONTAINMENT_IN_PROGRESS",
        "SCOPE_INVESTIGATION", "REMEDIATION_IN_PROGRESS",
        "VERIFYING", "RECONCILING", "CLOSED_WITH_SCOPE"
      ]
    },
    "scopeConfidence": {
      "enum": ["CONFIRMED", "PARTIAL", "PLAUSIBLE", "UNKNOWN"]
    },
    "sourceNoticeRef": {"type": "string", "maxLength": 120},
    "affectedCategoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "maxItems": 30,
      "items": {"type": "string", "maxLength": 80}
    },
    "affectedScopeRef": {"type": "string", "maxLength": 120},
    "subprocessorScope": {
      "enum": ["KNOWN", "PARTIAL", "UNKNOWN", "NOT_APPLICABLE"]
    },
    "containmentRef": {"type": "string", "maxLength": 120},
    "notificationAssessmentRef": {"type": "string", "maxLength": 120},
    "copyReconciliationRef": {"type": "string", "maxLength": 120}
  }
}
```

The schema constrains format, but **does not verify truth, legal roles, notification clocks, or approvals**. The backend must prevent client mass assignment (such as submitting `incidentState=CLOSED_WITH_SCOPE`), validate actor/relationship authorization, timestamps, version ordering, and evidence provenance. `format` validation behavior depends on the validator; test it explicitly. Never place raw payloads into a generic `description` field.

## 37. SQL: relational model for incidents and target evidence

An incident record should separate **timeline events, affected flows, target verifications, and notification decisions** rather than using one giant JSON blob that could accumulate PII and lose history.

```sql
-- PostgreSQL - illustrative schema, not a production migration.
CREATE TABLE third_party_incidents (
    incident_ref           TEXT PRIMARY KEY,
    relationship_ref       TEXT NOT NULL,
    initial_category       TEXT NOT NULL,
    current_state          TEXT NOT NULL,
    source_notice_ref      TEXT NOT NULL,
    source_confidence      TEXT NOT NULL,
    classification_ref     TEXT NOT NULL,
    incident_owner_ref     TEXT NOT NULL,
    received_at            TIMESTAMPTZ NOT NULL,
    policy_ref             TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE third_party_incident_timeline (
    incident_ref      TEXT NOT NULL
        REFERENCES third_party_incidents(incident_ref),
    event_seq         BIGINT NOT NULL,
    event_type        TEXT NOT NULL,
    event_at          TIMESTAMPTZ NOT NULL,
    observed_at       TIMESTAMPTZ NOT NULL,
    source_ref        TEXT NOT NULL,
    confidence       TEXT NOT NULL,
    actor_ref         TEXT NOT NULL,
    evidence_ref      TEXT,
    PRIMARY KEY (incident_ref, event_seq)
);

CREATE TABLE third_party_incident_targets (
    incident_ref       TEXT NOT NULL
        REFERENCES third_party_incidents(incident_ref),
    target_ref          TEXT NOT NULL,
    processor_ref       TEXT NOT NULL,
    data_category_ref   TEXT NOT NULL,
    copy_type           TEXT NOT NULL,
    operation_state     TEXT NOT NULL,
    verification_state  TEXT NOT NULL,
    evidence_ref        TEXT,
    next_action_ref     TEXT,
    owner_ref           TEXT NOT NULL,
    last_checked_at     TIMESTAMPTZ,
    PRIMARY KEY (incident_ref, target_ref)
);

CREATE TABLE third_party_notification_decisions (
    incident_ref       TEXT NOT NULL
        REFERENCES third_party_incidents(incident_ref),
    decision_ref       TEXT NOT NULL,
    applicable_rule_ref TEXT NOT NULL,
    awareness_assessment_ref TEXT NOT NULL,
    recipient_role_ref TEXT NOT NULL,
    decision_state     TEXT NOT NULL,
    decision_owner_ref TEXT NOT NULL,
    approved_at        TIMESTAMPTZ,
    sent_at            TIMESTAMPTZ,
    delivery_evidence_ref TEXT,
    PRIMARY KEY (incident_ref, decision_ref)
);
```

### Implementation notes

- Do not use the timeline table to store raw screenshots, payloads, or secrets.
- `event_at` is when the event occurred and `observed_at` is when the system recorded it; do not mix the two timestamps.
- Add foreign keys to the **processor inventory** and scope, while ensuring production schemas apply appropriate versioning and tenant segmentation.
- An incident's scope can change multiple times; proper auditing requires history or append-only change records.
- One target may span multiple versions/subprocessors; the primary key may need `versionRef`.
- `notification_decisions` requires legal authority review and validated awareness semantics—do not auto-compute deadlines from SQL alone.
- Prevent direct requester UPDATEs on `current_state` or `decision_state`; enforce authorized workflows.
- Apply access controls and retention to incident tables because incident metadata itself remains sensitive.
- Real systems need appropriate indexes/performance tuning, schema migrations, encryption, and transaction isolation.
- Do not use this model to infer legal relationships; it records **sourced assessments**.

### Query to find incomplete targets

```sql
SELECT
    incident_ref,
    target_ref,
    processor_ref,
    copy_type,
    verification_state,
    owner_ref
FROM third_party_incident_targets
WHERE incident_ref = 'TPI-DEMO-2026-104'
  AND verification_state NOT IN (
      'VERIFIED_WITH_SCOPE',
      'NOT_APPLICABLE_WITH_EVIDENCE'
  );
```

This query only lists **candidate unresolved targets** according to the recorded state field; it does not prove all targets have been inventoried. In particular, an empty result set does not mean no vendor copies exist.

## 38. Python: policy triage without making legal conclusions

The code below illustrates separating **technical priority** from the **need for human legal assessment** using synthetic data.

```python
from dataclasses import dataclass
from enum import Enum

class Priority(str, Enum):
    URGENT = "URGENT"
    HIGH = "HIGH"
    STANDARD_REVIEW = "STANDARD_REVIEW"

@dataclass(frozen=True)
class IncidentSignal:
    vendor_verified: bool
    source_classification: str
    confirmed_unauthorized_access: bool
    suspected_credential_compromise: bool
    cross_tenant_disclosure: bool
    continuing_exposure: bool
    subprocessor_scope_known: bool
    relationship_known: bool

@dataclass(frozen=True)
class TriageResult:
    priority: Priority
    restrict_new_transfer: bool
    require_privacy_legal_review: bool
    reason_codes: tuple[str, ...]

def triage(signal: IncidentSignal) -> TriageResult:
    reasons: list[str] = []

    if not signal.vendor_verified:
        reasons.append("NOTICE_AUTHENTICITY_REVIEW")
    if not signal.relationship_known:
        reasons.append("UNKNOWN_PROCESSOR_RELATIONSHIP")
    if not signal.subprocessor_scope_known:
        reasons.append("SUBPROCESSOR_SCOPE_UNKNOWN")

    if signal.continuing_exposure:
        reasons.append("CONTINUING_EXPOSURE")
    if signal.suspected_credential_compromise:
        reasons.append("CREDENTIAL_COMPROMISE_SUSPECTED")
    if signal.cross_tenant_disclosure:
        reasons.append("CROSS_TENANT_DISCLOSURE")
    if signal.confirmed_unauthorized_access:
        reasons.append("UNAUTHORIZED_ACCESS_CONFIRMED")

    sensitive = signal.source_classification in {
        "RESTRICTED", "CONFIDENTIAL", "UNKNOWN"
    }
    high_risk_signal = (
        signal.continuing_exposure
        or signal.cross_tenant_disclosure
        or signal.suspected_credential_compromise
        or signal.confirmed_unauthorized_access
    )

    if signal.continuing_exposure or (
        sensitive and high_risk_signal
    ):
        priority = Priority.URGENT
    elif high_risk_signal or sensitive:
        priority = Priority.HIGH
    else:
        priority = Priority.STANDARD_REVIEW

    restrict = (
        signal.continuing_exposure
        or not signal.relationship_known
        or not signal.vendor_verified
    )

    return TriageResult(
        priority=priority,
        restrict_new_transfer=restrict,
        require_privacy_legal_review=True,
        reason_codes=tuple(reasons) or ("REVIEW_FACTS",),
    )

example = IncidentSignal(
    vendor_verified=True,
    source_classification="RESTRICTED",
    confirmed_unauthorized_access=False,
    suspected_credential_compromise=True,
    cross_tenant_disclosure=False,
    continuing_exposure=True,
    subprocessor_scope_known=False,
    relationship_known=True,
)

result = triage(example)
assert result.priority is Priority.URGENT
assert result.restrict_new_transfer is True
assert result.require_privacy_legal_review is True
assert "SUBPROCESSOR_SCOPE_UNKNOWN" in result.reason_codes
```

### Scope and limitations

- This is a **policy demonstration**, not an approved incident classification engine.
- `vendor_verified` must be a fact verified via a trusted channel, not client-supplied input.
- `Priority` indicates **technical urgency**, not whether regulatory or customer notice obligations are triggered.
- `restrict_new_transfer` must map to safe containment runbooks and business-continuity exceptions; it is not an automatic raw IAM mutation.
- Fields marked `UNKNOWN` are not evidence of no impact.
- It does not fully evaluate geography, incident impact, special data categories, or data subject harm.
- Production systems require policy versioning, risk ownership, signed approvals, auditing, metrics, and tests.
- Never run this code against real individuals' data or live vendor credentials.
- Automation can prompt **legal review**; it cannot replace legal/privacy judgment.

## 39. Java/Spring Boot: notice handling and containment boundary

An application can receive a signed or vendor-authenticated webhook security notice, yet **must not automatically trust notification content as final authority**. Example:

```java
package example.thirdparty;

import java.time.OffsetDateTime;

public record VendorIncidentNotice(
    String externalNoticeRef,
    String relationshipRef,
    String categoryCode,
    OffsetDateTime observedAt
) {}

public record AuthenticatedVendorContext(
    String vendorIdentityRef,
    String channelRef
) {}

public record IncidentIntakeResult(
    String incidentRef,
    String reviewState
) {}
```

Service boundary:

```java
package example.thirdparty;

public final class ThirdPartyIncidentIntakeService {
    private final VendorRelationshipRegistry registry;
    private final IncidentCaseStore cases;
    private final ContainmentDecisionService containment;
    private final IncidentAudit audit;

    public ThirdPartyIncidentIntakeService(
        VendorRelationshipRegistry registry,
        IncidentCaseStore cases,
        ContainmentDecisionService containment,
        IncidentAudit audit
    ) {
        this.registry = registry;
        this.cases = cases;
        this.containment = containment;
        this.audit = audit;
    }

    public IncidentIntakeResult intake(
        AuthenticatedVendorContext caller,
        VendorIncidentNotice notice
    ) {
        var relation = registry.requireRelationship(
            notice.relationshipRef()
        );

        if (!relation.isVendorIdentityAuthorized(
                caller.vendorIdentityRef())) {
            audit.rejectNotice(
                caller.vendorIdentityRef(),
                "RELATIONSHIP_MISMATCH"
            );
            throw new SecurityException("NOTICE_NOT_ACCEPTED");
        }

        var incident = cases.createOrUpdateVersioned(
            notice.externalNoticeRef(),
            relation.relationshipRef(),
            notice.categoryCode(),
            notice.observedAt(),
            caller.channelRef()
        );

        containment.requestHumanReviewedEmergencyDecision(
            incident.incidentRef(),
            relation.relationshipRef()
        );

        audit.noticeAccepted(
            incident.incidentRef(),
            relation.relationshipRef()
        );

        return new IncidentIntakeResult(
            incident.incidentRef(),
            "TRIAGE_REQUIRED"
        );
    }
}
```

Interfaces and classes outside the records are **non-standalone illustrative stubs**. In production you must:

1. Verify vendor notice signatures/authentication, preventing replay/nonce reuse and impersonation.
2. Enforce rate limits plus size, schema, and unknown-field validation.
3. Validate trusted relationships/accounts and contract scope.
4. Handle versioned duplicates/upserts without overwriting newer facts with older events.
5. Never log raw vendor messages, headers, or tokens.
6. Separate intake from **authorized containment actions** and emergency permissions.
7. Run decision reviews in parallel with notification clocks rather than waiting for the initial transaction to complete before starting review.
8. Protect incident IDs, tenant scopes, and evidence.
9. Ensure retries, queues, and DLQs do not persist full sensitive notices.
10. Trigger inventory re-review whenever a vendor changes subprocessors or endpoints.

## 40. YAML manifest for target-specific remediation

A copy remediation plan:

```yaml
incident_remediation_manifest:
  schema_version: 1
  incident_ref: TPI-DEMO-2026-104
  processor_relationship_ref: REL-OCR-DEMO-104
  source_asset_ref: DOC-DEMO-104
  source_revision: 19
  tenant_scope_ref: TENANT-SCOPE-DEMO-A
  classification_ref: RESTRICTED_IDENTITY
  processing_purpose_ref: CASE_VERIFICATION
  containment_decision_ref: CONTAIN-DEMO-104

  targets:
    - target_ref: compromised_vendor_api_credential
      operation_state: REVOKED
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: IAM-REVOKE-DEMO-104
    - target_ref: vendor_active_document_store
      operation_state: RESTRICTED
      verification_state: VENDOR_REVIEW_PENDING
    - target_ref: vendor_ocr_results
      operation_state: QUARANTINED
      verification_state: PENDING
    - target_ref: subprocessor_temp_storage
      operation_state: INVESTIGATING
      verification_state: UNKNOWN
    - target_ref: vendor_telemetry_logs
      operation_state: RETENTION_REVIEW
      verification_state: PENDING
    - target_ref: vendor_backup_copy
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REQUIRED
    - target_ref: our_search_rag_index
      operation_state: REINDEXED_WITH_CURRENT_POLICY
      verification_state: VERIFIED_WITH_SCOPE
      evidence_ref: SEARCH-VERIFY-DEMO-104

  notification:
    legal_and_contractual_decision_ref: REVIEW-IN_PROGRESS
    externally_sent_ref: null

  overall:
    state: RECONCILING
    all_copies_deleted: false
    owner_role: INCIDENT_COPY_RECONCILIATION_OWNER
    closure_approval_ref: null
```

### Reading the manifest accurately

- Verified credential revocation **does not** mean previously exfiltrated data was recovered.
- `VENDOR_REVIEW_PENDING` must not be forced to `VERIFIED` based on an email promise.
- `CONTROLLED_PENDING_EXPIRY` means backups still exist, subject to restrictions and a restore gate.
- `search_rag_index` must prove current source revisions and permissions were enforced, not merely that an indexing job was accepted.
- `all_copies_deleted: false` is the only accurate conclusion while any target remains pending or unknown.
- `notification...review` does not mean no obligation exists; it must carry an owner and legal assessment.
- The incident manifest itself contains data linkage, so access, retention, and raw secret handling must be restricted.

## 41. Minimal incident auditing

An audit record:

```json
{
  "eventType": "third_party_incident_action",
  "eventRef": "AUDIT-TPI-DEMO-104",
  "incidentRef": "TPI-DEMO-2026-104",
  "relationshipRef": "REL-OCR-DEMO-104",
  "actorRef": "IR-ACTOR-DEMO-04",
  "action": "REVOKE_VENDOR_TOKEN",
  "decisionRef": "IR-AUTH-DEMO-104",
  "policyRef": "THIRD-PARTY-INCIDENT-V1",
  "executionState": "EXECUTED",
  "verificationState": "VERIFIED_WITH_SCOPE",
  "evidenceRef": "IAM-REVOKE-DEMO-104",
  "observedAt": "2026-11-30T10:40:00+07:00"
}
```

### Distinguishing four types of evidence

- **Decision evidence:** who was authorized to decide and why.
- **Execution evidence:** where the command/action actually ran.
- **Target verification:** which paths were tested, using what method, when, and under what rights.
- **Communication evidence:** which notices were sent/received, or the basis for a decision not to send under specific rules.

A successful API response only confirms **execution**, not target verification. Never place plaintext tokens, SQL bind values, identity photos, or raw vendor forensic logs into general audit logs.

## 42. Monitoring: measuring incident readiness before an incident occurs

| Metric | Control objective |
| --- | --- |
| `processor_incident_contact_coverage` | Are valid security contacts recorded and tested? |
| `relationships_with_current_dpa` | Does contract scope match product and region? |
| `subprocessor_chain_visibility` | How much visibility exists into child processing? |
| `incident_notice_ingest_latency` | How long between vendor transmission and team receipt? |
| `triage_ack_latency` | How fast are incidents picked up by an owner? |
| `containment_time_by_action` | How long do token revocation and egress blocks take? |
| `unreviewed_notice_clocks` | Are there notification obligations awaiting assessment? |
| `vendor_update_overdue_count` | Has the vendor missed agreed update cadence? |
| `unknown_affected_tenant_scope` | Is tenant impact still unconfirmed? |
| `subprocessor_incident_pending` | Are child targets still awaiting information? |
| `copies_without_owner` | Are there copy targets without an assigned handler? |
| `evidence_retention_gaps` | Is evidence missing or retained beyond purpose? |
| `unapproved_continuing_egress` | Is data still flowing after suspension? |
| `raw_pii_in_incident_communications` | Do tickets/chats/emails contain raw PII? |
| `credential_revocation_validation_failures` | Do tokens still work after revocation? |
| `retry_or_cdc_reintroduction_findings` | Are replays reintroducing deleted data? |
| `backup_restore_gate_failures` | Are policy/deletion mismatches appearing post-restore? |
| `notification_decisions_without_owner` | Are legal decisions lacking an accountable owner? |
| `reopen_rate_after_vendor_closed` | Are incidents closing before scope is clear? |
| `synthetic_canary_leak_findings` | Did a canary appear in an unauthorized sink during testing? |
| `post_incident_actions_overdue` | Are root-cause controls still unfixed? |

**Fast resolution time does not prove a thorough investigation.** Track coverage, quality, and unresolved risks in parallel. Never place raw customer IDs into metric labels.

## 43. Test matrix for third-party incidents

| Scenario | Expected outcome |
| --- | --- |
| Notice from lookalike vendor domain | Not automatically trusted; authenticate via official channel |
| Valid vendor notice missing relationship ref | REVIEW_REQUIRED; do not auto-assign data scope |
| Vendor only says "possible breach" | Suspected/unknown; do not force confirmed or false |
| Processor reports 1 affected tenant, telemetry shows 2 | Scope conflict; continue investigation |
| Compromised token has read-all permissions | Urgent containment and privilege review |
| Token rotated but revoked token still works | Containment verification fails |
| Credential leaked inside general incident ticket | Security finding; revoke and restrict |
| Public URL closed, CDN cache still serving | Pending target; not all remediated |
| Object has delete marker, noncurrent versions remain | Version-aware review required |
| Vendor keeps logs only 2 days so no access evidence exists | UNKNOWN; never "no exfiltration" |
| RLS tenant isolation works but webhook picks wrong recipient | Egress/purpose test fails |
| Broker retries continue sending to wrong tenant | Pause and reconcile queue |
| AI provider falls back to unapproved model vendor | Block and run change review |
| Processor enables training feature outside purpose | Halt route; inspect copies and artifacts |
| New subprocessor lacks approval | Change review for affected flows |
| Parent claims unaffected while child reports leak | Parent/child copy graph investigation |
| Vendor status page reports "operational" | Do not auto-close confidentiality incident |
| Legal deadline calculated from ticket close | Test fails; review applicable awareness |
| 72h limit hardcoded for all jurisdictions | Test fails; use legal/contract registry |
| Forensic report pending while legal review has not started | Escalate immediately |
| Support agent pastes full identity image into chat | Data minimization breach/finding |
| Vendor emails affected-user CSV unencrypted | Secure evidence transport review |
| Emergency backup restore opens out-of-scope webhooks | Restore gate fails |
| Backup contains revoked API token | Token/access check required before serving |
| CDC replay resurrects deleted subject | Tombstone/version check fails |
| Incident status set to CLOSED by untrusted webhook | Authz/mass-assignment test fails |
| Duplicate notice spawns 10 separate incidents | Deduplicated/idempotent intake required |
| Older vendor update overwrites newer facts | Version-order control required |
| No incident owner assigned | Escalation triggered, no silent closure |
| Processor ACK_RECEIVED treated as physical erasure | Verification semantics fail |
| Immutable vendor backup has not expired | Pending expiry with restrictions |
| Vendor patch deployed without regression tests | Remains not verified |
| Unknown subprocessor location | UNKNOWN; location review required |
| Offboarded token still connects to vendor API | Access revocation test fails |
| New recipient added during emergency fallback | Approval and purpose review required |
| Incident notice publishes full customer list | No-raw communications test fails |
| Synthetic canary appears outside approved sandbox | Containment/incident finding |
| No synthetic canary observed in one sink | PASS only within observed scope |
| Security severity substituted for legal risk threshold | Separation-of-assessment test fails |
| Outdated Contract/DPA does not cover current service tier | Contract scope review required |
| Processor inventory deletes relationship upon offboarding | Audit/lineage continuity test fails |
| Closure attempted while backup/subprocessor targets unknown | Cannot claim fully verified |
| Internal status "resolved" while vendor case pending | Reconciliation remains open |
| Vendor notice forwarded with auth header attached | Incident communication data minimization fails |

### Designing proper tests

- **Positive:** authenticated notice is ingested; authorized containment action succeeds; synthetic integration continues running with approved fields after scope fix.
- **Negative:** wrong tenant, extra fields, unauthorized closure, stale updates, unapproved vendors, incomplete evidence.
- **Failure paths:** vendor timeouts, missing logs, incomplete subprocessor scope, expired contracts, backup locks.
- **Concurrent/replay:** duplicate incident messages and out-of-order corrections.
- **Evidence:** record action, version, sink, and scope—never raw PII.

Never test production by deliberately sending real individuals' data to an unapproved vendor just to prove a policy denies it. Use **synthetic resources and test principals**.

## 44. Synthetic canary for egress and incident detection

Fixture:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "caseRef": "CASE-TEST-TPI-104",
  "relationshipRef": "REL-TEST-OCR-104",
  "classificationRef": "RESTRICTED_TEST",
  "syntheticContact": "thirdparty-canary@example.test",
  "syntheticNote": "SYNTHETIC_THIRD_PARTY_INCIDENT_CANARY_8Q5",
  "fakeCredential": "FAKE_TPI_SECRET_8Q5",
  "sourceRevision": 11
}
```

### Assertions

```text
GIVEN a test third-party incident notice from approved channel
WHEN intake receives same notice twice
THEN one logical incident is tracked with versioned updates
 AND no raw body/secret is logged

GIVEN vendor token has been revoked
WHEN synthetic workload attempts previously permitted access
THEN access is denied
 AND audit records verification outcome

GIVEN vendor is suspended due to unapproved subprocessor
WHEN application attempts to forward synthetic sensitive document
THEN egress denies unapproved endpoint/recipient
 AND owner receives a review task

GIVEN tenant A synthetic case exists
WHEN partner B requests its status/attachment
THEN tenant/recipient authorization denies
 AND no raw synthetic content reaches partner B

GIVEN source deletion at revision 12 supersedes revision 11
WHEN old event/backup is replayed
THEN source cannot be reintroduced to served processor/index
 AND restore remains gated

GIVEN processor acknowledgment says REQUEST_RECEIVED
WHEN case report is generated
THEN outstanding backup and subprocessor targets stay PENDING
 AND overall verification is not marked complete

GIVEN a synthetic canary is submitted only to approved test flow
WHEN observability, vendor inbox, DLQ, backup and export paths are inspected
THEN prohibited sinks have no matching raw canary within checked scope
 AND unseen targets are explicitly UNKNOWN
```

### Canary limitations

- Never use raw PII or live secrets as canaries.
- Never send canaries to production accounts outside approved test routes.
- Encoded, hashed, or truncated copies can evade exact-string searches.
- "No match" in APM does not prove vendor backups contain no copy.
- Tests alone do not prove compliance with all laws and contracts.
- Record test run IDs, policy/contract versions, endpoints, actors, timestamps, and coverage.

## 45. Tabletop exercises and timeline analysis

Periodic exercises validate procedures before real incidents happen. Example scenario:

```text
09:00  Vendor sends verified notice: possible token leak
09:08  Security receives/records notice
09:12  Relationship resolves to OCR processing
09:20  Containment revokes token
09:30  Data owner identifies RESTRICTED identity category
09:40  Privacy/legal opens notification assessment
10:15  Vendor reports possible subprocessor storage impact
10:40  Source revision/copy inventory finds backup pending
11:00  Draft internal impact statement with unknowns
11:30  Synthetic regression confirms revoked access
12:00  Follow-up to vendor pending forensic details
```

Timestamps are **hypothetical** and do not model legal deadlines. During the exercise, evaluate:

- Does the security contact work after hours?
- Are the contract and processor/subprocessor graph readily known?
- How quickly can the team resolve actor, token, account, and region?
- Is there emergency revocation authority without needing broad admin access?
- Is someone accountable for the **awareness clock** and notifications?
- Did the team use chat or email to share PII?
- Do participants know which backup, AI, and log copies require reconciliation?
- What is the fallback/escalation path if the vendor responds slowly?
- Which tests suffice to prove containment?
- Does the report state uncertainties explicitly, or try to declare "resolved"?

A **Tabletop PASS** only reflects tested readiness; it does not prove a real incident or external vendor will behave identically.

## 46. Post-incident review (PIR) and preventive improvements

A PIR should analyze:

1. Detection gap: why was detection delayed?
2. Inventory gap: which vendor, subprocessor, or data flow was missing?
3. Purpose gap: were more fields transferred than necessary?
4. Identity gap: did service accounts hold overly broad privileges?
5. Notification gap: were channels, clocks, or ownership delayed?
6. Containment gap: which token, revocation, or egress controls failed?
7. Evidence gap: why could logs, copies, or subprocessors not be verified?
8. Recovery gap: did restore, CDC, or caches reintroduce old data?
9. Communication gap: was raw PII pasted into tickets or chat?
10. Contract gap: were obligations or contacts unclear?
11. Operational gap: did BCP/fallback trigger an unapproved vendor?
12. Test gap: were synthetic canaries or negative tests missing?
13. Retention gap: did data copies persist past their purpose?
14. Human process gap: were escalation or separation-of-duties boundaries unclear?
15. Tracking gap: were pending items closed erroneously or left without owners?

### Post-PIR actions

Each action requires an `actionRef`, owner, priority, scope, deadline, effectiveness test, and state. Do not merely prescribe "retraining" when the root cause was a **wildcard IAM policy, missing schema allowlist, or lack of contract monitoring**. Once root causes are known, update the processor inventory and repeatable guardrails.

## 47. Closure checklist with scope and residual risk

An incident should only be closed against **explicit criteria**:

- [ ] Incident notice authenticated and reference recorded.
- [ ] Role, relationship, vendor product, and account identified.
- [ ] Data categories, classification, purpose, and time window assessed.
- [ ] Confirmed/potential affected tenants and subjects documented with confidence levels.
- [ ] Parent/subprocessor paths evaluated and unknowns assigned owners.
- [ ] Access/egress containment executed and critical paths tested.
- [ ] Forensic evidence retained within scope without spreading raw PII.
- [ ] Legal and contractual notifications reviewed and sent where required.
- [ ] Root cause remediation and patch/config/projection changes verified.
- [ ] Active stores, logs, derived outputs, backups, and processors added to the copy manifest.
- [ ] Deletion, return, restriction, and correction requests properly reconciled.
- [ ] Restore, replay, and tombstone regressions addressed.
- [ ] Vendor ACKs distinguished from direct target verification.
- [ ] Residual risks and limitations assigned owners, next actions, or formal acceptance.
- [ ] Post-incident review and preventive changes tracked.
- [ ] Closure decision authorized and archived with version and evidence.

**A case can be closed within an approved scope while ongoing work remains explicitly governed**, provided you never claim `ALL_COPIES_VERIFIED` while backups or subprocessors remain unknown. Organizational closure states must distinguish **incident containment**, **privacy obligation completion**, and **long-term copy reconciliation**.

## 48. Metrics to prevent "closing tickets too early"

Warning indicators to monitor:

- Vendor case `RESOLVED` while internal `CONTAINMENT_VERIFICATION=PENDING`.
- Notification assessment has no assigned owner.
- Processor report omits time windows or affected data categories.
- Subprocessor chain lacks effective dates.
- Revoked credentials/access have not yet been tested.
- Legacy retries/DLQs are still sending to the wrong endpoint.
- Privacy/legal received the incident too late.
- Retention/backup targets lack verification methods or owners.
- Logs originate solely from the vendor with no customer-side egress telemetry.
- Processor claims "no exfiltration" without sufficient audit log retention.
- Impacted subject count changed without a versioned update notice.
- System still shows active egress to a suspended recipient.
- Engineering updated configuration without running regressions.
- Raw screenshots/PII were shared in incident channels.
- Model-training/AI derived copies remain unassessed.

A dashboard showing only the count of "closed" incidents incentivizes premature closure and missed obligations. Measure **scope coverage, action verification, unknowns, pending owners, and downstream copies**.

## 49. Common mistakes in handling third-party incidents

1. **Immediately trusting unverified emails**, clicking phishing links or submitting credentials.
2. **Looking up only the vendor name**, missing the exact product, account, or processing activity.
3. **Confusing a processor with an independent controller**, misassigning notification obligations.
4. **Equating any vendor security incident with a confirmed personal data breach** in every case.
5. **Treating missing logs as no breach**, erasing uncertainty.
6. **Using technical severity alone to decide notifications**, skipping legal review.
7. **Applying the same deadline across all laws and contracts**, getting triggers wrong.
8. **Waiting for a final forensic report before opening clock assessment**, risking missed deadlines.
9. **Failing to preserve original notice timestamps**, overwriting the timeline.
10. **Creating a brand-new case for every vendor update**, lacking deduplication/versioning.
11. **Routing incidents solely through procurement**, delaying security/legal involvement.
12. **Merely rotating a token and closing**, without checking downloaded data.
13. **Assuming token revocation succeeded without testing**, skipping verification.
14. **Stopping the application while retries/DLQs keep sending**, leaving exposure ongoing.
15. **Deleting all logs immediately**, breaking chain-of-custody when preservation is needed.
16. **Retaining raw data indefinitely for investigation**, violating retention and purpose limits.
17. **Pasting files with PII into chats/tickets**, creating extra recipients.
18. **Using public AI summarizers on incident logs**, introducing a new processor risk.
19. **Blocking only the current object**, missing versions, CDNs, and backups.
20. **Judging "12 files is small so it's safe"**, ignoring sensitivity.
21. **Inspecting only the parent vendor**, missing the subprocessor chain.
22. **Overlooking remote support locations**, creating out-of-scope data transfers.
23. **Ignoring product/tier model-training settings**, causing AI purpose drift.
24. **Treating processor ACK RECEIVED as all copies deleted**, skipping verification.
25. **Treating an operational vendor status page as incident over**, conflating availability and confidentiality.
26. **Failing over to an unapproved vendor**, triggering a second transfer incident.
27. **Restoring backups and immediately opening APIs**, resurrecting deleted data and old tokens.
28. **Ignoring source revisions**, allowing stale CDC to recreate deleted data.
29. **Controller publishing notices with full customer IDs**, leaking additional data.
30. **Failing to validate sender/recipient notification authority**, bypassing governance.
31. **Using boilerplate notices claiming "not affected" while unconfirmed**, overclaiming.
32. **Failing to keep evidence of who sent notices and when**, undermining accountability.
33. **Operating without a target copy inventory**, performing ad-hoc cleanup.
34. **Querying only the source DB while ignoring logs/AI/processor copies**, breaking lineage.
35. **Deleting from source and claiming the vendor holds no data**, which is false.
36. **Failing to track immutable backup exceptions**, producing inaccurate reporting.
37. **Forgetting legal holds during cleanup**, risking unlawful destruction of required evidence.
38. **Claiming a forensic digest proves no exfiltration**, misunderstanding hashes.
39. **Letting untrusted notice fields overwrite incident status**, creating mass-assignment risk.
40. **Not validating new subprocessor endpoints**, enabling SSRF or unapproved egress.
41. **Failing to test normal functionality after containment**, causing a secondary outage.
42. **Skipping cross-tenant test scenarios**, leaving the underlying bug intact.
43. **Failing to monitor direct-to-vendor SDK traffic**, missing bypass paths.
44. **Leaving PENDING/UNKNOWN targets without owners**, causing cases to stall.
45. **Declaring "resolved" upon patch merge**, skipping regression testing.
46. **Failing to check contract/DPA versions**, misstating obligations.
47. **Substituting a single vendor claim for all source evidence**, undermining confidence.
48. **Failing to update inventory post-incident**, allowing repeat incidents.
49. **Never running tabletops**, hunting for security contacts during a live emergency.
50. **Reporting all copies purged when vendor backups cannot be inspected**, claiming beyond evidence.
51. **Not improving initial minimization**, leaving over-sharing root causes intact.
52. **Treating a finished Markdown draft as Content QA/published**, confusing technical completion with expert review.

## 50. Hands-on exercise: incident across third-party OCR and notification systems

### Context

A document verification platform has the following processing chain:

- **A — Production case service:** caseRef, tenant, status, classification.
- **B — Restricted object storage:** identity photos/PDFs, object versions.
- **C — OCR processor:** extracts approved fields.
- **D — OCR subprocessor:** temporary storage and support location.
- **E — Notification SaaS:** email and status delivery.
- **F — CRM/support SaaS:** tickets, attachments, AI summaries.
- **G — Observability/APM vendor:** routes, errors, traces.
- **H — AI/RAG provider:** classification, embeddings, and model outputs.
- **I — Event broker/CDC:** outbox, retries, DLQ.
- **J — Analytics/BI:** status aggregates and exports.
- **K — Backup/DR:** snapshots of A, B, and I.
- **L — Partner webhook:** permitted to receive verification status only.
- **M — Processor inventory/contract registry:** approved purposes, fields, subprocessors, regions.
- **N — Security/IAM/egress gate:** credentials and policy enforcement.
- **O — Privacy/legal and data owner:** obligations, scope, affected subjects.
- **P — Incident/evidence/retention/deletion ledger:** timeline and target states.
- **Q — Dev/test:** synthetic fixtures only, no production copies.

### Timeline of events

1. 08:50, C reports unauthorized access to a service token; unclear whether data was downloaded.
2. 09:10, N discovers the token held read permissions on object storage B across multiple tenants.
3. 09:15, vendor states "no confirmed exfiltration," logs retain only 24 hours.
4. 09:18, the team revokes the token, but scheduled retries in I keep sending OCR requests.
5. 09:30, D reports a storage replica in a new unreviewed region.
6. 09:40, B finds the current ACL is private, while old versions and CDN caches have not been checked.
7. 10:00, G APM contains `Authorization` headers and OCR error payloads.
8. 10:10, H was enabled as an AI fallback in C's workflow without contract review.
9. 10:30, E received full identity numbers inside a shared status event.
10. 10:40, L webhook delivered an event to the wrong tenant.
11. 11:00, J holds historical CSV exports with quasi-identifiers.
12. 11:15, K backups retain a source revision predating a deletion request.
13. 11:20, vendor C marks `INCIDENT_RESOLVED` because the token was rotated.
14. 11:25, O has not yet assessed contractual/legal notification clocks.
15. 11:30, support pastes a real identity photo from B into a general ticket for explanation.
16. 12:00, vendor D only acknowledges the deletion request without reporting backup status.

### Tasks

1. Assess how many **distinct data/purpose/access issues** exist; do not collapse every finding into one confirmed breach.
2. Diagram the data flow and processor/subprocessor graph A–Q, highlighting trusted vs. unknown edges.
3. Build an **event–time–source–confidence** table separating detection, receipt, and legal awareness.
4. Distinguish technical containment from privacy/legal/notification assessment.
5. Look up processing relationships for C/D/E/G/H/L in M; identify unapproved flows.
6. Create a field-to-purpose matrix: what files OCR needs, what fields email needs, what APM must omit.
7. Determine affected tenants/subjects/time windows and what remains unknown.
8. Design token revocation and egress freeze without destroying forensic evidence.
9. Audit I retries/CDC/outbox and prevent stale replays.
10. Design controls for versioning, caches, CDNs, and backup restore gates.
11. List copy targets, processor/subprocessor ACKs, and verification authority.
12. Draft a notification decision table without inventing deadlines.
13. Remediate raw PII pasted into the support ticket without creating extra copies.
14. Design remediation for the H AI fallback and E fat event.
15. Write an SQL query for unresolved targets and a YAML manifest.
16. Write at least 3 positive, 12 negative, and 1 synthetic canary test.
17. Produce a status report containing `VERIFIED/PENDING/UNKNOWN` per scope.
18. Propose post-incident preventive changes to inventory and guardrails.

### Reference solution guidance

| Situation | Action | What must NOT be concluded |
| --- | --- | --- |
| C token suspected compromised | Revoke + investigate activity/exfiltration | Rotate = no data exposure |
| N token reads all tenants | Least privilege / cross-tenant audit | Only tenant A affected before checking |
| Vendor logs 24 hours | Mark older window UNKNOWN | No logs = no exfiltration |
| I retries keep sending | Pause/reconcile queued events | Current API blocked = no more copies |
| D replica in new region | Review transfer/subprocessor | Parent approval covers new region |
| B versions/CDN | Check per target & invalidate | Current ACL private = all copies safe |
| G raw headers/OCR | Disable producer logging, rotate exposed secrets, clean up | Later APM scrub = no legacy data |
| H AI fallback | Block until purpose/contract review | Emergency auto-permits training |
| E identity number | Narrow notification event + review historical copies | DPA signed = email vendor needs ID |
| L wrong-tenant webhook | Restrict route, contact unintended recipient, assess impact | One malformed event means no others |
| J CSV quasi-identifiers | Re-identification/recipient/retention review | Hashed = anonymous |
| K backup old revision | Enforce current deletion/classification restore gate | Backup recovered = safe to serve |
| O notification clock pending | Initiate legal/contract review immediately | Final vendor report can always be awaited |
| Support raw ticket | Restricted evidence, no-raw comms, containment | Internal chat has production PII rights |
| D deletion ACK | Track child and backup statuses | Request received = physical purge completed |

### Three positive tests

- Authenticated vendor notice creates a versioned incident record with no raw evidence in tickets.
- Credential revocation blocks access to a synthetic restricted object and audit logs record the outcome.
- Narrowed OCR/status paths continue operating after approved fixes with only required test fields.

### Twelve negative tests

- Spoofed vendor notice triggers no destructive action.
- Tenant B attempts to access tenant A's synthetic document.
- Vendor token still reads after claimed revocation.
- Scheduled retries send to a suspended OCR endpoint.
- AI fallback routes to an unapproved processor.
- APM captures an authorization token.
- Notification vendor receives an identity image.
- Parent claims unaffected while child holds an exposed copy.
- CDN/presigned URL still serves a forbidden object.
- Incident status marked closed by an untrusted webhook.
- Duplicate or older incident notice overwrites newer facts.
- No legal assessment owner exists despite an active review trigger.
- Deleted record reappears after old backup/CDC replay.
- Vendor ACK RECEIVED marks all copies verified.
- Incident closure succeeds despite unreviewed backup/child targets.
- Raw identity image attached to a general incident ticket.

### Illustrative canary and conclusion

Canary: `SYNTHETIC_THIRD_PARTY_INCIDENT_CANARY_8Q5`, `FAKE_TPI_SECRET_8Q5`, tenant A test-only.

```text
Incident: TPI-DEMO-2026-104
Verified within tested scope:
  - Vendor token access revoked for tested principals
  - Unapproved AI fallback blocked
  - Notification event minimized for synthetic data
  - Wrong-tenant webhook route blocked by current policy

Pending:
  - OCR subprocessor region/backup scope
  - CDN caches and old object versions
  - Historical APM/CRM/support ticket copies
  - Processor data deletion attestations
  - Legal/contract notification decisions

Unknown:
  - Earlier exfiltration because vendor logs are incomplete
  - Lower-tier processor copies not yet inventoried
  - Historical export recipients outside available telemetry

Overall: CONTAINED_IN_TESTED_SCOPE_RECONCILIATION_OPEN
No claim: NO_DATA_EXPOSURE or ALL_COPIES_DELETED
```

This is a **simulated scenario and report**, not a real incident.

## 51. Self-check questions

1. Is a vendor saying "resolved" sufficient to conclude an incident has no remaining data impact?
2. Can a security incident occur without yet confirming a personal data breach?
3. May a processor be required to notify the controller under applicable obligations?
4. Can every organization use the exact same notification trigger and hour deadline?
5. Is customer awareness always equal to vendor detection time?
6. Can an incident at a subprocessor impact a parent processor's data?
7. Can a read-only vendor token cause a data leak if compromised?
8. Does revoking a token retrieve data already downloaded beforehand?
9. Do missing access logs prove no exfiltration occurred?
10. Can incident evidence/tickets contain PII and require classification and retention?
11. Should full customer dumps be emailed to a vendor for debugging?
12. Does a vendor `ACK_RECEIVED` status prove all backups have been deleted?
13. Should legal notification review begin while the vendor is still investigating?
14. Does technical severity alone determine legal notification thresholds?
15. Can a status event sent to the wrong tenant become a privacy incident?
16. Are current deletion, classification, and revocation ledgers required when restoring a backup?
17. Can an unapproved fallback vendor be used during an emergency outage without review?
18. Can an AI/LLM provider fallback introduce a new processing activity or subprocessor?
19. Can logs, traces, and AI embeddings also be incident copy targets?
20. Should a client-supplied `status=CLOSED` update be trusted to close a workflow?
21. Does a positive test confirming token revocation replace forensic investigation?
22. Does finding no synthetic canary in one sink prove all backups are clean?
23. Does an incident copy manifest require target-specific evidence and an owner?
24. Does the GDPR 72-hour rule apply to every third-party incident worldwide?
25. Does the notification awareness clock require a legal/contract-specific assessment?
26. May forensic evidence need to be preserved even while business data must be deleted?
27. Does deleting the current object automatically delete old versions and CDN caches?
28. Should security and privacy/legal coordinate closely while keeping their respective decisions distinct?
29. Should an `UNKNOWN` record automatically flip to `VERIFIED` once a deadline passes?
30. Does writing Markdown and passing readback equal full expert Content QA?

**Answers:** Questions 1, 4, 5, 8, 9, 11, 12, 14, 17, 20–22, 24, 27, 29, and 30 are **no**. Questions 2, 3, 6, 7, 10, 13, 15, 16, 18, 19, 23, 25, 26, and 28 are **yes**.

When answering, clearly separate **incident type**, **role/purpose**, **technical verification**, **legal assessment**, **copy scope**, and **sourced timestamps**, avoiding assumptions drawn from a single email or dashboard.

## Quick terminology

| Term | Meaning in this lesson |
| --- | --- |
| **Third-party incident** | Event or suspected event in a processing chain involving an external recipient |
| **Processor/Subprocessor** | Entity processing on behalf of another and any downstream entity engaged within the activity |
| **Personal data breach** | Security incident involving personal data as defined under applicable law |
| **Awareness time** | Point at which an obligated party becomes aware of an incident under applicable rules |
| **Intake** | Receiving and authenticating initial incident reports |
| **Triage** | Determining priority, urgency, and scope requiring inspection |
| **Containment** | Stopping ongoing unauthorized access or data transfers |
| **Chain-of-custody** | Documented sequence of evidence source, collection, handoff, and protection |
| **Copy inventory** | Graph of active, derived, backup, and recipient copies within scope |
| **Incident commander** | Person coordinating incident response operations |
| **Subprocessor graph** | Downstream processing chain beneath a primary processor |
| **Legal notification assessment** | Evaluating triggers, recipients, and timing under specific obligations |
| **Forensic evidence** | Investigation artifacts/data governed by strict access controls and retention |
| **Restore gate** | Blocking serving post-restore until reconciled against current policies |
| **Residual risk** | Risk remaining after verified containment and remediation actions |
| **Scoped verification** | Verification conclusion limited to a defined target, method, and time |
| **Unknown visibility** | Insufficient rights or data to reach a conclusion on a target |
| **PIR** | Post-incident review; post-incident analysis and preventive improvements |

## Key takeaways

**A third-party incident requires coordinated response across a processing chain involving external vendors, processors, subprocessors, or recipients; it cannot be closed merely on a "resolved" notice.** Start by **authenticating the alert and checking the processor inventory by activity, service/account, purpose, data categories, classification, tenant, region, and subprocessor graph**. Separate **suspected/confirmed/unknown**, record sourced timelines and awareness points, and run **technical containment** in parallel with **legal/contract obligation assessment** rather than hardcoding a single deadline across all situations. Revoke compromised tokens and block wrong egress, minimize payloads and permissions, preserve forensic evidence **without spawning new raw copies in tickets/chat/APM**, and account for **APIs/logs, objects/versions, CDNs, retries/DLQs, AI/OCR outputs, subprocessors, and backups**. An `executed` action or `vendor ACK` is not `verified`; reconcile every target, state `PENDING/UNKNOWN` items, and respect retention/hold restrictions. On restore, enforce the **current deletion/classification/access ledger** before serving; on fallback, use only recipients with approved authority and purpose. Finally, complete notifications where required, run synthetic negative/canary tests, update inventory/contracts/guardrails, and close the incident with **proven scope, assigned owners for residual risks, and verifiable preventive actions**.
