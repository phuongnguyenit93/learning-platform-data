# Inventorying Critical Data, Authoritative Sources, and Owners

A service can be successfully deployed and still not be ready for operations if the team does not know where critical data resides, which system has authoritative write permissions, which components only hold copies, and who is responsible when data diverges. During an incident, failing to identify the authoritative source can cause operations teams to modify the wrong copy, overwrite newer data with stale data, or be unable to reconcile transactions. Therefore, inventorying data, identifying authoritative sources, and assigning ownership are part of the Operational Readiness Review (ORR).

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, data management connects to reliability, recoverability, security, consistency, incident response, and handover. This lesson guides how to identify critical data by service journey, map data producers and consumers, define the system of record for each data domain, assign data owner/steward/custodian roles, document flows and consistency rules, and assemble evidence for reviewers to verify.

## 1. Why Inventory Data Before Operations?

In a distributed system, the same information can appear in multiple places: transactional databases, read replicas, caches, search indexes, data warehouses, event streams, export files, or partner systems. Copies may be updated at different times and serve different purposes. Without clearly documenting each location's role, operators will struggle to know where changes are allowed and where data must be rebuilt from another source.

Data inventory helps answer these questions:

- Which data is essential for the service to deliver functionality or fulfill obligations?
- Where is the data created, who is allowed to write it, and which system has authority over each attribute?
- Which components store copies, caches, projections, or transformed data?
- Which flows does the data pass through, and which components depend on it?
- What levels of freshness, accuracy, and consistency must be achieved?
- If data is lost, diverges, or becomes inaccessible, who makes decisions and who performs recovery?
- Can we reconcile and prove that data has been fully recovered?

Not every table or file requires the same level of control. Teams should prioritize data affecting transactions, identity, access permissions, business state, integrity, retention obligations, or service recoverability.

### 1.1. Critical Data by User Journey

Start from the user journey and the outcome the user needs to receive, then trace the data supporting that outcome.

| Journey | Critical data | Risk if incorrect or lost |
|---|---|---|
| Login | User ID, credential reference, account status, session, and MFA state. | Users cannot access the system or accounts receive incorrect permissions. |
| Order placement | Order ID, line items, price at order time, order status, shipping address. | Incorrect, duplicated, missing, or unprocessable orders. |
| Payment | Payment intent/transaction ID, amount, currency, provider reference, reconciliation status. | Duplicate charges, lost transactions, or incorrect status display. |
| Inventory | SKU, available quantity, reservation, and movement record. | Overselling or inaccurate stock holds. |
| Access control | Principal, role binding, entitlement, and policy version. | Unauthorized access or valid users locked out. |
| Operational configuration | Feature state, routing rule, threshold, and version. | Inconsistent service behavior across replicas. |
| Audit | Actor, action, target, timestamp, and outcome. | Inability to investigate or prove an action occurred. |

### 1.2. Classification by Criticality

Data can be classified by impact if lost, corrupted, exposed, or unavailable:

| Reference level | Characteristics | Examples | Operational expectations |
|---|---|---|---|
| Critical | Directly affects transactions, identity, permissions, or legal obligations. | Payment transaction, order state, account identity. | Clear owner, integrity checks, backup/restore, reconciliation, and strict access control. |
| High | Necessary for important functionality, but can be regenerated or recovered from another source under defined conditions. | Search projection, inventory read model, customer preference. | Has lineage, freshness objective, rebuild procedure, and owner. |
| Operational | Supports monitoring, orchestration, and operations. | Queue metadata, job status, deployment state. | Has retention, traceability, and recovery guidance. |
| Derived / disposable | Can be regenerated from the authoritative source at acceptable cost and time. | Cache, temporary aggregation, precomputed view. | Identify regeneration source, invalidation conditions, and impact when lost. |

Specific level names and criteria depend on organizational policy. A copy may be derived data yet still be critical during recovery if rebuilding it takes many hours. Criticality must consider both business impact and the time required to rebuild.

## 2. Distinguishing Data Sources, Systems of Record, and Copies

Systems often have multiple data sources. It is important to define the role and authority of each source, not just list database names.

| Concept | Meaning | Example |
|---|---|---|
| **Data source** | Where data originates or is provided to a processing flow. | Partner API sending transaction status, application creating an order request. |
| **System of record (SoR)** | The system designated as the store for the official record of a specific data domain or attribute. | Order Service owns order status. |
| **Authoritative source** | The source recognized by the organization as having authority when determining the correct value for data or an attribute. | Payment ledger is the authoritative source for recorded payment status. |
| **Producer** | The component that creates or emits data. | Order API emits the `OrderCreated` event. |
| **Consumer** | The component that receives and uses data. | Inventory Service consumes `OrderCreated` to reserve stock. |
| **Replica** | A copy maintained from another source, usually for read scaling, availability, or partitioning. | Read replica of the order database. |
| **Cache** | A temporary store to reduce latency or query load. | Product information cache. |
| **Read model / projection** | Data transformed to serve queries or a business view. | Search index or customer order history. |
| **Data warehouse / lake** | A central repository aggregating data for analytics, reporting, or data processing. | Revenue aggregation data warehouse. |

