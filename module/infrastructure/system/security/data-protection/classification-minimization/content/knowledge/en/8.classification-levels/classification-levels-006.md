# Personal data

## Learning objectives

After this lesson, learners will be able to:

- Explain **personal data** in terms of identifiability of a **specific individual**, directly or indirectly, and recognize why usage context must also be examined.
- Distinguish personal data from **sensitive data**, **direct/indirect identifiers**, **masked** data, **pseudonymization**, **anonymization**, and aggregated data.
- Assess personal data at **field, record, dataset, and sharing-flow** levels, rather than automatically assigning the same sensitivity tier to all data.
- Build an inventory and data map for personal data from collection through processing, copying into logs/caches/backups/testing, sharing, and deletion.
- Propose principles of **minimal collection, purpose limitation, authorization, masking, retention, deletion, and verification** for application systems.
- Spot common misconceptions when assuming a hashed string, public data, or a field without full names is no longer personal data.

## 1. What is personal data?

**Personal data** is information **relating to an identified or identifiable individual**, directly or indirectly, through that data itself or when combined with other relevant information and means of identification.

Obvious examples include names paired with contact details, phone numbers, personal emails, recognizable photos of a person, or account-linked profiles. However, personal data is **not limited to names, ID numbers, or addresses**. Customer IDs, purchase histories, IP addresses, device data, and predictive scores can all be personal data when they relate to an identifiable person.

For example, an e-commerce app stores only `customer_id = C-4821` in the orders table. If the organization also holds an accounts table mapping `C-4821` to the buyer's name and phone number, that ID remains linkable to an individual. Omitting full names from the same table **does not by itself make data anonymous**.

Identifiability must be assessed in **real-world context**: other combinable datasets, access to mapping tables, inference capability, purpose, and reasonably usable means of identification. One organization might not know the identity from a dataset alone, yet recipients or external sources could create substantial linkage potential.

> **Core question:** "Does this information relate to a person, and can that person be identified, directly or via reasonable linkage?"

### 1.1. Described individuals and data subjects

An individual whose data is involved is commonly termed a **data subject** in data protection literature. Specific rights, obligations, and processing conditions depend on applicable laws and policies, and cannot be derived completely from a `personal_data` tag alone.

Legal definitions vary by region, sector, and scenario. This lesson provides a **general technical and governance framework** for the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module; formal implementation must verify current regulations and decisions by accountable departments.

### 1.2. Do not equate personal data with secret data

A publicly posted email tied to an individual can still be personal data. An internal API key can be ultra-secret without describing a person; it is a different category of protected information. These concepts relate yet are distinct:

- **Personal data** describes the relationship of information to an identifiable individual.
- **Confidentiality / classification level** describes the protection level required by policy and risk.
- **Sensitive personal data** is a subset of personal data whose traits or impact demand stricter controls depending on context and, where applicable, relevant legal categories.

Therefore, **"personal data" is a data category, not a single classification level**.

## 2. Types of personal data and how to recognize them

### 2.1. Direct and indirect identifiers

| Group | Illustrative examples | What to assess |
|---|---|---|
| **Direct identifiers** | Full name with context, personal email, phone number, national ID number | Can point directly to a person; a common name alone may not uniquely identify |
| **Indirect identifiers** | Customer ID, cookie ID, device ID, IP address, order ID | Are there mapping tables, logs, or other data enabling identification? |
| **Contact and residence** | Delivery address, recipient, emergency contact details | Info may pertain to multiple people, not just the account holder |
| **Account and activity** | Login history, orders, usage behavior, support history | Tied to a user ID or linkable across events? |
| **Location and time** | GPS coordinates, movement history, location over time | Combining location sequences can reveal routines or identity |
| **Images, voice** | Portrait photos, call recordings, video featuring people | Can the person be recognized from content or external linkage? |
| **Inferred / generated data** | Account-linked risk scores, behavioral segments, preference predictions | If describing an identifiable person, inferred data can also be personal data |
| **Professional info** | Name-based work email, work schedules, HR evaluations | Work context does not automatically exclude personal nature |
| **Publicly available info** | Name and photo on a public profile | Being public does not strip personal data status or allow any purpose |

