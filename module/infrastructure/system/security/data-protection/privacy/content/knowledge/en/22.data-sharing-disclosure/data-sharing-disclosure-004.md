# Limiting Data Fields When Sharing

## 1. Sharing with the Right Recipient Is Not Enough: You Must Share the Right Data Fields

An online learning platform needs to send study-reminder emails. The email provider may need **the email address, template ID, and certain approved content variables**. It usually does not need grades, date of birth, health notes, chat history, device identifiers, or the entire learner profile. If the backend passes the entire learner object expecting the recipient to "only use what it needs," the organization creates unnecessary data-disclosure surface.

**Limiting data fields when sharing** is the principle and technique of providing recipients **only attributes demonstrable as necessary, proportionate, and authorized** for the specific sharing purpose. Limits apply not only to database columns, but also to **nested attributes, metadata, URLs, headers, attachments, logs, derived data, and resulting copies**.

This lesson belongs to the **Data Sharing and Disclosure** chapter in **SECURITY_DATA_PROTECTION_PRIVACY**. It connects lifecycle privacy protection: **purpose before collection and use, minimization, transparency regarding recipients, Privacy by Design, data subject rights, retention/deletion limits, and privacy impact assessments**.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **sharing, disclosure, granting access, data transfer, and publication** in common flows.
2. Determine the **minimal field set** from the purpose, task, recipient, and applicable conditions.
3. Read and critique requests to "send the full profile for easier integration."
4. Design **field allowlists, server-side projections, DTOs, schemas/data contracts**, and purpose-bound data limits.
5. Apply **row-level, field-level, and action-level controls** to APIs, webhooks, SDKs, file exports, dashboards, AI, and vendors.
6. Distinguish **field dropping, transformation, aggregation, pseudonymization, masking, and effective anonymization**; understand each method's limits.
7. Control **nested objects, IDs, timestamps, free text, attachments, HTTP metadata, and derived data**.
8. Reduce risks of additional data capture by vendors while checking post-sharing copies and retention.
9. Design **risk-based reviews, data contracts, SoD, monitoring, and exception handling**.
10. Test actual payloads, third-party data, inferences, cross-tenant boundaries, and integration version changes.

> **Legal Boundary:** GDPR principles are used for illustration and do not automatically apply in every case or replace Vietnamese regulations. Before sharing, evaluate **lawful basis/processing conditions, purpose, recipient roles, transparency obligations, transfer requirements, and data subject rights** under applicable law, contracts, and context. Sending fewer fields **does not by itself make an activity lacking a lawful basis lawful**.

## 2. What Is a "Data Field" in a Sharing Flow?

A field is an attribute tied to an individual or record: **email, class_id, completion_status, grade, account ID, support note**, etc. Yet the practical definition must extend beyond SQL columns.

| Form | Example | What Must Be Controlled |
| --- | --- | --- |
| Explicitly named column | email, birth_date, health_note | Send only if needed for purpose |
| Nested attribute | learner.profile.contact.email | Do not pass entire parent object |
| Computed field | study_risk_score, engagement_segment | Can still be personal or sensitive data |
| Reference identifier | account_id, device_id, external_user_id | Linkability at the recipient |
| Temporal metadata | exact_timestamp, timezone | Precision and inference risk |
| Network metadata | IP, user agent, referrer | Can reach recipient outside JSON |
| URL and query | ?email=..., ?student=... | Easily enters logs, referrers, analytics |
| Free text | support_message, assignment_text | May contain third-party data |
| Attachments | PDF, images, audio | EXIF, author, comments, hidden layers |
| Template variables | first_name, class_name, course_title | Indirect disclosure via content |
| Headers / cookies | authorization, session ID | Secrets or identifiers must not be sent |
| Embeddings/features | vector, prediction, label | Individual linkability or inference |
| Audit fields | recipient_id, subject_ref | Sharing evidence itself needs minimization |

An engineering team may claim "only three fields are sent" in the body, yet the request still carries IPs, headers, cookies, URLs, and observable metadata to the recipient. **Testing must distinguish app-selected payloads from transmission-generated metadata.**

## 3. Data Minimization in Sharing Differs from Minimization at Collection

**Collection minimization** asks: *Does the organization need to collect this data from the individual in the first place?*

**Sharing minimization** asks: *Among validly processed data, which attributes does a specific recipient need to know to fulfill the approved purpose?*

An organization may hold date of birth for a legitimate activity, while a certificate provider only needs a **true/false age-eligibility check result** if that meets the purpose. Holding an attribute does not mean every recipient needs it.

### 3.1. Three Layers of Minimization

1. **Subject/row minimization:** Only the individuals or records needing sharing.
2. **Field/column minimization:** Only the attributes needed for the task.
3. **Precision, timing, and frequency minimization:** Only needed precision, timing, duration, and frequency.

Example: a partner only needs monthly course completion rates. Restricting **fields** while still sending every learner with millisecond timestamps may not yet be minimal. A better option can be **course/month aggregates**, after checking small-group inference risks.

### 3.2. Limits Must Apply to Inferred Data

Sending **age_group** instead of full birth date reduces granularity; sending **needs_extended_exam_time** instead of a diagnosis can be better suited to a specific task. Still, both can allow inferring personal information, so assess appropriateness and recipient permissions.

## 4. Foundations in Purpose, Necessity, and Accountability

Within the GDPR, principles typically tied to this topic include:

- **Article 5(1)(a)**: lawful, fair, and transparent processing.
- **Article 5(1)(b)**: data collected for specified, explicit, and legitimate purposes; further processing requires checking conditions.
- **Article 5(1)(c)**: data adequate, relevant, and limited to what is necessary.
- **Article 5(1)(e)**: storage limitation.
- **Article 5(1)(f)**: integrity, confidentiality, and appropriate protection.
- **Article 5(2)**: accountability.
- **Article 6** and **Article 9** where applicable: lawful bases and conditions, especially for enhanced-protection categories.
- **Articles 12–14**: transparency and appropriate processing notices when conditions apply.
- **Articles 15–22**: data subject rights under corresponding conditions.
- **Article 25**: data protection by design and by default, including processing scope and accessibility.
- **Article 28**: controller–processor relationship where applicable.
- **Article 32**: security measures appropriate to risk.
- **Article 35**: DPIA where processing is likely to result in high risk under law.

**There is no "universal GDPR-approved API field list."** Necessity must tie to the activity, recipient, legal conditions, and less intrusive alternatives.

### 4.1. Sharing Less Does Not Compensate for Lacking a Basis

An ad partner wants a **hashed_email** list for customer matching. Even hashed and reduced to one field, you must assess **the matching purpose, recipient role, linkability, and legal conditions**. Never stamp "minimized" and skip those steps.

### 4.2. One Recipient May Serve Multiple Purposes

The same vendor might send transactional emails and analyze campaign effectiveness. Those two purposes may need two different **field sets, bases/conditions, contracts, access tokens, retentions, and tests**. Do not bundle all actions under `vendor_profile_read`.

## 5. Classify the Recipient Before Selecting Fields

Before sharing, determine the processing relationship:

- **Primary user:** accesses their own data through appropriate account/permissions.
- **Representative:** accesses on behalf within verified authority.
- **Internal staff:** uses data for assigned duties.
- **Processor:** processes on behalf of controller under instructions and conditions.
- **Subprocessor:** processes down a vendor chain where authorized.
- **Independent controller:** holds its own purposes/means within activity scope.
- **Joint controllers:** jointly determine certain purposes/means under law.
- **Statutory/competent authorities:** disclosures governed by distinct legal rules.
- **Public or link holders:** publication/reach can be very broad.

Classification relies on **actual decision-making over purposes and means**, not just labels on contracts or DNS. Two parties can hold different roles across different activities.

### 5.1. Questions Before Drafting a Field List

1. Which legal entity/system/individual is the recipient?
2. What exact job must they complete?
3. Can it be done with a **result, signal, or statistic** instead of raw data?
4. Do they have independent purposes or secondary processing rights?
5. What subprocessors, access regions, logs, and backups exist?
6. Can the recipient link this attribute with other sources?
7. How do they support rights/deletion/restriction and audits?
8. Can actual inputs and outputs of the integration be tested?

**A DPA/contract does not replace testing the actual fields sent.** Conversely, payload testing does not replace contractual obligations.

## 6. The "Purpose → Task → Minimal Fields" Method

Do not start from the full profile and ask "which columns should this party not see?" Start **from the outcome the recipient must produce**.

### 6.1. Six Steps

1. Write a sufficiently specific processing purpose with an owner.
2. Describe the required output; distinguish "need to know" from "nice to analyze later."
3. List every field truly needed to produce that output.
4. For each field, examine **a less granular alternative or sending only computed results**.
5. Determine legal conditions, recipients, user scope, durations, and retention.
6. Approve the **specific outbound schema**, enforce it, and test on live-like flows.

### 6.2. Per-Field Necessity Evaluation Table

| Proposed Field | Required Outcome | Mandatory? | Less-Data Alternative | Decision |
| --- | --- | --- | --- | --- |
| email | Send notification mail | Likely needed for email delivery | Context-appropriate relay/alias | Allow if conditions met |
| learner_name | Personalize greeting | Truly necessary? | "Hello" | Exclude if unneeded |
| full_date_of_birth | Verify age threshold | Usually excessive | eligible_age=true/false | Do not send full DOB if threshold suffices |
| final_grade | Issue completion certificate | Depends on certificate format | passed=true when sufficient | Check if exact score is needed |
| health_note | Suggest exam accommodation | Likely excessive | Task-specific accommodation_code | Do not send diagnoses if unneeded |
| device_id | Send transactional email | Serves no purpose | None | Exclude |
| exact_location | Send transactional email | No | None | Exclude |
| risk_score | Send study reminder | No | None | Exclude |
| tenant_id | Prevent org mix-ups | May be needed for routing | Internal token/routing | Assess ways to reduce disclosure |

**"Necessary"** does not mean "might be useful to the recipient in the future." Vague goals like "enhance experience" cannot justify an unbounded schema.

## 7. Illustration: Sharing a Monolithic Profile vs. Passing a DTO

Suppose the system has an internal object:

~~~json
{
  "learner_id": "u-041",
  "tenant_id": "school-a",
  "display_name": "Test Learner",
  "email": "student041@example.invalid",
  "birth_date": "2000-07-18",
  "final_grade": 87,
  "completed": true,
  "support_note": "SYNTHETIC_SENSITIVE_NOTE",
  "device_fingerprint": "synthetic-device-01",
  "access_token": "FAKE_TOKEN_NOT_REAL",
  "marketing_choice": false,
  "internal_risk_segment": "support-needed"
}
~~~

### 7.1. Flawed Design

~~~javascript
// Flawed example: sharing ORM object externally.
await emailVendor.send({
  template: "course_completed",
  customer: await learnerRepository.findById("u-041")
});
~~~

Depending on serialization and SDKs, all internal properties may reach the recipient. That the vendor "only uses email" does not prove the remaining fields were not transmitted.

