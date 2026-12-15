# Processing activity

## Learning objectives

After completing this lesson, learners will be able to:

- Explain **processing activity** and distinguish it from processing purpose, technical operation, business process, dataset, and storage system.
- Define the boundaries of a processing activity from collection through use, sharing, retention, and deletion; recognize when to split into separate activities.
- Create a processing activity record with **owner, clear purpose, data categories, data subjects, sources, recipients, access permissions, retention duration, and safeguards**.
- Link activities to data classification, minimization, purpose limitation, masking, logs, backups, test data, derived data, and AI flows.
- Evaluate purpose changes, test out-of-scope processing behaviors, and maintain evidenced records.

This content belongs to the **Processing Purposes** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The focus goes beyond naming processes: each processing activity must be concrete enough for the organization to explain **why data is necessary, who is permitted to do what with it, and when processing must end**.

## 1. What is a processing activity?

A **processing activity** is an operation or group of data processing operations with a **defined purpose and scope**, carried out by one or more actors/systems within a workflow. Operations can include collecting, recording, organizing, storing, modifying, retrieving, using, sharing, combining, restricting, erasing, or destroying data.

For example, "verifying a contract information change request" is an activity. To execute this activity, the system may receive documents, run image OCR, verify details, store verification outcomes, let assigned staff view cases, and delete documents per policy. Distinct technical steps can still belong to the **same activity** if they serve the same purpose, share a controllable scope, and follow a unified lifecycle.

**Purpose** answers *"Why process?"*; **processing activity** answers *"Which concrete processing operations are performed for that purpose, with which data and parties?"*

| Concept | Core question | Example |
| --- | --- | --- |
| Processing purpose | Why is processing needed? | Verify contract change requests |
| Processing activity | What data is processed, how, by whom, and when does it end? | Intake and verify request dossiers |
| Processing operation | What is a single technical step? | OCR scanned page, verify name, store result |
| Business process | What overall work creates value? | After-sales customer care |
| Data asset | Where does data reside and what type is it? | Scan files, ticket table, OCR records |
| Egress point | Where does data leave control boundaries? | Request to OCR service; export API |
| Processor | Who processes data on behalf of the purpose-setter, where that role applies? | SaaS vendor operating ticketing under instructions |

One system does not equal one activity: the same CRM platform may handle support tickets, send transaction alerts, and perform marketing analytics. Those three activities carry **different purposes, required data, recipients, and retention periods**, so they should be assessed separately even when sharing a database.

Conversely, one activity can span multiple systems: app → queue → OCR service → ticket store → support tool. Hence, simply listing databases or application names is insufficient to govern processing scope.

## 2. Why is an activity an important unit of data governance?

When data is described broadly as "customer profile," an organization struggles to explain why each field is collected, who has read rights, where data may travel, and until when it is kept. A concrete activity enables setting context-specific constraints.

For example, the same email address may be used across different activities:

- **Send order confirmation:** requires email and minimal transaction details.
- **Handle support requests:** requires email for ticket contact or account identification in an appropriate workflow.
- **Send advertising:** a different purpose requiring independent assessment of authorization and applicable conditions; do not infer it merely because the system holds the email.
- **Retain transaction evidence:** may require a different dataset and retention period than notification purposes, based on identified policies/obligations.

Separating activities helps govern three related principles:

1. **Purpose limitation:** data is used within defined purposes and permitted activities; changing or adding purposes requires assessment.
2. **Data minimization:** collect, transfer, and display only data needed for the task; do not equate "the system has data" with "the activity may use all of it."
3. **Storage limitation / retention:** retain data per approved durations/conditions matching the purpose and applicable obligations; maintain mechanisms to handle data once the purpose ends.

Recording an activity in an inventory **does not prove it is valid**. Verify bases, authority, notices, and specific requirements under applicable policies and laws. Some legal frameworks define legal bases for processing personal data; basis types, conditions, and supporting documentation must be assessed under the relevant rules rather than filling in "consent" for every activity by default.

## 3. How to define the boundaries of an activity