### 2.1. Authoritative Sources Must Be Defined by Domain or Attribute

There is not always a single database acting as the authoritative source for an entire entity. A customer record may contain identity details owned by Identity Service, shipping addresses managed by Customer Profile Service, and loyalty tier status decided by Loyalty Service. In such cases, authority must be defined by domain or attribute, along with how they are aggregated into a single view.

Example with orders:

- Order Service is the authoritative source for order lifecycle state.
- Payment Service or ledger is the authoritative source for recorded payment transaction status.
- Inventory Service is the authoritative source for reservations and stock quantity by SKU.
- Search index is only a projection serving search and must not be used to decide payment status.

When two sources conflict, do not mechanically pick the newer record by timestamp. Decisions must rely on designed ownership rules, transaction semantics, event versions, idempotency, and reconciliation.

### 2.2. Copies Do Not Have Arbitrary Write Authority

Read replicas, caches, search indexes, and data warehouses are usually not places to modify core business data. If an operator directly edits a projection, the change may be overwritten when the pipeline re-runs or cause divergence between systems.

Before modifying data, determine:

1. Which system is the authoritative source for the affected attribute?
2. Is there a supported API or workflow to modify the data?
3. Does the change require audit, approval, or dual control?
4. Are copies updated via events, CDC, batch, or rebuild?
5. Which consuming systems need reconciliation after the fix?

If data in a projection is wrong, the typical remediation is to fix the source or pipeline and then replay/rebuild the projection following the procedure. The exact approach depends on replay capability, idempotency, and event retention.

## 3. Mapping Data Flows and Lineage

Data lineage describes how data is created, transformed, transmitted, and used across components. Lineage can be at the system, dataset, table, event, or attribute level. The level of detail should match risk and investigation needs.

A flow map should show:

- Originating source and first write point.
- APIs, events, message topics, CDC, batch, or ETL transporting the data.
- Validation, enrichment, masking, aggregation, and transformation steps.
- Systems storing the primary record, replicas, caches, projections, and archives.
- Critical consumers and the actions they take.
- Latency, ordering, retries, deduplication, and error-handling mechanisms.
- Integrity check, reconciliation, and audit points.

```mermaid
flowchart LR
    U[Checkout API] --> O[(Order SoR)]
    O --> E[OrderCreated event]
    E --> I[Inventory Service]
    E --> P[Payment Orchestrator]
    O --> R[(Read replica)]
    R --> H[Order History API]
    E --> S[CDC / Analytics pipeline]
    S --> W[(Data Warehouse)]
    P --> L[(Payment Ledger SoR)]
    L --> Q[Payment status event]
    Q --> O
```

This diagram is illustrative only. For a real service, clearly document data direction and the authority of each component. For example, Payment Service emits payment status; Order Service may update the overall order status based on events, but must not infer that a request timeout means payment failed.

### 3.1. Specify Flow Types

| Flow type | Characteristics | Risks to document |
|---|---|---|
| Synchronous API | Caller waits for response from provider. | Timeout, retry, partial failure, and indeterminate state. |
| Event/message | Producer emits event, consumer processes asynchronously. | Duplicates, out-of-order delivery, consumer lag, and poison messages. |
| Change Data Capture (CDC) | Captures changes from database logs or equivalent mechanisms. | Replication lag, schema changes, and checkpoint failures. |
| Batch/ETL | Reads, transforms, and writes data on a schedule or in batches. | Duplicate jobs, late-arriving data, partial loads, and reruns. |
| Replication | Synchronizes records across nodes/regions. | Lag, split-brain, conflicts, and failover behavior. |
| Cache refresh | Refreshes temporary copies. | Stale data, invalidation races, and cache stampedes. |

### 3.2. Important Metadata for a Flow

Each flow should document source, destination, protocol, schema/version, trigger, frequency or throughput, expected latency, ordering guarantee, delivery semantics, retry/DLQ, owner, and verification method. For critical flows, explicitly state how far the producer can continue if a consumer is slow and where backlog is stored.

### 3.3. Data Dependencies and Cascading Impact

A dataset may be used by multiple services. When schema or semantics change, impact can ripple to unknown consumers. The inventory should record primary consumers and how to discover other consumers, such as schema registries, access logs, query logs, or API contracts. Before deprecating a field or changing a data type, check active consumers and versions in use.

