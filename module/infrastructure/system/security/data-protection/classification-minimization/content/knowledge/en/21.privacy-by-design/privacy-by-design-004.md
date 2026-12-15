# Threat modeling for data

## Learning objectives

After this lesson, learners will be able to:

- Explain *data-centric* **threat modeling for data**: analyzing how data can be read, modified, linked, misused, copied, over-retained, or fail to be deleted/restored, rather than merely listing software bugs.
- Build a **data inventory**, processing purposes, **Data Flow Diagrams (DFDs)**, trust boundaries, and copy locations across databases, APIs, message brokers, logs, backups, exports, partners, and test environments.
- Identify **data subjects**, legitimate users, services, third parties, and potential threat actors; distinguish **threat**, **vulnerability/weakness**, **attack path**, **impact**, and **control**.
- Combine **Confidentiality–Integrity–Availability** security thinking, **STRIDE** prompts, and common **LINDDUN** privacy risks, without mistaking security threats for all harms arising from data processing.
- Analyze **misuse cases** such as over-broad record queries, out-of-purpose sharing, joining indirect identifiers, raw payload logging, restoring deleted data, copying production to staging, and automatic SDK collection.
- Prioritize **non-collection or non-sharing** whenever feasible; when data is truly required, apply least privilege, masking, pseudonymization, encryption, bounded retention, monitoring, and scoped deletion/recovery.
- Maintain a **risk register**, decision owners, risk-acceptance conditions, unverified assumptions, and test cases; update the threat model whenever purpose, schema, recipients, environments, or policies change.
- Practice on Spring Boot services and delivery workflows to convert threat models into **verifiable controls**, not just polished diagrams.

## 1. What is threat modeling for data?

**Threat modeling for data** is the discipline of identifying **scenarios that can harm data and the people affected by it**, analyzing the conditions enabling them, and designing controls to avoid, mitigate, detect, and remediate risks within a defined scope.

The central questions go beyond “How can the system be attacked technically?” to include:

- **Which data** is created, received, stored, processed, shared, restored, and deleted?
- **Who or which service** needs that data, and for **what purpose**?
- Can the data **directly or indirectly identify individuals** or influence decisions about them?
- Along which paths can data be **read, inferred, modified, reused, linked, and copied**?
- Which **trust boundaries** are crossed: frontend→backend, service→vendor, production→staging, source→warehouse, log agent→collector?
- What happens if data is **disclosed, corrupted, unavailable, over-retained, or unable to satisfy valid processing requests**?
- Can we **drop fields or narrow exposure** to eliminate an entire risk path?

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this lesson sits in the **Privacy by design** chapter: protection and minimization must be built into architecture **before a feature goes live**, rather than waiting until logs, APIs, or partners already contain sensitive data.

> **Design mindset:** If data does not need to be collected, stored, or sent to a recipient, **eliminating that data flow** is usually far better than merely adding encryption or anomaly detection.

### 1.1. Two outcome axes to protect

**Information security** typically examines:

- **Confidentiality:** who can read the data?
- **Integrity:** who can alter or corrupt data or decisions?
- **Availability:** are systems and data usable when needed?

**Privacy and processing governance** also examine:

- Is data collection **necessary and fit for purpose**?
- Could data be **linked, tracked, profiled, or inferred** beyond expectations and processing conditions?
- Are affected people informed and given control within applicable obligations?
- Is there **onward sharing, over-retention, copy sprawl, or failure to handle deletion/restriction requests**?
- Can processing decisions be **traced and accounted for**?

A system with strong encryption, IAM, and TLS can still cause privacy harm by **collecting unneeded precise locations, keeping tracking IDs forever, or over-sharing behavioral profiles**. Conversely, data minimization must pair with security controls so remaining records are neither leaked nor tampered with.

### 1.2. Threat modeling is not penetration testing

Threat modeling focuses on **structured “what-if” inquiry** and pre-incident design. Penetration testing, static analysis, configuration audits, or app tests provide **evidence** for certain assumptions, but cannot replace asking “Why does this dataset exist?” or “Does the partner actually need this field?”.

A solid threat model produces:

1. A map of assets, flows, stores, and trust boundaries.
2. Concrete threat scenarios with sources and impacts.
3. Assumptions, evidence, information gaps, and owners.
4. Prioritized data-reduction decisions or controls.
5. Test cases and re-evaluation triggers.

### 1.3. A brief example

A delivery feature uses `recipient_phone`:

- **Asset:** recipient phone number linked to an order.
- **Purpose:** contact recipient to deliver an active order.
- **Flow:** Order DB → Shipping Worker → Carrier API.
- **Threat:** BI or log collectors receive full phone numbers even though they only need error codes/order IDs.
- **Weakness:** sharing a single `CustomerDto` or logging raw `ShippingRequest`.
- **Impact:** extra recipients, extra copies, and out-of-purpose personal linkability.
- **Mitigation:** purpose-specific DTOs, field allowlists, no raw payload logging, governed exports and retention.
- **Evidence:** payload contract tests, source/collector log checks, data map, unauthorized-access tests.

This shows **threats do not require an external hacker**. An overly broad data pipeline can itself be the source of risk.

## 2. Terminology and scope before modeling

| Term | Meaning | Practical question |
|---|---|---|
| **Asset** | Data/resource to protect, including copies and metadata | Where does the data live and who owns it? |
| **Data category** | Content type: personal, transaction, secret, behavioral, log | What does the dataset actually contain? |
| **Classification** | Protection level per internal taxonomy | Is the label verified or merely suggested? |
| **Processing purpose** | Objective for collecting/using/sharing | Is each field needed for this objective? |
| **Data subject** | Individual linked to or affected by data | Who could be impacted and how? |
| **Actor/recipient** | Person, service, or partner touching data | Who needs what permissions in what scope? |
| **Trust boundary** | Boundary where control/privilege assumptions shift | Does the sender retain control after transmission? |
| **Threat scenario** | Plausible harmful event with a realistic path | Who does what, via where, causing what impact? |
| **Weakness/vulnerability** | Condition easing a threat or amplifying impact | Missing row authorization, no TTL, raw logging? |
| **Control** | Measure to avoid, reduce, detect, or recover | Can it be enforced and tested? |
| **Residual risk** | Remaining risk after controls | Who accepts it, based on what assumptions/evidence? |
| **Evidence** | Proof validating model and controls | Tests, configs, schemas, audit metadata at which version? |

### 2.1. Events, threats, and weaknesses are distinct

For example:

- “**Logs contain customer emails**” is a current condition to assess, likely a minimization weakness.
- “**Unauthorized users read a search index containing emails**” is a specific disclosure threat scenario.
- “**Dashboard read permissions are not separated from raw index export**” is an authorization weakness.
- “**Users have contact details exposed and risk unwanted outreach**” is a potential impact.

Write every risk register entry as a **cause-and-effect chain**, avoiding vague labels like “PII leak” with arbitrary scores.

### 2.2. Define the problem scope clearly

A threat modeling session might cover just a **checkout feature**, an **export flow**, an **analytics dataset**, or a **new partner**. Document:

- **In scope:** services, endpoints, tables, events, recipients, and environments examined.
- **Out of scope:** unexamined systems, why excluded, owners, and when they need review.
- **Assumptions:** e.g., “Carriers see only assigned orders.”
- **Unknowns:** e.g., “Unclear whether the APM SDK auto-captures request bodies.”
- **Version:** release, schema, and policy under evaluation.

Honestly marking **UNKNOWN** is far better than assuming a vendor “probably encrypts and deletes it.”

## 3. Privacy by design: asking questions before collecting data

Privacy by design here means **identifying risks and protective choices right at feature, data-flow, and default design**, then maintaining them as the product evolves.