Describe an activity by a **verifiable business purpose**, then identify inputs, primary operations, outputs, and end points.

### Start from the business outcome

Good activity names typically follow **verb + object + purpose/context**:

| Unclear name | Clearer name | Why is it better? |
| --- | --- | --- |
| "Customer data" | "Verify identity for contract update requests" | States action and purpose |
| "Marketing database" | "Send product information to eligible recipients" | Enables checking recipients, data types, and usage conditions |
| "Cloud storage" | "Store support attachments during ticket resolution" | Has start/end points and specific assets |
| "Analytics" | "Aggregate login error counts to improve service quality" | Suggests minimum data level required |
| "AI processing" | "Summarize tickets to assist assigned staff" | Specifies purpose and accessible group |

**Split** activities when the new purpose is substantially independent, recipients change, data types/sensitivity change significantly, authorization bases differ, or separate retention/enforcement conditions require dedicated governance.

**Do not necessarily split** every API call or OCR step into an independent legal activity if they merely support an existing purpose. However, technical inventories must still link every operation and data flow cleanly to its parent activity so no data path is missed.

### Six boundaries to clarify

1. **Purpose boundary:** describe what is done and what is excluded.
2. **Data subject boundary:** customers, employees, applicants, partners, trial users, etc.
3. **Data category boundary:** identifiers, transactions, ticket contents, financial data, access secrets, etc.
4. **Organizational and technical boundary:** operating teams/people, controller/processor where applicable, systems, and recipients.
5. **Action boundary:** view, edit, verify, share, export, use for AI, log, delete.
6. **Temporal boundary:** start conditions, completion events, retention, exceptions, and deletion/return.

A concise, verifiable description usually beats a list of hundreds of disconnected operations where no one owns the final purpose.

## 4. Lifecycle of a processing activity

```mermaid
flowchart TD
    P["Purpose and accountable owner"] --> A["Identify minimum data and permitted conditions"]
    A --> C["Collect or receive from identified source"]
    C --> O["Process: check, transform, match, use"]
    O --> X["Return output / share within approved scope"]
    O --> D["Derived data: logs, cache, OCR, reports"]
    X --> R["Retain per policy and valid need"]
    D --> R
    R --> E{"Purpose complete or expired?"}
    E -- "No" --> V["Review permissions, purpose, and data"]
    V --> O
    E -- "Yes" --> Z["Delete / anonymize / keep valid exceptions"]
    Z --> Q["Record evidence and update inventory"]
```

At every step, two questions must always be answered: **is this data still necessary for the approved purpose?** and **is the current subject/system authorized to perform this action?**

An activity may finish operationally yet still be barred from deleting certain data because another retention obligation applies. In that case, document the active purpose/obligation, restrict usage rights, and note the next review/action date. Do not cite "might be useful" to retain indefinitely.

## 5. Recommended fields in a processing activity record

Records can live in a data catalog, privacy governance tool, or metadata system. They must link to the data inventory, data map, access controls, processor contracts, and retention policies.

| Metadata group | Suggested fields | Meaning |
| --- | --- | --- |
| Identification | `activity_id`, `name`, `status`, `description` | Uniquely identifies the activity, preventing duplicates |
| Accountability | `business_owner`, `technical_owner`, `controller_role`, `processors` | Who sets purpose, operates, approves, and handles issues |
| Purpose | `purpose`, `expected_outcome`, `prohibited_reuses` | What is permitted and usage limits |
| Authorization conditions | `legal_or_policy_assessment_ref`, `notice_ref`, `approval_ref` | Reference to assessment outcomes under applicable policies/regulations |
| Subjects | `data_subject_categories`, `source_population` | Relevant groups of individuals/organizations |
| Data | `data_categories`, `required_fields`, `classification` | Required data types and volume, risk label |
| Sources and systems | `source_systems`, `operations`, `destinations` | Where data is read/written/exported |
| Sharing | `recipient_categories`, `processors`, `subprocessors`, `locations` | Who receives data, where, and within what scope |
| Controls | `access_policy_ref`, `masking_rules`, `security_controls` | Limits on permissions, fields, and actions |
| Lifecycle | `retention_policy_ref`, `end_trigger`, `deletion_path` | When the activity ends; which data needs handling |
| Traceability | `version`, `last_reviewed`, `evidence_refs`, `change_ticket` | Explains decisions and manages change |

