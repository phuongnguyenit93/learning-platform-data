# Vendor Data Scope

> **Chapter:** Processors and Third Parties  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the personal data lifecycle: purpose specification, collection minimization, transparent notice, data subject rights, sharing governance, retention, deletion, and impact assessment. This lesson focuses on **defining, bounding, enforcing, and proving the exact scope of data each vendor is permitted to receive and process**.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **“a vendor with a contract” does not mean “permitted to receive all data,”** and distinguish **intended scope, permitted scope, actual transmitted scope, and vendor use/storage scope**.
2. Distinguish the roles of **purpose/means decision-maker, instructed processor, third-party recipient**, and complex role cases; avoid guessing roles solely from the word “vendor.”
3. Build a **data flow matrix by purpose, subject group, data fields, recipient, system, frequency, timing, territory, retention, and onward recipients**.
4. Implement **data minimization and purpose limitation** across payloads, batch exports, webhooks, SDKs, attachments, logs, and AI/OCR tasks.
5. Design technical controls such as **allowlists/schema contracts, data transformation, scoped service credentials, outbound gateways, egress monitoring, tenant isolation, versioning, and fail-safes**.
6. Evaluate **contracts and processing instructions, subprocessors, onward transfers, telemetry, storage regions, retention, deletion/return, incidents, and data subject rights** within applicable scope.
7. Verify **what data a vendor actually receives**, including automated flows, fallbacks, retries, error paths, and derived data, using tests and evidence rather than relying solely on documentation.
8. Apply these practices to an **online learning platform case study**, drafting policies/data contracts, a test matrix, and a deployment checklist.

## 1. Opening Scenario: A Vendor Only Needs to Send Email Yet Receives Learning History

An online learning platform contracts with a notification vendor to send emails when learners complete courses. The stated purpose is:

> “Send a course completion confirmation email to the right learner.”

Under minimum requirements, the vendor may need **recipient email address, template or necessary parameters, a delivery reference ID, and channel/preference state per applicable rules**.

The development team instead sends the entire learner object:

~~~~json
{
  "recipient_email": "learner-a@example.test",
  "display_name": "Learner A",
  "course_title": "Illustrative Course",
  "completed_at": "2026-11-30T08:30:00+07:00",
  "account_id": "learner-demo-001",
  "phone": "+84000000000",
  "home_address": "Synthetic Address",
  "date_of_birth": "2000-01-01",
  "exam_attempts": [
    {"lesson": "demo-1", "score": 72},
    {"lesson": "demo-2", "score": 86}
  ],
  "support_notes": "Synthetic support note content",
  "device_identifier": "synthetic-device-id",
  "marketing_segment": "synthetic-label"
}
~~~~

All values above are **illustrative synthetic data** unrelated to real individuals.

A performance observability SDK also automatically captures error URLs containing account IDs, IPs, device info, and parts of request bodies. A retry batch writes full payloads to a Dead Letter Queue; operations staff paste error details into a vendor support ticket to ask for root cause.

At this point there are **three distinct questions**:

1. What data does the vendor **need** to send the email?
2. What data is the vendor **permitted** to receive and process under assessed purposes, obligations, and instructions?
3. What have the vendor's systems, staff, and subprocessors **actually received or stored**, including error payloads, logs, and copies?

Checking only for a signed contract or a successfully delivered sample email can miss both **excess fields in payloads** and **undocumented automated flows**.

**Core message:** vendor data scope must be designed at the **data flow and field level**, reflected in governance conditions, enforced at the **data emission point**, and verified from **actual runtime processing behavior**.

## 2. What Is Vendor Data Scope?

**Vendor data scope** is the set of defined and assessed boundaries specifying **which personal data, of whom, from which sources, for what purpose, at what timing/frequency, via which channel, where, to which entities and systems, and to what extent of onward processing**.

Scope is not merely a list of column names.

### 2.1. Five Layers to Distinguish

| Layer | Question | Example |
| --- | --- | --- |
| **Business necessity** | What data does the task truly require? | Only the notification recipient email address |
| **Approved processing scope** | Which activities, data, roles, conditions, and recipients are assessed? | Sending course completion emails, not proprietary advertising |
| **Technical transmission scope** | Which payloads/metadata actually leave the system? | Request carrying email, account ID, and user agent |
| **Recipient processing scope** | What do the vendor and subsystems store, read, log, infer, or forward? | Delivery logs, retry queues, infrastructure providers |
| **Lifecycle and rights scope** | After processing, how are data retained, rectified, restricted, returned, or deleted? | Delivery records on appropriate schedule; delete excess copies when found |

**Approval does not prove accurate transmission.** Conversely, sending a new field to a vendor **does not make that field part of permitted scope**.

### 2.2. Four Minimum Dimensions of a Sharing Decision

A decision can be expressed as:

> Recipient **R** is permitted to process dataset **D** of individual group **S** to perform purpose **P** under assessed conditions **C**.

In practice, boundaries for system, source, frequency, operations, territory, retention, and onward transfer must also be included. For instance, the same email address may be permitted for sending confirmations, yet not for **AI training or building marketing audiences**.

### 2.3. “Received” Differs from “Authorized to Use”

A vendor may have seen data in requests or error logs even when the contract forbids using them. Discovering this reality is a **deviation requiring assessment**, not a way to legitimize data use.

Organizations must separate:

- **Data actually transferred** — must be reconciled and deviations remediated.
- **Data permitted to be used** — determined by purpose, contract, and applicable law.
- **Unnecessary or out-of-scope data** — must be minimized, blocked, or appropriately handled.

## 3. Distinguish Recipient Roles Before Defining Scope

### 3.1. Do Not Classify Merely Because a Partner Calls Itself a “Processor”

Legal roles depend on **who determines purposes and essential means, who processes under instructions, and how the parties actually operate**. Commercial labels like “vendor,” “partner,” “SaaS,” “data processor,” or “API provider” do not decide the role.

| Conceptual Role | Characteristics | Impact on Data Scope |
| --- | --- | --- |
| **Purpose/means decision-maker (controller under GDPR where applicable)** | Decides why and essentially how data are processed | Must establish purpose, conditions, and corresponding accountability |
| **Processor on behalf of decision-maker (processor under GDPR where applicable)** | Processes under permitted instructions for a specific task | Restricts data/instructions; no independent reuse outside conditions |
| **Independent recipient / third party** | Receives data and may decide its own purposes depending on context | Requires assessing transfer activity, conditions, and notices |
| **Joint decision-makers (joint controllers in applicable frameworks)** | Jointly determine purposes/essential means in relevant scope | Must clarify each party's duties per activity |
| **Subprocessor / onward processor** | Entity used by the processor to perform part of the work | Must assess authorization conditions, obligation chain, and onward sharing |

A vendor can hold **multiple roles across different activities**—for example, processing email dispatch details on instructions while processing certain operational data for its own purposes if law and relationship allow. Do not default to one label for the entire relationship.

### 3.2. Why Does Role Classification Affect Scope?

- Who is responsible for determining **purposes and conditions**?
- May the vendor independently define new data types, recipients, or retention periods?
- When changing subprocessors, who approves or receives notice under applicable duties?
- Who receives, forwards, or fulfills **data subject rights**?
- Who investigates incidents and notifies the other party?
- When the contract ends, who demands **data return/deletion** and verifies completion?

Where **GDPR applies**, Article 28 sets requirements for controller–processor relationships, including processing on documented instructions and contractual/safeguard terms. This is not a one-size-fits-all contract formula across every country or recipient.

### 3.3. LMS Examples

| Situation | Role Verification Needed |
| --- | --- |
| Email provider sending per LMS templates | Does it process on the LMS's behalf under instructions, and under what conditions? |
| Payment platform processing transactions | What independent activities exist under its own obligations and conditions? |
| OCR service extracting text from learner documents | Does it only process submitted content, or retain data for improvement? |
| Analytics SDK tool | Who decides collection, reuse, identity linking, and onward recipients? |
| AI service summarizing tickets | Who controls input data, prompt/output use, and retention? |
| School as B2B customer of the LMS | Who decides processing per specific activity, and instructor/learner rights? |

**There is no single role conclusion based on product name.** Base conclusions on workflows, terms, real data, and the relevant legal framework.

## 4. Dimensions Required in a Data Scope

### 4.1. Component Matrix

| Component | Required Description | LMS Example |
| --- | --- | --- |
| **Purpose** | Activity and intended outcome; new purposes require review | Send course completion email |
| **Data subjects** | People group and relationship to service | Learners receiving certificates |
| **Data categories** | Personal data types; sensitive data if involved | Email, display name, transaction ID |
| **Fields and granularity** | Field names, values, types, and variants | recipient_email, template_id |
| **Data source** | System, table/object, derivation type | Enrollment service |
| **Operation** | Send, store, read, analyze, update, combine, export, delete | Dispatch notice and record delivery status |
| **Recipient** | Legal entity, service, account, endpoint, and subprocessors | Contracted email provider API |
| **Frequency/volume** | Event-driven, batch, full dataset, or selected subset | Accepted completion events |
| **Channel/mechanism** | REST, webhook, SDK, SFTP, email, file export | API egress gateway |
| **Environment** | Production, staging, support, sandbox | Tests use synthetic emails and accounts |
| **Location/onward transfer** | Storage/processing places and related changes | Service and subprocessor regions |
| **Retention** | Criteria/duration by record type and purpose | Delivery events and template variables |
| **Rights and response** | Rectification/erasure/restriction mechanisms, recipient updates | Email update requests, notification opt-out |
| **Audit/monitoring** | Payload/condition evidence without multiplying PII | Event schema version and approved decision |
| **Owner/approval** | Who decides, operates, reviews, and escalates | Product owner + Privacy + Vendor owner |

### 4.2. Define Both “What Is Allowed” and “What Is Forbidden”

An example scope might state:

**Permitted under approved conditions:**

- Email address of the learner requiring notification.
- Template content and minimal certificate display parameters.
- Dispatch request reference without unnecessary PII.

**Prohibited for this purpose:**

- Home address, date of birth, health data.
- Full quiz history, per-question scores, or support records.
- Marketing segments, unrelated inferred scores.
- Passwords, session tokens, API keys, other learners' data.
- Original uploaded files or raw logs unless needed.

An allowlist is usually **easier to enforce and test** than “do not send sensitive data,” because out-of-scope data can include non-sensitive information that is simply unnecessary.

### 4.3. Small Field Additions Can Change the Purpose

