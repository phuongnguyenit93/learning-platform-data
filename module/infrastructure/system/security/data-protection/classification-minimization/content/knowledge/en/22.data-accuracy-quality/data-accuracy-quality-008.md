# Data quality rules: designing, enforcing, and governing data quality rules

## 1. What is a data quality rule and why does it matter?

A **data quality rule** is a condition with **clearly defined logic, scope, verification method, and response** used to determine whether a value, record, dataset, or processing stream satisfies an agreed quality requirement. Rules turn vague remarks like "data must be right" into criteria that can be **enforced, measured, investigated, and improved**.

For example, in a delivery system, "province code must be right" can be split into distinct checks:

- **Code validity:** the province code belongs to the approved catalog for the applicable version and timestamp.
- **Conditional completeness:** a delivery location is required only when the method is physical address delivery.
- **Consistency:** the DELIVERED status aligns with accepted business event sequences.
- **Timeliness:** status information used for dispatch does not exceed the owner-approved latency threshold.
- **Real-world accuracy:** whether the customer's chosen location and carrier's received data match the confirmed source—something regex alone cannot prove.

A good rule states not only the check condition, but also **why it is checked, when it does not apply, what happens on failure, and who is accountable**.

In the **Accuracy and quality** chapter, this lesson focuses on designing and governing these rules. In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, data quality also connects with **inventory, classification, collection/sharing limits, masking, retention, deletion, logs, copies, and test data**. Bad data drives bad decisions; yet trying to "fix" quality by collecting as much personal data as possible is also a mistake.

> **Core principle:** A data quality rule must serve a defined purpose, carry testable criteria, use the minimum data necessary, and define a safe path when issues arise. Passing format checks **does not mean** data matches real-world truth.

### Learning objectives

After this lesson, learners can:

1. Distinguish accuracy from validity, completeness, consistency, uniqueness, timeliness, integrity, and other quality dimensions.
2. Author rules with **ID, purpose, scope, logic, valid exceptions, impact severity, owner, action, and version**.
3. Enforce rules across APIs, databases, pipelines, events, reports, and sharing boundaries without causing overcollection.
4. Design appropriate responses: **accept, warn, reject, quarantine, reconcile, request correction, or escalate**.
5. Track failure rates, coverage, false positives, and subgroup quality without writing raw sensitive data into monitoring systems.
6. Connect data corrections to provenance, permissions, audits, retention, deletion, and copies.
7. Build test matrices and applied scenarios for delivery or appointment data.

## 2. Distinguishing data quality dimensions

Do not use "accuracy" to describe every check that passes validation. Dimensions differ in purpose and verification methods.

| Quality dimension | Core question | Example and limitation |
| --- | --- | --- |
| **Accuracy** | Does the value reflect the real object/event per an appropriate reference? | Is the stored delivery address truly where the recipient chose? A validly formatted string cannot answer. |
| **Validity** | Does the value obey schema, value domain, format, and defined business rules? | `delivery_status` belongs to published statuses. A valid status can still disagree with reality. |
| **Completeness** | Are fields/records needed for the purpose present where applicable? | Drop location provided for home delivery; never force home addresses for counter pickup. |
| **Consistency** | Do values/sources/versions contradict agreed rules? | Total computed from line items matches business rules; account for rounding and timing. |
| **Uniqueness** | Are there duplicate entities/events per approved business keys? | An `external_order_ref` is unique **within a tenant/source** if that matches the real contract. |
| **Timeliness** | Is data updated or available in time for the task? | Order status is not too stale for dispatch if the rule sets a clear threshold. |
| **Freshness** | How much time elapsed since the change/observation until use? | `updated_at` may look recent while source content is outdated; choose the right anchor. |
| **Integrity** | Are references and state transitions valid, free from improper loss/corruption? | `shipment.order_ref` points to an authorized order in the same tenant; FKs check only part of this. |
| **Conformity/standardization** | Does data follow chosen representation standards? | Province codes match versioned catalog tables; Unicode/date normalization as needed. |
| **Relevance/fitness for use** | Is quality sufficient for a specific purpose without demanding excess? | Province-level reports do not require exact street-number addresses. |

**Not every dimension checks a single isolated field.** An accuracy rule may require verifying against authoritative sources or accountable people; a uniqueness rule may span tenants and time windows; a timeliness rule must observe events and delivery timestamps.

### Validity does not guarantee accuracy

A test phone number `"0000000000"` can pass a digit-format check yet fail as a real contact number. A well-structured address can still be outdated. An order code with the right prefix may not exist. Therefore, never report "100% accurate data" merely because every field passes regex.

### Quality always depends on use case

An empty field can be a bug in Use Case A and completely right in Use Case B. For example, **home_address** is unneeded for online appointments; writing a rule "every appointment must have home_address" does not raise quality—it forces the system to **collect unnecessary information**.

## 3. Components of a strong data quality rule

A rule is not just a boolean expression. It is a **quality contract** among business owners, stewards, and enforcement systems.

| Component | Required content | Illustrative example |
| --- | --- | --- |
| **rule_id** | Stable ID independent of display name. | DQ-DELIVERY-ADDRESS-001 |
| **rule_version** | Version of semantics/logic applied. | 3 |
| **description** | What is controlled in business language. | Home-delivery orders must carry a sufficient drop location to fulfill service. |
| **purpose_ref** | Related task or purpose. | order.physical_delivery |
| **asset/field scope** | Applicable table, event, field, or dataset. | delivery_request.delivery_location |
| **applicability** | Activation condition; when it does not apply. | delivery_method = HOME_DELIVERY |
| **expectation** | Clearly defined pass/fail condition. | Delivery location satisfies approved contract and references. |
| **source/reference** | Reference catalog or evidence used to check. | Address contract and approved province codes v5. |
| **measurement** | Counting unit, denominator, confidence, window. | Share of in-scope records missing delivery location. |
| **severity** | Failure impact, not merely data type. | High for new physical delivery requests. |
| **action** | Response at each enforcement point. | Reject new requests; review historical data. |
| **owner/reviewer** | Who defines the rule, handles exceptions, and approves changes. | Delivery Operations + Data Steward. |
| **exceptions** | Valid unusual cases with bounds and evidence. | Pickup flow does not require `home_address`. |
| **audit/privacy** | Minimal trail, permissions, event storage rules. | `rule_id`, `record_ref`, `result`; never log addresses. |
| **review triggers** | Changes to schemas, use cases, catalogs, partners, or regulations. | Adding a new delivery method. |

If a rule merely says **"field must be valid"** without defining "valid" or failure actions, two teams can implement opposite behaviors while both claiming compliance.

### Example of a clear statement

**Insufficient:** "Do not allow bad delivery data."

**Testable:** "For order-creation requests with delivery_method = HOME_DELIVERY, delivery_location must be present, satisfy the approved drop-location contract, use a province code supported at creation time, and stay within size bounds. If missing, reject order creation with a fixed error code; never log full addresses. For historical orders, record an anomaly for reviewer remediation from appropriate sources without fabricating addresses."

That statement verifies **conditional validity and completeness**, though it cannot prove **real-world address accuracy** without a verification source.

## 4. Rules must derive from purpose and minimal data

A flawed approach has engineering list every database column and demand **100% non-null, 100% valid** so dashboards look clean. Sound policy starts from **purpose-to-field mapping**:

1. Which processing purpose requires how much accuracy?
2. Which recipients/tasks depend on the output?
3. Which fields and records are genuinely needed for the purpose?
4. What harm do missing/wrong fields cause users and operations?
5. Can the field be removed from the use case instead of collecting more to fix "missingness"?
6. Which source holds authority to verify values that can change in reality?
7. At which checkpoint can bad data be stopped earliest to limit spread?

### Purpose–quality matrix

| Use case | Data genuinely needed | Appropriate rule | Rule not to apply globally |
| --- | --- | --- | --- |
| Physical home delivery. | Drop location, order code, contact info where needed. | Location has fields needed for delivery method; valid province code; consistent assignment. | Every order needs a home address, even pickup orders. |
| Transactional email notifications. | Chosen email channel, recipient address if fit, event code. | Email structure check; channel state; prevent misdelivery. | Every customer must supply an email for all purposes. |
| On-time delivery report by province/month. | Province code, reporting period, delivery outcome. | Stable counting unit; province code in catalog; fit data latency. | Must verify full names, phones, and street addresses of all customers. |
| Customer support. | Ticket ref, request type, status, assigned data slice. | No unknown status codes; ticket in right tenant; business-ordered history. | Force users to submit identity docs for routine tickets. |