**Contextual example:** `192.0.2.14` belongs to an IP range reserved for documentation. In real systems, an IP address logged with timestamps, login sessions, accounts, or network metadata can help link to an individual. Assessment must rely on actual data and linkability, not just the column name `ip_address`.

A free-text `notes` field may inadvertently capture phone numbers, health conditions, or third-party details. Hence schema scanning by field name is only a **discovery hint**, insufficient to confirm data lacks personal elements.

### 2.2. Personal data that may be more sensitive by nature or context

Certain categories often require special review—such as health info, biometrics used to uniquely identify individuals, financial details, children's data, precise location, or data revealing significant private aspects. **Categories legally deemed sensitive are not identical everywhere.** Never invent a "universal legal list" for all organizations.

Nor should assessment rely solely on category names. For example:

- A recipient's phone number used to coordinate delivery carries different purpose and risk than a batch of phone numbers exported for user profiling.
- District-level delivery zones used for fee estimation may be less sensitive than minute-by-minute precise GPS tracks.
- Weekly aggregated order counts usually carry lower identification risk than per-account itemized purchase histories.
- Personal data combined with health or financial records may require stronger controls than when standing alone.

Classification aims to **assess impact when data is leaked, altered, lost, or used out of purpose** and select proportional controls.

## 3. Edge cases: is it personal data?

### 3.1. Identifiers and pseudonymized data

**Pseudonymization** replaces identifying details with codes or alternative values while maintaining additional information separately so re-linkage remains possible under defined conditions.

Example:

```text
customer_id:  C-4821
external_ref: PX-7A29
mapping:      PX-7A29 -> C-4821 -> customer profile
```

If the organization retains the ability to link `PX-7A29` back to a specific person via a mapping table or other data, the pseudonymized set must still be evaluated as personal data. Pseudonymization can **reduce risk when properly implemented and protected**, yet it is not equivalent to anonymization.

### 3.2. Hashing, encryption, and masking

| Measure | Primary effect | Does it guarantee data is no longer personal data? |
|---|---|---|
| **Hash** | Converts a value via a hash algorithm; depending on input and usage, may still be matched or guessed | **No.** If still linkable to a person or derivable from a value set, it still needs protection |
| **Encryption** | Reduces readability without the decryption key | **No.** Data can be decrypted and used per permissions; still relates to individuals |
| **Masking** | Hides part of a value in displays or exports | **No.** Original values may remain in DBs, APIs, logs, or copies |
| **Tokenization / pseudonymization** | Replaces values with tokens/reference codes | **Not by default.** Depends on mapping and re-linkage capability |
| **Aggregation** | Rolls multiple records into aggregate metrics | **Case-dependent.** Overly small groups or multi-dimensional combinations can leak info |
| **Anonymization** | Transforms so individuals are no longer identifiable under applicable criteria and context | **Only when evaluated and proven appropriate**, not self-declared |

For example, displaying `090****567` does not mean the backend may send the full number to every client. Permissions, purpose, API scope, and storage protection must still be controlled.

### 3.3. Anonymous and aggregated data

**Anonymization** requires assessing identifiability or re-identifiability from remaining data, combinable sources, and usable techniques. Dropping names and addresses or swapping in random numbers is merely **one transformation step**; it is insufficient to declare anonymity.

Suppose a report shows only "1 order in a very small area at 02:13." Combined with other public knowledge, readers could infer who placed the order. Aggregated data therefore requires additional evaluation of group size, granularity, and linkage scenarios prior to broad release.

Aggregated data can reduce risk considerably, yet **there is no universal group-size threshold** guaranteeing anonymity across all datasets and purposes.

## 4. Personal data and internal classification levels

