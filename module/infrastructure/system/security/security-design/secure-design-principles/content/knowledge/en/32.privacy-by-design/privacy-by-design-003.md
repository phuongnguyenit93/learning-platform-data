# Purpose Limitation — Limiting Data Processing Purposes

## 1. Learning Objectives and Context

After this lesson, learners can:

- Explain the **purpose limitation** principle in Privacy by Design and distinguish it from data minimization, storage limitation, and access control.
- Translate a business objective into **concrete data processing rules** clear enough to design APIs, services, event streams, data stores, and access policies.
- Identify **purpose shifts** when data crosses trust boundaries, is shared with partners, or is reused for analytics, advertising, or model training.
- Design controls following **least privilege, secure defaults, defense in depth, and fail securely**; verify that systems actually deny processing outside approved purposes.
- Establish tests, audit evidence, and review gates for secondary purposes before deployment.

**Module Scope:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` focuses on applying secure design principles, defining trust boundaries, reducing attack surfaces, and evaluating architectural decisions. Within the **Privacy by design** chapter, purpose limitation bridges commitments made to data subjects and the technical mechanisms ensuring data is processed strictly for authorized purposes.

A system can encrypt data thoroughly yet still violate privacy if it repurposes that data without authorization. Security blocks unauthorized access; **purpose limitation** also governs **usage by users or services that already hold valid technical access**.

## 2. What Is the Purpose Limitation Principle?

**Purpose limitation** requires organizations to define **specific, explicit, and legitimate** purposes for processing personal data before or at the time of collection and to avoid subsequently processing that data in ways incompatible with those defined purposes, unless appropriate legal bases and conditions under applicable law are met.

In other words, the question does not stop at "May the system read this field?" but continues:

> **"For which purpose, in what context, under what basis, and with what evidence is the system permitted to read this field?"**

Example: a delivery app collects a street address to deliver an order to the right recipient. Using that same address to build neighborhood ad-targeting profiles is a **different processing purpose**, which must be defined, assessed, and subject to its own conditions. Having "data already in the database" or "operators holding read permissions" is never sufficient justification to reuse data automatically for a new purpose.

**Legal Note:** The principle's phrasing appears across many data protection frameworks; exact requirements around legal bases, notices, consent, compatible further processing, and exceptions depend on applicable laws, party roles, and data categories. The sections below describe architectural control patterns without assuming every operation requires consent or every secondary purpose is unconditionally prohibited.

### 2.1. How Specific Is "Specific"?

A sufficiently clear purpose must state the **business outcome**, **required data categories**, **processing actors/principals**, and **usage scope**. Vague purposes like "improve the service," "support business operations," or "deliver the best experience" are typically too broad to enforce in testable policies.

| Vague Description | Actionable Description | Initial Data and Boundaries |
| --- | --- | --- |
| "Order processing" | Confirm, pack, and deliver orders placed by the user | Order ID, delivery address, required contact details; limited to fulfillment team and approved carriers |
| "System protection" | Detect anomalous logins and prevent account takeover | Login events, timestamps, device signals with bounded retention and restricted read access |
| "Business analytics" | Calculate weekly order completion rates from pseudonymized data | Order status events; restricted to analysts/services authorized under policy |
| "Customer outreach" | Send invoices and delivery updates for active orders | Transactional email/phone; does not automatically permit promotional messaging |
| "Personalization" | Rank catalog items by in-app interaction once processing conditions are met | Bounded behavioral data, usage policies, and user choices |

A clearly described purpose is **not automatically lawful**. Defining a purpose must remain distinct from verifying the **processing basis** and other obligations. For instance, a very specific marketing purpose must still satisfy applicable regulations and user choices in relevant jurisdictions.

### 2.2. Distinguishing Related Principles

| Principle | Primary Question | Shipping Address Example |
| --- | --- | --- |
| **Purpose limitation** | Why is it processed? | Use address to deliver the placed order; review separately before using for ad targeting |
| **Data minimization** | How much data is needed for that purpose? | Collect only delivery address fields; omit exact GPS coordinates when unnecessary |
| **Storage limitation** | How long is data retained? | Delete or apply applicable retention rules once the retention schedule expires |
| **Access control** | Who may operate on the data? | Couriers view only the address segment needed for assigned orders |
| **Transparency** | What are data subjects informed of? | Explain that address is used for delivery and which carrier categories receive it |
| **Security** | How is data protected? | TLS, encryption at rest, auditing, and access control |

These principles **complement rather than replace one another**. Encryption and RBAC can keep outsiders from stealing addresses; they do not stop an authorized marketing service from misusing addresses off-purpose if business-layer policy enforcement is missing.

## 3. Defining Purposes at Design Time

Every collected dataset should link to a version-controlled specification, often called a **purpose registry**. This is a **recommended design pattern**, not a mandatory standard name for a specific product.

A purpose entry should answer:

1. **Purpose ID and version:** stable identifier, e.g., `ORDER_FULFILLMENT_V1`; human- and machine-readable display name.
2. **Objective and scope:** permitted operations, explicitly excluded activities; associated endpoints, jobs, and background tasks.
3. **Subjects and data:** data categories, sensitivity level, owner, collection source, data subject groups, and tenant/regional boundaries.
4. **Basis and processing conditions:** basis verified by responsible teams, choice/consent requirements if any, and links to active contracts/policies/notices.
5. **Recipients and retention:** internal services, third-party processors, countries/regions where applicable, retention limits, and deletion rules.
6. **Enforcement policy:** which actors/services may read, write, export, or aggregate; runtime checks required.
7. **Ownership and evidence:** accountable owner, risk assessments, review date, and point of contact for purpose changes.

Illustrative YAML registry entry for **architectural documentation**, not a direct drop-in config file:

```yaml
purpose_id: ORDER_FULFILLMENT_V1
title: Deliver confirmed customer orders
description: Use required data to prepare and deliver orders placed by the user
data_categories:
  - recipient_name
  - shipping_address
  - order_reference
