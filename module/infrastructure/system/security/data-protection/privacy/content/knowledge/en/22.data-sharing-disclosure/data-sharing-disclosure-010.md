# Preventing Out-of-Purpose Sharing

> **Chapter:** Data Sharing and Disclosure  
> **Scope:** Preventing, detecting, and handling **sharing or further use of personal data outside specified, assessed, and appropriately communicated purposes**. This lesson links purpose limitation with Privacy by Design/Default, minimization, authorization, transparency, choice/consent where required, recipient governance, retention/deletion, subject rights, and privacy impact assessments.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **out-of-purpose sharing** is and why "already collected," "internal company," "signed NDA," or "successful API call" do not automatically authorize a sharing flow.
2. Distinguish **initial collection purpose**, **sender purpose**, **recipient purpose**, **further-use purpose**, and a **newly proposed purpose awaiting review**.
3. Make sharing decisions across **actor, purpose, subject, data fields, resource/tenant scope, recipient, operation, timing, conditions, and retention**.
4. Design **pre-send prevention**: trusted registries, recipient allowlists, DTOs/projections, object authorization, active choices where needed, export caps, and egress policies.
5. Control commonly overlooked flows: SDKs/browsers, webhooks, queues/retries, ETL, BI/exports, logs/APM, AI prompts/training, clouds, subprocessors, and public files/links.
6. Coordinate **Data Owners, Privacy Owners, Processing Owners, Engineering, Security, Legal, and Vendor Owners** to handle new purposes and recipient changes.
7. Write YAML, PostgreSQL SQL, Java 17/Spring Boot, and JUnit examples illustrating **blocking sends when policy conditions are unmet**.
8. Design technical tests and evidence verifying sends hit the right recipient, right fields, right scope, and right purpose at live runtime.
9. Respond when out-of-purpose sharing has already occurred: halt flows, identify destinations and impact, check obligations, coordinate deletion/restriction, and prevent recurrence.
10. Understand that **internal policies do not replace legal duties**, and risk acceptance cannot legitimize an inherently impermissible purpose.

## 1. Opening Scenario: Registration Emails Used for Another Purpose

A learning platform collects emails to create accounts and send information about courses learners enrolled in. The service runs a transactional email system, a reporting tool, and an advertising partner.

One day, the engineering team adds a job:

```text
nightly-export
  -> SELECT learner_id, email, learning_progress FROM learners
  -> POST /partner/upload
  -> partner uses it to build advertising audience segments
```

Arguments raised:

- "The information is already in the database."
- "This is a project within the same company."
- "The partner signed a confidentiality agreement."
- "Users saw the privacy policy."
- "Data travels over HTTPS."

None of these arguments **proves** that exporting learning progress to an advertising partner falls within assessed purposes and processing conditions.

Different questions must be asked:

- Is there an approved **specific marketing purpose**, lawful basis/conditions, and scope?
- How were users accurately informed about data types, recipients, and this activity?
- Does the partner process on instructions or use data for its own purposes?
- Is `learning_progress` truly needed, or only a contact channel under appropriate conditions?
- Do choices or objection/withdrawal rights impact this flow?
- Are there rules limiting recipients, retention, onward transfers, and erasure?
- Who is accountable for detecting if the partner uses data out of scope?

**Preventing out-of-purpose sharing** means translating those answers into **verifiable conditions and enforceable controls**, rather than stopping at promises.

### 1.1. Practical Concept

In this lesson, **out-of-purpose sharing** means causing personal data to reach another person or system, or allowing further use, **beyond the scope of purposes and processing conditions specified, assessed, and applied**.

This is a practical governance concept. Determining whether a specific act violates the law does not rest on an engineer's "out-of-purpose" label, but requires **checking applicable law, party roles, and actual processing facts**.

### 1.2. Sharing Does Not Have to Leave the Organization

Risks can arise when:

- Support passes learner data to Marketing within the same legal entity.
- A Data Scientist reads an authorized dataset and uses it to train a model for another task.
- Internal analytics exports a learner list to a team lacking an assigned duty.
- A vendor receives remote support permissions without data or duration bounds.
- A browser SDK emits events to third parties before backend condition checks run.

Origin/destination boundaries alone do not settle compliance. **Purpose, roles, data, recipients, and conditions** are central.

## 2. Distinguishing Five Purpose Layers in a Sharing Flow

| Layer | Question | Example |
| --- | --- | --- |
| **Initial collection purpose** | Why did the organization collect/receive the data? | Account creation and learning support |
| **Sender purpose** | Why is the service/team transferring the data? | Send alerts about enrolled courses |
| **Recipient purpose** | What task does the recipient process data to execute? | Deliver transactional emails within service scope |
| **Further-use purpose** | Post-receipt, is data used for anything else? | Vendor analyzes mail performance via logs; check scope |
| **Newly proposed purpose** | An activity outside current scope? | Using learning data to run ad campaigns |

Never use `purpose=service_improvement` as a catch-all label across all five layers. One party may act as a **processor for sending emails**, yet carry different roles/conditions if pursuing an **independent purpose**. Legal roles must be evaluated **per actual activity**, not via a "vendor" label.

### 2.1. Published Purposes Do Not Automatically Create Rights

A **privacy notice** is a transparency mechanism under applicable duties. It does not replace:

- Lawful bases and processing conditions;
- Field-by-field necessity;
- Recipient and reuse restrictions;
- Subject rights;
- Transfer, security, or impact-assessment conditions.

Adding a broad sentence like "may share with partners to improve services" does not automatically authorize advertising, AI, and profiling flows.

### 2.2. Do Not Equate Purpose with Consent

Some activities rely on consent; others rely on different bases under applicable law. Therefore:

- If an activity **genuinely requires consent**, verify scope, validity, and status for **the exact subject and exact purpose**.
- If an activity is assessed under an **independent basis**, do not tie it automatically to a marketing consent checkbox.
- User acceptance of Terms of Service is not automatic proof of consent to arbitrary marketing or cross-purpose sharing.

Avoid both extremes: **sharing anything freely once collected** and **assuming every activity is unlawful without consent**.

## 3. Three Common Forms of Out-of-Purpose Sharing

### 3.1. Purpose Creep — Gradual Scope Expansion

A dataset initially used only for tech support gradually gets reused for marketing reports, customer scoring, AI training, and enrichment with external sources. Each step looks "minor," so nobody conducts an end-to-end assessment.

**Prevention:** maintain a purpose registry with owners, versions, field mappings, and review triggers; every new purpose must be compared against current scope and conditions **before activation**.

### 3.2. Recipient Drift — Recipients Change

An SDK upgrades and emits `hashedEmail` and `deviceId`; a vendor adds a subprocessor; a partner relocates processing to a new region; remote support expands.

**Prevention:** maintain a recipient inventory and live egress verification; re-review upon changes to vendors, endpoints, SDKs, subprocessors, locations, or reuse rights.

### 3.3. Field Drift — Sent Data Quietly Expands

Initially, a sender emits only `email` and `ticketRef`. An engineer switches the payload to full `CustomerEntity`, which later gains `healthNote`, `riskScore`, and `birthDate`.

**Prevention:** per-recipient DTO allowlists, column-scoped queries/projections, and contract tests comparing **exact field sets**, not just HTTP 200.

### 3.4. Scope Drift — From One Record to the Whole Store

An employee authorized to view one ticket receives an `export-all` button, or a single-course reporting worker turns into a job scanning every tenant.

**Prevention:** separate `READ_ONE`, `LIST`, and `BULK_EXPORT` permissions; enforce tenant, record, volume, and time caps. **Read permission does not include bulk disclosure.**

## 4. Decision Rules: What Conditions Does Purpose-Bound Sharing Need?

A request can be modeled as:

```text
ShareRequest(
  actor, sender_activity, sender_purpose,
  subject_scope, resource_scope, data_fields,
  operation, recipient, recipient_purpose,
  current_conditions, time
)
```

A `PERMIT` outcome means only **execution within the exact evaluated scope**, never a license to expand data arbitrarily.