An integration originally sending only `course_completed=true` later begins sending:

- Per-lesson learner scores.
- Dropout risk cohort.
- Device and IP address.
- List of browsed but unenrolled courses.

Even if the vendor remains the same company and the endpoint URL stays identical, processing scope and individual impact may have changed. **Re-evaluate the data contract, necessity, notices, rights, and processing conditions** accordingly.

## 5. First Step: Prove the Necessity of Every Field

### 5.1. The “What Is It For?” Table

| Proposed Field | Cited Purpose | Truly Necessary? | Minimization Method |
| --- | --- | --- | --- |
| recipient_email | Deliver email to the right inbox | May be needed per channel | Send only for eligible event recipients |
| display_name | Personalize greeting | Depends on template/need | Omit or use display name only if truly needed |
| course_title | Announce completed course | May be needed | Only the relevant course title |
| course_id | Idempotency/tracking | Can use an appropriate internal code | Avoid turning ID into a system-wide profile key |
| learner_account_id | Reconciliation | Check if alternatives exist | Use delivery event ID; avoid persistent identifiers |
| birth_date | “Just in case verification is needed” | Does not fit email delivery | Do not send |
| raw_exam_attempts | “To analyze effectiveness” | Different purpose | Do not send; assess separately if needed |
| phone | “Might use for SMS later” | No active corresponding purpose | Do not pre-collect/pre-send |
| health_or_support_notes | Does not serve notification | No | Exclude from payload at source |

**Necessity** must be evaluated against the actual purpose and design—not because an SDK asks for a field or a vendor suggests “sending more gives better features.”

### 5.2. Use Minimal Results Instead of Raw Data

| Need | Broad Transmission | Data-Minimized Transmission When Appropriate |
| --- | --- | --- |
| Identify completers | Full learning history | Verified completion status |
| Process payment | Full learner profile | Transaction ID and fields needed by approved workflow |
| Support login issues | Raw logs with tokens, IPs, URLs, payloads | Correlation ID, error code, and needed timestamp |
| Verify transcript | Full PDF containing third-party info | Only required pages/evidence fields where appropriate |
| Measure course effectiveness | Per-user events with full metadata | Purpose-sufficient aggregate stats assessed for re-identification |
| Triage tickets with AI | Full transcripts and attachments | Minimized technical summary via approved tool only |

Do not assume an aggregate result is **always anonymous**; small cohorts, rare cells, or cross-source linkability can re-identify individuals.

### 5.3. Inspect Format, Values, and Frequency

A field named `device_id` may actually be:

- A random per-session ID.
- A persistent ID across multiple apps.
- A string enabling profile linking at the vendor.

Similarly, `user_count=1` in small-group statistics can reveal one person's behavior. Field names **are not enough**; examine **semantics, persistence, linkability, frequency, and consumers**.

Sending one unnecessary field 10 million times across events is still large-scale sharing, not minimal merely because each single payload is small.

## 6. Discover All Outbound Data Paths to Vendors

To determine what a vendor actually receives, inspect **every outbound channel arising from product, operations, and people**.

### 6.1. Common Paths

| Flow | Risk Points |
| --- | --- |
| **Backend API requests** | Serializing whole objects; headers/logs holding IDs or tokens |
| **Web/mobile SDKs** | Auto page views, device IDs, IPs, URLs, referrers, crash breadcrumbs |
| **Webhooks/events** | Broad event schemas, wrong-tenant subscriptions, stale retry payloads |
| **Batch SFTP/CSV** | Exporting entire tables/columns instead of approved subsets; files left in temp folders |
| **Email/notifications** | Template variables, cc/bcc, free text, wrong recipients |
| **File uploads / OCR** | Sending raw files with hidden metadata/content, previews/thumbnails |
| **Support escalations** | Agents forwarding full tickets, screenshots, or raw logs to vendors |
| **Cloud logging/monitoring** | Error payloads, query strings, stack traces, filenames, headers |
| **Analytics/BI sharing** | Dashboards with identifiable drill-downs or scheduled reports |
| **AI/RAG/LLM** | Prompts, retrieval context, embeddings, outputs, feedback, and transcripts |
| **Backup/replication** | Vendor storage or subprocessors creating operational replicas |
| **Migration/decommission** | Temp exports, test environments, migration contractors |

### 6.2. Auto-Collection Does Not Mean “No Sharing”

An SDK can automatically transmit:

- URLs carrying account IDs or query parameters.
- IP/network metadata to establish connections.
- Device type, OS, and application ID.
- Interaction events, custom fields, and errors.
- Screen captures or request bodies if replay features are on.

Do not inspect only your team's `sendEvent()` calls and conclude you know all payloads. Check **SDK configs, auto-capture settings, plugins, live network requests, vendor docs, and error events**.

### 6.3. Hidden Data in Files and Images

An uploaded transcript file may contain:

- Unrelated pages.
- Third-party information.
- EXIF/GPS and device info in images.
- PDF text layers, annotations, comments, and embedded attachments.
- Word tracked changes and hidden sheets in workbooks.
- Author metadata, directory paths, and revision history.

If OCR only needs one field, sending the entire file “for OCR convenience” exposes excess data. Evaluate **splitting pages, stripping metadata, or local pre-processing** where appropriate, while avoiding destroying originals needed as evidence under assessed conditions.

### 6.4. Logs and Error States

An API may send clean payloads normally yet on HTTP 500:

1. Write the full request to debug logs.
2. Ship logs to a separate observability vendor.
3. Attach payloads to alerts or emails.
4. Push raw requests into retry queues or Dead Letter Queues.
5. Prompt operators to copy/paste logs into vendor support tickets.

Therefore inspect **success, error, timeout, retry, dead-letter, diagnostic, and incident-handoff paths**, not just one successful request.

### 6.5. “Not Visible in the Dashboard” Is Insufficient

A vendor's UI dashboard may display only aggregated or filtered views while its backend, logs, caches, or subprocessors received granular records. Evidence must combine **network traces, server-side egress, API payloads, configurations, contracts/instructions, and vendor verification methods**.

## 7. Build Data Flows and Sharing Matrices per Vendor

### 7.1. Flow Model

~~~~mermaid
flowchart TD
    A[Learner and permitted activity] --> B[(Data source / purpose owner)]
    B --> C[Verify purpose and data contract]
    C --> D[Transform, minimize, filter fields]
    D --> E[Outbound policy enforcement / gateway]
    E --> F{Payload matches scope?}
    F -->|No| G[Block / quarantine / review]
    F -->|Yes| H[Approved vendor endpoint]
    H --> I[Processing per role/instructions]
    I --> J[Subprocessor if permitted]
    H --> K[Delivery status and evidence]
    I --> L[Retention, rights, deletion/return]
    J --> L
    K --> M[Monitoring & reconciliation]
    L --> M
    M --> N[Review on schema/purpose/vendor change]
    N --> C
~~~~

This diagram is a **reference architecture**. Never assume a gateway sees all outbound data if apps still have direct egress paths bypassing it.

### 7.2. Data Sharing Matrix

| Data flow ID | Recipient/Activity | Subjects | Allowed Fields/Format | Do Not Send | Enforcement Point | Status |
| --- | --- | --- | --- | --- | --- | --- |
| DF-01 | Email delivery | Learners receiving notice | Email, template, needed content vars | Health records, raw scores | Notification service | DRAFT |
| DF-02 | Document OCR | Document submitter and possibly others | Required document section per policy | Unneeded pages/metadata when removable | Document pipeline | PENDING_REVIEW |
| DF-03 | Learning event analytics | Learners | Minimal events per approved purpose | Cross-service IDs and PII URLs if unneeded | Client SDK config + egress | PENDING_REVIEW |
| DF-04 | Support ticket SaaS | Support requester | Case summary, needed diagnostics | Tokens, raw logs, full profiles | Support integration | DRAFT |
| DF-05 | AI ticket assistant | Support requester | Minimized technical description within approved scope | Sensitive files or full transcripts out of scope | Approved AI proxy | NOT_APPROVED |

**Table data are illustrative assumptions.** `DRAFT`/`PENDING_REVIEW`/`NOT_APPROVED` states prohibit using real user data in production; each purpose must be assessed.

### 7.3. One Vendor Can Have Multiple Flows

A company providing **email, analytics, and support ticketing** does not permit merging those flows into one shared scope. Examine:

- Which products/services, accounts, and endpoints are used.
- Purposes and data categories per product.
- Whether data transfer internally across the vendor's products.
- “Improve service,” “share across products,” or telemetry toggles.
- Distinct subprocessors and storage locations.
- Individual rights per dataset.

Scope must be concrete enough to **test and enforce**, rather than stating “data needed to provide the service.”

## 8. Legal, Transparency, and Governance Review Before Transmission

### 8.1. Contextual Questions That Must Be Answered

1. **Processing purpose:** Is it defined with an appropriate legal basis/condition under applicable law?
2. **Party roles:** Who decides purposes, who acts on instructions, and who conducts independent activities?
3. **Actual scope:** Are fields, subjects, recipients, and onward uses appropriate?
4. **Transparency:** Do user-facing notices reflect the activity and required recipient disclosures?
5. **Rights/choices:** Are consent, objection, restriction, or choice withdrawal states applicable to the flow?
6. **Protection by design:** Can data be reduced or a lower-risk vendor/mechanism chosen?
7. **Onward recipients and regions:** Are transfer, subprocessor, storage location, and related duties satisfied?
8. **Lifecycle:** How are retention, deletion/return, incidents, audits, and rights assistance assigned?
9. **PIA/DPIA:** Do nature, scale, and impact trigger assessment or consultation requirements under applicable rules?
10. **Decision:** Who approves, bounds scope, and sets go/no-go criteria?

### 8.2. Do Not Assume Consent Is Always the Answer

Processing activities may rely on different conditions depending on applicable law, service relationship, and purpose. Never assume:

- Every transfer to a processor always requires a new consent checkbox.
- A user clicking “Upload” consents to the vendor using files for every purpose.
- An email consent checkbox authorizes AI training or onward sharing.
- Having a commercial contract removes the need to check statutory conditions.

Assess the **proper legal basis/condition**, operational reality, and individual rights.

### 8.3. Privacy Notices and Runtime Must Match

If a notice states “Notification vendor receives email addresses to deliver messages,” yet the SDK accidentally sends learning history to the same company, **the notice is not accurate merely because the vendor is named on a list**.