A decisive checklist of questions:

1. Can the function succeed **without collecting** this field?
2. If not needed immediately, can collection be **deferred until the moment of use**?
3. Can **aggregated data or lower precision** be used?
4. Can direct identifiers be replaced with **purpose-scoped pseudonyms**?
5. Can **computation happen at the source**, sharing only results?
6. Does the recipient need **individual records** or only a filtered subset?
7. Must a new copy be stored, or will a short-lived query suffice?
8. How will data **reach end of purpose and be disposed of**, including logs, backups, and exports?

Not every answer is “do not collect”: delivery systems genuinely need detailed addresses. The goal is **verifying necessity** rather than letting technical convenience dictate collection.

### 3.1. Privacy-aware defaults

Defaults that must be threat-modeled:

- Are optional tracking or sharing toggles pre-enabled?
- Do forms auto-save addresses, locations, notes, or profile fields?
- Does the backend default `marketing_opt_in=true` or populate dummy values when fields are omitted?
- Does the SDK auto-capture full URLs, IPs, form values, or device IDs?
- Do databases/ETLs sync all columns via `SELECT *`?
- Do backups/logs have unlimited retention simply because nobody configured a limit?

Distinguish `missing`, `null`, `false`, `0`, `UNSET`, and **user-confirmed choices**; never treat a default value as proof a user actively chose it.

### 3.2. Do not equate privacy by design with a label

A table marked `RESTRICTED` whose API still dumps entire entities to every consumer, or whose logs capture request bodies, **is insufficiently protected**. Labels must connect to **permissions, field scoping, masking, encryption, retention, deletion, and testing**; threat modeling uncovers where those links are missing.

## 4. Defining purposes, subjects, and data assets

### 4.1. Start with a purpose statement

Example:

> “Use necessary recipient name, address, and contact number to create shipping requests and deliver open orders via the assigned partner; analytics systems receive only status data or appropriate aggregated metrics.”

This statement flags anomalies immediately if BI asks for `recipient_phone` or a Carrier asks for full purchase history.

A phrase like “improve the product” cannot determine field necessity. Describe the **business outcome**, data subjects, timing, and data consumers.

### 4.2. Minimal inventory

| Asset | Data category | Identifiable/linkable? | Owner | Purpose |
|---|---|---|---|---|
| `orders.shipping_details` | Contact, address, transaction ref | Yes | Order/Logistics Owner | Deliver orders |
| `shipping.dispatch_event` | Shipment ref and dispatch payload | Potentially | Shipping Owner | Dispatch |
| `shipping.carrier_export` | Data file sent to partner | Yes | Integration Owner | Fulfillment |
| `ops.delivery_metrics` | Aggregated metrics | Depends on granularity | BI Owner | Statistics |
| `logs.shipping_errors` | Request ref, error code, possibly raw exceptions | Potentially | Platform/SRE | Diagnostics |
| `backups.orders_snapshot` | Snapshot of source data | Yes | Storage/SRE | Recovery |
| `staging.order_fixtures` | Test data or transformed prod copy | Must verify | QA/Engineering | Testing |

In real exercises, link assets to the data map and policies; **never infer sensitivity from table names alone**. A `request_id` may still resolve to a customer, while aggregated data with tiny groups carries re-identification risk.

### 4.3. Data value goes beyond confidentiality

Tampering with an address in a delivery routing table can misroute shipments without leaking secrets; deleting security logs destroys investigative capability; losing backup keys renders still-needed data unrecoverable.

Threat models must examine **Confidentiality, Integrity, and Availability impacts**, alongside **purpose-aligned use**.

## 5. Data flow diagrams and trust boundaries

A DFD should show **sources, processes, stores, recipients, and key data flows**, not merely server topology.

### 5.1. Recommended elements

- **External entity:** users, partners, vendors, admins, or external systems.
- **Process/service:** APIs, workers, aggregators, tokenization services, export jobs.
- **Data store:** databases, queues, object stores, caches, indexes, vaults, logs, backups.
- **Data flow:** field groups or data types transmitted, direction, purpose, and flow ID.
- **Trust boundary:** crossing tenants, accounts, environments, regions, roles, organizations, or privilege tiers.
- **Control point:** where authentication, row/field checks, encryption, masking, auditing, and deletion/expiry occur.

### 5.2. DFD for a delivery application

```mermaid
flowchart LR
    U[Buyer] --> C[Checkout API]
    C --> D[(Order Database)]
    D --> S[Shipping Worker]
    S --> G[Carrier Gateway]
    G --> P[Delivery Partner]
    D --> A[Analytics Projection]
    A --> W[(Warehouse)]
    W --> R[BI Dashboard]
    C --> L[(App Logs / Traces)]
    S --> L
    G --> L
    L --> V[Log Collector / Vendor]
    D --> B[(Backup / Archive)]
    D --> T[Policy-governed Staging / Test]
```

This diagram is illustrative. During technical reviews, add **field lists** on each edge, data state, label levels, policy versions, and error/retry paths. Never assume every edge shown here always exists in a real system.

### 5.3. Trust boundary checklist

| Boundary | Common flawed assumption | What to verify |
|---|---|---|
| Browser → API | Client sends only intended fields and purpose | Validation, authorization, defaults, extra properties |
| API → database | Service DB access entitles reading every record | Row/tenant/field access, secrets, SQL logging |
| Service → queue | All consumers are as trusted as the producer | Topic ACLs, schemas, retries, DLQs, replays |
| API → Carrier | Partner uses data strictly for purpose | Contracts, identity, scope, onward sharing, retention |
| Production → staging | Test environment is as locked down as prod | Synthetic data, separate permissions/keys, TTLs |
| App → collector/APM | Logs are “purely technical” | Raw bodies, URLs, IPs, exceptions, vendor scope |
| DB → backup/restore | Deleted data never returns | Retention/restore and deletion-state reapplication |
| Warehouse → dashboard/export | UI hiding email means API omits email | Server-side aggregation, download/export authorization |
| Tokenization → mapping vault | Analysts only see pseudonyms | IAM, key scope, detokenization, bulk queries |

### 5.4. “Internal data” still crosses trust boundaries

An internal BI team may have no business reading customer contact details. Service accounts, ops teams, log stores, and test environments have **distinct permissions and purposes**. Trust boundaries are not limited to the public Internet.

## 6. Tracing the full lifecycle: collect → use → share → retain → delete

| Stage | Where data can appear | Threats to examine | Minimization questions |
|---|---|---|---|
| **Collect** | Forms, SDKs, headers, location, autofill | Overcollection, misleading defaults, behavioral tracking | Can we avoid or defer collection? |
| **Validate/Transform** | DTOs, caches, temp files, normalized values | Debug leaks, mapping bugs, lost provenance | Can intermediate values be discarded? |
| **Store** | DBs, indexes, object stores, token vaults | Broad access, backup leaks, tampering, key compromise | Can we drop columns, isolate tenants and key scopes? |
| **Use** | API responses, UIs, worker memory | BOLA/IDOR, bulk reads, out-of-purpose use | Only role-appropriate records/fields? |
| **Share** | Events, CSVs, partners, dashboards, vendors | Fan-out, onward sharing, over-exporting | Who truly needs it? Can we aggregate? |
| **Observe** | Logs, traces, APM, metrics | Raw bodies, tokens, indirect identifiers | Structured logs and field allowlists? |
| **Retain** | Archives, caches, backups, replicas | Missing TTLs, uninventoried copies | Purpose and expiration triggers? |
| **Delete/Restore** | Deletion jobs, snapshots, vendor copies | Incomplete erasure, resurrecting expired data | Deletion paths and restore tests? |
| **Test/Develop** | Staging, fixtures, bug reports | Production copies, secrets in logs | Synthetic data and isolated access? |