Activity **`status`** values such as `DRAFT`, `UNDER_REVIEW`, `ACTIVE`, `SUSPENDED`, and `RETIRED` are governance states, not sensitivity labels. **`classification`** values like `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` represent data classification under an illustrative policy; they do not replace purpose and authorization checks.

Do not put original documents, ID numbers, passwords, API keys, or real personal data into inventory records. Store only **data categories, asset references, and authorized evidence links**.

### Distinguishing activity records from operation logs

A record stating "we perform dossier verification" is **governance metadata**. An audit line stating "user U viewed case C at time T" is an **execution log**. Both link via `activity_id` and `policy_version`, yet carry different permissions, purposes, and retentions. Never place sensitive payloads into audit logs to prove an activity exists.

## 6. YAML example: verifying contract change requests

The example below uses **synthetic** system names and values; it does not define a legally binding policy and contains no real personal data:

```yaml
activity_id: ACT-IDENTITY-VERIFICATION-01
name: verify-contract-change-request
status: UNDER_REVIEW

owner:
  business_team: customer-support
  technical_team: support-platform
  privacy_contact_role: data-governance

purpose:
  statement: "verify-customer-request"
  expected_result: "verification_status"
  prohibited_reuses:
    - advertising
    - general_model_training
    - unrelated_employee_monitoring

authorization:
  legal_or_policy_assessment_ref: "ASSESSMENT-TO-BE-CONFIRMED"
  privacy_notice_ref: "NOTICE-TO-BE-CONFIRMED"
  purpose_change_requires_review: true

data_subject_categories: [customers]
data:
  categories:
    - case_identifier
    - identity_document_image
    - extracted_identity_text
    - verification_status
  required_for_processing:
    - case_identifier
    - identity_document_fields_needed_for_verification
  classification: RESTRICTED

sources:
  - support-portal
systems:
  - ticket-service
  - encrypted-attachment-storage
  - ocr-service
  - classification-service
outputs:
  - verification_status
  - case_decision

recipients:
  internal_roles:
    - assigned_case_agent
    - authorized_identity_reviewer
  external_processors:
    - approved_ocr_processor
  external_subprocessors: "must_be_verified"
  processing_locations: "must_be_verified"

access:
  action_policy_ref: "support-case-access-policy"
  original_document_export: approval_required
  masked_view_default: true

retention:
  policy_ref: "identity-verification-retention"
  end_trigger: "case_resolution_subject_to_policy"
  deletion_scope:
    - attachment
    - ocr_text
    - intermediate_files
    - derived_index
    - cache
    - backup_per_policy

controls:
  log_document_payload: false
  use_synthetic_test_data: true
  keep_audit_metadata_only: true

review:
  owner: data-governance
  evidence_status: PENDING
```

**Meaning of `UNDER_REVIEW` and `PENDING`:** an activity is not ready for deployment merely because all fields are filled out. Purpose, authorization conditions, recipients, truly necessary data, processing locations, and retention must be verified. `must_be_verified` is not an approval state, and `policy_ref` is only a pointer—it does not establish a concrete duration by itself.

Notably, `classification: RESTRICTED` reflects the **most sensitive data in the activity**, while aggregated outputs or content-reduced statuses may carry their own label after assessment. Do not downgrade the original scan's label simply because `verification_status` is less sensitive.

## 7. Linking processing activities to the data map

One activity spans multiple flows: data ingestion, internal processing, outbound transfer to recipients, derivative creation, and termination. Link every flow to an `activity_id` and a verified purpose.