Many organizations use `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, or another tier system. These are **policy examples**, not legally mandated tiers. Selecting a label requires checking identifiability, impact, purpose, recipients, and legal/policy constraints.

| Illustrative label | Meaning in a sample policy | Examples / notes when personal data is present |
|---|---|---|
| `PUBLIC` | Approved for release within defined scope | Personal contact details permitted for public posting remain personal data; publish strictly per defined purpose |
| `INTERNAL` | Internal use with lower expected impact | Operational metadata lacking clear identifiers, assessed for linkage risk; do not assume all personal data fits here |
| `CONFIDENTIAL` | Leak or misuse could cause significant impact | Customer IDs linkable to profiles, individual order histories, contact details in limited operational contexts |
| `RESTRICTED` | Tier requiring tight limits due to high impact or special obligations | Detailed profiles holding critical private data, sensitive financial/health info per policy, high-risk combined sets |

This table **illustrates reasoning**, not rigid assignments. Choosing a tier for phone numbers must follow specific policy and context—there is no rule that "every phone number is `RESTRICTED`" across all organizations.

A useful policy should document:

1. **Labeling criteria** grounded in impact and mandatory requirements.
2. **Classification granularity**: system, table, column, file, dataset, record, or flow.
3. **Rules for joined datasets**, exports, and copies.
4. **Corresponding controls** for access, sharing, masking, logging, retention, and deletion.
5. **Owners, verification workflows, exceptions, and review cadence**.

### 4.1. Classification must have appropriate granularity

A `customers` table may hold `customer_id`, `display_name`, `phone`, and a note field containing especially private info. Assigning one database-level label establishes baseline protection, yet cannot decide which fields may be displayed or sent to partners.

Similarly, a CSV file combining names, phone numbers, purchase histories, and addresses must be **evaluated as a new dataset**, even when each field already holds its own label.

When immediate field-level classification is infeasible, apply cautious controls matching higher risk and prioritize review. Never downgrade a label merely due to missing information.

## 5. Data inventory and data map for personal data

Before designing permissions, masking, retention, or deletion, know where personal data exists and which systems it flows to.

### 5.1. Places to inventory

| Asset type | Example in an ordering system | Key inventory questions |
|---|---|---|
| Primary DB | `customer_profile`, `shipping_details` | Which fields relate to individuals, who is the owner, and what is the purpose? |
| APIs and integrations | Checkout API, Shipping API | What is the minimal payload? Which recipients are authorized? |
| Events and queues | `OrderCreated`, retries, dead-letter queues | Do events carry full profiles? What are TTL and replay rules? |
| Caches and indexes | Redis profile cache, search indexes | What is cached and how is it invalidated on edits/deletions? |
| Logs and traces | Access logs, error reports, APM | Are request bodies, cookies, tokens, emails, addresses, or phones captured? |
| Backups / replicas | PostgreSQL snapshots, object backups | Retention, restore permissions, and risk of data resurrecting after deletion? |
| Analytics / BI | Warehouses, dashboards, CSVs | Are identifiable records needed, or only aggregated metrics? |
| Test environments | Staging, fixtures, production dumps | Can synthetic data or verified transformed sets be used? |
| Third parties | Carriers, email providers, support tools | Which fields are sent, for what purpose, duration, and recipient duties? |

Illustrative diagram:

```mermaid
flowchart TD
    U[Customer] -->|Order details| A[Checkout API]
    A --> D[(Order DB)]
    A -->|Order events| Q[(Event Queue)]
    Q --> W[Shipping Worker]
    W -->|Required delivery info| P[Shipping Partner]
    A -->|Safe metadata| L[(Logs/Traces)]
    D --> B[(Backup)]
    D --> C[(Cache/Search)]
    D --> X[Analytics]
    D --> T[Staging/Test per workflow]
```

This diagram **does not assert** every listed location currently holds identifiable data. In real deployments, verify event schemas, log configs, BI feeds, snapshots, caches, and partner contracts/flows. Some paths may transmit only reference IDs or aggregates; record actual contents accurately.

### 5.2. Metadata to store

An inventory record for personal data should include `asset_id`, data owner, technical custodian, location and environment, list of fields/categories, source, destinations, processing purposes, policy labels, permission scope, retention, deletion mechanism, related copies, and verification evidence.

**The inventory should hold metadata, not raw personal records.** Do not store real emails, phone numbers, tokens, ID photos, or connection strings with passwords merely "as examples" inside a governance catalog.

Illustrative YAML example:

```yaml
asset_id: orders.shipping_details
asset_type: database_table
environment: production
data_owner: logistics-operations
technical_owner: order-platform
purpose_ids:
  - P-FULFILL-DELIVERY