You do not need to copy full tables to see if an asset contains personal data. Prefer **schemas, contracts, data maps, metadata, and synthetic samples**, accessing real data only with proper authorization and purpose.

## 7. Threat actors and harmful usage patterns

Do not list only “external hackers.” Consider:

- **Legitimate users requesting out-of-scope data:** customer A’s account reading customer B’s order.
- **Employees with excess privileges:** analysts exporting full customer lists instead of aggregates.
- **Abused service accounts:** Shipping Worker able to query every order or decrypt across tenants.
- **Recipients exceeding purpose:** vendor using delivery phone numbers for marketing.
- **Third parties or subprocessors:** onward transfers outside the reviewed list.
- **Default SDKs/collectors:** auto-capturing full URLs, form values, or crash dumps.
- **Admins/infrastructure:** storage operators able to restore backups into broad-access zones.
- **Adversaries reading pseudonymized datasets:** joining events with external sources to identify individuals.
- **System bugs or human error:** serializers exposing extra fields, exception logs, bad backfill migrations, missed copy deletions.

### 7.1. Abuse cases, misuse cases, and failure cases

- **Abuse case:** someone deliberately abuses export rights to harvest profiles in bulk.
- **Misuse case:** a department uses delivery data to build marketing profiles without purpose evaluation.
- **Failure case:** the system automatically dumps emails into logs on request timeout, even with no malicious intent.

Data threat modeling must cover **both intentional and accidental paths**, not solely technical exploits.

### 7.2. Authorized actors can still cause harm

A vendor needs plaintext addresses to deliver orders; transport encryption **does not restrict how the vendor uses data afterward**. Organizational/contractual controls, data minimization, retention, onward-sharing rules, and compliance tracking are required.

This separates **unauthorized access risks** from **out-of-purpose data usage**.

## 8. STRIDE: security prompts for data flows

**STRIDE** is a security threat-prompting methodology. Use it to inspect services, flows, and stores, while **not treating STRIDE as sufficient for all privacy harms**.

| STRIDE category | Data-centric question | Delivery data example |
|---|---|---|
| **Spoofing** | Can a caller/recipient/tenant be impersonated to obtain data? | Service impersonating the assigned carrier |
| **Tampering** | Can data, labels, or policies be altered before processing? | Changing delivery address or downgrading `RESTRICTED` to `PUBLIC` |
| **Repudiation** | Can data sharing/modification be denied due to missing evidence? | CSV export lacking actor, purpose, and timestamp |
| **Information disclosure** | Who can read data outside scope? | API returning raw customer entities or open log indexes |
| **Denial of service** | Can data/systems become unavailable when needed? | KMS outage preventing decrypting orders for dispatch |
| **Elevation of privilege** | Can privileges escalate from metadata reads to raw data? | BI user pivoting from dashboard views to raw exports |

### 8.1. Do not miss the data layer

An API using TLS and token authentication can still suffer **Broken Object Level Authorization (BOLA/IDOR)** if it fails to verify caller authority over the **specific order**. A disk-encrypted database can still be queried by an overly privileged service account.

STRIDE exposes those scenarios, while privacy design also asks **why those fields were stored or transmitted at all**.

### 8.2. Tampering can cause privacy harm without disclosure

Altering `marketing_preference`, `address`, `deletion_state`, or pseudonym mapping tables can cause unwanted processing or wrong-subject actions. Threat models must protect **accuracy, provenance, and correction capability**, not confidentiality alone.

## 9. LINDDUN and privacy questions

**LINDDUN** is a privacy-oriented threat modeling prompt set. Its categories are **Linkability, Identifiability, Non-repudiation, Detectability, Disclosure of information, Unawareness, and Non-compliance**. Use them as **structured prompts**, not as a complete legal checklist or mandatory scoring scheme.

| Category | Questions to ask | Example |
|---|---|---|
| **Linkability** | Can multiple activities/datasets be linked to the same person beyond purpose? | Same `global_user_hash` across BI, logs, and vendors |
| **Identifiability** | Can identity be inferred from data, mappings, or external sources? | Pseudonymous ID + very specific timestamps/locations |
| **Non-repudiation** | Does the system create undeniable personal trails unnecessarily? | Keeping detailed per-person histories indefinitely |
| **Detectability** | Can an observer tell a person exists in a sensitive set/behavior? | Lookup endpoint revealing an account is in a special program |
| **Disclosure of information** | Can info leak to someone lacking a valid purpose? | Exports, logs, or vendor SDKs carrying raw data |
| **Unawareness** | Might affected individuals not know data types/purposes/recipients? | Unexplained auto-capture of location/device IDs |
| **Non-compliance** | Could processing violate applicable policies or obligations? | Retaining beyond policy or ignoring valid requests |

### 9.1. Why is linkability risky even without names?

A dataset with a year-long stable `analysis_subject_ref` enables detailed behavioral profiling. Another mapping table or public context can tie that ID to a real person.

Mitigations go beyond encryption: **scope pseudonyms by purpose/period, avoid sharing identical IDs across recipients, reduce duration and granularity, restrict joins, and aggregate early**.

### 9.2. Unawareness requires checking real data, not just a policy page

If the UI says “address collected for delivery only” while an SDK captures precise GPS or sends full URLs to a vendor, compare **stated notices** against **actual data flows**. Threat modeling surfaces the mismatch, while authorized teams verify specific transparency obligations.

### 9.3. STRIDE and LINDDUN complement, not replace, each other

STRIDE excels at **unauthorized access, spoofing, tampering, availability disruption, and repudiation**. LINDDUN helps probe **behavioral linking, indirect identification, sensitive-state detection, lack of transparency, and misuse**.

There is no requirement to fill out **every STRIDE × LINDDUN cell** for every field. Pick prompts relevant to the asset, purpose, and context, prioritizing plausible harmful scenarios.

## 10. Writing testable threat scenarios

A concrete risk statement should cover:

1. **Asset/data category** and valid purpose.
2. **Actor/capability** or system failure triggering it.
3. **Entry point / trust boundary**.
4. **Weakness/condition** enabling the event.
5. **Action / data operation**: read, join, modify, export, log, retain, restore.
6. **Impact** on individuals, services, and the organization.
7. **Controls and assumptions**.
8. **Evidence/tests** and accountable owner.

### 10.1. Sentence template

> “When **[condition]**, **[actor/process]** can **[operation on asset]** across **[path/boundary]** because **[weakness]**, leading to **[impact]**. Requires **[controls]**, verified by **[tests/evidence]**.”

### 10.2. Comparing weak vs. strong descriptions

**Weak:** “PII leak from API.”

**More concrete:** “Carrier A with valid credentials can query `/shipments/{id}` for Carrier B’s shipments because the server checks only the `shipments.read` scope without verifying assignment on `shipment_id`. This could disclose delivery addresses and contact numbers for unassigned orders.”

**Controls:** object-level authorization per recipient/order, minimal-field projection, Carrier A↔Carrier B negative tests, metadata auditing, rate/batch limits.

**No exploit recipe is needed** to design defenses; what matters is identifying the failure path and testable verification evidence.

### 10.3. Scenarios without an attacker

“When the APM SDK auto-captures request bodies before application-level redaction, the collector stores phone numbers and addresses from delivery endpoints; this data leaves diagnostic purpose and persists in the vendor/index.”

Controls are **disabling body capture at the source, event allowlists, buffer/collector inspection, vendor limits, and lifecycles**—not merely tagging logs with a classification badge.

## 11. Threat scenario library across the data lifecycle

