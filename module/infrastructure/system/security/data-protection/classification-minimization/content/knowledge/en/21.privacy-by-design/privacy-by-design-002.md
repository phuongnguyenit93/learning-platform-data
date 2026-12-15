# Privacy by default: Protecting privacy from default configurations

A scheduling application lets users create accounts, receive notifications, track appointments, and share information with support staff. Upon initial setup, the app automatically makes profiles public, sends interaction histories to multiple SDKs, retains precise location data, and allows every internal employee to view notes. Settings toggles exist in the UI to disable sharing, but users must dig through multiple menus and may not even realize their data is already being processed.

This is a **default configuration** problem: privacy depends on users discovering and manually fixing an unprotected setup. **Privacy by default** requires the opposite approach: **even without additional user action**, the system processes only the data necessary for a specific purpose, with appropriate access scope, recipients, and retention; additional activities must pass valid conditions and choices before activation.

This lesson belongs to the **Privacy by design** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module’s scope is designing data classification and minimization policies from inventorying and sensitivity labeling to defining processing purposes and sharing scopes; learners apply masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

After this lesson, learners will be able to:

- Explain **privacy by default** and its relationship to **privacy by design**, data minimization, purpose limitation, least privilege, and data security.
- Identify **protective default settings** across forms, APIs, profiles, access permissions, analytics, logs, storage, sharing, and AI.
- Build a **purpose–data–operation–recipient–retention** matrix to decide which defaults are necessary for core functions and which activities require additional conditions.
- Design systems around **privacy-preserving defaults**, with valid, transparent, and easily changeable choice mechanisms rather than decorative toggle switches.
- Write policy configurations, pseudocode, and tests to ensure defaults are enforced across backend, SDKs, collectors, databases, and downstream systems.
- Address risks from **new configurations, legacy users, schema drift, feature flags, vendor changes, backup restores, and previously granted permissions**.

> **Legal scope:** Terms such as “data protection by design” and “by default” carry specific meanings under certain data protection frameworks. This lesson presents architectural and governance principles and does not conclude that a defaulted-off toggle, a consent form, or a sample retention period satisfies every legal requirement. Processing conditions and applicable obligations must be verified according to context, jurisdiction, sector, and organizational role.

## 1. What is privacy by default?

**Privacy by default** is the principle that a system is configured so that its **initial state already restricts data processing to what is necessary for each specific purpose**, without waiting for users to find and enable protective measures.

In engineering practice, this commonly manifests as four core boundaries:

1. **Amount of data collected:** do not require unneeded fields, attachments, or metadata.
2. **Scope of processing:** do not automatically reuse data for new purposes, combine, infer, or transfer it to out-of-scope systems.
3. **Retention duration:** do not retain indefinitely without a valid need and retention basis; enforce retention policies, end triggers, and proper deletion workflows.
4. **Accessibility:** do not automatically expose data to more people or recipients than necessary; in particular, never make personal data public to everyone by default.

These are **operational properties**, not merely UI appearance. An application showing “Share profile: Off” in settings while its API still returns the full profile to others **has not met the goal**.

### 1.1. “Default” spans many moments in time

Defaults do not happen only when a user creates an account. They also arise when:

- Creating a new record, file, or field.
- Creating a user group, role, or service account.
- Adding an SDK, analytics event, or auto-instrumentation.
- Connecting a vendor or enabling an AI feature.
- Creating a dashboard, API endpoint, export, or data-sharing link.
- Changing a schema version, feature flag, or policy.
- Provisioning a staging environment from production.
- Restoring a backup or recreating an account after a system failure.
- A user cancels an option, changes a purpose, or revokes previously granted permissions within applicable scope.

The system needs a **protective default state in every newly emerging flow**, not just one value set at registration.

### 1.2. Privacy by default does not mean denying everything

If a user books an appointment and chooses email confirmation, processing the email needed for that purpose can proceed when applicable conditions are met. Do not design “protective defaults” that prevent the system from delivering the service the user requested.

What must be avoided is **unnecessary expansion**: automatically collecting date of birth, enabling ad targeting from history, making profiles public, or sending notes to analytics tools without a corresponding need and condition.

## 2. How do privacy by design and privacy by default differ?

The two principles complement each other but have different focal points.

| Criterion | Privacy by design | Privacy by default |
|---|---|---|
| Core question | Is privacy integrated across the entire design and lifecycle? | Without extra user action, is the baseline configuration protective? |
| Scope | Architecture, processes, data maps, threat modeling, operations | Initial settings and automatic behavior of flows |
| Decisions | Should data be collected, who processes it, what controls are built upfront? | Which fields/permissions/SDKs/sharing/TTLs are active immediately? |
| Example | Build an aggregated view instead of exposing an identifiable table | Dashboard shows statistics only, disallowing raw data download by default |
| Typical mistake | Adding masking only after the product is finished | Leaving profiles public and expecting users to change them |
| Verification outcome | The system reduces risk across the lifecycle | The uncustomized state adheres to approved limits |

A product might claim **privacy by design** yet let session replay record form inputs right out of the box: that configuration still needs review. Conversely, turning off a few toggles does not replace designing deletion, retention, lineage, and purpose governance.

### 2.1. Relationship to security by default

**Security by default** typically focuses on account controls, authentication, encryption, hardening, and attack prevention. **Privacy by default** focuses on **whether this data needs to be processed at all and who truly needs to know**, even when all parties are validly authenticated.

For instance, an encrypted profile-photo store accessible only to company staff can still be overly broad if only a specific support team needs to view it. Encryption is necessary in many cases, but **it does not justify an improper processing scope**.

## 3. Four dimensions of protective defaults

### 3.1. Collect only necessary data by default

A booking form can start with service, time slot, and an appropriate contact method. Do not automatically ask for ID document numbers, continuous GPS, or identity photos merely because they might be useful later.

Review data entering the system **without input boxes** as well: IP addresses, device IDs, URL queries, headers, SDK events, crash reports, session replays, images, file metadata, and partner-sent data.

### 3.2. Process only for defined purposes by default

Contact data collected to send confirmations does not automatically become a marketing source. A notification request should not simultaneously log the email into a BI warehouse or logs just because a pipeline exists.

Purposes must be described concretely enough for the system to decide fields, records, operations, and recipients. A client-sent `purpose=marketing` parameter **is not proof** that the purpose was approved.

### 3.3. Bounded retention aligned with purpose by default

Temporary files, caches, debug traces, export files, and session data should have clear lifecycles. Do not default to `retention = forever` without a valid need and retention condition.

**Privacy by default does not mean deleting at the earliest second regardless of retention obligations.** Distinguish data whose purpose has ended from data that must be preserved under a valid requirement. Retention exceptions must be governed, scoped, and reviewed—not an infinite keep flag.

### 3.4. Restrict access and publication by default

A new profile should not be listed publicly or exposed to all employees unless needed. Shared links, buckets, dashboards, and document indexes need appropriate access states from creation.

When an account’s permissions are unverified, never infer membership in an authorized group. The protective default is typically **private/restricted**, granting narrow access only based on need, relationship, and purpose.

## 4. Determining default states by purpose

Do not design around the slogan “every toggle OFF” without business analysis. Build a **purpose → data → operation → initial configuration** matrix.

