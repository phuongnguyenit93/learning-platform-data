# Classification for Structured Data

## 1. Objective and Context

**Structured data** is data organized under a definable schema: tables, records, columns, keys, data types, and relationships. Beyond relational databases, this concept covers data warehouse tables, schema-defined CSV/Parquet files, fixed-field API exchange payloads, and well-defined attributes in document databases.

In this lesson, **data classification** is the process of determining sensitivity, information category, usage purpose, and protection requirements for each dataset or its components. Classification serves as input to *data minimization* policies: collecting, processing, sharing, and retaining only what is needed for a valid purpose.

After this lesson, learners can:

- Distinguish classification at database, table, column, row, and value levels; select appropriate granularity.
- Label according to **content, identifiability, usage context, and exposure impact**, rather than relying purely on SQL data types.
- Build a data dictionary containing sensitivity labels, owners, processing purposes, access controls, and retention rules.
- Translate classification labels into enforcement measures: column/row authorization, masking, query limits, export controls, retention, and deletion.
- Handle labels when data is copied, joined, aggregated, or sent into logs, test data, and analytics systems.

The running example is an e-commerce system storing customer profiles, orders, and operational data. Principles also apply to banking, HR, healthcare, or SaaS systems, though detailed policies must be tailored to the organization's real context and obligations.

## 2. Classify by Meaning, Not by Column Type

Two columns sharing the `VARCHAR` type can require completely different protection levels:

| Source and Column | Meaning | Initial Assessment |
|---|---|---|
| `product_catalog.display_name` | Published product name | May be public |
| `ops_job_runs.job_name` | Internal job name | Internal; may reveal system structure |
| `customer_profiles.customer_id` | Internal ID linked to a buyer | Context-dependent business/privacy sensitivity; do not treat UUID as anonymous |
| `customer_profiles.email` | Direct customer identifier | Requires strict protection |
| `payment_methods.payment_token` | Reference token usable with payment systems | Very sensitive when token can be used or decoded via lookup |
| `security_events.ip_address` | IP address in event records | Can link users/devices; label depends on context and purpose |

This yields three consequences:

1. **Technical types are not protection labels.** `TEXT`, `INTEGER`, or `UUID` say nothing about sensitivity; column names can also mislead.
2. **The same field changes risk level with context.** A city in a geographic catalog differs from a city attached to a profile with an email and purchase history.
3. **Combined data can be more sensitive than single sources.** Approximate age + postal code + transaction time can sometimes suffice to deduce identity; table joins or narrow filters can leak info even without outputting an email column.

Distinguish these two label axes:

- **Data category** answers *what information is this?* For example: direct identifier, indirect identifier, transaction data, access secret, operational data.
- **Sensitivity level** answers *if read, modified, or shared out of scope, what is the impact?* For example: public, internal, confidential, restricted.

Beyond these two axes, a classification record must capture **usage purpose**, **authorized processors**, **allowed transfer destinations**, and **retention end conditions**. Data classification cannot replace evaluating valid processing purposes and bases.

## 3. Classification Tiers and Labeling Scope

A reference system uses four tiers; tier names are internal conventions, not universal legal definitions:

| Tier | Characteristics and Examples | Control Direction |
|---|---|---|
| **Public** | Product descriptions, content approved for publication | Publishing approval workflow; prevent accidental joins with private data |
| **Internal** | Operational job names, unpublished high-level metrics | Authenticate and restrict to staff/systems needing access |
| **Confidential** | Traceable customer IDs, order histories, detailed business data | Role- and purpose-based permissions; encryption, access logging, export limits |
| **Restricted** | Personal emails/phone numbers, shipping addresses, usable payment tokens, fraud-investigation flags | Task-based permissions, column/row controls, UI masking, strict access/export reviews |

Systems may use three or five tiers, but must clearly define **who holds label decision authority**, corresponding controls, escalation/downgrade criteria, and how labels propagate to other systems. Information constituting personal data still requires processing aligned with purpose and applicable rules, even if part of it is already public.

### 3.1. Choosing the Unit of Classification

