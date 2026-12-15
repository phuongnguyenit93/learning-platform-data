# Data steward

## 1. Who is the data steward in a data inventory?

A **data steward** is the role that ensures data is **accurately understood, properly described, consistently classified, used for authorized purposes, and governed according to policy**. Data stewards bridge data creators, business teams, data owners, system engineers, and security/privacy functions. What a steward manages is not merely a database table, but also the meaning, provenance, usage, and lifecycle of that data.

In the **Data Inventory** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, the data steward is especially critical because enforcing classification and minimization policies requires knowing: **what data exists, where it resides, who is accountable, why it is collected, who it is shared with, how long it is kept, and how it is deleted**. Inventory work forms the basis for sensitivity labeling, collection limits, masking, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

Data stewards typically **coordinate and maintain governance quality**, rather than owning the data by default or holding unilateral authority to approve every processing activity. Formal approval authority must be defined in organizational policy and access governance.

### Learning outcomes

After this lesson, learners can:

1. Distinguish the responsibilities of **data steward**, **data owner**, **data custodian**, and related roles.
2. Define the minimum metadata set required to maintain a **data inventory** useful for security governance.
3. Design workflows for data stewards to intake, verify, classify, update, and review data assets.
4. Connect the inventory to **usage purpose, sharing scope, retention period, and deletion procedures**.
5. Detect missing owners, unclear data flows, unmanaged copies, or test environments containing real information.
6. Measure inventory quality with verifiable metrics and handle exceptions under proper authority.

## 2. Data stewardship is a governance function, not just a job title

An enterprise may have dedicated data stewards, embedded stewards within business units, or a federated network of domain stewards. Organizational setups differ, but the following **responsibilities must exist**:

- **Interpreting data:** what does a field name mean, what are the units, how are values generated, what are the business rules, and who may use it?
- **Maintaining metadata:** assets, owners, sources, storage systems, classification labels, purposes, recipients, flows, and retention schedules.
- **Checking fitness and compliance:** is a field or copy still necessary for the approved purpose; is sharing within scope?
- **Coordinating protection:** identifying where masking is needed, where raw data must not be logged, how dummy data is used in tests, and how data is deleted.
- **Managing issues:** recording unowned assets, unlabeled sensitive fields, poor quality, or uncontrolled copies; tracking them until an accountable party resolves them.
- **Providing evidence:** helping prove that the inventory is up to date, decisions were approved, and controls are verifiable.

The key point is that **stewards give policies the data needed for enforcement**. For example, if policy states "do not log customer contact data," the steward must know which fields count as contact data, which payloads carry them, which services they traverse, and which teams are responsible for remediation.

## 3. Distinguishing related roles

Titles vary across organizations, but the table below clarifies boundaries so decisions are neither abandoned nor assumed to belong to someone else.

| Role | Primary responsibility | Typical decision or output |
| --- | --- | --- |
| **Data owner** | Accountable for governance and risk level of the dataset within delegated scope | Approves classification, purposes, sharing rights, and exceptions within authority |
| **Data steward** | Interprets business rules, maintains inventory and metadata quality, coordinates policy execution | Proposes labels, checks usage basis, logs and tracks issues |
| **Data custodian** | Manages infrastructure, storage systems, protections, backups, technical access controls | Implements permission configs, encryption, backups, deletion jobs, logging |
| **Data producer** | Creates or updates data, documents schema changes and input quality | Supplies field definitions, sources, cadence, and change testing |
| **Data consumer** | Uses data within authorized purpose and permissions, reports quality issues | Describes field/record needs, does not share beyond scope |
| **Information security team** | Designs or reviews risk-based security controls | Recommends protections, performs technical reviews, coordinates incident response |
| **Privacy/legal team** | Interprets data processing obligations and applicable requirements by context | Advises on purpose, sharing, retention, and data subject rights |

**Key distinction:** a steward may **propose** raising a table's label upon discovering a new sensitive field, but **approval** generally rests with the data owner or a policy-authorized delegate. A custodian can configure file deletion after an approved period, but does not independently set retention periods without understanding business and legal requirements.