### 7.2. Lower-Data Design

~~~javascript
// Pseudocode: construct payload from approved fields.
const payload = {
  destination: verifiedEmailAddress,
  templateId: "course_completed",
  templateValues: {
    courseLabel: approvedCourseLabel
  }
};

await authorizedEmailGateway.send(payload);
~~~

Restrict fields at the **emitting source**; the gateway validates the strict schema and recipient. Do not fetch the full profile and blacklist a few columns right before sending, because internal schemas evolve faster than blacklists.

### 7.3. Additional Conditions Required

A lean outbound object is not sufficient alone. Verify **the right recipient, why the email is sent, whether the notification type is valid, appropriate vendor duties, and retention**.

## 8. Field Allowlists Are Safer by Default Than Blacklists

An **allowlist** states which fields may cross the boundary; new fields are not shared automatically. A **blacklist** only blocks known fields; schema changes can expose new fields.

| Design | Behavior When Adding a New `health_note` |
| --- | --- |
| "Take whole object except password" | Likely sends `health_note` |
| "Take every field starting with `profile_`" | Likely sends `profile_health_note` |
| Allowlist `email`, `template_id` | New field does not enter payload |
| Strict vendor schema + runtime check | Detects/drops or blocks unapproved fields |
| Purpose-scoped DTO + tests | Ensures each purpose has its own projection |

### 8.1. Do Not Confuse Allowlists with Necessity Conclusions

If an allowlist contains every profile field, it is technically valid format-wise yet **not minimal**. Field approvals must rest on the task and conditions.

### 8.2. No Field Is "Safe in Every Context"

Class names, course titles, or support codes can reveal sensitive information when paired with identity. Evaluate **semantics and inference potential**, rather than permitting a field system-wide just because it usually appears benign.

### 8.3. Block Extra Fields Instead of Silently Forwarding

Depending on architecture, choose to **reject requests with unknown fields** or **strip at the boundary**. For sensitive data, rejecting explicitly and logging events **without values** helps detect drift. If stripping, confirm fields are removed **before entering logs, queues, or vendors** at relevant points.

## 9. Send Only the Needed Conclusion Instead of Source Data

One of the strongest techniques is **never disclosing source attributes when the recipient only needs a conclusion**.

| What the Recipient Needs to Know | Alternative to Full Source | Note |
| --- | --- | --- |
| Is the learner old enough to join? | Full date of birth | Verify legal conditions and reliability |
| Completed the course? | Full grades and lesson logs | May send only `completed` |
| Eligible for fee discount? | Detailed income and records | Send eligibility only if policy permits |
| Needs captioning setup? | Medical diagnosis | Send only required support arrangement |
| Number of learners completed | Individual names/emails | Aggregates with small-group protection |
| Authorized to use resource? | Full role profile | Short-lived scoped decision/claim |
| Needs study reminder? | Full click-by-click behavior | "Should remind" signal if genuinely valid |

### 9.1. Computed Results Can Still Be Personal Data

Flags like **eligible=false** or **needs_accommodation=true** can reveal traits, especially when tied to names or learners. Reducing detail **does not make data anonymous**, and conclusions can affect people if misused for other purposes.

### 9.2. Avoid Exporting Sensitive Decisions Just to Reduce Columns

If a partner only needs to message "results available," send a template omitting "failed exam." Minimization must examine **result content**, not just column count.

## 10. Granularity Reduction, Transformation, Pseudonymization, and Anonymization

Techniques offer different value:

- **Drop:** omit unnecessary fields.
- **Projection:** select only permitted fields from the source.
- **Generalization:** use age bands instead of birth dates, or regions instead of exact GPS where sufficient.
- **Aggregation:** send protected statistics instead of individual records.
- **Truncation:** reduce precision of timestamps, locations, or codes.
- **Masking:** obscure parts of data for viewers in appropriate contexts.
- **Pseudonymization:** replace identifiers with codes while linkage remains possible via additional info; usually still personal data under GDPR.
- **Tokenization:** scope-limited tokens/aliases with governed resolution services.
- **Anonymization:** render data no longer identifying or identifiable under relevant legal/identifiability criteria; requires substantive assessment.
- **Selective disclosure/proofs:** where feasible, prove needed attributes without transmitting full source data.

### 10.1. Priority Order

**Do not collect/share → send results only → reduce granularity → use codes instead of identifiers → restrict access and duration → protect in transit/storage**. Measures are not mutually exclusive; select per task.

### 10.2. Hashing Email Does Not Automatically Anonymize

~~~text
sha256(email) -> fixed value that can be matched
~~~

Recipients can hash their own email lists to match. If the same value crosses multiple purposes, it enables long-term linkage. Assess **dictionary-reversal risk, auxiliary data, key/salt scope, and necessity** before assuming risk is mitigated.

### 10.3. Screen Masking Differs from Backend Masking

If an API sends the full phone number and CSS renders **09******12**, full data still reached the client. When the recipient does not need the full number, **server-side projection/masking** is the disclosure-reduction layer required.

## 11. Constrain People, Records, and Fields Simultaneously

A schema with three fields sent for **all 100,000 learners** when a task needs 20 people is still over-sharing.

### 11.1. Multi-Dimensional Model

~~~text
Disclosure scope =
  approved subjects/records
  × approved fields
  × allowed purpose and action
  × authorized recipient
  × necessary precision
  × time window and frequency
  × approved transformations
~~~

This is a conceptual representation, not a legal formula or data-volume calculation. A change along any dimension can increase disclosure consequences.

### 11.2. Certificate Provider Example

Only learners meeting conditions in the issuance batch; only fields needed on the certificate; only verified outcomes; only approved endpoints; no appended data-science IDs or click behavior.

### 11.3. Batch Size Does Not Replace Total Limits

Someone could split 50,000 rows into 100 requests of 500 rows each. Rate limits and per-request record caps must be evaluated alongside **purpose-bound workloads, total scope, approval limits, and anomalies over time**.

## 12. Designing Per-Purpose, Per-Recipient Data Contracts

A **data contract** defines the permitted data interface: field names, types, semantics, purpose, recipient, source, conditions, precision, duration, and verification methods.

~~~yaml
# Learning sample, not an approved production configuration.
contract_id: vendor-email-course-reminder-v1
purpose_id: transactional_course_reminder
accountable_owner: learning_product_owner
recipient:
  role: processor_to_be_verified
  logical_destination: approved_email_service
allowed_subject_scope:
  - learners_due_for_approved_reminder
allowed_fields:
  email_address:
    reason: deliver_message
    source: verified_contact_preference
  template_id:
    reason: select_approved_template
  scheduled_time_label:
    reason: communicate_lesson_time
    precision: human_readable
forbidden_fields:
  - birth_date
  - grades
  - health_note
  - device_id
  - behavior_clickstream
  - authentication_token
  - internal_risk_score
nested_objects: deny_unlisted
unknown_fields: reject
conditions:
  - valid_workflow_and_purpose
  - recipient_verified_and_scoped
  - required_choice_or_other_legal_condition_evaluated
retention_at_recipient: governed_by_reviewed_agreement
rights_and_deletion: supported_by_vendor_process
release_tests:
  - exact_field_set
  - no_sensitive_values_in_url_or_headers
  - subject_scope
  - rejected_extra_fields
  - changed_contract_requires_review
review_triggers:
  - new_purpose
  - new_field
  - new_vendor_or_subprocessor
  - data_source_change
  - notice_or_law_change
~~~

### 12.1. Contracts Require an Owner and Versioning

If a vendor updates its API with an optional field, **do not auto-populate the new field** just because the SDK supports it. Data owners and privacy authorities must review necessity and conditions before changing the contract.

### 12.2. One Vendor's Contract May Have Multiple Schemas

**Sending OTPs, sending receipts, sending newsletters, and issuing certificates** have different purposes and needed fields. Using one global DTO across all scenarios typically widens access.

### 12.3. Do Not Let a Contract Become a "Blanket Approval"

A technically complete contract still requires **purpose, legal condition, agreement, transparency, processing location, and risk assessments** per activity.

## 13. Architecture: Minimizing Data Right Before the Disclosure Boundary

~~~mermaid
flowchart TD
    A[Classified data source] --> B[Assessed use case/purpose]
    B --> C[Recipient contract + scope]
    C --> D[Policy decision: subject, tenant, action]
    D --> E[Server-side projection/transform]
    E --> F[Strict schema validation]
    F --> G[Destination/credential control]
    G --> H[Approved recipient]
    F --> I[Minimal evidence and audit]
    H --> J[Retention, rights, vendor follow-up]
    D -->|Conditions unmet| X[Deny/review, do not disclose]
~~~

Critical controls must not reside solely in the **frontend**, because staff, SDKs, or batch jobs can call APIs directly. Across different sharing channels, place **policy enforcement points** where data is actually emitted and at final endpoints.

### 13.1. Protect Both Source and Destination

- **Source:** select fields, reduce precision, block unneeded data.
- **Gateway:** reject wrong schemas, wrong scopes/recipients, enforce token controls.
- **Network:** encryption, destination verification, header/URL controls.
- **Vendor:** configure against out-of-scope auto-enrichment, limit workspaces/retention.
- **Audit:** record field categories, versions, counts, recipients without creating raw copies.
- **Lifecycle:** manage retention and deletion/restriction per contract, law, and rights.

### 13.2. Do Not Use Encryption to Replace Data Minimization

An extra health field transmitted over TLS is still **shared with the receiving endpoint**. TLS protects transit; it does not answer **whether the recipient needs to know that field**.

## 14. API DTOs: Never Serialize Raw ORM Objects

A useful engineering rule: **internal data models are not external data-sharing contracts**.

### 14.1. Pseudocode Example

~~~javascript
// Illustrative description; live policies must be configured and tested.
async function createVendorPayload(caseContext, learnerRef) {
  const decision = await policyEngine.authorize({
    principal: caseContext.servicePrincipal,
    action: "send_course_reminder",
    purpose: caseContext.purpose,
    recipient: caseContext.recipient,
    subject: learnerRef,
    tenant: caseContext.tenant
  });

  if (!decision.allowed) throw new Error("DISCLOSURE_DENIED");

  const contact = await contactRepository.getMinimalVerifiedContact({
    learnerRef,
    tenant: caseContext.tenant
  });

  const payload = {
    email_address: contact.emailAddress,
    template_id: caseContext.approvedTemplate,
    scheduled_time_label: caseContext.approvedTimeLabel
  };

  validateStrictly(payload, "vendor-email-course-reminder-v1");
  await disclosureAudit.recordMetadataOnly(caseContext, Object.keys(payload));
  return payload;
}
~~~

### 14.2. The Mass Assignment Problem

In Node, Java, or other frameworks, spreading objects or auto-mapping all properties can introduce new fields whenever internal models change. Instead of:

~~~javascript
const payload = { ...learnerProfile, template_id: "reminder" };
~~~

build payloads from an **explicit field list**.

### 14.3. Do Not Fetch Full Records and Log Before Filtering

