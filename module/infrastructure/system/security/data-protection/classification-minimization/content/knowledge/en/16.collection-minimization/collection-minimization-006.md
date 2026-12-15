# Purpose-to-Field Mapping: Mapping Processing Purposes to Each Data Field to Collect

## 1. What Is Purpose-to-Field Mapping?

Within the **Collection Data Minimization** chapter, **purpose-to-field mapping** is the method of establishing a verifiable relationship between **a defined processing purpose** and **the data fields truly necessary** to achieve that purpose. Each field is not merely listed by name, but must also answer: **why is it needed, is it mandatory, under what condition, from where is it collected, is there a lower-data alternative, who may use it, and when is it no longer needed?**

For instance, an online store needs a delivery address to fulfill **physical goods delivery**. That does not mean the full address is also needed for reporting total orders by province. The same field may be used within a specific purpose yet **must not automatically enter every analytics, marketing, support, or logging flow**.

Purpose-to-field mapping produces **design evidence** for a collection decision. It bridges business questions and enforceable controls across forms, APIs, databases, messages, pipelines, dashboards, exports, test environments, and retention schedules.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this lesson places mapping across the full lifecycle: **data inventory and classification, purpose definition, collection/sharing limitation, masking, retention, deletion, and protecting logs, copies, and test data**.

> **Core Principle:** "This field is useful" is insufficient to prove "this field needs to be collected". You must state the specific purpose, minimum granularity, and why a lower-data alternative does not meet the requirement.

### Learning Outcomes

Learners can:

1. Distinguish purpose, use case, processing activity, data category, data field, and processing basis/conditions.
2. Build a purpose-to-field matrix with **required, conditional, optional, derived, or not-collected** decisions.
3. Evaluate field necessity, identify alternatives, and avoid collecting "for later use".
4. Translate the matrix into form/API validation, event/export projections, log restrictions, and schema checks.
5. Track purpose, provenance, classification labels, recipients, and retention via a data map.
6. Test for over-collection and establish review workflows when purposes or schemas change.

## 2. Concepts Often Confused

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business objective** | Desired business outcome, often still broad. | Improve delivery quality. |
| **Processing purpose** | Specific, predefined reason for processing data. | Identify destination and contact person to deliver a physical order. |
| **Use case** | Scenario performed by users/systems to achieve the purpose. | Courier views delivery point details for an assigned order. |
| **Processing activity** | Operation on data: collecting, storing, reading, matching, sharing, deleting. | API receives address and forwards needed fields to the delivery partner. |
| **Data category** | Content grouping meaningful for protection/governance. | Contact data, address, order details, payment details. |
| **Data field** | Concrete attribute in a schema or form. | delivery_phone, delivery_province, order_ref. |
| **Legal basis / processing condition** | Basis or condition permitting processing in the applicable legal context. | Must be determined with legal/privacy owners; never assume all purposes rely on consent. |
| **Classification label** | Information protection level per internal policy. | Internal, Confidential, Restricted in illustrative scales. |
| **Retention** | Duration and rules for handling data once needs/obligations end. | Delete temporary exports on an approved schedule. |

**A purpose is not a department name.** "Marketing", "Analytics", or "Operations" is too broad to justify needing a sensitive field. "Send promotional offers to users who opted in via email", "compute on-time delivery rate by province and month", or "process delivery address change requests for open orders" are far easier to verify.

One field may also serve **multiple distinct purposes**, yet each relationship must have its own basis and boundaries. Having collected an address for delivery does not by itself authorize using that address for a new marketing campaign.

## 3. Map Not Just Fields, but Granularity and Conditions

Evaluating "do we need an address field?" is insufficient. Evaluate **to what granularity the address is needed**:

- Home delivery: may need a destination detailed enough to complete handoff.
- On-time delivery reporting by province: usually needs only province code or normalized region.
- Route coordination: location data may need different precision depending on operating model and scope.
- Anonymous satisfaction survey: may need neither address nor contact details.

Minimization dimensions to express in mapping:

| Dimension | Design Question | Sample Decision |
| --- | --- | --- |
| **Field type** | Does the field directly serve the purpose? | Do not require date of birth for ordinary order delivery without an appropriate reason. |
| **Granularity** | Is exact data needed or only category/aggregate? | Province instead of full street address for summary reports. |
| **Mandatory nature** | Always needed or only under a concrete condition? | Physical address is mandatory only when home delivery is selected. |
| **Collection source** | Collected from user, existing system, or computed from existing data? | Derive reporting month from delivery timestamp rather than asking the user to type the month. |
| **Record scope** | Needed for everyone or only in-scope orders/accounts? | Fetch only orders assigned to the specific delivery partner. |
| **Recipients** | Which parties truly need this field? | Analytics receives aggregate numbers, not couriers' or recipients' contact details. |
| **Timing and retention** | When is it needed and how long kept? | Do not ask for address before a delivery request exists; purge temporary copies on schedule. |

**Field minimization is not complete data minimization.** An API with only five fields that returns all customers to someone without a need still over-processes data. Evaluate columns, rows, timing, recipients, and copies together.

## 4. Start from a Purpose Registry, Not from a Form

Before opening a UI designer and adding inputs, product teams should maintain a **purpose registry** (catalog of reviewed purposes) so developers never have to guess why the system needs data.

### What Should a Purpose Record Contain?