## 4. Assigning Data Ownership and Responsibilities

A critical dataset must have an accountable person or role. "Platform Team" or "Engineering" is too generic if it does not indicate who decides definitions, access rights, quality, and incident handling.

### 4.1. Key Roles

| Role | Primary responsibilities | Example decisions |
|---|---|---|
| **Data owner** | Ultimately accountable for purpose, definition, criticality, usage rights, and risk of the data domain. | Who can use payment data? Which field is the official status? |
| **Data steward** | Maintains definitions, metadata, quality rules, classification, and divergence-handling procedures. | What are the validation rules for currency, valid states, and duplicate keys? |
| **Data custodian / platform owner** | Manages storage infrastructure, backups, access control, encryption, retention, and technical recovery. | Where to restore the database, what permissions are allowed, and how long are audit logs retained? |
| **Service owner** | Accountable for the service using or providing data in an operational context. | Can the service continue operating when the data store degrades? |
| **Producer owner** | Ensures data is created/emitted with the correct schema and semantics. | Does the event have the right version, key, and timestamp? |
| **Consumer owner** | Ensures consumption, retry, deduplication, and data processing comply with the contract. | Does the consumer handle duplicate or out-of-order events safely? |
| **Security / privacy** | Guides security controls, access rights, sensitive data handling, and protection requirements. | Is masking, encryption, auditing, or access restriction required? |

In smaller teams, one person may hold multiple roles. Even so, separate business decision-making responsibility from platform operational responsibility. A database administrator is not automatically the person authorized to decide the business meaning of data.

### 4.2. Reference RACI

| Activity | Data owner | Data steward | Custodian/platform | Service owner | Security/privacy |
|---|---|---|---|---|---|
| Define data and authoritative source | A | R | C | C | C |
| Classification and quality rules | A | R | C | C | C |
| Technical backup/restore | C | C | R/A per organizational model | C | C |
| Grant data usage access | A | C | R | C | C |
| Investigate business divergence | A | R | C | R | C |
| Investigate data/infrastructure loss | C | C | R | A/R | C |
| Schema/contract changes | A | R | C | R | C |
| Accept data risk | A or delegated decision authority | C | C | C | C |

This RACI is only an example to start discussion. The organization must designate a single ultimately accountable person for each critical decision; do not assign A to multiple roles without an arbitration rule.

### 4.3. Owners Must Be Actionable

An owner's name in a catalog is insufficient if that person lacks authority to coordinate or cannot be reached. For each owner, document the team, contact channel, backup contact, decision scope, and escalation path. For critical data, define who can approve emergency changes, restores, corrections, or replays.

## 5. Required Metadata in a Data Inventory

A data inventory is a searchable catalog used to understand data, storage locations, permissions, quality, and dependencies. Actual data values or customer records do not need to be placed in the inventory.

Metadata fields to consider:

| Group | Metadata fields | Purpose |
|---|---|---|
| Identification | Dataset/entity name, ID, domain, description, schema/version. | Know which data type and version are being referenced. |
| Business | Business purpose, criticality, user journey, process owner. | Understand what function the data supports and the impact of failure. |
| Ownership | Data owner, steward, custodian, producer/consumer owner, contact. | Know who makes decisions and who handles operations. |
| Authority | System of record, authoritative attributes, write path, correction process. | Know where authority lies and how to fix properly. |
| Storage | Database/bucket/topic/table, region, environment, replica/cache. | Know where data resides and what copies exist. |
| Flow/lineage | Producer, consumer, transformation, transport, schedule. | Trace flows and change impact. |
| Consistency | Consistency model, ordering, idempotency, freshness, replication lag. | Know required consistency level and acceptable lag. |
| Quality/integrity | Validation rules, uniqueness, referential integrity, reconciliation. | Verify data is accurate and complete. |
| Security/privacy | Classification, sensitivity, access group, encryption, masking. | Protect data and restrict usage. |
| Lifecycle | Retention, archive, deletion, legal hold, backup. | Manage data from creation to deletion. |
| Recovery | RPO, RTO, backup source, restore procedure, rebuild strategy. | Assess recoverability. |
| Observability | Freshness metric, lag, error count, reconciliation status, alert. | Detect delayed, missing, or incorrect data. |
| Evidence | Catalog link, schema registry, backup report, test result, last review. | Enable reviewers to verify claims. |

Select metadata based on risk. For a rebuildable cache, owner, source, TTL, invalidation, and rebuild procedure may matter more than long-term retention. For a payment ledger, integrity, audit, access, retention, reconciliation, and restore evidence are typically more important than generic storage descriptions.

### 5.1. Sample Data Inventory