If a service fetches the full profile, a debug logger dumps the object, and projection happens afterward, excess fields never reach the vendor yet already **created an internal copy**. Inspect retrieval and logging points, preferring column-scoped queries wherever possible.

## 15. SQL Projection and Column-Level Privileges

When a use case only needs an email address and study time:

~~~sql
-- Learning example: select only columns needed for the use case.
SELECT
    c.email_address,
    r.approved_template_id,
    r.reminder_time_label
FROM approved_reminders AS r
JOIN learner_contacts AS c
  ON c.learner_ref = r.learner_ref
WHERE r.tenant_ref = :authorized_tenant
  AND r.case_ref = :approved_case
  AND r.status = 'approved';
~~~

### 15.1. Avoid `SELECT *`

~~~sql
-- Unsuitable for sharing payloads.
SELECT * FROM learner_profiles WHERE id = :learner_id;
~~~

When the table adds **support_notes** or **health_information**, queries like this raise the risk of code accidentally exporting unapproved fields.

### 15.2. Projection Fails Without Row Authorization

Fetching only emails is still wrong if it returns **emails of learners from another school**. Bind tenant, subject, action, and case/purpose.

### 15.3. Database Views Help but Do Not Replace Full Policies

Views exposing minimal columns reduce retrieval privileges, yet you still must control **who may query, whose data, row counts, purpose filters, exports, copies, and downstream flows**.

## 16. Nested JSON, Object Arrays, and Hard-to-Inspect Attributes

An external schema might allow freeform **user** or **metadata** objects. This is where sensitive fields easily slip through.

~~~json
{
  "event": "course_completed",
  "user": {
    "id": "synthetic-user-041",
    "profile": {
      "email": "qa041@example.invalid",
      "health_note": "SYNTHETIC_PRIVATE_NOTE"
    }
  },
  "metadata": {
    "page_url": "/course/health-related-topic",
    "debug_context": {
      "authorization": "FAKE_TOKEN_NOT_REAL"
    }
  }
}
~~~

### 16.1. Validate Beyond Top-Level Fields

Allowlisting **event, user, metadata** while permitting arbitrary nested objects leaves actual fields unbounded. Enforce **recursive schemas, `additionalProperties` limits, array item schemas, and payload sizes**.

### 16.2. Unknown Fields Need Explicit Behavior

Depending on risk and technology, choose **reject**, **strip-before-forward**, or **quarantine for review**; never forward unknown objects to a vendor "for debugging." Quarantines require restricted permissions/retention and should avoid storing raw excess data.

### 16.3. Dynamic Fields Break Governance

SDKs often support **custom_properties**. If Product A adds **email** and Product B adds **date_of_birth**, the top-level schema remains one object field while the payload silently balloons. Maintain a governed registry of **event × purpose × property** with approvers and tests.

## 17. Metadata, URLs, Headers, Cookies, and Indirect Recipients

A request sending only **{"passed":true}** in JSON can still disclose:

- User ID in the URL path.
- Email in the query string.
- Referrer containing private course titles.
- Tracking cookies or visitor IDs.
- IP and user agent at the receiving server.
- Authorization tokens via misconfigured header forwarding.
- `X-User-Email` / `X-School-ID` headers.
- Trace baggage containing learner names or groups.
- File names containing identities.

### 17.1. Enforce Limits at Both Application and Network Layers

**Payload contracts** must pair with **egress policies, URL/template policies, header sanitization, referrer settings, and cookie limits**. Metadata inherently observable by recipients from connections cannot simply be dropped like a JSON column; understand recipient roles and design transport accordingly.

### 17.2. Never Put Tokens into Logs/Tickets

A HAR capture or debug request may hold real session tokens. Use test accounts during testing, sanitize sensitive fields, and avoid posting raw captures into chats or unauthorized ticketing systems.

### 17.3. CDNs and Embedded Content

A third-party iframe or video player can receive IPs, URLs, cookies, and behavior unseen by the internal backend. Field minimization must examine **direct-to-vendor data flows**, not merely server-initiated POSTs.

## 18. Free Text, Chat, Tickets, and Third-Party Data

**Free text** cannot be allowlisted by field name alone. A **message** field can contain phone numbers, medical conditions, family details, classmates' names, or third-party accounts.

### 18.1. Risk of "Field-Name Allowlist Without Content Scope"

A chatbot processor authorized to receive **message** to answer study questions is not automatically permitted to receive **12 months of chat history, prior support tickets, or health history**.

### 18.2. Order of Disclosure Reduction

1. Define the task: does it need the **current question** or full history?
2. Select only genuinely relevant context snippets.
3. Restrict context data by user and tenant.
4. Strip tokens/secrets or unrelated details where reasonable.
5. Evaluate redaction capability for third-party content.
6. Establish policies for prompts, outputs, and vendor logs.
7. Test edge cases: sensitive content, multi-person mentions, and attachments.

### 18.3. Automated Redaction Has Limits

Regex detecting emails can miss proper names, medical contexts, or inferences. Never claim data is "anonymized" simply because a filter found no PII. High-risk data may require human review or designs avoiding free-text transmission.

### 18.4. Data About Multiple People in One Record

A conversation by A may mention B. A requesting an export or an instructor viewing A's ticket **does not automatically grant permission to disclose all of B's data**. Evaluate valid rights and limits under law.

## 19. Images, PDFs, Attachments, and Invisible Metadata

A file approved as "certificate only" can still contain:

- EXIF GPS coordinates in photos.
- Author/creator in document metadata.
- Hidden slides/sheets, comments, and tracked changes.
- Text layers underneath black redaction boxes.
- Embedded files or external links.
- Filenames containing learner names/grades.
- OCR/preview copies retaining content.
- Thumbnails showing supposedly deleted sections.
- Macros/scripts unrelated to shared content.

### 19.1. Do Not Inspect Only Visual Previews

**True redaction** removes data from underlying text/metadata/attachment layers per tool capabilities and purpose. Drawing black boxes visually may fail to eliminate underlying text.

### 19.2. File Exports Need Contracts Distinct from JSON APIs

Specify **format, columns, worksheets, metadata, comments, attachments, naming conventions, and delivery paths**. For sensitive data, test using synthetic files containing third-party data and inspect the generated artifact—never use real learner profiles as samples.

### 19.3. Do Not Blindly Strip All Metadata

Some metadata may be needed for integrity, evidentiary records, or verification. Retain **what is needed**, strip excess, and document the decision.

## 20. Webhooks, Event Streaming, and Change Data Capture (CDC)

Sharing can happen **continuously**, not just as one-off exports.

### 20.1. Risk of Default Event Payloads

A **student.updated** webhook may emit the entire user object whenever any field changes. A partner only needing to know **email address changed** instead receives grades, birth dates, and support notes.

### 20.2. Purpose-Built Event Design

~~~json
{
  "event_type": "reminder_delivery_contact_changed",
  "contract_version": 2,
  "recipient_reference": "approved-contact-ref-041",
  "change_kind": "address_updated"
}
~~~

If the recipient truly needs the new email to deliver mail, use a **dedicated channel with a field allowlist and endpoint authentication**; do not broadcast full profiles over a shared event.

### 20.3. Sharing Frequency Matters Too

A sparse event emitted every second over time builds detailed behavioral profiles. Control **sampling, justified triggers, batching as needed, TTLs, and frequency**.

### 20.4. CDC Can Replicate Every New Column

Using **SELECT * CDC** or replicating full tables to vendors/warehouses risks auto-exporting new sensitive columns. Review **table/column selection, transforms, schema change gates, consumer policies, and inventories**.

### 20.5. Replays and Dead-Letter Queues

Already-shared events can sit in queues, DLQs, or be replayed after permissions/purposes change. Define clear rules for **processing status and retention** under law—never treat one approval as infinite replay permission.

## 21. Analytics SDKs and Session Replay: Sharing Outside Internal APIs

An SDK embedded directly in web/mobile apps can transmit data to providers **unseen by the primary server**.

### 21.1. What to Inspect

- Which attributes does the SDK auto-collect?
- Does it send page URLs containing personal parameters?
- Does it attach user IDs/emails to optional events?
- Does it capture form inputs, session replays, crash contexts, or device IDs?
- When does the SDK initialize, and under which conditions/purposes?
- Does it send events offline or in the background?
- What metadata does the SDK inject automatically?
- Can auto-enrichment, sensitive capture, and destinations be disabled?
- Are there additional processors/subprocessors?
- Does production configuration differ from staging?

### 21.2. Protect Right at the Event Producer

Do not send raw profiles expecting the analytics console to filter them. Use an **event/property registry, conditional opt-in where required, per-event allowlists, true masking, and multi-state network testing**.

### 21.3. Different Purposes Should Not Share Events

An event serving **learning progress recovery** must not auto-emit to marketing SDKs. The same **lesson_completed** name may route to different destinations; each destination needs its own contract and conditions.

## 22. Limiting Fields in Report Exports, CSV, BI, and Spreadsheets

A report downloaded by a school or partner can inadvertently carry **hidden columns, extra tabs, raw data sheets, comments, or creator metadata**.

### 22.1. Data Export Workflow

~~~mermaid
flowchart TD
    A[Report request] --> B[Purpose/recipient/subject scope]
    B --> C[Assess if aggregation possible?]
    C --> D[Field allowlist and row filters]
    D --> E[Server-side export generation]
    E --> F[File schema/metadata scan]
    F --> G[Risk-based review]
    G --> H[Secure delivery + expiry]
    H --> I[Minimal audit + cleanup]
~~~

### 22.2. CSV Verification Steps

- Headers contain only approved columns.
- No rows outside subject/tenant/timeframe.
- No extra **Unnamed**, debug, or internal ID columns.
- Free text contains no out-of-scope third-party data.
- No tokens, query parameters, or hidden-field values in CSV.
- Controls against **CSV formula injection** when user content starts with formula-triggering characters in spreadsheets.
- Appropriate delivery channel and download permissions, expiring links, and cleanup.

### 22.3. XLSX/PDF Verification Steps

- Hidden and very hidden sheets.
- Named ranges, comments, hyperlinks, document properties.
- Source data behind pivot caches/embedded charts where format applies.
- Embedded objects/attachments.
- Author metadata and internal file paths.
- Text layers under redaction, annotations.
- Temporary files on the exporter's machine.

### 22.4. Exporting Few Columns With Identifying IDs Still Carries Risk

A report with **learner_id, score** lacks names directly, yet a receiving school can join it with its roster. Assess **linkability and purpose**; do not declare data anonymous just by dropping email.

## 23. GraphQL, REST, and Over-Returning Attributes

In REST/GraphQL, the frontend may display only a few fields while the backend returns the entire object.

### 23.1. Server-Side Projection

Never rely on frontend CSS or component filtering to enforce permissions. APIs must return **filtered DTOs** per principal, role, purpose, tenant, and use case.

### 23.2. GraphQL Field Selection Does Not Replace Authorization

Clients can query additional fields or nested resolvers; enforce **field-level policies and object-level scope** across nested relationships too.

