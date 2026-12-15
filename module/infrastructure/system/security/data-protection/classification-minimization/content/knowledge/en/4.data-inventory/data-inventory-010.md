# Data copy: inventorying and controlling data copies

A **data copy** occurs whenever data from a source is **replicated, stored again, or transformed into a derived version** at another location for a specific purpose—such as fast lookups, redundancy, analytics, testing, or sharing with a vendor. A copy may hold the full dataset, a few fields, filtered rows, or transformed values. Copies can also exist transiently inside caches, queues, or logs.

In the **Data Inventory** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the objective is to **know where data is copied, why each copy exists, who is accountable, how sensitive it is, and when it must be expired**. This inventory capability connects directly to classification, sensitivity labeling, collection/sharing minimization, masking, retention, deletion, as well as protecting logs, backups, and test data across the entire lifecycle.

> **Principle:** Protecting or deleting a record in the source database does not mean its copies are protected or processed. Every place capable of reading, reusing, or restoring the data must be accounted for in the inventory scope.

## 1. Understanding "copy" accurately in data systems

A copy need not be a identically named table. An event published via a message broker, a downloaded CSV file, a volume snapshot, a log line containing a request body, or an aggregate table derived from personal data can all constitute copies or derived data requiring governance.

| Data form | Creates additional persisted data elsewhere? | Examples | Inventory notes |
| --- | --- | --- | --- |
| **Replica (sync/async)** | Usually yes | Read replica of transactional database. | Track source, region, role, permissions, sync mechanism, and data scope. |
| **Backup/snapshot** | Yes | Daily snapshots, cross-region recovery copies. | Record schedule, location, retention, and restore/deleted-data handling. |
| **Cache** | Potentially, usually short-lived | Customer profile cache in Redis. | TTL, cache keys, sensitive fields held, and invalidation mechanism. |
| **Event/queue/DLQ** | Yes while messages are retained | Order creation events and dead-letter queues. | Payload, consumers, retention, retries, and replay capability. |
| **Logs/traces** | Yes if data values are recorded | HTTP access logs, app logs, distributed traces. | Do they record bodies, headers, tokens, emails, addresses, or PII errors? |
| **Analytics warehouse/derived data** | Potentially | ETL to warehouse, summary tables, feature stores. | Lineage, retained fields, linkability to individuals, and separate retention. |
| **File exports / partners** | Yes on export or payload send | Operational CSVs, shipping data sent to carriers. | Recipients, processing contracts, column scope, and expiration/deletion. |
| **Dev/test/staging** | Yes if real data is taken from another environment | Production restore into staging. | High-risk flow; prefer dummy/synthetic data. |
| **Standard database view** | Typically **does not** create a persistent physical copy | `CREATE VIEW` stores only a query definition. | Still inventory **access/sharing capability**, permissions, and sources; materialized views store separate data. |

**Distinguish physical copies from access flows:** an API reading a record at the source may not create a new repository, yet the API response still transmits data to a recipient. Conversely, materialized views, exports, or caches are copies whose lifecycle must be governed as distinct data assets.

**Distinguish copying from transformation:** hashed, pseudonymized, column-trimmed, or aggregated data **can still retain linkable details or permit re-identification**. Never automatically classify data as "anonymous" simply because `name` was dropped or identifiers were encoded.

## 2. Why inventorying data copies is mandatory for data protection

Suppose an order service restricts buyer addresses with strict access controls. An analytics job copies every order to the warehouse, middleware logs full JSON payloads, support downloads CSVs, and staging restores production snapshots. If only the `orders` table is inventoried, the organization **remains blind to most places holding addresses**.

Common consequences:

- **Leakage at weaker control points:** copies sitting in logging tools, personal laptops, or staging often carry broader access permissions than the source.
- **Duplicate or missing purposes:** full profile copies created "for convenience" when consumers need only order status.
- **Inconsistent retention:** records deleted at the source linger in backups, indexes, exports, error queues, and test data.
- **Difficulty fulfilling data requests:** when users request access, correction, or deletion under applicable processes, teams cannot locate relevant copies.
- **Higher cost and complexity:** replication multiplies storage, network, indexing, backups, access policies, audits, and migration work.
- **Slow incident investigation:** missing provenance, destination, and version tracking delays scoping compromised data.