| Attribute | Illustrative Example | Why It Is Needed |
| --- | --- | --- |
| **purpose_id** | order.physical_delivery | Consistently links forms, APIs, data maps, and evidence. |
| **purpose_description** | Hand over physical order to the designated recipient. | Avoids vague wording like "optimize operations". |
| **business_owner** | order_operations | Who is accountable for the business need. |
| **data_subject_scope** | Buyer/recipient tied to the order. | Knows who may be affected. |
| **processing_activities** | Collect, verify, transfer to carrier, update status. | Knows where data appears. |
| **field_requirements_ref** | mapping-delivery-v2 | Points to the approved field matrix. |
| **recipient_categories** | Order service; assigned delivery partner. | Controls recipients and onward sharing. |
| **processing_conditions_ref** | reviewed-processing-conditions | References appropriate assessment rather than inferring from labels. |
| **classification_policy_ref** | approved-data-classification-policy | Ties protection levels to content. |
| **retention_policy_ref** | approved-order-lifecycle-schedule | Manages retention and end-of-life handling. |
| **review_triggers** | Add partner, add field, change purpose, change flow. | Recognizes when re-evaluation is required. |

A purpose record does not self-certify legal validity. Organizations must **separate business purpose from verified processing bases/conditions**; exact conditions depend on data type, regulations, and context. Never assume a consent checkbox solves every requirement.

### Examples of Purpose Specificity

| Description | Specific Enough to Build Mapping? | Why |
| --- | --- | --- |
| "Improve user experience" | Usually no. | Does not identify activities, data, or recipients. |
| "Business analytics" | No. | Can cover many distinct analyses requiring different data. |
| "Calculate on-time delivery rate by province/month" | Ready to start mapping. | Metric, grouping unit, and needed fields are relatively clear. |
| "Send order confirmation to user-selected channel" | Ready to start mapping. | Identifies activity and contact channel to evaluate. |
| "Provide delivery destination to assigned carrier" | Ready to start mapping. | Identifies purpose, recipient, and per-order scope. |

## 5. How to Prove a Field Is Necessary

Do not mark "required" based merely on a designer's opinion. Use a traceable chain of questions.

### Step A — Write a Testable Business Outcome

Example: "Deliver one physical order accurately to the destination chosen by the buyer." This is a concrete conditional and scoped outcome, unlike a slogan such as "improve service".

### Step B — Identify Mandatory Actions to Reach the Outcome

Place order, identify items, check delivery method, prepare shipment, hand over to carrier, and confirm status. Not every step needs the same data.

### Step C — Test Each Field with the Elimination Question

**If this field is removed, can the purpose still be fulfilled without breaking requirements?** If yes, the field may be optional or unnecessary to collect. If unclear, state assumptions and test alternatives.

### Step D — Look for Lower-Data Alternatives

Replace full address with province code when only statistics are needed; use customer reference IDs to link internal orders rather than duplicating names/phones across every event; use order status instead of free-text notes when only outcomes matter.

### Step E — Define Conditional Requirements

A physical address may be needed for home delivery yet unneeded for digital goods. A phone number may support contact in a specific workflow yet should not default to mandatory for all orders when an alternate contact channel works. Document exact conditions and supported exceptions.

### Step F — Link Purpose, Permissions, Retention, and Approval

Needing a field for one step does not grant other teams read access or indefinite retention. Define recipients, permitted secondary purposes, duration, and related obligations. Owners and appropriate reviewers examine before implementation.

### Justification Template for a Field

~~~text
Field: delivery_address
Purpose: deliver physical goods to recipient-chosen destination
Condition: delivery_method = HOME_DELIVERY
Role: supply destination info to assigned delivery service
Lower-data alternatives considered: province or postal code only
Conclusion: insufficient precision for street-level delivery in this flow
Access: order-processing service/team and carrier assigned to exact order
Duration: per approved delivery data handling schedule
Re-evaluate when: delivery model or partner scope changes
~~~

This is an illustrative **use-case writeup**, not a claim that every delivery service or country must collect addresses in a single fixed format.

## 6. Purpose-to-Field Matrix for an E-Commerce Example

Suppose the platform has four separate flows:

- **P1 – Fulfill physical order:** receive and process home delivery orders.
- **P2 – Send transaction confirmation:** notify order status via chosen channel.
- **P3 – Optional promotions:** send marketing info via a specific channel when applicable processing conditions are met.
- **P4 – On-time delivery reporting:** compute rates by province and month without per-customer statistics.

**Illustrative symbols:** R = Required for specified purpose/condition; C = Conditional; O = Truly Optional; D = Derived/not re-asked; N = Not collected for that purpose.

| Field | P1: Physical Delivery | P2: Transaction Confirmation | P3: Optional Promotions | P4: On-Time Reporting |
| --- | --- | --- | --- | --- |
| **order_ref** | R – identifies order. | R – links event to order. | N – unneeded in hypothetical routine promo flow. | D – usable internally to deduplicate; not exported into report. |
| **delivery_address** | C – needed when delivering to address. | N – unneeded in routine status alerts. | N – never auto-used for marketing. | N – only province level needed if present in shipping data. |
| **delivery_province** | C – component of delivery info if flow requires. | N. | N. | R/D – read from shipping data; do not re-ask user for reporting. |
| **recipient_name** | C – only when needed for handoff per workflow. | N or minimal display name if proven need exists. | N. | N. |
| **delivery_phone** | C – per approved contact/delivery method and alternatives. | N if confirming via email. | N if marketing via email. | N. |
| **contact_email** | N if delivery does not need email in hypothetical flow. | C – if user chose email channel. | C – only when email channel chosen and processing conditions met. | N. |
| **marketing_preference** | N for delivery purpose. | N for transactional alerts independent of marketing preferences. | C – must check choice/permission state before sending where applicable. | N. |
| **order_timestamp** | R/D – system-recorded at order creation. | C – if alert requires timing details. | N. | D – extract relevant reporting period reference. |
| **on_time_flag** | D – computed from delivery events per business definition. | N. | N. | R/D – input to metric; not collected directly from buyer. |
| **free_text_note** | O/C – only if real need exists and content bounded. | N. | N. | N. |

