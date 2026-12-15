# Data quality ownership

In the **Accuracy and quality** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **data quality ownership** is the model defining **who holds ultimate accountability for the meaning, quality level, usage decisions, and discrepancy handling of each data asset**, while distinguishing who designs controls, who operates, who monitors, and who fixes root causes.

An enterprise may run hundreds of tables, thousands of fields, and numerous replication flows across apps, data warehouses, reports, AI services, logs, archives, and partners. When a delivery phone number is wrong, total revenue is double-counted, order statuses clash, or deleted profiles keep appearing in search indexes, a question harder than writing a SQL query to find bad rows is: **who holds authority to decide the right value, who is accountable for fixing the source, and who ensures consuming systems update?**

A **data owner** does not necessarily fix every value, write every validator, or administer the database directly. The owner's responsibility is **defining purposes and business-appropriate quality levels; deciding whether to accept or remediate risks; assigning execution roles; and demonstrating data is trustworthy enough for its intended purpose**. Data stewards, producers, engineering teams, custodians, consumers, and Security/Privacy leads all participate without overlapping vaguely.

In data protection, ownership matters especially because **accuracy** cannot be separated from **minimization**. Collecting ten extra fields "just in case for reconciliation" raises risk without improving quality; conversely, dropping a required evidential field without a substitute can make data inaccurate for mandatory purposes. Quality must be evaluated **fit-for-purpose** alongside classification, C/I/A, access scope, sharing, retention, deletion, and downstream copies.

> **Core principle:** Every critical asset and quality rule must have an **accountable decision maker**, **execution team**, **measurement criteria**, **action thresholds**, **escalation path**, and **closure evidence**. A dataset cannot be called "owned" merely because a department name sits in a catalog.

This article provides a role model, responsibilities across field/dataset/pipeline levels, SQL and Java/Spring Boot examples, YAML policies, measure–detect–remediate workflows, source-conflict cases, exercises, and checklists. Examples use simulated data and are not fixed legal mandates or static policies for any single company.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **data quality ownership** and distinguish ownership, stewardship, custody, production, and consumption.
2. Identify **accountability units**: data domains, data products, datasets, fields, rules, pipelines, and derived copies.
3. Describe key quality dimensions such as accuracy, completeness, validity, consistency, timeliness, uniqueness, integrity, and provenance.
4. Clarify who sets rules, confirms the **source of truth**, fixes at source, approves exceptions, and notifies downstream targets.
5. Build **RACI** matrices and escalation paths when multiple departments share a dataset.
6. Design **data quality SLIs/SLOs** with clear denominators, measurement windows, impacts, and owners.
7. Author **data contracts** spanning business rules, schemas, constraints, quality, classification, and lifecycle governance.
8. Separate technical validation from deciding **which business value is right**.
9. Organize detection, triage, quarantine, correction, reprocessing, and verification of fixed data.
10. Connect data quality with edit permissions, classification/C/I/A, purpose limitation, masking, logs, tests, backups, retention, and deletion.
11. Test data quality at both source and downstream without copying unnecessary plaintext.
12. Measure operational effectiveness through evidence rather than ownerless dashboard metrics.

## 2. Ownership is more than a name in a data catalog

A catalog might record:

~~~text
Asset: orders.delivery_contact
Owner: Operations Department
Status: Active
~~~

This fails to answer:

- Who decides valid format and semantics for `recipient_phone`?
- When a phone is unreachable, is the defect from the user, input system, or partner integration?
- When app `delivery_status` differs from warehouse data, which is authoritative?
- Who approves report freshness targets?
- Who approves editing historical data and notifying recipients?
- Can values change on a user's word alone, or is supporting verification required?
- Who handles impacts on data under legal holds or deletion requests?
- During off-hours incidents, who holds authority to pause an export?

A strong ownership model pairs **decision authority + monitoring duty + action paths + evidence**.

### 2.1. Governance vs. execution responsibilities

| Responsibility type | Question | Example |
|---|---|---|
| **Accountability** | Who holds final accountability for fit-for-purpose quality? | Orders data owner |
| **Definition** | Who defines "successfully delivered" and valid thresholds? | Owner partnering with domain SMEs/stewards |
| **Implementation** | Who writes validators/queries/tests and fixes pipelines? | Application/data engineering |
| **Operation** | Who runs jobs, monitors failures, traces lineage? | Custodian, SRE/data operations |
| **Correction authority** | Who may alter source values and with what evidence? | Business-approved workflow |
| **Consumption responsibility** | Who consumes data and reports untrustworthy inputs? | BI/finance/AI product owner |
| **Independent review** | Who reviews permissions, labels, obligations, safety, and privacy? | Security/Privacy/Legal within scope |

An engineer operating a database **lacks business authority** to unilaterally declare an amount should be 0 or an order is delivered.

## 3. Data owner, steward, custodian, producer, and consumer

### 3.1. Data owner

A data owner is typically a person or role granted **authority to decide meaning, usage purposes, risk, and quality standards** for a data domain or asset.

Owners must:

- Determine which data carries value and which purposes are approved.
- Select mandatory quality dimensions per use case.
- Sign off on business definitions and rules, e.g., what counts as "delivered."
- Define quality targets, alert thresholds, and violation actions.
- Assign stewards, technical owners, escalation paths, and remediation priorities.
- Approve changes to semantics/authoritative sources via proper governance.
- Assess impacts when permitting use of data below quality thresholds.
- Coordinate access permissions, sharing, and retention within authority.

Owners **are not automatically granted raw SQL UPDATE access on every column**; decision authority and technical operational privilege must stay separate.

### 3.2. Data steward

Data stewards maintain semantics and quality operationally:

- Data dictionaries, glossaries, schemas, and field descriptions.
- Field mappings between sources and consumers.
- Maintaining business rules, quality checks, and test cases.
- Triaging errors, verifying sources, preparing correction records.
- Tracking lineage, derived data, tickets, and decisions.
- Updating catalogs, SLAs/SLOs, usage guidance, and quality statuses.

Stewards can propose rule edits, yet high-impact business or compliance decisions remain under owner/approver authority.

### 3.3. Data custodian

Custodians handle **technical administration and protection of storage/processing flows**: databases, ingestion, backups, access controls, availability, retention jobs, and monitoring. Custodians enforce approved rules and supply evidence they run reliably.

### 3.4. Data producer

Producers are systems/teams generating or supplying values, e.g., Order API, CRM, data-entry UIs, or shipping partners. Producers apply schemas, validate where feasible, attach event times, versions, and provenance, and announce contract changes.

### 3.5. Data consumer

Consumers are teams/products using data: financial reporting, BI, support, ML feature pipelines. Consumers must define **fit-for-purpose quality needs**, never "standardizing" data by editing copies unilaterally without coordinating with source owners.

### 3.6. Security, Privacy, and Compliance

These teams review safeguards, permissions, impacts, and obligations in scope; they **do not automatically become owners of business truth** simply because data is labeled Confidential.

## 4. RACI model for data quality ownership

RACI separates **Responsible** (executes), **Accountable** (ultimately answerable), **Consulted** (advises), and **Informed** (notified). Each decision should have one clear A, or an escalation rule across multi-domain decisions.

| Activity | Business data owner | Steward | Producer engineer | Custodian/platform | Consumer owner | Security/Privacy |
|---|---|---|---|---|---|---|
| Define "successfully delivered" | A | R | C | I | C | I |
| Define required fields per use case | A | R | C | I | C | C |
| Set BI freshness threshold | A | R | C | C | C | I |
| Implement API validation | C | C | A/R | C | I | C |
| Operate quality checks/pipelines | C | C | R | A/R | I | C |
| Maintain glossary/data contracts | A | R | C | C | C | C |
| Investigate bad records | A | R | R | C | C | C when risk applies |
| Decide business value corrections | A | R | C | C | C | C if needed |
| Apply corrections and safe replays | C | C | R | A/R | I | C |
| Assess data fitness for model/report | C | C | C | I | A/R | C |
| Design data security controls | C | C | R | R | I | A/R per policy |
| Define privacy/legal obligations | C | C | I | I | C | A/R per authority |
| Accept bounded discrepancies | A by impact | R | C | C | C | C/co-approve when mandatory |

This table is a **discussion template**, not fixed legal delegation. Where technical A and business A differ, document **which decisions belong to whom** so neither assumes the other is responsible.

### 4.1. When one person wears multiple hats

Small teams may combine steward and operations engineer roles, yet must still **record approval authority**, change controls, evidence, and separation of duties for high-risk decisions.

### 4.2. A data owner is not a shared group mailbox

A mailbox like `data-team@example.test` works for intake, yet there must be **named accountable people, backups, response SLAs, and decision authority**. When an owner leaves or changes roles, execute handoff and permission reviews.

## 5. Ownership granularity: domain, dataset, field, pipeline, or data product?

Decisions require selecting the right ownership granularity.