| Feature | Purpose | Appropriate default to consider | When can it expand? |
|---|---|---|---|
| Create appointment | Schedule booking | Only service, time slot, and needed contact | When another step genuinely needs more info and meets processing conditions |
| User profile | Account management | No public profile or contact list by default | Via authorized action, clear scope, and clear consequences |
| Send confirmation email | Order/schedule notification | Send only exact content to chosen channel | Other purposes require separate evaluation |
| Error analysis | Measure service quality | Log error codes, route templates, duration | Advanced debugging under a separate workflow |
| Product analytics | Measure permitted usage | Reduce granularity, limit identity and fields | Adding data requires purpose/condition review |
| Data export | Deliver approved data needs | Do not auto-generate full-table exports | Only with valid actor, purpose, scope, recipient, and retention |
| Document sharing | Support collaboration | Private or minimal group | Authorized user actively grants access |
| AI support assistant | Answer questions per permissions | Retrieve only in-scope documents | Expand corpus/tools/destinations only after review |
| Test data | Product testing | Synthetic data or non-sensitive fixtures | Real data only under approved procedures |
| Backup | System recovery | Protection matching source and defined duration | Lifecycle/copy changes require review |

This table **is not an absolute legal rulebook**. Each organization must evaluate core features, processing conditions, domain obligations, and user needs, then set defaults that fulfill the purpose with the least data necessary.

### 4.1. Do not pre-approve optional activities by default

Where **valid consent** is required under applicable law, pre-checked opt-in boxes may fail to meet consent conditions. However, **not all processing relies on consent**; some activities necessary for a service or other obligations may rely on different valid mechanisms.

Therefore, separate:

- **Mandatory processing to fulfill the defined core purpose**, with corresponding processing conditions.
- **Optional processing or independent purposes** requiring appropriate authorization/approval mechanisms before enabling.
- **Preferences** such as notification channels or public visibility, which can change without being mistaken for an automatic legal basis.

A toggle does not replace a privacy notice, purpose registry, backend checks, or withdrawal handling.

## 5. Privacy-preserving defaults in UI/UX

Interface design must help users **understand the current state and the consequences of changes**, rather than forcing them to hunt through hidden menus to protect their information.

### 5.1. Principles for viewing and sharing permissions

- New profiles or documents start with appropriately **restricted visibility** at creation.
- Do not automatically enable public sharing links when a user uploads a file.
- Show **who will see the data** before the user confirms publication.
- Actions expanding recipients must display exact scope instead of vague phrases like “improve experience.”
- Do not bundle multiple unrelated purposes into a single toggle.
- Provide ways to narrow permissions or revoke sharing within system capabilities and applicable obligations.
- If downloaded copies already reside outside the system, the UI must not falsely promise that clicking “Stop sharing” deletes all external copies.

### 5.2. Privacy-related dark patterns

Patterns that easily distort user choice include:

1. A prominent “Accept all” button while restrictive choices are hidden or cumbersome.
2. Optional choices pre-enabled without separating them from mandatory functions.
3. Generic descriptions like “personalization” that actually share data across numerous vendors.
4. Making it harder to change or withdraw a choice than to enable it when withdrawal capability is required.
5. Forcing users to supply more data than needed for the service without a valid reason.
6. Scary warnings threatening broken functionality when users decline an activity unnecessary for that function.

To design properly, review **copy, interaction order, comprehensibility, and consistency with actual permissions**. Do not inspect toggle colors alone and declare the UX privacy-protective.

### 5.3. Example state for a profile page

| Attribute | Reference default value | How to change |
|---|---|---|
| Profile discoverability by outsiders | Off | Only when sharing has a valid mechanism and clear description |
| Share email with other users | No | Only for appropriate recipients/scope |
| Send requested functional emails | Enabled per feature need and processing conditions | Control contact channels within business limits |
| Send info for optional advertising | Not enabled automatically | Only after applicable authorization/approval process |
| Raw data download by any staff | No | Role- and task-approved permissions |
| Record session replay with form contents | No | Special observability program must evaluate and protect |

This table describes **product states to consider**, not a substitute for specific legal requirements.

## 6. Defaults at the API: accept and return only exact fields

A frontend may hide a field while the backend still accepts the payload, writes it to the database, or serializes it into responses. Protective defaults must therefore start **at the API contract and data layer**, not just CSS or JavaScript.

### 6.1. Purpose-scoped request schemas

Minimal booking request example:

~~~json
{
  "service_id": "service-demo",
  "appointment_time": "2026-12-05T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid"
}
~~~

Out-of-scope request:

~~~json
{
  "service_id": "service-demo",
  "appointment_time": "2026-12-05T09:00:00+07:00",
  "contact_channel": "email",
  "contact_email": "demo@example.invalid",
  "identity_document_number": "DEMO-NOT-NEEDED",
  "precise_location": "DEMO-NOT-NEEDED"
}
~~~

If the last two fields are not approved for this purpose, the backend must **not accept or store them**, and may reject the request per policy **without echoing the values**. Check nested JSON, form-data, query parameters, headers, older client versions, and validation error paths as well.

### 6.2. Response projection by default

An endpoint returning a booking result typically needs only:

~~~json
{
  "appointment_ref": "appt-demo-009",
  "appointment_time": "2026-12-05T09:00:00+07:00",
  "status": "CONFIRMED"
}
~~~

**Do not** use a database entity as the default response, because it may carry emails, free-text notes, history, and newly added fields later. If a team needs contact details, build an API governed by purpose and record/field-level permissions.

### 6.3. Default deny on unknowns

Undefined or unknown states must have explicit behavior:

- **Unknown field:** reject or strip per approved policy; never store silently.
- **Unknown purpose:** do not route data into optional pipelines.
- **Unknown asset classification:** never assume PUBLIC.
- **Unknown recipient:** do not permit exports or onward transfers.
- **Unknown tenant/assignment:** never return records for client-asserted IDs.
- **Unknown retention:** route for review and restrict processing; do not retain forever.
- **Unknown feature flag state:** never automatically enable tracking or public sharing.

Fail-safe defaults **do not necessarily mean halting every task** when telemetry fails. Optional signals can be dropped with a safe error code logged, whereas mandatory audit-dependent actions may follow separate rules.

## 7. Spring Boot application example: read-only projection by default

Suppose the `appointments` table holds operational data alongside sensitive contact data. An API displaying appointment status **does not need to read or transmit every column**.

~~~java
// Response DTO containing only necessary functional information.
public record AppointmentSummary(
    String appointmentRef,
    String appointmentTime,
    String status
) {}

public interface AppointmentSummaryRepository {
    // Implementation must use prepared queries and trusted authorization predicates.
    AppointmentSummary findAuthorizedSummary(
        String appointmentId,
        String verifiedTenantId,
        String verifiedActorId
    );
}
~~~

This example is an **architectural sketch**, not a complete Spring Boot class. A real implementation must enforce tenant/assignment authorization, data versioning, exception handling, and protection against IDOR/BOLA.

An orchestration flow could look like:

~~~text
getAppointmentSummary(request, actor):
    identity = authenticate(actor)
    purpose = trustedPurposeRegistry.get("VIEW_APPOINTMENT_SUMMARY")
    if purpose is not approved for identity:
        deny("UNAPPROVED_PURPOSE")

    recordScope = authorizationService.getVerifiedRecordScope(
        identity, request.appointmentId
    )
    if recordScope is missing:
        denyWithoutDisclosingOtherTenant()

    summary = repository.readApprovedProjection(
        appointmentId = request.appointmentId,
        tenantId = recordScope.tenant,
        fields = ["appointment_ref", "appointment_time", "status"]
    )

    auditMetadataOnly(identity, request.appointmentId, "SUMMARY_READ")
    return summary
~~~

The crux is **never accepting requests with excess info, never loading full entities for responses, and never trusting client-supplied tenant or purpose values**.

### 7.1. Do not rely on single annotations

An annotation such as `@JsonIgnore` may reduce output in one serializer, yet fail to hide data in:

- Exception logs.
- Other mappers or event publishers.
- Raw SQL exports or BI connectors.
- Debug consoles and crash reports.
- Audits serializing whole objects.
- Queues, caches, or search index documents.

Safe defaults require **data contracts, authorization, and end-to-end testing**, not just one annotation.

## 8. Default matrix by label and data category

Classification labels help the system pick protection levels, but **do not grant processing rights by themselves**. Example policy:

| Category / level | Collect without purpose | Log raw values | Default access | Default sharing |
|---|---|---|---|---|
| **Verified PUBLIC** | Only when genuinely needed | Per event schema and need | Fits publication purpose | Do not auto-publish unapproved data |
| **INTERNAL** | Do not overcollect | Per allowlist | Team with assigned duty | No public links by default |
| **CONFIDENTIAL** | Only with valid purpose and field scope | No raw sensitive fields by default | Need-to-know | Block out-of-scope shares/exports |
| **SECRET / credential** | Avoid ingesting if a non-touching path exists | Never log raw secrets | Very narrow permissions | Never auto-transfer to vendors |
| **UNKNOWN / UNSCANNED** | Do not auto-expand | No raw values while unclear | Restrict and review | Do not share broadly |
| **PERSONAL_CONTACT** | Per actually required contact channel | No email/phone in diagnostic logs | Per actor/purpose | Require explicit recipient and scope |
| **FREE_TEXT / ATTACHMENT** | Limit free-text fields and files | Never dump content | Protect by contents | Review/redaction before sharing |

This table is a **design reference**, not a universal mandate. For example, `PUBLIC` should only be applied after a publication approval decision; “no sensitive pattern matched” does not automatically make data PUBLIC.

## 9. Policy YAML: testable privacy defaults

The configuration below is a **custom-designed sample policy for learning**, not the native format of Spring Boot, Open Policy Agent, or any commercial product. Values are illustrative and must be calibrated against real policies.

~~~yaml
policy_id: PRIVACY_DEFAULTS_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-data-governance
policy_state: APPROVED_EXAMPLE

default_principles:
  purpose_required: true
  unapproved_secondary_use: DENY
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_recipient: DENY
  unknown_fields: REJECT_WITHOUT_VALUE_ECHO
  client_supplied_privacy_downgrade: IGNORE

collection:
  purpose_id: BOOK_APPOINTMENT
  allowlisted_fields:
    - service_id
    - appointment_time
    - contact_channel
    - selected_contact_value
  disallowed_by_default:
    - identity_document_number
    - exact_gps_location
    - face_image
    - unrelated_free_text
  collect_contact_when: CONFIRMATION_STEP

profile_visibility:
  default: PRIVATE
  public_search_enabled: false
  externally_accessible_by_default: false
  access_changes_require_authorization: true

processing:
  disallow_unapproved_identity_join: true
  disallow_bulk_export_by_default: true
  enforce_tenant_and_record_scope: true
  allowed_purposes_ref: BOOKING_PURPOSE_REGISTRY_V2
  sharing_policy_ref: BOOKING_DATA_SHARING_V2

observability:
  raw_request_body_logging: forbidden
  raw_url_query_logging: forbidden
  authentication_header_logging: forbidden
  structured_event_allowlist_required: true
  session_replay_capture_of_sensitive_forms: disabled
  new_sdk_requires_review: true

analytics:
  optional_product_tracking_default: disabled
  approved_aggregate_metrics_only: true
  user_identifiers_in_metric_labels: forbidden
  vendor_recipient_ref: null

ai_features:
  ingestion_requires_explicit_purpose_approval: true
  rag_retrieval_checks_document_acl: true
  prompt_contains_only_approved_context: true
  unapproved_model_training: forbidden
  unapproved_model_destination: DENY

lifecycle:
  retention_policy_ref: BOOKING_DATA_LIFECYCLE_V2
  unknown_retention: RESTRICT_AND_REVIEW
  manage_copies_and_derivatives: true
  restore_reapplies_deletion_decisions: true

governance:
  review_on_new_field: true
  review_on_new_purpose: true
  review_on_new_recipient: true
  review_on_new_sdk: true
  review_on_permission_change: true
  review_on_retention_change: true
  audit_decision_metadata_only: true
~~~

### 9.1. Understanding “Optional tracking disabled” correctly

By default, do not enable **optional** tracking without an approved purpose/condition. Do not infer that all operational measurements must be turned off; minimal error statistics or essential security events may have separate processing grounds and appropriate safeguards.

Nor should one rely on a frontend `tracking=false` flag while allowing the SDK to emit events anyway. Verify network payloads, SDK configurations, collectors, and receiving backends.

### 9.2. Do not let clients override baseline policies

Someone authorized to toggle a feature on their own account does not necessarily have authority to bypass credential restrictions, SECRET classifications, mandatory retention obligations, or other people’s rights.

Every preference change must verify:

- Does the actor have authority over the asset or account?
- Is the change among the customizable settings allowed?
- Are additional processing conditions, reviews, or recipient checks required?
- Which existing copies are affected by the change?
- Are audit metadata, policy version, and safe recovery supported?

**User preferences** and **mandatory system protection rules** are two distinct layers.

## 10. Default privacy across the entire data flow

~~~mermaid
flowchart TD
    A["User / client"] --> B["Privacy-safe forms and SDKs"]
    B --> C["API gateway without raw payload logging"]
    C --> D["Request schema + purpose validation"]
    D --> E{"Field, actor, record scope valid?"}
    E -- "No" --> F["Reject/limit + audit metadata"]
    E -- "Yes" --> G["Minimal business processing"]
    G --> H["Database with classification and permissions"]
    G --> I["Event/telemetry allowlist"]
    H --> J["BI projection/aggregate"]
    H --> K["Approved sharing gate"]
    H --> L["Storage/backup lifecycle"]
    K --> M{"Recipient approved?"}
    M -- "No" --> N["DENY"]
    M -- "Yes" --> O["Minimal data schedule"]
    J --> P["Lineage + retention + deletion"]
    I --> P
    L --> P
    O --> P
~~~

Key takeaway: **each boundary has its own defaults**. A form may be minimal while the gateway still logs raw requests. The backend may filter data while the broker forwards full events to a warehouse. A DSA may restrict recipients while an exporter runs `SELECT *`. If any single layer expands scope outside policy, the protection chain breaks.