| Dimension | Check | Block/Review Signal |
| --- | --- | --- |
| Principal/actor | Does caller/service hold trusted identity? | Client picks own role/service ID |
| Sender purpose | Is the approved activity still valid? | Missing or overly vague purpose |
| Recipient purpose | What does the vendor truly use it for? | Unreviewed separate ads/training |
| Subject group | Who is affected? | Exporting people outside the activity |
| Resource/tenant | Only authorized records? | Cross-tenant, all accounts |
| Fields | Only fields needed by recipient? | `SELECT *`, entity serialization |
| Operation | Send one record or bulk export? | Broad bulk derived from read role |
| Conditions | Notice, basis, choice, contracts, risk met? | Pending review treated as approved |
| Destination | Endpoint, service identity, region, onward? | Dynamic URL or new subprocessor |
| Timing | Are policies, duties, and states still active? | Queue retries using stale decisions |
| Lifecycle | Retention, deletion, rights, incident handling? | Vendor retains forever or reuses freely |

### 4.1. Four Useful Decision States

| State | Meaning | Recommended Behavior |
| --- | --- | --- |
| `PERMIT_SCOPED` | Conditions met for specific fields, records, recipient, purpose | Execute via scoped adapter; minimal audit |
| `CONDITIONAL` | Extra conditions unverified at call time | Do not send until checked and satisfied |
| `REVIEW_REQUIRED` | Purpose, basis, destination, or reuse rights unclear | Do not send in new flow; route to review |
| `DENY` | Outside defined scope or prohibited | Block and point to change-proposal workflow |

`REVIEW_REQUIRED` does not automatically mean a violation occurred. Neither is it **`PERMIT`**.

### 4.2. Scoped Fail-Closed Behavior

For **new optional sharing flows**, missing policies mean do not send. Yet a system should not let a marketing-preference outage **block essential transactions carrying an independent basis** when they have separate policies. Build **per-purpose gates**, never one global `allowAllDataUse` variable.

## 5. Six-Step Process to Prevent Out-of-Purpose Sharing

### Step 1 – Define Data Flow and Purpose

Write one clear sentence covering sender and recipient activities, e.g.:

> "Ticket Service sends the email and ticket code of the exact registration to an approved mail provider to deliver an e-ticket to the registrant."

Never accept "to optimize experience" unless tied to specific fields, subjects, and concrete outputs.

### Step 2 – Justify Every Field and Recipient

- If `birthDate` is omitted, does ticket delivery fail?
- Can a ticket code replace the full profile?
- Can aggregates be computed internally to share counts only?
- Is continuous streaming needed or just one event?
- Can computation run at source instead of moving raw data?
- Does the recipient need identifying data or just a yes/no signal?

This is **pre-sharing data minimization**. A field needed internally is not automatically needed by recipients.

### Step 3 – Verify Legal Conditions and Individual Rights

Depending on applicable law, review lawful bases, notices, rights, consent/choices if required, sensitive categories, vulnerable groups, recipient roles, data transfers, and impact assessments.

**Never assume contracts, HTTPS, or privacy notices replace meeting statutory conditions.** Nor assume every case requires consent.

### Step 4 – Lock Down Data Contracts and Accountability

Specify field allowlists, operations, record/tenant scope, recipient endpoints, purposes, reuse limits, retention, subprocessors, rights, incident response, and owners.

### Step 5 – Enforce in Code and Infrastructure

- Identity, authorization, and purpose gates.
- Typed payloads, scoped queries, field allowlists.
- Endpoint/recipient allowlists and egress controls.
- Send-time choice checks where applicable.
- Prevent SDKs or workers from bypassing policies.
- Audit metadata plus contract, network, and rights tests.

### Step 6 – Reconcile and Re-Review on Changes

Cross-check **policies ↔ data flows ↔ outbound events ↔ vendor contracts ↔ rights outcomes**. Whenever fields, purposes, vendors, regions, SDKs, or laws change, reopen assessment. Never leave `APPROVED` valid forever.

## 6. Sender-and-Recipient Purpose Matrix in a Learning Platform

| Activity | Sender Purpose | Recipient | Receiving Purpose Under Review | Expected Minimal Data | Blocking Point |
| --- | --- | --- | --- | --- | --- |
| Registration email | Confirm enrolled course | Transactional Email Sender | Deliver task-scoped mail | Email, event/registration ID | Purpose/recipient/DTO |
| Optional newsletter | New course updates | Marketing Sender | Send marketing per conditions | Email and choice scope | Choice/basis gate, send-time |
| Completion stats | Count completion rates | Internal BI | Display aggregates | Course, week, counts | Query/aggregation, access |
| Fraud detection | Protect accounts | Security Service | Investigate anomalous metadata | Events and needed info | Retention, role, purpose |
| Ticket support | Resolve inquiries | Assigned Support | View ticket-related data | Status, diagnostic data | Ticket/resource/field scope |
| New AI integration | Recommend lessons | AI Vendor | Unverified inference/training | Undefined | `REVIEW_REQUIRED`, do not send |
| Web analytics | Needed event metrics | SDK Provider | Per contract and configuration | Approved events | SDK/network gate |
| Export profiles to partner | New business purpose | Partner | Likely independent purpose | Unproven | Review role, basis, rights |
| Public leaderboard | Publish achievements | Public viewers | View public content | Appropriate fields/subjects only | Public disclosure review |

This is an **instructional model**, not concluding that every vendor or feature shares one lawful basis. Open a use case only after verifying relevant conditions.

## 7. Purpose Gates Require Trusted Inputs

The check below fails to protect purpose:

```json
{
  "purpose": "security_investigation",
  "recipientUrl": "https://arbitrary.example.test/upload",
  "includeAllFields": true
}
```

If clients freely pick `purpose` or endpoints, callers can attach an elevated label and exfiltrate data anywhere.

### 7.1. Binding Purpose Server-Side

- Route/worker identities map to pre-reviewed purposes in the policy registry.
- Services obtain actor, tenant, and subject/resource context from trusted sources.
- Recipient IDs resolve from an approved catalog; never pass raw client URLs into HTTP clients.
- `PERMIT` checks exact **operations and fields**, not just purpose strings.
- Separate record-reading privileges from external sharing privileges.
- When policies expire or recipients suspend, workers must not rely on stale allow caches.

Never treat a JWT containing `scope=data:read` as proof every sharing purpose is valid. JWTs only support part of authorization; they do not replace purpose/condition records.

## 8. Controlling Recipients: Allowlists Need Identity and Scope

A recipient allowlist should define:

```text
recipient_id
legal_entity / service identity
approved purpose(s)
endpoint / audience / authentication profile
allowed operations
allowed fields / categories
resource and subject scope
onward-use policy
approval state / version / expiry
processing locations / vendor review
retention / rights workflow
```

### 8.1. Do Not Allowlist Hostnames Alone

Hostnames can change, share multi-tenant infra, or route to services with broader processing rights. Combine, per architecture:

- Server-configured recipient IDs and endpoints.
- DNS/redirect/network checks curbing SSRF and unintended destinations.
- Authentication, certificates, service audiences/credentials.
- Egress proxies/network policies and DNS allowlists where sensible.
- Pre-send field and scope validation.
- Change checks for vendors/subprocessors/regions.
- Tests ensuring redirects or retries never hit unapproved targets.

**Channel security does not replace activity privacy.** TLS cleanly encrypts a payload sent to the wrong recipient.

### 8.2. Warning on Public Use Cases

Public links lack a specific "recipient ID." Publishing learner details to anyone with the URL creates search-cache, screenshot, and copying risks. Require a separate **publication** workflow—never extrapolate from instructor-sharing approval to public access.

## 9. Minimal Payloads: Prefer DTOs/Projections Over Entities

An entity can hold fields spanning many purposes:

```text
RegistrationEntity:
  id
  eventId
  attendeeEmail
  phone
  birthDate
  ticketReference
  address
  internalNotes
  learningProgress
  fraudRiskFlag
```

An e-ticket delivery vendor may need only:

```java
import java.util.UUID;

public record TicketEmailPayload(
    String attendeeEmail,
    UUID ticketReference,
    String eventTitle
) {}
```

**Never serialize `RegistrationEntity`** just because frameworks convert it to JSON effortlessly. Fields added to entities must not automatically become vendor fields.