| Unit | When fitting | Example |
|---|---|---|
| **Data domain** | Shared semantics across multiple assets | Order/Delivery domain |
| **Data product** | Exposes data contracts to consumers | Delivery performance dataset |
| **Dataset/table** | Collection with clear lifecycle and users | `orders`, `deliveries`, `support_tickets` |
| **Field/attribute** | Fields with distinct semantics, sensitivity, or sources of truth | `recipient_phone`, `delivered_at` |
| **Rule/SLI** | Rules validated by different specialists | `delivery_status_transition_valid` |
| **Pipeline/job** | Implementation and operational failure ownership | `order_to_warehouse_etl` |
| **Derived asset** | Output driving independent decisions | `daily_on_time_rate` |
| **Shared reference data** | Standard tables shared across domains | `shipping_region_codes` |

### 5.1. One data product can have multiple technical owners

For example, a delivery report joins order, delivery assignment, and refund data. One owner must own **output report semantics**, while each source owner retains authority over values in their domain. When rules diverge, establish cross-domain reconciliation and escalation paths.

### 5.2. Do sensitive fields need separate owners?

Avoid creating endless per-column owners. Assign **field stewards/specialists** inheriting the asset's accountable owner, except where business semantics or dedicated obligations diverge sharply. Systems must show who decides when a field fails.

### 5.3. Do not confuse technical lineage with accountability

Knowing a field came from Table X does not prove **who is accountable for accuracy** after pipeline transforms. Track both technical lineage and business accountability for outputs.

## 6. Quality is "fit-for-purpose," not one universal score

A value right for Task A may be unfit for Task B. District-level `delivery_region` suffices for capacity planning yet fails home delivery. Hourly updates fit daily BI yet fail live dispatch.

### 6.1. Common quality dimensions

| Dimension | Question | Rule example |
|---|---|---|
| **Accuracy** | Does data match reality/verified sources? | `delivered_at` matches valid delivery proof |
| **Completeness** | Is required info present for the purpose? | Every active shipment has a valid status |
| **Validity** | Does value satisfy domains/formats/rules? | `status` in approved enum |
| **Consistency** | Do systems contradict each other? | BI order total matches ledger post-reconciliation |
| **Timeliness/Freshness** | Is it fresh enough to use? | Status events reach downstream within threshold |
| **Uniqueness** | Are there improper business duplicates? | No two logical orders share an idempotency key |
| **Integrity** | Are links and constraints intact? | Delivery event references an existing order |
| **Provenance** | Are origin, timestamp, and transforms known? | `status` records source system and event reference |
| **Representativeness** | Does the dataset fit the target population? | Single-region sample cannot represent nationwide |
| **Interpretability** | Do consumers understand fields and units? | Currency of `amount`; which timezone? |

Dimensions vary across frameworks; **owners must publish concrete definitions** so dashboards do not mismeasure.

### 6.2. Accuracy is not validity

A validly formatted phone number can belong to someone else. A valid ISO 8601 timestamp can hold the wrong business time. A valid catalog region code may misidentify the real address.

### 6.3. Completeness does not mean empty fields are bugs

If a customer skipped optional "delivery notes", `null` is completely valid. **Avoiding unnecessary optional fields** beats coercing users just to inflate fake completeness percentages.

### 6.4. Quality scores do not replace per-dimension decisions

A dataset with 99.9% valid formats yet 2% wrong transfer amounts remains unusable for settlement. Owners must pick dimensions and thresholds by **decision impact**, never blind averages.

## 7. Sources of truth and authority to determine truth

Not every table is authoritative for every field. Data entered in CRM, updated in Order API, confirmed by carriers, and aggregated in BI can diverge due to lag or semantics.

### 7.1. Source of truth can be field-level

| Field | Hypothetical authoritative source | Decisive evidence |
|---|---|---|
| `order_total` | Approved transaction ledger/order pricing | Fee formulas and reconciliation |
| `delivery_status` | Delivery state machine/event source | Valid event transitions |
| `recipient_phone` | Contact verified for the shipment | Contact update workflow |
| `shipping_address` | Locked address for active shipment | Change history and confirmations |
| `refund_state` | Payment/refund provider + ledger reconciliation | Processing refs/proof and statuses |
| `delivery_region` | Derived from approved address mappings | Mapping/reference data version |
| `report_day` | Derived from `delivered_at` per timezone policy | Reporting day definition |

Illustrative table; owners must approve real sources and override rules.

### 7.2. Late data and source conflicts

An order system holding `IN_DELIVERY` while a partner just sent `DELIVERED` can reflect **normal lag**, not absolute corruption. Owners need freshness windows, event-time ordering, conflict resolution, and discrepancy logging rules.

### 7.3. Never apply "last write wins" unconditionally

Most recently written values are not automatically truest: events arrive late, retry out of order, or come from unauthorized sources. Enforce **source priority, event IDs, versions, verified evidence, and business transitions**.

### 7.4. Never auto-correct by majority vote

If two systems read 250,000 while one ledger reads 275,000, majority frequency does not prove 250,000 is right. Establish truth via business rules and evidence, not voting.

## 8. Data glossaries and semantic ownership

Many quality bugs stem not from wrong values, but from **two teams interpreting a field differently**.

For example, `delivery_date` could mean:

- Estimated delivery date.
- Date partner confirmed delivery.
- Date system ingested the event.
- Date in the data warehouse's timezone.
- Business date used in SLA reports.

Without a business definition, a non-null `DATE` column still corrupts reports.

### 8.1. Minimal glossary entry

~~~yaml
term_id: delivered_at
label: Successful delivery timestamp
definition: >
  Timestamp of the accepted successful delivery event
  under shipping workflow status rules.
data_type: timestamp_with_timezone
business_owner_role: delivery_data_owner
steward_role: delivery_data_steward
reference_source: approved_delivery_event_source
quality_rules:
  - valid_terminal_transition
  - consistent_with_delivery_event_time
  - not_before_order_creation_after_business_review
disallowed_interpretations:
  - event_ingested_at
  - promised_delivery_time
review_trigger:
  - change_in_delivery_event_semantics
  - new_carrier_integration
~~~

Illustrative example. Comparing against order creation must account for migrations, backfills, and timezones rather than imposing rigid blocks when valid exceptions exist.

### 8.2. Business terms differ from physical columns

One business term can map across multiple columns/tables. If a column renames while semantics stay identical, the business owner stays accountable; the technical owner updates mappings and versions.

### 8.3. Units, locales, and timezones

Common pitfalls: VND vs. dong/minor units, UTC vs. local time, country codes, decimal separators, date formats, Vietnamese Unicode normalization, international phone formats. Owners must establish canonical representations and conversion rules.

## 9. Data contracts: where owners turn expectations into constraints

A **data contract** documents producer commitments to consumers: schemas, semantics, validations, freshness, scope, evolution, and change handling.

Good contracts have two layers:

1. **Business contract:** meaning, purpose, correctness criteria, acceptance, and owners.
2. **Technical contract:** fields, types, nullability, enums, event versions, SLIs/checks, sinks, and backward compatibility.

### 9.1. What should contracts include?

- Asset ID/version and producer/service ownership.
- Data owner/steward/custodian/consumer representatives.
- Purpose, consumer use cases, and criticality.
- Classification labels/field tags and C/I/A.
- Field names, types, units, definitions, allowed nulls.
- Stable keys, idempotency, partition/window semantics.
- Quality rules and expected thresholds.
- Synthetic sample datasets and expected test results.
- Freshness/delivery semantics (event time vs. ingest time).
- Schema evolution, deprecation/notification.
- Failure modes: reject, quarantine, degrade, pause publication.
- Security/field access, sharing, retention, and deletion.
- Escalation contacts, remediation targets, versions, and review triggers.

### 9.2. Contracts go beyond OpenAPI/Avro/JSON Schema

Schemas check structure and formats yet miss **accuracy**. A valid timestamp could be ingestion time rather than delivery time. Business rules, evidential sources, and accountable owners are required.

### 9.3. When consumers ask for extra data

Never let producers dump entire customer profiles into events just because consumers "might need them." Consumers state purpose and minimal fields, data owners evaluate, Security/Privacy review obligations if needed, and contracts are versioned.

## 10. Data quality SLIs/SLOs: who sets targets and who measures?

A **Service Level Indicator (SLI)** here quantifies data product quality. A **Service Level Objective (SLO)** sets the target threshold over a defined window and dataset. Do not treat illustrative examples below as mandatory SLAs.

### 10.1. SLIs must specify denominators

Example completeness:

~~~text
mandatory_field_completeness =
    valid in-scope records with all required fields for use case
    ------------------------------------------------------------
    total valid records within measurement scope
~~~

Including policy-excluded records skews results. Measuring only survivors after dropping errors produces **artificially inflated** rates.

### 10.2. Accuracy requires a verification source

~~~text
verified_accuracy =
    values matching verified ground truth
    --------------------------------------
    values checked in a valid sample
~~~

Sampling plans must document method, representativeness, timing, margin of error, and **ground-truth** quality. Never measure accuracy by matching Database B if B merely copies bad data from A.

### 10.3. Freshness SLI

~~~text
data_freshness_lag =
    time data becomes available to consumer
    - business event occurrence time (per definition)

on_time_delivery_ratio =
    events arriving within approved freshness threshold
    ---------------------------------------------------
    observed and verified events in scope
~~~

Distinguish **event time**, **ingestion time**, **processing time**, and retry effects. When business event time is unknown, never substitute ingestion time as truth.