| Data ID | Domain / dataset | Authoritative source | Owner | Primary consumers | Criticality |
|---|---|---|---|---|---|
| DATA-ORD-01 | Order state | Order Service database | Commerce Data Owner | Order API, History, Fulfillment | Critical |
| DATA-PAY-02 | Payment ledger | Payment Ledger | Payments Data Owner | Reconciliation, Order Orchestrator | Critical |
| DATA-INV-03 | Inventory reservation | Inventory Service | Supply Data Owner | Checkout, Fulfillment | Critical |
| DATA-CAT-04 | Product search projection | Catalog source → Search index | Catalog Data Owner | Search API | High / derived |
| DATA-ANA-05 | Sales aggregate | Warehouse pipeline | Analytics Data Owner | Reporting | Operational / derived |

The names above are examples. In a real inventory, each record should link to its schema, storage location, environment, region, lineage, retention, access policy, and review date.

### 5.2. Sample Metadata YAML

```yaml
data_asset:
  id: DATA-ORD-01
  name: order_state
  domain: commerce
  description: Official lifecycle state of an order
  criticality: critical
  system_of_record:
    service: order-service
    datastore: orders-primary
    authoritative_attributes:
      - order_status
      - order_total
      - order_version
  ownership:
    data_owner: commerce-data-owner
    steward: commerce-data-steward
    custodian: database-platform
    service_owner: commerce-service-owner
  consumers:
    - fulfillment-service
    - order-history-api
    - customer-notification
  consistency:
    model: authoritative-write-with-eventual-read-models
    read_your_writes: true
    read_model_freshness_target: "5 seconds"
  integrity:
    rules:
      - order_id_unique
      - order_total_matches_line_items
      - state_transition_valid
  recovery:
    rpo: "5 minutes"
    rto: "30 minutes"
  lifecycle:
    retention_policy: "commerce-order-retention-policy"
  evidence:
    schema: "schema-registry/order-state/v3"
    lineage: "catalog/commerce/order-state"
    last_reviewed: "2026-12-01"
```

This is a metadata example, not a mandatory schema. RPO/RTO and freshness targets must be defined according to actual requirements. Do not include personal data, credentials, or business records in catalog files unless necessary.

## 6. Defining Consistency and Data Quality Rules

Knowing the authoritative source is not enough; the team must also understand how copies are updated and how long users might observe stale data. The consistency level must match business semantics.

### 6.1. Common Consistency Models

| Model | Meaning | Potentially suitable use cases |
|---|---|---|
| Strong consistency | After a write completes per contract, subsequent related reads observe the latest value per the system model. | States requiring immediate transaction or access control decisions. |
| Eventual consistency | If no new updates occur and the system continues operating, replicas converge after some time. | Search indexes, analytics projections, or read models with freshness objectives. |
| Read-your-writes | A client reading back sees changes it just wrote within the guaranteed scope. | Profile updates or user states needing immediate visibility to the actor. |
| Monotonic reads | A client does not observe data regressing to an older version within the same guaranteed context. | Timelines or transaction statuses read across multiple replicas. |
| Causal consistency | Causally related operations are observed in corresponding order. | Event flows or distributed data with dependency relationships. |

These are model-level concepts. Databases and messaging systems may provide different guarantees per transaction, session, key, region, or configuration. Do not label an entire application "strong" or "eventual" if different read/write paths have different semantics.

### 6.2. Freshness and Replication Lag

Freshness describes whether data is recent enough for its intended use. Replication lag or consumer lag is the delay between the source and a replica/consumer. A read model may tolerate a few seconds of lag, whereas payment status or access revocation may require tighter bounds.

For each copy, document:

- Authoritative source and synchronization method.
- Target latency and alert threshold.
- How lag is measured (timestamp, offset, sequence/version, or watermark).
- Behavior when lag exceeds threshold: display a stale marker, read from source, wait, or reject operation.
- How to rebuild/replay and verify data after recovery.

Do not rely solely on timestamps if clocks across systems can drift. Offsets, transaction sequences, or versions issued by the source can be more reliable for comparing progress.

### 6.3. Integrity and Data Quality Rules

Common rules:

- **Completeness:** required fields or records are not missing.
- **Uniqueness:** keys or identifiers do not create duplicate records beyond permitted rules.
- **Validity:** values fall within valid domains, schemas, or states.
- **Consistency:** related fields and systems do not contradict business rules.
- **Referential integrity:** references point to existing and valid entities.
- **Accuracy:** data accurately reflects real-world business events or entities.
- **Freshness:** data is updated within the required timeframe.
- **Reconciliation:** aggregations or comparisons between source and copies match per criteria.

A good rule must specify scope, calculation method, threshold, frequency, owner, and action on violation. For example, `order_total_matches_line_items` must define how tax, discounts, shipping fees, and rounding are calculated; otherwise, two systems may produce different results while both thinking they are right.