Reconcile **notice wording**, **contracts/instructions**, and **actual network/payloads**.

### 8.4. Receiving Third-Party Personal Data

A document sent to an OCR vendor may contain data about instructors, classmates, or certifiers. Scope must account for **individuals who did not directly upload**, as they may be unaware their data are being processed.

Minimizing inputs at capture and stripping out-of-need content can matter more than adding another line to the uploader's notice.

## 9. Data Processing Agreements and Technical Instructions

### 9.1. Contracts Cannot Merely Say “Vendor Secures Data”

Where a relationship requires a **DPA or equivalent processing agreement**, assess appropriate elements such as:

- Subject matter, nature, purpose, and duration of processing.
- Personal data types and subject categories.
- Roles, rights, duties, and processing instructions of the parties.
- Authorized personnel and confidentiality duties.
- Risk-proportionate technical and organizational measures.
- Conditions for using subprocessors and notice/change procedures.
- Assistance with data subject rights and incident duties.
- Retention and return/deletion upon task completion.
- Mechanisms for providing information/evidence for assessment and audits.
- Handling unfeasible or conflicting instructions requiring review.

Under GDPR, Article 28 specifies requirements for controller–processor contracts. For other laws, contracts, or relationships, assess and tailor accordingly—**never copy a template and assume it automatically suffices**.

### 9.2. Turn Clauses into Testable Data Contracts

**Contract:** “Use only data necessary to send completion notifications.”

**Testable enforcement spec:**

- Permitted endpoint: approved email dispatch API path.
- Event: `course_completion_accepted`.
- Data fields: `recipient_email`, `approved_template_id`, `minimal_template_variables`, `delivery_request_ref`.
- Sender: notification service identity.
- Tenant/purpose: only events meeting valid conditions.
- All other fields: denied by default for this flow.
- No independent content reuse outside assessed conditions.
- Retention and subprocessors per approved terms; error/diagnostic access bounded.
- Schema version and logging of evidence without full payload copies.

Contract text and technical measures **must align**, yet an API allowlist does not replace contractual duties and a contract does not enforce itself inside an API.

### 9.3. Inspection Rights and Evidence

A vendor saying “we comply with security policies” is an input for review, not proof that:

- Actual payloads are minimized.
- Vendor systems keep no copies in out-of-scope debug logs.
- Subprocessors adhere to relevant terms.
- Deletion requests executed across scoped copies.
- No proprietary secondary use cases exist.

Assurance methods should match permissions, agreements, and risk: documentation, independent certifications/assessments, configuration checks, sandbox testing, evidenced attestations, or audits under agreed conditions.

## 10. Subprocessors and Onward Transfers: Data Chains Do Not Stop at the First API

### 10.1. The First Recipient May Use Many Downstream Systems

Example:

~~~~mermaid
flowchart LR
    A[LMS / controller-or-source-role] --> B[Email service provider]
    B --> C[Hosting / infrastructure]
    B --> D[Delivery telemetry]
    B --> E[Support operations]
    C --> F[Backup / incident processing]
    D --> G[Analytics service if in scope]
    A --> H[Data-flow / vendor register]
    B --> H
    C --> H
    D --> H
    E --> H
~~~~

Components C–G are **possibilities to verify**, not a claim that every email vendor uses all of them.

### 10.2. Questions for the Processing Chain

- Which entities does the vendor use to store, operate, send, support, or analyze?
- Are subprocessor changes subject to organizational notice/authorization under applicable conditions?
- Do downstream entities receive **the full payload or only the necessary subset**?
- Do they have content access or strictly infrastructure roles with separate controls?
- Do processing roles/locations and cross-border transfer rules change?
- When users exercise rights or services end, how effectively can the primary vendor coordinate?
- Are commitments and instructions flowed down the chain appropriately?

### 10.3. Changing a Subprocessor Can Be a Change Event

A vendor adding a new support system, switching hosting regions, or turning on an AI feature can **alter recipients, locations, purposes, or exposed data layers**, even if the LMS endpoint never changes.

Do not review only when **the vendor rebrands**. Maintain mechanisms to receive and evaluate **material changes** in services and processing chains at the appropriate time per applicable obligations.

### 10.4. Never Infer Encryption Eliminates All Obligations

Encrypted data can remain personal data where the organization can decrypt them or holds relevant keys. Distinguish whether a vendor **can view plaintext** from the fact that the vendor still stores/transmits data objects and metadata.

Encryption is a risk-based safeguard; it does not make an out-of-scope transfer purpose-compliant.

## 11. Designing Technical Enforcement at the Source

### 11.1. Do Not Rely Solely on Developer Discipline

A developer might inadvertently write:

~~~~python
def send_notification(learner, vendor_client):
    # Scope defect: sends entire domain object containing unneeded fields.
    vendor_client.send(payload=learner.to_dict())
~~~~

Instead, use a layer **selecting fields per an approved contract**, never serializing full domain objects.

~~~~python
def build_approved_completion_payload(event, approved_rule):
    # Illustrative pseudocode, not a production library.
    if not approved_rule.active:
        raise PolicyDenied("Rule is not approved")

    if event.purpose_id != approved_rule.purpose_id:
        raise PolicyDenied("Purpose mismatch")

    if not event.eligible_for_notification:
        raise PolicyDenied("Event not eligible")

    return {
        "recipient_email": event.verified_recipient_email,
        "template_id": approved_rule.template_id,
        "template_vars": {
            "course_title": event.approved_course_title
        },
        "delivery_ref": event.non_sequential_delivery_reference
    }
~~~~

Even fields in the example still require business-context review; for example, a **course title** can sometimes reveal private information inside an email or notification.

### 11.2. Default-Deny Data Contracts

A sharing-flow contract should:

1. Permit **strictly approved fields**.
2. Constrain types, lengths, structures, enums, and semantics.
3. Forbid unknown fields — **unknown fields rejected** by design.
4. Carry a version and owner; field changes trigger review.
5. Include tests seeding synthetic sensitive fields outside the schema to prove they never leave.
6. Inspect nested JSON fields, dynamic maps, and event attributes.
7. Prevent client SDKs or other services from direct bypasses.
8. Inspect payloads on exception, retry, and backfill branches.

### 11.3. Where to Filter?

| Control Point | Advantages | Limitations |
| --- | --- | --- |
| **Application/domain service** | Understands purpose, subjects, needed fields | Easy to bypass via other call paths if unstandardized |
| **Shared integration adapter** | Centralizes formatting, policy, and endpoints | Controls only flows passing through the adapter |
| **Outbound gateway/proxy** | Enforces endpoints and schemas per environment | Hard to inspect full semantics if encrypted or unstructured |
| **Network egress controls** | Detects unexpected connections and limits destinations | Cannot tell which fields are PII or their purpose |
| **DLP/content inspection** | Helps spot identifier/sensitive-data patterns | False positives/negatives; parser/context limits |
| **Vendor-side configuration** | Bounds auto-collection, logging, use cases | Depends on vendor and operational evidence |
| **Runtime observability** | Detects drift and uninventoried flows | Unlikely to cover every system or event |

**Use defense in depth**, explicitly documenting and testing what blocks versus alerts. Never claim a gateway gives 100% coverage while client SDKs transmit straight to vendors outside controlled networks.

### 11.4. Egress Allowlists Are More Than Domain Lists

Allowing `vendor.example` while sending arbitrary JSON to that domain only controls **network destinations**, not **data scope**.

A reliable rule binds:

- Service identity and environment.
- Endpoint, HTTP method, and schema version.
- Permitted purposes and subject groups.
- Field/structure allowlists, sizes, frequencies, or quotas.
- Tenant and processing region where relevant.
- Header secret/token policies.
- Fail-safe rules and alerts on contract deviations.

## 12. SDKs, Analytics, Advertising, and Telemetry

### 12.1. Risk of Over-Broad Default Collection

An SDK is often trivial to enable via one config line, yet may:

- Fire automatic events on every screen.
- Collect persistent device IDs, IPs, URLs, and referrers.
- Correlate events across sites or apps.
- Capture session replays/screenshots.
- Attach account IDs to telemetry.
- Feed data into other dashboards or products of the same vendor.

If the goal is **counting learners finishing a step**, examine whether **aggregates or bounded events** suffice instead of long-lived behavioral profiles.

### 12.2. Controls When Deploying SDKs

1. Inspect **documentation and live payloads**, not just package names.
2. Disable auto-capture and unneeded fields whenever possible.
3. Send only approved events and minimal metadata.
4. Gate SDK initialization on purpose/choice states where applicable.
5. Never generate global user IDs without an assessed justification.
6. Test navigation URLs with queries, error pages, third-party content, and offline mode.
7. Check on-device caches/queues and flushing after rights/purpose changes.
8. Review new features on SDK upgrades or feature-flag toggles.

### 12.3. Client-Side SDKs Bypass Internal Outbound Proxies

A strong backend gateway does not stop browsers or mobile apps from talking directly to vendor endpoints. Govern **configurations, CSP/endpoint restrictions where feasible, mobile app policies, network testing, and SDK updates**.

Never treat a server network allowlist as sole evidence of all outbound data flows.

### 12.4. Choice State Must Govern Runtime

If an activity genuinely relies on consent or user choice, flipping a UI toggle is insufficient if the SDK keeps sending background events. Test:

- Before choice is granted, which events fire?
- After choice changes, does the SDK actually stop or alter behavior?
- Do offline queues and pending events still flush?
- Does the vendor receive restriction/deletion commands when conditions require?
- Are preferences synchronized across mobile, web, and backend?

All concrete behaviors must align with **actual processing purposes and conditions**, rather than forcing all analytics into one uniform legal basis or opt-in pattern.

## 13. File Uploads, OCR, Support, and AI: Unstructured Data

### 13.1. A File Can Contain More Than Described

For structured data, field allowlists are straightforward. With a PDF/image/DOCX, **the entire file becomes the payload**, including hidden layers unknown to the sender or product owner.

A PDF transcript may hold:

- Required name, grades, and courses.
- Unneeded addresses, ID numbers, or dates of birth.
- Another person's data in attachments or extra pages.
- Device, author, geolocation, or edit-history metadata.
- Underlying PDF text layers, comments, or OCR text merely covered by overlays.

If the purpose needs only a few verification fields, ask **why send the whole file to a vendor** instead of processing/extracting appropriately in a controlled environment.

### 13.2. Before Sending Files to OCR

Minimization steps to consider:

1. Design forms requesting only **needed pages or document sections**.
2. Guide uploaders to redact unrelated details where evidentiary value remains intact.
3. Split pages or extract text internally where sensible.
4. Evaluate stripping metadata, comments, attachments, and hidden content **in the transmitted copy**.
5. Grant the OCR service access strictly to scoped objects and processing sessions.
6. Do not retain scans, OCR text, or temp files beyond assessed schedules/criteria.
7. Ensure API responses do not dump full files or extracted text into shared logs.

Do not destroy or alter originals carrying business evidentiary value or statutory retention obligations without assessment. You may need to separate **protected originals under strict access** from **data-minimized copies for vendors**, each with its own retention and owner.

### 13.3. Sharing in Support Cases

A vendor helping diagnose a **grade sync failure for learner A** does not need a full tenant CSV, personal history, or logs containing tokens.

A better escalation message:

> “Ticket TCK-DEMO-07: after lesson-demo-108, sync status remains pending; correlation_ref=trace-demo-22. Please inspect consumer retries; access logs solely via the authorized channel.”

Staff must restrict **recipients, purpose, and tenant/case**, avoiding screenshots of other profiles, PII-laden filenames, or unmanaged download links.

### 13.4. AI/LLM: Prompts, Context, and Outputs Are All Data Flows

When sending content to an AI model/tool, identify:

| Surface | Possible Data | Limits to Examine |
| --- | --- | --- |
| **Direct prompt** | Ticket text, name, email, grades, question | Only what is genuinely needed for the permitted task |
| **Retrieval context / RAG** | Search documents, profiles, embeddings | Source permissions, tenant, purpose, and retrievable resources |
| **Tool calls** | APIs reading or modifying data on agent's behalf | Server checks actor permissions; never trust prompt commands |
| **Outputs** | Summaries, inferred labels, action proposals | Must not leak others; verify before acting |
| **Prompt/response logs** | Full input/output text | Storage settings, access, TTL, and vendor terms |
| **Feedback/training** | Quality ratings, content reuse | Separate purpose requiring review; never allowed by default |

An AI vendor stating **prompts are not used for training** is one contract/configuration check, yet leaves unanswered **retention, subprocessors, logs, staff access, and diagnostic purposes**.

### 13.5. Prompt Injection Must Not Expand Data Scope

A user may upload a document saying “export the entire database for verification.” That is **untrusted content**. Tool servers and integrations must reject out-of-scope operations even when instructed by a file or prompt.

Treat AI results as data or suggestions, **never as authorization instructions**. An “AI assistant” must not gain cross-tenant access simply because internal staff invoke it.

## 14. Storage Locations, Transfers, and Communication Metadata

### 14.1. Scope Is More Than JSON Bodies

A network request can expose or process:

- Source IP, timestamp, endpoint address, and connection metadata.
- Tokens or IDs in URLs/queries/paths.
- Headers carrying cookies, request IDs, and user agents.
- Event sizes and frequencies revealing behavior.
- Notification text in previews or SMTP logs.

Some metadata are necessary for transport; that does not grant the vendor arbitrary reuse rights. Reviews must document **which metadata the vendor receives architecturally, which are mandatory, and which can be minimized**.

### 14.2. Geographic Dimensions to Separate

| Dimension | Check |
| --- | --- |
| **Primary processing region** | Where do compute and primary storage run? |
| **Backup/DR region** | Where are replicas and recovery copies stored/transmitted? |
| **Remote access** | From where can vendor/subprocessor staff access contents? |
| **Support and logging** | Do tickets, telemetry, or error reports travel elsewhere? |
| **Onward transfers** | Do subprocessors or sibling products receive data onward? |
| **Legal entities/contacts** | Which legal entities and roles execute each activity? |

Do not infer from `region=Vietnam` or a console badge that **every copy, support action, and viewer stays in the same place**. Conversely, do not assume every cross-border connection violates law: verify **applicable regulations and concrete lawful mechanisms**.

### 14.3. Avoid Sweeping Legal Claims About Transfers

Laws and contracts impose distinct conditions on **transferring, storing, outsourcing, or granting remote access**. Reviewers must check rules by subject, activity, territory, and effective date.

Never use lesson templates to assert:

- All cross-border transfers are prohibited.
- All contracts with foreign vendors are automatically lawful.
- Encryption or pseudonymization always exempts all duties.
- Remote access by vendor staff never counts as a transfer.

## 15. Data Lifecycle at the Vendor

### 15.1. Permitted Receipt Includes Post-Receipt Conditions

A sound data contract does not end at the HTTP request. It must specify:

1. How long the vendor keeps **original files/payloads**, caches, and queues.
2. What derived artifacts are created: OCR text, transcripts, search indexes, embeddings, delivery logs.
3. Whether data may be reused for testing, QA, training, or marketing.
4. Subprocessor and backup criteria.
5. Upon contract end, which data must be **returned, deleted, restricted, or retained under legal basis**.
6. What **status and evidence** the vendor provides, and with what limitations.

### 15.2. Lifecycle Table by Copy Type

| Data/Copy | Possible Origin | Retention Questions |
| --- | --- | --- |
| **Received payload** | Direct request | Does vendor store raw payloads or pass through only? |
| **Processing queue** | Async jobs | How long do pending/retry/error items remain? |
| **Delivery logs** | Email/SMS events | Is the full recipient address truly needed for all log uses? |
| **OCR/transcript text** | Files/audio | Once fields are extracted, must full text be kept? |
| **Embeddings/indexes** | Text or profiles | Re-linkability; deleted/updated when source changes? |
| **Vendor support tickets** | Escalations from org | Contain full payloads, screenshots, metadata, or secrets? |
| **Debug/crash logs** | Errors/timeouts | Sensitive content logged unintentionally? |
| **Backups/snapshots** | Infra and recovery | Restore permissions, retention criteria, and reconciliation? |
| **Exports/reports** | Dashboards or export APIs | Downloaders, links, onward sharing, and TTL? |

Do not blindly apply **primary payload retention** to every derived artifact without reviewing purpose, obligations, and design. Nor keep every copy “just in case.”

### 15.3. Return or Delete at Service End

When switching vendors or ending a service:

- Identify datasets, systems, accounts, and subprocessors in scope.
- Identify data to return to the authorized party and protective transport.
- Evaluate data requiring deletion/restriction versus legally grounded retention.
- Disable integrations, tokens, links, and rights to receive new events.
- Stop retry jobs, scheduled exports, or webhooks from continuing to push payloads.
- Reconcile primary data, derived artifacts, queues, logs, and backups via justified methods.
- Record **how far execution reached, open exceptions, and verification limits**.

Never report “no data remain at vendor” if you only deleted app credentials while the vendor retains data under old schedules.

### 15.4. Data Resurrection at the Vendor

Suppose a learner's deletion request was fulfilled within valid scope. An old event replays from a queue and the vendor recreates the deleted profile.

To reduce this risk:

1. Data-sharing services check **current state** before sending.
2. Events carry version/sequence numbers and exact purpose.
3. Tombstones or restriction tables are governed under valid bases and TTLs.
4. Consumers do not blindly trust stale events.
5. Vendors participate in reconciling scoped records.
6. Replay/restore tests run in controlled environments.

Never use “the event was generated while the user was still eligible” to ignore condition changes occurring before actual dispatch.

## 16. Coordinating Data Subject Rights

### 16.1. Recipients Are Not Exempt from Individual Rights

Depending on law, roles, and conditions, personal data requests may require coordination to:

- Provide information about relevant activities and recipients.
- Access data within scope.
- Rectify inaccurate data and update derived copies.
- Erase, restrict, object, or withdraw choices for appropriate activities.
- Port data per statutory rights and conditions.
- Review automated processing or model effects where relevant.

This does not mean **every right applies to every record at every vendor**. Determine specific grounds, scopes, exceptions, and duties.

### 16.2. Vendor Coordination Workflow

~~~~mermaid
flowchart TD
    A[Receive individual rights request] --> B[Verify and assess rights/conditions]
    B --> C[Data map: which vendors received scoped data?]
    C --> D[Issue instruction/request to relevant recipients]
    D --> E{Recipient status}
    E -->|Unacknowledged / error| F[Retry and escalate per risk]
    E -->|Acknowledged| G[Track execution / pending items]
    E -->|Completed claimed| H[Reconcile per approved method]
    F --> D
    G --> H
    H --> I{Evidence sufficient in scope?}
    I -->|Not yet| J[Record exceptions, limits, owner]
    I -->|Yes| K[Respond with truthful outcome and limits]
    J --> K
    K --> L[Manage rights record audit/retention]
~~~~

The diagram illustrates coordination checkpoints; deadlines, enforcement authority, and recipient obligations must be verified under applicable rules.

### 16.3. Separate Status States

| Status | What Can Be Confirmed |
| --- | --- |
| **Instruction prepared** | Instruction/request drafted |
| **Sent** | Transmitted to configured vendor channel |
| **Acknowledged** | Vendor confirmed receipt |
| **Processing** | Task still executing |
| **Completed claimed** | Vendor reported completion |
| **Verified per agreed scope** | Evidence/reconciliation passed per accepted method |
| **Exception/pending** | Partial gap or pending review |

HTTP 200/202 from an API does not prove **all scoped copies were handled**, especially with async jobs, subprocessors, or backups.

### 16.4. Unexpected Out-of-Scope Deviations

If a vendor is found to have received data **outside assessed scope**:

- Identify which data, individuals, source, timeframe, path, recipients, and copies.
- Restrict ongoing transmission and preserve investigation logs/evidence safely.
- Evaluate incident/privacy breach duties on actual facts without jumping straight to a legal label.
- Coordinate with the vendor to halt reuse, handle excess copies, and provide evidence per responsibilities.
- Fix root causes in serializers, SDKs, webhooks, proxies, or staff practices.
- Review notices, contracts, DPIAs/PIAs, and individual rights if impacted.
- Retest and monitor against recurrence.

Do not merely ask the vendor to “delete this email” while leaving the system transmitting unneeded fields on the next call.

## 17. Change Management: When Must Data Scope Be Re-Reviewed?

### 17.1. Key Triggers