### 10.4. Criticality- and use-case-tiered SLOs

| Data use case | Illustrative SLI | SLO selection principle |
|---|---|---|
| Delivery dispatch | Event freshness | Matches tolerable operational latency |
| Reconciliation reports | Reconciliation discrepancy | Matches approved financial tolerances |
| Daily BI | Completion before reporting cutoff | Matches report closing schedule |
| CRM contacts | Verified contact accuracy sample | Matches verification workflow and staleness |
| ML feature pipelines | Feature completeness and distribution drift | Matches model requirements and wrong-decision risk |
| Audit/event evidence | Referential integrity and immutability | Matches actual evidentiary needs |

Owners set fit-for-purpose thresholds; engineering/custodians design measurement and operability; consumers confirm **thresholds meet usage needs**, never turning technical SLOs into legal guarantees.

## 11. Accountable quality rules

Every rule needs metadata:

~~~yaml
rule_id: DELIVERY-STATUS-TRANSITION-001
name: Delivery status follows valid transitions
owner_role: delivery_data_owner
steward_role: delivery_data_steward
technical_owner: delivery_api_team
scope: delivery_events
definition_version: "v2"
severity: high
inputs:
  - previous_status
  - next_status
  - event_type
  - event_time
assertion: approved_state_machine_transition
failure_handling:
  ingest_action: quarantine_or_reject_by_contract
  alert_route: delivery_data_quality_queue
  downstream_action: suppress_unverified_status_publication
evidence:
  raw_sensitive_payload_in_alert: false
  capture_rule_version: true
review_triggers:
  - new_carrier
  - new_delivery_state
  - state_machine_change
~~~

A rule with a name and metric still lacks ownership if **no one holds authority to grant exceptions or fix failures**.

### 11.1. Severity principles

A blank optional field may be acceptable; wrong settlement amounts or delivery statuses cause business harm. Rank severity by **impact and remediability**, not defective row percentage alone.

### 11.2. Rule fail: reject or quarantine?

- **Reject:** when data is insufficient for safe processing and producers can fix it.
- **Quarantine:** when evidence must be held under restricted access for valid investigation.
- **Warn + continue:** when defects affect no sensitive decisions and carry remediation deadlines.
- **Block publication:** when data could corrupt key reports or high-stakes decisions.
- **Manual review:** when truth cannot be determined automatically.

Options must be agreed by owners/consumers per impact type; never drop all defective rows by default, as that breaks completeness.

## 12. Data quality lifecycle: tracking accountability from source to use

Discrepancies can originate at multiple points.

~~~mermaid
flowchart LR
    A["Data collection / entry"] --> B["Producer validation"]
    B --> C["Source-of-truth store"]
    C --> D["ETL / events / APIs"]
    D --> E["Data product / serving"]
    E --> F["Consumer use and feedback"]
    F --> G["Quality incident / correction request"]
    G --> H["Business owner + steward triage"]
    H --> I["Authorized correction at source"]
    I --> J["Reprocess / reconcile downstream"]
    J --> K["Verify SLIs, outputs, and evidence"]
    K --> F
~~~

### 12.1. User-entered data

Do not blame users for every typo. Forms, validation, guidance, and integrations all contribute. Owners and product teams must improve **collection-point design**, not just build downstream cleanup jobs.

### 12.2. Data ingestion

Producers validate schemas and business invariants where feasible, attaching source provenance, event IDs, versions, and event times; consumers enforce contracts and handle unknown/malformed inputs safely.

### 12.3. ETL and transformations

Transforms can alter units, timezones, drop rows on incomplete joins, or strip sensitive context needed for records. Technical owners need unit/integration tests and lineage; output owners must prove semantic correctness.

### 12.4. Consumption

Consumers do not merely "read dashboards"; they confirm reliability criteria before acting, report defects, and never alter local copies in ways that break reconciliation.

## 13. Who is accountable when bugs happen downstream?

Defects can start at the source or mid-pipeline:

| Error origin | Who investigates first? | Who decides the fix? |
|---|---|---|
| User enters wrong phone | Product/support and steward | Owner per verification workflow |
| API accepts invalid status | Producer team | Business owner decides state rule; engineering fixes code |
| ETL converts UTC wrongly | Data engineering | Output owner confirms semantics; engineering fixes |
| BI join double-counts orders | Analytics engineering | Report owner sets calculation; engineering fixes |
| Partner sends late events | Integration owner + partner | Domain owner decides lateness/exceptions |
| Schema shifts before consumer updates | Producer/consumer technical owners | Data product owners align contracts |
| Deleted data remains in search index | Custodian/search owner | Privacy/Data owner reviews scope; engineering purges |
| AI infers wrong facts from right source | AI product owner | Product owner sets validation and usage limits |

### 13.1. Do not bounce tickets across teams

Assign an **incident coordinator/triage owner** accountable for driving resolution until root-cause owners take over; component teams collaborate around them. While root cause remains open, someone remains accountable for **safe containment and consumer notice**.

### 13.2. Every copy has a technical owner and lineage

A wrong warehouse field is not automatically the producer's fault; a transformer may have caused it. Catalogs must name **output-layer owners** and who verifies source correlation.

### 13.3. Never patch copies to "pretty up dashboards" while ignoring sources

An analyst editing a local CSV is not governed correction. When manual report adjustments are unavoidable, log the adjustment, approver, evidence source, scope, and reconciliation path back to the source of truth.

## 14. Detect → triage → correct → verify workflow

A quality governance workflow can follow:

~~~mermaid
flowchart TD
    A["Quality rule / consumer reports issue"] --> B["Open issue with asset, field, scope, evidence ref"]
    B --> C["Triage: owner + steward + technical"]
    C --> D{"Risk of misusing bad data?"}
    D -->|Yes| E["Block or label output as not fit-for-use"]
    D -->|No| F["Continue with monitored exception if approved"]
    E --> G["Identify source, transforms, and affected copies"]
    F --> G
    G --> H["Determine authoritative correction"]
    H --> I["Approve and apply in controlled workflow"]
    I --> J["Replay / backfill / notify consumers"]
    J --> K["Re-check quality and business invariants"]
    K --> L{"Verified?"}
    L -->|No| G
    L -->|Yes| M["Close with root cause, evidence, and preventive action"]
~~~

### 14.1. Minimum triage questions

- Asset/field/rule/version and affected record count?
- Time window, environment, and consumers?
- Personal/Restricted data involved; does evidence need extra protection?
- Defect from input, source, transform, merge, caching, or report semantics?
- Should publishing pause, outputs hide, or manual review trigger?
- Who may fix, and what defines "verified correct"?
- Were copies published, exported, or sent to partners?
- Remediation/notification SLA and current status?

### 14.2. Corrections require evidence

Never change birth dates or payment statuses solely because a user sent a chat message. Depending on the field, require verification workflows, documents, or authoritative source events. Holding technical SQL `UPDATE` rights does not make a business edit valid.

### 14.3. Backfills carry fresh risks

Reprocessing months of data requires checks on tenants, purposes, permissions, load, duplicates, idempotency, logs, and deleted data. **Never replay records no longer permitted for processing** merely to rerun a pipeline.

## 15. Defining "right" when sources disagree

### 15.1. Delivery status example

Source A: `IN_DELIVERY` at 09:15.
Source B: `DELIVERED` at 09:14, yet event reached warehouse at 09:30.
Source C: `PENDING` due to replica lag.

Systems cannot mechanically pick "latest arriving value." Owners need state machines, event times, source priorities, cancel/return logic, and correction rules.

### 15.2. Conflict resolution rules

1. Identify field and business scenario.
2. Fetch fitting sources/provenance **per permissions**.
3. Assess quality and authority of each source.
4. Check event ordering, versions, timestamp semantics, and idempotency.
5. Decide immediate resolution vs. manual review.
6. Persist outcome at authoritative source with rationale and verified actor.
7. Emit minimal correction notices to consumers.
8. Re-verify reports, caches, indexes, and lifecycle duties.

### 15.3. Do not over-retain data "for proof"

Keep only provenance, record references, and evidence required by policy. Never dump full customer profiles into unprotected tickets to settle disputes.

## 16. Measuring completeness, validity, and uniqueness

Organizations need explicit rules and accurate denominators.

### 16.1. Required-field completeness

~~~text
completeness(required_field, scope) =
    count(scope records meeting required-field presence condition)
    ---------------------------------------------------------------
    count(all eligible scope records)
~~~

Optional fields must not count as missing. Fields omitted via **purpose minimization** reflect right behavior, not missing quality.

### 16.2. Validity

~~~text
validity_ratio =
    count(values passing approved validation rules)
    ------------------------------------------------
    count(values evaluated under those rules)
~~~

Rules cover enums, ranges, state transitions, formats, and referential links; valid formats do not prove accuracy.

### 16.3. Uniqueness

~~~text
duplicate_rate =
    count(logical duplicate groups or affected records)
    ----------------------------------------------------
    defined population for that measure
~~~

Specify **group count vs. record count**, keys, and legitimate repetitions. Two distinct payments may share amounts/times without being duplicates.

### 16.4. Never "boost" metrics by dropping errors

