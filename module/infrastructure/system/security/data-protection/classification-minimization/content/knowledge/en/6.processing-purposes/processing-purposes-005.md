# Use case: Translating data processing purposes into enforceable requirements

## 1. Why are use cases needed when defining processing purposes?

An application may collect the same phone number for several operations: delivery contact, order support, or promotional messages. Yet **having data in the system does not mean every reuse activity is permitted**. Each activity must have a concrete purpose, necessary scope, and appropriate processing conditions.

In the **Processing Purposes** chapter, a **use case** is a way to describe a clear business need: who wants to achieve what outcome, when, with which data, how the data is processed, where results go, and which conditions bring the process to completion. Use cases turn broad claims like "process customer data for operations" into decisions that can be reviewed, implemented, and tested.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, use-case specification supports the entire chain: **data inventory → sensitivity classification → defining purposes and sharing scope → selecting minimum data → applying masking, access controls, retention, deletion, and protecting logs, copies, and test data**.

For instance, the use case "deliver an assigned order" enables engineering to design an API returning only the shipping fields needed for that order. Another use case—"calculate on-time delivery rate by province"—can use aggregated statuses, timestamps, and provinces without copying names or phone numbers into the analytics warehouse.

### Learning outcomes

After this lesson, learners will be able to:

- Distinguish **processing purpose**, **use case**, **processing flow**, and **valid processing basis/conditions**.
- Write a use-case specification with an accountable owner, input data, operations, outputs, recipients, and termination conditions.
- Use use cases to determine truly necessary fields, records, granularity, sharing scope, and retention periods.
- Map use cases to the data inventory, classification labels, data map, and controls at every processing point.
- Identify requests to use data for new purposes, establish verification criteria, and manage change.

## 2. Distinguishing four commonly conflated concepts

| Concept | Question answered | Example in an e-commerce app |
| --- | --- | --- |
| **Processing purpose** | *Why* does the organization need to process data? | Deliver goods to the recipient of a confirmed order. |
| **Use case** | *Who does what, when, with which data, to achieve what outcome?* | Shipping service creates a delivery request for an order and sends the address to the selected carrier. |
| **Processing activity / data flow** | *Through which steps* does data travel and how is it handled? | Order DB → extract needed fields → delivery adapter → carrier. |
| **Valid processing basis or conditions** | On what basis and under what conditions is the activity permitted under applicable policies, contracts, and regulations? | Assessment outcome from an authorized party for delivery operations; not inferred solely from data labels. |

One **purpose** may encompass multiple use cases. For example, "order fulfillment" can include order confirmation, fee calculation, delivery, and handling related inquiries. Conversely, one **use case** may span multiple processing points: an ingress API, queries, message-publishing jobs, logging systems, and data expiration handling.

Do not use "data serves business operations" as a purpose because it is too broad to determine which fields to collect or who may view them. Nor should a **documented purpose** be confused with **confirmed permission to process**. When activities involve personal data or data carrying special obligations, evaluate bases, notices, individual rights, contracts, and other requirements under actual law and policy. Use cases support that assessment rather than generating processing authority on their own.

## 3. What should a use case describe?

A use case supporting data protection must be clearer than a user story like "As an agent, I want to view orders to support customers." At minimum, it should answer:

| Component | Design question | Example |
| --- | --- | --- |
| **ID and name** | How is the use case identified and versioned? | UC-DELIVERY-01 / Create order delivery request. |
| **Business outcome** | What does success mean? | The carrier receives the delivery request for the right order. |
| **Actor, trigger** | Who/which system triggers it and when? | Order service emits an order-ready-for-delivery event. |
| **Owner and participants** | Who is accountable for purpose, who executes? | Order business owner; integration team operates adapter. |
| **Purpose** | What is data used for, with clear boundaries? | Execute delivery for the assigned order. |
| **Inputs / data assets** | Which sources, classification labels, and fields are read? | Order ID, recipient, phone, address. |
| **Scope** | How many records, what time range, what granularity? | Only orders awaiting delivery for the selected carrier. |
| **Operations** | Collect, verify, read, transform, transmit, log, store, or delete? | Select fields, build payload, send, receive result. |
| **Recipients / outputs** | Who receives which info and why? | Internal adapter and approved shipping carrier. |
| **Preconditions / exceptions** | What are start conditions and error branches? | Valid order; connection failures must retry under control. |
| **Controls** | Access, masking, encryption, log limits, exports, and tests? | Order-scoped auth, minimal payload, logs exclude addresses. |
| **Retention / ending** | When does data cease to be needed and how are copies handled? | Per approved delivery/order schedule; handle queues, logs, and exports. |
| **Evidence / review** | How is it verified and reviewed? | Authorization tests, payload checks, log checks, partner changes. |