| ID | Origin point | Scenario | Harm / risk | Control suggestion |
|---|---|---|---|---|
| `T-01` | Form | Auto-collects unneeded precise location | Exposes location history | Collect sufficient address, just-in-time, default review |
| `T-02` | Backend DTO | Missing field becomes `marketing=true` | Corrupted data provenance | Explicit states/provenance, contract tests |
| `T-03` | API | Returns full entity with sensitive fields | Over-sharing | DTO allowlists, field/row authorization |
| `T-04` | Multi-tenant DB | Service crosses tenant boundary | Leaks or alters other tenant’s records | Tenant isolation, query guards, negative tests |
| `T-05` | Event bus | Rich event sent to all consumers | Out-of-purpose recipients | Purpose-specific contracts, topic ACLs |
| `T-06` | Analytics | Joins pseudonyms with source tables | Re-identification and profiling | Scoped tokens, isolated mapping, restricted joins |
| `T-07` | BI | Dashboard needs counts but API sends rows | Personal data in client/downloads | Server aggregation, separate export permissions |
| `T-08` | Log/trace | Exceptions dump raw bodies/tokens | Sensitive copies in observability | Structured events, source redaction |
| `T-09` | Export | View-authorized user downloads all records | Bulk exposure | Batch/row/field limits, approvals |
| `T-10` | Vendor | Recipient reuses data for new purpose | Purpose creep / onward use | Permitted-use limits, change reviews |
| `T-11` | Backup | Old snapshot resurrects deleted data | Inconsistent retention/deletion | Restore reconciliation and lifecycle |
| `T-12` | Staging/test | Production dump copied for testing | Broad access, real data outside prod | Synthetic data, TTL-bounded exceptions |
| `T-13` | Token vault | Analyst reads mapping table | Defeats pseudonymization | Isolated permissions, audits, purpose-bound detokenization |
| `T-14` | Key service | Key disabled prematurely breaks restore | Loss of valid data availability | Key lifecycle, recovery tests |
| `T-15` | Deletion job | Misses queues/caches/exports/vendors | Data survives past disposal point | Lineage, deletion verification |
| `T-16` | Field migration | New column auto-serializes out | Minimization regresses across versions | Schema diffs, explicit projections |
| `T-17` | Audit | Privileged user alters/deletes security events | Loss of action evidence | Log integrity, access control, retention |
| `T-18` | Search index | Queries/permissions leak sensitive record existence | Detectability | Query access control, response minimization |

These scenarios are **starting points for discussion**. Real risk levels and controls must be verified against the actual system—never copy the table into a report and call it done.

## 12. Prioritizing risks without false precision

Threat modeling typically requires **prioritizing remediation**. Qualitative scales for **likelihood** and **impact** with organization-approved definitions can be used.

### 12.1. Likelihood factors

- Who can reach the entry point? Internet, partners, employees, or one service?
- Are special privileges needed, or can any valid account trigger it?
- Does the weakness currently exist in production or only hypothetically?
- Do automated exports/logs routinely generate copies?
- Are effective preventive/detective controls and test evidence in place?
- How complex is the path, and how frequent is the underlying operation?

**Never assign numeric probabilities** without supporting data and valid assumptions.

### 12.2. Impact factors

Analyze separately:

- **For affected individuals:** contact/location exposure, behavioral profiling, discrimination, loss of control, privacy harm, and recoverability.
- **For business:** disruption, misdeliveries, corrupted data, incident costs, contracts, and trust.
- **For security:** loss of confidentiality, integrity, availability, or investigative capability.
- **For obligations:** breaches of applicable conditions/policies, notification requirements, or regulatory duties requiring assessment.

Never calculate risk merely as “record count × fixed fine”; thresholds and duties depend on context. **Privacy harm can be severe even when hard to quantify monetarily.**

### 12.3. Illustrative matrix

| Likelihood \ Impact | Low | Medium | High |
|---|---|---|---|
| **Low** | Low | Low–Medium | Medium |
| **Medium** | Low–Medium | Medium | High |
| **High** | Medium | High | High / priority review |

The matrix serves only to **sequence work**, not as a universal standard. Two “High” scenarios may warrant different responses if one affects very few sensitive cases while another affects broad populations or external boundaries.

### 12.4. Inherent vs. residual risk

Record **inherent risk** assuming no planned controls, **control effectiveness** backed by evidence, and **residual risk** afterward. Never downgrade risk simply because a policy doc mentions “encryption”; check **plaintext locations, IAM, APIs, logs, exports, and backups**.

When recipient or retention details are missing, mark **UNKNOWN/NEEDS_REVIEW** with an interim decision rather than scoring low for convenience.

## 13. Risk register: turning the model into owned items

A risk record can capture:

```yaml
risk_id: DATA-TM-SHIPPING-007
status: needs_validation
feature: shipping-dispatch
model_version: 1
scope:
  source_asset: orders.shipping_details
  destination: shipping.carrier_api
  environment: production
  data_categories:
    - personal_data
    - contact_information
    - delivery_address
  purpose_id: P-SHIPMENT-FULFILLMENT

scenario:
  actor: authenticated_but_wrong_carrier
  boundary: shipping_api_to_external_partner
  weakness: missing_object_level_assignment_check
  action: read_shipments_outside_assignment
  impact: potential_unauthorized_disclosure
  related_categories:
    - STRIDE_information_disclosure
    - LINDDUN_disclosure

assessment:
  likelihood: needs_review
  impact: potentially_high
  assumptions:
    - carrier_credentials_are_separate
    - shipment_assignment_is_available_server_side
  unknowns:
    - old_api_version_behavior
    - partner_export_cache_retention

controls:
  - object_level_authorization_per_shipment
  - field_projection_for_delivery_purpose
  - partner_identity_and_tenant_verification
  - transfer_audit_metadata_only
  - export_scope_and_rate_limits
  - recipient_retention_review

verification:
  - cross_carrier_negative_api_test
  - old_client_contract_test
  - check_partner_export_and_log_payload
  - review_permission_and_data_flow

ownership:
  business_owner: logistics
  technical_owner: shipping-platform
  security_reviewer: data-security
  approval_state: pending
  review_trigger:
    - new_recipient
    - new_field
    - contract_version_change
    - key_or_identity_change
```

This is **hypothetical metadata**, not a finding of a real vulnerability or policy certification. Actual keys/credentials, real customer data, or evidence containing raw payloads **must not be stored inside risk registers**.

### 13.1. One risk can span multiple assets

If an SDK logs raw shipping payloads, link from the source through **log forwarders, collectors, indexes, vendors, and archives**. Fixing the application alone does not clean up historical logs already stored.

### 13.2. Risk owner is not necessarily the developer

The Business Owner confirms purpose and impact; Data/Privacy/Security review protection conditions; Engineering/SRE implement; authorized approvers accept residual risk or exceptions. **Never use a vague “owner” label without clear decision-making accountability.**

## 14. Ten-step data threat modeling workflow

### Step 1 — Lock scope, version, and purpose

Document features, releases, data sources, recipients, business outcomes, and environments; confirm purposes and open questions. Do not wait until full production exists to start.

### Step 2 — Inventory and classify assets

From schemas, contracts, and catalogs, identify fields, datasets, categories, classifications, owners, and copy locations. Never infer high/low sensitivity from field names alone.

### Step 3 — Draw DFDs and trust boundaries

Map **collection, validation, processing, storage, use, sharing, observation, retention, and delete/restore**. Mark where data moves from prod to test, internal to vendors, or raw sets to analytics.

### Step 4 — Identify authorized people and systems

List users, service accounts, admins, support, analysts, vendors, data subjects, and onward recipients. Distinguish rights to **view metadata, view plaintext, edit, export, decrypt, and detokenize**.