```mermaid
flowchart LR
  CU["Customer"] -->|Create ticket| API["Support Portal"]
  API -->|Image / minimal metadata| STORE["Attachment Store"]
  STORE -->|Conditional| OCR["OCR Processor"]
  OCR -->|Text| WORK["Verification Service"]
  WORK -->|Status| TICKET["Processing Ticket"]
  TICKET -->|Masked view| AGENT["Assigned Staff"]
  WORK -->|Minimal outcome| OUT["Valid Recipient"]
  API -. "Audit metadata" .-> LOG["Data-reduced Logs"]
  WORK -. "Audit metadata" .-> LOG
  STORE -. "Policy-based backup" .-> BACKUP["Backup Store"]
  TICKET --> END["Policy-based retention and deletion"]
  STORE --> END
  OCR --> END
  LOG --> END
  BACKUP --> END
```

In the diagram, a single activity has many processing points. Record at minimum:

- **Data source:** which ticket the customer uploaded files for, and which form collected it?
- **Processor/recipient:** what data does the OCR service receive, are there subprocessors, are there secondary purposes?
- **Derived data:** where are OCR text, thumbnails, summaries, caches, logs, and backups created?
- **Egress points:** masked views to agents, status to partners, or raw file downloads under which permissions?
- **Termination:** when the ticket closes, which data is deleted, and which must still be kept under identified obligations and how is it controlled?

For multi-purpose activities, avoid a single arrow "customer data → data lake" covering every process. Record purpose, field groups, and recipient types **for each flow** to audit minimization and conflicting controls.

## 8. Data classification by processing activity

**Classification** answers what protection level data requires; **processing activity** adds why and in what context data is used. A file labeled `CONFIDENTIAL` does not automatically authorize all activities involving users with matching clearance to read it.

Illustrative label policy example:

| Label | Example data in activity | Controls to consider |
| --- | --- | --- |
| `PUBLIC` | Guidelines approved for publication | Release version, integrity, edit permissions |
| `INTERNAL` | Ticket processing status lacking high-sensitivity info | Internal rights, tenant/case relationship |
| `CONFIDENTIAL` | Unpublished contract terms, sensitive internal correspondence | Restrict to assigned staff, egress channels, logs |
| `RESTRICTED` | ID document files, secrets, high-impact records | Strict access conditions, masking/redaction, export limits |

Depending on organizational policy, an activity may handle multiple labels and require controls at the **field, document, or record** level rather than assigning one label to every output. When a bundle mixes sensitivity levels and cannot be separated, protect the bundle at the highest sensitivity level accessible to the recipient.

An activity must also record **actors permitted to perform actions**, such as reading status, viewing masked versions, approving decisions, exporting files, external sharing, deleting, or restoring. Labels and usernames alone are insufficient: decisions must consider role, tenant, case relationship, purpose, action, and session conditions.

## 9. Purpose limitation: detecting and handling purpose changes

Suppose ID files were collected to verify contract changes. Later, a team wants to use the images and OCR text to **train a general document recognition model**. That is a new purpose and may require a separate processing activity; you cannot claim "it is still the same dataset" to bypass evaluation.

Questions to resolve before enabling a new use:

1. What is the new purpose, how does it relate to the original purpose, and do applicable policies/laws permit it?
2. Which data is **genuinely necessary**? Can synthetic or fake data replace real images?
3. Who determines the new purpose, who processes, and who receives data? Do party roles change?
4. How were affected individuals informed? Are there requirements regarding authorization bases, choices, or extra constraints?
5. How will labels, permissions, retention, copies, logs, model artifacts, and deletion mechanisms change?
6. Who holds approval authority and what evidence must be stored before deployment?

Do not treat a purpose sent in a client request (`purpose: analytics`) as proof of authorization. Purposes should be bound to **workflows and approval records** managed by the governance system and checked at enforcement points.

### Purpose acceptance matrix (illustrative)

