# Data Leaks and Privacy Violations

> **Chapter:** Security and Privacy  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Identifying data leak incidents, distinguishing them from privacy violations, and designing preventive measures across the entire personal data lifecycle.

A system can be attacked and expose customer data. Yet even without hackers, a system can still violate privacy if it collects excessive information, uses data outside its stated purpose, or shares data without properly informing the individuals concerned. Therefore, protecting personal data simultaneously requires **information security**, **data-use governance**, and **respect for data subject rights**.

This lesson connects those two perspectives to practical activities: defining purpose, minimizing collection, transparent notice, Privacy by Design, sharing controls, data retention and deletion, fulfilling data subject rights, as well as privacy impact assessments.

## 1. After This Lesson, Learners Will Be Able To

1. Explain what constitutes a data leak, a data security incident, and a privacy violation; identify cases where they overlap or differ.
2. Spot common pathways through which personal data is exposed or used beyond expectations, including through vendors and analytics systems.
3. Trace risks across the data lifecycle: collection, storage, use, sharing, retention, and deletion.
4. Perform a preliminary assessment of impact on individuals; select initial response steps and appropriate remediation measures.
5. Embed Privacy by Design principles into product design, operational procedures, and privacy impact assessments.

## 2. Three Concepts to Distinguish

### 2.1. Personal Data and Identifiability

**Personal data** is information relating to an identified or identifiable individual, directly or indirectly, depending on the definition in applicable law. Examples include name, email, phone number, account ID, IP address, location, purchase history, health records, and datasets that can be combined to identify a person.

Do not assume data is safe merely because names have been removed:

- **Direct identifiers:** name combined with phone number, ID document number, or personal email.
- **Linkable data:** user ID, cookie ID, device ID, location, or transaction sequences; can indirectly identify someone when combined with other sources.
- **Pseudonymized data:** identifiers are replaced with codes, yet can still be linked back via a mapping table or auxiliary data; generally still requires protection as personal data.
- **Truly anonymized data:** re-identification has been effectively prevented, considering realistic means and context; simply deleting a name column or hashing emails is not enough to claim anonymization.

**Principle:** Assess identifiability within the full context of access, linkage, and inference, not only within an isolated data table.

### 2.2. Data Leak

**A data leak (data exposure)** occurs when data is disclosed, disseminated, or made accessible beyond its intended or authorized scope. This can happen due to attacks, misconfigurations, misdirected sends, public postings, overly broad permissions, or insider actions.

Leaks typically relate to **confidentiality**. The concept of a **data security incident/breach** can be broader, encompassing unauthorized access, modification, loss, or destruction of data, depending on the definition used. Not every incident proves data was downloaded by outsiders; you must clearly distinguish **potentially accessible**, **accessed**, and **confirmed exfiltrated**.

Examples: A customer list file is uploaded to a public URL; an employee sends a report containing phone numbers to the wrong recipient; an API returns another account's invoices due to missing ownership checks.

### 2.3. Privacy Violation

**A privacy violation** is the processing of personal data incompatible with its purpose, lawful basis, disclosed notices, individuals' rights and reasonable expectations, or applicable regulations. "Processing" includes collecting, analyzing, using, linking, sharing, retaining, and deleting.

A privacy violation **does not require data to be exposed to the public**. For example: a weather app requests contact history even though it is unnecessary for its core function; a business uses delivery data to build advertising profiles outside the disclosed scope; data whose purpose has ended is kept indefinitely.

Strong technical security controls do not by themselves prove that a processing activity is appropriate for privacy. Encrypted data that is unnecessarily collected still creates risk; data kept confidential internally yet used outside its purpose can still violate the rights of the individuals concerned.

### 2.4. Comparison Across Scenarios

| Scenario | Data Security Perspective | Privacy Perspective |
| --- | --- | --- |
| Statement storage bucket set to public due to misconfiguration | Risk of data leak; must verify actual access | Risk of harm because financial data goes beyond authorized scope |
| Employee authorized to view profiles uses them to track acquaintances | Potential insider privilege abuse, violation of purpose-based access control | Clear violation of using information for an appropriate purpose |
| App requires precise location to read news articles | Not necessarily a security incident | May violate data minimization and proportionality principles |
| Analytics vendor receives customer emails via an SDK without appropriate product disclosure | Data may travel over encrypted connections with no attack | Still poses risk of out-of-purpose sharing or lack of transparency/processing basis |
| Laptop containing encrypted data is lost, with keys protected separately | Device loss incident; exposure level depends on encryption and key status | Assess actual risk rather than assuming all data was read |
| Notification email sent to multiple customers in the "To" field instead of "Bcc" | Recipients' email addresses exposed to one another | Simultaneously poses a privacy violation risk |