### Step 5 — Develop threat and misuse scenarios

Apply CIA, STRIDE, LINDDUN, and flow reasoning—don’t stop at checklists. Prioritize scenarios of:

- Collecting beyond purpose.
- Unneeded or misrouted sharing.
- Overly broad field/record/tenant permissions.
- Re-identification via pseudonyms or joined data.
- Logs/SDKs/backups/tests spawning uninventoried copies.
- Retention/deletion drifting from lifecycles.
- Integrity flaws driving wrong decisions or actions on subjects.

### Step 6 — Verify assumptions

Gather evidence from **API schemas, access matrices, tests, code configs, data maps, vendor contracts, and lifecycle policies**. Avoid opening raw customer records when metadata or fixtures prove the point.

### Step 7 — Prioritize and select mitigations

For each threat, evaluate in priority order:

1. **Eliminate the data flow** if unneeded.
2. **Minimize fields, rows, duration, and recipients**.
3. **Partition data and permissions**, using appropriate aggregates or pseudonyms.
4. **Protect the remainder** with authorization, masking, encryption, integrity checks, audits, and lifecycles.
5. **Detect and respond** when controls fail or incidents occur.

### Step 8 — Assign owners, record decisions, and manage exceptions

Specify risk owners, control owners, status, target release/triggers, trade-offs, and planned evidence. Exceptions need scope, approver, rationale, compensating controls, and review dates—never let “legacy” become permanent immunity.

### Step 9 — Test real paths

Verify UI/backend/API/events, error/retry paths, logs/collectors/SDKs, file exports, vendors, backup restores, staging/test, access rights, and handling of valid requests. **Passing one endpoint test does not prove the whole data flow is sound.**

### Step 10 — Maintain across changes

Update whenever adding fields, sources, purposes, recipients, subprocessors, SDKs, schemas, environments, KMS, key mappings, retention, or delete/restore workflows. A threat model is a **living versioned document**, not a one-time PDF.

```mermaid
flowchart TD
    A[Purpose + scope + owner] --> B[Inventory + classification]
    B --> C[Data flow + trust boundaries]
    C --> D[Actors + legitimate access]
    D --> E[Threat/misuse scenarios]
    E --> F[Evidence + risk assessment]
    F --> G{Can data flow be eliminated?}
    G -->|Yes| H[Do not collect / do not share]
    G -->|No| I[Minimize fields, rows, time, recipients]
    H --> J[Control design + ownership]
    I --> J
    J --> K[Test and verify]
    K --> L[Review residual risk]
    L --> M[Monitor changes]
    M -->|Schema/purpose/recipient changes| B
```

## 15. Prioritizing risk avoidance via minimization

### 15.1. Minimize collection

If checkout exists to create orders, ask whether collecting precise GPS, date of birth, device fingerprints, or browsing history is **necessary for each feature**. Unneeded collection creates extra assets, authorized readers, and deletion duties.

**Controls:** field/purpose registry, UI default reviews, server-side validation, and tests when users leave optional inputs blank.

### 15.2. Minimize storage

Data duplicates into queues, buffers, caches, search indexes, and logs. Never create raw copies merely because the platform allows it. If only counts matter, aggregate before storing in the warehouse.

**Controls:** explicit projections, log allowlists, TTLs, reducing copy counts, and asset-mapped retention.

### 15.3. Minimize access

Someone allowed to view order status does not by default get phone numbers; BI dashboard viewers should not get raw bulk exports. When subject continuity is required inside a flow, use **appropriately scoped pseudonyms** and isolate mapping tables—never treating pseudonyms as anonymous.

**Controls:** RBAC/ABAC combined with object/field/tenant/purpose checks, server-side masking, decryption permission checks, and restricted mapping-store access.

### 15.4. Minimize sharing

Do not hand the exact same customer object to Carriers, Payment Providers, Email Services, and BI. Each recipient gets its own **purpose and DTO/contract**, row scope, timing, retention, and onward-use limits.

**Controls:** per-purpose endpoints/events, recipient allowlists, export limits, field/row/consumer tests, vendor reviews.

### 15.5. Minimize lifespan

Do not default retry queues, CSV exports, logs, data lakes, or backups to “keep forever.” Retention must follow actual purposes and obligations; retained data must stay properly protected.

**Controls:** expiration triggers, deletion workflows, backup/restore reconciliation, metadata audits of outcomes and exceptions.

## 16. Selecting controls by risk type, not by label alone

| Threat | Prevent / mitigate | Detect | Recover / remediate |
|---|---|---|---|
| Out-of-scope API order read | Object-level auth, tenant scoping, field projection | Negative tests, anomalous query alerts | Revoke access, scope investigation, incident handling |
| Raw customer object logged | Stop body serialization, event allowlists | Scan/test synthetic markers in indexes/collectors | Remediate historical logs per policy |
| BI uses raw data for stats | Server aggregation, purpose-specific datasets | Schema diffs, access reviews, DLP | Revoke exports, fix mappings and permissions |
| Token mapping exposed | IAM-isolated vault, key scope, limited detokenization | Key/mapping access audits | Key response, migration, linkability risk review |
| Out-of-purpose event fan-out | Contract/consumer allowlists, topic ACLs | Subscriber audits, schema tests | Halt flow, remediate consumer copies |
| Vendor onward use | Purpose/recipient limits, data minimization | Vendor reviews, justified audits/reconciliations | Offboard, remediate received copies |
| Backup resurrects deleted data | Deletion-aware restore workflow | Restore tests, lifecycle audits | Reconcile per valid requirements |
| Corrupted address/order | Validation, integrity checks, edit controls | Source comparisons, change audits | Correction workflow, appropriate notices/remediation |
| KMS unavailable | Recovery design, scoped access, SLOs | Availability monitoring, drills | Authorized recovery, never fail-open plaintext |
| Production data in test | Synthetic fixtures, isolated keys/roles | Environment audits, copy pipeline reviews | Clean copies, lock access, remediate |

**Encryption does not replace minimization.** An unneeded field should never be collected merely because it will be encrypted. An API returning full decrypted records still leaks data if authorization is flawed.

## 17. Threat modeling in Spring Boot / API design

Illustrative code shows **where enforcement must live**, not a complete security library.

### 17.1. Avoid returning full entities

```java
// Anti-pattern example: Entity may hold fields outside caller purpose.
@GetMapping("/shipments/{shipmentRef}")
public ShippingEntity readShipment(@PathVariable String shipmentRef) {
    return repository.getShipment(shipmentRef);
}
```

If `ShippingEntity` carries name, email, phone, address, notes, and transaction info, any authorized caller receives far more than needed.

### 17.2. Purpose-scoped DTOs and object-level authorization

```java
public record CarrierShipmentDto(
    String shipmentRef,
    String recipientName,
    String recipientPhone,
    String deliveryAddress
) {}

public CarrierShipmentDto getAssignedShipment(
        AuthenticatedWorkload caller,
        String shipmentRef) {

    // Must verify caller, tenant, carrier, assigned shipment,
    // processing state, and server-approved purpose.
    authorization.requireAssignedShipment(
        caller, shipmentRef, "P-SHIPMENT-FULFILLMENT"
    );

    ShippingProjection approved =
        shippingRepository.readApprovedFields(shipmentRef);

    return new CarrierShipmentDto(
        approved.shipmentRef(),
        approved.recipientName(),
        approved.recipientPhone(),
        approved.deliveryAddress()
    );
}
```

`AuthenticatedWorkload`, `authorization`, and `shippingRepository` are hypothetical interfaces/components. Real implementations must handle TOCTOU, assignment changes, concurrency, tenant isolation, errors/timeouts, authentication, and auditing.