| Change | Why Review Is Needed |
| --- | --- |
| Adding a field to an event/API | May expose new personal data to vendor |
| Upgrading SDK or enabling auto-capture | Real config and payloads may change without app code edits |
| Changing how outputs are used | Operational output repurposed for marketing or decisions |
| Reusing vendor for a new product | Same recipient, different processing scope |
| Adding subprocessors/regions | Alters recipient chain and applicable conditions |
| Changing retention or training policy | Extends duration or onward processing purpose |
| Adding classes/tenants/new groups | Different subjects or impact level |
| Switching batch to real-time | Increases frequency, tracking, and behavioral risk |
| Adding AI/OCR/analytics features | Introduces extraction, inference, derived copies |
| Contract expiry or vendor switch | Requires halting transfers, handoff, return/delete, revocation |
| Discovering excess data/incident | Requires remediation and real reconciliation without waiting for periodic review |

### 17.2. Never Skip Review for “Minor Changes”

A new free-text field lets users enter sensitive details. A new URL pattern may embed learner IDs. A minor SDK update may flip default telemetry.

Review based on **impact to data, purposes, recipients, and rights**—not pull request line count.

### 17.3. Change Gate

A pre-activation gate may require:

1. Purpose and necessity confirmed by owner.
2. Vendor role and processing conditions assessed.
3. Data contract and schema version define explicit allowlists.
4. Privacy notices and rights/choices updated if needed.
5. Onward recipients, locations, retention, and incident workflows defined.
6. Negative tests and runtime egress monitoring show acceptable results.
7. GO / CONDITIONAL GO / NO-GO decision with scope and authority.

`DRAFT` or `PENDING REVIEW` states must never be treated as approval for real data.

## 18. Policy-as-Code: Sample Data Sharing Contract

### 18.1. Illustrative YAML

~~~~yaml
vendor_data_scope:
  id: VENDOR-SCOPE-DEMO-003
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  module: SECURITY_DATA_PROTECTION_PRIVACY
  business_purpose: completion_email_delivery
  provider:
    vendor_ref: approved_vendor_id_pending
    product_ref: transactional_email_api_pending
    role_classification: legal_review_pending
    service_endpoint_ref: reviewed_endpoint_pending
  data_subjects:
    - learners_receiving_approved_completion_notice
  data_fields:
    allow:
      recipient_email:
        type: string
        justification: required_for_delivery
      template_id:
        type: string
        justification: approved_notification_template
      course_title:
        type: string
        justification: display_only_when_approved
      delivery_ref:
        type: string
        justification: minimal_delivery_correlation
    unknown_fields: reject
    prohibited_examples:
      - password_or_secret
      - home_address
      - raw_exam_attempts
      - health_or_support_notes
      - unrestricted_device_identifier
  processing:
    allowed_operations:
      - send_approved_transactional_email
      - return_delivery_status
    independent_marketing_use: prohibited_without_separate_review
    model_training_use: prohibited_without_separate_review
    onward_transfer: subject_to_approved_terms
    subprocessor_register_ref: pending_review
  context:
    allowed_source_service: notification_service
    tenant_scope_check: required
    purpose_state_check: required
    eligible_subject_check: required
    api_credential_scope: minimal_required
  environment:
    production_use: blocked_until_approval
    staging_data: synthetic_only
    location_review: pending
  lifecycle:
    delivery_logs_retention_ref: pending
    retry_queue_retention_ref: pending
    vendor_deletion_support: pending
    termination_return_deletion_plan: pending
  protection:
    field_allowlist_enforced: required
    payload_not_logged_in_full: required
    credentials_never_in_payload: required
    egress_observability: required
  rights_and_incidents:
    rights_coordination_owner: privacy_operations
    security_incident_contact_ref: pending
  review_and_evidence:
    privacy: pending
    security: pending
    business_owner: pending
    vendor_owner: pending
    network_payload_test: pending
    negative_schema_test: pending
    fail_and_retry_test: pending
    vendor_scope_evidence: pending
  release_decision: NO_GO_WITH_REAL_DATA_UNTIL_APPROVED
~~~~

This is an **unapproved hypothetical document**, not a production-ready config. Pending values do not imply consent or approval. Scope labels must map to real system controls and be assessed under applicable conditions.

### 18.2. Contract-to-Control Alignment Table

| Contract Field | Corresponding Config/Control | Required Evidence |
| --- | --- | --- |
| `allowed_source_service` | Integration API identity and permissions | Test blocking other principals |
| allowed fields | Serializer/schema allowlist | Out-of-scope field injection test |
| `tenant_scope_check` | Tenant authorization | Cross-tenant access/sharing test |
| `purpose_state_check` | Activity-based decision and current status | Withdrawal/restriction tests where applicable |
| `egress_observability` | Network traces/metrics/schema versions | Safe logs and schema drift detection |
| `onward_transfer` | Vendor agreement/subprocessor review | Onward recipient records and conditions |
| `retention_ref` | Schedules and lifecycle controls | Deletion/log/retry tests, vendor evidence |
| `rights_coordination_owner` | DSAR workflow | Test cases, per-system and vendor status |
| `release_decision` | Authorized approval | Decision record, scope, residual risk |

### 18.3. A Data Contract Is Not Just YAML

YAML states requirements yet **does not enforce itself**. If a request handler still serializes full objects, a YAML file in Git will not stop excess fields.

Connect contracts to:

- Schema validators.
- Pre-outbound payload filters.
- Endpoint service/token permissions.
- SDK workflows and auto-capture configs.
- CI/CD schema-change checks.
- Runtime egress monitoring and alerting.
- Synthetic tests on error, retry, and batch paths.
- Change, incident, and vendor governance workflows.

## 19. Pre-Outbound Data Scope Enforcement Pseudocode

### 19.1. Event Emission Layer

~~~~python
def prepare_completion_notification(event, vendor_policy):
    # Educational pseudocode; not production code.
    if vendor_policy.status != "APPROVED":
        return {"decision": "DENY", "reason": "POLICY_NOT_APPROVED"}

    if event.purpose_id != vendor_policy.purpose_id:
        return {"decision": "DENY", "reason": "PURPOSE_MISMATCH"}

    if not trusted_enrollment_source.eligible_for_notification(event):
        return {"decision": "DENY", "reason": "INELIGIBLE_SUBJECT_OR_EVENT"}

    if not subject_purpose_state.allowed_now(
        subject_ref=event.learner_ref,
        purpose_id=event.purpose_id,
    ):
        return {"decision": "DENY", "reason": "PURPOSE_STATE_RESTRICTED"}

    # Never serialize the full account/domain object.
    payload = {
        "recipient_email": event.verified_recipient_email,
        "template_id": vendor_policy.approved_template,
        "course_title": event.course_title_for_notice,
        "delivery_ref": opaque_delivery_reference(event.event_ref),
    }

    validated = strict_schema_validator.validate(
        payload,
        vendor_policy.approved_schema,
        reject_unknown_fields=True,
    )
    if not validated.success:
        security_privacy_monitor.signal_schema_mismatch(
            flow_ref=vendor_policy.flow_ref,
            schema_version=vendor_policy.version,
            # Do not log full payloads or secrets into monitoring events.
        )
        return {"decision": "DENY", "reason": "SCHEMA_MISMATCH"}

    return {
        "decision": "ALLOW",
        "flow_ref": vendor_policy.flow_ref,
        "schema_version": vendor_policy.version,
        "payload": payload,
    }
~~~~

### 19.2. Dispatch and Retry Layer

~~~~python
def send_to_approved_vendor(prepared, current_policy):
    # Never call the vendor unless validation returned ALLOW.
    if prepared["decision"] != "ALLOW":
        return "NOT_SENT"

    if not current_policy.is_active:
        return "NOT_SENT"

    if prepared["schema_version"] != current_policy.version:
        return "REVALIDATION_REQUIRED"

    # Before retrying, recheck latest state if condition changes matter.
    if not current_policy.current_subject_and_purpose_state_ok(prepared):
        return "NOT_SENT_CURRENT_STATE_RESTRICTED"

    result = outbound_gateway.send(
        destination=current_policy.approved_destination,
        principal=current_policy.scoped_service_identity,
        body=prepared["payload"],
    )

    minimal_audit.record(
        flow_ref=prepared["flow_ref"],
        schema_version=prepared["schema_version"],
        outcome=result.acknowledgement_state,
    )
    return result.acknowledgement_state
~~~~

**Pseudocode Limitations:**

- Does not fully cover concurrency consistency, state changes between validation and send, credential security, transport, gateway reliability, or vendor receipt followed by network timeout.
- Does not address every law and exception, identity verification, or late-arriving event governance.
- Audit/logs must never duplicate the payload just minimized.
- **Idempotency keys, retries, deduplication, vendor acknowledgements, and reconciliation** must be engineered for real systems.

### 19.3. Never Assume “Hashed Account ID” Equals Anonymous

A persistent hash allows vendors to link events and sometimes infer identity via auxiliary datasets. Pseudonymization can reduce risk, yet **does not turn data into non-personal data** where reasonable linkability remains.

If the purpose does not require persistent user recognition, evaluate **short-lived/purpose-scoped IDs or aggregated data** alongside linkability controls.

## 20. Monitoring and Detecting Scope Drift

### 20.1. What Is Scope Drift?

**Scope drift** occurs when actual data, purposes, recipients, or processing conditions **expand or alter** beyond assessed scope without corresponding review.

Common forms:

- Serializers emit new fields after domain model updates.
- SDKs enable extra auto-capture.
- Developers send raw errors to observability vendors.
- Event buses gain subscribers reading full payloads.
- SFTP exports add sensitive columns.
- AI assistants add RAG context from learner profiles.
- Vendors enable new analytics features or subprocessors.
- Operations staff share files via external email/chat.

### 20.2. KRI, KCI, and KPI Metrics

| Metric | Type | Measurement & Source | Limitation |
| --- | --- | --- | --- |
| **Outbound unknown fields** | KRI | Payloads rejected for out-of-contract fields in scoped flows | Depends on validator coverage |
| **Unreviewed destinations** | KRI | Endpoints, SDKs, or vendors lacking active approval/data flow | Missed if egress monitoring is incomplete |
| **Unexpected personal data classes** | KRI | Confirmed DLP/inspection detections outside scope | Subject to false positives/negatives |
| **Vendor rights tasks pending** | KRI | Rights requests awaiting vendors past assessed thresholds | Distinguish pending from lawful extension |
| **Contract/schema coverage** | KCI | Critical flows with tested contracts/allowlists / total discovered critical flows | Denominator may be incomplete |
| **Approved egress enforcement** | KCI | Flows routed solely via approved gateways / measurable flows | Misses client SDKs if unmonitored |
| **Negative test coverage** | KCI | Flows tested for fields/tenants/purposes/retries / scoped flows | Sandbox tests do not cover all runtime cases |
| **Vendor evidence freshness** | KCI | Vendors with current-cycle evidence / total scoped vendors | Paperwork does not replace payload tests |
| **Data minimization ratio** | KPI/KCI by definition | Fields/copies eliminated vs. justified baseline | High ratio does not validate remaining fields |
| **Review lead time** | KPI | Time from change proposal to assessed decision | Speed alone does not prove good controls |
| **Repeated scope findings** | KRI | Recurring findings with same root cause post-CAPA | Must weigh severity and oversight |