### 9.1. Filter Rows Before Serializing

If a sender delivers one ticket for one subject, repositories should not load all registrants.

```sql
-- Illustrative query: tenant/registration come from server-side context.
SELECT attendee_email, ticket_reference, event_title
FROM authorized_ticket_delivery_view
WHERE tenant_id = :trusted_tenant_id
  AND registration_id = :authorized_registration_id;
```

`authorized_ticket_delivery_view` is a hypothetical view scoped to real access. Production must verify subjects, caller rights, order relationships, and purposes; `:trusted_tenant_id` never comes raw from requests.

### 9.2. A Set of Pseudonymous IDs Is Not Automatically Anonymous

If a partner receives persistent UUIDs or `SHA256(email)` and can link them to real people, data can remain personal. Assess linkability and real purposes, not merely whether names were dropped.

## 10. End-to-End Architecture Preventing Out-of-Purpose Sharing

```mermaid
flowchart TD
    REQUEST[App / Worker requests sharing] --> AUTH[Authenticated actor + scoped task]
    AUTH --> PEP[Sharing Enforcement Gateway]
    PEP --> PDP[Policy Decision Point]
    REG[Approved purpose + recipient registry] -.-> PDP
    IAM[Identity / Resource / Tenant Scope] -.-> PDP
    CHOICE[Choice + Rights State where needed] -.-> PDP
    PDP -->|DENY / REVIEW_REQUIRED| STOP[Do not emit data]
    PDP -->|Conditional PERMIT| DATA[Scoped Query + Projection]
    DATA --> DTO[Typed DTO + exact field allowlist]
    DTO --> OUT[Approved recipient adapter + egress]
    OUT --> VENDOR[Recipient / Vendor]
    VENDOR --> SUB[Reviewed-scope subprocessor]
    PEP --> AUDIT[Minimal decision audit]
    OUT --> AUDIT
    VENDOR --> RIGHTS[Rights / Retention / Incident Workflow]
    AUDIT --> MON[QA, Policy Recertification, Drift Detection]
    MON --> REG
```

### 10.1. Policy Decision Point (PDP) and Enforcement Point (PEP)

- **PDP:** evaluates whether a sharing request satisfies verified policies.
- **PEP:** blocks or enforces decisions where data crosses boundaries via APIs, SDKs, queues, or exports.
- **Data contract:** defines exact permitted fields, records, and operations.
- **Audit/monitoring:** tracks compliance and anomalies.

A PDP returning `PERMIT` is pointless if the PEP still sends raw entities or lets dynamic recipient URLs pass. **Decisions and enforcement must share exact scope**.

### 10.2. Multiple PEPs Rather Than One Gateway Layer

Putting a gate only at the API gateway fails if:

- Web SDKs transmit directly.
- Notebooks query warehouses under another service account.
- Workers push queued events bypassing API gateways.
- DB exports or BI tools use dedicated connections.
- Staff download CSVs and email them.
- Admins create public buckets or file links.

Block right at **every potential disclosure boundary**, combining IAM, data-layer policies, networks, DLP where suitable, vendor controls, and user workflows.

## 11. YAML: Describing a Scoped, Unapproved Sharing Policy

The template below is for **learning**, not production-ready config. `PENDING` values mark work still required.

```yaml
sharing_policy_id: ticket-email-disclosure-v1
processing_activity_id: deliver_registered_ticket
sender_purpose_id: deliver_electronic_ticket
recipient_purpose_id: send_transactional_ticket_email
owner:
  processing_owner: event-product-owner
  data_owner: registration-data-owner
  privacy_owner: privacy-program-owner
  technical_custodian: ticket-service-team
approval:
  state: DRAFT
  approved_by: null
  approved_at: null
  effective_from: null
  effective_until: null
actor:
  service_id: ticket-sender-service
  allowed_operation: SEND_ONE
recipient:
  id: reviewed-ticket-email-provider
  legal_role_review_ref: PENDING_ROLE_REVIEW
  endpoint_registry_ref: PENDING_TRUSTED_ENDPOINT
  independent_use_allowed: false
  onward_recipients_ref: PENDING_VENDOR_REVIEW
data:
  subject_groups:
    - event_attendees
  allowed_fields:
    - attendee_email
    - ticket_reference
    - event_title
  record_scope: one_authorized_registration
  prohibited_fields:
    - birth_date
    - learning_progress
    - health_note
conditions:
  lawful_processing_review_ref: PENDING_LEGAL_REVIEW
  notice_ref: PENDING_NOTICE_REVIEW
  subject_choice_rule: evaluate_if_applicable
  rights_state_check: scope_specific
  risk_screening_ref: PENDING_SCREENING
  retention_policy_ref: PENDING_RETENTION
  vendor_agreement_ref: PENDING_AGREEMENT
  transfer_location_review_ref: PENDING_LOCATION_REVIEW
audit:
  emit_decision_metadata: true
  include_payload: false
review_triggers:
  - new_recipient
  - new_data_field
  - new_purpose
  - changed_subprocessor
  - changed_location
  - changed_retention
  - new_ai_or_sdk_use
```

### 11.1. Policies Take Effect Only When Approved by Proper Authority

Never let service accounts flip `APPROVED` or edit `allowed_fields` to send data. Require:

- Authorized owners locking scope.
- Privacy/Legal and business reviews where needed.
- Policy-source authentication, edit controls, and version history.
- Effective dates, expiry, suspension, and revocation.
- Runtime synchronization, tests, and cache checks.
- Fail-safe rules when registries error or reviews remain incomplete.

`DRAFT` or `PENDING` is **never** an authorized sharing decision.

## 12. PostgreSQL: Storing Policies and Querying Activities Needing Review

Governance schema storing **metadata only**, never copies of learner details:

```sql
CREATE TABLE disclosure_recipient (
    recipient_id TEXT PRIMARY KEY,
    legal_entity_ref TEXT,
    approved_endpoint_ref TEXT,
    active BOOLEAN NOT NULL DEFAULT FALSE,
    last_reviewed_at TIMESTAMPTZ
);

CREATE TABLE disclosure_activity (
    activity_id TEXT PRIMARY KEY,
    sender_purpose_id TEXT NOT NULL,
    recipient_purpose_id TEXT NOT NULL,
    recipient_id TEXT NOT NULL REFERENCES disclosure_recipient(recipient_id),
    data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('DRAFT', 'UNDER_REVIEW',
                           'APPROVED', 'SUSPENDED', 'RETIRED')
    ),
    legal_review_ref TEXT,
    notice_review_ref TEXT,
    agreement_ref TEXT,
    retention_ref TEXT,
    approved_at TIMESTAMPTZ,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE disclosure_allowed_field (
    activity_id TEXT NOT NULL
        REFERENCES disclosure_activity(activity_id),
    field_key TEXT NOT NULL,
    PRIMARY KEY (activity_id, field_key)
);

CREATE TABLE disclosure_decision_audit (
    decision_id UUID PRIMARY KEY,
    activity_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    recipient_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    policy_version TEXT,
    outcome TEXT NOT NULL CHECK (
        outcome IN ('PERMIT', 'DENY', 'REVIEW_REQUIRED')
    ),
    reason_code TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

This **is not yet** a full production schema: add immutable approval/version history, edit permissions, tenant scoping, subject groups, recipient/field conditions, onward transfers, jurisdictions, choice states, retention, and audit controls per real architecture.

### 12.1. Finding Approved Sharing Activities with Disabled Recipients

```sql
SELECT a.activity_id, a.recipient_id,
       a.sender_purpose_id, a.recipient_purpose_id
FROM disclosure_activity a
JOIN disclosure_recipient r
  ON r.recipient_id = a.recipient_id
WHERE a.approval_state = 'APPROVED'
  AND r.active = FALSE;
```

The output is a **metadata warning**. It does not confirm live transmission. Cross-check against egress/network, vendor tokens, jobs, and logs.

### 12.2. Finding Expired Rules Not Yet Retired

```sql
SELECT activity_id, recipient_id, effective_until
FROM disclosure_activity
WHERE approval_state = 'APPROVED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Once a policy expires, runtime must block **new flows under that policy**. Never flip dashboard status while letting workers rely on multi-day allow caches.