In small organizations, one person may wear multiple hats. Nevertheless, the system should track **roles and decision authority**, rather than recording only a person's name without showing who holds approval power.

### 3.1. Example RACI by activity

RACI: **R (Responsible)** executes the task; **A (Accountable)** holds final accountability/approval; **C (Consulted)** is consulted; **I (Informed)** is informed.

| Activity | Data owner | Data steward | Custodian/Engineering | Security/Privacy |
| --- | --- | --- | --- | --- |
| Register asset and update data catalog | A | **R** | C | I |
| Define business definitions and purposes | A | **R** | C | C |
| Propose sensitivity labels | A | **R** | C | C |
| Approve new sharing permissions | **A/R** | C | C | C |
| Enforce access limits and masking | A | C | **R** | C |
| Select retention/deletion schedule per applicable requirements | **A** | **R** (coordinates) | C | C |
| Run scheduled deletion and verify technically | A | C | **R** | C |
| Review inventory completeness and accuracy | A | **R** | C | C |

This is an **illustrative matrix** and must be tailored to organizational scale, delegations, and governance structure. RACI does not mean a steward may self-approve new purposes or bypass legal requirements.

## 4. What must stewards manage in the data inventory?

A **data inventory** is a structured catalog of data assets and flows, combining business metadata with enough technical metadata to drive decisions and operate controls. A good inventory allows tracing **source, accountable parties, storage locations, destinations, access scope, and lifecycle**.

Do not stop at listing database or table names. An inventory record can be modeled at multiple levels:

| Level | Examples | Purpose |
| --- | --- | --- |
| **System** | Order Service, CRM, BI warehouse | Define operational boundaries and responsible teams |
| **Logical asset** | Customer profile, delivery history | Align business meaning across multiple systems |
| **Physical asset** | `orders` table, `shipments/*.parquet` objects, event topics | Locate technical targets where controls must be enforced |
| **Fields and attributes** | `recipient_phone`, `delivery_address`, `customer_id` | Identify sensitive data and minimum required scope |
| **Derived data** | Monthly order totals, behavioral analytics tables | Assess re-identification risk or combination with other sources |
| **Copies/destinations** | Logs, caches, backups, CSV exports, staging, partners | Avoid missing places holding data outside the primary store |

For critical assets, stewards generally need the following metadata groups:

| Metadata group | Suggested fields | Questions answered |
| --- | --- | --- |
| **Identification** | `asset_id`, display name, asset type, version | Which asset is being referenced? |
| **Accountability** | `data_owner`, `data_steward`, `technical_owner` | Who decides, who maintains, who implements? |
| **Business** | Definition, purpose, origin, quality rules | What does the data mean and why does it exist? |
| **Sensitivity** | Classification level, sensitive fields, label rationale, review date | What is the impact if exposed or altered? |
| **Location and flow** | Source, storage, APIs, pipelines, recipients, copies | Where does data come from and go to? |
| **Access/sharing** | Authorized roles, usage purposes, export conditions | Who needs to know and which fields may they receive? |
| **Lifecycle** | Retention rule, deletion trigger, deletion method, backup policy | How long does data live and how is it deleted? |
| **Operational** | Status, `last_verified_at`, evidence docs, open issues | Is this information still reliable and verified? |

Certain attributes such as **sharing scope**, **purpose**, and **retention schedule** should be tied to **specific processing flows or copies**, rather than assigning a single value to an entire table. For instance, source order records may need to be kept longer than reporting caches; a delivery partner receives only shipping fields while BI receives only aggregated data.

### 4.1. Distinguishing logical assets, physical assets, and data flows

Consider a system with the logical data asset **"Recipient contact information"**:

~~~mermaid
flowchart LR
    A[Recipient contact info\nLogical asset] --> B[(orders database\nPhysical source)]
    B --> C[Delivery API\nFields for delivery]
    C --> D[Shipping partner\nExternal recipient]
    B --> E[Analytics warehouse\nRequired data only]
    B --> F[Backup\nInherits source protection]
    B --> G[Logs\nDo not log raw contact]