**Note:** R/C/O/N above illustrate only **one hypothetical business design**, not a mandatory list for every store. In a concrete system, order confirmation might use app accounts instead of email; pickup might occur at lockers without home addresses; specific obligations might require other data. Document reasons, evaluate policies, and verify with owners.

### Reading the Matrix in Two Dimensions

**By row:** contact_email may serve order confirmations and optional promotions, yet the two purposes have different conditions, recipients, message contents, and permissions. Never merge two purposes merely because "we already have the email".

**By column:** P4 only needs data to compute metrics, so pushing contact_email, names, and full addresses into the reporting warehouse creates excess fields. When reporting from source data, strip fields before transmission and check small groups to prevent inferring individuals.

## 7. Required, Conditional, Optional, Derived, and Not-Collected

A common flaw is systems supporting only **required=true/false**, while reality demands more decisions.

| Decision | When to Use | Implementation Consequence |
| --- | --- | --- |
| **Required** | Cannot fulfill specific purpose in any in-scope case without the field. | Validate at backend and explain to user. |
| **Conditional** | Needed only when a business condition occurs. | Show/validate conditionally; do not ask in other flows. |
| **Optional** | User can omit it while primary function still works; processing has its own purpose. | No coercive tricks; restrict permissions and usage. |
| **Derived** | Computable from existing data or system state; user need not input separately. | Avoid duplicate collection; govern intermediate data and transforms. |
| **Not collected** | Unneeded for this purpose, or lacks basis to collect. | Exclude from forms/APIs/events for that purpose; reject unpermitted fields. |
| **Pending review** | Insufficient evidence of necessity or processing conditions. | Do not treat as required; route to accountable reviewer before expanding collection. |

**Optional does not mean "usable for every purpose".** If a free-text note is optional to describe drop-off spots, it does not automatically become usable for behavioral profiling. Enforcement conditions and retention must still be defined.

### Beware "Required for Convenience"

Sometimes forms require phone numbers for all orders because "we might need to call", or birth dates to "segment customers later". Without proven necessity for the described use case, explore alternate channels, ask only when situations arise, or omit the field.

Conversely, **never drop fields mandatory for safety/operations** if doing so prevents proper execution. Minimization is **right and sufficient**, not cutting data regardless of harm to users.

## 8. A Governable Mapping Data Model

Tabular matrices help discussions, yet implementation requires ID-tagged and versioned metadata linking to code, policies, and tests.

### 8.1. Proposed Structure

~~~yaml
# Governance example. Field names and values are hypothetical, not live auto-enforced policy.
mapping_id: delivery-checkout-purpose-fields
mapping_version: 2
business_owner: order_operations
purpose_id: order.physical_delivery
purpose_description: deliver_physical_order_to_selected_destination
processing_conditions_ref: reviewed_delivery_processing_conditions
asset_scope:
  - checkout_delivery_request
  - order_delivery_record
  - assigned_carrier_payload
context_conditions:
  - order_contains_physical_goods
  - delivery_method_is_home_delivery
fields:
  - field_id: order_ref
    decision: required
    source: generated_by_order_service
    rationale: associate_delivery_with_exact_order
    recipients:
      - order_service
      - assigned_carrier
  - field_id: delivery_address
    decision: conditional
    condition: delivery_method_is_home_delivery
    granularity: address_sufficient_for_selected_delivery_method
    source: provided_for_current_order_or_approved_existing_address
    rationale: identify_requested_delivery_location
    alternatives_considered:
      - pickup_point_identifier
      - province_only_insufficient_for_home_delivery
    recipients:
      - authorized_order_fulfillment
      - assigned_carrier
  - field_id: delivery_phone
    decision: conditional
    condition: carrier_contact_method_requires_phone
    source: user_provided_when_needed
    rationale: permitted_contact_for_delivery_coordination
    alternatives_considered:
      - in_app_contact_if_supported
    recipients:
      - assigned_carrier_when_approved
  - field_id: birth_date
    decision: not_collected
    rationale: not_needed_for_ordinary_delivery_use_case
  - field_id: free_text_note
    decision: optional
    condition: user_requests_special_delivery_instruction
    constraints:
      - limited_size
      - display_data_entry_guidance
      - no_use_for_analytics_without_separate_review
controls:
  enforce_field_allowlist_at_api: true
  check_conditional_requirements_server_side: true
  scope_carrier_rows_to_assigned_orders: true
  do_not_log_raw_delivery_fields: true
classification_policy_ref: approved_shipping_data_classification
retention_policy_ref: approved_order_delivery_schedule
review_triggers:
  - new_required_field
  - new_carrier
  - new_delivery_method
  - new_analytics_purpose
  - data_schema_change
evidence:
  - field_necessity_review
  - request_schema_tests
  - carrier_payload_projection_test
  - retention_and_log_tests
~~~

The above is **illustrative policy-as-data**. Values such as "carrier_contact_method_requires_phone" must be defined and verified in actual operations, not treated as a blanket rule that every carrier requires phone numbers.

### 8.2. Metadata of a Mapping Row

Each **purpose_id + field_id** pair should answer:

- Which asset/flow collects or creates the field? Is there a schema version?
- Required, conditional, optional, or not collected? Under which condition?
- What granularity and source are minimal?
- Which alternatives were considered, and why were they insufficient?
- Which data category and protection label apply to the asset/output?
- Who has permissions, who receives it, and for what purpose?
- How is retention of the field and copies resolved?
- Who approved, when, and when is re-review due?