### 12.3. Detecting Approved Activities Missing Mandatory Internal Policy References

```sql
SELECT activity_id, data_owner, privacy_owner
FROM disclosure_activity
WHERE approval_state = 'APPROVED'
  AND (
    legal_review_ref IS NULL
    OR retention_ref IS NULL
    OR approved_at IS NULL
    OR effective_from IS NULL
  );
```

This query finds records with **incomplete metadata against the sample model**. It does not establish legal violations; production systems may support `NOT_APPLICABLE_WITH_REASON` under authorized criteria rather than forcing identical document types onto every activity.

## 13. Java/Spring Boot: Blocking Dispatches When Policies Disallow

The code below illustrates a **Java 17/Spring Boot architectural slice**, not a standalone buildable project. Interfaces, beans, policy objects, identity, and transport must be implemented by real systems. Note the explicit separation of **actor** (processing service) from **subject** (person whose data it is).

### 13.1. Request and Decision Result Models

```java
import java.util.Set;

public enum ShareDecision {
    PERMIT, DENY, REVIEW_REQUIRED
}

public record ShareContext(
    String sharingActivityId,
    String actorServiceId,
    String purposeId,
    String subjectReference,
    String tenantReference,
    String resourceReference,
    String recipientId,
    String operation,
    Set<String> requestedFields
) {}

public record ShareDecisionResult(
    ShareDecision decision,
    String reasonCode,
    String approvedPolicyVersion
) {}
```

In production, protect references per sensitivity; never log full requests or copy personal fields when metadata suffices for decisions.

### 13.2. Boundary-Checking Interfaces

```java
import java.util.Optional;
import java.util.Set;

public interface SharingPolicyCatalog {
    Optional<ApprovedSharePolicy> findCurrentlyApproved(
        String sharingActivityId);
}

public interface ApprovedSharePolicy {
    String version();
    boolean actorAllowed(String actorServiceId);
    boolean purposeAllowed(String senderPurposeId);
    boolean recipientAllowed(String recipientId);
    boolean operationAllowed(String operation);
    Set<String> allowedFields();
    boolean requiresSubjectChoice();
}

public interface ShareResourceAuthorization {
    boolean canShare(String actorServiceId,
                     String tenantReference,
                     String resourceReference,
                     String subjectReference);
}

public interface SubjectChoicePolicy {
    boolean satisfiesCurrentRequirements(
        String subjectReference,
        String purposeId,
        String recipientId);
}
```

In real systems, choice verification must evaluate **the exact subject and decision scope**, not just the worker's `actorServiceId`. Beyond consent, check restriction/objection/retention states per purpose; interfaces are **templates to plug in exact conditions**, not automatic legal compliance.