allowed_operations:
  - fetch_for_assigned_order
  - dispatch_to_approved_carrier
service_owners:
  - fulfillment-service
allowed_recipients:
  - approved-shipping-provider
retention_rule_id: order-shipping-retention
processing_conditions_ref: order-processing-policy-v3
privacy_notice_ref: customer-order-notice-v4
policy_version: 1
status: approved
```

The registry captures **intended policy**, not self-sufficient proof of lawful processing. Fields such as `processing_conditions_ref` and `retention_rule_id` must point to real policies enforced by services.

## 4. Purpose Must Follow the Entire Data Lifecycle

Checking only at collection time is insufficient. Data flows through APIs, message brokers, caches, data lakes, backups, dashboards, AI pipelines, and partners. Every hop can become a point of **silent scope expansion**.

```mermaid
flowchart TD
  U["User / data source"] --> N["Appropriate notice and choice"]
  N --> I["Collect via API"]
  I --> C{"Purpose, basis, and data necessity valid?"}
  C -->|No| D["Reject or minimize data"]
  C -->|Yes| P["Attach provenance metadata and policy"]
  P --> S["Store with authorization and retention limit"]
  S --> A{"Processing task has approved purpose?"}
  A -->|Yes| W["Process within scope"]
  A -->|No| R["Block; emit policy event"]
  W --> E{"Share or further process?"}
  E -->|Yes| V["Evaluate purpose, basis, recipient, scope"]
  V --> A
  E -->|No| K["Retain per schedule; delete/restrict per policy"]
  R --> K