**Never add a field just to fill out metadata**. Inventories and mappings themselves need minimization: typically use asset IDs, owner IDs, rationales, and decision references rather than copying real personal values into the matrix.

## 9. From Mapping to Collection UI

On the UI, "required" decisions must have **understandable reasons** and conditions matching user flows.

### 9.1. Delivery Form

- When selecting **home delivery**, display destination fields sufficient to fulfill the service.
- When selecting **pickup at collection point**, hide home address fields if the workflow does not require them.
- **Note** fields appear only when useful and never force meaningless strings to pass validation.
- If using stored user info, verify permissions, active validity, and usage purpose; never silently reuse for another purpose.
- Optional notification and marketing channels must be **clearly separated**, never bundled into mandatory order-placement conditions.

Conditional collection should not make users enter data only to tell them "we don't use this field". Better to **not ask from the outset** when the purpose does not need it.

### 9.2. Free Text Is a Hard-to-Control Source of Over-Collection

Free-text notes can accidentally receive other people's phone numbers, passwords, health details, or third-party data. If the use case only needs situation categorization, **structured status codes** reduce data and improve consistency.

If free text remains needed, enforce length limits, guidance not to enter out-of-scope info, access rights, and appropriate retention. Do not believe a "do not enter sensitive data" banner replaces all safeguards.

## 10. Purpose-Based API Validation and Field Allowlists

**Merely hiding inputs in the UI does not prevent over-collection.** Clients can submit hidden fields, legacy app versions, or crafted payloads. The backend must verify valid fields per use case and condition before storing, forwarding, or logging.

### 10.1. Minimal Request Example

~~~json
{
  "order_ref": "ORD-EXAMPLE-42",
  "delivery_method": "HOME_DELIVERY",
  "delivery_address": {
    "province_code": "PROV-A",
    "delivery_detail": "Dia diem giao gia lap"
  }
}
~~~

This uses mock data. There is no marketing email, birth date, or behavioral history because they do not serve the delivery purpose in the defined use case.

### 10.2. Request Needing Inspection Due to Excess Fields

~~~json
{
  "order_ref": "ORD-EXAMPLE-42",
  "delivery_method": "HOME_DELIVERY",
  "delivery_address": {
    "province_code": "PROV-A",
    "delivery_detail": "Dia diem giao gia lap"
  },
  "birth_date": "1990-01-01",
  "marketing_profile": "frequent_buyer"
}
~~~

If the endpoint serves only **registering delivery information**, the last two fields are outside that purpose's allowlist. A design can **reject the request with a clear error code** rather than silently storing. If stripping unknown fields for compatibility is chosen, guarantee **no storage/transmission/logging** of them and test actual behavior; never report a request as "controlled" if the full body already leaked into traces.

### 10.3. Pseudocode Evaluating Conditions Before Storage

~~~text
function acceptDeliveryRequest(request, actor, policyVersion):
    purpose = purposeRegistry.get("order.physical_delivery", policyVersion)
    if purpose is missing or not purpose.isApproved:
        return REJECT("purpose_not_approved")

    if not authorization.allows(actor, "update_delivery", request.orderRef):
        return REJECT("not_authorized")

    allowedFields = purpose.fieldMapping.allowedFor(
        request.deliveryMethod
    )

    if request.hasUnknownOrProhibitedFields(allowedFields):
        return REJECT("fields_not_permitted_for_purpose")

    requiredFields = purpose.fieldMapping.requiredFor(
        request.deliveryMethod
    )
    if not request.hasRequiredFields(requiredFields):
        return REJECT("missing_conditionally_required_field")

    if not processingConditions.permit(actor, request, purpose):
        return REJECT("processing_conditions_not_met")

    cleanPayload = projectToApprovedFields(request, allowedFields)
    saveOnlyApprovedPayload(cleanPayload)
    auditMetadataOnly(actor, purpose.id, request.orderRef, "ACCEPTED")
    return ACCEPTED
~~~

Pseudocode **is not complete implementation code**. Real systems must check order validity, versioning, race conditions, business rules, and existing data. `projectToApprovedFields` does not erase copies already recorded in logs or reverse proxies before reaching the service; data intake points must be designed consistently.

### 10.4. Contracts and Schemas

At the API layer, policies can be expressed via:

- Use-case-specific DTOs, avoiding reusing database entities holding all attributes.
- Conditional validation across distinct processing methods.
- Allowlisted/disallowed field lists and size/length bounds.
- Schema contract tests detecting field additions lacking mapping updates.
- Object-level authorization checks, not just broad role checks.

For versioned APIs, prevent **legacy clients from continuously sending removed fields**. Contract changes may require deprecation roadmaps, monitoring, and integrator notices rather than silently breaking systems wholesale.

## 11. One Field Serving Multiple Purposes: Do Not Merge Conditions

Sometimes the same email address serves **sending order confirmations** and **sending optional promotions**. Purpose-to-field mapping must keep the two relationships distinct, even if data technically resides in one table.

### Example of Two Separate Purposes

~~~text
Purpose A: send_order_confirmation
  field: contact_email
  condition: user_selected_email_channel
  recipient: approved_transactional_messaging_provider
  content: order_confirmation_only

Purpose B: send_optional_promotions
  field: marketing_email
  condition: applicable_marketing_processing_conditions_are_met
  recipient: approved_marketing_delivery_provider
  content: approved_promotional_messages
~~~