If pipelines silently drop invalid records and check only survivors, completeness/validity hits a fake 100%. Track **input counts, rejected/quarantined counts, published counts, and reasons**.

## 17. Accuracy, reliability, and reference sources

Accuracy is hardest to measure without direct ground truth.

### 17.1. Types of reference sources

| Source | Useful for | Limitations |
|---|---|---|
| Verified business evidence | Reconciling statuses/transactions | May arrive late or incomplete |
| Subject verification | Updating contacts/addresses | Requires authenticating requester |
| Authoritative ledger | Money, refunds, settlements | Must handle pending/reversals |
| Shipping partners | Delivery events | Carry own latency and quality variance |
| Manual audit samples | Estimating accuracy | Subject to sampling bias |
| Internal consistency rules | Spotting contradictions | Two systems can share the same error |
| Synthetic/simulated data | Testing rules and corner cases | Does not prove production accuracy |

### 17.2. Confidence is not ground truth

A model reporting 0.99 confidence for an extracted address can still be wrong. Never treat ML scores as legal/business proof; apply review and verification proportional to impact.

### 17.3. Accountable sampling

Owners approve target population, cadence, sampling method, sample size, and failure thresholds. Measuring quality only on easily accessible records misses edge populations.

## 18. Ownership of duplicates, entity resolution, and merges

Duplicates are not merely two rows sharing an email. People change emails; families share phone numbers; order codes can be wrongly reused; simultaneous transactions may still be separate.

### 18.1. Merge rules require business approval

- What defines **the same entity**?
- What confidence justifies automatic merging?
- Which source wins per field?
- Can bad merges be split afterward?
- Will personal/sensitive data link more broadly than before?
- Do consent/purpose/retention histories differ across merged records?
- Which consumers need correction/retraction notices?
- Who approves bulk merges?

### 18.2. Guard against false merges

Wrongly merging two people leaks info, breaks decisions, corrupts invoices, or triggers wrong deletions. A "cleanup job" must never merge solely on matching names and last four phone digits.

### 18.3. Guard against false splits

Two records for one person left unmerged skew customer counts and break data-subject request fulfillment. Balance trade-offs per domain and control linkability.

## 19. Timeliness, event ordering, and freshness ownership

Events can hold accurate content yet arrive too late for the task.

### 19.1. Distinguishing timestamps

| Timestamp | Meaning |
|---|---|
| **Event time** | When the business event occurred |
| **Ingestion time** | When the system received the data |
| **Processing time** | When the processor handled it |
| **Availability time** | When consumers could read it |
| **Correction time** | When values were fixed post-verification |
| **Business effective time** | When business rules consider the change effective |

BI teams may need complete data by 08:00 daily, while dispatch needs near-real-time statuses. Distinct SLOs require matching use-case owners.

### 19.2. Late events are not always bad data

Partners may emit delayed events due to network lags. Owners and technical owners need watermarks/lateness policies, backfills, and verified corrections rather than silently dropping events and reporting "100% success."

### 19.3. Partner SLAs

When providers act as producers, data contracts should specify field semantics, delivery windows, schema changes, escalations, and correction channels. Still, internal teams cannot fix all partner bugs directly; someone internally must remain accountable for **managing consumer impact**.

## 20. Impacts of classification and C/I/A on quality

Data quality and security intersect repeatedly:

- **Confidentiality:** does accuracy checking really need raw contacts? Can small scoped samples and authorized reviewers suffice?
- **Integrity:** if a value is wrongly edited, which reports or decisions break?
- **Availability:** if quality checks fail, do essential workflows halt?
- **Obligation tags:** which data needs verification of processing conditions, corrections, or separate retention?
- **Label inheritance:** do test copies, quarantine buckets, or evidence retain sensitive info?

### 20.1. Edit authority does not follow read permissions

An analyst spotting a wrong value cannot unilaterally `UPDATE` transaction tables. Owners need approval-backed correction workflows; custodians execute per permissions and audits. Conversely, DB admins with technical write access lack authority to decide right financial numbers.

### 20.2. Quarantine can raise risk

Quarantines holding raw invalid records for debugging can become **Restricted copies** in weakly monitored stores. Limit records/fields, encrypt where fitting, restrict access, enforce TTLs, audit, delete, and keep full payloads out of tickets.

### 20.3. Masked data may or may not suffice

If support checks last four phone digits, masked views suffice. If a driver must call the recipient, plaintext is needed **for that assigned shipment only**. Using accurate data at the wrong granularity is a design flaw, not grounds to open whole stores.

## 21. Data quality and data minimization: an imaginary conflict

People often say: "To make data accurate, collect as many fields as possible." That is not always true.

### 21.1. Collect less, aligned with purpose

Computing on-time delivery rates typically needs promised time, completion time, and valid status—not full customer profiles, phones, or free-text notes. Extra fields increase join errors, typos, and linkage risks.

### 21.2. Do not strip valid evidence

Confirming transactions or reconciling ledgers may require evidence to verify accuracy. The answer is not blindly deleting all documents, but **storing needed data in tightly controlled vaults with clear retention**, while analytics/portals see minimal projections.

### 21.3. "No value" is sometimes the accurate info

When info is optional per purpose, `null` is not automatically an error. Owners should distinguish:

- Not applicable.
- Not provided.
- Unknown.
- Withheld/masked from display.
- Missing required data.
- No longer retained per policy (deleted/expired).

Collapsing all of these into empty strings or fake values to hit 100% completeness corrupts both data and privacy.

## 22. Accuracy, corrections, and individual rights

In activities involving personal data, quality reviews must account for **individuals reporting inaccuracies and submitting requests handled under applicable conditions**.

### 22.1. Correction requests differ from ad-hoc edits

A request saying "my address is wrong" needs:

1. Appropriate verification of the requester.
2. Identifying the profile and requested field.
3. Checking source of truth, evidence, and order states.
4. Clarifying whether the fix affects active deliveries or future profile use.
5. Authorized sign-off or reasoned explanation per process.
6. Updating source, minimal auditing, and notifying needed consumers.
7. Checking whether issued copies can be updated/recalled.
8. Tracking impacts on retention/deletion and backup restores.

### 22.2. Valid history may need separate preservation

An old address used on a completed shipment remains proof of past fulfillment even after the current address changes. Never overwrite all history with new values. Owners must define **current vs. historical truth**, permissions, retention, and display per purpose.

### 22.3. Never expose profiles via correction permissions

An edit API must never return anyone's records merely because an email was submitted. Enforce identity/record authorization and separate READ/UPDATE/EXPORT permissions.

## 23. Data quality ownership and retention/deletion

Wrong data need not always be deleted instantly; accurate data need not be kept forever. **Quality and lifecycle are two distinct decisions.**

| Scenario | Quality ownership question | Lifecycle governance question |
|---|---|---|
| Outdated customer phone | Which number is verified for active tasks? | Does historical retention purpose remain? |
| Mistyped invoice | Is there adjustment and reconciliation proof? | How long must original/adjusted records remain? |
| Logs hold personal data | Are payloads needed for investigation? | What are TTLs and downstream copy rules? |
| Customer deletion processed | Which non-identifying references stay valid? | Are holds/exceptions active; how far did deletion reach? |
| Old backups hold deleted records | How to prevent stale resurrection? | Rotation, restore revalidation, deletion state |
| Masked test dataset | Does it preserve properties needed to test? | When do mapping tables, snapshots, CI artifacts expire? |

### 23.1. Do not conflate edits and deletions

Updates can create new versions while keeping valid history. Deletions may require removing data from sources and downstream within applicable scope. **Never replace deletion with `SET field = '******'` and claim original data is gone.**

### 23.2. Using expired data as ground truth is wrong

If a contact record expired or was validly deleted/updated, quality jobs must never reopen old backups to "restore right values." Owners coordinate with privacy/retention rules; **quality improvement is never license to override deletion states**.

### 23.3. Minimal quality status can persist

Metadata like "correction request received and completed at X" may be needed without retaining deleted raw values. Quality evidence is itself data carrying lifecycles, permissions, and sensitivity.

## 24. Lineage and accountability for downstream corrections

Values flow from Order API through event buses, ETL, warehouses, BI, search indexes, and exports. Fixing one source row **does not justify closing the ticket**.

~~~mermaid
flowchart LR
    A["Order source / owner"] --> B["Event stream"]
    A --> C["Support API cache"]
    B --> D["Warehouse / BI"]
    B --> E["Search index"]
    D --> F["Periodic reports"]
    D --> G["Approved exports"]
    A --> H["Backup / archive"]
    I["Correction decision"] --> A
    I --> J["Lineage-based impact and reconciliation"]
    J --> C
    J --> D
    J --> E
    J --> F
    J --> G
    J --> K["Verify retention / deletion state"]
~~~

### 24.1. Correction contract

A correction event can include:

~~~json
{
  "event_type": "ORDER_STATUS_CORRECTED",
  "event_ref": "EVT-QUALITY-2048",
  "order_ref": "ORD-2048",
  "field": "delivery_status",
  "new_status": "DELIVERED",
  "business_effective_at": "2026-11-30T08:00:00Z",
  "correction_reason_code": "VERIFIED_CARRIER_EVENT",
  "source_version": 14,
  "policy_version": "quality-contract-v2"
}
~~~