### 23.3. API Versioning and Backward Compatibility

A legacy vendor may expect fields no longer needed; do not keep sensitive fields merely to "avoid breaking integration" without planning new contracts, migrations, and accountability. Maintain **versioning and deprecation paths**.

### 23.4. Debug Responses Leak Data

Error payloads, trace IDs carrying full objects, stack traces, or verbose diagnostics can leak out-of-contract fields even when success responses obey allowlists. Test **error paths, 4xx/5xx, pagination, and retries**.

## 24. Field Limits for AI, Chatbots, and Recommendation Systems

Using model providers or AI systems can constitute personal data sharing/processing depending on flows and roles.

### 24.1. Start from the Question AI Needs to Solve

Example: a learner asks **"What lesson should I take next?"**. The system may need only **recently completed lessons, chosen learning goals, and available catalog items**. It usually does not need to send the model **email, phone, health info, all support chats, or payment history**.

### 24.2. Data-Minimizing RAG Architecture

~~~mermaid
flowchart TD
    A[Authenticated learner] --> B[AuthZ: subject/tenant/purpose]
    B --> C[Retrieve authorized documents]
    C --> D[Select needed context]
    D --> E[Strip excess metadata/secrets]
    E --> F[Approved prompt/schema]
    F --> G[Model provider or internal model]
    G --> H[Control output and store per purpose]
    H --> I[Authorized user]
~~~

### 24.3. Do Not Filter After Data Hits the Model

If the system loads all private docs, sends them in the prompt, and masks only the output, sharing with the model/provider **already occurred**. Enforce **pre-retrieval authorization, pre-prompt context selection, and vendor logging limits**.

### 24.4. Embeddings and Features Also Require Control

An embedding can encode source content and link to an individual. A **dropout_risk** or **needs_support** label can affect rights, classification, and outcomes. Do not dismiss them as "just vectors" or "just three numbers."

### 24.5. Model Training Is a Separate Purpose to Review

Sending a query to generate an immediate answer **differs from** using content to train/improve models. Inspect contracts, settings, lawful bases/conditions, retention, and rights—never assume all providers share one processing model.

## 25. Access Instead of Copying: Sometimes Safer, Not Automatic

Two ways to satisfy recipient needs:

1. **Push/export:** the organization sends a data copy to the recipient's system.
2. **Controlled access:** the recipient queries an interface for exact permitted data and duration.

An API with **per-request authorization, field filtering, scope, and auditing** can reduce long-lived copies at recipients. Yet APIs can also be scraped sequentially; enforce **quotas, subject limits, actions, and purposes**, without equating "no file exported" with "no disclosure."

### 25.1. When to Use Controlled Access

Example: a partner only needs to verify "is certificate valid" at lookup time. A permissioned, rate-limited API returning **valid=true/false** can beat sending a full list of names, emails, birth dates, and scores for all learners.

### 25.2. Guard Against Inference via Queries

If an API accepts arbitrary IDs and returns `valid=false/true`, callers can enumerate IDs to deduce who completed courses. Verify **requester authority, restrict fields and queries, control errors, and manage answer impact**.

### 25.3. APIs Do Not Control Saved Responses

Recipients can store API responses. Address **contracts, purposes, retention, auditing, and rights fulfillment**, not just sender endpoint security.

## 26. Downstream Destinations and Storage: Field Minimization Across the Chain

Sharing diagrams often extend beyond one arrow.

~~~mermaid
flowchart TD
    A[Personal data source] --> B[Projection and policy gate]
    B --> C[Recipient API/SDK]
    C --> D[Recipient operational DB]
    C --> E[Recipient logs/analytics]
    D --> F[Subprocessor]
    D --> G[Backup/archive]
    D --> H[Derived segmentation/AI]
    E --> I[Audit/monitoring]
    F --> J[Downstream retention/rights]
    G --> J
    H --> J
~~~

A minimal payload at dispatch does not guarantee data will not be **enriched, combined, or reused for new purposes** at the recipient. Responsibility and control depend on each party's legal role and processing conditions.

### 26.1. Questions for Processors

- Is the full request body logged?
- Are IPs, user agents, IDs, or private-store data auto-enriched?
- Do subprocessors receive the same data?
- Is data transferred to other regions/zones?
- Is data used for service improvement/training beyond instructions?
- Can fields be restricted within vendor configuration?
- Are deletion/restriction mechanisms and DSAR support in place per contract?
- How do backups persist and get restored?

### 26.2. For Independent Controllers

Do not assume the organization retains authority to order deletion of all copies after transferring data to an independent controller. Analyze purposes, responsibilities, agreements, and obligations of each party; limiting disclosure **at the outset** becomes even more critical.

## 27. Cross-Border Transfers and Necessary Data Fields

Fields sent can affect international transfer risk: emails/IDs enable linkage, whereas safer aggregates can reduce impact. Yet transfer issues go beyond field lists.

### 27.1. Step-by-Step Checks

1. Recipients and **actual locations** of storage, access, support, and subprocessors.
2. Controller/processor roles per activity.
3. Data categories, identifiability, and sensitivity.
4. Applicable legal conditions and transfer mechanisms.
5. Recipient scope needed for the purpose.
6. Encryption, key management, access controls, and audits.
7. Retention, subject rights, and coordination.
8. Data reduction or alternative processing methods.

### 27.2. Do Not Infer Storage Location from Hostnames

An endpoint on an organization's own domain may route through a processor in another region, and an international domain does not reveal all storage sites. **Cross-check architecture, contracts, and live config**, not just the browser network tab.

### 27.3. Do Not Treat Pseudonymization as an Automatic Exemption

If linkage keys exist or the recipient holds auxiliary data, information may remain personal data. Transfer and protection obligations may continue to apply.

## 28. Consent, Objection, and Purpose Limits When Sharing

When sharing relies on a condition such as **valid consent** where applicable, the system must verify that condition prior to the corresponding action.

### 28.1. Avoid a Single `consent_all` Variable

~~~text
core_transactional_email       -> separate purpose/condition
optional_marketing             -> separate purpose/condition
optional_analytics             -> separate purpose/condition
optional_recommendation        -> separate purpose/condition
security_incident_operations   -> separate purpose/condition
~~~

Declining marketing should not automatically interrupt essential system notifications under another basis; conversely, permission to send transactional mail **does not authorize** sharing email for optional ads.

### 28.2. Before Sending, Query the Active Purpose's Conditions

~~~text
verify(subject, purpose, recipient, action, current_state):
    check_purpose_and_lawful_condition_review()
    check_recipient_scope()
    check_data_fields_approved_for_purpose()
    check_subject_or_category_restrictions()
    check_current_required_choice_when_applicable()
    check_release_version_and_time_constraints()
    return bounded_authorization_or_deny
~~~

Illustrative pseudocode does not determine which basis fits an organization. A **consent ledger** does not replace evaluating purpose and consent validity.

### 28.3. Delayed Queues and Choice Changes

A queued webhook may execute after the learner **withdraws a choice**, changes purposes, or deletes an account. Set rules for replay/queued events under law and contracts, **re-checking conditions at consumer/send time** where needed rather than letting event creation authorize sending forever.

### 28.4. Choices Do Not Retroactively Edit Already-Sent Data

Withdrawing consent may affect future processing under law, while previously transferred copies require separate evaluation and fulfillment of relevant obligations. Do not promise copies across all recipients vanish immediately without evidence and legal conditions.

## 29. Data Subject Rights Once Data Has Been Shared

Privacy workflows may need to know **which fields were shared, with whom, when, and for what purpose** to fulfill access, erasure, rectification, or restriction rights under applicable conditions.

### 29.1. Purpose-Scoped Disclosure Inventory

| Governance Field | Why Needed |
| --- | --- |
| Purpose ID | Identifies reason for sharing |
| Recipient/entity | Knows who received and role |
| Contract version | Knows approved field set |
| Data categories | Knows relevant data types |
| Subject scope | Knows affected individuals or groups |
| Timestamp/period | Distinguishes versions and periods |
| Delivery method | API, batch, webhook, SDK, file |
| Retention/deletion | Tracks lifecycle at recipient |
| Rights contact/process | Coordinates requests per role |
| Evidence reference | Proves via minimal metadata |

### 29.2. Do Not Build a Disclosure Inventory Containing Full Payloads

To prove **email + template_id was sent**, audit logs rarely need full learner profiles. Store **case/contract IDs, field names, protected subject references, destinations, and outcomes**, with appropriate access, retention, and precision.

### 29.3. DSARs and Third-Party Data

An access request may entitle a copy of data relating to the subject, yet does not automatically permit disclosing others' information in the same record. Review **valid exceptions, others' rights, redaction, and statutory rules**; do not arbitrarily refuse an entire record because a third-party snippet appears.

### 29.4. Transparency Regarding Recipients

A privacy notice may need to describe recipient categories/processing activities per law. Yet **publishing a notice** does not replace processing conditions, and last year's accurate notice may no longer reflect new SDKs/vendors. Field minimization helps keep descriptions aligned with behavior.

## 30. Retention and Deletion After Sharing

A sent copy may remain in:

- Recipient's primary systems.
- Retry and dead-letter queues.
- API/webhook logs.
- Backups, archives, snapshots.
- Analytics data, models, feature stores.
- Exports emailed or saved on staff devices.
- Session replay and error-tracking mechanisms.
- Subprocessor systems.

### 30.1. Link Data Fields to Lifecycles

Beyond **allowed_fields**, define **retention/purpose, cleanup, access rights, derived data, and deletion/restriction workflows**. A vendor allowed to receive emails for mailing does not automatically need to keep them forever once delivery completes.

### 30.2. Handling Valid Retention Obligations

Data may need retention for legal obligations, disputes, or exceptions. Restrict **purpose and usage rights**; do not keep using retained data for new activities just because it remains stored.

### 30.3. Verifying Deletion

A **deleted=true** callback may reflect only the primary database. Clarify scope, storage locations, vendor duties, copies, and restore behavior; do not promise permanent deletion of all copies without conditions/evidence.

### 30.4. Early Minimization Reduces Deletion Debt

If health notes were never sent to the email vendor, the organization never needs to hunt down a health-note copy inside that vendor's logs. **Preventing excess sharing beats chasing deletions post-incident.**

## 31. Risk-Based Approval and Separation of Duties

Two signatures are not needed for every self-service API response. However, new, sensitive, hard-to-retract, or large-scale sharing may require **maker–checker and specialist review**.

### 31.1. Illustrative Approval Matrix

| Scenario | Primary Risk | Suggested Control |
| --- | --- | --- |
| Learner views select fields of own profile | Wrong subject/session | Auth, backend authorization, field projection |
| Transactional API under approved contract | Schema drift | Contract, tests, monitoring; no manual per-request approval |
| Template update adding sensitive variables | Content exposure | Purpose/field review, pre-release gate |
| Exporting many learners for a school | Cross-tenant and excess fields | Authorized approver, independent verification by risk |
| New vendor receiving sensitive data | Hard-to-control copies | Legal/privacy/security/data owner review and proper approval |
| Switching from stats to individual list | Re-identification, different purpose | Re-assess basis, necessity, notice, and PIA/DPIA as needed |
| Emergency halt of leaking sharing path | Delayed containment | Scoped emergency access, audit, post-review |