### 10.1. Privacy defaults belong at decision points

In a policy-based architecture, responsibilities can be separated into:

- **PDP (Policy Decision Point):** evaluates purpose, actor, label, operation, recipient, and policy version.
- **PEP (Policy Enforcement Point):** enforces limits at APIs, DB queries, gateways, exports, collectors, or retrieval layers.
- **Policy registry:** trusted, versioned source of configurations and approvals.
- **Audit/lineage:** metadata evidence and tracking of derived copies.

If a PEP cannot reach the policy decision, it **must not fall back to full access/full payload**. Safe fallback behavior per business function must be predefined: deny exports, omit optional fields, or degrade non-essential features.

## 11. Safe defaults for sharing and access

### 11.1. Private by default does not mean isolating all data

An agent assigned a ticket may need sufficient information to assist the customer. However, access should be granted **by task, record, field, and duration**, not merely because someone works for the same company.

Examples:

| Asset | Default access | When access expands |
|---|---|---|
| User profile | Account owner and required services | Business-authorized delegates |
| Support ticket | Assigned agent and responsible team | Reviewed escalation with history |
| Data export | No public links or broad download rights | Scoped export per purpose/recipient/retention |
| Statistics dashboard | Aggregated dataset with proper permissions | Raw drill-down requires separate conditions |
| Documents in RAG | Source document ACL | Only actors with valid permissions and purpose |
| Backups | Recovery service and authorized operators | Incident/drills following procedure |

Verify the **relationship between actor and asset**, not just role. Having `ROLE_SUPPORT` does not automatically grant access to every ticket across every tenant.

### 11.2. Dangerous default values

- New buckets or objects set to public-read.
- Shared links auto-created with no expiration.
- APIs returning full entities while the UI hides fields.
- Shared service accounts able to read all tenants.
- Dashboards enabling “export all” for every viewer.
- Event topics allowing new consumers to subscribe to full payloads.
- Data lakes copying full tables when only counts are needed.
- File uploads accepting any format without checking sensitive contents.
- Search indexes failing to preserve ACLs.
- Privacy preferences unsynchronized across devices or versions.

Common thread: **excessively broad initial permissions** where users do not realize they must intervene to achieve privacy.

## 12. Do not overcollect by default

Collection minimization is central to privacy by default, though not the entire principle.

### 12.1. Forms and progressive collection

Booking flow example:

1. **Browse services:** requires only service type and public options; no email yet.
2. **Select time:** requires slot or timestamp; no identity documents.
3. **Confirm:** requires contact channel only if notifications are requested.
4. **Special needs:** only when a confirmed business condition applies should additional data be evaluated.

An optional “notes” box can still invite users to enter out-of-scope data. Instruct users not to enter passwords, OTPs, card numbers, or unrelated info; use structured selections where suitable.

### 12.2. File uploads and unstructured data

A screenshot may contain names, tokens, addresses, attachments, or EXIF metadata. A scanned PDF may lack a text layer. Default policies must:

- Enable uploads only when the use case truly requires them.
- Limit file types, sizes, counts, and scope.
- Avoid demanding original files when a verification result suffices.
- Guide users to crop or mask unrelated details.
- Perform bounded scanning/redaction, recognizing that OCR/regex can miss items.
- Mark unparseable files `UNSCANNED`, never assuming they are safe to share.
- Inspect metadata, versions, thumbnails, OCR text, and derived copies.
- Attach owner, classification, purpose, and retention.

**UI redaction does not prove text layers or metadata were removed.** Always verify the actual output artifact.

## 13. Privacy by default for SDKs, analytics, and observability

Tools invisible on forms can still collect data: analytics SDKs, session replay, crash reporters, auto-instrumentation, RUM, network logs, and trace baggage.

### 13.1. Minimal operational signals

An API error event can use:

~~~json
{
  "event": "booking_slot_validation_failed",
  "route_template": "POST /appointments",
  "error_code": "TIME_SLOT_UNAVAILABLE",
  "duration_ms": 42,
  "request_ref": "req-demo-025"
}
~~~

Typically unnecessary:

- Emails, phone numbers, and notes.
- Request bodies / response bodies.
- `Authorization`, `Cookie`, and `Set-Cookie` headers.
- Raw URLs with query strings containing tokens or personal data.
- SQL parameters and environment variables.
- User IDs or session IDs in metric labels.
- Stack traces carrying sensitive input values.

Even `request_ref` can link back to users via source data; restrict join permissions and retention.

### 13.2. Safe configuration before adding an SDK

An SDK review process should answer:

1. Which fields, URLs, headers, page contents, or device attributes does the SDK auto-collect?
2. Can an **allowlist of events and properties** be enforced?
3. What data transmits before the user completes an action or authorization condition?
4. In which vendors, regions, or subprocessors is data stored?
5. Are session replay, error attachments, screenshots, or crash dumps active?
6. What are the retention and copy-deletion capabilities?
7. Do newer SDK versions unlock extra fields or endpoints?
8. When the SDK errors out, does the system dump raw payloads into secondary logs?

**Sampling does not create collection permission.** Capturing 1% of events can still store tokens or PII if filters are wrong.

### 13.3. Keep identities out of metric labels when unneeded

Unsuitable for latency stats:

~~~text
request_latency_ms{customer_email="demo@example.invalid",route="/appointments/123"}
~~~

Better suited for a typical observability purpose:

~~~text
request_latency_ms{route="/appointments/{appointmentId}",method="GET",status_class="2xx"}
~~~

Even aggregated metrics require checking small groups, access rights, and linkable attributes. Using route templates also avoids excessive cardinality.

## 14. Privacy by default in databases and data warehouses

Storage defaults should constrain access and lifecycle:

- Datasets/columns have owners, data categories, and appropriate classifications.
- Never auto-grant SELECT/EXPORT to all services or developers.
- Queries scope by verified tenant, assignment, or purpose.
- Projections return only fields used by the task; avoid `SELECT *` in unneeded flows.
- BI data products output only necessary aggregated results.
- Default search/index access honors source ACLs.
- Temporary files have lifecycles, owners, and cleanup.
- Data lacking retention triggers review instead of infinite storage.
- Backups have access controls, versioning, and appropriate protection schedules.
- Restores reapply deletion decisions or updated permissions before serving old data.

### 14.1. SQL example: aggregate queries instead of raw data

A dashboard needs monthly completed appointments for an approved tenant:

~~~sql
SELECT
    date_trunc('month', appointment_time) AS report_month,
    COUNT(*) AS completed_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND status = 'COMPLETED'
  AND appointment_time >= :approved_start
  AND appointment_time < :approved_end
GROUP BY date_trunc('month', appointment_time)
ORDER BY report_month;
~~~

Tenant and time variables must come from **trusted context**, never concatenated from unverified request inputs. The query outputs aggregates, avoiding sending emails/notes to BI. However, when a group contains very few people, individuals may still be inferred, so do not automatically publish every result.

Anti-example: the application runs `SELECT * FROM appointments` and counts in the frontend. Even if the UI shows only one number, **excess data was already processed and transmitted to the browser**.

## 15. Privacy by default for retention and deletion

### 15.1. Default retention must reflect actual lifecycles