~~~

A steward cannot conclude solely from the `orders` table that data is fully governed. They must know the **path** of sensitive fields and every permitted copy. Data appearing in logs due to a misconfiguration is still a point that must be inventoried and remediated, even if the business team never requested storing it there.

## 5. The steward's role in classification and minimization

The inventory can be used as a **decision control panel**: which data carries risk, needs to be kept, needs to be sent, and who is authorized to act.

### 5.1. Evidence-based sensitivity labeling

Stewards collaborate with owners and relevant functions to examine:

- Does the data identify or allow inferring an individual's identity? Are there secrets, credentials, commercial info, or critical operational data?
- What is the impact if the data is accessed, disclosed, altered, misused, or rendered unavailable?
- Does record volume, joinability with other sources, or location/time granularity increase the consequence?
- Do policies, contracts, or applicable regulations mandate raising the protection level?
- Does the dataset contain mixed sensitivity levels requiring separation into different permission tiers?

Stewards **record the rationale and decision version**, rather than just typing a `Confidential` label into the catalog. If data sensitivity is unknown, a conservative provisional label may be applied and an issue opened for owner confirmation.

### 5.2. Justifying whether a data field is necessary

Every field should map clearly to a purpose. Examples:

| Field | Purpose under review | Steward's recommended decision |
| --- | --- | --- |
| Full delivery address | Executing delivery | Needed by delivery service for an appropriate duration |
| Full delivery address | Counting monthly orders by province | Not needed; send only region/province or aggregated statistics |
| Recipient phone number | Contacting during delivery | May be needed by authorized delivery personnel |
| Recipient phone number | Debugging API response latency | Not needed in logs |
| Carrier API key | Authenticating integration | Store in secret manager; do not place raw values in data catalog |
| `customer_id` | Linking orders to a customer | Use only when genuinely needed; control linkability |

When product teams want to add a field "just in case it is needed later," the steward asks for the current purpose and proposes a lower-data alternative. If a valid purpose emerges later, that is a **trigger for re-evaluation**, not a reason to collect endlessly upfront.

### 5.3. Managing sharing scope

Do not ask only "which table can partner A access?" Document:

1. **Who** receives the data: specific system, team, role, or partner.
2. **Why:** approved purpose; do not let clients self-declare purposes and automatically gain access.
3. **What:** fields, record subset, granularity, aggregation rules, and export limits.
4. **How:** API, events, files, dashboards, periodic exchanges.
5. **Until when:** retention period of the recipient's copy, deletion capability, and related obligations.
6. **Under what approval:** owner, sharing workflow, contract, or corresponding basis.

Stewards maintain the decision trail; engineering teams enforce field filtering, permission limits, and live monitoring. When a recipient no longer has a valid need, the steward coordinates revoking permissions, stopping the flow, and handling copies per policy.

## 6. Data steward workflow

A repeatable workflow can be used for every new asset or major change:

~~~mermaid
flowchart TD
    A[Discover or register asset] --> B[Identify, assign owner and steward]
    B --> C[Collect metadata, location, flow, and purpose]
    C --> D[Propose classification and assess minimization]
    D --> E{Sufficient basis and approval?}
    E -->|No| X[Route to issue queue, gather evidence]
    X --> C
    E -->|Yes| F[Link access, sharing, retention, deletion controls]
    F --> G[Verify by reconciling with live system]
    G --> H[Monitor changes and review periodically]
    H -->|Schema/flow/purpose changed| C
~~~

### Step 1 – Discovery and registration

Discovery sources include system diagrams, data catalogs, database schemas, pipelines, message topics, cloud services, object stores, backups, or business team declarations. For each asset, assign a **stable identifier** so the same table is not entered multiple times under different names.

Inventory covers more than production databases. Emailed exports, bucket objects, temporary snapshots, dead-letter queues, logs, test data, and vendor-held copies are all potential exposure points.