**Data quality serves "accurate and sufficient", not "as much as possible."** A rule can lead a system to **avoid collecting** a field upfront rather than boosting completion rates by prompting users for extra sensitive data.

## 5. Rules on schema, formatting, and value domains

**Schema/format validation** is usually easiest to implement, yet easiest to confuse with accuracy.

### 5.1. Types and value bounds

Example for a delivery request:

| Field | Viable rule | Caveats |
| --- | --- | --- |
| shipment_ref | String per contract, non-blank, bounded length. | Valid format proves neither shipment existence nor caller authority. |
| delivery_method | One of official enum values in schema version. | Version new enums; never break old consumers abruptly. |
| province_code | Exists in approved catalog at effective time. | Catalogs change; track versions or effective dates. |
| delivery_window_start | Valid timestamp type with defined timezone/semantics. | Successful parsing does not guarantee the user meant that time. |
| customer_note | Bounded max length, safe encoding. | Never turn free-text fields into channels collecting unneeded sensitive info. |
| amount | Decimal/range per business rules. | Avoid floating point for money; specify rounding/surcharge rules. |

### 5.2. Reference catalogs must be versioned

A code in today's reference table may have been renamed or retired last year. Rules should specify **which catalog and at what point in time** they check. Never mutate reference tables and retroactively mark valid historical records "wrong."

### 5.3. Regex is a weak validation layer

Regex matches character patterns; it verifies neither recipients, ownership, nor real-world facts. For emails, valid syntax proves neither mailbox existence nor user ownership. For phone numbers, prefixes/lengths vary across countries and services; avoid applying one simplistic regex globally and treating failures as fraud.

### 5.4. Unicode and canonicalization

Names, addresses, and references may contain Vietnamese diacritics, spaces, combining characters, or casing differences. Define **which field types allow normalization**, how much normalization preserves meaning, and keep edit trails where needed. Never strip diacritics from person names as an unconditional "cleanup."

## 6. Conditional completeness without forcing superfluous collection

**Completeness** is not "every column is NOT NULL." Rules must distinguish **required**, **conditional**, **optional**, **derived**, and **not-collected** by purpose.

### Example across three delivery methods

| Method | delivery_address | pickup_point_ref | contact_phone |
| --- | --- | --- | --- |
| **HOME_DELIVERY** | Potentially required per contract. | Not applicable. | Conditional if phone contact is needed and approved. |
| **PICKUP_POINT** | Home address not required. | Required per selected pickup point. | Workflow/channel dependent, not default. |
| **DIGITAL_DELIVERY** | Not collected in hypothetical flow. | Not applicable. | Unneeded for digital delivery in hypothetical flow. |

If a user picks PICKUP_POINT and the system flags "missing delivery_address", the rule applied the wrong scope.

### Distinguishing missing-data states

| State | Meaning | Suggested handling |
| --- | --- | --- |
| **NULL because not applicable** | Field has no meaning in this use case. | Do not count as completeness failure. |
| **NULL because not yet provided** | Field may await user/source input. | Pending or prompt only when genuinely needed. |
| **UNKNOWN** | Real entity value is currently unknown. | Use explicit status code; never fill fake values into primary fields. |
| **WITHHELD/unshared** | Value may exist yet recipient lacks permission. | Do not treat as source defect or bypass permissions. |
| **NOT_AVAILABLE due to system error** | Source or link temporarily unavailable. | Bounded retry/reconcile, log technical status. |
| **EMPTY_STRING** | Zero-length or whitespace string. | Needs clear normalization rule; not always equivalent to NULL. |

Putting sentinel values like **1900-01-01, N/A, 0000000000** into real fields for unknown data degrades accuracy and fools reports into looking complete. If technical reasons force a sentinel, define a clear contract, never treat it as real data, and provide a correction path.

### Denominator pattern for completeness

~~~text
eligible_records = records within rule applicability conditions
complete_records = eligible records satisfying the condition
completeness_rate = complete_records / eligible_records
~~~

When **eligible_records = 0**, return **NOT_APPLICABLE / NO_DATA** per reporting convention—never emit 100% or 0% unexplained. Never include records where the field is unneeded in the denominator.

## 7. Uniqueness and duplicate record controls

**Uniqueness** requires specifying **business keys and uniqueness scopes**. An `order_ref` may be unique within a tenant yet collide across tenants or source systems.

### Three distinct kinds of "duplication"

1. **Technical key duplicate:** two rows share a primary key; databases usually block via constraints.
2. **Business key duplicate:** two events share an `external_order_ref` from the same source, possibly from a retry.
3. **Entity similarity duplicate:** two profiles share similar names/addresses without certainty they are the same person. This is an entity-resolution problem carrying false-merge risk.

### Rules need explicit scope

~~~text
Rule DQ-ORDER-UNIQUE-002
Entity: order intake
Unique key: (tenant_ref, source_system_ref, external_order_ref)
Scope: per integration source within each tenant
Treatment of retry: idempotent replay returns prior result if payload matches
Treatment of conflict: quarantine if same key carries different data
Exception: per source contract and approved business rules
~~~

**Never use phone numbers or person names alone to deduplicate profiles**: numbers can be shared within households and identical names are normal; bad merges can expose one person's orders or history to another.

### Designing idempotency

For events/webhooks, multiple deliveries of the same business event can be **valid retries**, rather than creating new records or flagging "duplicate customers." Use appropriate **event_id/idempotency keys, source, version, and content**. When two differing payloads share an idempotency key, handle conflicts/investigate rather than letting newer arrivals overwrite unchecked.

## 8. Consistency and cross-field/cross-system rules

A value can be valid individually yet contradict other data.

### Conditional check examples

| Rule | Expected condition | Risk if misunderstood |
| --- | --- | --- |
| **delivery_window** | When start/end both exist, end follows start under defined timezone semantics. | Cross-timezone data breaks under naive string comparisons. |
| **order status transition** | Allow transitions only per approved state machine. | Late-arriving events may not reflect current state. |
| **shipment → order** | Shipment references an existing order in the right tenant/scope. | Simple FKs omitting tenant allow cross-tenant links. |
| **amount component** | Total matches business formula after taxes/discounts/rounding. | Direct decimal equality ignoring rounding creates false positives. |
| **carrier assignment** | Carrier sees only orders currently assigned to it. | Assignments change over time; never use stale snapshots. |
| **event count** | Event/record counts align across stages after accounting for retries, filters, and late arrivals. | Never expect identical row counts across stages with valid transforms. |

### Differing sources are not necessarily wrong

CRM records "customer changed address" at 10:01 while shipping keeps the active order's address because **that order must deliver to the point confirmed at creation**. That can be a **semantic and temporal difference**, not an inconsistency to overwrite. Rules must separate **current profile address** from **order snapshot address**.

### State machine

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONFIRMED
    CREATED --> CANCELLED
    CONFIRMED --> ASSIGNED
    CONFIRMED --> CANCELLED
    ASSIGNED --> IN_TRANSIT
    ASSIGNED --> CANCELLED
    IN_TRANSIT --> DELIVERED
    IN_TRANSIT --> FAILED_ATTEMPT
    FAILED_ATTEMPT --> IN_TRANSIT: reattempt_approved
    DELIVERED --> [*]
    CANCELLED --> [*]
~~~

This diagram **illustrates a hypothetical workflow**. Never apply it mechanically across every business; returns/exchanges/refunds add extra states or branches. Rules need versions whenever workflows change, and out-of-order events require intentional handling.

## 9. Timeliness, freshness, and late-arriving data

**Timeliness** addresses having data available in time for decisions. **Freshness** typically measures data age from an anchor; related yet distinct concepts.

### Distinguish at least three timestamps

- **event_occurred_at:** when the event was recorded as occurring.
- **ingested_at:** when the system received the event.
- **last_verified_at:** when the value was checked/confirmed per a defined method.

An event ingested today may describe something from last week. Using `ingested_at` as customer-address freshness misleads reports.

### Illustrative latency rule

~~~text
Rule DQ-STATUS-FRESH-003
Purpose: near-real-time dispatch UI
Eligible: orders currently in delivery stage
Reference time: event_occurred_at with controlled clocks
Measure: server_observed_at - event_occurred_at
Target: within owner-approved SLO threshold
Unknown clock/skew: mark UNKNOWN and investigate, never auto-edit timestamps
Action: warn or restrict automated decisions if data is overly stale
~~~