**Never rely on a client-supplied `purpose_id`** to grant permissions. Purpose and scope must be resolved against trusted server-side identity, policies, and context.

### 17.3. Log error codes, not request bodies

```java
// Avoid:
log.error("Shipping failed: {}", shippingRequest);

// Better for minimization, once values are sanitized:
log.warn(
    "event=shipping_dispatch_failed request_ref={} error_code={} attempt={}",
    safeRequestRef,
    safeErrorCode,
    attempt
);
```

Error codes and request references must contain no secrets; exception messages, HTTP middleware, gateways, SQL parameters, APM, and collectors also need review. Fixing a single logger does not guarantee no other raw path exists.

### 17.4. Threat case: missing metadata

If the label/purpose registry is temporarily unreachable, never default to:

```text
if (classificationLookupFailed) {
    classification = "PUBLIC";
    allowExportAll();
}
```

Design risk-appropriate fallbacks: block out-of-scope exports or apply approved conservative protections, notify owners, and recover cleanly. Do not needlessly halt unrelated tasks, yet **never fail-open into exposing sensitive data**.

### 17.5. What should contract tests verify?

- Carrier A’s caller cannot fetch Carrier B’s shipments.
- Adding a sensitive field to an Entity **does not automatically appear** in DTOs.
- No secrets/addresses appear in logs across exceptions, timeouts, or retries.
- Legacy response/cache/serialization paths cannot bypass authorization.
- Download/export APIs do not auto-grant access just because a user views a dashboard.
- `null`/missing/default fields do not fabricate false consent/preferences.
- BI event schemas omit emails or customer objects unless needed.
- If roles change mid-job, batch permissions are still enforced per design.

## 18. Threat modeling pseudonymization, joins, and BI

### 18.1. Direct vs. indirect identifiers

Email, phone number, and name are obvious identifiers. Yet `customer_id`, `order_ref`, `session_id`, IP addresses, locations, or timestamps can also **link back to individuals** via other sources.

When threat modeling a data warehouse, list all **quasi-identifiers** and joinable datasets—not just columns named `email` or `phone`.

### 18.2. Pseudonymization is not anonymization by default

A persistent ID lets BI join events; if mapping vaults, secret keys, or rare attributes still permit identification, the dataset remains governed by policy protections.

Questions to ask:

- Are pseudonyms generated **per purpose/tenant/recipient/period**, or globally?
- Who holds mappings or keys; who can detokenize?
- Does the dataset have overly granular timestamps/locations, small groups, or rare behaviors?
- Can consumers join it with source tables?
- Do logs/SDKs simultaneously record raw IDs, full URLs, or emails?
- When deleting a subject, can all token variants and related copies be found?

### 18.3. Do not broadcast global IDs across all parties

A stable `global_user_hash` shared across carriers, BI, and ad partners creates a bridge connecting unrelated purposes.

If only counts are required, **aggregating before sharing** is usually preferable. If subject-level joining is truly needed, consider scoped pseudonyms under approved retention paired with export controls.

### 18.4. Group sizes and inference

A dashboard showing only “order counts” can expose personal facts if filtered down to a group of one person. Threat models must inspect filters, drill-downs, combined metrics, time windows, and external public data.

Never declare all aggregated reports `PUBLIC` without assessing re-identification risk.

## 19. Threat modeling logs, backups, exports, and test data

### 19.1. Logs/traces become business copies if they carry payloads

An `INFO` log carrying raw requests with addresses is no less sensitive than the source database. Events traverse stdout, agent buffers, collectors, indexes, archives, APM vendors, and tickets.

**Priority mitigations:** field allowlists, error codes, proper request references, and no raw body logging. Only then layer encryption, roles, and retention onto remaining metadata.

### 19.2. Backups and restores are two distinct trust boundaries

Encrypting backups is insufficient if any admin can restore and decrypt them; deleting a database row does not remove past snapshots. Threat models must check:

- Who can create, read, download, or restore backups?
- Which keys decrypt them; if keys are lost, how is recovery handled?
- Are copies replicated to other regions or partners?
- How are retention and exceptions decided?
- On restore, is deleted/expired state **reapplied** before traffic is served?

Never destroy shared encryption keys recklessly just to “delete one record,” rendering still-needed legitimate data unreadable.

### 19.3. Exports are a distinct access path from view APIs

A dashboard viewer may need metrics while **needing no raw dataset download rights**. Threat models must inspect:

- Export fields/rows, batch sizes, and time ranges.
- Actors, purposes, recipients, and download links.
- Where files are stored, for how long, and whether copies spread via email/tickets.
- Whether query/body parameters can widen scope.
- Whether audit metadata is captured without copying real exported records into logs.

### 19.4. Staging/test is not “safe because it isn’t customer-facing”

Production data copied to staging may be accessible to developers, test vendors, or CI logs. Prefer **synthetic fixtures** mirroring business structure; if transformed real data is strictly required, assess residual risk, permissions, and TTLs—don’t just swap names and emails.

### 19.5. Data deletion is more than a SQL DELETE

Examine caches, search indexes, queues, DLQs, logs, exports, archives, backups, warehouses, vendors, and tests. Deletion capabilities vary by store; **document exceptions and remediation plans**, never promising “instant total deletion” without proof.

## 20. Assessing impact on affected individuals

Security does not protect organizational assets alone. Data-centric threat modeling must ask **what can happen to individuals** if data is exposed, inaccurate, linked, or used out of purpose.

### 20.1. Potential forms of harm

- **Contact/location exposure:** unwanted outreach or inference of home/movements.
- **Behavioral history exposure:** profiling, surveillance, or inferring sensitive attributes.
- **Inaccurate data:** misdelivery, denial of service, wrong billing, or flawed decisions.
- **Sensitive-state detection:** inferring a person’s inclusion in a specific dataset or program.
- **Loss of control:** onward-transferred data difficult to locate or govern.
- **Inability to correct/delete per valid process:** stale copies keep driving wrong decisions or outliving relevance.
- **System disruption:** data unavailable when needed for essential transactions.

### 20.2. Do not assume everyone experiences identical impact

The same field causes vastly different harm depending on context, granularity, subject vulnerability, and combinability. Using a delivery address once to drop off a parcel differs from publishing a long-term location history.

Privacy impact should not be modeled solely by **byte count** or **user count**. Contextual sensitivity, vulnerable populations, persistence, and recoverability must be weighed with accountable owners.

### 20.3. Legal obligations require dedicated verification

No universal rule dictates that all personal data shares one consent mechanism, fixed retention limit, or standard penalty. Threat models should log **conditions and obligations requiring review**, linking to authorized team assessments rather than substituting for legal counsel.

## 21. Tracking assumptions, decisions, tests, and drift

A DFD goes stale quickly as systems evolve. Define **review triggers**:

- Adding fields, API endpoints, event consumers, Kafka topics, or table joins.
- Adding recipients/vendors/subprocessors, export paths, or new purposes.
- Changing schemas, serializers, middleware, logging, or APM/tracking SDKs.
- Reusing an identifier/pseudonym across multiple purposes.
- Moving datastores, changing KMS/IAM/key scopes, or encryption mechanisms.
- Modifying retention, backups, restores, deletion workflows, or data requests.
- Copying production into staging, test, or vendor environments.
- Security/privacy incidents, audit findings, or new user-right demands.

### 21.1. “Approved” is not synonymous with “Verified”

- **PROPOSED:** threat and control are proposed.
- **APPROVED:** authorized owner approved design/scope.
- **IMPLEMENTED:** control implemented in a specific version.
- **VERIFIED:** test evidence confirmed in a specific environment, scope, and date.
- **STALE:** schema, purpose, recipient, or assumptions have changed.
- **EXCEPTION:** approved exception with limits, expiry, and compensating controls.