| Granularity | When Useful | Limits to Watch |
|---|---|---|
| **Datastore / database / schema** | Set baseline container protection, e.g., payments schema | Overly broad defaults can hinder using low-sensitivity fields |
| **Dataset / table** | Assign owner, retention, access permissions, sources, and targets | Tables often contain columns with differing sensitivity |
| **Column / attribute** | Best suited for distinguishing `email`, `order_total`, `created_at`, `product_name` | Requires additional handling for special values and free-form text |
| **Row / record** | Block cross-tenant access, investigation data, specially restricted profile groups | Cannot rely solely on column labels; bind policies to records and caller identity |
| **Value / cell** | When one column holds mixed values, e.g., free-form notes occasionally holding personal info | Hard to automate completely; restrict free-text input and inspect content |

**Initial safety rule:** if a table contains a `Restricted` field, apply the container's default protection at the highest level to prevent over-broad reads. Simultaneously store **column-level labels** to carve out subsets with appropriate protection. Downgrading a view or derived table must be reviewed based on total output, re-joinability, and sharing purpose; never downgrade merely because one sensitive column was dropped.

### 3.2. Data Map Example

Suppose the following tables exist:

~~~
customer_profiles(
  customer_id, full_name, email, phone, city,
  birth_date, marketing_opt_in, created_at
)
purchase_orders(
  order_id, customer_id, order_total, order_status,
  delivery_address, placed_at
)
payment_methods(
  payment_method_id, customer_id, payment_token
)
product_catalog(
  product_id, display_name, published_price
)
~~~

| Field | Information Type | Proposed Label | Example Purpose |
|---|---|---|---|
| `product_catalog.display_name` | Published catalog | Public | Product display |
| `product_catalog.published_price` | Published pricing | Public | Product display |
| `customer_profiles.customer_id` | Linkable identifier | Confidential | Lookup and join profiles/orders |
| `customer_profiles.full_name` | Direct identification | Restricted | Delivery, support requiring verification |
| `customer_profiles.email` | Direct identification and contact | Restricted | Login, transaction notices |
| `customer_profiles.phone` | Direct contact | Restricted | Delivery, support |
| `customer_profiles.birth_date` | Personal attribute | Restricted | Only when a feature genuinely requires birth date |
| `customer_profiles.city` | Coarse location tied to individual | Confidential | Logistics coordination |
| `customer_profiles.marketing_opt_in` | Individual choice | Confidential | Enforce promotional contact eligibility |
| `purchase_orders.order_total` | User-tied transaction | Confidential | Payment, order processing |
| `purchase_orders.delivery_address` | Specific address | Restricted | Order delivery fulfillment |
| `payment_methods.payment_token` | Usable financial reference | Restricted | Transacting via payment provider |

This is an **example classification for discussion**, not a mandatory policy for every system. A `customer_id` exposed alongside a lookup tool may need elevation from `Confidential` to `Restricted`. If a feature only needs to confirm minimum age eligibility, `birth_date` can be dropped entirely and replaced with an `age_eligible` attribute, provided collection and verification remain valid.

## 4. Classification Workflow from Inventory to Policy

### Step 1: Inventory Structured Sources

Catalog operational databases, staging tables, temp tables, warehouses, read replicas, snapshots, backups, export files, and test datasets. Each entry should include at minimum:

- Dataset ID, source system, and storage environment.
- Business owner and technical custodian.
- Schema, field descriptions, join keys, and sanitized sample data.
- Inbound/outbound flows, receiving partners, reports, and dependent apps.
- Processing purpose, intended consumers, creation time, and retention-end event.

**Note:** reading schemas alone or running dictionary scanners can miss personal info buried in `note`, `metadata JSONB`, file paths, event payloads, or ambiguously named columns. Inventorying must inspect generation flows and data samples inside authorized environments.

### Step 2: Determine Semantics and Linkability

For each column, ask:

1. Does the value directly identify a person, account, device, or organization?
2. Can it link via primary/foreign keys, mapping tables, logs, or external sources to identify someone?
3. Does the value enable sensitive actions such as login, payment, password reset, or approval?
4. If exposed, altered, or misused, what is the specific consequence?
5. When columns are combined, do they raise re-identification risk, behavioral inference, or secret disclosure?

A `customer_id` field is usually an **indirect identifier**, not automatically anonymous data. Email hashes can still be guessed or matched if source values are enumerable; encryption or tokenization blocks direct reading yet does not by itself turn data into anonymous data.

### Step 3: Apply Substantiated Labels and Assign Ownership

Apply labels at least at table and column level. Add row-level labels when policies involve tenants, profile groups, or case statuses. Record a concise classification rationale, approver, version, and review date. Unidentified or unowned data should receive a conservative default policy until resolved.