## 7. Defining Write Authority and Conflict Handling

One of the biggest risks is allowing multiple components to write the same attribute without arbitration rules. The inventory must clearly specify write authority and conflict resolution.

### 7.1. Single-Writer and Multi-Writer

- **Single-writer:** a designated system/leader handles authoritative writes for a domain or partition. Other consumers send commands or events to that source.
- **Multi-writer:** multiple nodes or systems can write; requires conflict resolution, versioning, causal ordering, or clear business rules.

Multi-writer is not automatically wrong, but it increases complexity. Teams must identify possible conflicts, how they are detected, who decides the correct value, and how lost updates are prevented. Last-write-wins may be unsuitable for financial data or business state if timestamps do not reflect true event order.

### 7.2. Versions, Optimistic Concurrency, and Idempotency

Version or sequence numbers help detect updates based on stale records. Optimistic concurrency can reject a write if the current version differs from the version read by the caller. Idempotency keys ensure a retried operation does not create duplicate side effects.

For events, include event ID, aggregate/entity ID, version/sequence, event time, and schema version. Consumers should have deduplication mechanisms and handle out-of-order events per contract. Not every broker guarantees end-to-end exactly-once; document actual delivery semantics and how the application achieves the desired business outcome.

### 7.3. Reconciliation

Reconciliation compares sources or copies to detect discrepancies. The process must define:

- Which source is considered authoritative for comparison.
- Matching keys and data windows.
- How late-arriving events and in-flight transactions are handled.
- Discrepancy thresholds and error classifications.
- Who approves corrections and how they are audited.
- How resolution of discrepancies is confirmed.

Do not automatically overwrite data simply because two systems differ. First determine whether the difference is acceptable lag, incomplete in-flight data, duplication, a transformation bug, or a true divergence.

## 8. Data Classification, Protection, and Lifecycle

The data inventory must record data classification and associated controls. Data may contain public, internal, confidential business, personal, authentication, or retention-obligated information. Classification must follow organizational policy and applicable regulations.

Questions to answer:

- Is the data sensitive or personally identifiable?
- Who is allowed to read, write, export, or delete it?
- Is encryption at rest/in transit, masking, or tokenization required?
- Which access and modification events must audit logs retain?
- How long is the data kept, and when is it archived or deleted?
- Are there legal holds, data residency, or deletion requirements across copies?
- Do backups, replicas, caches, and warehouses follow the same retention rules?

Deleting data from the primary source does not mean the data has disappeared from all copies. Understand retention across backups, archives, CDC logs, analytics, exports, and caches. Deletion procedures must define how copies are handled and when data expires per policy.

## 9. Pre-ORR Data Inventory Process

### Step 1: Lock Service Scope and Journeys

Document the service, release, environment, critical functions, and user journeys. Identify business states or data whose loss/corruption would affect availability, integrity, security, or recoverability.

### Step 2: Collect Dataset/Entity List

Gather information from schemas, database catalogs, event/topic registries, API contracts, object storage, config catalogs, data pipelines, and maintained architecture documentation. List critical datasets with description, schema/version, storage location, and environment. Do not stop at database names; identify meaningful entities or data domains.

### Step 3: Determine Authoritative Source and Write Authority

For each domain or attribute, determine the SoR, components allowed to write, official modification paths, transaction boundaries, and conflict resolution rules. Explicitly state whether replicas/caches/projections are copies only or hold any special role.

### Step 4: Map Lineage and Consumers

Trace data from producer through API/event/CDC/batch to storage and consumers. Record schema, version, ordering, delivery semantics, retries, lag, and owner. Identify critical consumers that could be impacted by schema or data changes.

### Step 5: Assign Owners and Stewards

Select a data owner with business authority, a steward to maintain metadata/quality, and a custodian to manage the platform. Confirm contact details, backup contacts, decision authority, and escalation.

### Step 6: Define Consistency and Quality Objectives

Record consistency models per read/write flow, freshness targets, integrity rules, reconciliation cadence, duplicate/out-of-order behavior, and alert thresholds. Link objectives to appropriate SLIs/SLOs or acceptance criteria.

### Step 7: Review Lifecycle, Access, and Recovery

Confirm classification, access policy, encryption, audit, retention, backup, RPO/RTO, restore tests, and rebuild procedures. Ensure critical data can be recovered and reconciled within approved objectives.

### Step 8: Verify Evidence

Reviewers verify schemas/catalogs, policies, lineage, backup/restore results, quality metrics, and reconciliation evidence. Distinguish current evidence from unimplemented design documents.

### Step 9: Record Gaps and Decisions