**Accurate recording:** An event may belong to both categories, only one category, or be only a suspected signal. Do not label an event "confirmed leaked" when evidence only confirms "publicly accessible for a period of time."

## 3. How Is Data Exposed or Misused?

### 3.1. Common Exposure Pathways

| Pathway | Practical Manifestation | Key Controls |
| --- | --- | --- |
| APIs and applications | API returns records by ID without checking whether the caller has permission to view them | Object-level authorization checks, cross-account access testing |
| Infrastructure configuration | Buckets, backups, dashboards, or test databases reachable from the Internet | Closed by default, configuration audits, network segmentation, least privilege |
| Logs and observability | Tokens, identifiers, or form contents appear in logs, traces, or error trackers | Log only needed fields, mask data, restrict permissions, set retention limits |
| Manual sharing | Misdirected emails, files set to "anyone with the link," wrong list attached | Recipient confirmation, time-limited sharing, purpose-aligned permissions |
| Internal accounts and permissions | Former staff retain access, overly broad service accounts, shared passwords | Access lifecycle management, MFA, access reviews, audit logs |
| Third parties | SDKs, support platforms, shipping providers, or AI tools receive excessive data | Recipient inventory, vendor contracts and reviews, field-level controls |
| Development environments | Production data used in testing, screenshots containing personal info, secrets committed to repos | Synthetic test data, environment separation, secret scanning, export limits |
| Copies and residual data | Export files, caches, and backups retained longer than source data | Copy inventory, verifiable retention and deletion policies |

The vulnerability here is not only "leaving the door open to strangers." Valid internal permissions can be misused; vendors can be granted overly broad data; shared data can persist across many copies. Therefore, technical controls must be tied to **intended purpose** and **data stewardship accountability**.

### 3.2. Inference and Re-Identification Risks

A dataset without names can still reveal private information when:

1. Combining location and timestamps to infer home or workplace.
2. Linking cookie IDs, customer IDs, and purchase history to build behavioral profiles.
3. Allowing metric queries over overly small groups, enabling inference about a single person.
4. Publishing an "anonymized" dataset that still retains linkage keys or rare attributes.

For example, a report showing "average spending for a group containing only one employee in a department" can in practice reveal that individual's spending. You must evaluate **risks from queries, linkage, and inference**, not merely the content of individual table cells.

## 4. Protecting Privacy Across the Data Lifecycle

Risks arise before data is collected and persist after a feature is retired. Every stage requires specific decisions.

| Stage | Questions to Answer | Typical Measures |
| --- | --- | --- |
| **Define purpose** | Why is the data needed? Is there a clear, valid purpose communicated appropriately? | Map purpose → data fields → business process; assign accountability and appropriate processing basis |
| **Collection** | Is every field genuinely needed? Are users informed and given appropriate choices? | Minimization; lower precision; plain notices; appropriate choice design |
| **Storage** | Who has access? Where do data and encryption keys reside? | Classification, appropriate encryption, key management, least privilege, system segmentation |
| **Use and analysis** | Does usage stay within the original purpose? Is sensitive info being inferred? | Query limits, access audits, aggregated data usage, assessment of new purposes |
| **Sharing** | Shared with whom, for what purpose, which fields, for how long? | Recipient checks, field limits, processing agreements, onward-transfer and revocation controls |
| **Retention** | When is it no longer needed? Are there specific retention obligations? | Retention schedule by data type/purpose; automated review, deletion, or anonymization where appropriate |
| **Deletion and end of processing** | How are copies, logs, caches, vendors, and backups handled? | Verifiable deletion workflow, vendor deletion requests, backup cycle and restore controls |

Two frequently overlooked principles:

- **Collecting less upfront reduces downstream harm.** Encryption does not eliminate risks from storing unnecessary data.
- **Deletion must account for the entire ecosystem.** Deleting a row in the primary database does not automatically remove export files, vendor copies, caches, and backups. For backups where immediate per-record deletion is unsupported, establish expiration periods, access controls, and a method to reapply deletion requests upon restoration, aligned with applicable obligations.