| Source data | Receiving activity | Initial assessment | Action |
| --- | --- | --- | --- |
| Order confirmation email | Send transactional notifications | May align with defined purpose | Check recipients, content, retention |
| Order-flow email | Send advertising | Different purpose | Require separate evaluation of authorization conditions |
| Verification ID image | Store data-reduced verification status | May be needed for original process | Retain only necessary fields/status |
| Verification ID image | General AI training | New purpose, high-risk data | Do not deploy until fully assessed/approved |
| Application error logs | Stability analysis | May have valid operational purpose | Strip surplus tokens/payloads, restrict access |
| Logs containing customer data | Export to unapproved testing tool | Out of reviewed scope | Block flow and handle any already-sent data |

Conclusions depend on actual circumstances and applicable rules; this table does not declare any specific legal basis automatically valid.

## 10. Data minimization at every step of the activity

Minimization does not stop when the customer fills out a form. Each operation must avoid carrying surplus data to the next step:

| Step | Minimization question | Illustrative measure |
| --- | --- | --- |
| Collection | Are all fields on the form needed? | Reduce inputs, separate optional fields, avoid unneeded file uploads |
| Storage | Must raw files and derived copies coexist? | Minimize copies/temp files, classify and restrict permissions |
| Processing / OCR | Must the entire document go to the processor? | Crop required regions when feasible; limit actions and purpose |
| Display | Which part does the user need to view? | Field allowlists, role-based masking, avoid returning raw data and hiding in frontend |
| Sharing / export | Does the recipient need detailed lists or just outcomes? | Send only statuses or aggregates; redact exports |
| Monitoring | Is logging request bodies or secrets needed? | Audit metadata, log sanitizers, source-level filtering |
| Analytics / AI | Is real data needed or can it be synthetic? | Appropriate synthetic/anonymized data; check re-identification risk |
| Testing | Is production data genuinely required? | Prefer fake/synthetic data, separate permissions |
| Termination | Which copies must be deleted or restricted? | Link sources, caches, indexes, backups, vendors/subprocessors |

**Masking** typically obscures data at display time while raw values may remain stored; **redaction** removes content from shared copies when properly executed. **Pseudonymization** replaces direct identifiers with pseudonyms without automatically rendering data anonymous. **Anonymization** should be claimed only after thoroughly assessing re-identification risk in the applicable context.

An activity should transfer raw data to a processor only when **genuinely necessary** for an approved operation. For instance, OCR cannot read an image whose target text is completely blacked out, yet pages/regions, purpose, processing location, and retention time can still be bounded.

## 11. Retention and deletion by processing activity

An activity must have a clear **termination event**. For instance, verification completes when the request is resolved or closed per workflow. Yet deletion timing may also depend on archiving requirements, disputes, audits, or valid exceptions. Such bases must be documented separately rather than keeping all data "just in case."

A retention record should capture:

- **Trigger event:** ticket closure, transaction completion, contract expiration, or a clearly defined milestone.
- **Data definition:** raw files, OCR copies, processing results, audits, logs, snapshots, caches, indexes, and backups.
- **Duration/conditions:** reference approved policy; never infer a generic day count from a label.
- **Accountable parties:** who operates deletion/return, who confirms completion, who handles exceptions?
- **Data paths:** which recipients and processors/subprocessors must coordinate upon deletion.
- **Evidence:** payload-free operation logs, task statuses, recipient confirmations, and documented backup constraints if any.

### Deletion across the data graph

```text
ACT-IDENTITY-VERIFICATION-01
  ├── original attachment
  ├── OCR text / temp files
  ├── thumbnail / preview
  ├── search index / chunks / embeddings
  ├── cache / transcript / summary
  ├── logs / queues / dead-letter
  └── backups / processor copies

Purpose ends -> apply retention and handling requests
-> verify data/copies per scope, exceptions, and applicable obligations
```

Do not mark "fully deleted" merely because a row disappears from the UI. Where backups rotate on separate cycles, record the exact scope of completed deletion and how validly retained data is controlled.

## 12. Activities involving processors and AI tools

One activity may involve controllers, processors, subprocessors, or independent recipients depending on who determines purposes. Inventories must record roles **per activity**, rather than assigning one static label to an entire vendor.

For vendors/processors, verify received data, permitted actions and purposes, processing locations, subprocessors, support staff access, retention periods, log protections, export rights, and return/deletion duties. Having a master contract does not prove a new purpose or new sensitive data category has been accepted.