No **5-minute, 1-hour, or 1-day** threshold fits every system. Month-end accounting reports and live vehicle dispatch require different timeliness. Thresholds must reflect **network lag, offline devices, retries, backfills, reporting cycles, and business cost**.

### Do not discard late-arriving data

When events arrive late, rules should not drop them by default as "bad quality." They may need **backfill, reconciliation, correction, or restated reporting periods** per policy. Store both timestamps separately to distinguish real events from processing times.

## 10. Accuracy: verifying real-world truth

Accuracy is harder than validity because **reference sources themselves can be wrong or outdated**. Some fields require confirmation from suppliers, authoritative sources, or business workflows.

### Evaluation approaches by data type

| Data type | Potentially suitable reference source | What to avoid |
| --- | --- | --- |
| Order delivery location | Confirmed choice for that exact order or authorized reconciliation workflow. | Auto-changing active order address from new profile address unchecked. |
| Delivery status | Confirmed events from approved shipping systems, with provenance. | Treating latest timestamp as truth when source is untrusted. |
| Contact details | Valid workflow channel/confirmation when genuinely needed. | Mass-sending test messages just to verify numbers without purpose. |
| SKU/configuration | Versioned catalog or master source. | Trusting user-entered display names over canonical codes without rules. |
| Statistical metrics | Agreed counting units, exclusion rules, and event sources. | Different team interpretations calling each other's output "wrong." |

### Source of truth is not "one best table" for every question

Authoritative sources depend on **attribute, purpose, timestamp, and accountability**. A profile's current address and an order's locked address can validly differ. A sound rule specifies **authority per field, record, and timestamp** and how conflicts resolve.

### Do not auto-fix data by guessing

If two addresses disagree, never pick the newer one solely by timestamp. When rules detect high-stakes conflicts, responses can be **hold, request verification, record provenance, restrict sharing, or escalate to owners**. Bad auto-fills cause misdeliveries, corrupted identities, or third-party data leaks.

## 11. Severity tiers and choosing responses

A **rule failure** is a quality check result—not automatic evidence of an attack, fraud, or legal violation. Choose actions based on **purpose, remediability, user impact, and exposure spread risk**.

| Response | Meaning | Illustrative scenario |
| --- | --- | --- |
| **ACCEPT** | Proceed when rule passes or valid exception holds. | Province code matches catalog and satisfies delivery conditions. |
| **WARN / annotate** | Process while attaching controlled warning/quality flag. | Report slightly lagged and readers need freshness context. |
| **REJECT** | Refuse new input failing mandatory conditions. | End date precedes start date on a new booking. |
| **QUARANTINE** | Hold event/record in restricted zone for review/reprocessing. | Partner sends event failing contract; untrusted to update active state. |
| **REQUEST CORRECTION** | Ask authorized person/appropriate source to verify or fix. | Drop location insufficient for selected delivery method. |
| **RECONCILE** | Compare sources/versions accounting for late arrivals. | Two pipelines show differing event counts due to retries. |
| **ESCALATE** | Route to incident or data steward review. | Bad data caused misdelivery, info leak, or widespread harm. |
| **BLOCK SHARING** | Halt export/transfer of datasets failing approval criteria. | Confidential dataset with uncertain labels/field contract before partner send. |

### Severity is not action

A **high-severity** rule may reject new inputs, whereas for historical records under investigation it may require **quarantine or flagging** to preserve evidence. Actions must fit the **enforcement point and lifecycle stage**, not one global enum.

### Avoid mechanical fail-open and fail-closed

When reference services are unavailable, systems should define **UNKNOWN/RETRY/HOLD** states rather than letting every record pass. Conversely, rejecting every transaction when an auxiliary service blinks can also cause harm. Classify **mandatory safety checks, deferrable quality checks, and observe-only checks** per policy.

## 12. Rules across every stage of the data lifecycle

Never rely on a single check layer. Input valid at collection can grow stale, be wrongly overwritten, or be shared out of purpose later.

~~~mermaid
flowchart TD
    A["Purpose + data inventory + field mapping"] --> B["Rule registry with owner/version"]
    B --> C["Form / API: collection-time validation"]
    C --> D["DB: constraints and permissions"]
    D --> E["Event / ETL / transformation"]
    E --> F["Quality gate: pass, warn, quarantine"]
    F --> G["Dataset / report with quality metadata"]
    G --> H["Sharing policy + field/row minimization"]
    H --> I["Recipients / applications"]
    F -. "Minimal rule outcomes" .-> J[("DQ events / monitoring")]
    D -. "Provenance and corrections" .-> K[("Minimal audit")]
    I --> L["Retention / update / delete / downstream controls"]
    L --> M["Review rules when purpose/schema/source changes"]
    M --> B
~~~

### Checkpoints and objectives

| Checkpoint | Typical checks | What not to do |
| --- | --- | --- |
| **Form/UI** | Explain conditional fields, clear formats, helpful feedback. | Force users to input unneeded fields just to pass completeness. |
| **Backend API** | Check schema, permissions, purpose, business rules before persisting. | Rely solely on frontend or trust client-asserted verification flags. |
| **Database** | CHECK, sensible conditional NOT NULL, UNIQUE, FK, transactions/constraints. | Treat DB constraints as proving real-world accuracy. |
| **Message broker** | Schema versions, `event_id`, ordering, and contract dedup. | Publish full entities just so consumers strip bad fields themselves. |
| **ETL/ELT** | Consistency checks, null semantics, late data, reconciliation. | Overwrite raw sources with guesses lacking provenance. |
| **BI/reporting** | Counting units, missingness, freshness, small-group scopes. | Publish 100% quality KPIs without accuracy verification sources. |
| **External sharing** | Block datasets failing sharing criteria, limit fields/rows. | Send raw files and ask partners to filter bad records themselves. |
| **Retention/delete/restore** | Reconcile expired data, quality flags, and sources. | Restore stale/wrong/deleted snapshots and treat as current. |

**Quality gates must reflect real enforcement capability.** A monitor-mode pipeline logs errors without blocking transfers; never report "all bad data blocked" unless verified at the PEP.

## 13. Rule catalogs and governable metadata

When rules live scattered across Java, SQL, notebooks, and cronjobs, teams struggle to know **which rule is authoritative, which version runs, and who fixes failures**. Maintain a **rule catalog** with versions, owners, and enforcement links.

### Illustrative YAML for a rule registry

~~~yaml
catalog_id: delivery_data_quality_rules
catalog_version: 4
business_owner: delivery_operations
data_steward: order_data_steward
scope:
  assets:
    - delivery_requests
    - shipment_events
    - delivery_reporting_source
  default_rule_state: review_required_for_new_rules
  unknown_reference_action: hold_for_reconciliation
rules:
  - rule_id: DQ-DELIVERY-ADDRESS-001
    version: 3
    dimension: conditional_completeness
    purpose_ref: order.physical_delivery
    asset: delivery_requests
    fields:
      - delivery_method
      - delivery_location
    applies_when: delivery_method_is_home_delivery
    expectation: approved_delivery_location_contract_satisfied
    non_applicable_when:
      - pickup_point_delivery
      - digital_delivery
    severity: high
    actions:
      new_api_request: reject_without_persisting
      historical_record: quarantine_for_review
    rationale: location_is_required_to_complete_this_delivery_method
    record_raw_value_in_audit: false
    owner: delivery_operations
  - rule_id: DQ-PROVINCE-REF-002
    version: 2
    dimension: validity
    purpose_ref: delivery_route_assignment
    asset: delivery_requests
    fields:
      - province_code
    applies_when: province_code_is_required_for_method
    reference_dataset_ref: approved_province_catalog
    reference_version_ref: catalog_effective_at_business_event_time
    expectation: province_code_exists_in_applicable_catalog
    severity: medium
    actions:
      new_api_request: reject
      batch: quarantine_for_reference_review
    owner: location_data_steward
  - rule_id: DQ-ORDER-UNIQUE-003
    version: 1
    dimension: uniqueness
    purpose_ref: order_intake_idempotency
    asset: partner_order_intake
    fields:
      - tenant_ref
      - source_system_ref
      - external_order_ref
    expectation: unique_business_key_or_idempotent_replay
    severity: high
    action_on_conflicting_payload: quarantine_and_escalate
    owner: integrations_owner
  - rule_id: DQ-SHIPMENT-TRANSITION-004
    version: 2
    dimension: consistency
    purpose_ref: shipment_status_tracking
    asset: shipment_events
    fields:
      - shipment_ref
      - status
      - event_occurred_at
    expectation: allowed_transition_for_workflow_version
    late_event_handling: reconcile_not_blind_overwrite
    severity: high
    actions:
      event_pipeline: quarantine_if_unresolved
    owner: shipment_service_owner
  - rule_id: DQ-KPI-COUNTS-005
    version: 1
    dimension: reconciliation
    purpose_ref: delivery_performance_reporting
    asset: delivery_reporting_source
    expectation: distinct_deliveries_match_approved_count_definition
    source_event_rule: deduplicate_by_business_event_identity
    measurement:
      window: completed_reporting_period
      denominator: eligible_delivery_records
      no_eligible_result: not_applicable
    severity: medium
    actions:
      reporting: warn_and_request_reconciliation
    owner: reporting_owner