```

### 4.1. Collection: Declare Purpose Before Capturing Data

In UI forms and APIs, state the exact purpose and avoid requesting extra fields "for later use." For example, a shipping address entered for order fulfillment must not default to advertising use. When distinct purposes exist, design choices and states tailored to corresponding legal requirements rather than bundling independent purposes into a single mandatory button.

Enforce required-data checks server-side. Hiding an input field in the frontend is inadequate protection: clients can still submit extra fields in requests. APIs should enforce schema validation, field allowlists, size checks, and per-data-type constraints.

### 4.2. Storage: Preserve Provenance and Processing Conditions

Records should maintain a link to their collection source and **defined purpose**, either directly on the record or via reliably queryable metadata/lineage. Example:

```json
{
  "record_id": "ship_7e91",
  "subject_ref": "customer_2ab4",
  "data_category": "shipping_address",
  "collected_for": ["ORDER_FULFILLMENT_V1"],
  "source_event_ref": "order_confirmed_8391",
  "collected_at": "2026-12-03T03:05:00Z",
  "policy_version": 1,
  "retention_rule_ref": "order-shipping-retention"
}
```

This is an illustrative model. Metadata itself can be sensitive, so restrict access and avoid placing real identifiers into logs or traces. **Never trust client-supplied `collected_for` values:** only authenticated collection services should assign them based on the registry and actual collection events.

### 4.3. Internal Use: Verify Both Role and Purpose

RBAC answers "can this service read this table?"; **purpose-aware access** also verifies "does this task hold an approved purpose for this data category?" For example, `analytics-service` may be permitted to view daily completed order counts without being permitted to read full shipping addresses for customer profiling.

Policies must evaluate **workload identity, operation, resource, tenant, processing basis, and relevant user choice state**, rather than blindly trusting a `purpose=MARKETING` query parameter.

### 4.4. Sharing, Exporting, and Further Processing

Before transferring data to another party, verify the recipient's identity, purpose and role, minimum dataset, governing agreements, and safeguards. If a carrier only needs recipient name and address for an assigned delivery, do not send purchase history or full user profiles.

For analytics, model training, or new integrations, perform a **secondary purpose assessment** before opening access paths. Pseudonymization (replacing direct IDs with tokens) reduces identification risk, yet does not automatically render data anonymous or authorize unrestricted reuse.

### 4.5. Restriction, Deletion, and Condition Changes

When a purpose ends, retention expires, or a processing condition no longer holds, the system must execute the corresponding policy: halt processing, restrict access, delete, or retain strictly within another applicable legal obligation. Consent withdrawal, where applicable, typically requires stopping future consent-based processing; **do not assume every record must be wiped immediately if an independent valid retention basis exists**.

Update derived data, caches, indexes, queues, and third-party exports per policy. Backups need dedicated schedules and safeguards so restores do not revive terminated processing.

## 5. Trust Boundary Model for Processing Purpose

Consider an e-commerce platform with the following components:

```mermaid
flowchart LR
  B["Client application"] --> G["API / Identity Gateway"]
  subgraph T["Transaction Service Domain"]
    G --> O["Order Service"]
    O --> F["Fulfillment Service"]
    O --> DB[("Order Store")]
    F --> DB
  end
  F -->|Order delivery data only| SH["Shipping Partner"]
  DB -->|Controlled data| ETL["Data Pipeline"]
  ETL --> AN["Analytics Workspace"]
  ETL -.-> M["Marketing / ML"]
  M --> PC{"New purpose review gate"}