fields:
  - name: shipment_id
    category: linkable_identifier
    personal_data: true
    classification: CONFIDENTIAL
  - name: recipient_phone
    category: direct_contact
    personal_data: true
    classification: RESTRICTED
  - name: delivery_address
    category: address
    personal_data: true
    classification: RESTRICTED
downstream_assets:
  - shipping.dispatch_queue
  - partner.shipping_request
  - recovery.orders_backup
access_policy: order-fulfillment-access-policy
retention_rule: shipping-lifecycle-policy
deletion_workflow: shipping-data-expiry
last_verified_at: "2026-11-30"
verification_state: owner_reviewed
```

Labels like `CONFIDENTIAL`/`RESTRICTED`, `personal_data: true`, and rules are **educational metadata suggestions**. They do not enforce controls themselves or prove owners completed all legal reviews. `owner_reviewed` also does not mean live configurations have been verified.

## 6. Processing purpose determines which data is genuinely needed

Defining personal data identifies **what needs protection**. A **purpose statement** explains why each field is collected, processed, and shared. Both activities must stay coupled.

Example delivery purpose:

> "Use the recipient's name, contact details, and address of an active order to arrange shipping and coordinate delivery."

Field-by-field mapping:

| Field | Needed for the illustrative delivery purpose? | Handling direction |
|---|---|---|
| `shipment_id` | Yes, to dispatch and reconcile the order | Use only for orders within assigned scope |
| `recipient_name` | Usually needed to deliver to the right person | Scope access by order; send to partner only when needed |
| `recipient_phone` | May be needed to contact upon delivery | Provide only to roles/partners handling the active delivery |
| `delivery_address` | Needed to deliver to the right place | Protect in transit/at rest; limit logs and exports |
| `date_of_birth` | Not evidently needed for standard delivery | Exclude from delivery DTOs unless a separate valid purpose exists |
| `marketing_preferences` | Not directly tied to delivery execution | Do not share with partners merely because it exists in the profile |
| `browsing_history` | Unneeded for this purpose | Exclude from delivery APIs/events |

This illustrates **business necessity analysis**, and does not by itself establish legal validity for the activity. A field may serve another purpose, but must be documented and governed separately.

### 6.1. Purpose and legal basis are not the same

Even a crystal-clear purpose like "send receipts for completed orders" still requires accountable roles to check processing conditions/legal basis, transparency notices, recipients, data subject rights, and other applicable regulatory duties.

Do not assume personal data processing **always relies on consent**, nor assume a reasonable business purpose suffices on its own. Legal bases and conditions must follow applicable legal frameworks and cannot be inferred from classification labels.

### 6.2. Preventing scope creep beyond original purpose

An email used to send receipts could also serve advertising, yet **that may constitute a separate purpose** needing independent assessment. A team should not export all customer emails for marketing blasts merely because they already hold order-fulfillment access.

When adding consumers, vendors, or features, revisit the purpose statement, field list, processing basis/conditions, user notices and choices where applicable, retention, copy creation points, and access permissions.

## 7. Minimizing personal data in system design

**Data minimization** requires restricting data by purpose, granularity, recipient scope, and lifetime. For personal data, apply this from UI forms through APIs, jobs, reports, and test environments.

### 7.1. Minimizing at collection

- **Do not collect "just in case":** request birthdates, full addresses, or extra ID details only when a defined purpose and corresponding processing basis exist.
- **Choose appropriate granularity:** if only a delivery zone is needed, continuous precise GPS tracking is likely unnecessary.
- **Justify optional/mandatory fields:** marking a field optional does not automatically make it necessary for the purpose.
- **Limit free text:** free-text notes easily pick up unexpected health, family, or third-party details; provide input guidance and suitable controls.

### 7.2. Minimizing during querying and transmission

Suppose a worker only needs shipment ID, name, contact phone, and address:

```sql
SELECT shipment_id, recipient_name, recipient_phone, delivery_address
FROM shipping_details
WHERE shipment_id = :shipment_id
  AND status = 'READY_FOR_DISPATCH';