evidence:
  allowed_metadata:
    - rule_id
    - rule_version
    - asset_ref
    - pseudonymous_record_ref
    - outcome
    - reason_code
    - evaluated_at
    - source_version
  prohibited:
    - raw_access_token
    - full_delivery_address
    - full_request_body
    - full_customer_profile
retention_policy_ref: approved_data_quality_evidence_schedule
review_triggers:
  - new_delivery_method
  - reference_catalog_updated
  - new_partner
  - schema_change
  - status_workflow_change
  - recipient_or_processing_purpose_change
  - retention_policy_change
~~~

This is an **illustrative governance doc format**, not direct runtime config for any specific framework or DQ tool. Conditions like **approved_delivery_location_contract_satisfied** must translate into clear executable validation logic with tests and approvers.

### Do not store only pass/fail

Rule catalogs and events should distinguish **PASS, FAIL, UNKNOWN, NOT_APPLICABLE, NOT_EVALUATED**—especially when scanners lack format support, reference sources fail, or zero records lie in scope. Otherwise pass rates look artificially inflated by counting UNKNOWN as PASS.

## 14. SQL: preventive constraints and quality measurement queries

**Database constraints** help enforce invariants close to storage, yet cannot cover all accuracy or processing conditions.

### 14.1. Conditional CHECK

Example table designed for a specific use case:

~~~sql
-- Illustrative near-standard SQL; adjust per target DBMS.
CREATE TABLE delivery_requests (
    tenant_ref VARCHAR(64) NOT NULL,
    request_ref VARCHAR(64) NOT NULL,
    delivery_method VARCHAR(24) NOT NULL,
    delivery_location VARCHAR(512),
    pickup_point_ref VARCHAR(64),
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_ref, request_ref),
    CONSTRAINT chk_delivery_method
      CHECK (delivery_method IN ('HOME_DELIVERY', 'PICKUP_POINT')),
    CONSTRAINT chk_delivery_required_fields
      CHECK (
        (delivery_method = 'HOME_DELIVERY'
            AND delivery_location IS NOT NULL
            AND CHAR_LENGTH(TRIM(delivery_location)) > 0)
        OR
        (delivery_method = 'PICKUP_POINT'
            AND pickup_point_ref IS NOT NULL
            AND CHAR_LENGTH(TRIM(pickup_point_ref)) > 0)
      )
);
~~~

This is a **hypothetical two-method model**. Supporting new methods or structured coordinate addresses requires controlled rule evolution. CHECK does not verify real-world addresses; schemas still need permission, purpose, and record-scope enforcement.

### 14.2. Scope-accurate UNIQUE

~~~sql
CREATE TABLE partner_order_intake (
    tenant_ref VARCHAR(64) NOT NULL,
    source_system_ref VARCHAR(64) NOT NULL,
    external_order_ref VARCHAR(128) NOT NULL,
    internal_order_ref VARCHAR(64) NOT NULL,
    CONSTRAINT uq_partner_order_source_key
      UNIQUE (tenant_ref, source_system_ref, external_order_ref)
);
~~~

If a source validly **reuses `external_order_ref` per year or store**, the key above breaks. Understand source data contracts before adding constraints so valid business flows are not blocked.

### 14.3. Finding conditional completeness failures

~~~sql
-- Used to detect historical defects or post-ingestion monitoring.
SELECT
    COUNT(*) AS eligible_count,
    SUM(
      CASE
        WHEN delivery_location IS NULL
          OR TRIM(delivery_location) = ''
        THEN 1 ELSE 0
      END
    ) AS failed_count
FROM delivery_requests
WHERE delivery_method = 'HOME_DELIVERY'
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

The query returns **aggregated counts only**, keeping raw addresses out of monitoring. If specific investigations are needed, use a separate role-authorized flow with **reference IDs and minimal fields**—never export the entire table as a DQ report.

### 14.4. Finding duplicate business keys in ingested data

~~~sql
SELECT
    tenant_ref,
    source_system_ref,
    external_order_ref,
    COUNT(*) AS row_count
FROM partner_order_staging
WHERE ingested_at >= :from_time
  AND ingested_at < :to_time
GROUP BY
    tenant_ref,
    source_system_ref,
    external_order_ref
HAVING COUNT(*) > 1;
~~~

**The staging table omits UNIQUE initially** to support observation/reconciliation. Output can still carry linkable reference codes, so restrict access. Some duplicates represent **valid retries**; never delete a row from `COUNT > 1` alone.

### 14.5. Checking tenant-scoped referential integrity

~~~sql
SELECT COUNT(*) AS invalid_assignment_count
FROM shipment_assignments AS a
LEFT JOIN shipments AS s
  ON s.tenant_ref = a.tenant_ref
 AND s.shipment_ref = a.shipment_ref
WHERE a.created_at >= :from_time
  AND a.created_at < :to_time
  AND s.shipment_ref IS NULL;
~~~

`LEFT JOIN` spots assignments lacking matching shipments; verify whether **delayed shipment creation** is normal in the workflow. Never flag "bad delivery" immediately while an async transaction is still in flight.

## 15. Java/Spring Boot: validation close to API and domain

In Java/Spring Boot apps, Bean Validation annotations cover **type, range, and simple requiredness** rules. Cross-field and conditional business rules require trusted backend/domain logic.

### 15.1. Bounded illustrative DTO

~~~java
package com.example.delivery;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record DeliveryRequestDto(
    @NotBlank @Size(max = 64) String requestRef,
    @NotBlank String deliveryMethod,
    @Size(max = 512) String deliveryLocation,
    @Size(max = 64) String pickupPointRef
) {}
~~~

Note: **deliveryLocation** is not globally annotated `@NotBlank`, since it is required only for `HOME_DELIVERY`. The example omits tokens, personal info, client-supplied tenants, and out-of-scope fields. If business data expands, update approved mappings.

### 15.2. Conditional validation

~~~java
package com.example.delivery;

import java.util.Set;
import org.springframework.stereotype.Component;

@Component
public class DeliveryQualityRules {

    private static final Set<String> METHODS =
        Set.of("HOME_DELIVERY", "PICKUP_POINT");

    public void validateForNewRequest(DeliveryRequestDto request) {
        if (!METHODS.contains(request.deliveryMethod())) {
            throw new InvalidDeliveryDataException(
                "unsupported_delivery_method"
            );
        }

        if ("HOME_DELIVERY".equals(request.deliveryMethod())) {
            if (request.deliveryLocation() == null
                || request.deliveryLocation().isBlank()) {
                throw new InvalidDeliveryDataException(
                    "missing_home_delivery_location"
                );
            }
        }

        if ("PICKUP_POINT".equals(request.deliveryMethod())) {
            if (request.pickupPointRef() == null
                || request.pickupPointRef().isBlank()) {
                throw new InvalidDeliveryDataException(
                    "missing_pickup_reference"
                );
            }
        }
    }
}
~~~

Exception types, real catalogs, permissions, and source registries must be supplied in actual systems. **The delivery method set is purely illustrative**; when adding partners or changing workflows, use governed contracts/versions. This snippet verifies neither real-world address accuracy nor caller creation authority.

### 15.3. Service enforcing both authorization and quality

~~~java
package com.example.delivery;

import jakarta.validation.Valid;
import org.springframework.stereotype.Service;

@Service
public class CreateDeliveryService {

    private final DeliveryQualityRules qualityRules;
    private final DeliveryAuthorization authorization;
    private final DeliveryRepository repository;

    public CreateDeliveryService(
        DeliveryQualityRules qualityRules,
        DeliveryAuthorization authorization,
        DeliveryRepository repository
    ) {
        this.qualityRules = qualityRules;
        this.authorization = authorization;
        this.repository = repository;
    }