### 31.2. Roles to Distinguish

- **Requester:** states sharing goal.
- **Data/business owner:** defines needed scope and decides within authority.
- **Appropriate privacy/legal/DPO:** advises/assesses basis, rights, duties, and risks.
- **Security/IAM:** inspects channels, permissions, secrets, audits.
- **Developer/operator:** builds and runs data per contract.
- **Independent reviewer/auditor:** checks evidence and bypass paths.

Do not automatically make the **DPO the decision-maker for all purposes/sharing**. Under GDPR, respect DPO role and independence, including avoiding conflicts of interest under Articles 38–39 where applicable.

### 31.3. Preventing Self-Approval

Someone creating a multi-user export request requiring independent review should not self-approve it, swap the recipient, and delete audits. Bind **requester, approver, approval version, scope, executor, and recipient**.

## 32. Data Sharing Approvals Must Lock Approved Content

Approving "send email and completion status to Vendor A" does not permit an engineer to add **grades, birth date, and risk labels** to the payload.

### 32.1. Parameters Bound to an Approval

~~~yaml
sharing_case_id: case-example-041
purpose_id: approved_certificate_check
recipient_id: approved_partner_a
action: verify_certificate
tenant_scope: school-a
subject_scope: exact_requested_verified_subject
allowed_output:
  - certificate_valid
  - approved_issue_date_if_needed
forbidden_output:
  - birth_date
  - health_notes
  - complete_grades
  - marketing_profile
approval:
  version: 7
  expires: governed_by_case_policy
execution:
  policy_version_must_match: true
  no_recipient_or_field_extension: true
verification:
  response_schema_and_delivery_channel: required
audit:
  store_metadata_not_raw_profile: true
~~~

This is a learning sample, not a real approval form. Placeholders must be completed and enforced in the backend.

### 32.2. Execution Invariants

~~~text
execution.recipient == approval.recipient
execution.purpose == approval.purpose
execution.subject_scope subset_of approval.subject_scope
execution.fields subset_of approval.allowed_fields
execution.tenant == approval.tenant
execution.contract_version == approval.contract_version
execution.valid_at_execution_time == true
~~~

If a mandatory condition is missing, **do not widen scope to "get the job done."** Fail or route through proper review.

### 32.3. Email Approval Does Not Cover Arbitrary Attachments

Template content, attachments, metadata, and links must lie within scope. A new attachment can expand data categories even when JSON variables stay unchanged.

## 33. Policy Controls by Role, Attribute, and Purpose

A technical condition set typically evaluates:

- **Principal:** which user/service sends?
- **Action:** share, disclose, export, sync, publish?
- **Subject/tenant:** whose data, which organization?
- **Purpose:** approved processing purpose?
- **Recipient:** which recipient and role?
- **Data classification:** ordinary, sensitive, third-party?
- **Field set:** which attributes are permitted?
- **Context:** case, duration, choice, approval, authentication strength?
- **Obligations:** redact, aggregate, log, expire, notify, or require review?

### 33.1. Do Not Use `vendor_read_all` for Every Case

An email service account only needs **send_reminder**. A certificate verification service only needs **check_certificate**. Give two API keys separate scopes rather than sharing full-profile access for convenience.

### 33.2. Service Accounts Need Subject/Tenant Scopes Too

Humans are not the only source of over-access. Batch jobs with admin accounts can pull multi-tenant data and combine it. Enforce permissions and scope at **source queries, queues, transforms, and destinations**.

### 33.3. Policies Must Not Trust Client-Declared Purposes

Header **X-Purpose: research** cannot bypass field limits. Purposes must bind to **features, contracts, workflows, and trusted authorities**.

### 33.4. Fail Closed for Sensitive Data

If contracts, classifications, or approvals fail to load, a high-risk sharing job should **stop or require review**, rather than emitting full objects to avoid disruption. Maintain recovery mechanisms/SLAs and controlled emergency paths.

## 34. How to Prove Only Approved Fields Reached the Recipient

A signed contract is insufficient evidence. Inspect **payloads at every meaningful point**:

~~~mermaid
flowchart LR
    A[Data contract] --> B[Producer payload]
    B --> C[Gateway/serializer]
    C --> D[Network egress]
    D --> E[Vendor ingress]
    E --> F[Vendor stored/forwarded representation]
    A --> G[Schema tests]
    G --> B
    C --> H[Policy logs]
    D --> I[Network tests]
    E --> J[Vendor checks]
~~~

### 34.1. Reading Results at the Right Scope

- **Unit test:** DTO builder outputs only allowlisted fields.
- **Integration test:** gateway rejects `additionalProperties`.
- **Network test:** live requests carry no forbidden fields/metadata.
- **Vendor test:** test workspace receives exact contract without auto-capturing extra data.
- **Runtime test:** running flow on specific build/config still matches.
- **Lifecycle test:** retention and copies obey scope.

### 34.2. Absence in Frontend Network Is Not Enough

If the backend calls a vendor server-to-server, browser DevTools will not show that request. Inspect **server egress, controlled connector logs, vendor ingress, and actual data flows**.

### 34.3. Do Not Accept "Payload Is Encrypted" as a Reason to Skip Tests

Inspect **before encryption or at authorized test endpoints** using synthetic data to verify schemas, without decrypting or interfering with unauthorized flows.

## 35. Negative Testing: Intentionally Adding Forbidden Fields

Privacy testing must prove the system **rejects wrong attributes**, not just succeeds on valid payloads.

### 35.1. Out-of-Contract Field Scenario

~~~gherkin
Feature: Strict field allowlist for email vendor

Scenario: A new sensitive property appears in an internal profile
  Given an approved email vendor contract allows only address and template
  And a synthetic learner profile includes health_note
  When the course reminder is sent
  Then health_note is not sent, logged, queued or included in attachments
  And the vendor receives only fields allowed by the approved schema
  And sending ordinary reminders remains functional
~~~

### 35.2. Nested Field Scenario

~~~gherkin
Scenario: Unknown nested property is rejected
  Given the approved event schema has metadata.course_code only
  When the producer adds metadata.debug.personal_email
  Then the producer or egress gate blocks the unapproved property
  And the result is observable without recording its raw value
~~~

### 35.3. Changed Recipient Scenario

~~~gherkin
Scenario: Changing the recipient invalidates bounded approval
  Given export case version 3 approves recipient A and fields X,Y
  When the executor changes recipient to B
  Then the existing approval cannot authorize delivery to B
  And the request follows reassessment or denial according to policy
~~~

### 35.4. Test System Error Paths Too

An endpoint may fail and attach the **full profile inside error diagnostics**. Test **4xx, 5xx, retries, batch partial failures, tracing, and dead-letter queues**.

## 36. Sample Test Matrix: Field-Level Disclosure

| ID | Scenario | Inspection Point | Expected Outcome |
| --- | --- | --- | --- |
| SHF-01 | Email vendor receives reminder | DTO/network/vendor | Only approved fields |
| SHF-02 | Add `health_note` to ORM | Producer/gateway | Does not auto-enter payload |
| SHF-03 | Add nested `debug_data` | Schema validator | Rejected/stripped pre-egress |
| SHF-04 | Email placed in URL query | Network/logs | Not sent outside contract |
| SHF-05 | Authorization header forwarded | Gateway/vendor | Secret not transmitted |
| SHF-06 | Session replay on sensitive form | SDK/network | Forbidden fields uncaptured outside conditions |
| SHF-07 | New field in analytics event | CI/network | Triggers review, blocks unapproved |
| SHF-08 | Share another tenant's data | API/ETL | DENY, no out-of-scope send |
| SHF-09 | CSV export has hidden column | Generated file | No out-of-allowlist columns/ranges |
| SHF-10 | XLSX contains hidden sheet | File inspection | No excess data |
| SHF-11 | PDF redaction covers text visually only | File content | Forbidden data layer removed |
| SHF-12 | Image contains EXIF GPS | File metadata | Stripped or reduced per contract |
| SHF-13 | BI query pulls raw rows when aggregates suffice | Warehouse/export | Query/scope restricted |
| SHF-14 | One-person group aggregate | Analytics/report | Reverse-inference assessment applied |
| SHF-15 | Send hashed email instead of email | Partner matching | Not treated as anonymous/auto-permitted |
| SHF-16 | Queue replay after purpose change | Consumer/egress | Active conditions checked |
| SHF-17 | Vendor SDK auto-enrichment | Network/vendor | Does not exceed reviewed contract |
| SHF-18 | RAG inserts Person B's doc into A's prompt | Retrieval/model request | Blocked before sharing |
| SHF-19 | DSAR export includes third-party data | Export/review | Handled per rights/exceptions and redaction |
| SHF-20 | Approval expired | Export job | Stale approval rejected |
| SHF-21 | Approver edits fields post-approval | Workflow | Prior version invalidated |
| SHF-22 | Bulk export split into small requests | Usage monitoring | Total scope exceedance detected |
| SHF-23 | Service token exceeds purpose | Vendor adapter | DENY |
| SHF-24 | Vendor upgrades API version | Contract/release | Does not auto-add fields |
| SHF-25 | Request body written to logs | Observability | Forbidden raw data unlogged |
| SHF-26 | Temporary export file expires | Storage/cleanup | Disposed per approved schedule |
| SHF-27 | Backup restore recovers erased record | Lifecycle/reconciliation | Does not reactivate out of condition |
| SHF-28 | User withdraws consequential choice | Event/recipient | Activity stops per statutory conditions |
| SHF-29 | Vendor sends data to new subprocessor | Vendor governance | Only under evaluated conditions |
| SHF-30 | User downloads basic own profile | Self-service API | Subject-only data, no overexposure |

Run tests with **synthetic accounts/data** in authorized environments and endpoints. Never probe real user data of another tenant to "prove" a bug.

## 37. Automated Testing: Verifying Approved Field Sets

### 37.1. Field-Path Check Pseudocode

~~~javascript
// Illustrative logic; do not use directly without completing the parser.
const approved = new Set([
  "email_address",
  "template_id",
  "scheduled_time_label"
]);

function assertApprovedPayload(payload) {
  const observed = collectLeafFieldPathsRecursively(payload);

  const unexpected = observed.filter(path => !approved.has(path));
  if (unexpected.length > 0) {
    throw new Error("FIELD_ALLOWLIST_VIOLATION");
  }
  return true;
}
~~~

`collectLeafFieldPathsRecursively` must handle arrays, nested objects, nulls, dynamic keys, and cyclic references per environment. Tests must also verify **values, recipients, scope, metadata, serialization, and file contents**.

### 37.2. Why Comparing Field Names Alone Is Insufficient

Field **note** may hold health data. Field **external_user_id** may be a global identifier; field **course_title** may reveal sensitive interests. Perform **semantic reviews and content tests** using synthetic markers.