```

Trust boundaries to evaluate:

| Boundary | What Data Could Be Misused? | Design Decision |
| --- | --- | --- |
| Client → API | Users/SDKs inject extra fields, self-assert `purpose_id` or consent flags | Never trust input as proof of processing basis; verify via session and source records |
| Order → Fulfillment | Full customer profile leaking into delivery flows | Use order-scoped DTOs; verify purpose and order assignment |
| Fulfillment → partner | Data leaving organizational control | Purpose contract, retention limit, minimal fields, transport protection, and recipient review |
| Transaction DB → Analytics | Operational transaction data entering reporting space | Lineage, purpose checks, identity separation, de-identification, and access control |
| Analytics → Marketing/ML | Data potentially reused incompatibly | Secondary purpose approval gate and new data policies prior to processing |
| Pipeline → logs/telemetry | Personal attributes leaking into traces/logs | Source-side masking, attribute allowlists, retention and query limits |

No boundary is implicitly trustworthy merely because components share a VPC or cloud account. Multi-tenant services, dev environments, external vendors, and analytics admins represent distinct privilege domains.

## 6. Designing Purpose Enforcement Policies

The goal is to **permit a processing action only when all required conditions are satisfied**, and deny or minimize data when proof is missing. This applies **fail securely** and **least privilege** to privacy.

### 6.1. Policy Attributes to Verify

| Attribute | Trusted Source | Control |
| --- | --- | --- |
| `actor` and `workload_id` | Identity provider, service mesh, verified tokens | Identify the accountable service/user executing processing |
| `operation` | Registered endpoint/job, not payload alone | Distinguish read, export, share, aggregate, and train |
| `requested_purpose` | Approved task → purpose registry mapping | Prevent arbitrary self-declared purposes bypassing policy |
| `data_category` and `collected_for` | Server metadata attached at collection | Compare original purpose against new purpose |
| `tenant` and `subject_ref` | Verified session and system ownership records | Prevent cross-tenant or cross-user access |
| `processing_conditions` | Applicable policy/consent/contract system | Verify valid basis and choices at processing time |
| `retention_state` | Retention and lifecycle service | Block reactivation of expired/restricted records |
| `recipient` | Vendor registry and contracts | Share only with approved recipients and scopes |

**All layers must pass concurrently:** the service holds technical IAM permissions, the purpose policy allows the action, data remains valid for use, subject/tenant scopes match, and the recipient is approved. Never let a single header, unverified claim, or caller-supplied column override all checks.

### 6.2. Service-Layer Pseudocode

The following illustrates **control sequencing**, not a specific framework or policy-engine API:

```python
def can_process(auth_context, operation, record, recipient=None):
    # auth_context is verified by middleware, never taken from raw client body.
    policy = purpose_registry.for_operation(
        auth_context.workload_id, operation
    )

    if policy is None or policy.status != "approved":
        return deny("unapproved_purpose")

    if not iam.allowed(auth_context, operation, record.resource):
        return deny("insufficient_permission")

    if not tenant_policy.in_scope(auth_context, record):
        return deny("cross_tenant")

    if record.is_restricted or retention.expired(record):
        return deny("restricted_or_expired")

    decision = processing_conditions.evaluate(
        purpose=policy.purpose_id,
        source_purposes=record.collected_for,
        subject=record.subject_ref,
        data_category=record.data_category,
        context=auth_context,
    )
    if not decision.allowed:
        return deny("purpose_or_conditions_not_met")

    if recipient is not None and not sharing_registry.allowed(
        policy.purpose_id, recipient, record.data_category
    ):
        return deny("recipient_not_approved")

    return allow(
        fields=policy.allowed_fields_for(operation),
        audit_context=policy.purpose_id,
    )