### 13.3. Policy Decision Point Checking Fields and Resources

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class SharePolicyService {
    private final SharingPolicyCatalog catalog;
    private final ShareResourceAuthorization resources;
    private final SubjectChoicePolicy choices;

    public SharePolicyService(
            SharingPolicyCatalog catalog,
            ShareResourceAuthorization resources,
            SubjectChoicePolicy choices) {
        this.catalog = catalog;
        this.resources = resources;
        this.choices = choices;
    }

    public ShareDecisionResult evaluate(ShareContext c) {
        if (c == null
                || c.sharingActivityId() == null
                || c.actorServiceId() == null
                || c.purposeId() == null
                || c.subjectReference() == null
                || c.tenantReference() == null
                || c.resourceReference() == null
                || c.recipientId() == null
                || c.operation() == null
                || c.requestedFields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var p = catalog.findCurrentlyApproved(
            c.sharingActivityId()).orElse(null);
        if (p == null) {
            return new ShareDecisionResult(
                ShareDecision.REVIEW_REQUIRED,
                "NO_ACTIVE_APPROVED_POLICY", "none");
        }

        if (!p.actorAllowed(c.actorServiceId())
                || !p.purposeAllowed(c.purposeId())
                || !p.recipientAllowed(c.recipientId())
                || !p.operationAllowed(c.operation())) {
            return deny("PURPOSE_ACTOR_RECIPIENT_OR_OPERATION");
        }

        if (!p.allowedFields().containsAll(
                c.requestedFields())) {
            return deny("FIELD_OUT_OF_SCOPE");
        }

        if (!resources.canShare(
                c.actorServiceId(),
                c.tenantReference(),
                c.resourceReference(),
                c.subjectReference())) {
            return deny("RESOURCE_OUT_OF_SCOPE");
        }

        if (p.requiresSubjectChoice()
                && !choices.satisfiesCurrentRequirements(
                    c.subjectReference(),
                    c.purposeId(),
                    c.recipientId())) {
            return deny("SUBJECT_CHOICE_NOT_SATISFIED");
        }

        return new ShareDecisionResult(
            ShareDecision.PERMIT,
            "SCOPED_RULES_PASSED", p.version());
    }

    private static ShareDecisionResult deny(String code) {
        return new ShareDecisionResult(
            ShareDecision.DENY, code, "none");
    }
}
```

**Do not mistake the example above for a legal compliance engine.** Real apps must add:

- `findCurrentlyApproved` verifying approval authority, policy version, validity, and integrity.
- Service ID derived from authenticated service identity, never trusting client JSON.
- Resource checks validating tenant, subject, row scope, and task permissions.
- Choice checks running only when purpose and law require choice conditions; never force consent gates onto every activity.
- Checks for other rights statuses (restriction/objection), recipient contracts, jurisdictions, and onward use where relevant.
- `PERMIT` covering **evaluated fields only**; data layers must project exact fields, never full entities.
- Volume controls for bulk operations, batch caps, and per-subject/resource checks per approved design.
- Addressing TOCTOU, caching, retries, and send-time freshness when policies or choices shift.
- Minimal audit metadata without logging full PII payloads.

### 13.4. Dispatch Adapter Rejecting Arbitrary URLs

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import java.util.Set;

@Service
public class TicketDispatchService {
    private final SharePolicyService sharePolicy;
    private final TicketDeliveryReader deliveryReader;
    private final ApprovedTicketEmailSender approvedSender;

    public TicketDispatchService(
            SharePolicyService sharePolicy,
            TicketDeliveryReader deliveryReader,
            ApprovedTicketEmailSender approvedSender) {
        this.sharePolicy = sharePolicy;
        this.deliveryReader = deliveryReader;
        this.approvedSender = approvedSender;
    }

    public void sendTicket(
            AuthenticatedServiceIdentity actor,
            UUID tenantId,
            UUID registrationId,
            String verifiedSubjectRef) {

        var context = new ShareContext(
            "ticket-email-disclosure-v1",
            actor.serviceId(),
            "deliver_electronic_ticket",
            verifiedSubjectRef,
            tenantId.toString(),
            registrationId.toString(),
            "reviewed-ticket-email-provider",
            "SEND_ONE",
            Set.of("attendee_email",
                   "ticket_reference",
                   "event_title")
        );

        var decision = sharePolicy.evaluate(context);
        if (decision.decision() != ShareDecision.PERMIT) {
            throw new ShareOutsideApprovedScopeException();
        }

        TicketEmailPayload payload =
            deliveryReader.readAuthorizedProjection(
                actor, tenantId, registrationId,
                verifiedSubjectRef);

        // Endpoint and credentials are server-side configured,
        // bound to the approved recipient.
        approvedSender.send(payload);
    }
}
```

`TicketDeliveryReader`, `ApprovedTicketEmailSender`, `AuthenticatedServiceIdentity`, and the exception are **hypothetical** application components. In production, `verifiedSubjectRef` must come from verified server-side mappings; never trust client-supplied user IDs.

When policies depend on consent conditions, evaluate **at send time**. If senders run from queues, gate each task/batch in scope and handle state shifts consistently. Never persist `PERMIT=true` inside an event treating it as valid forever.

## 14. Unit and Contract Tests: Proving No Improper Sends Occur

### 14.1. Test Blocking Unapproved Purposes

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class SharePolicyServiceTest {
    @Test
    void unknownSharingActivityCannotSend() {
        var catalog = mock(SharingPolicyCatalog.class);
        var resourceAuth = mock(ShareResourceAuthorization.class);
        var choice = mock(SubjectChoicePolicy.class);

        when(catalog.findCurrentlyApproved("new-ai-export"))
            .thenReturn(Optional.empty());

        var service = new SharePolicyService(
            catalog, resourceAuth, choice);

        var result = service.evaluate(new ShareContext(
            "new-ai-export",
            "analytics-worker",
            "train-partner-model",
            "subject-ref",
            "tenant-ref",
            "dataset-ref",
            "unreviewed-ai-vendor",
            "BULK_EXPORT",
            Set.of("email", "learningHistory")
        ));

        assertNotEquals(ShareDecision.PERMIT, result.decision());
        assertEquals(
            "NO_ACTIVE_APPROVED_POLICY", result.reasonCode());
        verifyNoInteractions(resourceAuth, choice);
    }
}
```

This unit test verifies behavior when policies are missing. Add tests where policies exist yet recipients mismatch, purposes mismatch, excess fields appear, tenants mismatch, choices expire, or states are `SUSPENDED`.

### 14.2. Exact-Field Test for Vendor Payloads

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TicketEmailPayloadTest {
    @Test
    void sendsOnlyApprovedFields() throws Exception {
        var payload = new TicketEmailPayload(
            "learner@example.test",
            UUID.fromString(
              "11111111-1111-4111-8111-111111111111"),
            "Event A"
        );

        var mapper = new ObjectMapper();
        var fieldsNode = mapper.readTree(
            mapper.writeValueAsString(payload));

        Set<String> names = new HashSet<>();
        fieldsNode.fieldNames().forEachRemaining(names::add);

        assertEquals(
            Set.of("attendeeEmail", "ticketReference", "eventTitle"),
            names);
    }
}
```

This test proves **payload shape**, not that emails hit the right person, activities hold a lawful basis, or recipients match approved providers. Add integration tests covering data readers, sender adapters, IAM, and networks.

### 14.3. Minimum Negative Scenarios

| Scenario | Expectation |
| --- | --- |
| Missing sharing policy | `REVIEW_REQUIRED`; no request emitted |
| `DRAFT` or expired policy | Not permitted |
| Unreviewed new recipient ID | Do not send |
| Right recipient, new purpose | Do not send under legacy approval |
| `healthNote` added to entity | Vendor payload does not auto-expand |
| Another person's subject ID | Cannot read or send record |
| Tenant A requests Tenant B data | No outbound disclosure |
| Client supplies arbitrary URL | Does not alter sender endpoint |
| Marketing choice withdrawn pre-send | Choice-dependent marketing halted |
| Transactional email under separate basis | Not wrongly blocked by unrelated marketing preferences |
| SDK hits network before conditions apply | Requests blocked by design |
| Event retried after policy suspended | Legacy `PERMIT` rejected |
| Vendor contract ends | Tokens/egress/jobs revoked |
| Unauthorized file export/public link | No public data exposed |
| Tiny-group report output | Re-identification risk reviewed |
| Rights request sent to vendor | Not marked done on ACK alone |
| Backup restore | Does not resurrect halted sharing flows |
| Delivery error logs/traces | Omit full payload PII |

## 15. Workers, Webhooks, and Queues: Blocking at Processing Time

Async flows may queue a task at 09:00 yet send at 11:00. In between:

- Users withdraw choices or change rights.
- Vendor contracts suspend.
- Purposes stop.
- Data is erased/restricted per rights.
- Recipients swap endpoints or subprocessors.

If workers cache **stale permit decisions** inside queues, they send outside active conditions.

### 15.1. Events Should Hold Minimal Data

Instead of:

```json
{
  "eventType": "SEND_MARKETING",
  "fullProfile": {
    "email": "example@example.test",
    "birthDate": "2000-01-01",
    "healthNote": "sensitive text",
    "learningHistory": ["..."]
  },
  "recipientUrl": "https://unreviewed.example.test"
}
```

Consider:

```json
{
  "eventType": "SEND_APPROVED_NOTIFICATION",
  "taskReference": "task-ref-123",
  "recipientPolicyReference": "approved-sender-policy-v7",
  "registrationReference": "registration-ref-456"
}
```

The second payload still carries references potentially constituting personal data; apply permissions, retention, and traceability. Yet it lets workers **read current fields via controlled sources** and check conditions right at send time.

### 15.2. Safe Retry and DLQ Behavior

- Re-check purpose/recipient/choice whenever conditions can shift.
- Never retry `DENY` flows endlessly; separate transient faults from policy blocks.
- Queues/DLQs enforce TTLs, minimal data, and restricted viewers.
- Enforce idempotency against duplicate sends on network errors.
- Never fail over to unapproved fallback recipients when primary vendors fail.
- Audit outbound decisions and outcomes using verifiable metadata.
- Provide per-purpose/per-recipient kill switches **without shutting down unrelated valid transactions**.

## 16. SDKs, Pixels, and Cookies: Data Can Leave Clients Before Backends

Web apps often initialize SDKs immediately on page load:

```text
Page loads
 -> SDK collects deviceId + URL containing learnerRef
 -> SDK POSTs to partner domain
 -> choice dialog displays afterward
```

If the activity requires conditions met beforehand, showing a dialog **after sending** cannot undo the disclosure already made.

### 16.1. Prevention Measures

1. Inventory every SDK, pixel, network domain, and payload.
2. Bind each SDK/event to a **specific purpose** and real recipient.
3. Minimize fields; keep identifiers out of URLs/queries.
4. Classify essential vs. optional features by **actual assessment**, not vendor self-labels.
5. Enforce condition gates before initializing SDKs or emitting events.
6. Monitor choice/withdrawal status changes and halt corresponding flows.
7. Run live network tests in browsers/mobiles rather than checking config files alone.
8. Inspect SDK updates for newly added endpoints or properties.
9. Evaluate recipient processing regions, subprocessors, retention, and reuse.
10. Investigate already-sent data if out-of-scope flows appear.

**Never use "hashed email" or UUIDs to claim zero personal data.** Assess linkability and re-identification.

### 16.2. Client-Side Gates Do Not Replace Backends

If the frontend hides a Send button while the backend accepts equivalent API calls, controls fail. Conversely, if the backend locks down tightly while SDKs push straight to vendors, the backend **never sees** the whole flow.

Protect **clients, services, data, egress, and vendors** together.

## 17. BI, Reporting, Data Warehouses, and Internal Exports

Analytics datasets often accumulate emails, IPs, grades, and sensitive notes because ETL copies source tables verbatim.

### 17.1. Purpose-Built Reporting Design

If the purpose is "count completions per course and week," use:

```sql
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completed_lessons
FROM learning_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

No emails need exporting. However, single-learner cohorts remain easy to deduce; review report viewers and data-joining capabilities.

### 17.2. Restrict Exports by Operation

Viewing a dashboard does not automatically permit:

- Downloading granular CSVs.
- Querying raw underlying tables.
- Emailing reports to partners.
- Publishing public URLs.
- Syncing lists to ad platforms.
- Pulling data into personal notebooks.
- Training models outside the platform.

Separate `VIEW_AGGREGATE`, `VIEW_SCOPED_RECORD`, `EXPORT_APPROVED_FIELDS`, and `BULK_EXPORT` with distinct conditions and audits. Never turn an `ANALYST` role into blanket permission to share everything.

## 18. AI and Recipient Purposes: Separating Inference, Operations, and Training

A team wants to feed support tickets into an AI tool for summarization. Tickets hold emails, orders, health notes, or third-party details.

Separate at least:

| Related Purpose | Content | Control Point |
| --- | --- | --- |
| **Inference** | Generate summary for specific ticket | Minimal needed inputs, scoped processing |
| **Service operations/monitoring** | Abuse prevention, logs, uptime | Separate fields/retention/rights, condition review |
| **Vendor model improvement/training** | Using inputs/outputs for vendor products | Independent purpose; never infer from inference |
| **Organizational analytics** | Evaluating support effectiveness | Use aggregates; omit raw PII |
| **Downstream profiling** | Scoring customers or staff | New purpose, impacts, separate rights |

### 18.1. Actions Before Sending Data to AI

- Define concrete use cases; reject "AI to optimize."
- Test whether summarization works via **synthetic data, redaction, or internal models**.
- Strip unrelated data, especially sensitive and third-party info.
- Verify provider roles, reuse purposes, account settings, and contracts.
- Inspect prompt logs, outputs, embeddings, training artifacts, and subprocessors.
- Assess impacts if outputs drive decisions about individuals.
- Check retention, deletion, rights, and statutory rules.
- Conduct privacy risk screening or PIA/DPIA where needed.
- Test live transmitted payloads rather than trusting "no training" marketing claims.

**Do not ban all AI by default**, yet require every new AI adapter to pass purpose/recipient/field verification before touching personal data.

## 19. Recipient Further Use and Onward Transfers

Data can traverse chains:

```text
Learning Platform
  -> Email Sender
      -> Delivery Subprocessor
      -> Monitoring Provider
  -> Analytics Provider
      -> Cloud Storage/Processing Subprocessor
```

These branches are examples—**never assume live vendors match these exact subprocessors**. Verify real lists, roles, and data flows.

### 19.1. Contracts and Technical Controls Must Align

When parties process on instructions, agreements may restrict out-of-task reuse and govern onward transfers, staff, retention, incidents, and rights. Yet contract clauses **cannot stop systems from sending excess payloads**, nor do technical filters replace contractual obligations.

Combine:

1. **Vetting:** roles, receiving purposes, data types, onward processors, locations.
2. **Agreements:** tasks and reuse restrictions per law/activity.
3. **Technical design:** field allowlists, egress, auth, tenant/subject scope.
4. **Verification:** vendor reports, payload tests, audits, and rights.
5. **Changes:** review when vendors add purposes, subcontractors, or regions.
6. **Termination:** revoke access, delete/return/restrict, and verify per obligations.

### 19.2. "Same Corporate Group" Does Not Make Purposes Compatible

Two legal entities sharing a brand can carry distinct roles and obligations. Intra-group sharing must still constrain actors, purposes, and datasets. Never substitute "intra-group transfer" for scope analysis.

### 19.3. Cross-Border Data Transfers

Flows crossing regions/countries require evaluating **storage, processing, remote access, subprocessors, roles, and legal conditions** applicable at execution time.

Never assume `region=local` in config stops data from moving elsewhere if SDKs, remote support, backups, or live network routes cross borders. Nor mechanically apply one GDPR rule to every Vietnamese operation; Legal/Privacy specialists must identify exact laws, timing, and context.

## 20. Public Sharing: No Fixed Recipient

A dashboard URL marked `public` exposes data to anyone, search crawlers, and screenshots.

Risks spike for:

- Children's grades and identities.
- Rosters of sensitive classes or events.
- Location, health, or financial records.
- Data joinable with public external sources.

### 20.1. Privacy by Default, Controlled Publication

- Keep accounts/profiles private by default absent assessed need.
- Display minimal fields to appropriate audiences.
- Require authentication/authorization unless publication is genuinely needed.
- Clarify purposes, notices, choices, and consequences when users share.
- Avoid relying on unguessable URLs instead of authorization.
- Maintain processes to unpublish, delete from owned systems, and evaluate uncontrolled copies.
- Apply heightened protections for children's or vulnerable-group data.

Never call generating a public link "sharing within a team" without real audience controls.

## 21. Sensitive Data, Inferred Data, and Re-Identification

Recipients need not know names to link data to individuals via:

- Persistent UUIDs;
- Hashed emails;
- Location/timestamp sequences;
- Clickstream journeys;
- Overly small cohort data;
- Behavioral prediction scores;
- Embeddings/vectors;
- Rare feature combinations.

An aggregate metric reporting purpose can still cause **new privacy harm** if recipients join outputs with learner rosters or publish granular breakdowns.

### 21.1. Questions Before Transferring High-Risk Data

1. Can data directly or indirectly identify anyone?
2. Is sensitive or special-category data involved under applicable law?
3. Are children or vulnerable groups involved?
4. Does the recipient hold auxiliary data enabling linkage/re-identification?
5. Could a field infer special traits or drive adverse decisions?
6. Can yes/no flags, aggregates, coarser granularity, or local processing replace it?
7. Can duration and recipient permissions be tightened?
8. Which legal conditions, notices, or PIA/DPIAs apply?
9. Can subjects access/rectify/object/restrict under law?
10. If misdirected, how far can spread be contained?

A lower-data solution must still **serve the valid purpose without causing disproportionate other harm**; never minimize in ways that break mandatory services.

## 22. Consent, Choices, and Subject Rights Can Halt Sharing

### 22.1. Separate Rights per Purpose

Examples:

- User withdraws consent for optional newsletters: newsletter senders must stop within scope relying on that withdrawn consent.
- User stays enrolled in courses: transactional alerts continue under their separate assessed purpose/conditions.
- User objects to one processing type: identify exactly which activities apply rather than blindly erasing or keeping everything.
- Erasure request: evaluate specific purposes, duties, and exceptions while coordinating relevant recipients.

### 22.2. Never Treat "No Record" as `GRANTED`

An anti-pattern:

```java
// Wrong for activities genuinely requiring consent:
boolean allowed = consent == null || consent.isGranted();
```

Safer thinking:

```java
// Slice only for consent-requiring purposes:
boolean allowed = consent != null
        && consent.isCurrentlyValidFor(subjectRef, purposeId);
```

Add scope, version, evidence, withdrawal checks, and statutory conditions. **Never apply this boolean check universally to all activities**, since not all processing relies on consent.

### 22.3. Sending DSARs to Recipients Does Not Mean Complete

A helpful state progression:

```text
RECEIVED
  -> SCOPED_AND_VERIFIED
  -> RECIPIENT_NOTIFIED
  -> RECIPIENT_ACKNOWLEDGED
  -> ACTION_IN_PROGRESS
  -> ACTION_VERIFIED / PARTIAL_OR_EXCEPTION
  -> USER_RESPONSE_FINALIZED
```

`ACKNOWLEDGED` proves only receipt of notice—not deletion, rectification, or restriction. User replies must truthfully state verified outcomes and validated duties/exceptions.

## 23. Retention, Deletion, and Backups at Recipients

Purposes cannot be controlled solely at send time. Know **how long recipients retain data and how lifecycles end**.

| Location | Reuse Risk | Controls to Review |
| --- | --- | --- |
| Vendor databases | Out-of-task reuse | Contracts, retention caps, rights, deletion/return |
| Vendor logs/APM | Request body copies | Masking, field limits, TTLs |
| Queues/DLQs | Retries post-purpose expiry | TTLs, purges, send-time gates |
| Backups/archives | Data resurfacing on restore | Lifecycles and reconciliation |
| Training data/embeddings | Copies outliving transactions | Purpose reviews, retention, rights |
| Internal file exports | Recipients forwarding onward | Access controls, expiry, inventories |
| Caches/search indexes | Deleted data still served | Invalidations, index reconciliation |
| Subprocessors | Losing track of storage sites | Onward registers, deletion evidence |

### 23.1. Legal Holds Do Not Permit Unlimited Use

If records require preservation under verified legal obligations, limit retention scope accordingly. **Keeping data for compliance does not authorize using it for ads or AI models.**

Upon termination, evaluate per-activity retention—neither wiping everything unlawfully nor keeping infinite copies "just in case."

### 23.2. Restores Can Resurrect Stale Sharing Behavior

After backup restores, consent, policy, or erasure states may revert. Designs should **replay/reconcile decisions post-snapshot**, audit tokens/jobs, and block workers from sending out-of-condition data before reopening traffic.

## 24. Access Control and Least Privilege in Sharing

Staff permitted to view one profile **do not gain export rights**, and services reading databases **do not gain vendor-sending rights**.

Combine:

- **RBAC:** role-based functions.
- **ABAC/ReBAC:** tasks, classes, tickets, subjects, tenants, and active relationships.
- **Object-level authorization:** exact records, no IDOR/BOLA.
- **Field-level restriction:** exact attributes, no unneeded `SELECT *`.
- **Purpose gates:** exact activities and conditions.
- **Recipient gates:** exact destinations, roles, and agreements.
- **Operation scope:** `READ_ONE` differs from `BULK_EXPORT` or `PUBLIC_SHARE`.
- **Time-bound access:** vendor/support access expires when tasks finish.

### 24.1. Avoid Support/Break-Glass Shortcuts

Emergency access for incidents or special support may be necessary, yet **creates no blanket legal exception**. Require justification, authority, scope, expiry, audits, and post-reviews.

A permanent `ROLE_SUPERADMIN` token given to a remote-support vendor makes out-of-purpose sharing nearly impossible to control, even without known incidents.

## 25. When Purposes or Recipients Change, Review Before Enabling

Common triggers:

- Adding marketing, profiling, AI training, or research purposes.
- Adding fields, especially sensitive or inferred data.
- Changing email vendors, analytics SDKs, cloud providers, or subprocessors.
- Adding endpoints, webhooks, file exports, or regions.
- Converting private reports into public dashboards.
- Increasing retention, broadening access, or enabling bulk exports.
- Adding children or new user groups.
- Vendor notices altering data-use terms.
- Expired contracts, withdrawn rights, or incidents.
- Verified statutory or regulatory shifts.

### 25.1. Purpose-Change Approval Template

```yaml
change_id: new-learning-ai-disclosure
sender_activity: show_learner_progress
proposed_recipient: candidate-ai-vendor
current_purpose: allow_learner_to_continue_course
new_sender_purpose: recommend_next_learning_content
recipient_purpose: PENDING_AI_VENDOR_USE_REVIEW
proposed_fields:
  - course_completion_events
  - lesson_timing
data_minimization_alternatives:
  - aggregate_course_patterns
  - local_recommendation
  - synthetic_training_dataset
legal_conditions_review: PENDING
privacy_risk_review: PENDING
notice_and_rights_review: PENDING
vendor_and_subprocessor_review: PENDING
approval_state: DRAFT
outbound_enabled: false
```

Never set `outbound_enabled=true` merely because the vendor name is filled in. Require authorized decisions, legal conditions, limits, and tests. Contract or SDK changes must trigger appropriate reviews, not just code deploys.

## 26. RACI: Accountability for Preventing Out-of-Purpose Sharing

| Activity | Processing/Product Owner | Data Owner | Privacy Owner | Legal/DPO by role | Vendor Owner | Engineering/Security |
| --- | --- | --- | --- | --- | --- | --- |
| Propose sharing purpose | **A/R** business | C | C | C | C | C |
| Lock fields and records | C | **A/R** | C | C when needed | C | R mapping |
| Review legal conditions/recipient roles | C | C | R coordinate | **C/specialist** per authority | C | I |
| Assess notices, rights, privacy impact | C | R data description | **A/R** process | C | C | R evidence |
| Review subprocessors/contracts/regions | C | C | C | C | **A/R** | R security |
| Design policies/DTOs/egress/workers | C | C | C | I | C | **A/R** technical |
| Verify data flows and contract tests | I | R verify fields | C | I | C | **A/R** test/monitor |
| Revoke sharing upon end | **A** per authority | R scope | C | C | **R** vendor | **R** keys/jobs/egress |
| Handle purpose misuse/incidents | I | R data | R privacy impact | C duties | R vendor | **A/R** containment |
| Coordinate rectification/erasure at recipients | C | **A** data scope | R rights | C exceptions | R contact | R evidence |

RACI is an **internal reference model**; it does not assign statutory controller/processor status or DPO powers. Business decision-makers **cannot sign away mandatory legal duties**. Establish independent advisory/oversight roles where required by law.

### 26.1. Disagreements Between Product Goals and Privacy

Example: Product wants full profiles to boost AI quality, while Data Owner identifies only course completion history as needed and Privacy proposes local computation.

Responsible process:

1. Write sender and recipient purposes **separately**.
2. Evaluate effectiveness and necessity of each field.
3. Explore lower-data or no-share options.
4. Verify law, notices, rights, vendors, and risks.
5. Identify missing controls and evidence.
6. Obtain authorized decisions within scope if permitted.
7. Block data emission until mandatory conditions pass.
8. Set review triggers and stop criteria.

**Risk acceptance never validates an unconditioned activity.**

## 27. Detecting Out-of-Purpose Sharing via Telemetry

Prove rules work by pairing **approved decisions** with **observed live flows**.

| Evidence/Metric | What to Detect | Limitation |
| --- | --- | --- |
| Outbound endpoints vs. recipient register | Unlisted endpoints/SDKs | Blind to payloads without proper inspection |
| Exact-field schema contract tests | Field drift | May miss dynamic events |
| Unreviewed new purposes | Governance backlog | Does not automatically mean active breach |
| Policy-blocked sharing attempts | Out-of-scope attempts | High counts may stem from tests or misconfigs |
| Runtime policy version vs. approved | Stale caches/rollouts | Must verify live validity and conditions |
| Access/export logs by operation | Anomalous bulk disclosures | Audits must stay minimal and protected |
| Withdrawal-to-send-time enforcement | Do senders obey conditions? | Applies only to choice-dependent purposes |
| Subprocessor and region change reviews | Onward drift | Vendor self-reports need cross-checking |
| Vendor deletion completion evidence | Were rights executed? | ACK differs from completion |
| Retention jobs, queue TTLs, restore checks | Does data outlive purpose? | Job success does not prove all copies gone |
| PIA/DPIA reviews triggered by new AI/public sharing | Are new risks evaluated? | Does not replace legal conclusions |
| Incident root-cause & follow-up tests | Were gaps truly fixed? | Ticket closure does not prove zero risk |

### 27.1. Audits Also Need Purpose and Retention

Never log every personal request/response just to prove "blocked." Record **actor reference, activity/purpose ID, recipient ID, operation, decision/reason, policy version, timestamp, and correlation ID**—enough to investigate without copying full payloads.

Audit records can still constitute personal data, especially when reflecting employee or subject actions. Enforce access control, retention, and separate audit purposes.

## 28. Responding After Out-of-Purpose Sharing Occurs

Not all improper sharing involves hackers. A misconfigured SDK, cross-tenant export, or misdirected partner file can send data to **out-of-scope recipients**.

### 28.1. Practical Workflow

```mermaid
flowchart TD
    ALERT[Potential purpose violation detected] --> CONTAIN[Halt flow, revoke tokens/links, or restrict access]
    CONTAIN --> FACTS[Verify data, actual recipients, timestamps, and copies]
    FACTS --> IMPACT[Assess impact on subjects, rights, and obligations]
    IMPACT --> LEGAL[Privacy/Legal/Security determine statutory notices and response]
    LEGAL --> VENDOR[Work with recipient: restrict, erase, gather evidence]
    VENDOR --> FIX[Fix policies, DTOs, endpoints, SDKs, permissions, processes]
    FIX --> TEST[Re-test end-to-end and reconcile]
    TEST --> MONITOR[Monitor fallout, rights requests, closure evidence]
```

1. **Contain:** halt new sends, disable exports/SDKs, or revoke links as appropriate.
2. **Preserve minimal evidence:** keep only details needed to investigate without creating widespread uncontrolled copies.
3. **Identify:** exact recipients, datasets, data types, subject counts, timestamps, onward recipients.
4. **Assess:** individual risks, special data, children, copyability, real harm.
5. **Legal/privacy response:** check incident/breach handling and notification duties per law, contracts, and actual roles; never invent generic deadlines.
6. **Recipient action:** demand stopping use, deletion/restriction, or retraction where feasible; track evidence.
7. **Remediate:** fix the leak—DTOs, queries, recipient allowlists, permissions, SDK gates, queues, contracts.
8. **Verify:** negative tests, network, subprocessors, tokens, and rights.
9. **Communicate:** never claim "deleted everywhere" right after emailing the vendor.
10. **Prevent recurrence:** update governance/PIA/training and corresponding review triggers.

### 28.2. Routine Notices Do Not Replace Incident Notifications

A privacy notice stating "we share with service providers" does not replace duties to **handle or notify an incident** if statutory conditions trigger. Similarly, an NDA does not erase the consequences of misdirected data.

## 29. Practical Exercises

### Exercise 1 – Service Emails Reused for Ads

**Context:** Emails were collected to send enrolled class details. Marketing wants to export all emails and progress to an ad platform.

**Requirement:** Write original purpose, sender, and recipient purpose; design review steps, minimal data choices, and worker blocking checks.

*Hint:* Never treat academic alert authority as ad authority; separate purposes and bases.

### Exercise 2 – Vendor Adds Training Purpose

**Context:** An AI vendor summarizing tickets announces it will use prompts to improve its general models.

**Requirement:** Separate inference from training, inspect vendor roles, strictly needed fields, rights, and retention; propose raw-data-free options.

*Hint:* Never extrapolate independent-use rights from legacy inference contracts.

### Exercise 3 – Field Drift in a Java Entity

**Context:** Sender emits `CustomerEntity`; `medicalNote` and `fraudRiskScore` were recently added to the entity.

**Requirement:** Design DTOs, queries/projections, and exact-field JUnit tests; list supplemental network tests.

*Hint:* Never merely hide fields in the frontend.

### Exercise 4 – SDK Fires Before Choice

**Context:** Analytics SDK emits `deviceId`, `learnerId`, and lesson URLs before applicable conditions are satisfied.

**Requirement:** Map sharing points, recipient catalog, client/server gates, browser network tests, and handling of already-sent data.

*Hint:* Showing a dialog after network requests fired is insufficient.

### Exercise 5 – Worker Sends After User Withdrawal

**Context:** Marketing task queued yesterday; user withdrew choice before the sender executed.

**Requirement:** Specify checking freshest subject/purpose choices, retries, and vendor reconciliation.

*Hint:* Never rely on queued `approved=true` snapshots for delayed sends.

### Exercise 6 – Multi-Purpose Shared Warehouse

**Context:** A BI analyst needs only per-course completion counts, yet warehouse grants allow exporting emails, grades, and IPs across all tenants.

**Requirement:** Write aggregate SQL, separate export permissions, tenant scoping, and small-group checks.

*Hint:* Centralized warehouses do not merge distinct purposes.

### Exercise 7 – Accidental Public Link

**Context:** A class progress dashboard holding names and grades was turned into a public link.

**Requirement:** Identify unbounded recipients, prevention measures, impact on children, incident response, and retraction limits.

*Hint:* Unguessable URLs do not replace authentication/authorization.

### Exercise 8 – New Subprocessor and Region

**Context:** An email vendor opens support from another region and changes its downstream mail handler.

**Requirement:** Draft a change-review checklist covering recipients, jurisdictions, contracts, rights, and technical tests.

*Hint:* Look beyond database region—check remote access and live flows.

### Exercise 9 – Misdirected CSV

**Context:** Staff authorized to view 20 tickets sends a CSV of 2,000 learners to an external address.

**Requirement:** Distinguish purpose/scope/recipient failures, containment, actual recipient checks, obligations, evidence, and ways to curb bulk exports.

*Hint:* View access does not permit bulk export.

### Exercise 10 – Designing a Policy Gate

**Context:** An API accepts `purpose`, `recipientUrl`, and `payload` from clients and forwards them whenever the JWT holds `ROLE_ADMIN`.

**Requirement:** Redraw trust boundaries, add recipient allowlists, per-purpose/field/row gates, server-side identities, and negative tests.

*Hint:* Admin roles do not grant sharing arbitrary data to dynamic URLs.

### Exercise 11 – Erasure Rights at Vendors

**Context:** User requests deletion of unneeded data. App deleted DB rows, vendor only acknowledged receipt, and backups could restore old tasks.

**Requirement:** Design recipient rights tracking, retention exceptions, proof of deletion, and post-restore replay guards.

*Hint:* `ACKNOWLEDGED` differs from `ACTION_VERIFIED`.

### Exercise 12 – Scoring an Existing System

**Context:** A team boasts "100% of APIs use HTTPS, vendors have NDAs," yet lacks field mappings, SDK inspections, and subprocessor tracking.

**Requirement:** Pick the 5 highest-priority controls to implement first, define owners, and specify evidence proving they work.

*Hint:* Measure **where and what data actually leaves the system**, not contract counts.

## 30. Checklist Before Sending Personal Data to Recipients

- [ ] Concrete **sender purpose**, processing activity, and owner defined.
- [ ] Concrete **recipient purpose** defined, separating on-behalf processing from independent use.
- [ ] Recipient role reviewed per activity and applicable law.
- [ ] Never rely solely on vendor names, NDAs, or HTTPS as authorization.
- [ ] Subjects, data categories, fields, records, and needed precision identified.
- [ ] Lower-data or local-computation options evaluated; never pass raw entities by default.
- [ ] Recipient IDs and endpoints come from trusted registries/adapters, never arbitrary client picks.
- [ ] Actor/service identities authenticated and scoped to exact duties.
- [ ] Tenant, resource, subject, and operation verified against live permissions.
- [ ] `BULK_EXPORT`, `PUBLIC_SHARE`, and `SEND_ONE` carry distinct permissions where needed.
- [ ] Relevant lawful bases and legal conditions verified; never substitute internal policies for law.
- [ ] Privacy notices reflect actual flows and recipients/categories per obligations.
- [ ] Consent/choices where required checked for **exact subject, exact purpose, and active validity**.
- [ ] Independent-basis activities never wrongly blocked by unrelated purpose preferences.
- [ ] Recipient contracts cover reuse limits, onward transfers, and subprocessors appropriately.
- [ ] Processing regions, backups, remote support, and transfer conditions reviewed where relevant.
- [ ] Sensitive data, inferred data, children, and re-identification risks assessed.
- [ ] SDKs/browsers/mobiles, pixels, and cookies network-tested pre-release.
- [ ] Webhooks, queues, retries, and DLQs hold minimal payloads with send-time checks.
- [ ] BI, warehouses, exports, and notebooks enforce purpose/field/tenant controls.
- [ ] AI prompts, inference, training, and usage logs enforce separate purposes.
- [ ] Policies hold versions, approval authority, active statuses, expiry, and review triggers.
- [ ] `DRAFT`, `REVIEW_REQUIRED`, and `PENDING` never count as `PERMIT`.
- [ ] DTOs/projections carry exact-field tests; no freeform JPA entity serialization.
- [ ] Integration tests cover cross-tenant, wrong recipients, new purposes, excess fields, and expired policies.
- [ ] Network egress and recipient drift monitored across both clients and backends.
- [ ] Retention, subject rights, deletion/return, and backup/restore link cleanly with vendors.
- [ ] Tokens, service accounts, webhooks, and export jobs revoked when sharing ends.
- [ ] Designated owners handle purpose misuse, containment, and incident duties.
- [ ] Audits ensure accountability without storing unneeded full PII payloads or secrets.
- [ ] Privacy risk screening/PIA/DPIA conducted when law or risk requires.
- [ ] Live verification evidence defined beyond an `APPROVED` stamp.

## 31. Summary

1. **Preventing out-of-purpose sharing means controlling live behavior**, not merely writing "do not mis-share" in policies.
2. **Sender purpose differs from recipient purpose and further-use purpose**; understand all three before data leaves the system.
3. **Available data, read access, NDAs, HTTPS, or privacy notices do not automatically permit sharing for new activities.**
4. **`PERMIT` decisions must stay tightly scoped:** actor, subject, resource/tenant, purpose, operation, fields, recipient, and active conditions/timing.
5. **Prevent early and block at emission:** purpose/recipient registries, DTOs, authz, choice gates where needed, egress policies, and contract tests.
6. **Never overlook side paths:** SDKs, queues, retries, BI/exports, AI, clouds, remote support, public links, and subprocessors.
7. **Sharing does not end at HTTP 200:** vendor retention, onward use, subject rights, erasure, and restores belong to purpose limitation.
8. **Upon changes or errors, re-review and act decisively:** halt flows, inspect recipients, assess impact, remediate, and verify before re-enabling.

> **Final review question:** "For **which specific purpose** is this data leaving the system, to **which recipient and receiving purpose**, holding **only which fields and subjects**, under **which active conditions**—and can we prove via code, minimal logs, network tests, contracts, and rights workflows that **no side path is quietly reusing it beyond that scope**?"