### 37.3. Differential Testing Across Versions

When releasing v2 to v3, record:

~~~text
Allowed v2: email_address, template_id
Observed v2: email_address, template_id
Allowed v3: email_address, template_id
Observed v3: email_address, template_id, device_id
Result: FAIL - unexpected device_id introduced in v3
Action: block release; identify SDK/serializer change; retest
~~~

### 37.4. Protecting Test Artifacts

You need not store raw payloads containing secrets to compute diffs. Prefer **field paths, data categories, synthetic markers, rule IDs, build versions, and outcomes**. When detailed captures must be kept for investigation, govern access and retention.

## 38. CI/CD Gates and Schema Evolution

Every change affecting outbound data should undergo a **data-sharing impact check**:

- Adding fields to DTOs/events/schemas.
- Changing serializers, SDKs, webhooks, or queue formats.
- Updating dependencies that auto-inject metadata.
- Changing vendors/recipients/subprocessors.
- Enabling feature flags or auto-tracking.
- Changing report, upload, or PDF generation.
- Adding AI features, indexes, or model providers.
- Changing data/tenant/subject relationships.
- Changing purposes or choice states.
- Extending retention periods or sharing frequency.
- Adding sensitive fields to internal sources.
- Broadening query/export conditions or adding GraphQL resolvers.

### 38.1. Suggested Release Gate

~~~text
1. detect_schema_and_destination_changes()
2. compare_against_purpose_recipient_contracts()
3. require_review_for_new_fields_or_purposes()
4. run_strict_projection_and_nested_field_tests()
5. run_authorization_subject_tenant_tests()
6. inspect_synthetic_network_requests_and_headers()
7. inspect_files_and_generated_artifacts()
8. verify_vendor_test_workspace_configuration()
9. confirm_retention_and_rights_dependencies()
10. bind_approval_to_build_and_contract_version()
11. block_release_on_unresolved_high_risk_violation()
~~~

### 38.2. Do Not Rely Solely on Unit Tests

Unit tests verify DTO builders, yet **direct-to-vendor** SDKs, CDNs, and server-to-server connectors can emit out-of-contract metadata. Require E2E and runtime verification commensurate with risk.

### 38.3. Do Not Use a Single "Privacy Approved" Checkbox

Reviews must examine **field diffs, purposes, subjects, recipients, derived data, durations, and test evidence**. An auto-ticked flag proves no control effectiveness.

## 39. Runtime Monitoring: Detecting Out-of-Contract Field Sharing

Post-deployment, flows can shift via remote vendor config, auto-updating SDKs, feature flags, new jobs, or parser changes.

### 39.1. What to Monitor

| Metric | What to Observe | What Not to Store |
| --- | --- | --- |
| Out-of-allowlist field paths | Schema drift | Raw values of forbidden fields |
| New destinations | Unapproved recipients | Record contents |
| Payload rejection rate | Broken contracts or producers | Full request bodies |
| Records sent beyond scope | Over-sharing subjects | Full user lists when unneeded |
| Sensitive fields in events | Exposure risk | Raw health text |
| Vendor config changes | Auto-enrichment shifts | Tokens/secrets |
| Delayed retry/send rate | Purpose state and duplication | Raw queue payloads |
| Overdue retention exceptions | Copies kept longer than needed | Payload copies |
| Downloads after revocation | Permissions failed to expire | Downloaded files |
| Completed contract reviews | Governance | Unneeded reviewer personal info |
| Failed vendor DSAR coordination | Post-sharing rights | Raw DSAR dossiers |

### 39.2. Monitoring Does Not Replace Prevention

Detecting an email reached a vendor outside contract **arrives after disclosure**. Prioritize blocking at producers/gateways while monitoring runtime for residual drift.

### 39.3. Measuring Monitoring Coverage

Monitoring limited to first-party APIs **misses SDKs transmitting directly to third parties**. Reports must state **which sources, destinations, and environments were observed**, rather than extrapolating from one layer to the entire system.

## 40. Auditing Proves What Was Sent Without Copying What Was Sent

A useful disclosure audit should answer:

- Who/which service initiated?
- Which action, case, and purpose?
- Who was the actual recipient?
- What subject/tenant scope?
- Which **contract/version and field list**?
- Timestamp, environment, delivery method?
- How was it approved and verified?
- How many succeeded/failed/retried?
- What temporary copies, TTLs, and rights requests exist?
- Are there anomalies/exceptions needing review?

### 40.1. Metadata-Level Evidence

~~~json
{
  "disclosure_case_ref": "synthetic-case-041",
  "purpose_id": "transactional_course_reminder",
  "contract_version": "vendor-email-course-reminder-v1",
  "recipient_ref": "approved-email-processor",
  "allowed_field_paths": [
    "email_address",
    "template_id",
    "scheduled_time_label"
  ],
  "record_count": 1,
  "result": "delivered_to_approved_endpoint",
  "raw_payload_stored_in_audit": false
}
~~~

Examples do not waive checking whether **recipient_ref** and **case ID** indirectly relate to individuals; audits still require access and retention controls.

### 40.2. Tamper-Evident Audits

Users authorized to send exports should not be able to arbitrarily alter or delete their own trails. Enforce **separation of duties, version control, retention, and tamper detection**, especially for high-risk data.

## 41. Recipient Requests Additional Fields: How to Decide?

A recipient may say: "We need date of birth, gender, school name, and grades to improve accuracy." Never treat this as sufficient justification on its own.

### 41.1. Change Evaluation Process

1. **State required outcome:** What difference will the recipient produce?
2. **Justify each field:** How does it alter the outcome?
3. **Compare alternatives:** Can age group, eligibility, statistics, or short-lived codes be sent instead?
4. **Assess sensitivity and linkage:** Does the new field strengthen identification or inference?
5. **Check basis/conditions and notice:** Does the purpose cover it?
6. **Check roles and recipients:** Are there new subprocessors/processing regions?
7. **Check retention/rights:** How will the recipient retain data and fulfill DSARs?
8. **Assess impact:** PIA/DPIA where conditions apply.
9. **Approve new contract:** With appropriate owner/authority.
10. **Test and release:** Never forward new fields prior to review.

### 41.2. Refusal Is a Valid Governance Outcome

Not every new request requires a technical workaround. If the recipient fails to prove field necessity or the purpose is invalid, the right answer may be **do not send that field** or **do not deploy the integration**.

### 41.3. Never Use KPIs as Excuses for Unlimited Expansion

"Increase conversion" or "better analytics" must be made concrete, risk-assessed, and conditioned—not used by default to justify sending all learner data to every partner.

## 42. Managing Time-Bound Exceptions and Emergency Access

Cases may arise where law compels disclosure, an incident demands urgent coordination, or a legacy system lacks full projection support.

### 42.1. What an Exception Requires

- Affected policy/contract/clause.
- Basis, rationale, and exact scope.
- Recipient, data categories, and added fields.
- Expiration date and termination conditions.
- Risk and individual-harm assessment.
- Compensating controls (encryption, access limits, channels, logging, post-review).
- Authorized approver.
- Accountability to remediate/close the exception.
- Evidence and re-testing plan.

### 42.2. Never Use Exceptions to Legalize Unlawful Acts

A manager can accept risk within permitted bounds, yet cannot approve prohibited activities or waive statutory duties. **Stop/redesign or handle via proper legal mechanisms**, rather than simply signing an exemption.

### 42.3. Break-Glass Is Not "Send the Entire Database"

If urgent disclosure is needed under authorized procedures, still restrict to **the right person, right task, right data, right channel**, log audits, and conduct post-review. Never issue a non-expiring **export_all_unlimited** account.

## 43. Inference Risks and Combining Benign-Looking Fields

Fields that seem harmless individually can combine to identify individuals or enable sensitive inferences.

### 43.1. Examples

| Shared Fields | Combination/Inference Possibility |
| --- | --- |
| class_id + rare_course_title + timestamp | Deduce learner in a very small class |
| age_band + postcode + institution | Identify within a rare cohort |
| pseudonymous_id + event stream | Track individuals across sessions |
| support_code + learner name | Infer sensitive support needs |
| eligibility=false + category | Infer personal circumstances unneeded by recipient |
| course_progress + payment_status | Predict private circumstances or outcomes |
| approximate_location + exact_time | Infer exact location across data points |
| embedding + source metadata | Link or expose source information |

### 43.2. Field Minimization Must Evaluate the **Set**, Not Just Single Fields

Approving each field in isolation is insufficient when the **combination** creates new information. Consider auxiliary sources available to the recipient, small-group data, temporal inference, and reuse purposes.

### 43.3. Aggregates Can Still Expose Individuals

A group table with only one learner in a rare class reveals that person's score. Assess **group size, reverse inference, repeated queries, and presentation**, rather than calling aggregates anonymous by default.

## 44. Case Study: LearnPulse Platform Integrating Three Vendors

### 44.1. Hypothetical Context

**LearnPulse** serves multiple schools and enterprises, holding:

- Learners, teachers, parents/representatives per conditions.
- Account profiles, progress, submissions, grades.
- Accessibility support notes, support chats.
- Optional analytics SDK.
- Email provider, certificate verifier, and AI recommendation tool.
- Warehouse, logs, caches, backups, and DSAR portal.

Developers used one **LearnerProfile** object across all integrations, so recipients received unneeded fields.

### 44.2. Actual Requirements of Each Party

| Recipient | Output Needed | Fields Likely Sufficient | Fields to Exclude from Payload |
| --- | --- | --- | --- |
| Email provider | Send study reminders | Recipient address, template, formatted time | Grades, health, chat history, device ID |
| Certificate checker | Confirm valid certificate | Scoped lookup token, valid flag, minimal cert info | Full profile, individual grades, birth date if unneeded |
| AI recommendation | Suggest next lesson | Learning goals, completed lessons, relevant context | Email, raw support chats, health notes, marketing ID |

These are **educational proposals**; exact fields still require checking functionality, law, and real recipients. Sometimes certificates need names for verification or email providers need names for evaluated personalization; prove necessity per field rather than applying a blanket list.

### 44.3. Findings Identified

| Finding | Observation | Risk |
| --- | --- | --- |
| LP-01 | Email vendor receives full learner object | Unneeded health/grade sharing |
| LP-02 | Certificate API returns `date_of_birth` when only `valid` needed | Exposes exact age |
| LP-03 | AI prompt embeds all 40 support chats | Third-party and sensitive info enters model |
| LP-04 | Analytics SDK sends email in URL | Identifier enters network/logs/referrers |
| LP-05 | Export CSV/XLSX contains hidden `raw students` tab | Recipient downloads more than visible |
| LP-06 | `student.updated` webhook sends full record on any edit | Continuous collection, data creep |
| LP-07 | Gateway blocks field but logs already kept raw request | Out-of-scope copy |
| LP-08 | New vendor config retains requests longer | Lifecycle exceeds assessment |
| LP-09 | Export job reads learners from other tenants | Cross-organization leak |
| LP-10 | Contract v2 signed yet deployed job still runs v1 | Missing evidence and version binding |