The inventory's goal is not simply counting copies. It must substantiate **necessity, accurate sensitivity classification, and lifecycle control** at every location.

## 3. Attributes to record for each copy

A **copy register** can be organized per copy or replication flow. Each entry needs its own identifier, pointer to the source asset, and description of both location and operations.

| Inventory field | Question to answer | Illustrative value |
| --- | --- | --- |
| `copy_id` | Stable identifier of the copy/flow? | `shipment_export_v1` |
| `source_asset` | Where does original data come from? | `orders_prod.delivery_details` |
| `destination` | Where is it sent/stored? | Delivery carrier API |
| `copy_type` | Replica, backup, cache, log, event, export, derived dataset...? | `third_party_payload` |
| `creation_trigger` | When is the copy generated? | When shipment request is confirmed |
| `purpose` | Specific current purpose? | Create and fulfill shipping waybills |
| `data_fields` | Which fields or data categories? | Tracking ID, recipient name, delivery address |
| `classification` | Policy data label? | Personal data, internal |
| `transformation` | Trimmed columns, masked, encrypted, or aggregated? | Projection keeping only shipping fields |
| `owner` | Business/technical accountable parties? | Fulfillment + integration teams |
| `processor_or_recipient` | Which team/vendor/system receives it? | Approved shipping carrier |
| `access_controls` | Who may read, edit, export, restore? | Authorized service accounts |
| `retention_rule` | Retention period or end-of-need trigger? | Per delivery policy and related obligations |
| `deletion_mechanism` | How is it deleted/expired at destination? | Per partner API/workflow mechanism |
| `restore_or_replay_behavior` | Can backups, DLQs, or replays resurrect old data? | Re-verify data state after restore/replay |
| `location` | Resource region/environment? | Production, approved region |
| `last_reviewed` | Most recent verification? | Review date, status, and approver |

Organizations may add sensitivity levels, processing bases, cross-border transfers, sync lag, record counts, sizes, RTO/RPO, and links to architecture diagrams. **Every column need not sit in one form**; what matters is traceability when needed.

For multi-hop data, record **lineage**: copy B comes from A; derived dataset C comes from B; report D consumes C. Writing only "lives in the warehouse" is insufficient.

## 4. Mapping where data is replicated

Example data flow for an order:

```mermaid
flowchart TB
    U["Buyer"] --> A["Order API"]
    A --> DB[("Primary DB\norder + delivery address")]
    DB --> RR[("Read replica")]
    DB --> BK[("Backup / snapshot")]
    DB --> CDC["CDC / outbox"]
    CDC --> Q["Message broker / DLQ"]
    Q --> W[("Warehouse / reporting")]
    Q --> S["Shipping adapter"]
    S --> P["Delivery partner"]
    A --> L[("Logs / traces")]
    DB --> C[("Cache / search index")]
    DB -. "Do not auto-copy real data" .-> T["Dev / test: synthetic data"]
```

Paths on the diagram represent **potential locations receiving data**; they do not mean every point must receive complete addresses or customer profiles. Minimal design narrows fields per edge or eliminates purposeless copies entirely.

To read the diagram, ask for every path:

1. **Source:** What is the original record/field? Does it hold personal data or secrets?
2. **Path:** Is data pushed via events, CDC, replication, batch export, or synchronous requests?
3. **Destination:** Does the receiver persist data or process transiently? Could further copies follow?
4. **Purpose:** Does the recipient need the whole record or just a few fields?
5. **End of life:** After which event is the data no longer needed? What are TTLs, copy lifecycles, and deletion conditions?
6. **Failures:** If source data changes/deletes, how do copies receive updates? On restore/replay, could old data reappear?

**Logging note:** even when business code never explicitly logs PII, loggers in gateways, frameworks, APMs, or proxies may automatically capture headers/bodies. **Queue note:** successful messages may expire under one retention rule while failed messages move to a DLQ with a different lifespan.

## 5. How to discover copies in real projects

### Step 1: Start from source assets and sensitive fields