### Processing activities with AI

For example, "summarize tickets so support agents can read faster" may involve: fetch authorized ticket → select appropriate fields → mask secrets → send prompt → receive summary → store or discard summary → write data-reduced audit. That is an activity requiring clear specification.

An AI/RAG flow must answer:

- What data goes into prompts, context, retrieval documents, or tool calls? Does it match the purpose?
- Is it sent to external providers, subprocessors, or different regions?
- Does the provider process it to train/improve services or for any independent purpose?
- Are prompts/responses captured in logs, caches, traces, or routed to support teams?
- Do chunks, embeddings, summaries, and generated outputs continue containing sensitive info?
- When sources are deleted or permissions revoked, how are indexes, caches, and derivatives updated/deleted?

**Do not** feed full documents into a prompt and tell the model "reveal only permitted info"; authorization checks and data reduction must execute **before** content reaches the model. Models do not replace processing authorization decisions.

## 13. Enforcing activity boundaries in systems

A processing record helps only when services can use it to make decisions. Suggested architecture:

```mermaid
flowchart TD
    REQ["Request / job / event"] --> AUTH["Authenticate identity and workflow"]
    AUTH --> META["Identify activity, purpose, asset, classification"]
    META --> RULE{"Policy: role, relation, action, purpose, destination?"}
    RULE -- "Deny / missing data" --> NO["Block, log protected reason code"]
    RULE -- "Allow" --> MIN["Select minimum data"]
    MIN --> OUT["Apply masking/redaction per action"]
    OUT --> DEST["Execute operation / send to valid recipient"]
    DEST --> AUD["Record audit metadata, version, and outcome"]
    DEST --> LIFE["Apply retention, deletion, and derivative governance"]
```

You can use a **Policy Decision Point (PDP)** to evaluate conditions and **Policy Enforcement Points (PEP)** at APIs, event publishers, export jobs, search services, or storage layers for enforcement. Permission to view a masked version does not grant permission to download the original.

### Pseudocode checking purpose and activity

```python
# Logic example; implement according to actual platform and policies.
def authorize_processing(subject, resource, action, activity_id, context):
    activity = activity_catalog.get_approved(activity_id)
    if activity is None:
        return "DENY"  # Activity not in effect

    if not subject.authenticated:
        return "DENY"

    if resource.classification_status != "CLASSIFIED":
        return "REVIEW_REQUIRED"

    if resource.tenant_id != subject.tenant_id:
        return "DENY"

    if resource.category not in activity.allowed_data_categories:
        return "DENY"

    if action not in activity.allowed_actions:
        return "DENY"

    if not workflow.is_authorized_for_activity(subject, activity, resource):
        return "DENY"

    if not access_policy.permits(
        subject=subject,
        resource=resource,
        action=action,
        purpose=activity.purpose,
        context=context,
    ):
        return "DENY"

    return "ALLOW"
```

Accept `activity_id` only from controlled workflows or verify that the client is genuinely executing the corresponding workflow. Never let users inject an activity to bypass checks, or self-declare `approved=true` or `classification=PUBLIC`. Critical attributes must originate from trusted governance sources.

Real systems must also account for relationship-based access, tenancy, sensitive contexts, policy changes between check and execution, PDP failures, version management, and avoiding data leaks in error responses.

## 14. Verifying purposes of logs, backups, and test data

These are frequent places where activities expand unintentionally.

**Logs/observability** have their own diagnostic and operational purpose: record request IDs, error codes, timestamps, outcomes, and info sufficient to troubleshoot; they do not inherently need bodies containing personal data or secrets. Link logs to source activities, while enforcing access policies and retention periods suited to log data.

**Backup/DR** serves recovery within approved scope; do not turn copies into ad hoc sources for testing or analytics. When restoring, respect labels, permissions, purposes, and deletion/retention states of recovered data.