Purpose B **does not arise automatically** simply because Purpose A already holds an email address. The system must verify conditions appropriate to marketing and user choices/preferences where applicable. Never assume every data activity requires consent, nor assume consent replaces evaluating all other conditions.

### Withdrawing Choices and Data Usage Rights

If a person withdraws a marketing opt-in where consent is the applicable condition, the system must **stop using the data for that purpose** per applicable rules and design. This **does not automatically mean** deleting all contact data legitimately needed for an active transaction. Conversely, never use transactional retention needs as an excuse to continue sending marketing unlawfully.

Therefore, mapping should tie fields to **purpose and active validity state**, not a single global boolean like `is_customer_data`.

## 12. Data Map: From Collection Point to Recipients

Purpose-to-field mapping must translate into **actual field paths** so reducing form inputs does not leave other components receiving excess data.

~~~mermaid
flowchart TD
    A["Defined purpose + owner"] --> B["Approved purpose-to-field mapping"]
    B --> C["Form / API collects exact fields"]
    C --> D["Backend validates purpose and permissions"]
    D --> E[("Business data store")]
    E --> F["Project exact fields and rows"]
    F --> G["Partner fulfilling assigned order"]
    E --> H["Compute aggregate metrics"]
    H --> I[("Minimal reporting store")]
    D -. "Diagnostic metadata only" .-> L[("Log / audit")]
    E -. "Controlled storage" .-> K[("Backup")]
    E --> R["Purpose-scoped retention / deletion"]
    B --> Q["Review on schema/purpose/recipient change"]
    Q --> A
~~~

### Checkpoints Across the Data Map

1. **Form/SDK:** which fields are collected directly, and which are generated by device or OS? Does an SDK collect beyond declared purposes?
2. **Edge/proxy:** are full requests/query strings/headers written to access logs before reaching backend?
3. **API:** do endpoints accept out-of-allowlist fields or forward raw entities to other services?
4. **Database:** were extra columns added "just in case", or was data from other use cases mixed into the same record?
5. **Queue/events:** does publishing emit whole customer objects when consumers only need order_ref and status?
6. **Analytics:** are identified source tables copied when only aggregate counts are needed?
7. **Search/cache:** are sensitive notes indexed even when search does not need them?
8. **Third parties:** did SDKs/partners add default-collected fields not yet reviewed by owners?
9. **Log/tracing:** are raw payloads, error bodies, or token/address values copied?
10. **Backup/test/export:** do derived datasets have their own retention schedules, permissions, and deletion policies?

**Never assume fixing the UI completes minimization.** Alternate entry paths such as CSV imports, batch jobs, partner APIs, webhooks, or admin actions can still inject excess fields.

## 13. Examples of Projecting Data to Partners and Analytics

### 13.1. Sending Data for Assigned Orders Only

When a shipping partner needs data to fulfill assigned orders, the system should construct a **dedicated export DTO** instead of sending the full customer profile. Example:

~~~json
{
  "shipment_ref": "SHIP-EXAMPLE-087",
  "delivery_location": {
    "province_code": "PROV-A",
    "destination_detail": "Dia chi gia lap"
  },
  "delivery_window": "2026-12-02",
  "recipient_contact": {
    "contact_method": "IN_APP"
  }
}
~~~

In this hypothetical use case, in-app contact is feasible; other contexts may require other justified fields. **There is no single immutable minimal shipping payload**. What matters is that fields are mapped, the partner is authorized for exact orders, and purchase history or private support details are never mixed in.

### 13.2. Reporting by Province and Month

Suppose each row of **delivery_summary_source** already represents **one delivery trip to count**, containing province code, delivery month, and on-time outcome. You can compute:

~~~sql
-- Illustrative SQL; table and column names are hypothetical.
-- Verify each row matches the exact business counting unit.
SELECT
    province_code,
    delivery_month,
    COUNT(*) AS total_deliveries,
    SUM(CASE WHEN delivered_on_time = 1 THEN 1 ELSE 0 END)
        AS on_time_deliveries
FROM delivery_summary_source
WHERE delivery_month >= :from_month
  AND delivery_month < :to_month_exclusive
GROUP BY province_code, delivery_month;
~~~

There is no need to JOIN tables holding names, phone numbers, or detailed addresses if delivery data already carries `province_code` and needed status. If one order generates multiple delivery events, **deduplicate/pick the right counting unit** before aggregating to avoid miscounting.

**Aggregated reports are not automatically anonymous.** Groups with only a few cases, repeated filtering, or combining external data can expose information about individuals. Output labels and permissions must be assessed separately before publication.

## 14. Relationship to Data Classification and Aggregate Impact

Purpose-to-field mapping answers **"what data is needed for this purpose?"**, while classification answers **"how must the data be protected?"**. The two complement each other:

| Scenario | Minimization | Classification / Control |
| --- | --- | --- |
| Phone number collected for delivery contact when truly needed. | Limit conditions, orders, partners, and duration. | Protect from unauthorized access/sharing. |
| Technical token accidentally pasted into notes. | Do not collect in note fields; handle secrets in dedicated stores when needed. | Assess impact, restrict access, revoke/rotate when needed. |
| Report needs only counts by province/month. | Strip identifiers and unneeded details before transfer. | Evaluate small-group risk and publication conditions. |
| Dataset combines multiple sources. | JOIN only needed fields; limit record scope. | Assess re-identification risk and cumulative impact. |
| Logs supporting API debugging. | Record only error codes, correlation IDs, and needed metadata. | Role-scope log reads, retention, and protect linkable values. |

**High labels do not legitimize over-collection.** A Restricted store still must not hold data lacking a valid purpose. Conversely, a dataset with few fields can still be sensitive if each field identifies individuals or gates critical access.