```

This SQL only illustrates **selecting exact fields and records**. It does not verify the caller has permission to process the order or an appropriate purpose. Authorization checks must run at the appropriate layer before returning data.

A partner DTO might look like:

```json
{
  "shipment_id": "SHIP-0317",
  "recipient": {
    "name": "Sample Recipient",
    "phone": "0900000000",
    "delivery_address": "Mock Address"
  }
}
```

The address and phone above are placeholder values; real systems must apply authorization, transport security, copy restrictions, log redaction, and recipient processing constraints.

### 7.3. Minimizing copies and sharing scope

- If a consumer only needs an order ID, consider sending the ID instead of the full object; also check availability and query behavior during source outages.
- If BI only needs weekly order counts, consider aggregating at the source rather than syncing identities and detailed histories.
- Restrict bulk CSV exports, email attachments, and download links; establish owners, permissions, and expirations.
- Avoid moving production data to staging/test whenever synthetic data can meet testing needs.
- Record all copies in inventory, including places storing data automatically like retry queues, logs, caches, and backups.

Minimization does not mean deleting essential redundancy. Backups and replicas support recovery, availability, and retention duties; balance copy counts, durations, permissions, and RPO/RTO targets.

## 8. Lifecycle controls for personal data

### 8.1. Collection and transit

At APIs/forms, validate purpose, capture exact fields, and validate inputs. When transmitting between services or to partners, apply system authentication, authorization, transport encryption, and field restrictions. Also review **client-side storage** if browsers or apps maintain caches, local storage, or offline copies.

Never log raw requests just for debugging. Tokens, cookies, identifying headers, and contact fields can enter access logs, reverse proxies, or APM if poorly configured.

### 8.2. Storage, authorization, and masking

Encryption at rest and access controls play complementary roles: encryption does not guarantee every account with key access has a business reason to read the data.

In support UIs, display `090****567` for tasks not requiring full numbers. When an approved contact need arises, check permissions by **role, order object, and purpose** before revealing full values. Audit events should log only metadata sufficient for review.

**UI masking does not protect an API still returning full masked fields.** Inspect DTOs, responses, exports, caches, clipboards, logs, and screenshots in context.

### 8.3. Logs, traces, and monitoring

A log containing `request_id`, timestamp, endpoint name, and error code usually serves operational needs well. Logs containing full phone numbers, emails, addresses, or full JSON requests create a personal data copy inside observability systems.

Recommendations:

1. Design log schemas for troubleshooting needs; avoid dumping whole objects.
2. Redact or drop sensitive fields **before emitting logs**.
3. Test happy paths, error paths, timeouts, retries, and exception handlers.
4. Enforce separate log read permissions and retention; control exports/forwarding to observability vendors.
5. Review legacy logs and long-term archives if unnecessary personal data was previously logged.

### 8.4. Backups, archives, and recovery

Backups can hold point-in-time snapshots of personal data. Define:

- Recovery objectives and reasons for keeping backups.
- Who may create, download, read, restore, and delete backups.
- Encryption, key management, storage regions, and required copy counts.
- Retention, expiration schedules, exceptions, or legal holds.
- Verification procedures when data deleted at source **reappears after restoring an old backup**.

Never claim "completely deleted" merely because a primary database DELETE succeeded. With immutable backups, immediate per-record deletion may be infeasible or conflict with retention duties; govern access, lifecycle, and post-restore handling per approved policy.

### 8.5. Testing and development

Personal data remains personal data if copied into a test environment. Renaming tables, running inside an internal network, or masking a few digits does not render data anonymous.

Prefer:

- **Synthetic data** generated specifically for tests, covering desired edge cases.
- Transformed sets only when re-identifiability has been evaluated and approved.
- Separate accounts and permissions between production and staging.
- Limited lifetimes for fixtures, test backups, and test logs.
- Verifying external testing or observability tools do not ingest excess data.

## 9. Retention, updates, and deletion of personal data

Classifying a field as personal data does not specify **how many days** to keep it. Retention must follow purpose, retention obligations, recovery needs, policy, and genuinely applicable legal conditions.

A lifecycle rule may specify:

| Field | Meaning |
|---|---|
| `asset_id` | Data asset/store |
| `purpose_id` | Valid purpose or purpose group justifying retention |
| `retention_trigger` | Event starting the clock: order completed, account closed... |
| `retention_period` | Approved duration |
| `exceptions` | Retention cases under evaluated obligations or reasons |
| `deletion_path` | Deletion jobs, object expiration, cache invalidation, downstream handling |
| `verification` | Job evidence and tracking of failures/exceptions |
| `owner` | Role accountable for decisions and outcome checks |

### 9.1. Deletion request processing flow

```mermaid
flowchart TD
    R[Request or expiration event] --> V[Verify scope, conditions, exceptions]
    V --> I[Check inventory, lineage, and data map]
    I --> D[(Source data)]
    I --> C[(Cache / Search)]
    I --> Q[(Queue / Export / BI)]
    I --> P[Data recipients / partners]
    I --> B[(Backup / Archive)]
    D --> E[Reconcile outcomes]
    C --> E
    Q --> E
    P --> E
    B --> E
    E --> F[Record minimal evidence and track backlog]