Each gap needs an impact level, owner, due date, action, and closure criteria. If an authoritative source has not been determined or critical data lacks an owner, document the readiness impact and escalate to the appropriate decision owner.

## 10. Evidence to Retain in the ORR Package

| Group | Evidence | What reviewers need to verify |
|---|---|---|
| Data inventory | Catalog/dataset list with owners and classification. | Critical datasets are identified and have owners. |
| System of record | Architecture decision, data contract, or service ownership record. | Authoritative source and write authority are clear for each domain/attribute. |
| Schema and contract | Schema registry, API/event contracts, version policy. | Producers/consumers share the same semantics and changes are controlled. |
| Lineage | Flow diagrams, CDC/ETL metadata, consumer list. | Producers, transforms, storage, and consumers are traceable. |
| Consistency | Semantics documentation, freshness/lag dashboards, and tests. | Consistency meets journey needs and divergence is detected. |
| Data quality | Validation rules, integrity checks, and reconciliation reports. | Critical rules are enforced and have error-handling owners. |
| Ownership | Owner/steward/custodian list, contacts, and RACI. | Decision authorities and operators are identified. |
| Access/security | Access policy, encryption, audit, masking, and reviews. | Data is accessed only per permissions and is protected. |
| Lifecycle | Retention/deletion policy and archive/backup scope. | Data and copies are managed through their proper lifecycle. |
| Recovery | Backup reports, restore tests, RPO/RTO, and rebuild procedures. | Critical data can be recovered and verified. |
| Operations | Runbooks for drift, lag, duplicates, replay, and corrections. | On-call staff know how to investigate without modifying the wrong source. |

The evidence register should record ID, related criterion, source, timestamp, environment, owner, reviewer, and limitations. Do not include real customer data, passwords, tokens, or private keys in the ORR package. Use anonymized sample data or metadata sufficient for verification.

### 10.1. Sample Data Ownership Matrix

| Data domain | System of record | Data owner | Steward | Custodian | Escalation |
|---|---|---|---|---|---|
| Orders | Order Service DB | Commerce Data Owner | Order Steward | Database Platform | Commerce on-call |
| Payments | Payment Ledger | Payments Data Owner | Payments Steward | Payments Platform | Payments incident lead |
| Inventory | Inventory Service DB | Supply Data Owner | Inventory Steward | Database Platform | Supply on-call |
| Identity | Identity Provider | Identity Data Owner | IAM Steward | Security Platform | Security on-call |

### 10.2. Sample Evidence Record

```yaml
evidence_id: EV-DATA-001
criterion_id: ORR-DATA-OWNERSHIP-01
asset_id: DATA-ORD-01
title: Authoritative source and owner of order state
source: "Catalog / architecture decision / schema registry reference"
captured_at: "2026-12-01T10:00:00+07:00"
scope:
  environment: production
  service: order-service
  dataset: order_state
evidence_owner: commerce-data-steward
reviewer: orr-reviewer
result: accepted
limitations:
  - "History read model has eventual consistency lag per its own objective"
```

This is an illustrative structure. `source` should point to an accessible and authoritative internal source; do not use placeholders in actual review packages.

## 11. End-to-End Example: Order and Payment Data

Suppose an e-commerce system has Checkout API, Order Service, Payment Service, Inventory Service, Search/History projections, and a Data Warehouse.

### 11.1. Identifying Authoritative Sources

| Data | Authoritative source | Copies/consumers | Key rules |
|---|---|---|---|
| Order state | Order Service database | Order History, Fulfillment, Warehouse | Only Order Service updates state per approved state machine. |
| Payment transaction | Payment Ledger | Order Orchestrator, Reconciliation, Warehouse | Payment status is determined from provider/ledger; timeout does not mean failure. |
| Inventory reservation | Inventory Service | Checkout, Fulfillment | Reservations have expiry and release/commit rules. |
| Product search document | Catalog source → Search index | Search API | Index is a projection and can be rebuilt from catalog. |
| Sales aggregate | Order/Payment events → Warehouse | Reporting | Analytics data has its own freshness target and is not used as real-time transaction state. |

### 11.2. Indeterminate Status Case

Checkout sends a payment request and receives a timeout. The Payment Provider may have processed the transaction while the response never arrived. Order Service must not automatically mark payment as failed based solely on the timeout. It must keep a pending/unknown status per the business model, use idempotency/reference keys to query or reconcile with Payment Service/ledger, and then update the order based on the event or verification result.

If the Order History projection still displays pending for a few seconds after the ledger records success, this may be acceptable lag if within the freshness objective. If lag exceeds the threshold, alert and investigate consumer lag. Do not edit the search/history projection directly to "make the screen look right"; inspect the event pipeline and rebuild/replay per procedure.