### Classification at the Derived Level

If an output has fewer fields, its label may differ from source data after review. Yet never downgrade labels mechanically because "there is no name". Reference IDs can be joined back; timestamps, locations, and small groups can raise inference risk. Decisions must inspect **granularity, record set, recipients, and auxiliary sources**.

## 15. Purpose-Based Retention and Deletion

A field may be needed during phase A yet lose necessity in phase B. Purpose-to-field mapping should therefore connect to **usage schedules and data handling schedules**, rather than describing only intake.

### 15.1. Do Not Set One Universal Duration for All Fields

| Data / Use Case | Timing Questions | Handling Point |
| --- | --- | --- |
| Delivery address. | How long needed for delivery completion, support, and related obligations? | Restrict access after order closes; handle per approved schedule. |
| Partner exports. | Until when may the recipient keep it, and can they reuse it? | Specify purpose, time limit, and copy-handling duties. |
| Email used for optional promos. | When do conditions for this purpose expire? | Halt processing for that purpose per active status and applicable rules. |
| Aggregated reports. | How long can summary figures stay, and can individuals be inferred? | Retention by business value and output risk. |
| Request logs/audits. | What must be kept for operations and accountability? | Minimal metadata, different schedule and access from order data. |

There is no universal day-count retention period. Retention obligations, processing bases, and individual rights depend on concrete context and require assessment by competent roles. **Never use Confidential or Restricted labels as an excuse for indefinite retention.**

### 15.2. When One Purpose Ends While Another Remains

Suppose an email address serves transactional alerts and optional marketing. When marketing permission ends, stop processing for marketing under applicable conditions. If another valid basis and need remain to retain transactional data, one cannot assume every email copy must vanish immediately; identify **which purpose remains active, which data serves that purpose, and which schedule applies**.

Conversely, never use "needed to keep for orders" as justification to keep building marketing profiles from that field.

### 15.3. Copies, Backups, and Restores

When deleting primary data, caches, search indexes, exports, queues, logs, and backups may remain. Maintain separate handling policies for copies and procedures upon restore. Never claim "completely deleted" after deleting one row in the primary database without verifying other storage paths.

## 16. Reviewing When Adding Fields, Changing Purposes, or Integrating Services

Much over-collection appears **after version one**: teams add columns for debugging, analytics, fraud prevention, or partner integrations without updating purpose-to-field mappings.

### Mandatory Review Triggers

- Adding fields to forms, API requests, databases, DTOs, or events.
- Changing an optional field to required.
- Collecting data at higher precision, e.g., province → exact coordinates/location.
- Expanding from one assigned order to the entire customer set.
- Adding secondary purposes or reusing data for analytics/marketing.
- Adding new recipients, SDKs, vendors, processing regions, or test environments.
- Starting to log request bodies, query strings, or free text.
- Changing retention or deletion/backup mechanisms.
- Changing labels or exporting derived data with higher linkage risk.

### Concise Change Request Workflow

1. Proposer describes the **specific purpose** and intended action.
2. Owner identifies **needed fields, mandatory conditions, lower-data alternatives**, and existing sources.
3. Security/privacy/legal review where needed for data categories, usage, or applicable obligations.
4. Update mapping version, schema/API contracts, data map, and controls.
5. Write tests before enabling new collection paths; specifically check out-of-allowlist fields and logs.
6. Update notice/transparency docs and choice conditions when appropriate.
7. Monitor collected data, audit changes, check copies, and schedule reviews.

### Example of a Problematic Change

The product team proposes "adding birth date because we might use it to segment customers later" on the delivery screen and marks it required. For routine physical delivery, **"might use later" does not prove necessity**. The proposal must be split into a separate processing purpose, evaluated for validity, minimal data, and participation conditions before adding the field.

## 17. Roles and Responsibilities in Purpose-to-Field Mapping

| Role | Decision / Function | What Not to Do Unilaterally |
| --- | --- | --- |
| **Business/data owner** | Define purpose, field necessity, recipient scope, and lifecycle requirements. | Do not self-waive protection/legal conditions because "business needs it". |
| **Product/UX** | Design just-in-time flows; clearly explain required/optional and conditional fields. | Do not inflate mandatory data to boost secondary-goal completion rates. |
| **Engineering/API owner** | Design allowlists, use-case DTOs, validation, projections, and technical tests. | Do not silently log excess fields or expose full-table entities as APIs. |
| **Data architect/steward** | Inventory, data lineage, field ID standards, mapping versions, and data quality. | Do not infer processing purpose solely from column names. |
| **Security/privacy/legal** | Assess labels, risks, processing conditions, and authoritative obligations. | Do not assume every purpose needs consent or every field is banned. |
| **Platform/operations** | Manage intake paths, logs, queues, backups, retention, and policy enforcement. | Do not copy production data to test merely for operational convenience. |
| **Internal audit/governance** | Verify evidence and adherence to internal processes. | Do not require access to all raw personal values merely to verify mapping. |

Detailed RACI varies by organizational structure. What matters is having **an accountable approver for necessity on each change**, alongside operational teams accountable for enforcing that decision across collection and sharing points.

## 18. Testing: Mapping Must Be Enforced by Real Behavior

Do not merely verify that a matrix exists in documentation. Test whether the software **rejects excess data and avoids creating off-purpose copies**.