### 4.1. Decision Flow Before Adding a Data Field

~~~mermaid
flowchart TD
    A[Proposal to collect a new field] --> B{Specific and appropriate purpose?}
    B -- No --> X[Do not collect]
    B -- Yes --> C{Less intrusive option available?}
    C -- Yes --> D[Choose less data or aggregated data]
    C -- No --> E[Define processing basis and notice]
    D --> E
    E --> F[Restrict authorized users and recipients]
    F --> G[Set retention limit and deletion mechanism]
    G --> H[Assess risk, test, deploy]
~~~

The diagram above is a reference design workflow. Specific decisions must still consider purpose, data category, individuals concerned, applicable law, and organizational policy.

## 5. Identifying and Assessing Incident Severity

An alert stating "file may be publicly accessible" does not yet answer all critical questions. When receiving a signal, the responsible team must distinguish **evidence**, **possibility**, and **assumptions**.

### 5.1. Establishing Minimum Facts

- **What data?** List of fields, sensitivity, direct/indirect identifiers; are tokens, passwords, financial, or health data involved?
- **Who is affected?** Number of records, estimated individuals, are children or vulnerable groups involved?
- **When and for how long did the event occur?** Possible start time, detection time, access block time; reliability of timeline timestamps.
- **Who could access it?** Public on the Internet, a single misdirected recipient, an identified vendor, or an authorized employee?
- **Is there evidence of access or copying?** Access logs, audit logs, recipient confirmation, download traces; also document log limitations.
- **Can harm be mitigated?** Revoke links, invalidate tokens, request deletion, rotate keys, protect affected accounts.
- **What risks do the individuals face?** Impersonation, fraud, discrimination, personal safety loss, financial loss, reputational harm.

### 5.2. Preliminary Assessment Matrix

| Factor | Typically Lower Risk | Typically Higher Risk |
| --- | --- | --- |
| Data category | Low-sensitivity info, hard to link to an individual | Financial, health, sensitive identifiers, credentials |
| Identifiability | Sufficiently large aggregated data, hard to infer individuals | Direct identifiers or easily linkable data |
| Reach / Exposure scope | Single identified recipient with verifiable deletion | Public, multiple copies, or uncontrolled recipients |
| Evidence of exposure | No access traces, effective controls in place | Confirmed access, download, abuse, or exploitation |
| Scale and context | Few individuals, low impact in context | Many individuals, vulnerable groups, risk of severe impact |
| Remediability | Permissions can be revoked, secrets rotated promptly | Irrevocable data, widely disseminated, or reusable |

This is a **qualitative framework for prioritizing response**, not an automatic formula for determining notification obligations. Do not equate "no downloads seen in logs" with "definitely no one accessed it": logs may be incomplete, retention-limited, or miss relevant events.

## 6. Responding When a Leak or Privacy Violation Is Detected

The response must both reduce harm and preserve facts for assessment and remediation.

1. **Intake and open an incident record.** Log detection source, timestamp, systems, owner, and verification status; engage security, engineering, privacy/legal, and product owners under internal procedures.
2. **Contain and block ongoing exposure.** Examples: disable public links, fix misconfigurations, revoke permissions, invalidate tokens, pause data transfer flows or an SDK sending excessive data. Weigh operational impact before taking highly disruptive actions.
3. **Preserve evidence and investigate scope.** Retain relevant configurations, audit logs, change timestamps, request traces, and timeline milestones under restricted access. Do not delete logs or alter evidence to "clean up."
4. **Assess impact on individuals.** Identify data categories, number of people, timeframe, likelihood of access, sensitivity, potential harm, and mitigations taken. Clearly state what is confirmed versus unknown.
5. **Decide on notifications and support.** Coordinate with accountable teams to assess notifications to authorities, partners, customers, and data subjects under applicable laws and contracts. Communications must be accurate, timely per relevant obligations, describe impact and practical protective actions, and avoid absolute claims without sufficient evidence.
6. **Fix root causes and prevent recurrence.** Repair authorization/data-flow bugs, audit copies, update detection controls, add tests and control owners. Verify effectiveness before closing the incident.

For out-of-purpose processing without signs of external leaks, the process still requires stopping or adjusting processing, clarifying basis and scope, reviewing data already sent to third parties, fixing notices/choice settings, and assessing individuals' rights.

**Note on legal obligations:** Reporting deadlines, notification thresholds, incident definitions, and individual rights vary by jurisdiction, data category, contract, and region. Do not apply a single generic deadline to all incidents; verify applicable regulations in the specific context.