Simulated payload; even `order_ref` can link to individuals, requiring permissions, scope, and retention. Never broadcast raw phones, addresses, full evidence, or sensitive old/new snapshots just to sync statuses.

### 24.2. Derived assets have their own owners

Source owners decide right business values; output owners decide **how to recompute reports**, cutoffs, which recipients need updates, and whether prior publications need errata instead of silent overwrites.

### 24.3. Replays and idempotency

Correction events may deliver multiple times; consumers must prevent double-counting or stale-version overwrites. Where records were deleted or barred from processing, replays must respect **active deletion/retention states**.

### 24.4. Never promise absolute control over every copy

Downloaded and externally sent files are hard to recall. Quality owners must document which targets auto-sync, which require recipient notices, and which bounds remain unverified.

## 25. Data quality incidents: who is on-call, who decides, and when to block usage?

A data defect escalates to an incident when impacting key decisions, large scale, sensitive data, or erroneous external releases.

### 25.1. Reference workflow

1. **Detect:** quality monitors, consumer reports, reconciliations, or correlated incidents.
2. **Record:** asset ID, rule, scope, timestamp, affected population, impact signals.
3. **Assign coordinator:** one owner driving to closure so nothing falls between teams.
4. **Contain:** consider pausing publishes/exports, flagging not-fit-for-use, or restricting workflows.
5. **Investigate:** producers, transforms, sources of truth, versions, error paths, lineage.
6. **Business decision:** owner confirms right criteria and correction path or conditional exception.
7. **Implement:** technical owner applies patches, backfills/replays within approved scope.
8. **Verify:** rerun checks, reconcile downstream, confirm no superfluous data leaked to logs/backups.
9. **Communicate:** notify consumers and affected recipients proportionally.
10. **Prevent recurrence:** fix collection, validation, contracts, CI tests, and SLOs.

### 25.2. Impact-based severity, not just row counts

| Impact type | Example | Response |
|---|---|---|
| High integrity impact | Wrong totals, wrong recipients | Consider blocking risky actions, immediate escalation |
| Large numerical skew | Many orders double-counted | Block reports/publications and reconcile |
| Daily dashboard freshness lag | Delayed data not driving live ops | Warn, tag stale, fix per SLO |
| Wrong metadata definitions | Unclear measurement units | Fix glossary and align consumers proportionally |
| Privacy impact | Two customer profiles wrongly merged | Integrate privacy/security incident assessment |
| Partner sends bad data | Events fail contract | Quarantine, engage producer, contain downstream impact |

### 25.3. Quality incidents can be security/privacy incidents

If profiles merge wrongly and users view someone else's data, that is not just a uniqueness bug. Trigger appropriate security/privacy workflows; **data quality owners cannot unilaterally waive notifications or compliance duties**.

### 25.4. Make "quarantine" states visible to consumers

While under investigation, dashboards must not still claim "100% accurate" or serve results normally. Publish quality state alongside timestamp, scope, and usage restrictions without exposing sensitive details in public notices.

## 26. Exception authority and "fit-for-use"

Sometimes data misses a quality SLO yet remains usable for a limited purpose. Exceptions must be transparent:

~~~text
Exception decision:
  Asset: delivery_daily_summary
  Affected scope: approved reporting date
  Failed rule: freshness_slo
  Impact: latest status may be delayed by up to 60 minutes
  Permitted use: internal preliminary operational trend
  Prohibited use: final settlement and external publication
  Approver: accountable business/report owner
  Expiry: next successful reconciliation or fixed review date
  Notification: approved internal consumers
  Evidence: quality incident reference
~~~

### 26.1. One person cannot "accept away" mandatory obligations

If a quality failure renders data insufficient for legal/contractual duties or creates unacceptable risks, owners must remediate, pause, or escalate appropriately. "Risk acceptance" applies only within **the owner's delegated authority**.

### 26.2. Purpose-specific decisions

A stale report may work for trend monitoring yet fail final period settlement. Document explicit allowed/disallowed uses rather than declaring a blanket "GREEN" quality badge.

### 26.3. Expired exceptions must be resolved

Temporary approvals never become permanent policy automatically. Enforce expiration dates, owners, overdue alerts, and closure verification.

## 27. Catalog metadata for ownership and quality

A data catalog can hold metadata serving both business and engineering:

~~~yaml
asset_id: orders.delivery_contact
asset_version: "v3"
data_domain: order_delivery
description: Contact and status data for authorized delivery workflows

ownership:
  accountable_owner_role: order_data_owner
  steward_role: order_data_steward
  producer_team: order_api
  technical_custodian_team: order_platform
  consumer_groups:
    - support_portal
    - assigned_delivery_operations
    - approved_operations_reporting
  escalation_route: order_quality_review_queue
  owner_review_due: according_to_governance_policy

business_semantics:
  canonical_status_source: approved_delivery_event_state
  business_time_zone: specified_by_contract
  glossary_version: "delivery-glossary-v2"

classification:
  source_label: CONFIDENTIAL
  field_tags:
    recipient_phone:
      - contact_personal_data_candidate
    shipping_address:
      - location_personal_data_candidate
  cia_review_ref: approved_impact_assessment_ref
  obligation_review_ref: approved_scope_specific_review

quality:
  rules:
    - id: DELIVERY-STATUS-TRANSITION-001
      owner_role: order_data_owner
      technical_owner: delivery_api
      severity: high
    - id: CONTACT-FORMAT-002
      owner_role: order_data_owner
      technical_owner: order_api
      severity: moderate
  consumer_slo_policy_ref: approved_delivery_quality_slos
  metrics_dashboard_ref: controlled_quality_metrics
  exception_policy_ref: approved_quality_exception_flow

lineage:
  known_outputs:
    - support_order_masked_view
    - delivery_workflow_scoped_view
    - delivery_daily_summary
    - search_order_index

lifecycle:
  purpose_policy_ref: approved_order_processing_purposes
  retention_policy_ref: approved_order_retention
  deletion_workflow_ref: approved_order_deletion
  backup_restore_revalidation: required

change_triggers:
  - source_schema_change
  - business_definition_change
  - new_consumer_or_purpose
  - label_or_obligation_change
  - new_carrier_integration
  - retained_copy_or_restore_change
~~~

Never put passwords, real phone numbers, or customer records into catalogs. Field tags are signals needing evaluation; never deduce all obligations solely from column names.

### 27.1. Owners can be roles yet need real people on duty

Catalogs may reference roles instead of individuals to survive staff turnover. Still, maintain **resolution to real accountable people**, backups, on-call rotations, and escalations.

### 27.2. Quality state must bind to timestamp and version

Yesterday's PASSED status does not guarantee today's dataset after schema changes or backfills. Record `measured_at`, quality rule version, asset version, evaluation scope, and outcome.

## 28. SQL: checking quality without copying unneeded payloads

The SQL examples below use hypothetical order tables. Real queries must match target engines/schemas and pass permission, cost, and tenant-scope reviews before production use.

### 28.1. Required-field completeness

~~~sql
SELECT
    COUNT(*) AS eligible_orders,
    SUM(
        CASE WHEN status IS NOT NULL THEN 1 ELSE 0 END
    ) AS present_status,
    SUM(
        CASE WHEN status IS NULL THEN 1 ELSE 0 END
    ) AS missing_status
FROM approved_orders_quality_view
WHERE merchant_id = :verified_merchant_id
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

Views/queries must stay scoped. Never log full addresses or phone numbers just to count nulls.

### 28.2. Detecting out-of-catalog statuses

~~~sql
SELECT
    status,
    COUNT(*) AS affected_rows
FROM approved_orders_quality_view
WHERE merchant_id = :verified_merchant_id
  AND created_at >= :from_time
  AND created_at < :to_time
  AND (
      status IS NULL
      OR status NOT IN (
          'CREATED',
          'READY_FOR_DELIVERY',
          'IN_DELIVERY',
          'DELIVERED',
          'CANCELLED'
      )
  )
GROUP BY status;
~~~

Nulls and allowed enums may vary by version; compare against authoritative enums rather than hardcoding and forgetting updates. If `status` could contain sensitive free text, return **only error categories** instead of grouping raw values.

### 28.3. Semantic-key duplicates

~~~sql
SELECT
    tenant_id,
    external_order_ref,
    COUNT(*) AS row_count
FROM approved_orders_quality_view
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY
    tenant_id,
    external_order_ref
HAVING COUNT(*) > 1;
~~~

Assumes `external_order_ref` must be unique per tenant and window. If keys can be validly reused, this yields false positives; owners must define **logical identity**.

### 28.4. Catching join row multiplication

A revenue report can double-count `order_total` when joining `orders` with `order_items`. Check grain:

~~~sql
-- Illustrates avoiding summing order-level amounts repeatedly.
WITH eligible_orders AS (
    SELECT order_id, order_total
    FROM approved_orders_quality_view
    WHERE merchant_id = :verified_merchant_id
      AND created_at >= :from_time
      AND created_at < :to_time
)
SELECT
    COUNT(*) AS order_count,
    SUM(order_total) AS total_value
FROM eligible_orders;
~~~