Select a specific dataset—e.g., `orders.delivery_address`—and identify its classification, owner, and usage purposes. Prioritize personal identifiers, financial data, authentication data, trade secrets, and heavily integrated datasets.

Do not try to map the entire enterprise at once. Start with one high-value business flow, then expand outward along source–destination relationships.

### Step 2: Check common copy-creation points

Inspect across evidence categories:

| Evidence source | What it can reveal |
| --- | --- |
| Data catalogs, schema registries, DB system tables | Tables, columns, views/materialized views, replicas, event schemas. |
| IaC and infrastructure configs | Backup policies, snapshots, buckets, caches, queues, data replication. |
| ETL/ELT, DAGs, CDC connectors | Sync pipelines, target tables, batch schedules, historical storage. |
| API gateways, service contracts, webhooks | Inbound/outbound payloads and external destinations. |
| Log/APM/tracing configurations | Request/response body capture, attributes, retention levels. |
| Reporting jobs, BI, file download features | CSV/Parquet files, email attachments, export staging areas. |
| Dev/test pipelines and support workflows | Snapshots used to reproduce bugs, real data samples, local workstations. |
| Vendor contracts and inventories | Data transferred to processors, purposes, and handling obligations. |

**Automated discovery does not replace owner attestation.** Tools see tables or pipes but lack full knowledge of business purposes, end-of-need dates, or manual out-of-band exports.

### Step 3: Verify what the copy actually contains

Distinguish three questions: what fields the destination **could** receive per schema, what it **actually** receives in current scenarios, and how long it **persists**. Review masking, projection, serializer configs, sanitized event samples, and retention policies.

While inventorying, never copy real data into a new documentation file merely to prove it exists. Record **metadata and field names**, estimated volumes, object/asset IDs, and configuration evidence. If sampling contents is unavoidable, apply strict access controls and data limits.

### Step 4: Record ownership and lifecycle

Assign a **data owner** accountable for usage rationale, retention, and recipients, and a **technical owner** accountable for locations, implementation, controls, and deletion. For third parties, identify the contact owner and how deletion/expiration is verified.

### Step 5: Reconcile and create remediation tasks

Compare architecture diagrams, runtime flows, and the copy register. Where copies lack a valid purpose, carry excess fields, or lack retention, create tasks to eliminate them, narrow schemas, set TTLs, or enforce access controls—and define post-change verification.

## 6. Complete example: inventorying delivery data

**Hypothetical context:** an online store saves orders to process payments and deliveries. Source data contains `order_id`, `customer_id`, `recipient_name`, `delivery_address`, `recipient_phone`, `items`, `order_status`, `created_at`. Some fields are needed only for delivery; summary reports need none of their raw values.

Condensed copy register table:

| Copy ID | Source → Destination | Present / required data | Purpose | Adjustments |
| --- | --- | --- | --- | --- |
| `orders_primary` | Checkout → Source DB | Fields for ordering/delivery and related obligations | Primary transaction | Classify, control access, set retention by field/purpose. |
| `orders_read_replica` | Source DB → Replica DB | Table replica per replication config | Scale reads | Permissions, region, protection, and deletion flow must follow source. |
| `shipment_payload` | Order → Shipping carrier | Waybill ID, address, and truly needed contact | Delivery | Use DTO with minimal fields; define partner retention limit. |
| `order_event` | Order service → Broker | Only `order_id`, `order_status`, timestamp if needed | Sync status | Do not include full `recipient_phone`/`delivery_address` in every event. |
| `order_metrics` | Order events → Warehouse | Date, region, order count | Volume reporting | Aggregate and limit individual traceability. |
| `api_logs` | Gateway/backend → Log store | Request ID, timestamp, error code | Diagnostics | Do not log request bodies, tokens, or full addresses. |
| `orders_backup` | DB → Backup store | Scheduled snapshots | Recovery | Retention limits, restore permissions, handle deleted data post-restore. |
| `test_orders` | Synthetic generator → Test DB | Fake orders, fake addresses | Testing | Do not copy production by default. |

Example entry in the copy register, meant to **describe metadata** rather than act as a deployment config:

```yaml
copy_id: shipment_payload
source_asset: orders_primary
destination: shipping_provider_api
copy_type: third_party_payload
trigger: "When order is confirmed for shipment"
purpose: "Create waybill and deliver to recipient"
classification: "personal" # Replace with exact organizational policy label
fields:
  - shipment_ref
  - recipient_name
  - delivery_address
  - recipient_phone # Only when delivery method truly requires it
transformation: "Projection per delivery service contract"
business_owner: "fulfillment-team"
technical_owner: "shipping-integration-team"
retention_rule: "Per delivery needs, related handling, and applicable obligations"
deletion_rule: "Data handling workflow at recipient per agreement"
review_trigger: "Change in partner, data fields, or purpose"
```

**Why is `copy_id` helpful?** When delivery export logic changes, the team can trace every control bound to that copy: API permissions, fields, contracts, deletion rules, and transmission logs.

**Important point:** do not invent a fixed day count for retention from this lesson. Durations must derive from operational needs, applicable rules, and organizational policy. Where retention purposes differ, split datasets/flows to govern differences cleanly.

## 7. How classification follows copies

Classification labels answer: **how strongly must this copy be protected?** Never assume a copy becomes "less sensitive" simply by switching environments or formats.

Helpful design rules:

- If a copy **replicates source data intact**, apply at least controls commensurate with the copied data's sensitivity. Exact labels must follow approved policy.
- If a copy **extracts only select fields**, re-evaluate content and linkability with other data at the destination. Dropping sensitive columns can lower control scope, yet does not automatically remove all risk.
- If a copy **is masked**, check whether masking occurs **before writing the copy** or only at UI render time; if raw values still sit at the target, govern them.
- If a copy **is pseudonymized/tokenized**, check reversibility, mapping tables/token vaults, and access rights; this usually remains protected data.
- If a copy **is aggregated statistics**, check small groups, join keys, and re-identification risk; never label "anonymous" without assessment.
- If a copy **combines multiple sources** (joins/enrichment), sensitivity can **increase** due to new inference risks, even when individual sources are low sensitivity.

**Copy classification and copy minimization are distinct decisions:** a copy can be well encrypted yet still have no valid reason to exist. In that case, the preferred fix may be **not creating** or **deleting** the copy, rather than only adding encryption and access controls.

## 8. Data minimization when deciding whether to create a copy

Decision flow before creating a copy:

```mermaid
flowchart TD
    A["Proposal to create a copy"] --> B{"Clear purpose and owner?"}
    B -- "No" --> X["Do not create; clarify need"]
    B -- "Yes" --> C{"Can source be accessed under controls?"}
    C -- "Yes" --> D["Consider view/API/reference instead of copy"]
    C -- "No or cannot meet requirements" --> E["Identify smallest field set"]
    D --> F{"Still need copy to meet objective?"}
    F -- "No" --> X
    F -- "Yes" --> E
    E --> G["Choose projection / aggregation / dummy data"]
    G --> H["Record classification, permissions, and retention"]
    H --> I["Design sync and deletion/recovery"]
    I --> J["Register copy in inventory"]
```

Common design patterns:

| Need | Lower-data alternative | Trade-offs to assess |
| --- | --- | --- |
| Recipient needs only order status | Event with `order_id` + `status`; look up via API if needed. | May increase API calls and coupling to source. |
| Regional/daily order reports | Aggregate at source or in pipeline prior to warehouse load. | Loses per-order drilldown in reporting dataset unless designed separately. |
| Speed up reads | Cache only truly used fields with short TTL and explicit invalidation. | Cache-miss latency and sync complexity. |
| Incident recovery | Back up sufficient data for recovery with defined protection and lifecycle. | Avoid blindly trimming data needed for valid recovery. |
| Testing | Synthetic/generated data covering edge cases. | Effort required to craft realistic fixtures. |
| Partner sharing | DTO or export containing only fields partner needs to process. | Integration contract updates and compatibility testing. |

"Zero copies" is not always optimal: read replicas, backups, and caches may be necessary for availability, latency, RTO/RPO, or recovery. Minimization requires **justifying purpose, limiting copied fields, and governing lifecycle**, while preserving system requirements.

## 9. Copy control mechanisms by environment