## 7. Privacy by Design: Reducing Risk from Design Time

**Privacy by Design** embeds privacy requirements into architectural, product, and process decisions from the start, and re-evaluates them when purposes or processing methods change. Measures must work together; no single tool solves the entire problem.

### 7.1. Start with a Data Flow Diagram

For each feature, describe at a minimum:

- Data sources, information types, and specific purposes.
- Receiving and processing systems; personnel/teams permitted access.
- Storage locations, generated copies, and flows sent to partners/vendors.
- Processing basis, notice content, choices, and data subject rights to support under applicable rules.
- Retention period, deletion method, and how request completion is verified.

For example, in a **delivery** feature, the shipping address serves order fulfillment; if the analytics team wants to send exact addresses to an advertising platform, a new purpose assessment is required. Having data available in the system does not mean it may be reused for any goal.

### 7.2. Minimize Data and Restrict Permissions

Preventive measures that can be implemented directly in design:

1. Collect only fields serving a defined function; avoid "keep for later" fields.
2. Set privacy-appropriate default configurations; ask for additional choices only when genuinely needed.
3. Authorize down to the object and action level, not merely checking login state.
4. Use aggregated or reduced-precision data if it still meets the need; do not treat pseudonymization as anonymization.
5. Encrypt appropriately in transit and at rest; protect keys, tokens, backups, and logs.
6. Restrict fields sent to external services and verify actual SDK/telemetry behavior.
7. Build expiration, revocation, deletion, and auditing mechanisms before data enters production.

### 7.3. Technical Example: Recording Metrics Without Overcollection

Suppose the product team wants to know how many successful signups occur each day. A risky approach is pushing the entire signup form (full name, email, phone number, password, or session token) into analytics events. Counting completions does not require those fields.

~~~ts
// Illustrative example: event containing only minimal data for aggregate metrics.
type SignupMetric = {
  date: string; // YYYY-MM-DD per agreed reporting period
  result: "success" | "failure";
};

function toSignupMetric(
  reportDate: string,
  succeeded: boolean
): SignupMetric {
  return {
    date: reportDate,
    result: succeeded ? "success" : "failure"
  };
}

// Do not pass the signup form, email, phone number, or access token.
// Enforce view permissions, retention limits, and verify the actual data
// sent by the SDK, including fields added automatically by the SDK.
~~~

The example only illustrates **payload data reduction**; the deployed system must still account for automatically collected metadata such as IP, device ID, cookies, and analytics tool settings. If individual journey tracking is unnecessary, aggregate on the server side and store only daily counts.

### 7.4. Data Subject Rights Must Have a Technical Path

Depending on applicable rules, individuals may have rights to be informed, access, rectify, erase, object/restrict processing, withdraw consent, or receive/port data. The design must answer:

- How do individuals authenticate and submit requests?
- Can the system locate all relevant copies, records, and data recipients?
- Who decides exceptions or obligations requiring partial data retention?
- Are processing deadlines, outcomes, and completion evidence tracked?
- After deletion or choice withdrawal, could background jobs, backup restores, or third-party tools accidentally recreate the data?

Do not promise "instant deletion everywhere" when reality depends on backups, retention obligations, or partners. Describe the actual handling accurately and execute within applicable obligations.

### 7.5. When Is a Privacy Impact Assessment Needed?

**A Privacy Impact Assessment (PIA; in some legal frameworks, DPIA)** helps examine necessity, proportionality, and risks to individuals before launch or upon significant changes. Situations warranting deeper assessment include large-scale behavioral tracking, sensitive data processing, multi-source linkage, automated decision-making with significant effects, and complex third-party data transfers.

A useful assessment should include: purpose; data flow diagram; subject categories; data categories; recipients and processing locations; processing basis; necessity assessment and less intrusive alternatives; harm scenarios; controls and residual risks; approver; and review schedule. A PIA/DPIA is not a certificate that a product is permanently safe.

## 8. Two Practical Scenarios

### Scenario A — Customer Data Export Link Left Public

A customer care system generates a CSV file for the support team. Staff save the file to a shared drive using an "anyone with the link can view" setting. After several days, engineering discovers search engines have indexed the URL; the file contains emails, phone numbers, and support ticket histories.