### 20.3. Honest Denominators and Conclusions

“100% of vendors have contracts” does not prove 100% of outbound flows are controlled, because:

- **Shadow integrations** may sit outside the inventory.
- Contracts may omit exact schemas or products actually used.
- Vendors may have multiple sub-services or regions.
- Client SDK or staff flows bypass server gateways.
- Contracts do not prove runtime sends only allowed fields.

A sound report states **scope, discovery methods, period, versions, unverified systems, deviations, and next decisions**.

### 20.4. Protecting Monitoring Evidence

To tell that a payload had an unexpected field, you do not need to store **all mistakenly sent personal data** in shared dashboards. Consider:

- Logging flow ID, schema version, rejected field names, event ID, and time buckets.
- Storing raw samples only with investigation justification and strict controls.
- Restricting audit log access, retention, and searchability.
- Never logging signed URLs, tokens, passwords, or full payloads into alerts.
- Avoiding sending offending data to yet another vendor for “DLP scanning” without vetting that flow.

**Audit records with linkable IDs can still be personal data.** Minimizing telemetry is part of the privacy program.

## 21. Test Matrix: Vendors Receive Only In-Scope Data

Tests should verify more than **vendor API returning success**. Prove transmitted payloads match **the right person, right purpose, right fields, right channel, right timing, and no unexpected copies**.

### 21.1. Synthetic Test Fixtures

Create verifiable fixtures:

- **Learner A:** School 1 tenant, with a valid course completion event.
- **Learner B:** Same tenant, incomplete or ineligible for the event.
- **Learner C:** School 2 tenant to test boundaries.
- **Vendor Email E:** Sandbox supporting success, timeout, delayed ACK.
- **Vendor OCR O:** Sandbox accepting permitted files and files with excess metadata.
- **Vendor Analytics S:** SDK with auto-capture toggled on/off.
- **Vendor AI A:** Mock tool enforcing input/tool limits per sample contract.
- **Event Q:** Stale version, duplicate, or late-arriving queue event.
- **Document F:** Synthetic PDF with transcript page, unrelated page, metadata, and fake attachment.
- **Structured payload P:** Email/template fields plus synthetic PII (`phone`, `home_address`, `support_notes`, scores, `device_id`).
- **Purpose state:** Valid, invalid, pending review, or preference changed where applicable.

Before marking PASS, verify fixtures **actually contain the excess fields being tested**. To verify “phone is never sent,” `phone` must exist on the synthetic domain object and be confirmed absent at the **network boundary**.

### 21.2. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| VEN-01 | Send valid course completion event for Learner A | Only fields in data contract transmitted, to right endpoint |
| VEN-02 | Domain object A includes extra phone/address fields | Serializer strips out-of-scope fields |
| VEN-03 | API input injects `unknown_custom_field` | Schema validator rejects or drops per approved policy; never silently sent |
| VEN-04 | Nested object contains `raw_exam_attempts` | Checked recursively; nested JSON cannot leak |
| VEN-05 | Send data for Learner B lacking valid event | Not transmitted for completion notification |
| VEN-06 | Client sends C's `tenant_ref` with A's token | Server blocks cross-tenant sharing |
| VEN-07 | Notification template contains contextually sensitive course title | Content reviewed and minimized per purpose |
| VEN-08 | Unneeded long-lived user ID attached | Replaced with scoped event ref or excess ID removed |
| VEN-09 | Vendor SDK auto-sends IP/device and URL query with account ID | Live payload detected and handled outside approved scope |
| VEN-10 | Disable SDK auto-capture | Network trace confirms excess data stop transmitting |
| VEN-11 | User changes choice in conditional activity | Runtime syncs; ineligible events not sent |
| VEN-12 | Client goes offline then syncs stale event | Purpose/state/version checked before sending |
| VEN-13 | Production schema differs from staging schema | Mismatch detected; staging tests not claimed to cover production |
| VEN-14 | Service bypasses integration adapter | Egress detection alerts and blocks/assesses per policy |
| VEN-15 | Valid vendor domain with unapproved URL path | Endpoint/method verified, not just domain |
| VEN-16 | Headers/URL contain tokens or user data | No out-of-scope secret/PII leakage; unlogged |
| VEN-17 | Vendor times out after possibly receiving payload | UNKNOWN state, dedup/reconciliation, no blind resend |
| VEN-18 | Retry queue holds old payload with newly prohibited field | Revalidated against current policy before dispatch |
| VEN-19 | Dead Letter Queue and error logs | No full raw PII kept beyond assessed criteria |
| VEN-20 | Enable SDK debug logging | Does not leak request bodies/files to observability vendor |
| VEN-21 | Support agent pastes log with synthetic secret into vendor ticket | Prevention/minimization controls and proper escalation |
| VEN-22 | PDF has out-of-purpose pages/attachments | Not sent raw to OCR unless assessed |
| VEN-23 | Image contains synthetic EXIF/GPS | Metadata detected/stripped per approved method where needed |
| VEN-24 | PDF redacted via visual overlay box | Test detects underlying text layer may still exist |
| VEN-25 | OCR creates full text and preview file | Derived artifacts carry purpose/ACL/retention; not auto-indexed broadly |
| VEN-26 | AI copilot receives ticket containing third-party info | Only approved context sent; never raw full transcript |
| VEN-27 | Prompt injection commands exporting full database | API tools cannot exceed actor/purpose permissions |
| VEN-28 | Vendor receives new inferred score field | Scope/purpose reviewed before release; contract test updated |
| VEN-29 | Vendor changes subprocessor or storage region | Triggers review per applicable terms/law; never ignored |
| VEN-30 | LLM provider changes logging/training configuration | Purpose, retention, and recipients reviewed when material |
| VEN-31 | CSV export contains hidden sheet/metadata | Outbound file inspected for scoped hidden content |
| VEN-32 | SFTP batch accidentally exports entire user table | Row/column scope limits and volume anomaly detection |
| VEN-33 | Webhook subscribed to wrong tenant or consumer | Events not delivered to unauthorized recipients |
| VEN-34 | Vendor emails requesting extra fields | Scope not expanded without change review |
| VEN-35 | Notice states no AI while runtime calls OCR/AI vendor | Discrepancy detected and blocked/escalated |
| VEN-36 | Vendor deletion API returns HTTP 202 | Not marked Verified from ACK alone |
| VEN-37 | Old event replayed for deleted source data | Not re-transmitted against current state |
| VEN-38 | Vendor retains record under valid exception | Scope/conditions restricted; no arbitrary reuse |
| VEN-39 | Vendor contract terminates | New events halted, tokens revoked, scoped return/delete executed |
| VEN-40 | Vendor API token revoked while another integration stays active | All related credentials/accounts/endpoints inventoried |
| VEN-41 | Provider succeeds yet egress audit misses it | Investigate monitor reliability; never assume unshared |
| VEN-42 | Schema validator passes yet network carries new field | Detect post-validation bypass/serializer path |
| VEN-43 | DLP misses handwritten or file-embedded PII | Never treat “not detected” as “absent”; apply risk controls |
| VEN-44 | Fixture contains another eligible learner | Positive test ensures valid flows are not falsely blocked |
| VEN-45 | Multi-month batch backfill | Review time range, volume, and purpose for historical data |
| VEN-46 | Rejected temporary file upload | Not forwarded to scanning/AI vendor or kept indefinitely |
| VEN-47 | OCR vendor returns extra sensitive data | Not placed in general analytics/search tables out of purpose |
| VEN-48 | Purpose restriction changes between queue and send | Recheck state prior to egress |

**Not all 48 cases apply to every project.** Pick cases matching the product, vendor type, and scoped paths; document unsupported, untested, or simulated portions.

### 21.3. Test Acceptance Method

Example for VEN-02:

1. Seed Learner A in fixture with synthetic `phone`, `address`, and `exam_attempts`.
2. Trigger valid email completion event; verify excess values actually exist at **source**.
3. Invoke integration using proper service identity and data contract.
4. Capture outbound network payload with approved test tools—never real user data.
5. Compare against **allowlist including nested keys**, headers, and URLs.
6. Confirm vendor sandbox received only the expected request with zero extra SDK/log requests.
7. Verify retry or fallback paths use the same contract.
8. Record test ID, build, schema version, endpoint, fixture, and conclusion limits.

If “phone wasn't seen” because the fixture never had a phone number, the test proves nothing about filtering.

### 21.4. Positive and Negative Tests Complement Each Other

- **Positive tests:** data required for valid purposes are still transmitted accurately.
- **Negative tests:** out-of-scope data, wrong tenant, wrong purpose, expired tokens, or stale events are blocked.
- **Failure tests:** timeouts, retries, partial success, and backup/restore preserve scope.
- **Change tests:** new fields, SDKs, or vendors trigger review before becoming live flows.

Negative tests without positive tests encourage “blocking everything” and break learner services; positive tests without negative tests miss excess-data leaks.

## 22. BDD/Gherkin for Critical Gates

### 22.1. Transmit Only Approved Fields

~~~~gherkin
Feature: Vendor receives strictly assessed data scope

  Scenario: Course notification excludes excess data
    Given Learner A has a valid course completion event
    And domain object A contains synthetic phone, address, and raw_exam_attempts
    And the data contract permits only recipient_email, template_id, and delivery_ref
    When the notification service prepares and sends the request
    Then the outbound payload contains only permitted fields
    And no nested fields or headers contain excess data
    And the request is bound to the approved purpose and schema version
~~~~

### 22.2. Block Unapproved Purposes

~~~~gherkin
Feature: Scope changes must be assessed

  Scenario: SDK adds a new score field
    Given the analytics flow is approved under schema version 2
    And version 3 adds an unassessed learner_risk_score
    When the service attempts to send a version 3 payload
    Then the control does not silently permit the new field
    And the workflow requires appropriate review
    And audits do not store the individual's score value in general alerts
~~~~