### 9.1. Production databases and read replicas

Replicas usually sync changes from the source, including many deletions, yet behavior depends on replication mechanism, lag, and error states. Confirm:

- Which tables/columns replicate? Does replication cross regions or environments?
- Who uses the replica? Does it open broader read paths than the source DB?
- When the source edits/deletes, are replication lag or conflicts monitored?
- Do replica snapshots/backups have separate retention policies?

Replication scope can be narrowed via projections or use-case-specific tables if architecture permits, weighing consistency and recovery needs.

### 9.2. Caches, search indexes, and derived data

An account whose personal details are hidden in the UI yet remain intact in caches or search indexes is still a managed copy. Document TTLs, invalidation logic, sync-failure behavior, and update mechanisms when the source changes.

For caches, **TTL does not replace active deletion events** when deletion must take effect sooner. For search indexes, know whether reindexing pipelines from old snapshots could resurrect deleted records.

### 9.3. Logs, traces, and message brokers

Systems can replicate data in observability paths even without creating new tables. Logging `POST /orders` with full bodies places every request field into a store with different retention and access rules.

Practices:

- Never log passwords, tokens, keys, auth credentials, or full payloads by default.
- Use structured logs with `request_id`, error codes, timestamps, and latencies matching operational need.
- Avoid publishing entire entities onto queues; use consumer-specific event contracts.
- Inventory **DLQs**, replay tools, and event archives; these often retain payloads longer than primary flows.
- When events hold personal identifiers, design deletion/anonymization handling and restrict how long events remain accessible.

### 9.4. Backups, snapshots, and recovery

Backups are vital for recovery yet typically **immutable during retention** and cannot delete individual rows immediately. Designs must include:

1. Backup creation and rotation policy, scope of copied systems/data.
2. Classification, encryption, access permissions, storage regions, and access monitoring.
3. Approved retention duration; justified exception handling when longer holds are needed.
4. Controlled restore workflow ensuring edits/deletions made after the backup timestamp are **re-applied or handled appropriately** before returning to service.
5. Verification that expired backups no longer persist in unmanaged locations.

Deleting a record in the primary DB **does not automatically remove it from historical snapshots**. Document the difference between active-system deletion and backup expiration, along with aligned notices/controls under applicable policy.

### 9.5. Dev, staging, test, and personal machines

**Never take full production copies as the default for test environments.** Prefer representative synthetic data preserving referential integrity and edge cases. When real data samples are genuinely required under an approved process:

- Reduce record counts and fields extracted; document why each field group is needed.
- Mask/tokenize before moving into lower-protection environments; assess re-identification risk.
- Restrict accessors, storage locations, lifespan, and export permissions.
- Purge samples once testing finishes.
- Record exact copy ID and provenance in the inventory for traceability.

Do not run a simple hash over emails/phones and claim the data is anonymous: input spaces can be guessed and matched. Partially masked datasets can still identify individuals through combinations of attributes.

### 9.6. Third parties, reports, and file exports

For partners, document transferred data categories, destination, purpose, contact person, processing obligations, and sharing termination. A partner's API may **accept** extra fields, yet your service should send only what is strictly required.

For exports, inventory temporary generated files, download folders, shared drives, email attachments, and BI stores. These often sit outside source auto-deletion; designs should restrict columns, download privileges, link lifespans, and revocation/deletion mechanisms where feasible.

## 10. Tracing changes and deletions across copies

Source edits or deletions should be treated as **lifecycle events**, not merely a statement against the main table.

Conceptual flow:

```mermaid
sequenceDiagram
    participant User as Requester
    participant Core as Source service
    participant Reg as Copy register
    participant Active as Cache/Index/Warehouse
    participant Vendor as Partner
    participant Backup as Backup/Restore
    User->>Core: Verified update/deletion request
    Core->>Core: Determine data, basis, and exceptions
    Core->>Reg: Look up lineage and destinations
    Core->>Active: Propagate update/delete and track outcome
    Core->>Vendor: Execute request per agreed mechanism
    Core->>Backup: Record state to handle on restore/expiry
    Active-->>Core: Outcome or error
    Vendor-->>Core: Outcome/receipt where available
    Core->>Core: Verify and store minimal evidence
```