**Assessment:** This is a data leak risk because access scope exceeded authorized recipients. It also poses a privacy violation risk because personal data could reach outsiders. Being indexed does not by itself prove how many people downloaded the file.

**Reasonable handling:**

1. Immediately restrict access permissions, revoke the link, and audit similar files or copies.
2. Preserve audit logs, sharing settings, download history if available, and the likely public exposure window.
3. Identify fields in the CSV, affected individuals, sensitive data, and signs of unauthorized use.
4. Assess notification obligations, support, and mitigations; contact providers/search engines through appropriate processes where needed to remove indexed copies.
5. Move CSV exports to authenticated storage with group-based permissions, expiring links, and auto-deletion policies; periodically audit lingering export files.

**Lesson:** Encrypting data in the source database does not protect an exported CSV file shared publicly. Managing copies and recipient permissions is part of data protection.

### Scenario B — No Hack, Yet Data Used Outside Its Purpose

An e-commerce app requests precise location to display offers. Location is automatically sent to a third-party analytics SDK and combined with device IDs to profile customers. Existing notices only describe using addresses for delivery; browsing products still works without precise location.

**Assessment:** There is no evidence of an attack-driven leak, yet there are signs of overcollection, lack of transparency about a new purpose, and inadequately controlled data sharing. HTTPS connections and a vulnerability-free server do not solve those issues.

**Reasonable handling:**

1. Pause the unnecessary location-sending flow and inventory what data the SDK received, retention duration, and processing purposes.
2. Assess necessity and processing basis; check whether approximate location or manual region entry can be used.
3. Update notice content and appropriate choice mechanisms; instruct recipients to handle already-sent data according to the assessment outcome.
4. Redesign telemetry so precise location is not transmitted by default, inspect actual network payloads, and conduct an impact assessment where needed.

**Lesson:** Data protected from strangers can still be processed contrary to the expectations of the person who provided it.

## 9. Pre-Release Checklist for a Feature

| Check Question | Required Evidence |
| --- | --- |
| Does each data field have a clear, necessary purpose? | Purpose – field – retention mapping table |
| Are users informed and provided appropriate choices? | Notice copy, UI flow, behavior on opt-out/decline |
| Do APIs and export files enforce proper object-level authorization? | Cross-account access test results, authorization policies |
| Do logs, SDKs, analytics, and integrated AI tools send excess data? | Actual payload checks, tool configurations, retention policies |
| Is data sent to third parties inventoried and limited? | Recipient list, purposes, appropriate contracts/assessments |
| Is there a way to handle access, rectification, or deletion requests? | Business workflow, accountable owner, test results |
| Do exports, caches, and backups have clear lifecycles? | Expiration schedules, revocation mechanisms, restore handling plans |
| Does a high-risk feature require a PIA/DPIA or extra review? | Assessment record, residual risks, treatment decisions |
| If an incident is detected, who receives it and how is it handled? | Response procedure, reporting channel, roles, and drills |

This checklist helps catch design and operational gaps; it must be applied alongside internal policies and actual legal requirements.

## 10. Common Misconceptions to Avoid

- **"Not hacked means no privacy problem."** False: collection or reuse outside the stated purpose can violate privacy without an attack.
- **"It's encrypted, so no leak is possible."** False: exposed keys, decrypted application data, or public export files can still cause exposure.
- **"Names were replaced with codes, so the data is anonymous."** False: stable IDs or auxiliary data can enable linkage and re-identification.
- **"Accounts with view access can use data for anything."** False: permissions must be evaluated by role, object, and business purpose.
- **"Deleting from the main table completes deletion."** False: copies, third-party services, logs, caches, backups, and retention obligations must be considered.
- **"No downloads in the logs means nobody viewed it."** False: absence of evidence is not conclusive proof of no access.
- **"Only the information security team is responsible."** False: product management, engineering, operations, procurement, legal, and privacy leads all participate in protecting data within their scope of work.

## Conclusion

A data leak is typically **exceeding authorized access boundaries**; a privacy violation is a broader issue of **whether data collection and processing align with purpose, transparency, and individual rights**. Both issues can occur simultaneously, yet they must be analyzed separately to correctly determine root causes, harm, and accountability.

Effective practice begins before an incident occurs: define purpose, collect less, control every sharing path, limit retention duration, support data subject rights, and assess impact when significant risks exist. When anomalies appear, contain, preserve evidence, assess human impact, and remediate root causes; all conclusions and notification duties must rely on evidence and applicable rules.