The YAML data dictionary example below is **illustrative documentation metadata only**, not a configuration file to create:

~~~yaml
dataset: commerce.customer_profiles
owner: customer_operations
default_classification: restricted
schema_version: 3
fields:
  - name: customer_id
    category: indirect_identifier
    classification: confidential
    purposes: [order_fulfillment, customer_support]
    access_roles: [order_service, support_service]
  - name: email
    category: direct_identifier
    classification: restricted
    purposes: [account_login, transaction_notice]
    access_roles: [identity_service, notification_service]
    export: denied_by_default
  - name: birth_date
    category: personal_attribute
    classification: restricted
    purposes: [age_verification_only_if_required]
    access_roles: [eligibility_service]
    minimization_review: replace_with_age_eligible_when_possible
retention:
  trigger: account_closure
  rule_ref: policies/customer-records
  legal_hold_exception: reviewed_and_time_bounded
review:
  owner_approval: required
  recheck_on: [schema_change, purpose_change, new_data_recipient]
~~~

The dataset-level `default_classification` creates an overall guardrail; field-level `classification` enables selective authorization. `retention.rule_ref` must point to a rule with duration, trigger event, and approved exceptions; never infer one blanket retention period for all customer data.

### Step 4: Bind Purpose and Access Conditions

For each purpose, define **minimum required fields**, allowed roles, allowed actions, tenant/record scope, and data transfer channels. Enforcement rules should check identity/role, purpose, resource, scope, and expiration together.

| Task | Data Genuinely Needed | Data Excluded from Task |
|---|---|---|
| Send order notifications | Appropriate contact address, order ID, status | Date of birth, payment token, other order history |
| Staff order status lookup | Order ID, status, masked verification hint | Full phone number, date of birth, payment token |
| Regional revenue report | Month, sufficiently broad region, order count, total revenue | Name, email, street delivery address |
| Testing order creation | Mock accounts, mock products, mock delivery data | Real customer copies and logs holding real info |

If a field serves multiple valid purposes, document each purpose separately. Never legitimize over-collection merely via an "internal" label.

### Step 5: Establish Technical Controls

Enforce policies wherever data is actually accessed: DBMS, APIs, background services, ETL jobs, BI tools, and export stores. Combine role-based (`RBAC`), attribute-based (`ABAC`), row-level security, column-level controls, restricted views, and use-case masking.

### Step 6: Test and Monitor

Verify both allowed and must-deny outcomes: cross-tenant access, `SELECT *` via a BI role, new columns leaking into exports, logs recording sensitive data, backup restores reintroducing deleted records. Rule/keyword label discovery only provides suggestions; domain experts must verify ambiguous cases.

### Step 7: Maintain Labels as Systems Change

Re-run assessments when adding columns, changing processing purposes, connecting new sources, opening APIs/partners, feeding data into AI pipelines, building predictive models, or changing retention processes. Define who may approve label downgrades and log rationales for audit.

## 5. Enforcing Classification via SQL and Access Layers

Labels hold value only when turned into real controls. The PostgreSQL example below assumes `purchase_orders` has `order_id`, `customer_id`, `order_status` and `customer_profiles` has `customer_id`, `phone`.

A view for support staff exposes only order ID, status, and a **masked phone number hint**:

~~~sql
CREATE VIEW support_order_lookup AS
SELECT
    o.order_id,
    o.order_status,
    CASE
        WHEN c.phone IS NULL THEN NULL
        ELSE CONCAT('***', RIGHT(c.phone, 4))
    END AS phone_hint
FROM purchase_orders AS o
JOIN customer_profiles AS c
  ON c.customer_id = o.customer_id;

-- Roles are created and managed separately in the authorization system.
REVOKE SELECT ON customer_profiles FROM support_reader;
GRANT SELECT ON support_order_lookup TO support_reader;
~~~

This is an **illustration of column-level exposure reduction**, not a complete access policy. Ensure `support_reader` cannot read the source table via another role, ownership rights, or indirect paths. This view also does not yet restrict which agent sees **which rows**; the application or DB must verify customer, order, tenant scope, and operational rights. The last four digits can still be sensitive in certain contexts, so the output label must be evaluated.

For an authenticated customer's query, order ownership can be enforced as follows:

~~~sql
SELECT o.order_id, o.order_status, o.placed_at
FROM purchase_orders AS o
WHERE o.order_id = :requested_order_id
  AND o.customer_id = :customer_id_from_authenticated_session;