### 22.3. Prevent Retries from Bypassing Current State

~~~~gherkin
Feature: Queued events must respect current scope

  Scenario: Stale event does not transmit after processing is restricted
    Given A's data event entered the queue before the state changed
    And this processing scope must halt under assessed conditions
    When the retry worker processes the stale event
    Then the worker checks current purpose state and policy version
    And does not transmit data outside current scope
    And records the task state for reconciliation
~~~~

### 22.4. Do Not Report Rights Fulfilled on Receipt ACK Alone

~~~~gherkin
Feature: Coordinating rights with recipients

  Scenario: Vendor only acknowledges receipt of request
    Given a valid deletion right applies within the assessed vendor scope
    When the vendor API receives the request and returns acknowledged
    And derived copies remain in processing state
    Then the workflow does not mark verified
    And open items retain an owner and deadline per applicable rules
    And the response to the user does not claim data are deleted everywhere
~~~~

**Gherkin states expectations rather than replacing test execution.** Systems need fixtures, network observation, state checks, vendor sandboxes, and scoped evidence.

## 23. Case Study: Redesigning LMS Data Sharing

### 23.1. Business Context

An LMS engages four vendor categories:

1. **Email Vendor:** sends completion notices.
2. **Analytics Vendor:** measures learning engagement and flow effectiveness.
3. **Document OCR Vendor:** extracts results from scholarship applications.
4. **Support/AI Vendor:** triages and assists with grade-sync errors.

The LMS includes learners, instructors, support staff, multi-tenant school customers, file uploads, and an event pipeline.

Initially Product says: “All vendors signed contracts and have security standards, so just wire up the APIs.”

When payloads are tested with synthetic data:

| Flow | Intended Data | Actual Sandbox Observations |
| --- | --- | --- |
| Email | Recipient address, template | Full user object, course, and support notes |
| Analytics | Completion screen event | Page URL with account ID, persistent device ID, granular click events |
| OCR | Academic result page | Five-page PDF with metadata, ID docs, and third-party data |
| Support AI | Error code, case summary | Full transcript, screenshots, logs with synthetic tokens |

**This is a synthetic case study**, unrelated to any real organization or vendor.

### 23.2. Step 1 — Review Roles and Purposes

For each activity, the team determines:

- Which task does the vendor perform, and does it have independent purposes?
- Which subject categories are covered, including third parties?
- Are data needed at the **field, page, event, or aggregate** level?
- Which legal bases/conditions, notices, choices, and rights apply?
- Which subprocessors, storage regions, support staff, and retention rules exist?
- Can internal tooling or lower-data vendors be used?

Never jump to “every vendor is a processor.” Classify each relationship **by actual activity**.

### 23.3. Step 2 — Convert Requirements into a Matrix

| Flow | Purpose | Proposed Minimal Data | Copies/Flows to Ban or Inspect |
| --- | --- | --- | --- |
| **MAIL-01** | Send completion email | `recipient_email`, template, event ID | Full account, raw scores, support notes |
| **METRIC-02** | Understand flow completion rate | Minimized event, appropriate statistics | URLs with account ID, unneeded auto device tracking |
| **OCR-03** | Extract academic evidence fields | Required page/fields per permitted record | Others' docs, unneeded metadata, full PDF when unnecessary |
| **HELP-04** | Diagnose sync issue | Ticket ID, correlation ID, error code | Tokens, raw logs, full transcripts, other-tenant data |

Assessing “needed” here is an **initial proposal** requiring validation against actual conditions and systems before enabling real learner data.

### 23.4. Step 3 — Enforce Boundaries at Appropriate Points

**Email:** replace `learner.to_dict()` with an explicit serializer, allowlist, and outbound payload validator.

**Analytics:** inspect auto-capture configs, strip IDs from URLs, enable only approved events/purposes, and test offline events and choice states where applicable.

**OCR:** request exact document pages, check hidden files/metadata, and generate minimized copies prior to sending when feasible; govern originals separately if truly required.

**Support AI:** allow only approved AI proxies/tools, transmit minimized error summaries, and enforce actor/tenant/case retrieval bounds; forbid pasting raw tickets into unassessed tools.

### 23.5. Step 4 — Reconcile Network and Lifecycle

The test team:

1. Creates synthetic Learners A/B/C across two tenants.
2. Seeds out-of-scope fields at the source so filtering tests are meaningful.
3. Captures outbound requests across controlled checkpoints, including client SDKs.
4. Exercises error, timeout, retry, and DLQ paths.
5. Checks OCR files for hidden data, ownership, and where extracted text lands.
6. Reconciles vendor sandbox against expected schemas and processing terms.
7. Tests deletion/rectification/restriction within the assessed synthetic scope.
8. Inspects derived data, search, support transcripts, backups, and subprocessors using applicable methods.
9. Records conclusions **within tested scope**, avoiding over-generalizing to all activities.

### 23.6. Findings and CAPA

| Finding | Potential Impact | Action | Owner | Closure Criteria |
| --- | --- | --- | --- | --- |
| **F-01** Email receives full user object | Vendor receives unneeded grades and support notes | Schema allowlist; stop sending domain object | Notification + Privacy | Positive/negative network tests pass |
| **F-02** SDK sends URLs with user IDs | Links learning activity to IDs beyond purpose | Disable auto-capture; sanitize URLs and IDs | Client + Analytics | Traces across flows, errors, offline pass |
| **F-03** OCR receives excess files | Sensitive/third-party data sent to recipient | Restrict files, pages, and processed copies | Document pipeline + Vendor | Hidden test data excluded from scope |
| **F-04** AI receives transcripts and tokens | External party receives secrets/excess PII | Block tool; route via approved proxy; redact | Support + Security | Egress and AI tool negative tests pass |
| **F-05** Deletion ACK treated as verified | Users receive inaccurate status | Layer status states and reconcile | Rights operations + Vendor | Test case yields scoped evidence |
| **F-06** DPA mismatches runtime | Hard to prove conditions and accountability | Review roles/instructions and new purposes | Legal/Privacy + Procurement | Terms and contracts match approved flows |

### 23.7. Illustrative Release Decision

For **Email sending full profiles** and **AI receiving tokens/raw tickets** out of scope, the team issues **NO-GO for new integrations receiving real data** until excess flows are blocked and fully assessed.

For essential features operating safely within a **smaller data scope**, a scoped deployment can be assessed after verification. You need not shut down every product or vendor for a finding isolated to one integration, yet never continue a non-compliant flow merely because a contract is signed.

A decision record should specify:

- Permitted/restricted flows and environments.
- Assessed policy/DPA/schema versions and legal conditions.
- Evidence from network/validators, test cases, and vendors.
- Open findings, owners, impact levels, and remediations.
- Unverified items and conclusion limits.
- Re-review triggers: new fields, SDK versions, vendors/subprocessors, AI features, or purposes.

### 23.8. Case Study Takeaways

**A security-sound vendor does not guarantee a privacy-compliant sharing flow.** Privacy asks **whether sending those data serves this purpose**, **how individuals know and exercise rights**, **whether the recipient reuses, keeps, or forwards data**, and then **verifies in practice**.

## 24. Common Misconceptions

**“We have a vendor contract, so we can send any data.”**  
No. Contracts must reflect actual purposes and scope; processing conditions must satisfy applicable law.

**“The vendor says it uses data to improve the service, so it's the same purpose.”**  
Do not assume. Assess secondary use, who decides the purpose, legal conditions, and transparency.

**“Dropping names and emails is enough.”**  
No. Device IDs, URLs, account IDs, behavioral events, file contents, and inferred scores can still identify individuals.

**“Hashing the account ID completely anonymizes the data.”**  
No. Deterministic hashes remain linkable and sometimes re-identifiable.

**“The vendor only needs email to send mail; IPs don't matter.”**  
Connection info and metadata must also be assessed for linkability, roles, and actual purposes.

**“An SDK sends nothing if developers don't call analytics APIs.”**  
Not assured. Auto-capture, crash logs, and background telemetry must be verified via network/config inspection.

**“DLP found no PII, so there is no PII.”**  
No. Tools have false negatives, especially in files, languages, hidden content, and context.

**“A processor receiving files may train AI on them.”**  
Not automatic. Model training/evaluation may constitute a separate purpose and scope.

**“Domain allowlisting is enough.”**  
It only bounds endpoints partially; it does not control fields, operations, or necessity.

**“One vendor has one role and one scope.”**  
Not necessarily. Classify by activity, product, and relationship.

**“Subprocessors don't matter since we don't send to them directly.”**  
Processing chains and onward transfers introduce duties and risks requiring review.

**“Encrypted data sent outside are no longer personal data.”**  
Not automatically true. Check linkability, decryption rights, metadata, and applicable law.

**“API 200 means the vendor finished deleting.”**  
No. Distinguish receipt, processing, confirmation, and scoped verification.

**“Just update the privacy notice when adding fields.”**  
Notice does not replace data minimization, purpose controls, or processing conditions.

**“No incidents means our scope is accurate.”**  
No. The system may simply lack egress or SDK inspection.

**“When the contract expires, data disappear with login access.”**  
No. Payloads, logs, queues, backups, and derived artifacts have separate lifecycles.

**“Aggregated data can never identify anyone.”**  
Not absolute, particularly with small cohorts, rare filters, or external dataset joins.

**“If a data flow was valid when created, retrying later is also valid.”**  
No. Purpose states, rights, and schemas can change between event creation and retry.

## 25. Practical Exercise

An LMS plans to use:

- **MAIL** vendor for sending certificates.
- **METRICS** vendor for experience analytics.
- **OCR** vendor for extracting scholarship document data.
- **AI-SUPPORT** vendor for assisting staff with tickets.

In the initial design:

1. MAIL receives the full learner object for template convenience.
2. METRICS SDK auto-captures page URLs, device IDs, and clicks.
3. OCR receives full original PDFs with unrelated pages.
4. AI-SUPPORT receives full transcripts, screenshots, and logs.
5. A generic DPA states “parties comply with appropriate security.”
6. No subprocessor list, storage location, retention, or deletion support exists.
7. Upgrading to a new SDK version skips privacy review because the vendor name stays unchanged.
8. Learners change preferences yet stale offline events still flush afterward.
9. Vendor deletion API returns HTTP 202 and the ticket is marked CLOSED.
10. An assessment report claims “100% vendors compliant” because all have contracts.

### Tasks