    public String create(
        AuthenticatedActor actor,
        @Valid DeliveryRequestDto request
    ) {
        authorization.requireCanCreate(actor);
        qualityRules.validateForNewRequest(request);

        // Persist only fields belonging to approved purpose.
        // Tenant comes from trusted actor, never arbitrarily from request.
        return repository.saveApprovedDelivery(
            actor.authorizedTenantRef(),
            request.requestRef(),
            request.deliveryMethod(),
            request.deliveryLocation(),
            request.pickupPointRef()
        );
    }
}
~~~

**DeliveryAuthorization, DeliveryRepository, AuthenticatedActor, and InvalidDeliveryDataException** are hypothetical types. This is **illustrative model code**, not a standalone runnable project. Depending on design, you may also need transactions, uniqueness/idempotency, race protection, reference data checks, and controller `@Valid` so Bean Validation triggers.

### 15.4. Keep raw inputs out of errors

An appropriate error response looks like:

~~~json
{
  "error_code": "missing_home_delivery_location",
  "field": "deliveryLocation",
  "rule_ref": "DQ-DELIVERY-ADDRESS-001:v3",
  "correlation_ref": "request-demo-093"
}
~~~

Never place raw addresses, phone numbers, or invalid strings into exceptions, logs, or tickets unnecessarily. Messages can guide remediation without duplicating personal values.

## 16. Pipeline rules: pass, quarantine, correction, and replay

In multi-source integration pipelines, defective records need not always be deleted or errored immediately. Separate **ingestion, checking, controlled normalization, quarantine, and publication**.

~~~mermaid
flowchart LR
    S["API / partner / event source"] --> I["Ingestion with source version"]
    I --> V["Evaluate DQ rules"]
    V --> D{"Outcome"}
    D -- "PASS" --> P["Publish appropriate projection"]
    D -- "WARN" --> W["Tag quality state and usage limits"]
    D -- "FAIL / UNKNOWN" --> Q[("Restricted-access quarantine")]
    Q --> R["Owner review / verified source"]
    R --> C["Correction / reprocess with provenance"]
    C --> V
    P --> O[("Governed dataset")]
    W --> O
    V -. "Minimal metadata" .-> A[("Rule outcome audit")]
    O --> T["Retention / deletion / downstream controls"]
~~~

### Handling decisions must be explicit

- **Reject immediately:** new data missing a truly mandatory condition for safe transaction creation.
- **Quarantine:** partner event violating schema, needing verification before touching current-state tables.
- **Warn:** report lagging past SLO yet still usable when clearly labeled with period and timestamp.
- **Reprocess:** late data or fixed mapping; reprocess idempotently without unbounded duplication.
- **Correction:** new value backed by verified source, provenance, and permissions; never overwrite by guessing.

### Quarantine is also a protected data store

A quarantine zone may hold **raw payloads**—potentially more sensitive than clean records due to formatting bugs. It needs **classification, narrow permissions, retention limits, access monitoring, deletion, and copy handling**, never an indefinite dumping ground to "debug later."

If raw payloads are unneeded to resolve errors, store **record_ref, rule_id, and metadata** sufficient for tracing rather than copying whole profiles. If content must be retained, enforce business basis, controls, and schedules.

## 17. Versioning and schema evolution of data quality rules

Rules evolve when adding delivery methods, updating catalogs, changing partner contracts, or adding fields. Never silently apply new rules to historical data and declare the past "wrong" without checking effective dates.

### Versions to distinguish

| Version | Purpose |
| --- | --- |
| **Schema version** | Structure that events/APIs must conform to. |
| **Rule version** | Pass/fail logic and exceptions at check time. |
| **Reference dataset version** | Code catalogs, mappings, or master sources used. |
| **Asset/content version** | Exact asset/version evaluated. |
| **Processing/purpose policy version** | Processing rules, scope, and responsibilities. |
| **Workflow version** | Valid state transitions at the business stage. |

### Plan for changing a rule

1. Owner proposes change detailing **rationale, use cases, and impact**.
2. Decide whether historical data needs re-evaluation/backfill or stays evaluated under the old rule.
3. Prepare **fixtures and acceptance criteria** for both old/new versions.
4. Assess **false positives, false negatives, and user impact** in shadow/simulation mode where fitting.
5. Deploy alongside version metadata, tracking which checkpoints run which version.
6. Monitor errors and prepare rollbacks that never emit invalid data.
7. Retire old rules once consumers and conditions have migrated.

**Do not treat rule v1 PASS results as automatic proof for v3** if logic or underlying data shifted. When using older outcomes for external sharing, check whether policy accepts prior status or demands revalidation.

## 18. Event ordering, idempotency, and state accuracy

State built from events cannot be judged by format validity alone.

### Out-of-order scenario

~~~text
10:00 shipment IN_TRANSIT occurs in carrier system
10:02 shipment DELIVERED occurs
10:03 central system receives DELIVERED
10:04 central system receives IN_TRANSIT due to retry/network lag
~~~

Updating by **last receipt time** can roll state backward to `IN_TRANSIT` after `DELIVERED`. Rules must inspect **event version, ordering, source, and state machine**, never simply "largest timestamp wins."

### Fields a rule may need

- **event_id** to detect replays/idempotency.
- **shipment_ref + tenant_ref** to identify the exact object.
- **source_system_ref** to identify the emitter.
- **event_occurred_at and ingested_at** to separate occurrence time from arrival time.
- **sequence/version** when sources guarantee ordering.
- **status and workflow_version** to verify transitions.

**Every field must be justified as necessary.** Never add emails, phones, or addresses to status events just to aid ordering. If information needed to arbitrate is missing, rules can mark **UNKNOWN and reconcile** rather than guessing.

### At-least-once delivery is not a data bug

Brokers or webhooks may deliver at least once, making repeated arrival of the same event normal. Dedup rules must inspect **event identity and processing semantics**. Dropping all "similar" records without checking provenance can erase valid repeated events.

## 19. Data quality and impact-based data classification

Poor data quality affects **confidentiality, integrity, availability**, and privacy; severity depends on content and task.

| Scenario | Potential consequence | Related control |
| --- | --- | --- |
| Wrong delivery address and misdelivered order. | Delivery disruption, potential recipient info disclosure. | Accuracy verification, assignment, sharing field limits, incident process. |
| Wrong-tenant carrier assignment. | Partner views out-of-scope orders. | Referential consistency + object/tenant authorization, default-deny sharing. |
| Duplicate delivery-success event. | Inflated KPIs, duplicate downstream jobs. | Idempotency, event-ID uniqueness, reconciliation. |
| Test data uses real addresses. | Sensitive copies in weaker environments. | Synthetic test fixtures, classification, copy limits. |
| User bound to wrong `customer_ref`. | Mixed records, exposing or corrupting histories. | Authoritative source, permissions, manual review on high ambiguity. |
| Unrestricted quarantine access. | Bad payloads can hold secrets/PII exposed outside duties. | Narrow permissions, retention, metadata masking, audits. |
| Report misses a data source. | Metrics misrepresent operations. | Source/period coverage/completeness, explicit quality status. |

**Classification labels neither guarantee quality** nor prove valid processing. A Restricted record can be wrong; a Public record may still be unready to release if unverified under the right release version. **Quality, authorization, purpose, DLP, and minimization** are all needed.

### Aggregate impact

A 0.1% error rate can be huge across millions of users; a single bug can be severe if it involves privileged account codes or wrong drop locations. Never pick thresholds solely from overall rates. Assess **volume, affected groups, sensitivity, blast radius, and remediation cost**.

## 20. Never trade away minimization for pretty quality metrics

A data quality program can accidentally incentivize **overcollection**:

- Forcing every user to enter a phone number to raise completeness even when only some flows call users.
- Collecting document photos or full addresses to validate a report needing only province codes.
- Copying full payloads into DQ exception tables for reviewer convenience.
- Sending personal data to third parties solely to validate formatting/accuracy without reviewing purpose and permissions.
- Holding defective data forever "to fix later."
- Copying production snapshots to staging to run rules.

### Practicing DQ under data minimization

1. **Scope rules by purpose**, avoiding global mandates beyond need.
2. **Check at the source where possible**, returning pass/fail or reason codes rather than transmitting raw values.
3. **Use metadata/aggregates** to measure errors; grant record-level views per controlled case.
4. **Avoid minting new identifiers** when an internal code suffices for reconciliation.
5. **Separate source values from DQ evidence**: audits retain references and outcomes when sufficient.
6. **Verify personal info only against valid sources**, avoiding unapproved external calls.
7. **Apply retention/deletion** to quarantine, remediated datasets, error reports, and copies.