```

This is a governance diagram and **does not imply every branch must delete simultaneously**. Verify requests and conditions first. Destinations may carry separate obligations, technical limits, or agreements. Where immediate deletion is impossible, assign an owner, deadline, access restrictions, and backlog status.

Evidence should capture request ID, asset, timestamp, outcome, and exceptions; avoid creating new personal data copies in deletion logs.

## 10. Labeling personal data in inventory and deployment workflows

A policy may define field-level labels and derive dataset/export rules. Yet identifying personal data types generally requires combining **automated discovery with business verification**.

### 10.1. Schema and context-based discovery

Field names like `email`, `phone`, and `date_of_birth` are useful indicators but not completely reliable. Fields named `payload`, `comment`, or `metadata` can contain personal info despite non-suggestive names.

Practical steps:

1. **Discover:** inspect schemas, API contracts, event schemas, stores, logging systems, and existing inventory.
2. **Identify data:** distinguish direct identifiers, indirect identifiers, behavioral data, inferred data, free text, and linkage risk.
3. **Define purpose:** which activity uses each field, and who is the owner?
4. **Label and control:** weigh risk, impact, and processing conditions using organizational classification policy.
5. **Verify:** accountable roles verify labels and live contents within permitted scope.
6. **Maintain:** review when adding fields, consumers, exports, partners, aggregates, or environments.

DLP tools or regex detection produce **false positives and false negatives**. Digit strings resembling phone numbers might be order codes; free-text paragraphs without fixed patterns can reveal private details. Sampling for verification must also adhere to permissions, purpose, and access restrictions.

### 10.2. Managing policies across copies and destinations

Labeling a field in a database does not guarantee the label follows the data through queues, CSV files, or third parties. Link `asset_id` and `flow_id`, map transformations and copies; when transferring to destination systems, preserve protection tiers and applicable obligations.

If an export mixes multiple categories, **re-evaluate the entire bundle**. Do not just inherit the least sensitive field's label. Likewise, copying pseudonymized data still requires checking linkage potential against mapping tables or other sources at the destination.

### 10.3. Illustrative technical rules

The table below shows sample design requirements turning classification into controls:

| Scenario | Technical decision to verify | Suitable evidence |
|---|---|---|
| Support API only needs order status | DTO contains only status/order ID; no contact info unless needed | Response contract tests |
| Agent needs phone number when coordinating delivery | Role, order, and purpose-based access; masked by default | Access control tests and UI/API checks |
| Event for analytics service | Exclude direct identifiers if only statistics are needed | Event schema and test payloads |
| Checkout logs on error paths | Never log raw requests or tokens | Normal/error/retry log tests |
| CSV exported to carrier | Only active deliveries and required fields; download limits | Field set review, permissions, and export TTL |
| Copying data to staging | Use synthetic data or approved transformations | Fixture and retention check results |
| Deleting expired records | Handle source and copies per policy | Deletion reports, downstream results, exception states |

## 11. End-to-end example: customer info in an e-commerce system

Suppose a profile table has these fields:

```text
customer_id | display_name | phone | email | delivery_address | birth_date
```

The app supports four activities: shipping, sending receipts, customer support, and regional order analytics. One assessment approach is illustrated below:

| Purpose | Minimal data to consider | Receiving/processing path | What to restrict |
|---|---|---|---|
| Delivery | Order ID, recipient name, contact phone, address | Shipping service / partner | Do not pass birthdate, marketing email, or browsing history |
| Sending receipts | Recipient email, order ID, transaction details needed on receipt | Receipt service / email provider | Do not reuse transactional emails for marketing by default |
| Order inquiry support | Order ID, status; contact details only when workflow requires | Support UI / API | Mask fields not needing full display by default |
| Regional statistics | Order count, timestamp, region at suitable granularity | Aggregation job / BI | Do not retain identifiable profiles if reporting needs none |

If `birth_date` was added to the table merely "for future use," the design team must revisit purpose and necessity. Having collected a field for one activity does not create unlimited permission to reuse it.

### 11.1. Incident response illustration

After a release, the app begins writing full `shipping_request` objects into error logs. Operations must:

1. **Stop further emission:** fix the logging call and source redaction configuration.
2. **Contain:** identify collectors, vendors, log copies, authorized viewers, and retention.
3. **Assess:** determine personal data categories and impact per policy; check applicable incident response obligations.
4. **Handle recorded data:** within permission scope and retention rules, restrict access and remove unneeded data where permitted.
5. **Verify:** inspect logs across normal and error paths; store metadata-level evidence.
6. **Update:** inventory, data map, review criteria, and coding guidelines to prevent recurrence.

Deleting one sample log line **does not prove** all log stores and copies were handled; verification scope must be stated honestly.

## 12. Common mistakes

| Flawed claim or practice | Risk | Better approach |
|---|---|---|
| "No names means not personal data." | Misses mappable IDs, IPs, cookies, behavioral data | Assess direct/indirect linkage and context |
| "Hashed emails are anonymous." | Hashes can be matched, linked, or guessed from candidate sets | Assess pseudonymization, re-identifiability, and permissions |
| "Public data is no longer personal data." | Out-of-purpose use, missing safeguards on person-related data | Separate public availability from data nature and processing rules |
| "All personal data gets the same highest label." | Fails to reflect actual impact, purpose, and tailored controls | Policy-based criteria with baseline levels and clear exceptions |
| "Work emails and employee logs are business data, not personal." | Overlooks data describing identifiable employees | Assess described individuals and identifiability |
| "Encryption means protection is done." | Authorized users/keys can still read or export out of purpose | Combine access controls, minimization, auditing, and retention |
| "Masking on screen is enough." | APIs, caches, exports, or logs still hold full values | Check every place data exists and travels |
| "Staging is internal, so production dumps are fine." | Creates sensitive copies in broad-access environments | Prefer synthetic data; approve exceptions with time limits |
| "Cache TTL deletes all copies." | Cache backups, queues, exports, or third parties retain copies | Use inventory/lineage and per-location deletion workflows |
| "Classified once, done forever." | New fields, joins, and recipients alter risk | Review on change events and periodic reconciliation |
| "Keep extra data just in case." | Increases breach scope, cost, lifecycle burden | Tie every field to purpose, duration, and accountable owner |

## 13. Hands-on exercise: classifying data for a delivery feature

**Scenario:** An ordering system captures `customer_id`, recipient name, phone number, address, order ID, birthdate, precise delivery coordinates, and free-text notes. Orders flow through Order API, database, queue, worker, shipping partner, BI warehouse, application logs, backups, and staging.

### 13.1. Tasks

1. Distinguish which fields are **direct identifiers**, **indirect identifiers**, context-dependent high-sensitivity personal data, and data insufficient to classify in isolation.
2. Build an `asset_id`/`flow_id` table to inventory personal data in the DB, queue, partner, logs, BI, backups, and staging; flag locations where data scope is unknown.
3. Write a purpose statement for delivery. Propose the minimal field set for the partner-facing API.
4. Evaluate generating a CSV of all orders for the partner "to reference"; identify details to drop or replace with on-demand queries.
5. Propose controls: per-order permissions, UI masking, log redaction, appropriate TTLs, copy restrictions, and testing with synthetic data.
6. Describe handling when a customer changes address or when data expires / a valid deletion request arrives—covering caches, queues, exports, backups, and partners.
7. Name three **verification artifacts** proving the design applied corresponding controls.

### 13.2. Suggested solution guide

| Field / asset | Initial assessment | Suggested action |
|---|---|---|
| `customer_id` | Indirect identifier if mappable to a person | Restrict who holds mapping table and usage scope |
| Name, phone, address | Directly relates to recipient; protection per policy | Send only for active deliveries; limit logs and exports |
| `birth_date` | Personal data, potentially higher sensitivity by context | Do not forward to shipping partners without specific purpose |
| Precise GPS | Can relate to individuals and movement patterns | Collect only if genuinely needed; check precision and retention |
| `order_id` | Linkable to individuals inside the system | Do not expose publicly alongside mapping data or transaction details |
| `free_text_notes` | Cannot conclude from column name alone; may hold sensitive info | Restrict input, review contents by permission, avoid free distribution |
| Request logs | May capture personal data via serialization | Never log raw requests; test error and retry paths |
| BI dataset | Does not automatically need identifiable data | Aggregate by time/region; check linkage risk |
| Staging copy | If copied from production, likely remains personal data | Use synthetic data or approved transformations |
| Backups | Typically hold full records as of backup time | Retain per recovery objectives; control permissions, retention, and restores |

Sample purpose statement:

> "Use recipient and active-order details to dispatch shipping, coordinate delivery, and confirm order status."

For this purpose, a delivery API can use shipment ID, name, contact phone, and address scoped to the order. Sending precise GPS, birthdates, or raw notes must be evaluated separately; do not inherit the source object wholesale.

### 13.3. Self-check criteria

A strong answer states **why a field relates to an individual**, **linkability**, **labeling context**, **specific purpose**, **data paths**, **accountable owners**, **retention/deletion rules**, and **operational evidence**. Never assign a fixed sensitivity tier or legal retention period to all personal data indiscriminately.

## 14. Checklist for handling personal data in systems

- [ ] Assessed direct identifiers, indirect identifiers, inferred data, and cross-dataset linkage risk.
- [ ] Distinguished personal data, sensitive personal data, and internal classification labels.
- [ ] Established purpose statements, owners, and processing conditions verified against applicable regulations.
- [ ] Defined minimal field and record scopes for each feature/consumer.
- [ ] Inventoried databases, APIs, caches, queues, logs, exports, analytics, backups, tests, and partners.
- [ ] Applied risk-appropriate labels and controls, accounting for combined datasets.
- [ ] Designed role/object/purpose-based access controls and masking at display points.
- [ ] Excluded full payloads, contact details, and tokens from logs unless strictly needed and controlled.
- [ ] Defined retention, deletion/expiration rules, and copy/backup/partner handling where applicable.
- [ ] Evaluated pseudonymization, aggregation, or anonymization rather than self-declaring anonymity.
- [ ] Test environments prefer synthetic data; exceptions carry clear owner, controls, and time limits.
- [ ] Re-verification runs when fields, purposes, recipients, systems, or policies change.

**Remember:** Personal data is identified by its **connection to an identifiable individual**, not merely by field names or secrecy levels. Accurate classification considers context, combination potential, and impact; sound governance connects that label to **processing purpose, minimal data, sharing permissions, masking, retention, deletion, and control over every copy** across the lifecycle.