This is a logical diagram; not every system exposes instant deletion APIs. For data retained under valid obligations or justified holds, policy must state what is kept, restrict usage purposes, set retention duration, and name the approver.

### Bugs that cause incomplete deletion or resurrected data

| Issue | Symptom | Design measure |
| --- | --- | --- |
| Unknown copies | Deleted at source, yet CSV/warehouse remains. | Copy register, lineage, periodic reconciliation, and owner. |
| Failed async sync | Delete event never reached consumer. | Retries, DLQ, lag monitoring, and reconciliation mechanism. |
| Stale cache/index | API returns deleted record. | Invalidation, TTLs, versions, and consistency checks. |
| Replaying old messages | Consumer recreates just-deleted record. | Version checks, tombstones/state, idempotency, replay policy. |
| Restoring old backups | Deleted data reappears. | Reapply post-snapshot changes before serving data. |
| Partner holds own copy | Unknown whether deletion finished at recipient. | Track agreements, contacts, and handling evidence. |
| User-downloaded files | Cannot automatically purge files outside control. | Limit export rights, file contents, lifecycle guidance, and document real scope. |

Never promise "instant deletion everywhere" if immutable backups, partner systems, or async sync exist. Instead, state **actual capabilities, timelines, and limits** of each copy type.

## 11. Technical example: reducing copied data via projection

Suppose a status-sync service needs only order IDs and statuses, not addresses or phone numbers. A query generating the sync dataset should select only needed fields:

```sql
-- Illustrative: select only fields sufficient for status synchronization.
SELECT
    order_id,
    order_status,
    updated_at
FROM orders
WHERE updated_at >= :sync_from;
```

This limits **query results and payloads**; it does not reduce data stored in the source table. Also handle pagination, deleted records, equal-timestamp updates, and consistency per actual sync design. Where no missed records are tolerable, prefer stably ordered cursors or appropriate CDC rather than relying solely on `updated_at`.

Minimal status event:

```json
{
  "event_type": "order_status_changed",
  "event_id": "evt_86a1",
  "order_id": "ord_124",
  "new_status": "SHIPPED",
  "occurred_at": "2026-11-30T06:00:00Z"
}
```

`order_id` is linkable to source profiles, so access and retention must still match purpose. If consumers need further details, prefer controlled APIs fetching exact fields when needed, or a separate reviewed event contract.

For daily regional order counts, create a **derived dataset**:

```sql
-- Example summary report, without exporting customer lists.
SELECT
    CAST(completed_at AS DATE) AS completed_date,
    delivery_region,
    COUNT(*) AS completed_count
FROM orders
WHERE order_status = 'COMPLETED'
GROUP BY CAST(completed_at AS DATE), delivery_region;
```

Aggregation reduces shared volume and detail, yet small groups or multi-dataset joins still require identification risk review. Enforcing retention on derived datasets needs its own policy rather than inferring blindly from source tables.

## 12. Tracking copy counts, risk, and inventory quality

For a copy register to drive operations, measure **coverage and quality**, not merely row count:

| Metric | Meaning | Usage |
| --- | --- | --- |
| Share of data assets with lineage | How many key datasets have known sources and destinations. | Find uninventoried flows. |
| Copies without owner/purpose | Copies likely redundant or lacking accountability. | Prioritize review to keep or retire. |
| Copies containing sensitive data | Scope needing control assessment. | Prioritize by sensitivity and exposure. |
| Share of copies with retention/deletion rule | Lifecycle governance readiness. | Fix stores lacking deadlines or expiration mechanisms. |
| Overdue or purposeless copies | Lingering data backlog. | Inspect deletion, minimization, and valid exceptions. |
| Update/delete propagation lag at copies | Time for source changes to reach targets. | Set alerts and check consistency. |
| Unlisted replication flows | Drift between runtime/IaC and documentation. | Reconcile when deploying new integrations. |
| Cost and storage volume per copy | Storage, ingest, backup, traffic, and compute. | Target minimization where payoff is highest. |

**Do not compare mechanically:** having many copies is not automatically poor design if they serve availability or valid obligations. The copy register should explain **why each copy exists** and whether that purpose remains valid.