### Masking is not data correction

Masking reduces displayed details for reviewers or users, without turning wrong values into accurate ones. Conversely, generalizing a full address into a **province code** can make it fitter for summary reporting; understand that as a **purpose-scoped transformation**, not verification of original street accuracy.

## 21. Correction: fix the right source, preserve provenance, prevent blind overwrites

Sound remediation distinguishes **error detection, fix decision, source update, and copy sync**. Fixing the authoritative source while caches/reports/exports keep stale values yields no end-to-end quality gain.

### Correction workflow

~~~mermaid
sequenceDiagram
    participant DQ as Quality Engine
    participant S as Data Steward
    participant SRC as Authoritative Source
    participant APP as Business Service
    participant OUT as Downstream Consumers
    DQ->>S: Rule fail + asset_ref + reason_code
    S->>SRC: Check valid source per permissions
    SRC-->>S: Evidence and confirmed value
    S->>APP: Request correction with owner/version
    APP->>APP: Check permissions, invariants, optimistic version
    APP-->>S: Accepted or conflict needing review
    APP->>OUT: Publish minimal correction event
    OUT-->>APP: Ack / reconciliation outcome
    APP->>DQ: Re-evaluate rule + quality state
~~~

This model is a **business example**, not assuming every system verifies identically. Unreconcilable cases may need an **unresolved** status; never force dummy fills to report "100% accurate."

### Minimal correction evidence

~~~json
{
  "correction_ref": "dq-correction-0041",
  "asset_ref": "shipment-demo-021",
  "asset_version_before": 8,
  "asset_version_after": 9,
  "rule_ref": "DQ-PROVINCE-REF-002:v2",
  "outcome": "CORRECTED_AFTER_REVIEW",
  "source_ref": "approved-source-ref-03",
  "reviewer_ref": "steward-ref-07",
  "occurred_at": "2026-11-30T08:00:00Z",
  "downstream_reconciliation": "PENDING"
}
~~~

This is synthetic data; do not store old/new addresses directly in audits when **record reference + source access controls** suffice. If obligations or business require keeping historical values, define separate scope, rationale, permissions, and schedules; never use logs as an unbounded source archive.

### Races and lost updates

If two people edit the same record concurrently, **read-modify-write** without version checks can overwrite a freshly verified fix. Use optimistic concurrency, transactions, or proper controls; on conflicts, never treat "latest timestamp" as truth for every field type.

## 22. Quality metrics, SLOs, and non-misleading measurement

You cannot govern DQ using one composite "data quality score" without knowing individual dimensions, datasets, and denominators.

### 22.1. Basic formulas

For a rule with clear scope:

~~~text
eligible = objects within rule scope
evaluated = objects able to be evaluated
passed = evaluated objects passing
failed = evaluated objects failing
unknown = eligible - evaluated  (after properly excluding Not Applicable)

pass_rate = passed / evaluated    (if evaluated > 0)
coverage  = evaluated / eligible  (if eligible > 0)
failure_rate_among_evaluated = failed / evaluated
~~~

Publishing `pass_rate` without **coverage** can hide that most data went unscanned. If **eligible = 0**, mark `NOT_APPLICABLE` or `NO_DATA` per convention rather than dividing by 0. Any **not applicable** set must be cleanly excluded from `eligible` and tracked separately if needed.

### 22.2. Metrics to track

| Metric | Meaning | What not to infer |
| --- | --- | --- |
| **Per-rule pass rate** | Share of evaluated data meeting expectations. | All values match real-world truth. |
| **Evaluation coverage** | How much in-scope data was actually checked. | High coverage means rule logic is right. |
| **Unknown / unscannable** | Missing references, source errors, unreadable formats. | Unknown equals pass. |
| **False positive** | Rule wrongly flags valid items against reference benchmark. | Lowering it by dropping vital checks unreviewed. |
| **False negative** | Rule misses defective data against reference benchmark. | Measurable solely from flagged records. |
| **Age of unresolved issues** | How long open bugs persist. | Overdue bugs should be auto-fixed by guessing. |
| **Correction recurrence** | Same defect reappearing post-fix. | Fixing a single row fixed the source root cause. |
| **Reference/schema drift** | Rules or data diverging from current catalogs/contracts. | Drift is always an error; may be valid business change. |
| **Downstream propagation** | Which systems/recipients received bad data. | Fixing only at the source suffices. |
| **Privacy leakage in DQ logs** | Do DQ metadata/payloads accidentally log raw PII/secrets? | Must log real values inside metrics to measure. |

### 22.3. Thresholds are business decisions

Setting **99% completeness** as an SLO may suit one dataset, yet the remaining 1% can hit sensitive subjects. A rule barring **cross-tenant assignment** may need immediate per-event blocking rather than tolerating a small error rate. Targets must be **owner-confirmed by impact**, measured, and tuned; there is no universal percentage across all quality rules.

### 22.4. Preventing "metric gaming"

If KPIs count non-null records, teams might fill `"N/A"` everywhere to hit 100%. If KPIs count error-free records, tough records might be excluded from the denominator. Monitor **eligible population, not applicable, unknown, input volume, change history, and downstream outcomes** to avoid cosmetic stats.

## 23. Data quality rules linked with sharing and DLP

A dataset may pass schema rules yet **be disallowed from sharing** due to lacking permissions, purpose, or approved recipients. Conversely, a permission-authorized transfer may need **holding** if data lacks sufficient accuracy for high-risk actions.

### Two-layer decision example

~~~text
Step 1: Data quality gate
    Does current dataset satisfy the quality requirement for this purpose?

Step 2: Sharing authorization and minimization
    Is recipient authorized to receive these fields and records?

Only if both required conditions are met:
    Generate approved projection and transfer with controls.
~~~

**Quality PASS does not grant permission.** A file with valid phone numbers and full addresses still cannot go to an unauthorized recipient. **DLP ALLOW does not prove accuracy**; a well-secured channel can still transmit a wrong address.

### Delivery data sharing scenario

An approved carrier serves a set of orders; payloads require:

- `order_ref` matches carrier assignment;
- `delivery_method` aligns with payload fields;
- `delivery_location` suffices for the delivery method;
- no purchase history, payment details, or unneeded notes;
- order status is not pulled from un-reconciled late events.

If a critical rule fails, the system can **hold that specific order's export** without blocking all orders for every partner. Act at the **right granularity**: block defective records where policy allows, rather than blindly opening all or shutting everything down.

### Do not let quality gates leak data

Alerts saying "Customer X's phone 091... is wrong" on broad dashboards or emails expose personal info. Use **rule_id, record_ref, error category, and authorized review channels**; display raw values only to personnel with approved need.

## 24. Audit, retention, deletion, and recovery for quality data

**Data quality evidence** is also data, sometimes linking to individuals or disclosing business operations. It requires inventory, labels, permissions, owners, and separate retention schedules.

### Generated copies

| Location | Risk | Control |
| --- | --- | --- |
| **DQ audit events** | Holds `record_ref`, `rule_id`, timestamps linkable to individuals. | Minimal metadata, read controls, retention, integrity protection. |
| **Quarantine** | May retain raw defective payloads/secrets/PII. | Store only when needed, narrow access, expiry, review, and purge. |
| **Repair worklists** | Tickets may copy values and screenshots. | Use references; restrict attachments, case-scoped access. |
| **Reprocessed events** | May re-broadcast stale or permission-revoked data. | Idempotency, versioning, purpose/recipient re-checks. |
| **Analytics quality dashboards** | Small groups or filters allow inference. | Aggregation, filter limits, view permissions. |
| **Backups/restores** | Restores edited/deleted data or stale references. | Reconciliation, recovery policies, post-restore handling. |
| **Staging/test** | Out-of-scope production copies. | Synthetic fixtures, check canary markers. |

### Data deletion is not a "quality defect"

If a field was deleted per retention or valid processing requests, never let DQ batches flag it as **missing needing backup recovery**. Rules must understand **lifecycle states** and valid reasons for absence. Restoring expired data solely to lift completeness defeats the original purpose.

### Post-restore data quality

Backups can carry stale data, mappings, or permissions. Post-restore, check **rule versions, source versions, active permissions, prior corrections, expired data, and event states**. Never treat the newest snapshot timestamp as automatically the truest data; verify lineage and business requirements.