Never mark “Verified” based solely on a policy document or tests from a different environment.

### 21.2. Practical tracking metrics

- % of data flows with clear purpose, owner, field list, and trust boundaries.
- Count of uninventoried assets, recipients, or SDKs.
- Count of risk scenarios with owner, control, test, and residual decision.
- Count of API/event contracts adding fields without review.
- Locations where raw payloads still appear in logs/exports/staging.
- Count of excessive read, detokenization, or export permissions.
- Volume of data/copies lacking retention/deletion paths.
- Pass rate of object/tenant isolation, log minimization, restore, and vendor-flow tests.
- Count of overdue `UNKNOWN`/`STALE`/`EXCEPTION` items.

**Do not optimize for “number of closed threats” while ignoring real risk.** A threat marked “mitigated” without tests or with lingering historical copies remains unresolved.

## 22. End-to-end case study: checkout → delivery → analytics

### 22.1. Hypothetical system

An e-commerce platform comprises:

1. **Checkout UI:** captures recipient info, save-address option, and options unrelated to delivery.
2. **Order API / DB:** stores order status and fulfillment details.
3. **Shipping Worker:** dispatches shipping details to Carrier A.
4. **Payment Service:** processes transactions and stores reconciliation IDs.
5. **Analytics Pipeline:** tracks checkout completion rate by app version.
6. **Log/Trace/APM:** captures operational events, errors, and latencies.
7. **Backups, CSV exports, staging:** copies serving distinct purposes.

**Core purposes:** order creation, shipping arrangement, payment processing, and operational metrics **as separate flows**—never lumped into “process all customer data.”

### 22.2. Simplified segmented DFD

```mermaid
flowchart TD
    U[Checkout UI] --> O[Order API]
    O --> D[(Order DB)]
    O --> P[Payment Adapter]
    D --> S[Shipping Worker]
    S --> C[Carrier API]
    O --> E[Analytics Projection]
    E --> A[(Analytics Warehouse)]
    D --> B[(Encrypted Backup)]
    D --> T[Policy-governed Test Fixtures]
    O --> L[(Operational Log)]
    P --> L
    S --> L
    A --> R[BI Dashboard]
```

Flows must be supplemented with field-level mapping tables in a live environment.

### 22.3. Threats uncovered in workshop

| ID | Scenario | Analysis | Proposed control |
|---|---|---|---|
| `S-01` | UI pre-enables saving address | Saves to profile outside current order need if unreviewed | Default review, separate profile-saving purpose |
| `S-02` | Order API serializes full `Customer` | Shipping gets birth date/preferences needlessly | Purpose-scoped DTO, allowlist |
| `S-03` | Carrier A queries Carrier B’s order | Object/tenant authorization may be missing | Identity + assignment check, negative tests |
| `S-04` | Payment Adapter logs raw response | Logs contain transaction data/secrets | Error codes, minimal metadata |
| `S-05` | Analytics uses global `customer_id` | Joins behavior with personal profile | Aggregate or scoped pseudonyms |
| `S-06` | APM captures full URL/query | Data copied to external vendor | Disable body/query capture, vendor config tests |
| `S-07` | CSV export has no row cap | Staff can download orders in bulk | Role/row/field/batch/export controls |
| `S-08` | Backup restore revives deleted data | Violates lifecycle and valid processing expectations | Restore reconciliation, retention plan |
| `S-09` | Staging uses production dump | Developers and QA access real personal data | Synthetic fixtures, isolated permissions/keys |
| `S-10` | Partner uses contact phone for ads | Purpose creep, onward use | Permitted-use policy, contracts, reviews |

### 22.4. Priority decision for S-02: Order API over-sharing

**Issue:** the source holds full `CustomerEntity`, Shipping Worker needs only active delivery fields, yet events or API responses carry excess data.

**Primary avoidance:** never transmit the entity; build `ShippingRequest` with only `shipment_ref`, name, contact, and needed address. Enforce assignment-based row scoping.

**Protective controls:** workload authentication, per-order authorization, transport protection, export permissions/retention, and no raw payload logging.

**Evidence:** field-allowlist contract tests, cross-carrier negative tests, log/trace tests, consumer audits, and policy-compliant export TTLs.

**Residual risk:** Authorized Carriers still hold plaintext required to deliver. Must govern **recipient usage conditions and lifecycle**—closing API tests does not end all risk.

### 22.5. Priority decision for S-05: overly identifiable analytics

If only checkout completion rate per app version is needed, emitting post-aggregation metrics suffices:

```json
{
  "metric_name": "checkout_completion",
  "period": "2026-W48",
  "app_version": "2.5.0",
  "started": 12500,
  "completed": 10300
}
```

Numbers are **hypothetical**, not production metrics. This design avoids emails, phones, and customer IDs on dashboards. Still verify small groups, drill-down access, source data at the aggregator, and retention.

If measuring **returning users** is genuinely required, consider period/purpose-scoped pseudonyms and re-evaluate linkability risks rather than injecting global IDs.

### 22.6. When identifiable data cannot be eliminated

Carriers need full addresses for assigned orders. When identifiable data is unavoidable:

- Transfer only at the **needed business moment**.
- Transfer only **orders currently assigned** to that carrier.
- Include only **fields needed for dispatch**.
- Use authenticated channels, encrypted as appropriate.
- Block broad exports/debugging and prohibit reuse for other purposes.
- Define retention/offboarding and recipient copy disposal.

**Threat modeling does not strip products of functionality**; it forces organizations to justify retaining plaintext and block unnecessary propagation.

## 23. Practice exercise: threat modeling a delivery report export flow

**Scenario:** The Logistics team wants CSV downloads of delivery statuses. Currently the CSV runs `SELECT *` on the orders table, pulling recipient, address, phone, notes, order ID, status, timestamps, and amount. Some BI and Support staff hold export rights. Files sit in object storage with long-lived download links; service logs record filenames and raw exceptions. Staging copies production for testing.

### 23.1. Tasks

1. Write **purpose statements** for two distinct needs: calculating delivery success rates vs. resolving a specific delivery issue.
2. Select **in-scope assets**: source tables, export jobs, objects, download links, logs, caches, archives, backups, staging, and external recipients if any.
3. Draw a **DFD** marking at least **three trust boundaries**, including server→downloader and production→staging.
4. List data categories, direct/indirect identifiers, labels needing review, and copies.
5. Describe at least **eight threat scenarios**, mixing security (wrong-object access, token leaks) and privacy (purpose creep, over-collection, linkability, long retention).
6. For each threat, state **actor, weakness, operation, impact**—never just “PII leak.”
7. Propose **non-sharing or aggregation** options prior to masking, encryption, and IAM.
8. Design **two distinct export contracts** for BI vs. Support, bounding fields, rows, duration, and permissions.
9. Describe how to detect and remediate raw logs, stale files, expired links, backup restores, and production fixtures.
10. Draft a **risk register** for two top threats with owners, residual risk, assumptions, tests, and review triggers.
11. Write at least **ten test cases** covering field/row auth, purpose, expired links, schema changes, logs, collectors, exports, restores, and vendors.
12. Explain which triggers force risk re-evaluation without inventing universal legal deadlines or obligations.

### 23.2. Illustrative solution: purposes and contracts

**BI purpose:** “Compute total orders, successful deliveries, and rates by week, carrier, or broad region for operational tracking.” Can use **aggregates**, avoiding person-level CSVs altogether.

**Support purpose:** “View needed fields to resolve an assigned delivery case, bounded by records, viewers, and access window.” May require address/phone for a **specific order**, never a full-system export.