### When must the inventory be updated?

- Adding sensitive fields in APIs, databases, events, or logs.
- Enabling CDC, creating replicas, caches/indexes, BI integrations, or changing backup policies.
- Exporting data to vendors or changing storage regions.
- Spinning up new test environments or changing test data sources.
- Changing purposes, retention, access permissions, masking, or deletion workflows.
- Incidents, sync bugs, or restores revealing unrecorded copies.

A useful practice is requiring **data owners/technical owners to update the copy register during architecture and pull-request reviews** whenever new copy flows arise. Periodic reviews should inspect operational evidence and policy changes, not merely confirm a document "exists."

## 13. Common mistakes

**"Inventory needs only a list of databases and buckets."** A resource list omits fields, provenance, recipients, purposes, retention, and deletion paths. You need a **source → copy → derived data → recipient** map.

**"Replicas stay in sync with the source, so they need no separate policy."** Replicas may sit in another region, grant broader read access, experience lag, and have separate snapshots. Those attributes must be inventoried.

**"Logs are just operational data."** If logs hold bodies, tokens, emails, addresses, or profile attributes, they are sensitive data stores needing limits.

**"Once masked, a copy holds no personal data."** If recipients still hold originals, mappings, or linkable attribute combinations, assessment and controls are still needed.

**"Deleting the source table cleans every copy."** Backups, DLQs, exports, analytics, caches, search indexes, and partner systems each behave differently on deletion; corresponding mechanisms and evidence are required.

**"Making another copy for dev convenience has no impact."** New copies expand access scope, increase exposure risk, and add retention, sync, and recovery overhead. Always check if controlled source access or synthetic data works instead.

## 14. Lab exercise: finding forgotten copies

**Scenario:** an application stores `customer_id`, `full_name`, `email`, `shipping_address`, and `order_status` in the production orders table. The system has a read replica, daily backups, an order-info cache, an `order_created` event carrying full rows, request-body logging, a warehouse copying all orders, and a staging environment restored from production DB monthly.

**Requirements:**

1. List at least seven locations/datasets to enter into the copy register along with their sources.
2. Identify which copies truly need full contact details to fulfill their purpose, and which can trim fields or use synthetic data.
3. Design two inventory entries for `order_created` and staging, including owner, source, destination, purpose, label, retention, and deletion path.
4. Describe steps to handle a valid user deletion request and an old backup restore.
5. Propose two technical checks and two tracking metrics after improvements.

**Suggested solution:**

- Locations to inventory: primary DB, read replica, backups, cache, event/broker, log store, warehouse, and staging; also inspect DLQs, snapshots, and live exports if present.
- `order_created` should not contain name, email, and address by default if consumers need only ID and status. Warehouse order-count reporting can use aggregates. Staging should use dummy data. Operational logs should exclude request bodies. Addresses and contacts should flow only to delivery tasks that genuinely need them.
- `order_created` entry: source order service; target broker/consumers; purpose status sync; data `order_id`, `order_status`, timestamp if needed; suitable classification since order IDs link to individuals; retention per queue policy; deletion/anonymization and replay per contract.
- Staging entry: source synthetic generator; target staging database; purpose testing; dummy data; owner QA/DevOps; TTL and cleanup after test cycles; do not use production copies by default.
- On a valid deletion request: verify scope and retention obligations, process at source, then follow lineage to update/delete caches, indexes, analytics, consumers, and partners; govern backups per policy and reapply deletion state after restore.
- Checks: event contract tests blocking unneeded fields; log checks confirming no request bodies/secrets. Metrics: share of copies with owner + retention, and count of purposeless copies discovered during the period.

**Self-assessment:** A passing answer does not overlook temporary copies, third parties, derived data, or test environments; explains **why each copy exists and how it ends**; and avoids claiming data is deleted immediately across all backup formats.

Data copy sits at the heart of data inventory because **a single piece of data can exist across many places with differing purposes, permissions, and lifecycles**. Good inventorying shows exactly how data is replicated, which categories are present, who is accountable, and how long each copy is controlled—enabling engineering to minimize and protect data system-wide rather than guarding only the source table.