**Core point:** metadata fields may be organized differently across governance tools, yet **business decision → required data → enforcement measures → evidence** must remain traceable.

### A short template for discussing with business stakeholders

> When **[trigger condition]**, **[actor]** needs **[action]** to achieve **[outcome]**. Use only **[minimum fields and records]** from **[source]**, shared with **[identified recipients]** under **[purpose and conditions]**. Data is protected by **[controls]** and handled upon completion per **[retention rule]**.

This template immediately exposes gaps: phrases like "all customers," "full details," "for future use," or "keep indefinitely" must be clarified before designing schemas and APIs.

## 4. From use case to data processing map

A use case does not exist independently of the system. Place it onto a **data map** to identify entry points, processing, storage, transmission, copies, and lifecycle termination.

~~~mermaid
flowchart TD
    A["Business requirement / use case"] --> B["Identify purpose and owner"]
    B --> C["Inventory data sources, labels, recipients"]
    C --> D{"Are all fields and records needed?"}
    D -- "Not yet" --> E["Reduce fields, records, granularity, duration"]
    E --> D
    D -- "Justified" --> F["Map processing points and sharing boundaries"]
    F --> G["Attach controls at processing points and copies"]
    G --> H["Verify actual behavior and record evidence"]
    H --> I{"Purpose or flow changed?"}
    I -- "Yes" --> B
    I -- "No" --> J["Review per policy"]
    J --> I
~~~

For instance, the "deliver order" use case might pass through: API marking order ready → query delivery details → message queue → adapter → partner. Beyond the main flow lie logs, tracing, dead-letter queues, backups, and test environments. These must be examined because they can retain copies of data even though they are not business outputs.

For each processing point, the data map should record **inputs, operations, outputs, retained data, owner, recipients, labels, and controls**. If an event only needs order ID and status, the producer should not pack the entire customer profile into the message. If an analytics job only needs aggregated numbers, the pipeline should not copy raw sensitive records to the destination warehouse.

## 5. Example: three use cases sharing order data

Suppose the system contains these assets: orders table, recipient contact details, addresses, timestamps, shipping status, purchase history, and payment data. The three use cases below have distinct requirements.

| Criterion | UC-01: Create delivery request | UC-02: Support order status check | UC-03: On-time delivery stats |
| --- | --- | --- | --- |
| **Purpose** | Execute delivery of a confirmed order. | Answer status inquiries for a valid support ticket. | Calculate on-time rate by province/period. |
| **Actors / recipients** | Order service, adapter, approved shipping partner. | Assigned support agent. | Analytics team, authorized report viewers. |
| **Required fields** | Order ID, recipient name/contact/address, relevant delivery instructions. | Order ID, status, update timestamp; unlock extra info only on valid need. | Province, time, status, and fields needed for "on-time" definition. |
| **Record scope** | Orders assigned to the corresponding carrier. | Orders linked to a valid support request. | Orders falling within the selected reporting period. |
| **Granularity** | Detail sufficient to execute delivery. | Default to info sufficient to answer inquiry; mask where appropriate. | Prefer aggregated figures; no detailed names/addresses needed. |
| **Primary controls** | Send only needed fields, authorization, partner auth, log limits. | Object-scoped checks, restrict full view, audit appropriately. | Early aggregation, check inference risks, limit exports. |
| **Retention** | Per approved schedule for delivery operations. | Per support record and related data schedule. | Separate schedule for reports and intermediate tables. |