### 44.4. Redesign Approach

**Layer 1 – Business/privacy:** Define purposes, roles, and needed fields; align with law, contracts, notices, and rights; prioritize **not sharing** if internal results achieve the goal.

**Layer 2 – Architecture:** Build **one dedicated DTO per purpose/recipient**, with subject/tenant scope and data classification; allow needed fields only.

**Layer 3 – Enforcement:** Strict schemas at producer/gateway; scoped vendor tokens; APIs verify recipients and contracts; prohibit full-profile fallbacks.

**Layer 4 – Verification:** Test networks, serializers, file metadata, queues, vendor test workspaces, and logs using synthetic data.

**Layer 5 – Lifecycle:** Record minimal audits, clean temp files, enforce vendor retention, support DSAR/erasure/restriction.

**Layer 6 – Governance:** CI reviews when adding fields, SDKs, AI, or vendors; assign owners and periodic audits.

### 44.5. Before/After Comparison

~~~text
BEFORE
profile = getFullLearnerProfile()
vendor.send(profile)

AFTER
case = verifyApprovedPurposeAndRecipient()
source = getOnlyNeededData(case.subject, case.tenant)
payload = projectCaseSpecificApprovedFields(source, case.contract)
strictValidate(payload, case.contract)
sendToBoundRecipient(payload)
recordMinimalDisclosureEvidence()
~~~

### 44.6. Outcomes to Demonstrate

- Email provider receives no `health_note` or grades via requests, logs, events, or attachments.
- Certificate checker cannot pull full profiles via API parameters.
- AI retrieval strips out-of-subject/tenant data before constructing prompts.
- Webhooks/SDKs do not auto-append new fields.
- CSV/XLSX/PDF exports contain no unauthorized columns/tabs/metadata.
- Verification results cover permissions, retention, and relevant copies.
- Learners still receive valid notifications, certificates, and recommendations.
- Every recipient has a **contract version, owner, test evidence, and review trigger**.

## 45. Sub-Case: The Seemingly Harmless `course_name` Field

A school sends learner names and **course_name** to a reminder provider. Most courses have ordinary names, yet one sensitive course has only three learners.

### 45.1. Assessment

- Can the course title reveal a sensitive area?
- Is the **exact title** needed, or just "upcoming session"?
- Does the vendor know the learner's identity and school name?
- Does the content enter vendor emails, logs, or analytics?
- Could others see the email or lock-screen notification?
- Can a generic alert be sent with a link requiring learner login to view details?

### 45.2. Reducing Disclosure Even When a Field Is Valid

Use a template like **"You have a new study session; please open the app"** instead of placing sensitive course names in push/email alerts when unnecessary. Data reduction protects not only against vendor receipt, but also **anyone able to glance at the notification**.

## 46. Sub-Case: Aggregate Reports That Can Deduce One Person

A partner receives a table:

~~~text
School A, Specialized Class X, 1 learner, completion rate 0%
~~~

Despite lacking names or emails, the class has one person, so the recipient knows who is enrolled and their status. An **aggregate** table can still expose data if cohorts are too small or auxiliary sources exist.

### 46.1. Measures to Consider

- Merge groups to sufficient size where appropriate.
- Suppress/withhold statistics for overly small groups.
- Reduce granularity of class names or timeframes.
- Restrict overlapping queries enabling reverse deduction.
- Check whether the recipient holds class roster data.
- Evaluate whether the partner needs group-level reporting at that level.

No single **group threshold** fits every context. Decisions depend on risk, methodology, and current requirements.

## 47. When Excess-Field Sending Is Detected: Handle Already-Sent Copies Too

QA discovers a marketing event has been sending **emails and support notes** for several weeks, despite the contract permitting only course-category events.

### 47.1. Response Flow

~~~mermaid
flowchart TD
    A[Out-of-contract field detected] --> B[Block/suspend sending path as appropriate]
    B --> C[Preserve minimal evidence]
    C --> D[Define scope, data types, subjects, period]
    D --> E[Assess vendor, subprocessors, and copies]
    E --> F[Privacy/legal/security assess duties/impact]
    F --> G[Fix producer, gateway, queue, logs]
    G --> H[Handle received data per law/contract]
    H --> I[Retest end-to-end and review notices/PIA]
    I --> J[Close issue with evidence, owner, monitoring]
~~~

### 47.2. Do Not Just Delete a Field in Code

Copies at the vendor may remain in **databases, logs, backups, analytics, or subprocessors**. Assess responsibility and remediation capability based on the recipient's role. Rollback stops future flow; it does not prove past copies vanished.

### 47.3. Do Not Blindly Purge Evidence

When preservation or incident handling applies, retain information appropriately in protected systems. Never create widespread copies of sensitive data for broad reporting, nor delete all logs before analyzing obligations.

### 47.4. Do Not Equate Every Bug with a Data Breach

An excess field blocked by the gateway before reaching the recipient may be a **control failure** without personal data disclosure. Conversely, excess fields received by a partner may trigger incident assessment and notification duties depending on law. Base conclusions on **actual path and impact**.

## 48. PIA/DPIA for Expanding Shared Data

When an integration requests additional personal data or expands recipients, screen for **Privacy Impact Assessment (PIA)** or **DPIA where legally required**.

### 48.1. Signals Requiring Deep Assessment

- Health data, children, or vulnerable groups.
- Very large numbers of individuals.
- Linking multi-source data with persistent identifiers.
- Sensitive behavioral or continuous location data.
- AI inference and decisions with significant impact.
- Data sent to numerous processors/subprocessors.
- International transfers or multi-region access with notable risk.
- Inability to enforce rights/restriction/deletion across recipients.
- Recipients having secondary purposes or high re-identification capability.
- New fields increasing discrimination or unintended-publication risk.

### 48.2. Analyze Harm, Not Just Field Counts

One **medical_assistance_required** field can cause greater harm than 20 low-sensitivity technical metadata fields. Evaluate **who learns what, what they can do with it, spreadability, duration, and human consequences**.

### 48.3. Compare Alternatives

In a PIA/DPIA, document alternatives:

1. Do not share; process internally.
2. Share outcomes or eligibility only.
3. Share aggregate data with reverse-inference controls.
4. Share pseudonymized data with separate limits/keys.
5. Share direct identifiers only if truly necessary and conditions are met.

Justify **why lower-data alternatives are insufficient** whenever choosing broader disclosure.

## 49. Operational Metrics for Field Minimization

| KPI/Control Metric | Governance Goal | Interpretation Limit |
| --- | --- | --- |
| % of integrations with purpose/recipient contracts | Coverage | Contracts may still misjudge necessity |
| % of fields tied to necessity rationale | Accountability | Generic excuses are insufficient |
| Count of unapproved fields blocked | Prevention effectiveness | Must check for pre-block leaks |
| Count of fields dropped post-review | Reduce data creep | Fewer fields does not always mean lower risk |
| % of strict-schema tests PASS | Enforcement | Does not measure untested direct-to-vendor flows |
| Count of unapproved destinations/regions | Recipient risk | Must inspect roles and real data |
| Count of payloads exceeding recipient scope | Data sharing incidents | More critical than total field counts |
| % of schema drift with owners | Responsiveness | Resolution time and risk level matter too |
| Count of properly approved bulk exports | Governance | Rubber-stamp reviews are ineffective |
| % of file exports scanned for metadata | Reduce hidden disclosure | Many non-file paths still exist |
| % of vendors supporting appropriate rights/erasure | Lifecycle | Need evidence, not just closed tickets |
| Count of overdue exceptions | Residual risk | May include high-risk exemptions |
| % of releases with contract-version binding | Change control | Runtime can still drift |
| Actual impact on learners | Impact | Cannot be replaced by technical KPI dashboards |

### 49.1. Do Not Blindly Optimize for "Fewest Fields Possible"

Some fields are needed to **prevent misdelivery, verify recipients, or fulfill rights**; do not strip them if doing so breaks the purpose and creates greater harm. The goal is the **minimal field set sufficient for valid, safe operation**, not emptying every payload.

## 50. Checklist: Approving a Data-Sharing Activity

### A. Purpose, Legal, and Roles

- [ ] Specific purpose has an owner and condition/basis assessment.
- [ ] Checked whether the goal can be achieved **without sharing personal data**.
- [ ] Recipients and legal roles identified per activity.
- [ ] Necessary contracts/agreements and responsibilities in place where applicable.
- [ ] Subprocessors, processing regions, and transfer conditions reviewed.
- [ ] Notice/transparency and user choices considered.
- [ ] High-risk/PIA/DPIA screening completed where relevant.

### B. Data Contract and Fields

- [ ] Every field has a necessity rationale for the task.
- [ ] Output-only, alias, generalization, or aggregation options considered.
- [ ] **Subject/row scope**, field scope, and time/frequency scope defined.
- [ ] Separate versioned contract per purpose/recipient.
- [ ] Nested JSON, arrays, and dynamic fields follow strict policies.
- [ ] URL, header, cookie, and filename metadata reviewed.
- [ ] Free text, attachments, and third-party data evaluated.
- [ ] Inferred/AI/embedding data not overlooked.
- [ ] Recipient linkability/re-identification potential assessed.
- [ ] No full ORM objects or `SELECT *` passed without valid justification.

### C. Execution and Permissions

- [ ] Backend/source queries select exact fields and exact tenants.
- [ ] API/gateway blocks unapproved fields before egress.
- [ ] Service accounts/vendor tokens have bounded actions and destinations.
- [ ] Approvals bind scope, recipient, version, and expiry.
- [ ] SoD and independent reviewers applied per risk level.
- [ ] SDKs/webhooks/ETL/GraphQL/reports/AI have matching enforcement.
- [ ] No direct-to-vendor bypass routes exist.
- [ ] Data is not logged/debugged out of purpose.
- [ ] Links, delivery channels, and recipients controlled.

### D. Testing and Lifecycle

- [ ] Live-like payloads tested using synthetic data.
- [ ] Tested extra fields, nested objects, error paths, and retries.
- [ ] Tested wrong subjects, cross-tenant, and recipient changes.
- [ ] File exports inspected for hidden content/metadata.
- [ ] Tested vendor SDK auto-collection/enrichment where relevant.
- [ ] Evidence tied to contract, build, environment, and measurement points.
- [ ] Runtime monitoring detects schema/destination drift.
- [ ] Retention, cleanup, rights/deletion, and vendor follow-up defined.
- [ ] Incident response ready if excess fields were already sent.
- [ ] Owner, review triggers, and review schedule established.