| Consumer | Output | Proposed fields | Disallowed by default |
|---|---|---|---|
| BI | Period/carrier stats | Week, carrier code, count, success count | Phone, address, notes, raw user ID |
| Support | Resolve one order/case | Shipment ref, status, delivery info needed for case | Full purchase history, all orders, marketing fields |
| SRE | Investigate export errors | Job ref, error code, duration, record count | Row contents inside files |
| Staging/Test | Test pipeline | Synthetic fixtures and fake CSVs | Production dumps / raw customer data |

### 23.3. Illustrative solution: threats and tests

| Threat | Control | Evidence |
|---|---|---|
| BI downloads CSV with addresses | Server-side aggregation and separate DTO | Contract tests with no identifier columns |
| Support exports all orders | Row/object authorization, limits | Negative tests on unauthorized orders |
| Download link lives too long or leaks | TTL and policy-enforced link/file permissions | Expiry tests, download audits |
| Logger writes raw rows | Log allowlists, never serialize exceptions/requests | Error-path tests using synthetic fixtures |
| Restore revives expired CSVs | Lifecycle/restore reconciliation | Restore exercises and reports |
| New field auto-appears | Ban `SELECT *`, schema diffs | Tests adding fake sensitive columns |
| Staging gets production | Synthetic fixtures, isolated IAM and storage | Test/environment config reviews |
| Vendor gets out-of-purpose data | Recipient reviews, allowlists, onward-sharing rules | Contract + integration tests |
| Export carries joinable IDs | Strip identifiers/granularity; evaluate pseudonyms/aggregates | Linkability assessments |
| Viewer user performs bulk export | Separate view and export permissions | IAM/auth negative tests |

**Exercise conclusion:** Design should not start with “encrypt the whole CSV and let everyone download it.” For BI, **eliminate person-level data completely**. For Support, restrict to **an assigned case**, backed by server-side authorization and dedicated lifecycles.

### 23.4. Self-assessment criteria

The solution succeeds when it specifies:

- Per-flow purposes and data subjects, avoiding overly broad catch-all purposes.
- Assets, trust boundaries, plaintext locations, and all copies.
- Both security and privacy threats, including accidental failures.
- Clear cause-and-effect chains per scenario.
- Controls prioritizing **eliminating/reducing data first**, then protection and observation.
- Residual risks and test evidence with owners/versions.
- Retention, deletion, and restore rules per policy, without guessing universal timelines.

## 24. Common mistakes

| Mistake | Problem | How to improve |
|---|---|---|
| “Threat modeling = drawing a network diagram.” | Omits data fields and purposes | DFDs annotated with fields, actors, recipients, lifecycles |
| “Just list external hackers.” | Misses misconfigurations, defaults, authorized users, vendors | Include abuse/misuse/failure cases |
| “TLS/TDE equals privacy by design.” | Data can still be overcollected or overshared | Data minimization and object/field authorization |
| “A RESTRICTED label is enough.” | Badges don’t enforce permissions or retention | Map labels→controls and verify in practice |
| “Logs aren’t data assets.” | Raw payloads duplicate across observability systems | Inventory, log allowlists, retention |
| “Pseudonyms are anonymous.” | Mappings and quasi-identifiers remain | Assess linkability and re-identification |
| “Hashing email removes identity.” | Unkeyed hashes can be matched/reversed | Scoping, key management, field reduction |
| “Everyone at the company shares one trust level.” | Internal over-access | Boundaries by role, service, and purpose |
| “API scopes are enough.” | Callers read other people’s orders | Object/tenant/field checks |
| “`SELECT *` speeds up development.” | New fields silently propagate to recipients | Explicit projections/DTOs |
| “Default-true consent means the user chose.” | False semantics/provenance | Tri-state tracking, choice provenance, default reviews |
| “Fixing code clears old logs.” | Collectors/archives/backups still hold them | Historical remediation and lifecycles |
| “Encrypted backups can be kept forever.” | Expands copies and expired-data resurrection | Retention, restore/delete policies |
| “Tests are password-protected so prod dumps are fine.” | Test environments have broader access | Synthetic data and reviewed exceptions |
| “Minimize logs by turning off all audits.” | Destroys detection and investigation | Minimal audit events with integrity/retention |
| “Threat modeling is done once.” | Schemas, SDKs, recipients, and purposes change | Review triggers and versioning |
| “Numeric risk scores are precise.” | Built on unverified data/assumptions | Justified qualitative ratings; track UNKNOWNs |
| “Accepted risk means do nothing.” | Exceptions lack owners/deadlines | Compensating controls, approvers, reviews |
| “Deleting mapping deletes all data.” | Datasets, logs, exports/backups stay linkable | Data maps and per-asset deletion |
| “Revoking API deletes vendor data.” | Recipients keep caches/exports/backups | Offboarding, permitted use, retention |
| “Dashboard shows numbers only so API is safe.” | Clients/CSVs may still pull raw data | Server aggregation and export controls |
| “Measure only legal fines.” | Ignores harm to individuals | Assess privacy, CIA, business, and obligation impacts |

## 25. Data threat modeling checklist

- [ ] Feature, scope, release/schema/policy version, and owner defined.
- [ ] Specific purpose statements cover **collection, processing, sharing, and storage**.
- [ ] Field/dataset inventory covers sources, categories, and classification status.
- [ ] DFD includes APIs, DBs, queues/DLQs, logs/traces, caches, warehouses, exports, vendors, backups, and staging.
- [ ] Trust boundaries marked across tenants, roles, services, environments, and organizations.
- [ ] Affected individuals, legitimate users, service accounts, partners, admins, and potential abusers listed.
- [ ] Confidentiality, integrity, availability, and privacy harms (linkability, detectability, unawareness, purpose creep) examined.
- [ ] Threats specify asset, actor/process, weakness, path, impact, and assumptions.
- [ ] Intentional abuse, misconfigurations, flawed defaults, and debug/error/retry paths covered.
- [ ] Evaluated **non-collection, deferral, aggregation, or removing sharing paths** before picking other controls.
- [ ] Server-side authorization enforces object, field, tenant, purpose, and recipient checks.
- [ ] Client-asserted labels, purposes, or tenants are never trusted unverified.
- [ ] APIs/events/exports enforce field allowlists and row scoping; full entities never serialized.
- [ ] Linkability reviewed across pseudonyms, indirect IDs, and rare attributes.
- [ ] Logs/SDKs/APM/SQL/DLQs exclude raw payloads and secrets beyond purpose.
- [ ] Backups, archives, caches, tests, and third parties have retention/deletion/restore paths.
- [ ] Shared data, onward sharing, offboarding, and granted access reviewed.
- [ ] Risk register documents justified impact/likelihood, residual risk, owner, and decision.
- [ ] `UNKNOWN`/`NEEDS_REVIEW` items clearly tracked—never assumed safe.
- [ ] Test cases use synthetic data, negative access checks, and multi-hop verification.
- [ ] Real-data logs are never stored as review evidence without valid basis/permissions.
- [ ] Re-evaluation triggers fire when adding fields, recipients, SDKs, purposes, schemas, keys, or retention changes.
- [ ] **APPROVED**, **IMPLEMENTED**, and **VERIFIED** distinguished via real evidence.
- [ ] Processing obligations under applicable rules routed to authorized specialists for assessment.

**Key takeaway:** **Threat modeling for data models how data can cause harm or be misused across its entire lifecycle**, not just finding API security bugs. Start from **purposes, assets, data flows, and trust boundaries**, evaluate **CIA, linkability/identifiability, and privacy harms together**, and **eliminate unneeded data while narrowing access, sharing, and lifespan** before adding defensive layers. Deliver a **risk register with owners, decisions, and test evidence**, spanning logs, backups, exports, partners, test data, retention, and deletion.