```

`processing_conditions.evaluate` is a **real decision point that must be implemented**, potentially checking purpose compatibility, legal bases, notices, data subject choices, and other obligations. It cannot be replaced by a single string comparison `requested_purpose == collected_for`: some further processing may be valid under distinct conditions, whereas matching purpose names can still exceed permitted scope.

`allow` should return an **approved field list** rather than a plain boolean. Queries and data access layers must use that list to project results instead of trusting application code to strip extra fields after fetching full rows.

### 6.3. Purpose Policy States and Changes

Systems may track `approved`, `suspended`, and `retired` states for purpose policies; changes require an owner, approval, and version history. When a purpose is retired, background jobs, export tokens, scheduled reports, and pipelines relying on it must be re-evaluated. Renaming a label in the UI does not automatically revoke service account permissions.

## 7. Preventing Uncontrolled Secondary Purposes

**Purpose creep** occurs when collected data gradually drifts beyond its defined purpose without assessment, notice, or appropriate conditions. It frequently hides behind phrases like "we already have the data," "it's internal only," or "it's still for the same customer."

Examples to watch for:

- Location data collected solely for delivery used to infer workplace locations for ad segmentation.
- Authentication logs collected for account-takeover detection used to measure employee productivity without separate purpose and condition review.
- Customer support transcripts fed into general model training even though users communicated solely to resolve support tickets.
- Single-tenant metrics published in external benchmarks where the tenant's identity can be inferred.

### 7.1. Review Gate for Further Processing

When a product team proposes a new use case, the workflow should include:

1. **Document the proposal:** what the new purpose is, how it differs from the original purpose, and which data and recipients are involved.
2. **Assess compatibility and basis:** specialized teams review applicable regulations, connection between purposes, collection context, reasonable expectations, data nature, impact on individuals, and safeguards.
3. **Seek less intrusive alternatives:** aggregated metrics, true anonymization, reduced granularity, or non-personal data.
4. **Update notices, choices, and contracts** where required; archive version and effective-date evidence.
5. **Update policies, lineage, retention, and sharing rules**, then test both allowed and denied requests.
6. **Approve and monitor operations:** assign an owner, review cadence, control metrics, and shutdown plan.

The process should not grant automatic approval simply because the new use creates commercial value. Conversely, do not assume every secondary use requires new consent; properly evaluate legal requirements, processing bases, and contextual compatibility.

### 7.2. Consent, Opt-Out, and Withdrawal

Where consent serves as the processing basis, manage evidence and scope: which purpose, timestamp, notice version, and status. Agreeing to receive promotional emails must not implicitly authorize sharing data with every analytics partner.

Designs must provide clear choice-change paths, propagate state to all relevant services, and block subsequent jobs when conditions become invalid. Prior processed data, retention obligations, and deletion/restriction rights must follow applicable rules rather than relying on an uncontrolled "delete everything" button.

## 8. Defense in Depth Across Multi-System Flows

A gateway policy engine can be bypassed by batch jobs querying the database directly. Place controls along every real execution path:

| Layer | Control | Failure Mode Prevented |
| --- | --- | --- |
| Form/API | Purpose disclosure, schema validation, minimal fields | Over-collecting data "just in case" |
| Identity/authorization | Workload identity, RBAC/ABAC, tenant scoping | Unrelated services accessing data |
| Domain service | Purpose-aware decisions, field projection | Authorized access used off-purpose |
| Database/query layer | Scoped views, row/column security where apt, query audit | Bypassing services via direct SQL/batch |
| Event broker | Topic ACLs, schema contracts, source/purpose metadata | New consumers ingesting events for unapproved purposes |
| Data platform | Data catalog, lineage, dataset policies, export limits | Unauthorized reuse in dashboards or ML |
| Third-party integration | Appropriate DPA/contracts, field allowlists, access scopes | Vendors receiving data beyond transaction scope |
| Observability | No PII logging by default, secret scrubbing, retention, RBAC | Personal data exposed or reused via debug pipelines |
| Deletion/lifecycle | TTLs, delete/restrict propagation, backup restore guards | Expired-purpose data lingering in caches or exports |

**Fail-secure defaults:** if a service cannot determine an approved purpose, processing condition state, or recipient authorization, it must **deny the requested processing** or fall back to a safely permitted subset. Prevent policy-service errors from failing open across APIs.

At the same time, critical pre-defined operations may need controlled fallbacks. For example, payment verification cannot hang indefinitely if the purpose registry is transiently unreachable; signed, short-lived, tightly scoped policy snapshots can be used with strict auditing and revocation controls. Never let a policy server outage grant blanket permission to "use data for any purpose."

## 9. Threat Modeling for Purpose Limitation

| Risk Scenario | Actor and Vulnerability | Impact | Control / Test |
| --- | --- | --- | --- |
| Self-asserted purpose | Client sends `purpose=SUPPORT` to read sensitive fields | Bypasses scope and choice controls | Derive purpose server-side from workload–operation mapping; test forged requests |
| Read privilege abuse | Analyst with SQL access exports identifiers for marketing | Off-purpose data usage | Column/row policies, purpose-bound access, export tracking |
| New consumer on event bus | ML service subscribes to order topic and ingests full payloads | Silent scope expansion | Topic ACLs, schema registry, purpose-gated onboarding |
| Data lake lacking lineage | Replicated data loses provenance and processing conditions | Cannot verify downstream usage rights | Propagate metadata/lineage; reject ingestion missing policy |
| Tenant mix-up | Analytics job joins records across two tenants improperly | Cross-organization leak | Server-side tenant checks at every layer; test joins and exports |
| Vendor retention and reuse | Delivery partner uses phone numbers for promotions | Privacy harm and contract breach | Contracts, data minimization, retention limits, monitoring, enforcement |
| Unpropagated withdrawal | UI disables ads yet batch job continues running | Continued processing under invalid conditions | Idempotent state events, verifiable status, background job tests |
| PII in logs | Debug mode sends bodies/profiles to trace vendor | Uncontrolled data shift to observability | Source redaction, telemetry policies, exporter reviews |

**Attack surface assessment** must cover admin tools, notebooks, support consoles, backups, CSV exports, and scheduled jobs. External Internet users are not the only actors who can trigger off-purpose processing.

## 10. Testing Policies Like Access Control

Tests must prove both **legitimate allow behavior** and **fail-secure deny behavior**. Examples:

| Test | Input / Action | Expected Outcome |
| --- | --- | --- |
| Legitimate delivery | Fulfillment service reads address for assigned order | Returns only delivery fields and logs audit with correct purpose |
| Marketing reads address | Marketing service requests shipping address for unapproved promo purpose | Denied; no data returned in response or logs |
| Metadata spoofing | Client sends `collected_for=["MARKETING"]` | Policy-control input ignored or rejected; server reads authoritative registry |
| Partner transfer | Adapter sends order to approved carrier | Only required name/address/reference sent; no order history |
| Unlisted partner | Export attempted to unapproved endpoint/vendor | Export blocked and minimal policy event recorded |
| Expired retention | Batch reads record past policy retention window | Denied or handled per valid retention rule; never "resurrected" |
| Changed conditions | Consent withdrawn where applicable before pending job runs | Job checks latest state and does not process under withdrawn consent |
| Purpose registry outage | Policy service times out or disconnects | New actions blocked or constrained to approved fallback |
| Cross-tenant | Tenant A actor queries tenant B data | Denied regardless of matching purpose ID |
| Direct access bypass | Analyst queries view or data lake directly | Cannot fetch out-of-scope fields; access fully audited |

Automated tests should assert **both responses and side effects**: no export emitted, no partner event sent, no cached copy created, and no sensitive fields logged. An HTTP 403 at the gateway is insufficient if an upstream job already wrote data elsewhere.

### 10.1. Useful Yet Privacy-Preserving Audits

Audit logs may capture: `actor_id`, `workload_id`, `operation`, `purpose_id`, minimized `resource_ref`, timestamp, policy version, and allow/deny decision. Protect audit integrity, read permissions, and retention under policy. Never dump full accessed personal data or secrets into audit logs "for easier investigation."

Suggested metrics: rate of purpose-denied operations, count of pipelines missing owners/lineage, ratio of exports to approved recipients, propagation lag of processing state updates, count of policies overdue for review, and detected out-of-scope usage incidents. A zero deny rate does not prove safety; it may mean policies are overly permissive.

## 11. Practice Case: Can Delivery Data Predict Ad Segments?

**Context:** An e-commerce platform stores `shipping_address` and `order_status` to fulfill and deliver orders. The growth team wants to feed a marketing segmentation model using addresses and order values over the past 12 months. The pipeline plans to copy all records into a new warehouse because "we already collected them legitimately."

**Questions:**

1. How do the original purpose and proposed purpose differ?
2. Can marketing read the data simply because data engineers have SQL access?
3. What must happen before opening the pipeline?
4. What alternatives are less intrusive than full street addresses?
5. How do you verify deployment if the proposal is approved under appropriate conditions?

**Reference Analysis:**

1. Address data originally served **order delivery**; inferring customer ad segments is **secondary processing**. Assess compatibility with the original purpose, processing basis, reasonable subject expectations, and applicable conditions.
2. No. **Technical read permissions do not equate to authorization for a new purpose**. Check policies across purpose, role, tenant, data class, processing conditions, and recipients.
3. Submit a proposal naming an owner, specific purpose, privacy assessment, required notices/choices, dataset policies, retention limits, and export controls. Operate only after conditions are met and approved.
4. Consider broad regional statistics, non-identifiable aggregates, coarsened features, or address-free models. Assess re-identification risk; pseudonymization alone does not resolve purpose constraints.
5. Verify deny behavior prior to approval; test tenant isolation, field allowlists, policy versions, user choice updates, lineage, and event/export monitoring once active.

If no valid basis or condition exists for the new purpose, the correct engineering decision is **not to implement the proposed processing**. Potential business value does not replace the review process.

## 12. Pre-Deployment Review Checklist

When reviewing a personal data processing architecture, require evidence for:

- **Purpose:** Does every flow have a specific description and clear owner? Are primary and secondary processing separated?
- **Basis and notice:** Have applicable conditions been assessed and accurately reflected in communications to data subjects?
- **Right data:** Is every collected field strictly necessary for the purpose? Can precision be reduced or fields dropped?
- **Provenance and lineage:** Can records be traced back to origin, collection purpose, and policy version?
- **Enforcement:** Does the system verify identity, role, tenant, operation, and purpose across all read, processing, batch, and export paths?
- **Trust boundaries:** Do partners, analytics pipelines, ML systems, and telemetry enforce data contracts, field allowlists, and appropriate access controls?
- **Changes:** Are workflows in place to review new purposes, user choice changes, policy updates, and replicated copies?
- **Time and termination:** Are retention limits, restrictions, deletions, and backup handling defined and verified?
- **Fail securely:** Do missing purposes, missing condition proof, or policy server failures result in safe denial?
- **Verification:** Have database/event-bus bypasses, cross-tenant queries, unauthorized exports, and post-expiry jobs been tested?

Expected outputs from a review include a **data and purpose map**, trust boundary inventory, owned enforcement policies, allow/deny test coverage, and monitoring plans. Unverified assumptions must be recorded explicitly rather than assumed safe.

## 13. Key Takeaways

**Purpose limitation protects individuals from having their data used beyond defined purposes and permitted conditions**, even when actors hold technical system access. Privacy by design must therefore span data modeling, authorization, APIs, events, analytics, vendor contracts, and operational processes.

Guiding principles throughout:

- **Specific and verifiable purposes:** define processing in terms of concrete actions and scope, never vague slogans.
- **Purpose-scoped least privilege:** permission to read a table never implies permission to use all rows for every product.
- **Secure defaults:** without valid basis, policy, or lineage, never expand processing scope automatically.
- **Defense in depth:** enforce controls at collection, service logic, queries, queues, exports, and lifecycle boundaries.
- **Review before repurposing:** new proposals must pass review, meet applicable conditions, and be verified by tests before data crosses new boundaries.

When a processing request can answer **"who, using which data, for what purpose, under which conditions, flowing where, and stopping when,"** the design team has the foundation to build genuinely testable privacy protection.