If business rules require item-level reconciliation, compute at item grain; never rely on `DISTINCT` as a universal duplicate cure since it can drop genuine transactions.

### 28.5. Store quality outcomes, not every failing row

An SLI job should emit:

~~~json
{
  "asset_ref": "orders.delivery_contact",
  "rule_ref": "DELIVERY-STATUS-VALIDITY-001",
  "window_ref": "2026-11-30",
  "eligible_count": 100000,
  "failed_count": 14,
  "evaluation_version": "v2",
  "quality_state": "REVIEW_REQUIRED"
}
~~~

Figures are hypothetical, not real data. When specific records need fixing, provide a **separate investigation workflow** with minimal permissions and evidence scope.

## 29. Java/Spring Boot: quality validation at business boundaries

A good principle is **validating what can be verified at intake**, without assuming regex can decide all accuracy rules.

Example:

~~~java
import java.time.Instant;
import java.util.Set;

public final class DeliveryStatusQualityRule {
    private static final Set<String> KNOWN_STATUSES = Set.of(
        "CREATED",
        "READY_FOR_DELIVERY",
        "IN_DELIVERY",
        "DELIVERED",
        "CANCELLED"
    );

    public enum FailureCode {
        NONE,
        UNKNOWN_STATUS,
        MISSING_EVENT_TIME,
        INVALID_TRANSITION
    }

    public record EventInput(
        String orderRef,
        String previousStatus,
        String nextStatus,
        Instant businessEventTime
    ) {}

    public record ValidationResult(
        boolean valid,
        FailureCode failureCode
    ) {}

    public ValidationResult validate(EventInput event) {
        if (!KNOWN_STATUSES.contains(event.nextStatus())) {
            return new ValidationResult(
                false,
                FailureCode.UNKNOWN_STATUS
            );
        }

        if (event.businessEventTime() == null) {
            return new ValidationResult(
                false,
                FailureCode.MISSING_EVENT_TIME
            );
        }

        // Transitions must come from an approved versioned
        // business state machine in the real implementation.
        if (!isAllowedTransition(
                event.previousStatus(),
                event.nextStatus())) {
            return new ValidationResult(
                false,
                FailureCode.INVALID_TRANSITION
            );
        }

        return new ValidationResult(true, FailureCode.NONE);
    }

    private boolean isAllowedTransition(
            String from,
            String to) {
        if ("CREATED".equals(from)) {
            return "READY_FOR_DELIVERY".equals(to)
                || "CANCELLED".equals(to);
        }
        // Demo intentionally rejects transitions not modeled here.
        // Real rules need a complete domain-approved matrix.
        return false;
    }
}
~~~

### 29.1. Illustrative code rules are not business truth

Real state machines handle returns, failed deliveries, carrier handoffs, reorders, and migrations. Owners must approve complete transitions and versions; **never let toy learning examples block valid operations**.

### 29.2. Why does ValidationResult return an enum?

Codes like `UNKNOWN_STATUS` or `INVALID_TRANSITION` aid diagnostics without logging raw orders, phones, or addresses. When record investigation is needed, use role-authorized event references.

### 29.3. Never silently alter data in setters

A service spotting bad phone formatting does not hold authority to guess a new number. Format normalization (e.g., trimming/country-code canonicalization) must obey versioned rules; changing contact details requires verified sources and edit rights.

### 29.4. Separate input validation from business-truth verification

Input validators check enums/types/ranges. Business reconciliation verifies real event existence, evidence-backed states, and downstream consistency. Both belong under quality ownership yet cannot replace each other.

## 30. Orchestration pseudocode: detect, assign accountability, and close issues

~~~text
function evaluateQuality(assetRef, ruleRef, window):
    asset = catalog.loadCurrentAsset(assetRef)
    rule = qualityRegistry.loadApprovedRule(ruleRef)

    if asset.ownerUnknown() or rule.ownerUnknown():
        return ESCALATE_GOVERNANCE_GAP

    authorizedScope = policy.resolveQualityEvaluationScope(
        asset, rule, window
    )

    result = qualityEngine.evaluateAggregatedMetrics(
        asset=asset,
        rule=rule,
        scope=authorizedScope,
        emitRawRows=false
    )

    recordMetricsOnly(
        assetRef, ruleRef, window, result,
        asset.version, rule.version
    )

    if result.meetsApprovedSlo():
        return QUALITY_PASSED

    issue = issueTracker.createOrUpdate({
        assetRef: assetRef,
        ruleRef: ruleRef,
        measurement: result.safeMetrics,
        ownerRole: asset.accountableOwner,
        stewardRole: asset.steward,
        technicalOwner: rule.technicalOwner,
        impactedConsumers: lineage.findAuthorizedConsumers(assetRef),
        state: TRIAGE_REQUIRED
    })

    if rule.requiresPublicationHold(result):
        publisher.holdApprovedOutputScope(assetRef, window)

    notifyAuthorizedOwners(issue.reference)
    return QUALITY_REVIEW_REQUIRED


function closeQualityIssue(issueRef, correctionRef):
    issue = issueTracker.load(issueRef)
    correction = correctionStore.loadApproved(correctionRef)

    assert correction.authorizedFor(issue.assetRef)
    assert correction.businessEvidenceVerified()
    assert correction.respectsDeletionAndRetentionState()

    applyCorrectionAtAuthoritativeSource(correction)
    downstream = lineage.reconcileAffectedOutputs(issue.scope)

    assert downstream.allRequiredRechecksPassed()
    assert noUnauthorizedRawDataCopiesCreated()

    issueTracker.closeWithEvidenceReferences(
        issueRef, correctionRef, downstream.safeSummary
    )
    return VERIFIED_CLOSED
~~~

Pseudocode models the workflow; real implementations require transaction/consistency handling, idempotency, partial failures, async acks, retries, permissions, log safety, version conflicts, and handling downstream targets that cannot auto-update.

## 31. Quality monitoring and observability access

Quality requires continuous monitoring, yet observability must not become a secondary sensitive data channel.

### 31.1. What should quality telemetry record?

- Asset/rule references, versions, and measurement windows.
- Eligible counts, failed counts, rejected/quarantined counts.
- Summary distributions checked for re-identification risk.
- Freshness lag/p95/p99 per fitting use case.
- Rule failure counts, open/closed incidents, exception expirations.
- Source/pipeline states, watermarks, replay/reconciliation statuses.
- Escalation routes, owners, consumer impact categories.

Never log raw phones, addresses, customer notes, payment tokens, or full failing records into logs/traces/Slack tickets by default.

### 31.2. SLO dashboards should not expose raw evidence

Five Restricted records failing does not mean emailing all five records to a broad channel. Show failure counts and references; authorized reviewers open scoped case workspaces for needed evidence.

### 31.3. Alert fatigue and ownership

Alerts routed to broad groups lacking runbooks/owners remain unowned. Alerts need **actionable severity, on-call owners, escalation, right-sized suppression rules, and rule links**.

### 31.4. Metric cardinality

Never use customer IDs, emails, or order IDs as time-series metric labels needlessly; it creates searchable copies, high cardinality, and linkability risk. Use aggregates and governed opaque references.

## 32. Data quality across internal and partner sharing boundaries

A data product serving multiple consumers needs **per-purpose** quality contracts, not a single "Certified" badge.

### 32.1. Same source, different SLOs

Weekly forecast reports tolerate lag; fraud-prevention systems need near-real-time updates and high accuracy on key fields. Owners should set **SLIs/SLOs per consumer class**, avoiding forcing identical targets or watering down shared bars just for pretty dashboards.

### 32.2. Share quality status without sharing raw data

Producers can publish contract versions, quality states, freshness timestamps, affected aggregate counts, and remediation ETAs without sending full customer profiles just to tell consumers data is stale.

### 32.3. Partner provenance

Partners send data via APIs/files; track producer identity, verification, contracts, schemas, reliability, retries, deduplication, protection duties, and error reporting. "File received successfully" does not equal **business-accurate data**.

### 32.4. Write authority differs from read authority

Partners supplying delivery events cannot arbitrarily `UPDATE` core order records. Events pass validation, source priority, and idempotency; high-impact corrections need review.

## 33. Tests and test data from a quality owner's perspective

Quality testing needs **rule-representative datasets**, not production personal data.

### 33.1. Key test cases

| Case | Expectation |
|---|---|
| Status in valid enum | Passes validation |
| Unknown status | Rejected/quarantined per contract |
| Null in optional field | Not counted as completeness failure |
| Null in purpose-required field | Quality failure recorded |
| Two events sharing event ID | Idempotent, no duplication |
| Two orders sharing amount/time | Not assumed duplicate |
| Late yet valid event | Handled per lateness/reconciliation |
| Out-of-order event | Never overwrites via blind last-write-wins |
| Sources A and B conflict | Escalated/resolved per source priority |
| Inconsistent timezone conversions | Tests report day boundaries |
| JOIN increases row count | Detects grain mismatch |
| Source data corrected | Downstream reprocessed/notified |
| Correction replayed repeatedly | No double-counted results |
| Lawfully deleted record | Not resurrected by replays |
| Source label elevated | Quarantine/evidence/shares re-reviewed |
| New field added to schema | Contract/tests require review |
| Consumer seeks out-of-purpose field | Not auto-shared |
| Pipeline fails and logs exceptions | Zero raw real data dumped |
| Quality service unavailable | Does not auto-mark all data PASS |
| Role lacks edit permissions | Cannot `UPDATE` data |
| Repair tool tries cross-tenant edit | Denied by record scope |
| Data mart holds aggregates only | No out-of-scope raw contacts released |
| Old backup restored | Reapplies deletions/retention and quality versions |
| SLO met yet critical transactions wrong | Impact-based severity triggers handling |
| Raw partner export defective | Scoped correction/notification plan triggered |