### 11.3. Readiness Evidence

Before ORR, the team needs to demonstrate:

- Order Service and Payment Ledger have clear owners and write authority.
- Event contracts include version, event ID, entity ID, and status semantics.
- Consumers handle duplicate and out-of-order events per contract.
- Payment reconciliation detects pending transactions or status mismatches.
- Read models have freshness objectives and lag metrics.
- Backups/restores of authoritative sources have been tested; post-restore reconciliation results are verified.
- Runbooks describe how to handle indeterminate transactions without creating duplicate charges/orders.

## 12. Managing Schema and Data Contract Changes

Schema changes can affect producers, consumers, ETL, reporting, and operational tools. A small change such as renaming a field or altering enum semantics can cause old consumers to misread data.

Before changing a schema:

1. Identify the data owner and relevant producer/consumer owners.
2. Check lineage and the consumer inventory to determine impact scope.
3. Determine the compatibility policy: backward, forward, or full compatibility per platform.
4. Use an appropriate versioning or migration strategy.
5. Test existing consumers and new versions during the overlap period.
6. Monitor parse errors, unknown fields/enums, lag, and data quality after rollout.
7. Remove old fields/versions only after consumers have migrated and evidence confirms it.

For changes carrying data loss risk, require backups, migration rehearsals, rollback/forward-fix plans, and approvers. Application rollback cannot always reverse a schema/data migration; bidirectional compatibility must be evaluated.

## 13. Handling Divergent Data, Missing Owners, or Unclear Authoritative Sources

Not every gap is a confirmed defect. Distinguish clarification questions from proven findings.

| Situation | How to record | Next step |
|---|---|---|
| Unclear whether dataset has an owner | Clarification | Check catalog and ask service/domain lead to confirm accountable person. |
| Two systems both claim to be authoritative source | Finding or clarification depending on verification level | Clarify ownership by domain/attribute and obtain authoritative decision. |
| Read model lag exceeds target | Finding | Check consumer lag, partitions, retries, throughput, and freshness impact. |
| No reconciliation for critical transactions | Finding | Design reconciliation, owner, cadence, threshold, and correction procedure. |
| Backup exists without restore test | Finding / gap | Conduct restore exercise and verify integrity/RPO/RTO. |
| Schema has unknown consumers | Clarification | Inspect registry, access/query logs, and confirm consumer owners. |
| Sensitive data appears in logs/exports | Finding | Restrict access, apply masking/redaction, enforce retention, and inspect copies. |

### 13.1. Clarification Structure

A clarification question should record:

- Reference ID and relevant dataset/field.
- What is already known along with evidence sources.
- What is unclear or contradictory.
- Specific question for the owner to answer.
- Evidence needed.
- Assignee and due date.
- Readiness impact if unclarified.

Example: "Both Order Service and Reporting DB are documented by the team as the authoritative source for `order_status`. Please confirm which system has authority to write status and how Reporting DB receives changes. A data contract or architecture decision and owner confirmation are needed before ORR."

### 13.2. Finding Structure

A finding needs an issue description, related criterion, evidence, impact, severity, action, owner, due date, and closure criteria. If risk is accepted, record the decision owner, rationale, scope, mitigations, and review date.

Do not mark a finding closed just because a ticket was created or one copy was fixed. Verify the authoritative source, pipeline, consumers, and post-remediation reconciliation results.

## 14. Maintaining Inventory and Ownership in Operations

Data inventories easily become stale as services add tables, events, consumers, or deployment regions. Integrate catalog updates into the change process rather than reviewing only once before production.

Triggers that should prompt an inventory review:

- Adding or removing datasets, tables, topics, buckets, events, or API fields.
- Changing system of record, write path, database, region, or data platform.
- Adding consumers, ETL, CDC, or partner integrations.
- Changing consistency models, replication topology, retention, or RPO/RTO.
- Changing owners, stewards, custodians, or on-call teams.
- Changing schemas, semantics, classification, or access policies.
- Data incidents, restores, reconciliations, or detected divergence.

In routine operations, monitor:

- Critical datasets without an owner or with an inactive owner.
- Unknown or unused consumers.
- Old schema/versions still being called.
- Replication/consumer lag exceeding targets.
- Failing data quality rules or reconciliation drift.
- Overdue backup/restore tests per policy.
- Incomplete access reviews, retention, or deletion tasks.
- Catalog metadata diverging from actual configuration.

The service owner should ensure the inventory is updated when the service changes; the data owner is accountable for definitions and authority; the steward maintains metadata/quality; and the custodian provides technical evidence. If responsibilities change, complete a clear handover before the previous owner leaves the role.

## 15. Acceptance Criteria for Data Inventory and Ownership