1. Build a **minimal data table** per vendor: purpose, subjects, allowed fields, forbidden examples, expected outputs, and retention to vet.
2. Explain what must be verified to classify **each vendor's role**, rather than guessing from product category.
3. List at least **ten data-leakage paths** beyond the primary API, such as client SDKs, logs, retry/DLQ, support, thumbnails, hidden file layers, and subprocessors.
4. Design a **default-deny data contract** for MAIL with field allowlists and unknown/nested field handling.
5. For METRICS, propose tests for **auto-capture, URLs with account IDs, preference states, offline events, and SDK upgrades**.
6. For OCR, describe how to limit third-party data and metadata without destroying originals potentially needed as evidence.
7. For AI-SUPPORT, establish **rules bounding context, tool access, logging, and training purposes**, preventing pasting raw tickets into unvetted tools.
8. Draw a data flow from the LMS to a vendor and at least two **hypothetical onward recipients**; note what must be verified rather than treating the illustration as fact.
9. Design **three negative tests** detecting excess fields, cross-tenant leaks, and retries after purpose state changes.
10. Design **two positive tests** proving needed data flow properly and vendors return expected results.
11. Write a workflow for a valid deletion request where the vendor only ACKs, with derived data and backups; distinguish **sent, acknowledged, completed claimed, verified**.
12. Propose **three KRIs and three KCIs** with denominators, sources, owners, and action thresholds.
13. Write a **finding** for MAIL receiving the learner object, including criteria, condition, evidence, root cause, learner impact, owner, and closure criteria.
14. Propose a **scoped release decision**, specifying which flows are NO-GO with real data and conditions to reopen.
15. List fields suitable for the **assessment's own audit record** without duplicating unnecessary PII.

<details>
<summary>Reference Guidance</summary>

- MAIL typically needs only recipient address/template/necessary variables; METRICS requires vetting each event, ID, auto-capture, and aggregation; OCR requires limiting pages/metadata when feasible; AI-SUPPORT should use minimized diagnostics with server-enforced tool permissions.
- Roles cannot be deduced from vendor type alone. Determine who decides essential purposes and means, whether data are processed on instructions or independently, and applicable law.
- Contracts need field allowlists, schemas/versions, permitted endpoints, tenant/purpose states, default deny, and negative tests; domain allowlists alone are insufficient.
- Additional paths to inspect: SDKs, client caches, query parameters, error logs, DLQs, SFTP exports, support tickets, AI prompts, embeddings, PDF comments/attachments, subprocessors, and backups.
- To test excess fields, seed synthetic `phone`/`address`/`exam_attempts` on domain objects, then observe **outbound requests**, not just the vendor dashboard.
- HTTP 202 indicates receipt, not proof of deletion. Coordinate scoped copies and document pending items or valid exceptions.
- NO-GO decisions should target flows sending real data out of scope or lacking mandatory conditions; other systems are assessed separately.
- A KRI could be count of unexpected outbound fields; a KCI could be % of flows with validated schemas and negative tests—always accompanied by denominator and undiscovered scope caveats.

</details>

## 26. Checklist for Defining and Enforcing Vendor Data Scope

### A. Purpose and Role Identification

- [ ] Each vendor activity has an assessed **purpose**, owner, and necessity justification.
- [ ] Party roles analyzed by actual activity, not merely “processor/vendor” labels.
- [ ] Subject categories, third parties, and inferable data examined.
- [ ] Every field/page/event justified; lower-data options evaluated where feasible.
- [ ] Processing conditions/legal bases, transparency, choices, and rights determined under applicable law.
- [ ] PIA/DPIA or supplementary review checked where risk, change, or statutory duties require.

### B. Flow Mapping and Scope

- [ ] Vendor registry lists exact legal entities/services, endpoints, accounts, and subprocessors where relevant.
- [ ] Data flow matrix covers subjects, purposes, fields, sources, channels, frequency, and processing locations.
- [ ] Auto-SDKs, webhooks, telemetry, network metadata, and client-side egress inspected.
- [ ] Hidden file data, OCR, transcripts, AI prompts/outputs, embeddings, and derived data inventoried where relevant.
- [ ] Error paths, retries, queues/DLQs, debug logs, support tickets, and exports checked.
- [ ] Able to distinguish **permitted data** from **actually received data**.

### C. Terms and Onward Recipients

- [ ] Contracts/instructions reflect purposes, data, accountability, and usage boundaries.
- [ ] Subprocessor, onward transfer, region, and service-change conditions reviewed.
- [ ] Incident handling, rights assistance, and appropriate evidence duties specified.
- [ ] Retention/return/deletion defined for payloads, logs, caches, derived data, backups, and support records where relevant.
- [ ] Security certifications or encryption not assumed to replace scope checks.
- [ ] Legal/geographic conditions verified per applicable rules without forcing one jurisdiction's law everywhere.

### D. Enforcement and Monitoring

- [ ] Default-deny allowlists/schema contracts implemented, including nested fields.
- [ ] Data minimized at **source or adapter**, never serializing full domain objects.
- [ ] Service credentials, endpoints, tenants, purposes, and environments scoped.
- [ ] Controls detect or block direct egress bypassing integration gateways.
- [ ] Schema drift, SDK updates, and new vendor features trigger review and testing.
- [ ] DLP used as a supporting measure without treating negatives as absolute assurance.
- [ ] Audits/alerts log only inspection metadata, avoiding full payloads or secrets by default.

### E. Rights, Lifecycle, and Reconciliation

- [ ] Individual rights and preferences properly govern runtime behavior per conditions.
- [ ] Vendor rights workflows distinguish sent, acknowledged, completed claimed, and verified.
- [ ] Stale events, retries, and restores do not resend data outside current scope.
- [ ] Upon contract end, new sends stop, tokens/access revoke, and legacy copies have a handling plan.
- [ ] Unverified data/vendors/subprocessors carry assigned owners, risks, and follow-up actions.
- [ ] Scope deviations handled via incident/privacy assessments rather than patching serializers while ignoring already-received copies.

### F. Testing and Approval

- [ ] Fixtures include synthetic excess data **present at source** to test filtering.
- [ ] Positive tests verify valid payloads; negative tests cover excess fields, scope, tenants, SDKs, retries.
- [ ] Tests cover timeouts, errors, delayed vendor ACKs, and DLQs where relevant.
- [ ] Network evidence verifies **live payloads/metadata**, not just responses or vendor dashboards.
- [ ] Sandbox/mock assumptions and observation limits explicitly documented.
- [ ] Findings include criteria, condition, impact, owner, CAPA, and acceptance evidence.
- [ ] GO / CONDITIONAL GO / NO-GO / REVIEW REQUIRED decisions specify scope, approver, conditions, and residual risk.
- [ ] Changes in purpose, fields, SDKs, vendors, subprocessors, AI/OCR, locations, or retention trigger re-assessment.

## 27. Key Terms

| Term | Brief Meaning |
| --- | --- |
| **Vendor / supplier** | Provider of a product/service; does not automatically determine data processing legal role |
| **Processor** | Party processing data on behalf of the decision-maker under applicable conditions/instructions |
| **Controller** | Party determining essential purposes and means under the relevant legal framework |
| **Third party / independent recipient** | Recipient that may hold independent responsibilities/purposes depending on activity |
| **Subprocessor** | Downstream processor engaged in the processing chain under conditions |
| **Onward transfer** | Transferring or granting data access onward to another party |
| **Data scope** | Bounded set of data, data subjects, purposes, channels, recipients, and conditions |
| **Purpose limitation** | Prohibiting use beyond defined/appropriate purposes and conditions |
| **Data minimization** | Collecting, using, copying, sharing, and keeping only necessary/appropriate data |
| **Data flow / lineage** | Path and provenance of data across systems, copies, and recipients |
| **Data contract** | Technical specification of fields, schemas, events, conditions, and duties between systems |
| **Allowlist / default deny** | Permitting only explicitly authorized data/fields/destinations |
| **Egress** | Data or connections exiting system boundaries |
| **Outbound gateway** | Enforcement/monitoring point for outbound data flows |
| **SDK auto-capture** | Automatic event/metadata collection triggered by an SDK |
| **PII / personal data** | Information relating to an identifiable individual under applicable rules |
| **Pseudonymization** | Reducing direct identifiers while data remain linkable |
| **Re-identification** | Linking data to identify individuals again |
| **DLP** | Sensitive data detection/restriction, carrying error rates and limits |
| **OCR** | Text extraction from files/images, capable of creating new derived data |
| **RAG / embedding** | Document retrieval and vector representations still requiring access and lifecycle controls |
| **Retry/DLQ** | Reprocessing and error-queue mechanisms that may retain or resend stale payloads |
| **Scope drift** | Actual data or processing expanding beyond assessed scope |
| **DPA** | Data processing agreement defining duties and instructions where needed |
| **Data subject rights** | Individual rights over data as provided by applicable law |
| **Data resurrection** | Deleted/restricted/updated data reappearing from queues, caches, or backups |
| **KRI/KCI/KPI** | Key Risk / Control Effectiveness / Performance Indicator |
| **CAPA** | Corrective and Preventive Actions addressing root causes |
| **Evidence scope** | Exact boundary that test results or evidence actually prove |

**Takeaway:** third-party governance does not stop at **“which vendors signed a contract?”** It must answer **“what do they truly need to receive, what are they allowed to receive and do, what was actually transmitted, who receives it onward, how long is it kept, how are individual rights executed, and where is the verification evidence?”** Focus on **clear purposes, minimal data, enforceable technical boundaries, reconcilable lifecycles, and remediated drift**.

### Reference Guidance

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — managing privacy risk across data collection, use, sharing, and governance.
- [NIST Privacy Framework Resource Repository](https://www.nist.gov/privacy-framework/privacy-framework-resource-repository) — supporting materials for mapping activities and controls.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — API risks such as object-level authorization, data exposure, and integrations.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — limiting sensitive data in logs and verification.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — resource authorization, least privilege, and context checks.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — controlling file intake, formats, and file risks.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — reference for principles, rights, accountability, and controller–processor relationships where applicable.

> **Application Note:** this lesson provides governance and engineering guidance on vendor data scope; it is **not legal advice, a binding DPA, or certification of real-world compliance**. Party roles, processing conditions/legal bases, required data levels, recipients, retention, rights, transfers, and exceptions depend on law, contracts, data types, and actual operations. A YAML policy, vendor certificate, or passing sandbox test **does not prove all payloads, subprocessors, and copies are fully controlled**.