Sharing the same **Confidential** label on recipient data does not mean all use cases may use every field. Concrete purpose and real necessity dictate **limits on fields, records, duration, and recipients**; classification labels serve to choose appropriate protection levels.

### Do not infer reuse permission automatically

If marketing wants to use addresses or purchase history to launch a campaign, that is a different need from delivery or operational statistics. The request must be written as a separate use case and assessed for necessity, authority, and applicable obligations before accessing data. Existing technical read privileges are not proof that the new purpose is permitted.

## 6. Full specification of a use case: order delivery

Let us specify **UC-DELIVERY-01 – Submit assigned order for delivery**. This is a hypothetical example illustrating policy design, not a configuration fit to apply verbatim to every enterprise.

### 6.1. Main flow

1. The system identifies an order meeting delivery conditions and its selected carrier.
2. The business service authenticates the processing identity and verifies the order falls within permitted scope.
3. The service fetches **only fields needed for delivery**, omitting purchase history or unneeded payment details.
4. The adapter formats data per the carrier contract and transmits over an authorized channel.
5. The system receives the response, updates status, and logs **metadata needed for diagnosis**, avoiding storing full recipient payloads.
6. Temporary data, queue messages, exports, and outputs are handled according to each location's retention schedule/conditions.

### 6.2. Exceptions to specify

- **Order not eligible for delivery:** reject dispatch; log reason code, do not log raw profile contents.
- **Unapproved carrier:** do not transmit data and record the denial event per policy.
- **Transmission error or timeout:** bounded retry mechanism; verify queues, dead-letter queues, and logs do not become an off-purpose address store.
- **Carrier change:** re-evaluate recipient, data contract, access permissions, and handling of copies at the previous destination.
- **Cancellation or delivery info update:** determine which data must be synced, updated, or handled per policy, including involved partners.

### 6.3. Use-case metadata template

~~~yaml
# Policy document example, NOT an automated runtime configuration.
use_case_id: UC-DELIVERY-01
name: submit_assigned_order_for_delivery
version: 1
business_owner: order_operations
technical_operator: shipping_integration_team
trigger: order_ready_for_delivery
business_goal: deliver_the_assigned_order
processing_purpose: order_delivery
preconditions:
  - valid_order
  - approved_delivery_provider
  - authorized_service_identity
input:
  asset: order.shipping_contacts
  classification: confidential
  allowed_fields:
    - order_reference
    - recipient_name
    - delivery_phone
    - delivery_address
    - relevant_delivery_instructions
  row_scope: assigned_orders_for_approved_provider_only
processing:
  - verify_assignment_and_purpose
  - select_required_fields
  - map_to_provider_contract
  - transmit_through_approved_channel
output:
  recipient: contracted_delivery_provider
  permitted_use: deliver_and_support_the_assigned_order
  onward_sharing: subject_to_approved_agreement
controls:
  - purpose_scoped_authorization
  - minimal_field_projection
  - encrypted_transport_as_appropriate
  - no_recipient_details_or_secrets_in_logs
  - restricted_export
test_data: synthetic_or_approved_deidentified_data
retention:
  reference: approved_delivery_data_schedule
  apply_to: [live_data, queue, exports, logs, backup_policy]
review_triggers:
  - new_provider
  - additional_field
  - new_purpose
  - retention_change
evidence:
  - authorization_test
  - provider_payload_contract
  - log_content_test
  - retention_job_results
~~~

**Reading the template properly:** metadata documents intended conditions, while enforcement must occur in APIs, business logic, adapters, queues, logging configs, and retention workflows. A line such as "no_recipient_details_or_secrets_in_logs" cannot stop a logger from writing data on its own; technical mechanisms and real tests are required.

### 6.4. Data projection and record limits

Rather than reading an entire profile and dropping fields in the UI, design queries to fetch only data needed for an order within assigned scope:

~~~sql
-- Illustrative example; identity and assignment relationship must be verified
-- at a trusted layer before or alongside the query.
SELECT
    o.order_reference,
    o.recipient_name,
    o.delivery_phone,
    o.delivery_address
FROM delivery_orders AS o
WHERE o.order_id = :authorized_order_id
  AND o.delivery_provider_id = :approved_provider_id
  AND o.status = 'READY_FOR_DELIVERY';
~~~

Input values must be verified against real permissions, not taken directly from client-supplied parameters. Using a bounded query does not replace authorization policies, data-in-transit protections, or partner sharing conditions.

## 7. Connecting use cases to minimization and classification

A good use case turns the minimization principle into explainable decisions:

| Restriction dimension | Question when reviewing use case | Applied to UC-DELIVERY-01 |
| --- | --- | --- |
| **Data fields** | Is this field needed to achieve the stated outcome? | Omit ID numbers, purchase history, or payment details if not serving delivery. |
| **Records** | Which people/orders fall in processing scope? | Only orders assigned to the approved carrier. |
| **Granularity** | Can less detailed values be used? | Detailed address needed for home delivery; summary reports do not need it. |
| **Purpose** | What may the recipient do with the data? | Use only to deliver and support delivery of the relevant order. |
| **Copies** | Which channels truly need to retain info? | Limit messages, retries, export files, and logs; protect backups. |
| **Duration** | When does necessity end and what are ongoing retention conditions? | Per approved retention/deletion schedule for each data item and copy. |

Not all retrieved fields share the same sensitivity. Identifying field-level and combined-data labels informs encryption, authorization, masking, and export controls. Yet **classification answers how data must be protected**, whereas **minimization asks whether that data needs to be processed in this use case at all**.

If a field is unnecessary, encryption or masking is rarely a valid reason to collect it anyway. Conversely, necessary data still requires access control and an appropriate lifecycle.

## 8. Controls must follow the use case into secondary channels

| Processing point | Control derived from use case | Verification method |
| --- | --- | --- |
| **Input / form / API** | Accept only valid fields, curb over-collection, authenticate requests. | Send out-of-contract fields; check rejection/stripping behavior. |
| **Query / service** | Access exact object, exact action, return exact fields. | Unauthorized accounts cannot read order; off-purpose fields absent. |
| **Outbound API / partner** | Minimal payload contract, approved recipients, appropriate transport channel. | Audit payloads and partner identity configs. |
| **UI / report** | Mask unneeded fields by default, limit aggregation level and exports. | Test across roles, screens, and export files. |
| **Logs / tracing** | Record only diagnostic metadata; omit secrets or full addresses. | Use distinctive test values and verify logs/traces omit them. |
| **Queues / retry / dead-letter** | Avoid unnecessary payload duplication; limit permissions and retention. | Inspect live messages, retention configs, and consumers. |
| **Test / staging** | Use synthetic or assessed de-identified data, never real secrets. | Audit seed sources, dumps, and environment permissions. |
| **Backup / restore** | Protect copies, limit retention, handle expired data on restore. | Check configs, restore procedures, and post-restore evidence. |
| **Deletion / retention** | Apply schedules per purpose and obligation; track errors and exceptions. | Reconcile jobs, expired data, and related copies. |

**Retention cannot be inferred directly from classification labels or a single constant applied to all use cases.** Retention schedules must stem from purpose, operational need, applicable obligations, and approved decisions. The same data may appear in multiple flows with distinct retention rules; boundaries and conditions of each copy must be managed.

## 9. Original purpose, new purpose, and use-case changes

A system can evolve over time: starting with delivery only, later adding product analytics, predictive models, and marketing campaigns. New features **are not automatically permitted to use all historical data**.

When a new proposal arises, follow this sequence:

1. **Describe the new purpose narrowly:** what is the specific outcome, who receives data, and to what end?
2. **Compare with existing use cases:** do fields, records, recipients, or retention durations change?
3. **Evaluate necessity:** can less identifiable data, aggregated stats, or freshly collected purpose-specific data be used?
4. **Evaluate processing conditions:** have authorized parties review the request under regulations, contracts, policies, and relevant rights; do not assume the new purpose is compatible with the original one.
5. **Assess impact:** review classification, re-identification potential, recipients, risks, and added controls.
6. **Approve, implement, verify:** record decisions, update inventory/data map/use cases, adjust permissions, payloads, notices, and retention as applicable.
7. **Re-assess:** review when adding partners, adding sensitive data, changing usage, or when processing authority expires.

### Illustrative decision table

| New request | What to check | Proposed data-limiting option |
| --- | --- | --- |
| On-time delivery rate stats | Is per-customer identifying info needed? | Process only status, timestamps, province, then aggregate before sharing. |
| Contact recipient to resolve failed delivery | Who may contact and under what conditions? | Unlock contact channel only for orders needing resolution; audit appropriately. |
| Personalize ads based on purchase history | Is the new purpose permitted and which fields are needed? | Assess authority and processing conditions first; consider less identifiable segments or aggregated data. |
| Use order data to test a new model | Can test data be generated without copying real records? | Prefer synthetic or appropriately de-identified data; limit permissions and duration. |

Do not treat "ask for consent" as an automatic answer for every scenario, nor assume one legal basis fits everywhere. Determining bases, notices, withdrawal rights, retention obligations, and subsequent processing must follow real legal context; use cases must record reviewers and approval outcomes.

## 10. Using use cases as acceptance criteria

A use case adds value when **translated into observable system behavior**. Rather than writing "data is secure," specify conditions and expected results.

### Illustrative acceptance criteria

~~~gherkin
Feature: Transmit delivery data strictly for its purpose

Scenario: Valid order for an approved carrier
  Given the order is ready for delivery and assigned to the carrier
  When the service creates a delivery request
  Then the payload contains only necessary delivery fields
  And omits purchase history or unneeded payment details

Scenario: Carrier unauthorized for the order
  Given the carrier is not assigned to the order
  When the service attempts to transmit the order's delivery info
  Then the request is denied before disclosing data

Scenario: Failure sending delivery request
  Given the carrier returns an error
  When the system logs for diagnosis and handles retries
  Then logs contain no full address, contact number, or secret
  And retry messages obey defined permissions and retention
~~~

This is an **illustrative behavior specification**, not an automated test suite without an appropriate framework and fixtures. Real cases must test success responses, errors, timeouts, exports, and denied permissions.

### Evidence to retain

| Use-case decision | Verification evidence |
| --- | --- |
| Only necessary fields are processed. | API/message contracts, payload checks, and output schemas. |
| Only the right records are accessed. | Role- and object-level permission tests; access-denial logs where appropriate. |
| Only approved recipients receive data. | Identity configs, integration permissions, approval records, and flow tests. |
| Logs and tests exclude off-purpose data. | Log checks using canary values, fixture sources, and dump audits. |
| Expired data is handled properly. | Retention job results, exception lists, checks of caches/exports/backups. |
| Use case has an accountable owner and review schedule. | Inventory metadata, change history, and approval decisions. |

Metrics may include the percentage of use cases with confirmed purpose and owner, count of fields lacking justified necessity, count of integrations without payload verification, count of copies lacking clear retention, and count of export-limit violations. These indicators help spot gaps; **counting written use cases does not prove system compliance**.

## 11. Common mistakes