### Step 2 – Assign roles and verify basis

Require clear identification of the data owner, steward, and technical owner. If the team that created the data no longer exists, the asset cannot be considered properly governed merely because a service account is still running. Stewards place **unowned assets** into an action queue and escalate to appropriate authority for assignment.

### Step 3 – Describe business meaning and path

Record definitions for sensitive fields, data sources, purposes, update cadence, recipients, and differences between original and derived data. Lineage diagrams must reflect **actual running copies**; outdated architecture docs may not match current reality.

### Step 4 – Propose labels and minimization requirements

Stewards assess impact if data is exposed, altered, or unavailable; examine which fields, records, recipients, and timeframes are genuinely necessary. Assess re-identification risk for de-identified or small-group aggregated data. Propose mitigations while escalating decisions beyond their authority to the owner or authorized functions.

### Step 5 – Connect policy to controls

From metadata, generate actionable requirements: API field filtering, role- and purpose-based authorization, no secret logging, export limits, synthetic data for testing, per-copy retention, deletion/de-identification mechanisms, and backup controls.

### Step 6 – Reconcile with the live system

Verify that APIs return only authorized fields, actual permissions match recipient lists, data resides where declared, deletion schedules operate, and logs exclude unnecessary sensitive payloads. When discrepancies appear, open a governance issue with evidence, assignee, and target resolution date.

### Step 7 – Maintain on change events

Reviews should trigger when adding tables/fields, changing purpose, significantly scaling record volume, onboarding partners, opening APIs, creating analytics datasets, migrating clouds, adding logs or test environments, changing retention schedules, receiving valid deletion requests, or experiencing security incidents. Alongside event-driven reviews, organizations can establish periodic reviews based on labels and risk levels.

## 7. Example inventory maintained by a steward

Suppose a delivery platform uses recipient info to fulfill orders. Below is an **illustrative metadata sample**, not a mandatory catalog tool schema:

~~~yaml
asset_id: order.delivery_contact
display_name: "Recipient contact information"
business_definition: "Name, phone number, and address used for delivery fulfillment"
data_owner: order-operations-owner
data_steward: order-domain-steward
technical_owner: order-service-team
system_of_record: order-service
physical_locations:
  - id: orders-db
    kind: database
  - id: orders-backup
    kind: backup
classification: CONFIDENTIAL
classification_reason: "Contains contact details and address tied to orders"
fields:
  - name: recipient_name
    sensitivity: personal_data
  - name: recipient_phone
    sensitivity: personal_data
  - name: delivery_address
    sensitivity: personal_data
allowed_purposes:
  - fulfill_delivery
  - authorized_order_support
recipients:
  - name: delivery-partner
    purpose: fulfill_delivery
    field_scope:
      - recipient_name
      - recipient_phone
      - delivery_address
    record_scope: assigned_orders_only
log_policy: "Do not log raw contact data or credentials"
test_data_policy: "Prefer synthetic data; exceptions require approval"
retention_rule_ref: "approved-orders-retention-policy"
deletion_rule_ref: "approved-orders-erasure-workflow"
review:
  last_verified_at: "2026-11-25"
  verified_by: order-domain-steward
  next_review_basis: "Periodic and upon flow/purpose changes"
evidence_refs:
  - "order-api-field-contract"
  - "access-review-record"
  - "backup-lifecycle-configuration"
~~~

In a real system, owner IDs, policy IDs, and evidence documents must point to verifiable records. The YAML above **contains no real phone numbers or addresses**; the catalog should store necessary metadata rather than becoming another copy of sensitive data.

### 7.1. Three questions to audit a record

**Question 1: Which source is authoritative?** If multiple services hold `recipient_phone`, the steward must distinguish the source with authoritative update rights from read-only copies. That way, edits or deletions target the proper origin and its downstream recipients.

**Question 2: Where does data appear unexpectedly?** Upon discovering HTTP logs inadvertently capturing full payloads, the steward updates the exposure list, identifies the responsible team, and coordinates remediation. This may be a security incident requiring response, not just a documentation error.