| ID | Acceptance criterion | Evidence |
|---|---|---|
| DATA-INV-01 | Critical datasets/entities for production journeys are identified and classified. | Data inventory with criticality, purpose, and scope. |
| DATA-SOR-02 | Authoritative source and write authority are defined by domain or attribute. | Service/data contract, architecture decision, and owner confirmation. |
| DATA-LINEAGE-03 | Producers, consumers, transformations, and critical data flows are traceable. | Lineage diagram, schema registry, event/CDC/ETL metadata. |
| DATA-OWN-04 | Each critical dataset has an appropriate data owner, steward, and custodian/operations contact. | Ownership matrix, contacts, and escalation paths. |
| DATA-CONS-05 | Consistency model, freshness target, and replication/consumer lag are defined. | Data contract, metrics, alert rules, and tests. |
| DATA-QUAL-06 | Integrity/quality rules and reconciliation for critical data have owners. | Validations, reconciliation reports, and finding workflows. |
| DATA-ACCESS-07 | Classification, access policies, encryption, audit, and retention are appropriate. | Policies, access reviews, and configuration checks. |
| DATA-REC-08 | Backup/restore or rebuild of critical data is verified against RPO/RTO. | Restore exercises, integrity checks, and recovery records. |
| DATA-SCHEMA-09 | Schema changes have compatibility/versioning and consumer checks. | Migration plans, contract tests, and rollout evidence. |
| DATA-OPS-10 | Runbooks for drift, lag, duplicates, replay, and correction are executable. | Reviewed/exercised runbooks and owner confirmation. |

Freshness thresholds, RPO/RTO, retention, and quality levels must be set based on service requirements. Do not use illustrative values from this lesson as universal standards. A criterion passes only when evidence applies to the specific environment, version, dataset, and flow under review.

## 16. Common Pitfalls

**A single database is the authoritative source for all data.** Different domains or attributes have separate owners. Define authority by domain/attribute and establish aggregation rules.

**The newest copy is always right.** Clocks can skew, events can arrive out of order, and projections may hold transformed data. Rely on write authority, versions, and reconciliation.

**Read replicas can be edited directly to fix data.** Changes may be overwritten or cause divergence. Remediate through the authoritative source and supported pipelines.

**Having a schema means having lineage.** Schemas only describe structure; lineage also requires producers, consumers, transformations, transport, and owners.

**Having an owner's name in a catalog is enough.** Owners need authority, contact info, backups, and the ability to coordinate decisions.

**Eventual consistency means arbitrary delay is acceptable.** Freshness objectives, lag metrics, alerts, and threshold-breach behaviors are required.

**Broker exactly-once guarantees zero business duplicates.** End-to-end outcomes still depend on transaction boundaries, consumer side effects, retries, and idempotency.

**A successful backup proves data can be recovered.** Restore tests, integrity checks, and post-recovery reconciliation are required.

**Deleting data from a database deletes it everywhere.** Backups, archives, caches, exports, and warehouses have separate lifecycles that must be managed.

**Editing a projection is the fastest way to sync.** Fix the source or pipeline and then perform controlled replay/rebuild to preserve lineage.

## 17. Pre-ORR Practical Checklist

- [ ] Critical journeys and datasets/entities for production have been identified.
- [ ] Each dataset has a description, domain, schema/version, criticality, and purpose.
- [ ] Authoritative source and write authority are defined by domain or attribute.
- [ ] Replicas, caches, projections, warehouses, and archives are distinguished from the SoR.
- [ ] Producers, consumers, transformations, and event/API/CDC/batch flows are traceable.
- [ ] Data owner, steward, custodian, and service owner have clear contacts/escalation paths.
- [ ] Consistency model, ordering, idempotency, freshness, and lag objectives are documented.
- [ ] Integrity/data quality rules and reconciliation have owners, cadences, and thresholds.
- [ ] Schema contracts/versioning and consumer compatibility have been verified.
- [ ] Classification, access, encryption, audit, retention, and deletion are defined.
- [ ] Backups, restore/rebuild, RPO/RTO, and integrity verification have evidence.
- [ ] Runbooks for drift, duplicates, out-of-order events, lag, replay, and corrections have been reviewed.
- [ ] Gaps have findings/clarifications, owners, due dates, and closure criteria.
- [ ] Evidence has clear source, timestamp, scope, reviewer, and limitations.
- [ ] Ownership or architectural changes have mechanisms to update the inventory.

A service is data-ready when the team knows which data needs protection, which system holds authority for each domain, who is accountable, which flows the data traverses, and what consistency levels copies must meet. An inventory has value only when kept up to date with changes and linked to operational, recovery, and reconciliation evidence. This enables on-call engineers to make evidence-based decisions when data diverges, lags, or needs recovery.