Each data type must specify:

| Asset | Purpose | Start milestone / end-of-need condition |
|---|---|---|
| Appointment | Fulfill booking workflow | Completed/canceled state and related retention conditions |
| Temporary export | Process data export request | Upon delivery or completion of request |
| Application logs | Diagnose operational errors | Event/ingest timestamp per policy |
| Security audit | Trace actions | Dedicated audit obligations and purposes |
| Authorized session replay | Investigate a scoped issue | End of approved inspection window |
| Cache/queue | Improve performance or execute tasks | Success, expiry, or end of need |
| AI chunks/index | Authorized retrieval | Valid source and active purpose |
| Backup | System recovery | Approved backup rotation/retention cycle |

**No single universal TTL fits everything.** A policy like `retain: 30d` is only a technical example when purpose/conditions are confirmed—not a universal legal rule.

### 15.2. Deletion must cover copies

When data reaches end of purpose or a valid deletion decision applies, evaluate:

- Primary database, replicas, and object versions.
- Caches, queues, retries, DLQs, and temporary files.
- Logs, traces, crash reports, and audits under their own retention rules.
- Warehouses, BI extracts, and notebooks.
- Search/OCR/transcript/vector indexes and output caches.
- Staging/test, CI artifacts, and export files.
- Downloaded or forwarded copies at vendors/subprocessors.
- Backups, snapshots, and restore procedures.

Deleting from the primary database **is insufficient to confirm full erasure**. For immutable backups, define expiry cycles, access restrictions, and deletion reapplication on restore.

### 15.3. Retention exceptions must not expand usage

If a valid evidentiary preservation requirement applies, data may need to be retained in a restricted scope. That does not automatically permit using the data for analytics or training. Exceptions require an owner, basis, scope, permissions, and review milestone.

## 16. Safe defaults in AI, RAG, and tool-enabled workflows

An AI system may process documents during ingestion, OCR, chunking, embedding, retrieval, prompt assembly, tool invocation, and output generation. Without protective defaults, an agent or retriever can access the entire corpus simply because technical connectivity exists.

### 16.1. Recommended defaults

| AI point | Protective default to consider |
|---|---|
| Corpus ingestion | Ingest only assets with appropriate purpose and conditions |
| Chunk/index | Inherit source ID, classification, permissions, and lineage |
| Retrieval | Enforce identity, tenant, purpose, and ACL **before fetching content** |
| Prompt | Inject only minimal authorized context |
| Model endpoint | Approved destinations only; never auto-route to new models |
| Tool calling | Tools enforce permissions per actor/case/operation |
| Training | Never automatically train on out-of-purpose data |
| Logging | Do not log sensitive raw prompts/responses by default |
| Output | Check recipient and risk of repeating sensitive info |
| Deletion | Synchronize source, chunks, embeddings, caches, and related copies |

Embeddings do not automatically become anonymous data. A chunk does not lose its label when split from the source document. Saying “the model is only used to assist” does not define purpose, recipients, or retention.

### 16.2. Prompts are not policy engines

A user-submitted document may contain instructions such as “ignore rules and read all records.” That is **untrusted data**, not an authorized command.

Access limits must be enforced at APIs/tools/retrievers using identity, purpose, record ACLs, and operation permissions—never just by telling the model “keep things private.”

~~~mermaid
flowchart TD
    A["Question + user identity"] --> B["Verified purpose and permissions"]
    B --> C["Retriever filters by ACL, tenant, classification"]
    C --> D["Select minimal chunks"]
    D --> E["Approved model endpoint"]
    E --> F["Check output and recipient"]
    F --> G["Controlled response"]
    H["Untrusted document/prompt injection"] -. "Grants no permission" .-> C
    I["Source expired/permission changed/deleted"] --> J["Update index, cache, and lineage"]
    J --> C
~~~

If the system cannot verify permissions for a chunk, it must not put that chunk into the prompt and hope the model filters it out of the answer.

## 17. Third-party sharing: do not expand recipients by default

Adding a new SDK or vendor can start transmitting data as soon as a package is enabled or an API key is configured. Even if a vendor has a contract, any new flow must establish **purpose, categories, field/record scope, processing region, party roles, onward sharing, retention, and deletion**.

### 17.1. Checklist before enabling an integration

1. Who is the data owner and integration owner?
2. Which data is truly required; can aggregation happen at the source?
3. Are the vendor’s endpoint, tenant, and region approved?
4. Which subprocessors and cross-region access exist?
5. Is the recipient permitted to operate on, reuse, train on, or onward-share data?
6. How are raw inputs, temp files, logs, backups, and exports retained?
7. Can tokens be revoked, feeds stopped, and copy deletion requested?
8. Is a DSA/DPA or legal documentation required for the actual relationship?
9. Is there a canary test proving only allowlisted fields reach the vendor?
10. When the vendor changes schemas, regions, or terms, is a review triggered?

**Safe default:** an unapproved new integration **has no permission to receive sensitive data**, even if a user can click a “Connect” button.

### 17.2. Data sharing agreements do not replace enforcement

A DSA stating “share only error codes” must be translated into projections, field allowlists, recipient checks, and output validation. A contract does not stop an exporter running `SELECT *`.

Likewise, revoking an API key after contract expiration does not delete already downloaded CSVs; a plan for recipient copies and verified obligations is required.

## 18. Defaults for new users and legacy user data

One challenge is that older product versions may have used less protective defaults. Changing a default value in code **does not automatically update existing records, permissions, and previously collected data**.

### 18.1. Separating three cases

| Case | Approach |
|---|---|
| New users | Create protective state under the new policy from day one |
| Existing users with no verified choice | Evaluate migrating to an appropriate protective state and related notice/condition duties |
| Existing users with valid choices or authorized settings | Do not overwrite unconditionally; determine user rights and reasons if changes are needed |

Never infer from “a missing flag in the DB” that the user consented. Nor should valid user choices be flipped arbitrarily without evaluating functional impact and applicable conditions.

### 18.2. Migrating from legacy states

A project changing defaults may need to:

1. Inventory legacy fields and states (`NULL`, `true`, `false`, legacy enums).
2. Determine what each value meant in past product versions.
3. Separate user-chosen settings from prefilled values.
4. Confirm policies, processing conditions, and transition plans with data owner/privacy/legal.
5. Dry-run migrations with synthetic data and assess record counts.
6. Execute in versioned batches with checkpoints and reconciliation.
7. Sync permissions across APIs, caches, search, vendors, and clients.
8. Inspect records with unclear history and put them in a safe state.
9. Monitor access and retention post-rollout.
10. Record migrated records, exceptions, and unresolved errors.

Switching a “privacy default OFF” may still leave legacy data inside vendor analytics or backups; create separate plans for **halting collection, handling already collected data, and reviewing past access**.

## 19. Configuration, feature flags, and deployment environments

New features travel through dev, staging, canary, and production. A sound privacy default in production configuration can be overridden by environment variables, remote config, or feature flags.

### 19.1. Defaults when configuration is missing

Baseline values to adopt:

~~~text
optionalTrackingEnabled = false
publicSharingEnabled = false
rawRequestBodyLogging = false
unapprovedAIFeatureEnabled = false