| Test Case | Mock Data / Condition | Expected Result |
| --- | --- | --- |
| **Purpose-aligned required** | Home delivery missing required delivery location. | Backend reports valid missing field; guides how to supply it. |
| **Conditional** | User chooses pickup at collection point without home address. | Flow succeeds when home address is unneeded per approved use case. |
| **Truly optional** | User skips free-text note or optional promotions. | Main function still completes when flow conditions permit. |
| **Unknown field** | Client sends `birth_date` to delivery-only API. | Rejected or guaranteed unstored/unforwarded/unlogged per design. |
| **Off-purpose reuse** | Transactional email fed into promo job lacking required conditions. | Job does not use that address for promotional outreach. |
| **Field projection** | Delivery partner assigned a subset of orders. | Payload holds exact permitted fields and orders; no purchase history. |
| **Row scope** | Partner service queries out-of-scope orders. | Per-order authorization denies, not relying only on dataset labels. |
| **Analytics** | Query on-time delivery report by province/month. | Never passes names/addresses/phones to unneeded output stores. |
| **Free-text** | Test note contains marker string resembling a secret. | Not logged to logs/telemetry outside approved rules. |
| **Validation bypass** | Call API directly instead of using form. | Identical allowlist/conditional rules enforced at backend. |
| **Events/queues** | Create order using mock dataset. | Event contains only consumer-needed fields; never emits whole customer entity. |
| **Schema change** | Add new field to request DTO. | Contract test or review gate detects missing mapping/approval. |
| **Deletion** | Mock data expires with no retention exception. | Job processes on schedule with audit trail and error handling. |
| **Backup restore** | Restore mock snapshot holding expired data. | Post-restore reconciliation/handling runs per policy. |
| **Log access** | Non-ops staff tries reading metadata logs. | Access restricted by role; logs never become a leak path. |

### Illustrative Gherkin

~~~gherkin
Feature: Purpose-to-field collection minimization

  Scenario: Home delivery collects only approved fields
    Given purpose order.physical_delivery is approved
    And the buyer chooses home delivery
    When the client submits an approved delivery location
    And the client also submits an unrelated birth_date field
    Then the API must not persist birth_date
    And the response explains the invalid field contract
    And diagnostic logs do not contain the submitted birth_date value

  Scenario: Pickup flow does not require home address
    Given purpose order.physical_delivery is approved
    And the buyer chooses pickup at a selected location
    When the client submits pickup location reference without home address
    Then the API validates the request by the pickup field mapping
    And it does not create an unnecessary home address record

  Scenario: Carrier receives only assigned orders
    Given the carrier is approved for a subset of shipping orders
    When the carrier integration requests delivery payloads
    Then the service returns only assigned orders and approved fields
    And no unneeded marketing or purchase history fields are included
~~~

These are **unexecuted acceptance criteria**, not a claim that a real system already passes. Tests must inspect stored data, messages, and logs, not merely one endpoint's response.

## 19. Checking Mapping Quality and Operational Metrics

A matrix filled with many "R" marks is not automatically good. Quality is shown by **concrete necessity, appropriate permissions, actual data presence, and excess-data reduction**.

| Metric | Purpose |
| --- | --- |
| **Field coverage** | Percentage of collected fields with valid purpose-field mapping and owner. |
| **Required-field justification** | Percentage of mandatory fields with documented rationale and reviewed alternatives. |
| **Purpose ambiguity** | Count of purposes still too broad to decide needed fields. |
| **Unmapped field rate** | New fields appearing in APIs/events/schemas before review. |
| **Excess field leakage** | Unneeded fields appearing in events, exports, logs, or analytics warehouses. |
| **Optional-field pressure** | Fields labeled optional where UI/flows coerce users to enter them. |
| **Data duplication** | Count of locations copying data despite having no matching use case. |
| **Retention coverage** | Percentage of fields/assets/copies with handling schedules per approved purpose. |
| **Review lag** | Time from schema change until mappings and controls are updated. |
| **Purpose-specific access** | Whether recipients see only data for their exact purpose/work unit. |

Do not optimize solely for **lowest column count**. A single field like a privileged secret or detailed note can carry high impact; many technical non-sensitive fields may still be needed for integrity. The goal is **the right data for the right purpose**, not minimal field count at all costs.

## 20. Common Mistakes When Designing Purpose-to-Field Mapping

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Purpose: operations/analytics." | Cannot evaluate which fields are truly needed. | Write purposes with concrete outcomes, subjects, actions, and scope. |
| Collecting everything because "might need later." | Expands exposure surface, cost, and off-purpose misuse risk. | Do not collect without a vetted use case. |
| Static required/optional across all flows. | Forces users to enter unneeded fields. | Define conditions by method/context. |
| One shared DTO for all purposes. | APIs/consumers receive more fields than needed. | Use-case-specific DTOs, projections, and contracts. |
| Reducing only form inputs. | APIs, SDKs, queues, logs, backups still carry excess data. | Audit the entire data map and alternate entry points. |
| Reusing transactional email for marketing without checking purpose. | Secondary purpose may lack authorization. | Separate purposes, validity conditions, recipients, and usage rights. |
| Field is labeled Confidential so collect freely. | Classification does not solve over-collection. | Evaluate necessity independently of protection level. |
| Not separating derived data from asked data. | Duplicate collection, stale divergence, extra input effort. | Compute from existing sources when appropriate; govern lineage. |
| Treating UI masking as non-collection. | Backend/logs/exports still hold full fields. | Remove data where unneeded; inspect actual payloads. |
| Checking only columns, ignoring rows/granularity. | Valid partner receives all customers. | Row scope, granularity, and object-level authorization. |
| Keeping all fields indefinitely by label. | Expired-purpose data accumulates. | Retention/deletion by purpose, obligations, and copies. |
| Skipping review when integrating new SDKs. | SDK collects metadata absent from old matrix. | Inventory each collection point, map, and review changes. |
| Using "we already have consent" to collect more. | Consent may not cover new purpose, data, or recipients. | Assess processing conditions separately per context and rule. |
| Not testing data in logs and staging. | Non-production copies become leak sources. | Synthetic fixtures, log filtering, access limits, copy retention. |