**Question 3: Who proves the data is still needed?** For an export file left in a bucket after reconciliation, the steward asks the owner to confirm purpose and retention. If the need is over and no retention obligation applies, coordinate deletion per procedure; if retention is mandatory, restrict access and record the expiration schedule.

## 8. Stewards addressing commonly missed exposure points

### 8.1. Logs and tracing

Stewards work with engineering teams to specify **which fields must never be logged** and which identifiers may be logged only under controls. Do not store passwords, tokens, API keys, or payloads containing full contact details for debugging convenience. Metadata should indicate the policy and where filtering rules are tested.

Example of an operationally appropriate log entry:

~~~text
INFO shipment.updated request_id=evt-28fa
     order_ref=ORD-1024 status=accepted duration_ms=42
~~~

`order_ref` can still link back to an individual inside the system, so log access permissions and retention must align with actual sensitivity. Masking inside the log search UI does not replace **preventing unnecessary logging at the source**.

### 8.2. Copies, backups, and recovery

The inventory must record backup tiers and key copies by accessibility, location, retention, and accountable owner. Where immutable backups do not support immediate selective deletion, stewards coordinate to establish approved expiration schedules, access restrictions, and workflows preventing deleted data from re-entering production upon restore.

### 8.3. Analytics and derived data

A dataset without a name column may still identify individuals via timestamps, locations, and customer IDs. Stewards must record **derived sources, transformation logic, authorized recipient groups, and re-identification risk assessments**. Lower labels only with sufficient justification; small-group aggregations may still reveal individual information.

### 8.4. Staging and testing environments

Stewards collaborate with engineering to prioritize **synthetic data**, dedicated test secrets, access restrictions, and cleanup deadlines. If an exception requires real data, document the rationale, approval, detail-reduction measures, scope, and deletion time. "Hashed emails" are not necessarily anonymous if other combinable or lookup fields remain.

### 8.5. Partners and external systems

An inventory record's `recipients` field is sufficient only when it specifies which partner receives which fields, purpose, transmission method, onward sharing rules, retention, and mechanisms to request deletion or offboarding. Stewards maintain approval evidence and operational contacts; never assume sharing is compliant simply because an API connection succeeds.

## 9. Issue management: from detection to closure

Data stewards need a simple **issue register** so gaps are not forgotten between teams. Example:

| ID | Finding | Illustrative priority | Accountable party | Closure criteria |
| --- | --- | --- | --- | --- |
| INV-101 | Customer table lacks a data owner | High | Data domain leadership | Owner accepts accountability, catalog updated |
| INV-102 | Reporting API returns extra phone numbers | High | API team | Contract removes excess field, tests confirm |
| INV-103 | Logs store requests containing delivery addresses | High | Operations team | Logging stopped, stored logs assessed and remediated |
| INV-104 | Staging contains a copy of production | High | Development team | Replaced with test dataset, copy and backup cleanup verified |
| INV-105 | CSV export files have no expiration | Medium/High depending on data | Storage team and owner | Expiration schedule, access rights, and deletion evidence in place |

Priority depends on the organization's **classification, exposure likelihood, impact, scope, and response procedures**; the table is illustrative. If an active secret is discovered in logs, **escalate immediately to the appropriate incident response process**, including exposure scoping and credential revocation/rotation. Do not wait for the next catalog review cycle.

A complete tracking ticket generally includes: affected asset and system, evidence, potential impact, assignee, priority, remediation action, deadline, verifier, and post-fix verification links.

## 10. Inventory quality control

Metadata quality is a prerequisite for using the inventory for classification and minimization. Stewards must inspect the following dimensions:

| Quality dimension | Problem signal | Verification method |
| --- | --- | --- |
| **Completeness** | Assets missing owner, purpose, label, location, or retention | Mandatory field rules by asset type |
| **Accuracy** | Catalog states API returns only IDs, but live response includes phone numbers | Reconcile schemas, contracts, configs, and live flows |
| **Consistency** | Same field has differing meanings or labels across copies | Compare definitions, provenance, classification, and exceptions |
| **Currency** | Schema changed while `last_verified_at` is stale | Cross-check deployment events and verification schedules |
| **Traceability** | Unclear which source feeds BI or external partners | Build and verify lineage against pipelines, APIs, and events |
| **Actionability** | Labeled "Confidential" with no owner assigned to enforce access limits | Link metadata to owners, policies, tickets, and evidence |

### 10.1. A set of catalog validation rules

Below is **Python pseudocode** illustrating metadata checks, not production-ready software:

~~~python
REQUIRED = {
    "asset_id",
    "data_owner",
    "data_steward",
    "technical_owner",
    "classification",
    "allowed_purposes",
    "retention_rule_ref",
    "review",
}

def audit_asset(asset):
    issues = []
    for key in REQUIRED:
        if not asset.get(key):
            issues.append(f"missing:{key}")

    if asset.get("classification") in ("CONFIDENTIAL", "RESTRICTED"):
        if not asset.get("evidence_refs"):
            issues.append("missing:evidence_refs")

    for recipient in asset.get("recipients", []):
        if not recipient.get("purpose"):
            issues.append("recipient_missing_purpose")
        if not recipient.get("field_scope"):
            issues.append("recipient_missing_field_scope")

    return issues
~~~

These rules catch only **missing metadata**; they do not prove real data is protected. Stewards must coordinate checks on live permissions, API responses, logs, buckets, backups, TTL configs, and deletion runs. Validation rules should differentiate mandatory fields by asset type; for example, a public table may have different requirements than a personal-identifier dataset.

### 10.2. Measurable execution metrics

| Metric | Illustrative calculation | Additional checks needed |
| --- | --- | --- |
| Share of assets with owner | Assets with valid owner / total discovered assets | Is the owner active and accepting accountability? |
| Minimum metadata completeness rate | Assets meeting all required fields / total in-scope assets | Does metadata match reality or is it rubber-stamped? |
| Share of sensitive assets with approved purpose | Sensitive assets with at least one valid purpose / total sensitive assets | Are any sharing flows outside that purpose? |
| Share of copies with retention | Copies with retention schedules / total discovered copies | Are schedules enforced with deletion evidence? |
| On-time review rate | Assets verified on schedule / assets due for review | Are ad-hoc changes evaluated promptly? |
| Critical metadata issue resolution time | Time from ticket open to verified closure | Are tickets closed without fixing live systems? |

Percentage metrics require a **reliable denominator**. If only 20 assets are known while many databases and files remain undiscovered, reporting "100% of catalog has owners" means little. Combine automated discovery with business verification.

## 11. Daily, periodic, and change-driven tasks

### Daily or workflow-integrated

- Review newly declared assets, fields, topics, pipelines, or sharing flows.
- Answer engineer and analyst questions about field definitions, owners, labels, and purposes.
- Track high-priority issues, especially sensitive data found in logs, staging, or uncontrolled export points.
- Update the catalog after approved decisions; preserve evidence and change history.

### Periodic governance

- Review sensitive assets, copies, and recipients; reconcile actual privileges.
- Identify unused assets, data without retention limits, or unowned copy locations.
- Work with data owners to confirm ongoing purpose validity and decide whether to keep, narrow, or delete.
- Report inventory coverage, metadata accuracy, data flow changes, and unresolved exceptions.

### On change events