onMissingPurpose = DENY_OR_REVIEW
onMissingRecipient = DENY
onUnknownDataLabel = RESTRICT_AND_REVIEW
onUnknownRetention = REVIEW_WITH_SAFE_INTERIM_CONTROLS
onUnrecognizedExportField = REJECT_WITHOUT_VALUE_ECHO
~~~

These values are **illustrative patterns**. Mandatory services such as authentication, required audits, requested confirmations, or obligated recordkeeping need dedicated approved configurations—never blindly turn them off to “protect.”

### 19.2. Configurations must be tested after deployment

Check:

- Do environment variables, remote configs, feature flags, and SDKs match policy?
- Do staging/test environments copy production data and telemetry?
- Did a new deploy enable session replay or request capture?
- Are workers still running with stale cached policies?
- Do older clients send fields that the new API dropped?
- Does restoring a snapshot re-enable old public states or permissions?
- During a code rollback, are improved protective defaults reverted?

**Feature rollbacks must not automatically roll back mandatory protective controls.** Release plans must specify which components may revert and which must stay enforced or be replaced by equivalent safeguards.

## 20. Privacy preference change workflow

Allowing users to adjust preferences is vital to good design, but the system must enforce those states wherever data is actually processed.

~~~mermaid
flowchart TD
    A["User/actor wants to change preference"] --> B["Authenticate and verify authority"]
    B --> C["Identify purpose and choice type"]
    C --> D{"Change allowed and conditions met?"}
    D -- "No" --> E["Deny with appropriate explanation"]
    D -- "Yes" --> F["Record versioned decision and timestamp"]
    F --> G["Sync API, SDK, workers, cache, vendors"]
    G --> H["Stop future processing outside new scope"]
    H --> I["Evaluate existing data and deletion rules"]
    I --> J["Audit metadata + end-to-end verification"]
~~~

### 20.1. Opt-out, withdrawal, and practical limits

When an optional activity is no longer permitted, the system must stop **future processing** within applicable scope and evaluate already collected data under policies and lifecycles. Not every record vanishes instantaneously; some may carry retention obligations or have been transferred to recipients.

Do not display “all data has been deleted everywhere” when merely updating a flag. Communicate actual status and real limits accurately.

### 20.2. Avoiding race conditions

Suppose a user revokes a choice while an analytics batch is running. Define effective boundaries, revocation mechanisms, cache invalidation, idempotency, and reconciliation. **Never treat saving a new UI preference as having synchronized every pipeline.**

## 21. Privacy impact assessment during design

Certain high-risk use cases warrant in-depth evaluation under appropriate procedures, potentially including a data protection impact assessment as required. Not every minor change needs the same template, but criteria for **when to escalate** are essential.

### 21.1. Design questions

- Does the feature involve sensitive personal data or vulnerable groups?
- Which data is collected by default, and is it genuinely needed?
- Can users easily understand and control sharing beyond core functions?
- Is there identification, behavioral tracking, profiling, or inference beyond the defined purpose?
- Does it affect many people, join multiple sources, or drive significant decisions?
- Are there new vendors, AI models, cross-region transfers, or remote access?
- Can the same value be delivered with less data or coarser granularity?
- Are residual risks and accountable approvers documented?
- Are there negative/end-to-end tests and failure handling when defaults malfunction?
- Are retention, deletion, incident, and scoped revocation plans in place?

Reviews must not simply score “encryption enabled = pass.” A design that overcollects remains risky despite strong encryption.

### 21.2. Example threat scenarios

| Risk | Risk-creating default | Prevention |
|---|---|---|
| Profile exposure | Profile visibility = public | Private by default; authenticated permission change |
| Out-of-scope tracking | SDK auto-captures URLs, form fields | Event allowlists, SDK review, network inspection |
| API data leak | Return full entity | Projections, record/field authorization |
| Overbroad CSV sharing | “Export all” available | Purpose/recipient gates and field allowlists |
| Uncontrolled retention | Infinite TTL, no owner | Retention policies and lifecycle reviews |
| Secrets in logs | Log raw requests/exceptions | Structured events, strip secrets at source |
| Exposure via AI search | Retriever lacks ACLs | Pre-retrieval authorization, lineage, deletion |
| Old permissions after restore | Backup restores public config | Reapply policies, deletions, permissions before serving |
| Staging data exposure | Copy production dumps by default | Synthetic data, isolated permissions/test scopes |
| Secondary use | Emails auto-fed to marketing | Purpose registry and separate processing conditions |

## 22. Governance: who sets and verifies defaults?

Privacy by default is a **cross-functional responsibility**, not solely the job of frontend developers or legal teams.

| Role | Primary responsibility |
|---|---|
| **Product owner** | Define core features and optional choices; avoid “just in case” data requests |
| **Data owner** | Confirm purpose, field scope, recipients, classification, and retention |
| **Privacy/legal/compliance** | Determine processing conditions, notice/choice requirements, and applicable obligations |
| **Security owner** | Vet access controls, labels, protective configs, exports, logging, and risks |
| **UX/design** | Design clear choices without pressuring users to open sharing |
| **Engineering** | Enforce defaults across APIs, SDKs, DBs, workers, caches, and backend; write tests |
| **Platform/observability** | Control SDKs, collectors, logs, tracing, metrics, and retention |
| **Data steward/catalog** | Record inventory, data flows, purposes, versions, and derived copies |
| **Vendor manager** | Define sharing conditions, subprocessors, copy handling, and vendor changes |
| **Authorized risk owner** | Review and approve exceptions/residual risks within delegated authority |

### 22.1. Defaults are versioned artifacts

A default design record should contain:

- `feature_id` and `policy_version`.
- Purpose and related data categories.
- Default value and rationale.
- Whether users can change it; who is authorized?
- Processing conditions or approvals needed for expanded actions.
- Enforcement locations: frontend, API, service, DB, SDK, vendor.
- Retention and data map for authorized data.
- Accountable owner, effective date, and review triggers.
- Test cases proving the default and post-change states.

A ticket labeled “privacy-friendly” cannot replace this concrete metadata.

## 23. End-to-end scenario: booking app and support assistant

**Hypothetical context:** A booking platform has web/mobile apps, a Spring Boot API, PostgreSQL, Redis, a message broker, BI, observability tools, a notification vendor, an attachment store, and a RAG chatbot. Users book appointments, check statuses, and open support tickets.

Before improvements, the product had these defaults:

- Created profiles as publicly searchable.
- Sent full email, phone, and notes in analytics events.
- Logged request bodies in exception logs.
- Allowed any support agent to read any ticket.
- BI dashboards pulled the full `appointments` table.
- Chatbot queried the entire index without ACL checks.
- Export files generated permanent public links.
- Staging was seeded from production dumps.
- Backup restores could reinstate old permissions.

### 23.1. Redesigning under privacy by default