**Test/staging** is a processing context distinct from production. Moving real data to testing requires assessing separate purpose, risks, and controls. Prefer synthetic data; if using masked/pseudonymized data, still evaluate linkability and leakage risks.

**Search/RAG indexes** are derived data; chunks and summaries may inherit purpose/permission limits from source documents. Search services must filter permissions **before** returning content or injecting it into prompts.

## 15. Operating an activity registry workflow

A useful change workflow may include:

1. **Proposal:** business owner describes purpose, desired outcome, subjects, and minimum data.
2. **Assessment:** data/privacy/security leads determine authorization conditions, labels, participating parties, processing regions, risks, and additional assessment needs.
3. **Control design:** engineering defines data maps, roles/actions, output schemas, masking, permissions, retention, and derivative deletion paths.
4. **Pre-operation verification:** use fake data to test valid and invalid processing paths; verify vendors and receiving environments.
5. **Approval and versioning:** record owner, evidence, policy version, and start date; transition `UNDER_REVIEW` to `ACTIVE` when ready.
6. **Change monitoring:** every new integration, payload change, added purpose, processor, subprocessor, or AI tool triggers corresponding review.
7. **Termination:** shut down processing paths, revoke permissions, execute retention/return/deletion, document valid exceptions, and transition to `RETIRED` after handling requirements.

An activity can be `SUSPENDED` if out-of-scope processing is detected, critical evidence is lost, data is exported to the wrong person, or a risk needs remediation. That status must connect to technical enforcement at APIs/jobs rather than merely editing text in an inventory table.

### Event-driven change controls

| Event | What must be re-verified |
| --- | --- |
| Adding new fields to forms or API responses | Purpose, necessity, labels, permissions, and recipients |
| Connecting a new processor/subprocessor | Role, data types, contract, processing region, retention, and deletion |
| Using old data for marketing/AI | New purpose, authorization conditions, notices/assessments, opt-out rights if applicable |
| Adding CSV/warehouse export jobs | Minimum data, job rights, recipients, purpose, and copies |
| Routing logs to a monitoring vendor | Whether payloads hold secrets/PII, retention, vendor support access |
| Changing retention policy | Which activities are affected, which sources/copies must change |
| Ending service/contract | Revoke rights, return/delete data, evidence, backups/subprocessors |
| Revoking user permissions | Tokens, download links, caches, search indexes, and assigned cases |

## 16. Measuring and testing activity quality

Do not merely count activities. Measure **purpose coverage and enforceability**:

| Metric | Meaning |
| --- | --- |
| % of activities with owner and concrete purpose | Prevents unowned "miscellaneous data" activities |
| % of activities with clear data types and labels | Guides protection matched to sensitivity |
| % of flows with documented source, sink, and processor | Uncovers shadow sharing or vendor-held data |
| % of activities with retention policy and end milestone | Improves enforcement of deletion/conditional retention |
| % of APIs/jobs enforcing purpose/action checks | Turns inventory records into technical controls |
| Number of fields removed as unnecessary | Measures data minimization improvements |
| Count of out-of-purpose / unapproved-sink processing | Signals governance and technical gaps |
| Time to update registry when flows change | Measures alignment with live systems |

Metrics can mislead if marked "checked" without evidence. Link them to test cases, configurations, reviews, and sanitized operational metadata.

### Representative test suite

| Scenario | Expected result |
| --- | --- |
| Assigned agent views case status to support customer | Allowed within scope and returns only required data |
| Same agent uses case data to export unapproved marketing list | Denied / routed to new-purpose review |
| Error analysis job sends access token in logs | Filter prevents secrets from leaving the system |
| API returns extra ID numbers even though UI hides them | Contract/payload tests catch flaw; surplus fields omitted |
| Unlabeled document or unreadable file | Routed to review/restricted per policy; never auto-classified low |
| Account with same role but different tenant reads ticket | Denied by tenant/relationship check |
| Processor changes subprocessor or processing region | Triggers review of approved info and flows |
| Activity retention expires | Job handles raw data and derivatives per policy, logs evidence |
| Document deleted but RAG chunks remain | Tests detect drift; clean up related indexes/caches |
| Production backup used to spin up test environment | Blocked without corresponding purpose/permissions and controls |