~~~

`:customer_id_from_authenticated_session` must come from the authenticated session, **never** trusting a caller-supplied `customer_id` directly. In multi-tenant systems, enforce tenant checks on every access path; row-level security policies may be added and tested across multiple roles.

In BI systems, instead of exposing all of `purchase_orders` to analysts, create a projection holding only report fields, such as `order_analytics_minimized(month, region, customer_id_for_count, order_total)`. When sharing metrics, permit exporting only aggregated results meeting an appropriate group threshold:

~~~sql
SELECT
    month,
    region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue
FROM order_analytics_minimized
GROUP BY month, region
HAVING COUNT(DISTINCT customer_id_for_count) >= 20;
~~~

The threshold `20` is only an illustrative value for a risk-reducing control, **not proof that the data is anonymized**. Differencing across multiple reports, overly small groups, or external datasets can still enable inferring an individual. Analysts should receive access to aggregated tables or controlled endpoints rather than intermediate tables containing customer IDs by default.

## 6. Propagating Labels Across Joins, Transforms, Exports, and Copies

When data changes form, labels must follow *data lineage*:

~~~mermaid
flowchart LR
    A["Operational DB<br/>Labeled tables and columns"] --> B["ETL / view creation<br/>Preserve lineage and purpose"]
    B --> C["Field-restricted analytics table"]
    B --> D["API / app<br/>Column and row controls"]
    C --> E["Reports / exports<br/>Output review"]
    A --> F["Backups / test environments<br/>Retention, masking, or synthesis"]
    D --> G["Operational logs<br/>Strip sensitive payloads"]
~~~

| Transformation | How to Evaluate Labels |
|---|---|
| `SELECT` subset of columns | Recompute label for retrieved columns and inference potential from output combination |
| `JOIN` profiles with transactions | May elevate sensitivity by forming behavioral history tied to individuals |
| `GROUP BY` / aggregation | Check group sizes, individual inference risk, and cross-report differencing |
| Hash `email` or convert to UUID | Still linkable or identifiable via lookup tables; usually *pseudonymized* data |
| Tokenize payment details | Tokens still require protection based on usability, reversibility, and token-vault access scope |
| Copy database to staging | Copies carry commensurate protection and retention; prioritize synthetic or mock data |
| Write data into logs, traces, queues | Data does not become "internal" merely by entering operational systems |

For `JSON`/`JSONB` columns, arrays, nested structures, and free-text note strings, classify **both nested field paths** and the enclosing field. For example, `shipping_contact.phone` in a JSON payload is still a phone number; a `debug_context` field may accidentally hold an entire delivery address. If contents cannot be controlled, apply a higher protection label or revise the schema to remove free-text fields.

## 7. Connecting Classification to Lifecycle Data Minimization

Classification must drive a concrete decision at every stage:

| Stage | Classification-Driven Decision | Example |
|---|---|---|
| **Collection** | Request only data needed for current purpose | Do not ask for full birth date when only age-eligibility result is needed |
| **Storage** | Partition data, restrict permissions, encrypt appropriately, and control keys | Separate payment tokens from reporting tables |
| **Processing** | Query only needed fields and rows | API returns order ID + status instead of full customer profile |
| **Sharing** | Limit purpose, scope, duration, recipients, and onward export | Delivery partner receives only necessary shipping details |
| **Logs / monitoring** | Mask or strip sensitive info before writing | Log error code and correlation ID instead of request body with phone numbers |
| **Testing / development** | Use synthetic or mock data; if copies are unavoidable, apply commensurate controls and sanitization | Synthetic customer and address set built per test rules |
| **Retention** | Define start trigger, duration, exceptions, and storage locations | Delete contact attributes when contact purpose ends if no other basis exists |
| **Deletion / end of life** | Delete or break linkability across related systems per policy | Track through caches, search indexes, warehouses, copies, and restore flows |

### Retention and Data Deletion

Rather than setting a single TTL on `customer_profiles`, build a matrix by **data category × purpose × retention obligation**. For instance, data needed to fulfill an order has a different purpose-end point than marketing opt-in data or fraud-detection logs. Rules must state clearly:

- **Trigger event:** order completion, account closure, contract end, valid deletion request.
- **Duration and basis:** per approved policy, accounting for applicable legal/contractual duties; numbers in technical examples do not replace real policy.
- **Locations to process:** primary tables, replicas, caches, search indexes, warehouses, export files, test environments, logs, and backups.
- **Exceptions:** legal holds or disputes must have an owner, rationale, scope, and review point; avoid indefinite retention.
- **Verification:** job-execution evidence, processed record counts, out-of-sync systems, and post-backup-restore behavior checks.

Backups may not support immediate single-record deletion. Policies must specify backup lifecycle windows, restrict improper restores, and re-apply deletion requests when restored data re-enters live environments. Never claim data is "deleted everywhere" if only the primary table was deleted.

## 8. Common Mistakes

| Mistake | Risk | Remedy |
|---|---|---|
| "UUID is anonymous" | UUIDs can link to accounts via other tables | Label as indirect identifier; govern linkage paths |
| "Encrypted, so it can be shared" | Recipients with keys or decryption APIs can still view it | Check purpose and authorization before supplying data |
| "Masking a few characters is completely safe" | Remaining characters, context, and external sources can still identify | Evaluate masked output; limit access and query counts |
| Labeling only at table level | Either over-grants access or blocks legitimate reads | Add column/row labels and task-specific views |
| Classifying only production | Snapshots, logs, staging, test, and exports become leak paths | Inventory and propagate labels across the entire lifecycle |
| Failing to update labels after schema changes | New columns may silently appear in `SELECT *` or pipelines | Inspect schema diffs, data contracts, and deny unapproved fields by default |
| Treating aggregated data as always anonymous | Small groups or differencing queries permit inference | Assess re-identification; restrict filters and query permissions |
| Labeling without enforcing policy | Catalog labels cannot block access | Map labels to DB/API permissions, exports, monitoring, and retention |

## 9. Practice Scenario

A product team wants to export two tables:

~~~
customers(user_id, email, phone, birth_date, district, marketing_opt_in)
orders(order_id, user_id, paid_amount, paid_at, status)
~~~

Operations needs to view the status of **one order**; analytics needs revenue by district and month; a marketing partner may only contact eligible customers under an agreed purpose.

**Practice Tasks:**

1. Propose labels for each column and identify direct/indirect identifiers.
2. Identify the minimum columns each group needs; point out columns to drop or replace at collection time.
3. Propose how to export data for analytics without sending `email`/`phone`, while accounting for small-group risks.
4. State access control, logging, retention, and deletion policies across the three flows.
5. Explain how labels change when joining `customers` with `orders`.

**Answer Hints and Evaluation Criteria:**

- `email` and `phone` are direct identifiers; `user_id` is an indirect identifier; `birth_date` is a personal attribute, while `district` and purchase history can aid re-identification when combined. User-linked transaction fields must be protected commensurately.
- Operations only needs `order_id`, `status`, and masked verification attributes when genuinely required, along with per-order authorization constraints. Analytics needs sufficiently broad month/district dimensions and aggregate metrics, plus small-group controls. Marketing needs eligibility checks on `marketing_opt_in` and contact purpose; partners receive contact info strictly within approved scope.
- If a feature only needs "meets minimum age," consider replacing `birth_date` with `age_eligible`. Never include excess columns in shared datasets merely because they exist in source tables.
- Joining the two tables on `user_id` turns revenue records into an individual's transaction history. Evaluate labels for the **resulting table**, even though the JOIN creates no new identifier columns.
- Solutions meet expectations when specifying **labels, purposes, recipients, enforcement measures, and retention endpoints**; a simple "PII / non-PII" list is insufficient.

## 10. Pre-Production Self-Check

- [ ] Every critical table/dataset has an owner, purpose, and default label.
- [ ] Every sensitive field has a granular label, including fields inside JSON or free-form notes.
- [ ] Join keys, tenant conditions, and inference potential across combined datasets have been checked.
- [ ] APIs, views, jobs, and reports output only fields required for the task.
- [ ] Access roles are tested against both valid cases and must-deny cases.
- [ ] Logs, queues, exports, copies, and test data are governed under commensurate labels.
- [ ] Retention includes trigger rules, durations, exceptions, deletion targets, and execution evidence.
- [ ] Adding columns, changing purposes, or opening sharing targets triggers label re-evaluation.

**Takeaway:** classifying structured data means binding **semantics and policy** to tables, columns, rows, and derived data products. Success is measured by each system collecting, accessing, sharing, and retaining **strictly the needed data for strictly the needed time**, while protecting copies and usage paths outside the primary database.