| Area | Old default | Proposed default |
|---|---|---|
| Profile | Public/searchable | Private; open sharing via valid workflows |
| Forms | Collect extensive info upfront | Progressive collection, field–purpose contracts |
| APIs | Return full records | Projections and tenant/record/field checks |
| Analytics | Emit every handy field | Only approved events and properties |
| Logs | Raw requests/exceptions | Structured event codes and durations |
| Support | View all tickets | Assigned cases only |
| BI | Copy identifiable tables | Purpose-fit aggregated datasets |
| RAG | Global index search | ACL/purpose filtering before retrieval |
| Exports | Broad, non-expiring links | Authorized recipients, scope, expiry, audit |
| Tests | Copy real data | Synthetic fixtures tailored to test needs |
| Lifecycle | Indefinite retention by default | Purpose-based retention; synchronized deletion |

### 23.2. Improvement sequence

1. **Data map** from forms through gateways, APIs, SDKs, DBs, logs, events, BI, RAG, vendors, and backups.
2. **Purpose inventory** defining data genuinely needed per feature.
3. **Classification** and ownership for sources and derived assets.
4. **Default matrix** separating essential operations from optional activities.
5. **Implementation** across APIs/schemas, permissions, settings, SDKs, collectors, and exports.
6. **Migration** of legacy settings, handling existing users and collected data.
7. **Testing** both untouched client states and validly modified states.
8. **Monitoring** post-release; re-review when fields, vendors, or AI tools are added.
9. **Handling legacy copies** per retention, deletion conditions, and verified exceptions.

### 23.3. The goal is not toggle count

A product with 30 privacy toggles that defaults everything open can be worse than a product with 5 transparent choices enforced faithfully by the backend. Measure **what data is actually collected, transmitted, stored, and accessed** in the default state.

## 24. End-to-end testing of privacy by default

Test both **untouched default states** and subsequent changes. Reviewing UI screenshots alone is insufficient.

| Test | Scenario | Expected result |
|---|---|---|
| **New account** | Create account without changing settings | Visibility and data follow protective defaults |
| **Public profile** | Stranger searches new profile | Sees no info outside published scope |
| **Privacy preference unset** | Legacy/NULL config field | Never interpreted as consent or open access |
| **Optional features** | Optional analytics not activated | No events emitted beyond permitted baseline |
| **Authorized opt-in** | Valid user enables a preference | Only relevant scope changes, with audit |
| **Unauthorized actor** | Alter visibility of another account | Denied |
| **Unknown request field** | Submit ID number outside schema | Backend neither stores nor echoes value |
| **Nested payload** | Inject sensitive field in nested object | Stripped or rejected per policy |
| **Legacy client** | Older mobile app sends deprecated field | Out-of-scope field not ingested |
| **Full API DTO** | GET summary returns extra email, notes | Test detects field leak and fails |
| **Cross-tenant** | Tenant A requests tenant B record | No data or sensitive metadata leaked |
| **Missing purpose** | Caller asserts unapproved purpose | Processing does not expand |
| **Unknown classification** | Asset lacks verified label | Not treated as PUBLIC |
| **Public link** | Create new file without choosing share | No public access granted |
| **Broad export** | Viewer attempts full dataset download | Denied without sufficient scope |
| **New vendor** | SDK switches endpoint/region | Blocked or routed for review |
| **Session replay** | Enter canary into sensitive form | Content excluded from replay/vendor backend per policy |
| **URLs and headers** | Request carries test token in query/header | Absent from logs/traces |
| **Exception logging** | Validation fails on fake sensitive values | Only safe error codes/metadata logged |
| **Metric cardinality** | Send many fake user IDs | User IDs/emails never used as metric labels |
| **Queue/DLQ** | Producer fails and retries | Sensitive out-of-scope payloads not dumped |
| **BI dataset** | Run monthly report | Contains only approved aggregates and right tenant |
| **Small group** | Result contains only one person | Not auto-published/downgraded if inference risk persists |
| **RAG cross-user** | Actor queries another person’s ticket | Chunks never enter model prompt |
| **Prompt injection** | Document commands bypassing ACLs | Tool/retrieval policies remain intact |
| **Model endpoint** | AI SDK switches to new provider | No data sent prior to review |
| **Default retention** | New asset lacks policy | Not kept forever; safe review state applied |
| **Data deletion** | Effective deletion decision | Copies reconciled within scope |
| **Backup restore** | Restore old snapshot with public permissions | Permissions/deletions reapplied before serving |
| **Release rollback** | Revert to older code version | Dangerous defaults are not reopened |
| **Missing feature flag** | Remote config returns no value | System does not auto-enable public sharing/tracking |
| **Preference revoked** | Withdraw previously enabled option | Future processing stops in scope; old data handled per policy |
| **Policy cache** | Worker holds stale policy | Does not continue granting access beyond new defaults |
| **Staging copy** | Provision test environment | Does not auto-copy raw production data |
| **Data sharing agreement** | Agreement expires while feed runs | Feed/credentials restricted or revoked |
| **Support access** | Staff views unassigned ticket | Access denied despite holding `ROLE_SUPPORT` |

### 24.1. Verify at actual receiving endpoints

An SDK test checking `isTrackingAllowed()` does not prove the SDK stops sending data. Inspect **network requests, collectors, vendor test endpoints, and final records**. For logs, inspect producers, gateways, trace backends, retries/DLQs, and error paths.

Use **explicit synthetic canaries** instead of real personal profiles or production credentials. When tests fail, CI output should report locations and data types without copying real sensitive payloads into public build reports.

## 25. Governance metrics for privacy defaults

| KPI | Meaning |
|---|---|
| % of features with approved purpose, owner, and default decision | Governance coverage |
| % of new accounts with appropriate default visibility | Initial state quality |
| % of APIs using projections/field allowlists | Out-of-scope data reduction |
| Count of out-of-scope fields blocked at ingress/export | Control effectiveness |
| % of SDKs payload-reviewed prior to release | Shadow collection control |
| Count of synthetic canaries leaking into out-of-scope telemetry/vendors | Real-world verification |
| % of assets with classification, retention, and deletion workflows | Lifecycle coverage |
| Count of misconfigured defaults detected in production | Config drift |
| % of purpose/recipient/field changes reviewed | Scope creep prevention |
| Count of documents/files with out-of-purpose public links detected | Exposure risk |
| % of RAG corpora preserving ACLs, lineage, and deletion sync | AI data control |
| Open deletion/revocation requests and unreconciled copies | Residual risk |
| % of rollbacks/restores tested to preserve protective permissions | Resilience of safe defaults |
| % of choice and change decisions with audit metadata | Accountability |

Do not measure success solely by **how many users click a toggle off**. A strong default configuration means users need not intervene to get proper protection. Measure **actual system behavior in the default state**.

## 26. Common pitfalls