## 17. Common mistakes

1. **Naming activities after systems:** "CRM" does not say whether data is used for support, transactions, or marketing.
2. **Treating every operation as an independent activity:** creates an overly granular registry disconnected from purpose; hierarchy should be activity → operation → data flow.
3. **Using vague purposes:** "for business" cannot justify why ID numbers or profile images are needed.
4. **Mixing unrelated purposes:** order fulfillment and advertising get lumped together, muddling rights and retention.
5. **Allowing data to travel farther than purpose:** exporting full `customer` when the recipient needs only `status`.
6. **Listing vendors without data flows:** unknown which data types, subprocessors, or copies a processor holds.
7. **Limiting data only in the primary database:** OCR outputs, logs, caches, search indexes, embeddings, backups, and tests still hold data.
8. **Using consent/policy as decorative labels:** failing to identify actual applicable rules, conditions, and evidence.
9. **Downgrading labels based on purpose:** sensitive files still require classification by content/risk even when the processing purpose is permitted.
10. **Failing to revoke permissions when activities end:** export links, service accounts, and support rights linger after need ends.
11. **Storing indefinitely due to missing retention:** missing durations require review, not automatic treatment as valid exceptions.
12. **Trusting client-sent purpose declarations:** API callers can spoof workflows if the server does not verify.

## 18. Comprehensive practical exercise

A business provides an e-commerce and customer support app with three needs:

- **A.** Send delivery status confirmations via email.
- **B.** Verify identity when customers request contract info changes, sometimes needing ID document images.
- **C.** Analyze support quality using weekly resolved ticket statistics.

The support platform plans to send **all ticket contents, attachments, and logs** to a BI system for C. Meanwhile, an AI vendor proposes using B's historical data to train a document recognition model. The test environment currently contains a production copy.

**Requirements:**

1. Define activities A/B/C in "verb + object + purpose" format and select minimum data for each.
2. Identify which cases involve a new purpose or new recipient requiring assessment prior to use.
3. Point out which data types and copies must appear on the data map, including OCR text, logs, BI, tests, and AI.
4. Design two allowed tests and three tests that must be denied/routed to review.
5. Describe the end milestone and retention/deletion paths for B; explain why duration cannot be decided solely from the data label.

### Reference answers

| Activity | Purpose | Minimum data and limits |
| --- | --- | --- |
| A — Send delivery status notifications | Inform valid recipients of current order status | Email, order ID/display details, and status; avoid sending full profiles |
| B — Verify contract update requests | Verify requester has authority to make changes | Ticket ID, matching details, scans only when genuinely needed; restricted rights, masking, approved retention |
| C — Aggregate weekly support efficiency | Report ticket counts by status and period | Aggregated figures; no ID files, full tickets, or raw logs in normal flows |

Using B's data to **train a model** is a new purpose requiring separate assessment; do not auto-approve merely because both involve "AI document processing." Sending full tickets/files to BI exceeds C's statistical needs. Production copies in testing require separate review: prefer fake or synthetic data over real data.

**Two allowed tests:** sending confirmation email with minimal fields to a valid recipient; assigned agent in the right tenant viewing B's status/masked view per policy. **Three denied/review tests:** unassigned user downloading B's raw file; BI job querying ID files; AI service using B's documents for training before purpose and conditions are approved.

When B concludes, check retention rules under applicable policies/obligations and handle raw files, OCR text, indexes, caches, logs containing data, processor copies, and backups per procedure. The `RESTRICTED` label governs protection levels, **not retention duration**.

## Takeaway

A **processing activity** bridges **data usage purposes** and real technical operations. Each activity needs an accountable owner, concrete purpose, authorization conditions, minimum data, sensitivity labels, sources/sinks, processors, permissions, controls, and a lifecycle. Only by linking activities to the data inventory and data map can an organization verify proper purpose usage, restrict sharing, protect logs/copies/test data, enforce retention, and delete derived data across the entire system.