### 33.2. Using synthetic data

Generate dummy order codes, boundary timestamps, malformed JSON, nulls, duplicates, Unicode/locale edge cases, multiple tenants, and sample free text. Never copy production customer datasets just to test rules—especially into CI artifacts.

### 33.3. Approved test oracles

A rule like "`delivered_at` never precedes `created_at`" can have exceptions from migrations/timezones. Test oracles must reflect **approved business semantics**, not developer-invented assumptions.

### 33.4. Negative and positive tests

- Negative: defective records never silently drive high-risk decisions.
- Positive: valid data flows cleanly without overly strict validators blocking it.
- Recovery: corrections apply and consumers see right results.
- Privacy: sensitive data never leaks through issues/tickets/logs.

## 34. Data quality ownership for AI/ML and analytics

Predictive models and RAG add new data layers: features, embeddings, training snapshots, retrieved context, annotations, and model outputs.

### 34.1. Who owns model data quality?

- **Source owner:** meaning, origin, and quality of source attributes.
- **Feature/data product owner:** transforms, versions, completeness, freshness, and quality gates.
- **ML product owner:** task quality bar, error impact, data representativeness.
- **Security/Privacy:** permissions, purposes, sharing, logs/providers/retention.
- **Human reviewers (where present):** check sensitive outputs per workflows.

### 34.2. Errors from mapping and label leakage

Features break from wrong person joins, future info leaking into training, unrepresentative samples, bad timestamps, or stale sources. Never blame everything on "model quality"; inspect lineage and data contracts.

### 34.3. RAG has document-level quality

Retrieval items may index cleanly yet come from expired documents or conflicting versions. Maintain version metadata, validity/expiration, document owners, ACLs, and delete/reindex capability. **Never let chatbots assert truth from unverified, ownerless documents** on risky tasks.

### 34.4. Training data cannot be kept forever "to improve quality"

Model-improvement purposes do not automatically permit retaining prompts, chats, embeddings, and copies indefinitely. Define processing conditions, recipients, retention, and deletion—including third-party providers.

### 34.5. Model metrics differ from data quality metrics

High benchmark model accuracy proves neither training completeness, validity, nor usage permission. Data quality SLIs and model evaluations need **linked yet independent ownership**.

## 35. Metrics measuring ownership model effectiveness

Measuring data quality alone is insufficient; measure whether accountability actually operates.

| Metric | Interpretation |
|---|---|
| % critical assets with accountable owner | Decision coverage |
| % critical fields with glossary and source of truth | Reduces semantic disputes |
| % quality rules with steward and technical owner | Prevents ownerless rules |
| % consumer SLOs with owner and measurement window | Enforces fit-for-purpose |
| Overdue quality incidents | Remediation backlog |
| MTTA/MTTR by severity | Detection and response capability |
| % corrections with approval and evidence | Decision traceability |
| % incidents with root-cause preventive actions | Recurrence reduction |
| % downstream assets with lineage | Reconciliation capability |
| Missed source–report drifts | Contract/monitoring quality |
| Rule failures silently dropped | Risk of "cosmetic" metrics |
| % schema changes reviewed | Change control |
| % scoped consumer notifications | Output-sharing accountability |
| % quarantine datasets with TTL and access controls | Lifecycle and privacy quality |
| Quality evidence incidents containing unneeded raw PII | Monitoring-tool risk |
| % backup restores reapplying deletions and rule versions | Preventing wrong/expired resurrection |

### 35.1. Do not optimize PASS rates in isolation

Teams can lift KPIs by loosening rules, dropping bad rows from samples, or measuring only clean sources. Owners must audit **denominators, scopes, exceptions, false negatives, and representativeness**.

### 35.2. Ownership can become box-ticking

100% of datasets listing an owner in a catalog does not prove owners approved rules, responded to incidents, or verified fixes. Pair coverage with **decision records, response times, and real remediation evidence**.

## 36. Change management for rules and data contracts

Changes can shift quality criteria even when data values stay constant.

Review triggers:

- Adding fields, changing types/nullability, enums, or units.
- Changing definitions of status, payment, `delivered_at`, or customer identity.
- Adding sources/providers/partners.
- Changing timezones, event times, watermarks, or late-event policies.
- Changing aggregation grain, join keys, or filters.
- Adding consumers, use cases, or sharing purposes.
- Moving batch to real-time or adjusting freshness windows.
- Changing classification/C/I/A/obligation tags.
- Changing retention, deletion, legal holds, or backup restores.
- Changing SDKs/APMs, test data, or AI indexes/feature stores.
- Incidents and root causes revealing rule gaps.

### 36.1. Change governance

1. Proposer describes current state, rationale, scope, and impacted consumers.
2. Steward identifies affected business definitions/rules.
3. Data owner decides semantics, severity, and SLOs within authority.
4. Technical owner assesses migrations, compatibility, and rollout plan.
5. Security/Privacy review if widening data, permissions, or obligations.
6. Test on synthetic and authorized datasets.
7. Version contracts, roll out, and notify consumers.
8. Monitor metrics, roll back if wrong, update catalogs/lineage.

### 36.2. Backward compatibility goes beyond schemas

Consumers may parse a new column cleanly yet misinterpret values (e.g., redefining `DELIVERED`). Semantic shifts require versioning, notices, and business tests.

## 37. End-to-end case study: on-time delivery rate discrepancy

Suppose a logistics system has Order API, Carrier Integration, Delivery Warehouse, and BI Dashboard. Operations notices the "on-time delivery" KPI plunging one day despite no matching customer complaints.

### 37.1. Context

- Order API holds `promised_at` and `delivery_status`.
- Carrier Integration receives `DELIVERED` events from partners.
- ETL populates `delivered_at` in the warehouse.
- BI computes `on_time_rate` daily.
- A new partner sends timestamps in local time, yet integration defaults to UTC.

### 37.2. Ownership questions

| Question | Proposed accountable party |
|---|---|
| What defines delivery day and on-time? | Delivery business owner |
| Which timezone does the carrier payload use? | Integration producer owner |
| How should events map by schema version? | Integration engineering + steward |
| Which BI figures are impacted? | Reporting product owner |
| Should KPI release be paused? | Report owner and business owner |
| Must consumers be notified? | Incident coordinator |
| Who fixes the adapter and backfills? | Technical owner/custodian |
| Is viewing personal records needed? | Only scoped reviewers per policy |
| How long are evidence and copies kept? | Scoped Retention/Privacy review |

### 37.3. Triage

The team checks synthetic/authorized samples and spots timestamps missing timezone offsets. Never dump 1,000 customer phone numbers into a ticket to compare, as that **serves no purpose for diagnosing a timezone bug**.

### 37.4. Correction plan

1. Verify provider contract: which region's local time `delivered_at` uses.
2. Owner approves canonical representation and business reporting day.
3. Engineers fix mapping, add version, validation rules, and timezone tests.
4. Scope affected batches; check processed events and idempotency.
5. Quarantine/reprocess only needed records, preserving provenance and deletion states.
6. BI recomputes only affected reports; sends internal notices to right groups.
7. Reconcile against sources and confirm SLOs across measurement windows.
8. Document root cause, review triggers, and regression tests.

### 37.5. Issue closure evidence

- Owner confirmed `delivered_at` semantics.
- Mapping version and change ticket logged.
- Synthetic tests pass for UTC, local time, and day-boundary transitions.
- Input/reprocessed/rejected counts reconciled.
- Output KPIs match verified business samples.
- Zero raw PII in new logs/tickets.
- Consumers notified of adjusted dates and versions.
- Backups/replays respect active retention and deletion states.

### 37.6. Lessons learned

The bug cannot be fixed properly merely by tweaking `DATE()` in BI. You need **someone deciding meaning**, **a team fixing source/transforms**, **an owner verifying reports**, and verifiable downstream updates. That is the practical value of data quality ownership.

## 38. Common anti-patterns