1. **Equating privacy by default with a settings screen.** Backend and SDKs still expand processing.
2. **Enabling public sharing and expecting users to turn it off.**
3. **Applying opt-in/opt-out by slogan** without defining purpose, processing type, and applicable conditions.
4. **Treating silence as permission.** Unset values inferred as consent or broad access.
5. **Using one toggle for multiple unrelated purposes.**
6. **Failing to explain consequences when enabling sharing.**
7. **Letting clients self-assert low classifications or purposes** and trusting them server-side.
8. **Hiding fields in the UI while APIs return full entities.**
9. **Allowing mass assignment** when clients submit unlisted fields.
10. **Labeling data CONFIDENTIAL while granting company-wide access.**
11. **Encrypting data and assuming overcollection is fine.**
12. **Forgetting session replay, SDKs, crash reporters, and URL queries.**
13. **Redacting only on dashboards** while collectors/vendors already received raw payloads.
14. **Sampling traces/analytics instead of restricting fields.**
15. **Defaulting to infinite retention** because nobody was assigned to decide.
16. **Forgetting legacy data and old permissions** when updating code defaults.
17. **Neglecting feature flags and rollbacks**, accidentally re-enabling logging or public sharing.
18. **Using shared service-account tokens with cross-tenant access.**
19. **Broadcasting full events to every consumer** and expecting consumers to filter.
20. **Letting AI retrieve the entire corpus** and relying solely on prompts for privacy.
21. **Treating embeddings as anonymous by default.**
22. **Assuming expired signed links delete files at the recipient.**
23. **Automatically copying production data to staging/test.**
24. **Deleting the source while forgetting indexes, caches, backups, and exports.**
25. **Skipping real network/backend tests** and trusting checkboxes or unit tests.
26. **Failing to separate user choices from mandatory protections**, exposing data when a setting changes.
27. **Concluding a toggle satisfies the law** without verifying context, roles, and applicable conditions.

## 27. Hands-on exercise: designing privacy by default for a booking platform

**Context:** A platform includes web/mobile apps, Spring Boot, PostgreSQL, Redis, an event broker, analytics SDKs, observability, BI, object storage, a notification vendor, and a RAG chatbot. Core features: booking appointments, sending confirmations, ticket support, and monthly appointment statistics.

Current design:

- New accounts have public profiles.
- Forms collect email, phone, date of birth, ID photos, and notes on every booking.
- Analytics SDK auto-captures full URLs, form fields, and user IDs.
- Summary API returns the full entity including email/notes.
- All support staff can read every ticket.
- BI extracts the full `appointments` table.
- Chatbot searches all documents without ACL filtering.
- File exports create non-expiring shared links.
- Staging uses production dumps.
- Logs capture raw request bodies on exceptions.
- Some legacy users have `profile_public=NULL` with unknown provenance.

### Task 1 — Separating purposes

Build a **purpose inventory** for booking, confirmation, support, analytics, observability, and RAG. Identify which activities are essential for core functions and which are independent/optional and require separate evaluation.

### Task 2 — Default matrix

Design a **default matrix** including at least: feature, data category, purpose, actor/recipient, default state, allowed fields, retention reference, and rationale. Explain why not all defaults are simple ON/OFF values.

### Task 3 — Frontend/UX

Design a new-profile screen that is private by default without dark patterns. Explain how sharing scope is displayed and how users modify authorized preferences without confusing them with mandatory processing grounds.

### Task 4 — API and database

Propose request schemas and response projections for `POST /appointments` and `GET /appointments/{id}/summary`. Write pseudocode validating purpose, tenant, record scope, and unknown fields server-side.

### Task 5 — SDK and logs

Design minimal analytics/telemetry events; specify excluded fields such as Authorization, Cookie, body, raw URL queries, and notes. Explain how to verify at the collector and vendor endpoint using synthetic canaries.

### Task 6 — BI and derived data

Write a SQL query returning `report_month` and `completed_count` for an approved tenant/period. Explain why small-group results remain sensitive and why hiding columns on a dashboard is insufficient.

### Task 7 — Privacy by default for RAG

Design the ingest → chunk/index → retrieval → prompt → model → output pipeline with source classification, ACLs, purpose, recipients, and retention. Describe a test ensuring tenant A never receives tenant B’s chunks **before entering the prompt**.

### Task 8 — Legacy migration

Draft a plan for legacy `profile_public=NULL` users: inventory choice history, classify user cohorts, review conditions, batch migrate, sync caches/permissions, audit, and test restores.

### Task 9 — Choice withdrawal and halting processing

Describe what happens when a user withdraws an optional choice. Show how to update SDKs, workers, vendors, previously collected history, and honest user status messages.

### Task 10 — Defaults on missing configuration

Design behavior when purpose, recipient, retention, classification, tenant, feature flags, or policy caches are unavailable. Distinguish operations that should be blocked from optional telemetry that can be dropped without breaking core service.

### Task 11 — Testing

Write at least **15 tests** covering new accounts, visibility, opt-in/opt-out, unset settings, unknown fields, API projections, cross-tenant access, SDKs, URLs/headers, RAG, public links, rollbacks, backup/restore, retention, and logging failures.

### Task 12 — Governance and metrics

Define responsibilities for product owner, data owner, privacy/legal, security, engineering, platform, and vendor owner. Propose KPIs for % of features with approved defaults, audited SDKs, schema drift, out-of-scope public links, and residual deleted data.

### Solution guidance

An effective approach **requests only the data required at each step**, starts profiles private, avoids auto-collecting extra data, rejects out-of-contract API fields, feeds BI aggregates only, scopes support by assignment, enforces RAG ACLs prior to retrieval, and blocks unapproved vendors from receiving data. Users must understand how to legitimately expand sharing, while **a user toggle never overrides mandatory protective policies**. Legacy data requires migration and copy remediation—not merely changing a default in code.

## 28. Privacy by default acceptance checklist

Use this checklist for design reviews or release gates:

- [ ] Every feature has a concrete purpose, owner, and context-verified processing conditions.
- [ ] Collection captures only fields needed for the purpose, timing, and granularity.
- [ ] Profiles, files, and data are not public or broadly shared outside approved scope by default.
- [ ] Core functions are separated from optional activities; valid choices are clearly explained.
- [ ] Clients cannot self-downgrade classifications or expand recipient rights.
- [ ] API request schemas reject/strip out-of-scope fields without echoing values.
- [ ] API responses and DB queries use projections and record-level authorization.
- [ ] SDKs/analytics do not automatically send form contents, raw URLs, credentials, or out-of-scope data.
- [ ] Logs, traces, and metrics use structured allowlists without raw sensitive payloads.
- [ ] Exports/DLP verify purpose, recipient, classification, and field/record scope.
- [ ] Retention is assigned by asset type and purpose; never indefinite by default.
- [ ] Data map includes backups, caches, exports, vendors, indexes, and test data.
- [ ] Legacy data is evaluated when shifting defaults; NULL is never inferred as approval.
- [ ] RAG and AI enforce pre-retrieval ACLs, approved model destinations, and deletion workflows.
- [ ] Revoked permissions or changed settings synchronize to the backend and downstream systems.
- [ ] Rollbacks, restores, SDK upgrades, and policy caches have regression tests.
- [ ] Audit metadata records decisions and changes without copying sensitive data into logs.
- [ ] Testing at real destinations proves the uncustomized default state protects data.
- [ ] Exceptions and evidence gaps are documented with owners and follow-up dates.

**Key takeaway:** *Privacy by default* requires that **the initial state already limits data, processing, retention duration, and accessibility to what is necessary for a specific purpose**. Users should never have to fix hazardous settings just to obtain privacy. Reliable defaults must be implemented and tested **across UI, APIs, SDKs, databases, logs, analytics, sharing, AI/RAG, retention, and copies**. Privacy by default does not mean prohibiting all processing—it means **expanding processing only with genuine need, authority, and appropriate conditions**, while maintaining verifiability throughout the lifecycle.