## 21. Practical Exercise: In-Store Support Appointment Portal

**Scenario.** An enterprise runs an in-person support appointment portal. The product team proposes a mandatory form collecting **full name, email, phone number, date of birth, home address, ID document photo, free-text description, service type, appointment time, and branch**. The stated rationale is "personalization and operational support". After booking, the system sends notifications, feeds a performance dashboard, and writes the full payload to debug logs.

The business team actually has three purposes:

- **P1 – Book and manage appointments:** schedule an appointment at a branch, identify the booking, and support timely arrival.
- **P2 – Send optional reminders:** contact via a user-chosen channel when applicable processing conditions fit.
- **P3 – Report appointment counts by branch and week:** measure volume to schedule staff.

### Exercise Requirements

1. Rewrite the three purposes into **testable statements**, naming owner, subjects, and outcomes.
2. Build a matrix mapping each proposed field across **P1/P2/P3** with R/C/O/D/N markers and minimal rationale.
3. For birth date, home address, and ID photo, explain why they **should not default to required** for routine support booking; state when a special business condition might require extra review.
4. If reminders can run in-app, evaluate the need to force phone number/email input.
5. Design purpose-separated API request/response contracts without one entity carrying every field.
6. For the P3 dashboard, propose **minimal outputs** and inference risks when a branch/week has very few appointments.
7. Describe how to handle **free-text descriptions** to reduce users entering unnecessary sensitive data.
8. Draw a data map from form through API, DB, notification provider, analytics, logs, backups, and tests; mark permitted fields on each link.
9. Propose purpose-based retention/deletion for appointments, reminder contacts, dashboard data, logs, and test data.
10. Write at least **six tests** covering conditional requirements, out-of-allowlist fields, authorization, partner projection, log leakage, schema change, and backup restore.

### Reference Solution Hints

| Field | P1 – Appointment Management | P2 – Reminders | P3 – Statistics |
| --- | --- | --- | --- |
| Appointment ID | D/R – system-generated and used as reference. | C – links notification if needed. | N in output; usable internally for deduplicated counts. |
| Service type, branch, timestamp | R/C – per booking flow. | C – appropriate reminder details. | D/R – branch and week as aggregation dimensions. |
| Display name | C – if needed to match visitor at desk. | N or C per minimal personalization. | N. |
| Email/phone number | N/C – only when contact via appropriate channel is needed. | C – per user-selected channel and processing conditions. | N. |
| Birth date, home address, ID photo | Typically N for hypothetical simple booking flow. | N. | N. |
| Free-text description | O/C – if describing the issue is genuinely needed. | N. | N; consider request-type codes instead of text. |

The system can generate an **appointment_ref** for management instead of collecting multiple personal identifiers. P3 statistics only need counts per branch/week and a consistent counting definition; if groups are small or data links to public schedules, evaluate publication risk. Reminder providers need only data serving that channel; they never need ID photos or home addresses.

For forms, let users **skip optional fields** while completing the primary function; never log entire payloads. Data maps must include copies in backups, test environments, and exports along with expiration handling. Never claim any field is useless across every industry: if a specific service type has a valid mandatory verification requirement, **establish a separate purpose/condition and review** before expanding collection.

## 22. Purpose-to-Field Mapping Implementation Checklist

1. **Are purposes specific enough?** Are outcomes, activities, subjects, and accountable owners clear?
2. **Does each field have a rationale?** Is there an answer for how removing the field affects the use case?
3. **Were lower-data options considered?** Are aggregates, reference IDs, statuses, or existing data used?
4. **Is mandatory status conditional?** Did you avoid global required flags across different flows?
5. **Are optional fields genuinely optional?** Can users declining/leaving blank still finish the main purpose?
6. **Is granularity reasonable?** Full address or province only; individual records or counts?
7. **Are purposes separated when reusing fields?** Are processing conditions and recipient rights evaluated separately?
8. **Are mapping versions and owners tracked?** When schemas change, who reviews and approves?
9. **Are forms and APIs consistent?** Does the backend block excess fields and enforce conditions and object-level permissions?
10. **Do events and exports use projections?** Do consumers/partners receive only necessary fields and records?
11. **Were logs, queues, caches, search, and SDKs checked?** Do any collect or copy data hidden from the form?
12. **Are classification labels evaluated?** Were individual field impacts and combined dataset impacts examined?
13. **Is there purpose-based retention/deletion?** Do source data, derivatives, logs, exports, and backups have schedules, owners, and verification?
14. **Are there tests for excess data?** Were out-of-allowlist fields, UI bypasses, and payload logging tested?
15. **Is there a test-data strategy?** Are synthetic fixtures used and production data copying avoided?
16. **Are changes reviewed?** Do new purposes, new recipients, new SDKs, and new fields trigger review?
17. **Are there evidence and metrics?** Are unmapped field rates, review status, excess data, and control effectiveness measured?

**Purpose-to-field mapping turns minimization principles into explainable and testable field-level decisions.** When every field is tied to a **specific purpose, necessity condition, source, granularity, recipients, permissions, and usage schedule**, organizations can reduce data right at collection rather than struggling to protect accumulated excess data. Mapping's value is proven only when enforced end-to-end across **forms, APIs, events, databases, partners, analytics, logs, backups, tests, retention, and deletion**.