### Retention has no universal day count

Retention for evidence, quarantine, operational data, and backups differs by purpose and obligations. Owners and appropriate teams must approve decisions. **Never cite "might need it to improve DQ" as grounds for indefinite retention.**

## 25. Test suite for data quality rules

### Test matrix

| Group | Fixture/scenario | Expected outcome |
| --- | --- | --- |
| **Validity** | `delivery_method` is unsupported enum. | Return controlled error code; persist nothing violating contract. |
| **Conditional completeness** | `HOME_DELIVERY` lacks location. | Fail applicable rule before persisting; never log raw body. |
| **Not applicable** | `PICKUP_POINT` lacks `home_address` yet has valid `pickup_point_ref`. | Pass relevant rule; do not force `home_address`. |
| **Unknown** | Reference catalog temporarily unavailable. | UNKNOWN/HOLD/RETRY per rule; never report false PASS. |
| **Reference version** | Code valid at an earlier historical point. | Evaluate against effective catalog; avoid mass false errors. |
| **Uniqueness** | Two tenants share `external_order_ref`. | Do not merge two orders across tenants. |
| **Idempotency** | Identical `event_id` redelivered verbatim. | No duplicated business state; valid retry handling. |
| **Conflicting duplicate** | Same idempotency key yet differing payload. | Quarantine/investigate, never overwrite blindly. |
| **Accuracy source conflict** | New profile address differs from locked order address. | Do not auto-change order address; run verification flow. |
| **State transition** | `DELIVERED` followed by stale `IN_TRANSIT`. | No backward state regression; handle late events. |
| **Clock skew** | Event time unusually in the future. | Flag/UNKNOWN per policy, never silently alter timestamps. |
| **Cross-field consistency** | End precedes start. | Fail temporal contract; create no invalid booking. |
| **Aggregates** | One order has multiple delivery events. | KPI avoids double counting; clear counting unit. |
| **Authorization** | Caller tries editing out-of-tenant record. | Edit denied even if new data passes validation. |
| **Schema change** | New field added to DTO or event. | Rule registry/contract test flags missing mapping/review. |
| **Overcollection** | `PICKUP` flow sends unneeded `birth_date` or `home_address`. | Backend neither stores nor forwards superfluous fields. |
| **Logs/traces** | Input holds synthetic canary markers. | Zero raw values in logs/tickets/dashboards. |
| **Quarantine retention** | Synthetic records exceed quarantine expiry. | Scheduled disposal runs with minimal audit. |
| **Correction race** | Two reviewers edit same version. | Optimistic conflict/review prevents lost updates. |
| **Backup restore** | Restore synthetic data already corrected/deleted. | Reconcile against active policy before serving. |
| **Sharing quality gate** | Authorized carrier yet order has critical field UNKNOWN. | Hold order failing mandatory rule; no data leaked in errors. |
| **Evaluation coverage** | 100 eligible records, scanner reads only 60. | Report 60% coverage, never "100% accurate." |

### Illustrative Gherkin

~~~gherkin
Feature: Data quality rules for purpose-specific processing

  Scenario: Conditional completeness does not force excessive collection
    Given the buyer chooses pickup point delivery
    And the approved contract requires a pickup point reference
    When the buyer submits a valid pickup point without home address
    Then the request passes the applicable completeness rule
    And the system does not require or persist an unrelated home address

  Scenario: Invalid home delivery input is rejected without leaking content
    Given the buyer chooses home delivery
    And the request has no valid delivery location
    When the server validates the delivery request
    Then the server rejects it with a stable rule identifier
    And no invalid address payload is copied into ordinary logs

  Scenario: A repeated event is handled idempotently
    Given a shipment event has already been processed
    When the same event identifier is received again with the same contents
    Then the shipment state is not duplicated or rolled backward
    And the retry is recorded using metadata only

  Scenario: Missing reference data is not silently accepted
    Given the province reference service is unavailable
    When an external export requires verified province codes
    Then the evaluation result is unknown or held under approved fallback
    And the system does not claim the export passed the rule

  Scenario: Data quality approval cannot override sharing authorization
    Given a dataset passes all applicable quality checks
    And an external recipient lacks an approved sharing grant
    When the recipient requests a dataset export
    Then no protected fields or records are transferred
    And the denial is recorded without raw customer values
~~~

These are **expected acceptance criteria**, not execution results from a real system. Testing should use entirely synthetic data and inspect **executed SQL, cache/event payloads, logs, and PEP states**, not just HTTP statuses or response pass flags.

## 26. End-to-end scenario: fixing delivery data quality

### 26.1. Context

An organization runs:

- **Order Service** storing order details and delivery methods.
- **Shipment Service** recording statuses, carrier assignments, and delivery times.
- **Partner API** sending minimal fields to delivery partners.
- **Analytics** computing monthly on-time delivery rates by province.
- **Support** handling correction requests when users report errors.

Issues arise:

1. Some home-delivery orders lack locations.
2. Some events arrive twice due to retries, double-counting DELIVERED orders in reports.
3. Carrier A sees an assignment whose `shipment_ref` belongs to another tenant.
4. Some older province codes no longer exist in the new catalog table.
5. Support receives a request to change the profile address after an order delivered.
6. A partner asks for purchase history to "improve delivery quality."

### 26.2. Classifying each issue

| Issue | Rule dimension | Approach |
| --- | --- | --- |
| Missing location on `HOME_DELIVERY`. | Conditional completeness. | Reject new inputs; review/quarantine historicals by order state. |
| Retries causing double counting. | Idempotency, uniqueness, metric consistency. | Define event identity and counting units; controlled reprocessing. |
| Cross-tenant assignment. | Referential integrity, security-critical consistency. | Block sharing; investigate linking logic and permissions. |
| Old province codes missing in new catalog. | Effective-version validity. | Check codes against catalog effective at relevant time; never blindly rewrite history. |
| Profile address edit post-delivery. | Object/time-scoped accuracy, provenance. | Separate profile address from order delivery snapshot; scoped edit path. |
| Partner wants purchase history. | **Not an automatically valid DQ need.** | Review purpose/recipient/field mapping; default to no expansion. |

### 26.3. Quality rule for reporting

Suppose each shipment generates multiple events. The KPI needs **each delivery counted once per approved definition**, not counting every DELIVERED event.

~~~sql
-- Hypothetical example: shipment_facts holds one reconciled row
-- per shipment matching the report counting unit.
SELECT
    province_code,
    report_month,
    COUNT(*) AS completed_shipments,
    SUM(CASE WHEN delivered_on_time = TRUE THEN 1 ELSE 0 END)
        AS on_time_shipments
FROM shipment_facts
WHERE tenant_ref = :authorized_tenant
  AND report_month >= :from_month
  AND report_month < :to_month_exclusive
  AND completion_status = 'COMPLETED'
GROUP BY province_code, report_month;
~~~

If the actual source has multiple rows per shipment, **never run `COUNT(*)` directly** before defining how a single final outcome is selected by event identity and state. Define what `COMPLETED` means, whether incomplete orders enter the denominator, and separate cancel/refund rules.

### 26.4. Sharing decision

Approved partners receive **assigned orders + needed drop location + relevant status**. If an order fails a mandatory data rule, the service can hold that specific order and emit remediation steps rather than filling fake values to "hit SLA." Still, do not halt the whole system because a secondary reporting metric lags; match impact severity to action.

### 26.5. Final evidence

Outputs of a remediation cycle should include **rule outcome, affected record references, owner, fix status, version, and re-verification results**, plus details needed for downstream reconciliation. Never publish full customer profile tables to prove a bug was fixed.