| Mistake | Why it causes problems | How to improve |
| --- | --- | --- |
| Writing overly broad purposes like "improve service." | Impossible to decide which fields/records are necessary. | Write clear business outcomes and trigger conditions. |
| Treating a use case as an API or database name. | Describes only where processing occurs, lacking valid purpose and scope. | Link actor, trigger, outcome, data, and data paths. |
| Data exists from an old use case, so reusing it freely. | Purpose, recipients, or processing conditions may have changed. | Assess the new use case and applicable duties before granting access. |
| Treating a Confidential label as enough to decide permissions. | Labels do not indicate who needs data in a given situation. | Combine labels with purpose, object-level permissions, and data limits. |
| Encrypting yet still collecting every field. | Surplus data persists throughout the lifecycle. | Define minimum data first; protect what is genuinely needed. |
| Limiting data only on the UI screen. | APIs, queues, or logs may still hold raw values. | Enforce limits at collection, query, transformation, and export. |
| Ignoring errors, retries, backups, and tests. | Off-path copies can retain sensitive data. | Include secondary channels in use cases and data maps. |
| Inferring retention from labels or storing indefinitely. | May over-retain beyond need or delete before obligations expire. | Approve retention based on purpose and real obligations. |
| Failing to update use case after adding a partner. | Permissions and sharing conditions no longer match reality. | Set re-evaluation triggers when fields, purposes, recipients, or policies change. |

## 12. Practical exercise: designing a use case for appointment reminders

**Context.** An appointment app stores names, phone numbers, emails, appointment dates/times, locations, free-text notes, and appointment histories. Product wants to send SMS reminders ahead of appointments. Someone proposes sending full customer records to the SMS provider, logging payloads for easy debugging, and retaining logs indefinitely.

**Tasks:**

1. Write the use-case name, actor, trigger, success outcome, and concrete processing purpose.
2. Build a table of **needed / unneeded / needed only under special conditions** fields for the SMS flow.
3. Diagram the path from appointment to SMS provider, identifying processing points and sharing boundaries.
4. Define access rules, masking, log contents, retry handling, and retention conditions for involved data.
5. State conditions requiring re-evaluation of the use case if changing providers or proposing to use appointment data for marketing.
6. Write at least three behavioral test criteria that can be automated or verified using synthetic data.

### Reference analysis guide

A specification may be named **UC-REMINDER-01 – Send valid appointment reminder SMS**. The trigger is an appointment eligible for reminders reaching the configured send window. Inputs typically need only the phone number/contact channel used for reminders, the time, and the appointment details to display; do not send full history, free-text notes, or email to the SMS provider by default.

Processing points include the scheduling job, eligibility check service, transformer building minimal content, SMS adapter, logs/tracing, retry queue, and result store. At the third-party boundary, verify recipient identity, allowed fields, and permitted purpose. If there is no need to record verbatim SMS content, logs may store only an evaluated appointment reference ID, status code, and error code; even reference IDs require access control and retention.

A valid check uses synthetic data with notes containing a canary string and verifies the outbound SMS payload **does not contain the note**. A second check verifies ineligible appointments **do not trigger sending**. A third check verifies that when the provider returns errors, logs/queues **do not leak unnecessary fields**, while the system retries within approved limits.

When using the same data for marketing, a new use case must be created and corresponding processing conditions evaluated rather than extending the reminder purpose. Final retention policies depend on purpose, applicable obligations, and organizational approval authority.

## 13. Pre-deployment use-case completion checklist

1. **Is the purpose specific?** Can the business outcome and triggering conditions be explained?
2. **Is there a clear owner?** Who confirms necessity and who implements controls?
3. **Is the data just enough?** Have each field, record, granularity, and duration been checked?
4. **Are all sources and processing points inventoried?** Including logs, queues, caches, backups, exports, and tests?
5. **Are output labels and risks reviewed?** Any risks from joins, small-group aggregation, or re-identification?
6. **Are recipients and permissions bounded?** Are sharing conditions and onward-use scope documented?
7. **Have validity conditions been assessed?** Is there consultation with proper authority when new purposes or sensitive data appear?
8. **Are retention and deletion clear?** Are end conditions, copy handling, and monitoring evidence defined?
9. **Is it testable?** Is behavior described for valid, unauthorized, and error scenarios?
10. **Is there an update mechanism?** When adding fields, partners, use cases, or changing purposes, who reviews?

A **well-crafted use case** turns "what is data used for?" into enforceable system boundaries: **right purpose, right fields, right subjects, right recipients, right duration, and right controls**. Thereby, data classification and minimization do not stop at labels or documents, but drive verifiable collection, processing, sharing, masking, log and copy protection, retention, and deletion across the entire lifecycle.