## 51. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "Recipient has a contract, so sending the whole profile is fine." | Contracts do not replace necessity, field minimization, and enforcement. |
| "API uses TLS, so sending any number of fields is safe." | TLS protects transit; it does not prove the recipient needs each field. |
| "Removing email makes it anonymous." | IDs, rare grades, timestamps, and hashes can still identify via linkage. |
| "Sending just a hash is no longer personal data." | Hashes can be persistent identifiers easily matched across lists. |
| "Backend filtering after receipt means no excess collection." | Data may already hit gateways, logs, or vendor proxies. |
| "Sending full objects avoids updating APIs." | Easily leaks new fields when internal schemas change. |
| "Blacklisting a few sensitive columns suffices." | New fields or nested properties can slip through. |
| "GraphQL returns only client-requested fields, so no AuthZ needed." | Clients can query other fields; resolvers need authorization. |
| "Metadata is not personal data." | URLs, IPs, cookies, and timestamps can link to individuals. |
| "Only column count needs reducing." | Subject count, frequency, precision, recipients, and retention matter too. |
| "Aggregates definitely cannot infer people." | Small cohorts or overlapping queries can identify individuals. |
| "Support codes aren't sensitive since they omit diagnoses." | Codes can reveal sensitive needs or traits. |
| "If the recipient doesn't use the field, there's no disclosure." | Receiving and storing fields is already a processing flow requiring review. |
| "One approval covers all future API versions." | Field/recipient/purpose changes require appropriate review. |
| "Consent for one purpose covers all sharing." | Purposes/conditions and recipients need separate evaluation. |
| "Turning off tracking UI clears vendor data." | Queues, background tasks, logs, and copies may remain. |
| "Inspecting only JSON bodies suffices." | URLs, headers, files, logs, and direct SDKs also disclose data. |
| "Short-lived download links guarantee the right person." | Links can be forwarded; bind authorization/recipient per risk. |
| "Blacking out names in PDF removes data." | Text layers, metadata, and attachments may persist. |
| "Processors handle retention completely on their own." | Controllers must assess duties/contracts and verify evidence. |
| "Minimal sharing always improves by stripping all IDs." | Limited IDs are sometimes needed to prevent misdelivery and support rights. |
| "DLP reports no PII, so we're compliant." | Classifications/inferences/field purposes and laws still require assessment. |
| "Last year's PASS report covers new releases." | SDKs, code, vendors, and purposes evolve. |
| "Rollback retracted data from recipients." | Already-delivered copies need separate handling per obligations and feasibility. |
| "DPO sign-off waives decision-makers' liability." | Advisory/oversight roles do not shift legal accountability. |

## 52. Self-Check Questions

**Q1.** Why should an email provider not receive full learner profiles just to send study reminders?

**Hint:** Only essential addresses/content variables are needed; extra fields increase disclosure, logging, storage, and secondary-use risks.

**Q2.** An API allowlists email, yet sends emails for all 100,000 users for a single-class task. Is it minimal?

**Hint:** No. Row/subject scope is needed alongside field scope.

**Q3.** Why can sharing only a `hashed_email` still constitute sharing personal data?

**Hint:** Hashes can be matched against other email lists and linked across sources.

**Q4.** A vendor only needs to know whether a learner is old enough. Is passing full date of birth necessary?

**Hint:** Consider an eligibility boolean or attribute proof, valid conditions, and rights.

**Q5.** A GraphQL endpoint lets clients select `health_note`. Why does the frontend hiding it still leave a gap?

**Hint:** Other clients can query directly; server-side field authorization is required.

**Q6.** Why must strict schemas inspect nested objects and dynamic properties?

**Hint:** Sensitive info can enter `metadata.debug` or `custom_properties` even when top-level fields are approved.

**Q7.** An XLSX export has only three visible columns, yet a hidden sheet holds data. What is the conclusion?

**Hint:** The file shared extra information; inspect all sheets/metadata/caches per format.

**Q8.** If email is absent from the JSON body yet appears in URL queries and referrers, does it meet the field contract?

**Hint:** No, if out of scope; check network metadata and actual recipients.

**Q9.** A webhook receives full profiles whenever a grade changes. What design reduces disclosure?

**Hint:** Purpose-built events, needed fields only, contracts, strict schemas, rate/scope limits, no full ORM objects.

**Q10.** A recipient requests adding a dropout-risk label to personalize emails. Can it be added freely because it is "just a string"?

**Hint:** No. Inferred labels can be sensitive/impactful; necessity, basis, recipient, and risk must be proven.

**Q11.** Why is checking the browser Network tab insufficient to prove no server-to-server sharing occurs?

**Hint:** Browsers do not observe backend egress, queues, and vendor ingestion directly.

**Q12.** When optional consent is withdrawn, why check webhooks sitting in queues?

**Hint:** Replays can continue processing for a stopped purpose if consumers fail to check current legal conditions.

**Q13.** A PDF has names covered with black rectangles. What else must be checked?

**Hint:** Text layers, metadata, comments, attachments, and final output.

**Q14.** Who holds authority to approve new fields, and is the DPO the default final approver?

**Hint:** Data/business owners decide within authority; privacy/legal/DPO advise/oversee appropriately; do not assign all purpose decisions to the DPO.

**Q15.** A policy approves 30 fields, yet a purpose needs only 2. Is testing compliance with the 30-field policy enough?

**Hint:** No. The contract itself may violate necessity; review purpose and fields beforehand.

**Q16.** A schema error was blocked at the gateway, yet raw requests were already logged. Can the entire control PASS?

**Hint:** Not yet. An out-of-scope copy sits in logs; check all processing points.

**Q17.** When discovering a vendor received excess fields for a month, is fixing the DTO enough?

**Hint:** No. Assess already-sent data/copies, recipients, duties, remediation, and re-testing.

**Q18.** Why does field minimization ease DSAR and retention burdens?

**Hint:** Fewer places hold personal copies needing lookup, access, deletion, or restriction under conditions.

## 53. Capstone Exercise: Selecting Minimal Fields When Sharing at AcademyConnect

**Context:** Hypothetical platform **AcademyConnect** serves 20 learning organizations. It holds accounts, progress, grades, certificates, accessibility support, chats, AI recommendations, analytics, logs, a data warehouse, and backups. There are four recipients:

1. **EmailFlow** sends study-schedule alerts.
2. **CertVerify** verifies certificate results.
3. **LearnInsights** provides aggregate course-completion reports.
4. **StudyAssist AI** recommends lessons based on context.

The platform currently sends a **StudentProfile** object containing:

~~~json
{
  "student_ref": "synthetic-student-041",
  "tenant_ref": "synthetic-school-a",
  "email": "student041@example.invalid",
  "display_name": "Test Learner",
  "birth_date": "2000-07-18",
  "phone": "000000000",
  "course_id": "COURSE-01",
  "course_name": "Sample Course",
  "progress_events": [
    {"lesson": "L1", "position": 0.8, "timestamp": "2026-01-01T10:00:00Z"}
  ],
  "final_grade": 85,
  "certificate_valid": true,
  "accessibility_note": "SYNTHETIC_PRIVATE_NOTE",
  "support_messages": ["SYNTHETIC_CHAT_TEXT"],
  "device_id": "synthetic-device",
  "marketing_choice": false,
  "ai_risk_segment": "needs_support"
}
~~~

### Current-State Findings

- EmailFlow holds `read_all_student_profiles` to build templates.
- CertVerify sees full birth date and grade while only returning validity status.
- LearnInsights receives raw per-learner events and aggregates itself; several classes have only one person.
- StudyAssist AI receives full support chats and profile contents.
- A direct-to-vendor SDK sends email in URLs on app launch.
- A student-update webhook sends the full object whenever any field changes.
- XLSX exports contain a hidden tab with accessibility support notes.
- Logging stores full request bodies.
- The sharing approver also holds rights to run exports and delete audits.
- One vendor increased default retention after a config update.
- The DSAR portal does not track data transferred to the three recipients.
- An engineer believes hashing emails exempts all personal data duties.

### Practical Tasks

1. **Data classification:** List every field, data type, sensitivity, and inference/combination potential.
2. **Purpose definition:** Write each recipient's concrete output, avoiding vague goals.
3. **Role assessment:** Determine controller/processor/independent controller accountability per activity under assumptions needing verification.
4. **Field necessity matrix:** For each party, list needed/unneeded fields and rationale.
5. **No-share proposals:** Find at least two tasks achievable via results/aggregates or internal processing.
6. **Dedicated DTOs:** Write four independent payload schemas per purpose.
7. **Row scope:** Specify which learners, tenants, timeframes, or cases belong to each flow.
8. **Precision/time:** Limit timestamps, event frequencies, and data windows where applicable.
9. **Nested data:** Prohibit freeform objects and out-of-contract attributes.
10. **APIs/SDKs:** Design gates blocking extra fields, URL/query leaks, and sensitive headers.
11. **Webhooks:** Replace full-profile events with use-case events including replay controls.
12. **File exports:** Check CSV/XLSX/PDF, hidden content, metadata, redaction, and filenames.
13. **AI:** Design RAG filtering, context selection, and minimal logging before models.
14. **Aggregation:** Assess single-learner classes and reverse-inference protections.
15. **Consent/purpose:** Separate transactional mail from optional analytics/marketing.
16. **Authority and SoD:** Define requester, reviewer, approver, operator, auditor, and conflict points.
17. **Contract governance:** Set versions, owners, review triggers, and blocking criteria.
18. **Testing:** Write at least 20 tests covering nested fields, direct-to-vendor SDKs, logs, wrong tenants, stale approvals, and vendor changes.
19. **Retention/vendors:** Map copies, handling deadlines, rights support, and evidence.
20. **PIA/DPIA:** List at least five impacts on individuals; assess children/sensitive groups if present.
21. **Monitoring:** Build metrics on unapproved fields, destination drift, exports, vendor follow-ups, and resolution times.
22. **Incident drill:** Describe handling when `accessibility_note` reached EmailFlow outside contract.
23. **Go/no-go:** Identify cases requiring pausing integration even when end-to-end email sending succeeds.
24. **Evidence:** Draft a report proving schema/payload compliance without storing unneeded raw personal profiles.

### Passing Criteria

The design must prove **each recipient receives only strictly needed fields**, within exact evaluated records and conditions, with concrete **enforcement points, tests, and evidence**. You cannot solve it by sending full profiles and asking vendors "not to use the rest." Identify **metadata, free text, inferred labels, copies, and third-party data**. The best option may be **transmitting no personal data** when goals can be met without it.

## 54. Key Takeaways

**Limiting data fields when sharing** is a practical expression of **Privacy by Design, data minimization, and purpose limitation**. The question is not "which columns does the organization hold?" but **"which attributes does this recipient need, for which task, about whom, at what granularity, for how long, and under what conditions?"**

Start with purpose and necessity; prefer **not sharing, sending results/aggregates, or reducing granularity** where appropriate. When personal data must be disclosed, enforce **per-recipient/per-purpose field allowlists, server-side projection, strict data contracts, subject/tenant scoping, access controls, payload testing, and minimal audits**. Do not overlook nested objects, URL/header metadata, SDKs, free text, file exports, AI context, logs, queues, backups, and processors. Every expansion of fields, recipients, or purposes requires re-assessment.

The ultimate goal is not merely **smaller payloads**, but **less exposure, fewer copies, lower risk of linkage/misuse, and clearer protection of individuals' rights**—backed by evidence that live systems truly enforce approved boundaries.