## 27. Common anti-patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Accuracy = passing regex." | Valid-format data disagrees with reality. | Separate validity from accuracy with appropriate verification sources. |
| Every field `NOT NULL`. | Overcollection, breaks non-applicable use cases. | Conditional completeness by purpose. |
| Adding `"N/A"` sentinels to boost ratios. | Fake quality reports and inaccurate data. | Separate unknown/not-applicable/withheld. |
| Using `COUNT(*)` as KPI without defining unit. | Retries and multi-events distort metrics. | Define business keys, states, and reconciliation. |
| Unique constraints on phone or name. | Wrongly merges distinct individuals. | Source/tenant-scoped keys, reviewed entity resolution. |
| Applying new catalog to all old data. | Flags historically valid data wrongly. | Reference versions/effective dates and controlled migrations. |
| Treating highest timestamp as truth. | Late events or clock skew overwrite right state. | Workflows/versions/provenance and out-of-order handling. |
| Failing reference service treated as PASS. | Unchecked data enters processing/sharing. | UNKNOWN, retry/hold, or approved safe fallback. |
| Rule fail immediately deletes record. | Loses evidence, breaks business and audits. | Reject/quarantine/correct per lifecycle and severity. |
| Auto-correcting address from latest source. | Misdelivers or corrupts order snapshots. | Define authoritative source by field/object/time, verify when needed. |
| DQ dashboards log raw defective values. | Creates unneeded PII/secret stores. | Metadata, rule IDs, references, narrow review permissions. |
| Indefinite quarantine. | Accumulates sensitive data and defects. | Retention, owners, handling status, and deletion. |
| Copying production to test DQ rules. | Spreads real data to weaker environments. | Build synthetic fixtures targeting intentional edge cases. |
| Measuring pass rate without coverage. | Scanning 10% still reports high pass rate. | Track eligible/evaluated/unknown/not-applicable. |
| One global quality score for all purposes. | Masks critical rules and impact differences. | Rule-level metrics, severity, and concrete purposes. |
| Changing rules without versions. | Cannot reproduce results or audit history. | Registry/versions, rollouts, reviewed backfills. |
| Fixing source yet forgetting caches/exports/partners. | Bad data keeps serving downstream. | Data lineage, correction events, reconciliation, lifecycle. |
| DQ system restores lawfully deleted data. | Can breach retention/processing conditions. | Respect lifecycle states, backup policies, deletion rights. |
| Quality PASS treated as sharing ALLOW. | Good dataset can still go to wrong recipient. | DQ and authorization/DLP are two independent gates. |
| Fixed thresholds ignoring impact. | Severe bugs treated lightly or minor bugs block flow. | Owner-approved severity, exposure, use cases, and SLOs. |

## 28. Practice exercise: rule catalog for a multi-tenant booking system

### 28.1. Prompt

A multi-tenant booking platform has fields:

~~~text
appointment_ref, tenant_ref, service_type, location_code,
appointment_start, appointment_end, status,
customer_ref, contact_email, contact_phone,
free_text_note, created_at, updated_at
~~~

The platform serves three purposes:

1. **P1 – In-person facility booking:** choose service type, location, and open time slot.
2. **P2 – Reminders on chosen channel:** notify via app/email/SMS when applicable processing conditions hold.
3. **P3 – Completed bookings report by location/week:** aggregates only for staffing allocation.

Developers propose: "Every booking must have both email and phone, every field NOT NULL, anyone omitting address counts as low quality; every validation failure logs the full body to debug; if two bookings share `customer_ref`, delete one; fix all old `UNKNOWN` statuses to `CONFIRMED`."

### 28.2. Requirements

1. Identify **at least eight** flaws in correctness, privacy, minimization, and investigability in that proposal.
2. Write a **purpose-to-field mapping** for P1/P2/P3 marking Required/Conditional/Optional/Derived/Not-collected.
3. Build **at least six data quality rules** covering validity, conditional completeness, consistency, uniqueness, timeliness, and accuracy or reconciliation.
4. For each rule specify **ID, scope, expectation, not-applicable, severity, action, owner, and reference/version**.
5. Design SQL or validation logic ensuring **`appointment_end` follows `appointment_start`** when both are provided per contract, without demanding `home_address` for unneeded use cases.
6. Explain how to detect **duplicate bookings** without merging all bookings for a `customer_ref`, and separate retry/idempotency from two genuine bookings.
7. For a late `APPOINTMENT_CONFIRMED` arriving after `APPOINTMENT_CANCELLED`, describe workflow/version handling instead of blind last-write-wins.
8. For P3 reporting, specify **counting unit**, tenant/location/week filters, and how analytics avoids loading `contact_email`/`phone`.
9. Design quarantine/audit storing only **references and rule outcomes** when sufficient; define permissions and retention.
10. Write at least **eight test cases** covering valid NULLs, invalid enums, cross-tenant, duplicate retries, late events, quality UNKNOWN, log leaks, and schema changes.
11. Describe a correction workflow with provenance, owner, and re-verification for a booking assigned to the wrong location.
12. State when expired deleted data **must not be restored merely to boost completeness**.

### 28.3. Condensed solution matrix

| Field | P1 booking | P2 reminders | P3 reporting |
| --- | --- | --- | --- |
| **appointment_ref** | Derived/required system-issued. | Conditional to link notification. | Usable internally to avoid double counting, unneeded in final output. |
| **service_type, location_code, time** | Required/conditional per booking type. | Only parts needed in reminder content. | `location_code` + week (derived) as grouping dimensions. |
| **contact_email** | Optional/unneeded if not required for booking. | Conditional when email chosen and valid processing conditions hold. | Not collected for this purpose. |
| **contact_phone** | Not mandatory for all bookings. | Conditional when SMS chosen or approved flow requires. | Not collected for this purpose. |
| **free_text_note** | Optional/conditional if specific note needed. | Not automatically needed in reminder payloads. | Unneeded. |
| **status** | Required/derived per workflow. | Conditional per notification type. | Needed to identify completed bookings per definition. |

**Example rules:** "For facility bookings specifying start and end times, end must follow start under identical timezone semantics; on failure for new requests, reject without persisting and log no raw body." "For P2 via email, `contact_email` is required only when email is selected and processing conditions permit; do not apply to in-app reminders." "`appointment_ref` is unique within a tenant; one `customer_ref` may have multiple valid bookings."

**A complete solution** flows from requirements → rule catalog → enforcement → metrics → corrections → lifecycle. Never equate high-quality data with profiles packed with personal details. Equally, never trim fields truly needed for accurate bookings or state integrity.

## 29. Pre-approval checklist for data quality rules

1. **Is there a concrete purpose?** Which outcome/task does the rule serve, and at which layer?
2. **Is the dimension clear?** Accuracy, validity, completeness, uniqueness, consistency, timeliness, or integrity?
3. **Is scope explicit?** Dataset, field, rows, tenant, source, timeframe, and activation conditions?
4. **Is not-applicable defined?** Are unneeded fields excluded from error counts?
5. **Is the expectation testable?** Are formulas/conditions/references concrete?
6. **Are references versioned and time-bound?** Historical data not judged against mismatched catalogs?
7. **Are owner/reviewer and `rule_version` assigned?** Who approves logic changes?
8. **Are PASS/FAIL/UNKNOWN/NOT_APPLICABLE separated?** Pass rates not inflated by missing coverage?
9. **Does severity match real harm?** Considers affected groups, labels, permissions, and business impact?
10. **Do actions fit each checkpoint?** Reject/quarantine/warn/correct/hold avoid losing valid data?
11. **Is authorization checked independently?** Accurate data does not auto-grant read/edit/share?
12. **Is overcollection avoided?** No extra sensitive fields demanded just to hit completeness?
13. **Are source of truth and provenance managed?** No auto-fixing from latest timestamps alone?
14. **Are retries/out-of-order handled?** Idempotency, dedup, and versioned workflows?
15. **Is real SQL/API/pipeline enforcement present?** Not just documented rules or passive monitor dashboards?
16. **Are SQL/schema/side effects tested?** Bad data never leaks into caches/logs/events out of purpose?
17. **Are cross-tenant and field-level scopes tested?** Rules do not expose unauthorized records?
18. **Are quarantine/audits minimal?** Raw payloads avoided; permissions and retention limits set?
19. **Are corrections and downstream reconciliation covered?** Source fixes propagate properly without bad overwrites?
20. **Are retention/deletion/backups considered?** Expired data not arbitrarily restored by DQ tools?
21. **Do quality metrics use right denominators?** Track eligible, evaluated, unknown, no-data, and false positives?
22. **Are reviews triggered on schema, partner, reference, or purpose shifts?** Versioned tests and policies?
23. **Is there a clear exception path?** Reviewer, rationale, expiry, hard rules, and trails?
24. **Is quality verified for actual fitness for use, not vanity scores?** Does the result make users and systems more accurate?

**Data quality rules turn "data sufficiently accurate and trustworthy to use" into conditions with clear scope, measurement, accountability, actions, and history.** Under classification and minimization models, sound rules must be **fit for purpose, avoid forcing excess fields, minimize data in logs/quarantine, preserve provenance on corrections, and respect sharing rights, retention, and deletion**. Combining source validation, constraints, reconciliation, testing, and honest reporting of coverage/unknowns improves data quality without creating new privacy risks along the way.