| Anti-pattern | Risk | Fix |
|---|---|---|
| "Database team owns all data" | Operators cannot decide business truth | Separate business owners from custodians |
| Catalog lists only department names | No one takes tickets/decisions | Named accountable people/roles, escalation |
| Stewards can edit any value | Bypasses authority and evidence | Controlled correction workflows |
| Producer alters semantics silently | Consumers misread, reports break | Versioned data contracts |
| Treating format validation as accuracy | Validly formatted data still wrong | Provenance/ground truth |
| One SLO for every consumer | Fails fit-for-purpose | Use-case- and criticality-based SLOs |
| Measuring only rows passing filters | Fake pretty quality scores | Track all eligible/rejected/quarantined |
| Using LIMIT or dropping nulls to "clean" | Loses needed data, skews denominators | Business rules and completeness checks |
| Merging customers by matching phone | Wrong linkage, privacy harm | Reviewed entity resolution |
| Picking last-write-wins | Late events overwrite truth | Source priorities/versions/event times |
| Fixing dashboards only | Sources and downstream stay wrong | Fix at authoritative sources |
| No correction events/lineage | Other copies fail to update | Reconcile/notify via lineage |
| Editing raw values via ad-hoc SQL | Lacks approval/audits | Controlled writes + evidence |
| Indefinite quarantine | Sensitive copies pile up | TTLs, permissions, deletion |
| Logging full defective records | Leaks data to SIEM/tickets | Minimal metrics/references |
| Routing alerts to ownerless groups | Ignored | On-call/triage/escalation |
| Dismissing quality bugs as "data problems" | Unowned | Owner/steward/technical RACI |
| Equating accuracy with adding fields | Over-collection and risk | Purpose/minimization |
| Deducing retention from quality labels | Over-retains or wrongly deletes | Separate purpose-based retention |
| Replaying without checking deletion states | Resurrects deleted data | Restore/replay revalidation |
| Treating AI confidence as ground truth | Wrong decisions | Use-case-appropriate verification |
| Testing with raw production data | Exposes info in CI/dev | Synthetic or reviewed transforms |
| Loosening rules to raise pass rates | Masks incidents | Review rules and denominators |
| QA pass means ship without privacy checks | Ignores obligations and rights | Review per data flow and purpose |
| "Certified" reports missing timestamps | Users trust stale data | Quality versions/states/windows |

## 39. Case exercises

### Scenario A — Who owns `customer_phone`?

CRM, Order API, and support portal all store phone numbers. A customer requests a number change; CRM updates yet Order API still uses the old number.

**Question:** Who decides the canonical value? Who ensures downstream fixes?

**Hint:** Define field-level source of truth, business owner, and steward; technical owners execute synchronization. Distinguish current phone from phones bound to already-issued shipments; check authorization, evidence, and retention.

### Scenario B — 100% completeness KPI

A pipeline drops all records missing `status` and computes non-null status percentage on the remaining set, reporting 100%.

**Question:** Is the metric trustworthy?

**Hint:** No; the denominator excluded defective records. Track eligible inputs, rejected counts, quarantine counts, and purpose-based required field definitions.

### Scenario C — Ledger disagrees with BI

BI reports 20 billion revenue while the ledger reports 19.8 billion. A data engineer wants to manually subtract the gap.

**Question:** Should the report be patched immediately?

**Hint:** Not without a business source decision. Verify grain, refunds, timezones, currencies/units, duplicates, and the authoritative ledger; owner confirms corrections and logs versioned adjustments.

### Scenario D — Late-arriving events

A partner sends `DELIVERED` events 3 hours late. The daily pipeline reads only events with `event_time` inside the last 24 hours without backfilling.

**Question:** Is this an accuracy or timeliness bug?

**Hint:** Potentially both on different outputs; separate event-time, ingest-time, lateness SLOs, and consumer-specific correction plans.

### Scenario E — Valid-format phone belonging to wrong person

Every phone passes regex and DB unique constraints, yet staff report many numbers are unreachable.

**Question:** Why are validity and uniqueness insufficient?

**Hint:** Format and uniqueness do not prove ownership/current accuracy. Use sampling/verification and purpose-scoped update flows without collecting excessive extra info.

### Scenario F — Wrongly merged profiles

A batch job merges people sharing the last four phone digits into one profile, letting support see another person's history.

**Question:** Who must participate in remediation?

**Hint:** Data owner/steward, technical owner, Security/Privacy per incident scope, consumers, and correction/deletion handlers. Never dismiss it merely as a duplicate bug.

### Scenario G — Quarantining defective data

The data team dumps validation-failing records into an open bucket readable by all engineers, retained forever for debugging.

**Question:** Does this fit data quality ownership?

**Hint:** No. Requires technical custodian, labels, field minimization, narrow permissions, TTL, review, evidence, and cleanup; data owners decide error handling.

### Scenario H — Conflating labels with quality

A dataset is tagged Restricted, and a team claims "because security is high, quality must be high too."

**Question:** Is that conclusion right?

**Hint:** No. Classification reflects protection/impact; accuracy/completeness/freshness must be measured separately. Both connect through permissions and decisions.

### Scenario I — Deleted data returns after backfill

A data engineer replays six months of events to fix a bug, accidentally restoring profiles already processed for valid deletion requests.

**Question:** Where did accountability fail?

**Hint:** Reprocessing contracts skipped deletion state/retention checks; requires owner + custodian and privacy workflows, downstream verification, and remediation rollbacks.

### Scenario J — Ownerless quality alerts

Daily reports alert on discrepancies into one shared channel; nobody holds authority to verify the right source or approve patches.

**Question:** What must be established?

**Hint:** Accountable owner, steward, technical/on-call owner, triage SLAs, escalation, correction authority, and closure evidence.

### Scenario K — AI model outputs corrupting sources

An internal model infers addresses from old data and writes straight to customer profiles. Users have no correction path.

**Question:** Which ownership gaps exist?

**Hint:** Model/data product owner, source owner, write permissions, and verification. Predictions are not ground truth; enforce correction controls and impact-based privacy reviews.

### Scenario L — Two consumers needing different freshness

Operations needs status within minutes; BI needs only end-of-day snapshots. Both share one pipeline, and the owner wants a single SLA.

**Question:** What is a better SLO design?

**Hint:** Tier SLOs by consumer class and purpose; separate windows, sources, measurement methods, targets, and accountable owners. Split outputs or services if one pipeline cannot satisfy both.

## 40. Data quality ownership implementation checklist

### 40.1. Assigning accountability

- [ ] Every critical data domain/product/asset has an accountable business owner.
- [ ] Stewards, producers, technical custodians, and consumers are listed.
- [ ] Owner transitions, backups, and escalation paths exist.
- [ ] Critical fields/rules have someone deciding business semantics.
- [ ] Correction approval authority is separated from technical `UPDATE` access.
- [ ] RACI covers rules, pipelines, incidents, exceptions, and downstream reconciliation.
- [ ] Multi-domain datasets assign output owners alongside source owners.

### 40.2. Semantics and rules

- [ ] Business glossary, units, timezones, null semantics, and grain exist.
- [ ] Sources of truth defined per field where needed.
- [ ] Accuracy, completeness, validity, consistency, freshness, and uniqueness defined by use case.
- [ ] Every SLI states clear denominators, scopes, windows, and rule versions.
- [ ] SLOs reflect consumer impact, not technical convenience alone.
- [ ] Format/regex passes never treated as proof of accuracy.
- [ ] Data contracts cover schemas/semantics/versions/failure handling.
- [ ] Key rules and state transitions carry business approvals.
- [ ] Valid exception cases and review paths documented.

### 40.3. Implementation and testing

- [ ] Producers validate at source within feasibility and purpose.
- [ ] Pipelines check schema drift, counts, deduplication, and referential integrity.
- [ ] Tests cover timezones, late events, retries, joins, unit conversions, and nulls.
- [ ] Failing records never silently dropped to inflate dashboards.
- [ ] Corrections/replays are idempotent and versioned.
- [ ] Tests use synthetic data or approved transformations.
- [ ] Quality monitors log only minimal metrics/evidence—no raw payloads.
- [ ] Quarantine datasets carry labels, narrow permissions, TTLs, and owners.
- [ ] Quality check queries enforce valid tenant/row/field scope.
- [ ] Positive, negative, regression, and consumer contract tests exist.

### 40.4. Operations and lifecycle

- [ ] Quality incidents assign coordinators, severity, impact, and decision owners.
- [ ] High-risk actions gate/block publication when quality falls short.
- [ ] Exceptions specify allowed uses, approvers, expirations, and reviews.
- [ ] Corrections run at authoritative sources with fitting evidence and audits.
- [ ] Consumers notified by data lineage and consequences.
- [ ] Reports/data products carry `measured_at`, quality state, and version.
- [ ] Copies in BI/search/exports/caches/partners accounted for during fixes.
- [ ] Quality never used as an excuse to collect unneeded data.
- [ ] Retention and deletion governed by distinct purposes and obligations.
- [ ] Backups/restores/replays reapply deletions and permissions before use.
- [ ] Reviews trigger on schema, purpose, label, provider, or SLO shifts.
- [ ] Quality incidents with privacy/security impact escalate appropriately.
- [ ] Metrics track both ownership coverage **and** real remediation effectiveness.

---

**Key takeaway:** **Data quality ownership** is the accountability for **deciding what counts as accurate and sufficient for a purpose, who must act when data fails, and how to prove fixes reached where data is consumed**. Data owners govern business decisions and quality bars; stewards manage definitions/rules; producers and custodians execute; consumers validate task fitness. A mature program maintains **sources of truth, data contracts, SLIs/SLOs, RACI, incident/correction workflows, lineage, tests, and audits**. Quality never authorizes unlimited data collection or retention: all checks, quarantines, edits, replays, and backups must still respect **classification, field/record permissions, minimization, retention, deletion, and approved sharing scope**.