Trigger events requiring review include: new features collecting extra fields, partner integrations, processing purpose changes, major data scale increases, new APIs, new analytics datasets, cloud migrations, added logs or test environments, retention schedule updates, valid deletion requests, and security incidents. Stewards should be involved early in design and change workflows so issues are prevented before deployment.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assigning stewards to approve all sharing rights | Blurred accountability and exceeded authority | Define data owner, approvers, and delegation rules |
| Inventorying only table and database names | Missing sensitive data in fields, logs, files, and partners | Add logical layer, fields, flows, and copies |
| Metadata without specific purposes | Hard to tell which data is over-collected or mis-shared | Record purpose per flow and recipient group |
| Treating the catalog as a static record | Schemas, permissions, and destinations change while inventory rots | Tie reviews to deployment events and periodic checks |
| Labeling by storage location | Internal network data gets downgraded despite remaining sensitive | Label by impact, context, and applicable obligations |
| Marking "anonymized" after dropping names | Data can still be re-identified | Check linkability with other sources |
| Keeping every copy "just in case" | Expands exposure surface and hinders deletion | Require purpose, owner, permissions, and retention per copy |
| Claiming "deleted" after deleting only from source table | Data remains in backups, caches, logs, or partners | Track lineage, deletion workflows, and restore exceptions |
| Focusing on filling out catalog fields | Information may diverge from live systems | Verify via configs, permissions, APIs, and operational evidence |

## 13. Case exercise: finding ungoverned assets

**Scenario.** An e-commerce platform has a production orders table containing recipient name, phone, and delivery address. Support copies part of the table into CRM; analytics exports the entire dataset into the BI warehouse; staging uses production snapshots; API logs record full JSON payloads on errors. The data catalog lists only `orders-db`, without sharing approvers, retention policies, or copies. The team wants to onboard a new delivery-route optimization partner.

**Practice requirements:**

1. List **assets/flows** missing from the inventory, including indirect storage locations.
2. Assign decision-makers and implementers for each issue.
3. Propose minimum metadata to add before connecting the new partner.
4. Identify fields that **need not be transferred** to BI and staging.
5. Define evidence allowing the steward to verify the issues have been resolved.

### Solution guidance

**Step 1 – Expand the inventory.** Add the logical asset "Recipient contact information," the source table, and copies in CRM, BI, staging/snapshots, API responses, error logs, backups, CSV exports if any, and the new partner sharing flow. Record origin, status, and technical operations team for each point.

**Step 2 – Clarify roles.** The orders data owner approves purpose and sharing scope; the steward standardizes metadata, proposes labels, and tracks gaps; CRM/BI/API/DevOps teams narrow fields, permissions, and retention; security/privacy advise on protection requirements and relevant obligations.

**Step 3 – Add justification.** The catalog needs at least `asset_id`, owner, steward, definition, sensitive fields, classification level, storage location, data lineage, purpose, recipients, field/record scope, retention, deletion workflow, approval status, review date, and evidence links.

**Step 4 – Minimize.** BI calculating order counts or route trends can use aggregated data without individual names or phones. Staging should prefer synthetic data; error logs must not record contact payloads. The new partner receives only fields and orders genuinely required for the approved purpose.

**Step 5 – Verify.** Collect post-fix API contracts, verified response samples, tests confirming no contact info in logs, BI/CRM permission lists, evidence staging data was replaced, retention/TTL configs, and owner approval for the sharing flow.

### Checklist for data stewards before marking an asset "inventoried"

- [ ] Has an **identifier**, business definition, data source, and technical owner.
- [ ] Has a clearly assigned **data owner** and **data steward**.
- [ ] Sensitive fields and classification rationale are described; not just a generic label.
- [ ] Has approved usage purposes and authorized users/recipients.
- [ ] Has a diagram or table of **flows, copies, and derived data locations**.
- [ ] Redundant fields, granularity, record counts, and export scope have been reviewed.
- [ ] Has corresponding access, masking, logging, and test data policies.
- [ ] Has retention, deletion triggers, and handling for backups or copies when purpose ends.
- [ ] Metadata has been reconciled with live systems, with evidence and verification date saved.
- [ ] Every gap has a ticket, an accountable assignee, and a tracking process.

**Takeaway:** The data steward is the link that turns an asset list into an **actionable inventory**. When stewards maintain data meaning, ownership, purpose, sensitivity labels, data paths, and lifespans, the organization gains the foundation to collect less, share strictly within scope, protect logs/copies/tests, and delete data per policy. Implementers, approvers, and verifiers must be clearly identified so these decisions become real controls.
