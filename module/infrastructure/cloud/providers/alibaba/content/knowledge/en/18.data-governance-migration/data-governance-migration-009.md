# Test Data Management and Sensitive Data Masking on Alibaba Cloud

## 1. Context, Objectives, and Safety Principles

In the **Data Governance and Migration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, systems may run Spring Boot on ECS/ACK, store transactional data in ApsaraDB RDS/PolarDB, documents in OSS, analytics in MaxCompute/Hologres, and sync via DataWorks/DTS. Development, QA, and analytics teams need **realistic data** to catch defects, yet should never receive raw production copies packed with personal, financial, or secret data.

The topic **“Test Data Management and Sensitive Data Masking”** answers three questions:

1. How do we produce **dev/test/staging** datasets that catch real bugs while minimizing exposure risk?
2. When production data characteristics are genuinely required, **where and how do we mask data, and how do we prove masking worked**?
3. On Alibaba Cloud, what distinct roles do **DMS, DataWorks Data Security Guard, and Data Security Center (DSC)** play in the control chain?

**Learning objectives:** After this lesson, learners can:
- Classify data and build a data inventory for test environments.
- Distinguish synthetic data, masked subsets, anonymization, pseudonymization, encryption, redaction, and tokenization.
- Choose **static masking** for publishable test datasets and **dynamic masking** for controlled viewing/query paths.
- Use DMS Test Data Generation properly within supported constraints: single-table-per-task limits, row caps, and approvals.
- Design static masking pipelines with DSC or DataWorks featuring protected processing zones, validation gates, and isolated targets.
- Preserve foreign keys, uniqueness, formats, distributions, `NULL`s, and business invariants after sanitization.
- Prevent staging environments/sandboxes from sending real emails, SMS, notifications, or payment charges.
- Manage secrets, RAM roles, VPC connectivity, OSS bucket policies, retention, auditing, and cleanup.
- Write test assertions validating both data safety and data utility.
- Build an incident runbook when raw PII surfaces in test copies.

**Limitations:** This is technical guidance, not legal certification that a workflow satisfies all laws in Vietnam or other jurisdictions. Lawful basis, cross-border transfers, retention durations, and compliance must be reviewed by legal/security owners under applicable regulations. Table names, accounts, values, and addresses here are **synthetic examples**.

## 2. Why Copying Production Databases Directly to Test Is Dangerous

A raw production copy can contain:
- Full names, emails, phone numbers, shipping addresses, government IDs.
- Payment details, PSP tokens/identifiers, bank accounts, invoices.
- Behavioral, location, order-history, health, or HR records.
- Sessions, API keys, OAuth refresh tokens, OTP/reset tokens, webhook secrets.
- OSS image/document URLs, attachments, and app logs holding sensitive data.
- Multi-tenant customer records and linkable identity graphs.

**The risk isn’t just a tester glimpsing an email column.** Snapshots can:
1. Be downloaded to laptops or uploaded to public OSS buckets.
2. Leak into SQL logs, terminal histories, CI artifacts, Slack, or tickets.
3. Fire outbound to third-party services from staging if webhook/API URLs weren't swapped.
4. Linger indefinitely in backups, snapshots, exports, and temp files.
5. Be **re-identified** by combining age, postal code, delivery date, and purchase history.
6. Embed live production secrets granting access to production systems.

2026 DMS docs likewise flag cloning production as an **unsafe, privacy-risky** test-data method, offering synthetic test-data generation to reduce cloning needs.

### 2.1. Three Gate Questions Before Touching Real Data

- **Which test objective cannot be reproduced with synthetic data?** E.g., exact skew distributions, historical error codes, rare edge cases.
- **Which exact columns and rows are strictly mandatory?** Never extract entire tables for convenience.
- **Once extracted, can you prove every sensitive field was transformed and re-identification risk sits within approved bounds?**

If you cannot answer cleanly, default to **synthetic-only** and construct boundary fixtures under controlled processes.

## 3. Test-Data Management Lifecycle

Test-data management (TDM) is a continuous lifecycle, not a one-click Export button:

~~~mermaid
flowchart TD
    NEED["Test need: use case, SLO, required data"] --> CLASS["Inventory and sensitivity classification"]
    CLASS --> DECIDE{"Is synthetic sufficient?"}
    DECIDE -->|Yes| SYN["Generate fake data, zero production extraction"]
    DECIDE -->|No| APPROVE["Approve purpose, scope, TTL, and owner"]
    APPROVE --> PROTECTED["Extract subset inside protected processing zone"]
    PROTECTED --> MASK["Static mask / tokenize / generalize + drop secrets"]
    SYN --> CHECK["Schema/relationship/privacy/quality gates"]
    MASK --> CHECK
    CHECK --> PASS{"All gates PASS?"}
    PASS -->|No| QUAR["Quarantine and destroy failed build"]
    PASS -->|Yes| PUBLISH["Publish test copy with TTL, least privilege"]
    PUBLISH --> USE["Isolated dev / QA / performance testing"]
    USE --> CLEAN["Expire, revoke access, delete, and audit"]
~~~

Key controls:
- **No shortcuts** shipping production snapshots directly to dev accounts or laptops.
- Masking touches raw data and must run inside a **restricted privileged zone**.
- Never publish datasets before passing both **privacy gates** and **quality gates**.
- Cleanup covers more than dropping test tables: purge **snapshots, OSS exports, logs, caches, and CI artifacts**.
- Every dataset tracks an owner, version, purpose, source, creation time, and expiration.

### 3.1. Environments and Trust Boundaries

| Environment | Suitable Data | Permissions | Constraints |
| --- | --- | --- | --- |
| **Local/dev** | 100% synthetic or proven-safe fixtures | Project-scoped developers | Zero access to raw production |
| **CI/unit tests** | Small deterministic synthetic sets | Automation identities | Zero real outbound connections/notifications |
| **Integration/staging** | Realistic synthetic or approved static-masked subsets | QA/service accounts | Private VPC, TTL, outbound controls |
| **Performance** | Synthetic data matching production cardinality/skew/size | Performance team | Rate limits, isolated from production |
| **Incident investigation** | Minimal data, explicitly approved special access | Controlled on-call | Audited, short TTL, no arbitrary exports |
| **Production** | Live business data for valid purposes | Production service roles | Never used as a sandbox for destructive tests |

Even a well-masked clone carries risk if it reveals sensitive behavioral patterns or linkable IDs; target environments still require strict security.

## 4. Data Classification: Which Fields Need Protection?

You cannot rely solely on column names to mask safely. A **`note`** column may hold typed phone numbers; a JSON payload can mix IDs and secrets. Combine:
- **Metadata/schema scanning:** column names, types, labels.
- **Content inspection/sampling:** detecting email/phone/ID patterns.
- **Business context:** combinations like `order_id`, `merchant_id`, and timestamp enabling identity linkage.
- **Security review:** domain-specific regulated data and external feeds.

### 4.1. Illustrative Classification Matrix

| Logical Tier | Example | Default for Test Environments |
| --- | --- | --- |
| Public | Public product catalog titles | Retain if stripped of internal metadata |
| Internal | SKU IDs, order statuses, non-secret configs | Retain or regenerate per test needs |
| Personal | Full names, emails, phones, addresses | Synthetic or masked/tokenized |
| Highly sensitive | National IDs, financial details, health records | Omit unless essential; prefer synthetic |
| Access secrets | Password hashes, API keys, refresh tokens, OTPs | **Drop or replace with unusable dummy values** |
| Sensitive combinations | Birth date + locality + occupation + order history | Generalize/suppress and review combined risk |
| Unstructured files | ID scans, contracts, support notes | Delete/replace with synthetic; if needed, verify redaction |

These are **lesson-defined logical tiers**, not fixed Alibaba Cloud product labels.

### 4.2. Differences Across Alibaba Cloud Classification Systems

- **DMS:** typically grades sensitive columns **Low, Medium, High**, tied to Query/Export/Change permissions and display policies.
- **DataWorks Data Security Guard:** offers multi-level/category templates customizable to enterprise policies.
- **DSC:** discovers and classifies sensitive data across authorized cloud assets using templates and risk grades.

**Never assume DMS “High” automatically syncs with DataWorks L8/L9.** Using multiple products requires a **central policy catalog**, level mapping table, and clear boundaries for what each tool protects.

### 4.3. Sensitive Data Lives Outside Databases Too

- **OSS:** CSV/XLSX exports, ID scans, invoices, attachments, JSON archives.
- **Log Service (SLS):** request/response headers, trace baggage, debug logs.
- **Message streams:** Kafka/MNS/EventBridge payloads and DLQs.
- **CI/CD artifacts:** dataset dumps, test report screenshots, HAR files.
- **Data warehouses:** MaxCompute/Hologres staging tables and materialized views.
- **Local systems:** notebooks, dev machines, support tickets.

An inventory listing only ApsaraDB RDS while ignoring OSS and logs cannot certify a test dataset safe.

## 5. Masking Concepts to Distinguish

| Technique | Nature | Reversible? | Best For |
| --- | --- | --- | --- |
| **Redaction** | Masks/strips part or all of a value | Not from isolated output; prefix/suffix leaks clues | UI / display |
| **Substitution** | Replaces with dictionary/synthetic values | Only if mapping kept | Test names/addresses |
| **Pseudonymization** | Replaces identifiers with linkable tokens | Yes if mapping/key remains; linkage risk persists | Joins, consistency |
| **Tokenization** | Moves raw ID to protected vault, stores token | Usually via authorized vault | Systems needing consistent mapping |
| **Hashing/HMAC** | Maps to digest (keyed for HMAC) | Uninvertible, yet guessable/brute-forced on low-entropy inputs | Deterministic equality matching |
| **Encryption** | Ciphertext via cryptographic key | Yes, given key | Protected storage/transit requiring decryption |
| **Generalization** | Coarsens precision (e.g., age bands) | Not directly reversible, yet re-identification risk remains | Analytics / distribution tests |
| **Shuffling** | Permutes column values across rows | Preserves distribution yet may leak links | Certain statistical tests |
| **Synthetic generation** | Generates fake values from scratch | Unrelated to real individuals if truly independent | Safest dev/test default |
| **Anonymization** | Strips identifiability under strict evaluation | Cannot claim merely from masking one column | Lower-risk sharing/analytics |

### 5.1. Masking Does Not Automatically Mean Anonymization

A dataset replacing emails with asterisks while retaining postal codes, occupations, birth dates, and rare purchase histories remains re-identifiable. **Pseudonymized data typically still requires personal-data safeguards**, because linkage and contextual re-identification remain possible.

### 5.2. Encryption Does Not Replace Static Masking

If a test clone holds production ciphertext and developers still hold KMS decryption permissions, they can read real customer data. Test environments need **fresh non-identifying values** or an isolated approved token vault—not simply encrypted disks.

### 5.3. Unsalted Hashes or Hashing Predictable Emails

Emails, phone numbers, and IDs belong to guessable domains. Unsalted `SHA-256(email)` is not anonymous: attackers simply hash candidate emails to match digests. Equality checks may use **secret-keyed HMAC** with keys isolated in KMS/vaults, yet deterministic tokens still expose correlations and frequency distributions requiring re-identification review.

### 5.4. UI Masking Is Insufficient for Staging Databases

Dynamic masking in a query UI may show `a***@example` to a developer while the underlying table still stores real emails. If apps or drivers connect directly to the DB bypassing the UI layer, **UI display policies may not apply**.

To create **safe multi-app test databases**, perform **static sanitization into an isolated destination**, then verify no raw sensitive fields remain.

## 6. Static Masking vs. Dynamic Masking on Alibaba Cloud

### 6.1. Technical Comparison

| Criterion | Static Masking | Dynamic Masking |
| --- | --- | --- |
| Timing | Before publishing/copying to target | At query/display/API evaluation time |
| Target data | Values transformed and persisted as new copy | Original source values remain intact |
| Safe if dev connects directly to DB? | Yes, if granted access strictly to masked copy | **Not by default** |
| Best for | Staging/test DBs, sharing subsets | SQLConsole, BI, data previews, API responses |
| Preserving FKs/joins | Requires deterministic algorithms/mapping | Source unchanged so source joins work naturally |
| Rollback | Re-run from protected source/staging | Edit display policy |
| Risks | Missing columns/embedded text; forgetting temp copies | Bypassing endpoints/allowlists/privileges |
| Tools | DSC static tasks, DataWorks Data Integration, custom pipelines | DMS masking, DataWorks query/engine layer, DSC API |

### 6.2. DSC Static Masking

Per **Data Security Center (DSC) docs updated 2026-06-20**:
- Supports sources including RDS, PolarDB/PolarDB-X, OceanBase, MaxCompute, AnalyticDB MySQL, self-managed DBs on ECS, and structured CSV/TXT/XLS/XLSX files in OSS/local storage subject to limits.
- Configures **data sources, masking rules, destinations, and schedules**.
- Masked outputs write to target tables/files; **the source stays unmodified** per product FAQ.
- DSC dynamic masking differs: the **`ExecDatamask` API** accepts JSON payloads and `ruleList`—do not mistake it for blocking arbitrary RDS JDBC queries.

**Note:** supported source types, OSS output formats, and regions carry distinct limits in 2026 docs. Never extrapolate an RDS example as proof that MongoDB, Redis, Hologres, or OceanBase Marketplace instances all share identical static masking support.

### 6.3. DataWorks Data Security Guard

Per 2026 docs, DataWorks offers:
- Sensitive field discovery and classification.
- **Dynamic masking** in Data Studio/Data Map, Data Analysis, and MaxCompute/Hologres engine layers per scenario.
- **Static masking** inside **Data Integration**, writing masked outputs to destinations.
- Allowlists granting authorized plaintext access where justified.
- Risk detection, auditing, and data watermarking/tracing.

For **DataWorks Data Security Guard masking management**, 2026-06-23 docs require **Professional Edition or higher** for documented features and enabling workspace-level query-result masking for display scenarios; MaxCompute engine-layer masking has separate rules. October 2026 security updates also note edition/region variations. **Verify exact feature versions, editions, regions, and compute engines—never assume universal masking across all DataWorks workspaces.**

### 6.4. DMS Field Sensitivity and Masking

**Data Management (DMS)**:
- Manages Low/Medium/High field sensitivity levels.
- Separates **Query, Export, and Change** permissions.
- Displays masked or ciphertext values in DMS SQLConsole when plaintext rights are withheld.
- Enforces approvals, owners, expirations, and revocations for sensitive grants.

**Limitation:** Per DMS docs (2026-03-28), field sensitivity controls apply to DBs accessed **via DMS or the DMS proxy**, never automatically protecting third-party apps connecting straight to the DB. Therefore **DMS masking alone cannot turn a production clone into a safe test dataset**.

## 7. DMS Test Data Generation: Controlled Synthetic Data Creation

DMS docs (**2026-06-20**) explain:
- Uses **Database Development → Environment Construction → Test Data Generation** in DMS 5.0.
- Select database/table, column generation algorithms, row counts, and conflict handling.
- Generates a ticket requiring approval before populating the target database.
- Algorithm groups: **random, custom, enumeration**.
- Generates **one table per task**.
- Capped at **1 million rows per task** with DMS throttling to avoid overloading DBs.
- Supports a defined list of DB engines (MySQL, SQL Server, PostgreSQL, MariaDB, and certain compatible services/editions); **never assume MongoDB or arbitrary NoSQL engines are supported**.

### 7.1. Three Algorithm Categories

| DMS Algorithm | Example | When to Use |
| --- | --- | --- |
| **Random** | Numbers in range, fixed-length strings, random timestamps | Broad value diversity |
| **Custom** | Fake names, regions, domain-shaped attributes | Format and semantic fixtures |
| **Enumeration** | `CREATED`/`PAID`/`SHIPPED`/`CANCELED` | Valid domain status lists |

**Note:** “Random” often produces uniform distributions hiding skew; load tests need intentional skew rather than generating 1 million uniform rows and treating them as production-like.

### 7.2. Workflow for Synthetic Generation in DMS

1. Provision a dedicated **sandbox database** and target tables—never select production.
2. Grant DMS least-privilege access and verify the approval workflow.
3. Open **Database Development → Environment Construction → Test Data Generation**.
4. Configure tables, columns, and algorithms matching test requirements.
5. Keep row counts inside task limits and review conflict handling.
6. Choose appropriate unique/sequential generators for PKs.
7. Use enumerations for domain-constrained statuses.
8. Submit the ticket for DBA/approver sign-off.
9. Post-run, validate constraints, distributions, and query plans.
10. Record dataset ID/version and TTL; clean up staging once finished.

### 7.3. One Table at a Time: Orchestrate Relationships Yourself

DMS generates `customers`, `orders`, and `order_items` in **separate tasks**, which will not automatically maintain foreign keys, state transitions, or order totals. Orchestrate cleanly:
- Generate `customers` first.
- Generate `orders` referencing real sandbox `customer_id`s.
- Generate `order_items` tied to `orders`.
- Generate payments/mock transitions.
- Run FK and business invariant validations before publishing.

### 7.4. Conflict Handling Can Destroy Existing Data

DMS offers **Skip** or **Replace** on PK/unique collisions. Choosing Replace on anything other than an isolated sandbox overwrites existing records. **Execute solely against disposable, approved sandbox targets**, never pointing test-data tickets at production.

## 8. Choosing a Data Strategy

### 8.1. Decision Flow

~~~mermaid
flowchart TD
    A["Need data for testing"] --> B{"Only need logic/schema/edge cases?"}
    B -->|Yes| C["Synthetic fixtures / DMS generation"]
    B -->|No| D{"Need production-like distributions/correlations?"}
    D -->|Yes| E["Statistical synthetic model first"]
    D -->|No| C
    E --> F{"Synthetic catches target bugs?"}
    F -->|Yes| C
    F -->|No| G["Approve controlled masked subset"]
    G --> H["DSC/DataWorks static mask in trusted zone"]
    H --> I["Privacy + quality validation"]
    I --> J{"Pass?"}
    J -->|Yes| K["Publish non-prod dataset with TTL"]
    J -->|No| L["Quarantine/reject; do not publish"]
    C --> K
~~~

### 8.2. Selection Matrix

| Purpose | Try First | When to Escalate |
| --- | --- | --- |
| Unit tests, CI | Small deterministic synthetic sets | Add edge-case fixtures |
| API contract / integration | FK-linked synthetic payloads | Masked subset if subtle real-data bugs resist reproduction |
| UX demos | Clearly fake names/emails/addresses | Never display real customer identities |
| Performance throughput | Synthetic matching real skew, size, and indexes | Approved masked subset if distributions prove hard to model |
| Security/privacy regression | Fixtures using **fake** sensitive-format patterns | Run DLP scans pre-publish |
| Data science accuracy | Disclosure-risk-assessed synthetic/generative models | Approved, reviewed aggregate/de-identified datasets |
| Reproducing a prod bug | Minimal **synthetic records** matching the bug description | Time-bound masked subset with owner if unavoidable |

A “synthetic model” trained on real records can **memorize and regurgitate real sensitive rows**; evaluate membership/privacy leakage rather than trusting generative output blindly.

## 9. Dataset Contract: Which Invariants Must Survive?

Before masking or generating data, write a **dataset contract**:

| Attribute | Example Test Requirement |
| --- | --- |
| Schema | Preserve table names, types, nullability, indexes/FKs |
| Cardinality | 20,000 customers, 150,000 orders, 300,000 order_items |
| Uniqueness | Unique `customer_id`, zero duplicate `external_order_id` |
| Relationships | Valid `orders.customer_id` FKs and `order_items.order_id` FKs |
| Business invariants | `sum(line_amount) = order_amount` per defined rules |
| Status transitions | `CREATED → PAID → SHIPPED`; `CANCELED` never becomes `SHIPPED` |
| Time distribution | 12–14h peak, late events, simulated holidays |
| Skew | 5% of customers place 50% of orders; hot VIP merchants |
| `NULL` distribution | 8% null `shipping_note`, 12% null optional `phone` |
| Locales | UTF-8, Vietnamese Unicode, ICT and UTC timezones |
| Sensitive data | Zero raw emails, phones, IDs, or secrets |
| Privacy risk | Suppress singletons/rare combos and PII in free text |
| Retention | 7 days post-test or per approved policy |
| Approval | Dataset owner, security approver, audit reference |

**Examples are design targets**, not Alibaba Cloud defaults or statutory mandates. Verify contracts via executable queries and tests instead of assuming “masked means safe.”

## 10. Preserving Referential Integrity Across Multiple Tables

A customer identifier appears across:
- `customers.id` / `email`
- `orders.customer_id`
- `shipping_addresses.customer_id`
- `customer_support.customer_id`
- `analytics.customer_id`

Replacing IDs independently at random per table breaks all `JOIN`s and FKs.

### 10.1. Deterministic Mapping Principles

A keyed transform might compute:

\[
Token = \operatorname{HMAC}_{K}(namespace\mathbin{\|}value)
\]

Given the same key `K`, namespace, and normalized value, the token is deterministic; however, **keep `K` strictly separate from the published dataset**. Remember HMAC does not automatically anonymize data if linkability or token-vault leaks exist.

### 10.2. Never Replace Numeric PKs Directly with String Hashes

If the schema mandates `customer_id BIGINT`:
- Hex HMAC digests do not fit `BIGINT`.
- Truncating digests to a few digits risks collisions.
- Format-preserving encryption (FPE) on numbers carries bounds and does not inherently guarantee uniqueness across domains.
- If IDs carry embedded business semantics, naive transforms break logic.

A cleaner approach is a **temporary mapping table inside the protected zone**:

| Source `customer_id` (trusted zone only) | Synthetic `customer_id` |
| --- | --- |
| 101 | 900001 |
| 102 | 900002 |
| 103 | 900003 |

Illustrative synthetic numbers. Assign unique surrogate IDs once, apply that identical map across **all child tables**, publish only `synthetic_customer_id`, and **never publish the source mapping**. Enforce a TTL, access audits, and verifiable destruction of the map post-run.

### 10.3. Relationship-Preserving Pipeline

~~~mermaid
flowchart LR
    SRC["Protected source customer/order/items"] --> MAP["Trusted mapping workspace"]
    MAP --> C["Masked customer with synthetic customer_id"]
    MAP --> O["Masked order with synthetic customer_id"]
    MAP --> I["Masked item with synthetic order_id"]
    C --> FK["FK & uniqueness validation"]
    O --> FK
    I --> FK
    FK --> Q{"Privacy + referential PASS?"}
    Q -->|Yes| DST["Publish staging database"]
    Q -->|No| HOLD["Quarantine and fix transformation"]
~~~

### 10.4. Deterministic Masking Leaks Statistical Signals

If the same email always maps to one token, analysts can still observe that one individual placed 50,000 orders and link that pattern against external info. Balance utility and privacy:
- Restrict linkability strictly to **the scope required for testing**, never across unrelated datasets.
- Use distinct keys/namespaces per project when cross-project joins aren't needed.
- Generalize or suppress unusually identifiable outliers.
- Isolate mapping vaults with tight access, rotation, and retention controls.
- Evaluate re-identification across **joined tables**, not isolated columns.

## 11. Choosing Algorithms by Data Type

| Field | What to Preserve | Illustrative Technique | Avoid |
| --- | --- | --- | --- |
| `customer_id` (PK/FK) | Uniqueness + relationships | Surrogate mapping in trusted zone | Per-table random replacement |
| `name` | Unicode, length, `NULL`s | Synthetic names from fake lists | Retaining real names |
| `email` | Uniqueness, format, safe non-delivery | **`user0001@example.invalid`** | Real emails or deliverable domains |
| `phone` | Nullability, test-shaped format | Uncallable tokens or environment-issued test numbers | Real numbers or randomly dialable numbers |
| `national_id` | Length/checksum rules | Synthetic pattern-valid IDs belonging to no real person | Copying real IDs with 1 digit hidden |
| `address` | Region/country/timezone if needed | Synthetic/generalized addresses | Real street numbers or exact coordinates |
| `birthday` | Age distribution | Age bands or per-person date shifting | Exact birthdates paired with postal codes |
| `order_amount` | Sums/percentiles | Sampled distribution keeping arithmetic invariants | Independent random line amounts breaking totals |
| `payment_token` | Unusable in production | Replace with PSP sandbox tokens | Live production PSP tokens |
| `password_hash` | Login flow testing | Reset all to fixed test-user credential hashes | Copying production password hashes |
| `API key`/`OTP`/refresh token | Cannot call production | `NULL`/placeholder/revoked dummy tokens | Even encrypted real secrets |
| `free_text` | UI/search testing without PII | Synthetic text + post-transform DLP scan | Email-only regexes missing embedded IDs |
| OSS invoice/image | File type/size if tested | Synthetic documents/objects | Live OSS URLs or real scanned IDs |
| Event metadata | Order, status, timestamp | Preserve statistical patterns cleanly | Exposing real user agents/IPs/locations |

### 11.1. Format-Preserving Transforms Can Remain Sensitive

Retaining the last 4 card digits or first 3 phone digits can enable linkage. **FPE/format-preserving transforms** keep syntax intact without guaranteeing anonymity; evaluate domain entropy, key vaults, lookup patterns, and access controls.

### 11.2. Automated Notifications Are an Operational Hazard

Even with fake emails, staging can still invoke live SES/DirectMail, SMS, push notifications, webhooks, or payment gateways. Always:
- **Disable outbound egress** or route notifications to a mail sink / mock server.
- Swap SMTP/SMS/PSP credentials to sandbox credentials.
- Disable automated schedulers/workers unless explicitly needed.
- Block non-allowlisted domains/phone numbers.
- Audit **dead-letter replays**, retries, and webhook URLs too.

Masking data **never replaces isolating outbound side effects**.

## 12. Preserving Statistical Fidelity for Performance Testing

Overly simplistic synthetic data yields falsely optimistic benchmarks:
- Zero hot merchants.
- Every order has exactly one line item.
- Zero `NULL`s, Unicode edge cases, or long strings.
- Zero historical bloat or partition skew.
- Every index fits comfortably inside RAM cache.
- Zero lock contention, deadlocks, or late-arriving messages.

### 12.1. Properties to Model

- **Distributions:** orders per customer, amounts, timestamps, statuses.
- **Correlations:** VIP buyers order more frequently; multi-item orders carry larger totals.
- **Skew:** 1–10% of keys drive most reads/writes, matching production.
- **Cardinality:** distinct user/product/merchant counts.
- **Temporal shape:** flash-sale spikes, month-end batches, late events.
- **Payload shape:** JSON nesting, string lengths, line-item counts.
- **Index/cache behavior:** hot vs. cold ratios, fragmentation, bloat.
- **Error modes:** constraint violations, optimistic-lock conflicts, duplicate events.

### 12.2. Never Equate 1M Synthetic Rows with 1M Production Rows

Row widths, index sizes, key skew, and access patterns differ. Every valid benchmark must record:
- Row counts and byte sizes.
- Unique key cardinalities.
- FK fan-out distributions.
- Query mix and read/write ratio.
- Instance specs, region, and network topology.
- p50/p95/p99 latencies and error rates.
- Storage and index footprint.
- Concurrency and measurement window.

### 12.3. Sample Skew Scenario

Suppose 100,000 real orders follow:
- 5% of customers place 45% of orders.
- 2% of orders hold >10 line items.
- 8% of notes are `NULL`.

A generator giving every customer one order and every order two items **fails to reproduce** hotspots and join fan-out. Add VIP cohorts, long-tail distributions, and oversized-order fixtures.

## 13. Alibaba Cloud Architecture for Safe Test Environments

~~~mermaid
flowchart TD
    subgraph PROD["Production account/VPC - restricted"]
      DB["RDS / PolarDB / OceanBase"]
      OBJ["OSS raw invoices/exports"]
    end
    DB --> AUTH["Approved secure extraction"]
    OBJ --> AUTH
    AUTH --> MASK["DSC/DataWorks static masking inside trusted processing zone"]
    MASK --> GATE["Privacy + integrity + side-effect gates"]
    GATE -->|PASS| DST["Non-prod account/VPC: test RDS/OSS"]
    GATE -->|FAIL| QUAR["Quarantine and delete draft"]
    SYN["DMS synthetic data generation"] --> DST
    DST --> APP["ACK/ECS staging apps"]
    APP --> MOCK["Mock payment/email/SMS destinations"]
    AUDIT["RAM/KMS/Cloud Config/SLS audit"] -.-> AUTH
    AUDIT -.-> MASK
    AUDIT -.-> DST
~~~

**This is a reference architecture**, not an out-of-the-box workflow unlocked merely by enabling Data Security Center.

### 13.1. Trusted Processing Zone

The trusted processing zone must:
- Use least-privilege RAM roles/service principals separating source reads from target writes.
- Run over private VPC networks with encryption in transit.
- Block broad public Internet egress.
- Execute transformations on controlled compute/pipelines.
- Prohibit debug logs from printing raw values.
- Enforce encryption at rest with scoped KMS access.
- Purge intermediate temp files/staging copies post-validation.
- Record job audit metadata without plaintext PII.

### 13.2. Destination Must Never Be the Production Table

Static masking tasks must write to an **isolated destination database/table/bucket**, never overwriting the source. DSC docs confirm **the source remains untouched** while outputs write to your specified target; grant the target connection write privileges only where needed.

Account/VPC isolation, least privilege, and explicit environment tagging prevent operators from mistakenly selecting production in generation/masking tasks.

### 13.3. Namespace and Tenant Isolation

In multi-merchant SaaS apps:
- Test datasets must preserve merchant-scoped access boundaries.
- Never allow Tenant A queries to read Tenant B merely because IDs were pseudonymized.
- Write negative cross-tenant tests.
- Ensure dataset owners/approvers know which tenants are represented.
- Check privacy across object metadata, search indexes, and caches—not just SQL tables.

## 14. Re-Identification Risk and Combined Quasi-Identifiers

**Re-identification** identifies individuals despite swapping direct names/emails, using “quasi-identifiers”:
- Birth year or narrow age bands.
- Small towns or sparse localities.
- Exact order dates or unusual delivery spots.
- Distinct occupations or medical attributes.
- Detailed purchase histories and event timestamps.

### 14.1. Record-Linkage Example

A test table shows:

| Anonymous Customer | Age | District | Purchase Date | Product |
| --- | --- | --- | --- | --- |
| T-001 | 46 | Mock District A | 2026-10-11 | Common Item |
| T-002 | 97 | Mock Commune B | 2026-10-12 | Extremely Rare Item |

Despite dropping names, the second row becomes trivially linkable against external context. Values and place names here are **synthetic**. Never assume “stripping email makes records anonymous.”

### 14.2. K-Anonymity Is an Assessment Aid, Not Legal Certification

**k-anonymity** requires every equivalence class sharing identical quasi-identifiers to contain at least `k` records. However, k-anonymity does not defeat attribute disclosure, linking, differencing, or auxiliary-knowledge attacks.

Model check:

\[
k_{\min}=\min_{g\in Groups}\operatorname{count}(g)
\]

If grouping by `(age_band, region)` leaves a bucket of size 1, generalize or suppress before sharing. **Never treat k=5 or 10 as a universal “legal safe harbor”**; risk depends on context, purpose, and audience exposure.

### 14.3. Differential Privacy Is Not “Just Adding a Hash”

For aggregate statistical releases, **differential privacy** bounds individual contribution using calibrated noise and privacy budgets. However:
- You cannot pick arbitrary epsilon values blindly for all queries.
- Repeated releases exhaust privacy budgets.
- Adding noise to one column never makes an individual-level dataset safe.
- Designing and proving DP requires specialist expertise.

For standard dev/test, **synthetic fixtures + static masking + tight access controls + timely deletion** are far more practical to operate securely.

## 15. Test-Data Sharing Pipeline: Step-by-Step Governance

### 15.1. Request Proposal Contents

Every test-data request should specify:
- Owner, project, environment, ticket/change ID.
- Purpose: integration, performance, or incident reproduction.
- Scope: tables, columns, partitions, date range, row count.
- Source: RDS/OSS/MaxCompute and region.
- Sensitive field tags.
- Masking algorithm/version and key policy.
- Destination VPC/account/bucket/database.
- Authorized roles, expiration TTL, cleanup/logging plan.
- Mandatory test gates before QA handoff.

### 15.2. Control Chain

1. **Classify** data and justify extracting from production.
2. **Minimize**: select minimal columns/rows right at the source.
3. **Trusted zone**: extract/transform inside a locked-down environment.
4. **Static mask** all PII, secrets, semi-structured/free-text, and attachments per rules.
5. **Preserve integrity**: PKs/FKs/uniqueness, domain constraints, business totals.
6. **Re-scan** with DLP rules and custom privacy assertions.
7. **Review re-identification risk**, especially rare outliers.
8. **Block side effects**: verify non-prod cannot trigger real emails/tokens/payments.
9. **Publish** only after all gates PASS, logging sanitized dataset version/hash.
10. **Enforce lease TTL and cleanup** via scheduled jobs, revoking grants and auditing.
11. **Update schemas/rules** whenever the source adds new columns.
12. **Maintain incident response** if unmasked data is ever spotted.

### 15.3. Never Put PII in Audit Manifests

A manifest safely records:
- Dataset ID, source table IDs, masking rule IDs, row counts.
- Approval/ticket number, runtime, output location, schema fingerprint.
- Privacy scan, FK check, and quality gate outcomes.
- Expiry date, cleanup status, and responsible team.

**Never store real emails/phones, source↔target ID maps, or HMAC secrets inside manifests.** Scrub PII from query parameters and failed-row error logs too.

## 16. Synthetic Data Lab: Schemas, Foreign Keys, and Invariants

This example uses an **RDS MySQL 8 sandbox**. It **extracts zero production rows**, uses non-routable synthetic contacts, and needs zero personal data.

### 16.1. Create Schema in Sandbox Database

~~~sql
-- Run ONLY in an isolated testlab database.
-- NEVER run CREATE/DROP/DELETE in production.
CREATE TABLE qa_customers (
    customer_id BIGINT NOT NULL PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(40),
    region_code VARCHAR(20) NOT NULL,
    created_at DATETIME NOT NULL
);

CREATE TABLE qa_orders (
    order_id BIGINT NOT NULL PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    amount_minor BIGINT NOT NULL,
    created_at DATETIME NOT NULL,
    CONSTRAINT fk_qa_orders_customer
        FOREIGN KEY (customer_id) REFERENCES qa_customers(customer_id)
);

CREATE TABLE qa_order_items (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INT NOT NULL,
    unit_price_minor BIGINT NOT NULL,
    PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_qa_item_order
        FOREIGN KEY (order_id) REFERENCES qa_orders(order_id)
);
~~~

This schema illustrates **referential relationships**. Production designs add status checks, `CHECK` constraints, payments, multi-currency, and taxes. Use `BIGINT` minor currency units rather than `FLOAT` to validate exact arithmetic invariants.

### 16.2. Seed Strictly Synthetic Rows

~~~sql
INSERT INTO qa_customers
    (customer_id, display_name, email, phone, region_code, created_at)
VALUES
    (900001, 'Test Customer A',
     'test0001@example.invalid', 'TEST-PHONE-0001', 'TEST-REGION-A',
     '2026-11-01 08:00:00'),
    (900002, 'Test Customer B',
     'test0002@example.invalid', NULL, 'TEST-REGION-B',
     '2026-11-01 09:00:00');

INSERT INTO qa_orders
    (order_id, customer_id, status, amount_minor, created_at)
VALUES
    (700001, 900001, 'PAID', 250000, '2026-11-02 10:00:00'),
    (700002, 900002, 'CREATED', 120000, '2026-11-02 11:00:00');

INSERT INTO qa_order_items
    (order_id, line_no, sku, quantity, unit_price_minor)
VALUES
    (700001, 1, 'TEST-SKU-A', 2, 100000),
    (700001, 2, 'TEST-SKU-B', 1,  50000),
    (700002, 1, 'TEST-SKU-C', 1, 120000);
~~~

**`example.invalid`** is a reserved non-deliverable domain. **`TEST-PHONE-`** strings cannot dial real phones. When tests require **specific phone-format validation**, use officially reserved test-number ranges or validation mocks—never generate numbers that might belong to real people.

### 16.3. Verify Referential Integrity

~~~sql
-- Orphan orders: expected 0.
SELECT COUNT(*) AS orphan_orders
FROM qa_orders o
LEFT JOIN qa_customers c ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;

-- Orphan order items: expected 0.
SELECT COUNT(*) AS orphan_items
FROM qa_order_items i
LEFT JOIN qa_orders o ON o.order_id = i.order_id
WHERE o.order_id IS NULL;

-- Order amount must equal sum of line items.
SELECT o.order_id, o.amount_minor,
       SUM(i.quantity * i.unit_price_minor) AS calculated_minor
FROM qa_orders o
JOIN qa_order_items i ON i.order_id = o.order_id
GROUP BY o.order_id, o.amount_minor
HAVING o.amount_minor <> SUM(i.quantity * i.unit_price_minor);
~~~

The final query should return zero rows. With multi-currency, discounts, or refunds, adapt invariants accordingly rather than copying blindly.

### 16.4. Verify Synthetic Domains and `NULL`s

~~~sql
-- Simple fixture sanity check, NOT a general PII scanner.
SELECT COUNT(*) AS unexpected_email_domain
FROM qa_customers
WHERE email NOT LIKE '%@example.invalid';

SELECT COUNT(*) AS unexpected_phone
FROM qa_customers
WHERE phone IS NOT NULL AND phone NOT LIKE 'TEST-PHONE-%';

SELECT status, COUNT(*) AS order_count
FROM qa_orders
GROUP BY status;
~~~

Regex/domain checks validate only **fixture conventions**—they do not detect PII hidden in names, notes, JSON, or attachments. Run dedicated classifiers and privacy scanners on production-derived datasets.

## 17. Consistent Pseudonymization and Key Secrecy

Sometimes entity IDs must map consistently across tables to preserve `JOIN`s. Two approaches:

1. **Surrogate mapping table**: assign unique fake IDs per source ID inside the protected zone and substitute identically across child tables.
2. **Deterministic keyed tokens**: e.g., HMAC-SHA256 with namespace and secret key where string outputs fit column types/lengths.

### 17.1. Illustrative Python Algorithm Explanation

~~~python
# ILLUSTRATIVE PSEUDOCODE ONLY; DO NOT EXECUTE IN THIS LESSON.
# Never log inputs, output mappings, or live secrets.
import hmac
import hashlib
import os

def pseudonymize(source_id: str, namespace: str) -> str:
    key = os.environ["MASKING_HMAC_SECRET"].encode("utf-8")
    normalized = source_id.strip()
    payload = (namespace + ":" + normalized).encode("utf-8")
    digest = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return "p_" + digest  # HMAC is NOT anonymization.

# Example invocation on synthetic input:
# pseudonymize("test-customer-1", "customer")
~~~

**Implementation warning:** reading from `os.environ` keeps the snippet readable, yet production must fetch keys via **KMS/Secrets Manager with temporary STS roles**—never leak keys into test datasets or logs. HMAC cannot be inverted mathematically, yet anyone holding the key and a guessable domain can recompute tokens, and deterministic tokens preserve linkability. Specify exact canonicalization (Unicode, casing, whitespace), namespace isolation, rotation, and retention rules.

### 17.2. When Not to Use Direct HMAC Tokens?

- Source PK is `BIGINT` while tokens are strings.
- Domain rules require valid email/phone/ID shapes.
- Short key spaces where truncating digests risks collisions.
- Order/range sorting must remain intact (HMAC scrambles order).
- Date-shifting must preserve intervals and business periods.
- Multi-table uniqueness applies across columns with differing schemas.

In those cases, use an **access-restricted mapping vault** or constrained synthetic generators with collision checking.

### 17.3. Propagate Identical Maps to Child Tables

If `customers.id` 101 → 900001:
- `orders.customer_id = 101` → 900001.
- `addresses.customer_id = 101` → 900001.
- `support_tickets.customer_id = 101` → 900001.

Never publish the source↔target map. Once all target tables pass FK and uniqueness validation, destroy the temporary map per policy, keeping **only validation summary evidence**.

### 17.4. Format-Preserving Encryption vs. Irreversibility

FPE and token vaults preserve syntax or enable authorized reversal. If QA merely tests CSV imports or regexes, **independent synthetic values** are far safer than reversible transforms. Use reversible tokenization only with a clear business requirement and strict separation of unmask privileges.

## 18. DSC Static Masking Practice: Producing Sanitized Copies

DSC suits **static masking** pipelines when source, target, region, and formats are supported.

### 18.1. Prerequisites

- Authorized DSC access/consent to scan and read the approved source.
- Supported source RDS or sandbox structured file.
- **Separate** target table/bucket with write grants scoped to the DSC service connection.
- Defined sensitive fields and masking algorithms.
- Assigned owner, approver, and audit record.
- Verified DSC feature, region, SKU, and billing before provisioning.

Per **DSC docs (2026-06-20)**, static masking tasks specify inputs, masking rules, outputs, and execution triggers. OSS file support differs between source and destination roles—check live compatibility matrices before task setup.

### 18.2. Documented Configuration Steps

1. Open the DSC Console and select the exact region and data asset.
2. Authorize the source database or OSS bucket to protect.
3. Create a **static masking task**.
4. Select approved source scope (tables, partitions, or files).
5. Choose columns, detection rules, and masking algorithms.
6. For `customer_id`/`order_id`, use transforms **preserving linkability per contract**—never random per table.
7. Pick a **destination distinct from the source** inside staging/test.
8. Grant minimal destination write rights—never account-wide DDL/DROP.
9. Test on synthetic data first, checking previews without logging plaintext.
10. Choose manual or scheduled execution with owner and expiry metadata.
11. After PASS, run **independent privacy scans and FK/business validations**.
12. Publish the vetted dataset and purge temporary/intermediate outputs.

### 18.3. Ensuring the Source Stays Untouched

Per the 09/2026 DSC FAQ, static masking **reads the source and writes masked rows to the destination** without mutating the source. Still, operator error choosing the wrong target can cause damage. Double-check target name, account, schema, and environment **before running**—never trust the “static” label blindly.

### 18.4. Negative Tests Before Sharing

- Any original synthetic source email appears at target? → **FAIL**.
- Any target email lacks the designated test domain? → FAIL per contract.
- Any `orders` row lacks a parent `customers` FK? → FAIL.
- Source→target mapping leaked into public OSS or logs? → FAIL.
- Tester credentials can connect to the source VPC/DB? → FAIL.
- Live payment tokens/credentials remain at target? → FAIL.
- Temporary export files survived post-publish? → FAIL.

Pass only when both **privacy** and **functional correctness** gates succeed.

## 19. DataWorks Data Security Guard Practice

In DataWorks, masking depends on explicit **scenarios and rules**, not one global toggle.

### 19.1. Steps from 2026 Docs

1. Open **DataWorks → Data Governance → Security Center** in the proper region.
2. Open **Data Security → Sensitive Data Management / Data Security Guard** per tenant UI.
3. Under **Rule Setting → Data classification grading**, define categories/levels.
4. Configure **Sensitive Data Detection rules**, run discovery, and tune false positives/negatives.
5. Open **Rule Setting → Data Masking Management**.
6. Create a **masking scenario**, choosing dynamic or Data Integration static as needed.
7. Define masking rules mapped to field types/classifications.
8. Configure **allowlists/exemptions** strictly—never grant broad plaintext exemptions.
9. Flip the rule state to **Active** (docs note new rules default to inactive).
10. Test non-privileged users, allowlisted users, and apps bypassing DataWorks.
11. Inspect audit/risk monitoring logs and record rule version/owner.
12. For **static Data Integration**: verify the materialized target dataset, not just UI previews.

### 19.2. Engine and Edition Constraints

06/2026 masking rule docs specify DataWorks Data Security Guard masking applies to **EMR, MaxCompute, and Hologres** compute engines per scenario, and several features require **DataWorks Professional Edition or higher**. Newer October 2026 security features carry separate edition and region gates. Therefore:
- Never assume DataWorks rules mask direct Spring Boot JDBC `SELECT`s against RDS.
- Never assume engine-layer rules behave identically to UI display rules.
- Verify edition, region, workspace, scenario, and engine before deploying.
- For RDS/OSS test data, use **DSC static masking** or authorized sanitization pipelines.

### 19.3. Why Keep Allowlists Strictly Bounded?

Allowlists bypass masking for listed principals. Adding an entire engineering org renders masking pointless for test isolation. Require:
- Named approver.
- Short expiration window.
- Ticket justification.
- Per-user, per-asset auditing.
- Automatic or verified revocation once finished.

## 20. DMS Sensitive Field Management Practice

DMS performs two distinct jobs:
- **Test Data Generation** seeds fake rows into sandbox databases.
- **Sensitive field management** enforces query/export/change permissions and masking on DMS-managed connections.

### 20.1. Permission Management Flow

1. Log into DMS 5.0 as DBA/admin/security admin.
2. Enable sensitive data protection on the eligible instance.
3. Open **Sensitive Data Assets / Sensitive Data List / Field Control** per UI version.
4. Classify fields (`Low`/`Medium`/`High`).
5. Bind masking policies to field groups.
6. Grant **`Query`, `Export`, or `Change`** strictly as needed.
7. Specify whether the user receives **masked** or **plaintext** output.
8. Set tight expiration TTLs and log ticket/approver IDs.
9. Test querying via DMS SQLConsole under a regular user account to confirm masking.
10. Restrict privileged plaintext troubleshooting strictly within approved workflows—never export raw data to non-prod.
11. Revoke access and inspect export audits upon completion.

### 20.2. DMS Does Not Guard Bypass Connections

Per DMS docs (**2026-03-28**), field sensitivity and masking cover connections **routed through DMS or the DMS proxy**. Any direct JDBC account holding `SELECT` on RDS reads raw cleartext values bypassing UI/proxy rules. Enforce DB least privilege, private networking, static masking on non-prod datasets, and never give production credentials to developers.

### 20.3. Controlling Extended Incident Access

When granting sensitive-field query rights for incident triage:
- Scope strictly to exact tables/columns.
- Limit duration to hours/days per ticket and UI capabilities.
- Never grant `Export` when `Query` suffices.
- Avoid granting to wildcard roles.
- Require independent peer approval.
- Audit ActionTrail/SLS/DMS logs post-session.

## 21. OSS, Unstructured Files, and Data in Logs

Even a masked database still leaks via:
- **Invoice PDFs** attached to orders.
- **ID card scans** stored in OSS.
- **Support chat transcripts** containing addresses and account numbers.
- **CSV exports** resting in pipeline buckets.
- **Application logs** printing request/response JSON.
- **Search indexes** caching customer profiles.
- **Dead-letter queues** holding live event payloads.

### 21.1. Structured OSS Exports

DSC static masking supports structured formats like TXT/CSV/XLSX/XLS on input; check exact output formats and targets in your version’s matrix. Sound pipeline:
1. Inventory buckets/prefixes and data classifications.
2. Scan sensitive columns including headers/schemas.
3. Mask files inside the trusted zone.
4. Write outputs to a separate **`test-sanitized`** bucket/prefix.
5. Enable **Block Public Access** (or equivalent controls) with least-privilege RAM policies.
6. Enforce encryption at rest, TLS, and lifecycle TTLs.
7. Re-scan outputs and check file counts, row counts, and schemas.
8. Delete temporary/raw exports from test areas, keeping only approved outputs.

### 21.2. PDFs, Images, and Free Text

Document scans never become safe merely by masking a filename column. When file fixtures are required:
- Prefer generating **synthetic PDFs/images** with fake contents.
- When redacting real samples, use **permanent redaction** tools—never draw removable overlay rectangles.
- In PDFs, scrub **embedded text, metadata, thumbnails, form fields, and layers**.
- In images, check OCR-readable text and EXIF GPS metadata.
- Re-render/re-scan post-transform and manually inspect approved samples.
- Never store raw originals in CI artifacts or temporary public URLs.

DSC offers **image desensitization** per asset/region, yet **never confuse it** with structured CSV static masking or assume every PDF/image format works inside the same task.

### 21.3. Logs and Observability

- Never log raw request bodies of PII-bearing endpoints.
- Mask fields prior to shipping to SLS/log sinks when logging is mandatory.
- Never log HMAC keys or mapping vaults in SQL logs.
- Never save HAR files or stack traces containing `Authorization` headers, cookies, or OTPs.
- Govern log retention and download privileges.
- Always run test suites on synthetic payloads; log masking is never the sole safety net.

## 22. RAM, KMS, VPC, and Storage-Layer Security

### 22.1. Role-Separated Principals

| Principal | Least-Privilege Scope | Should Not Have by Default |
| --- | --- | --- |
| Data owner | Approves source, dataset tier, purpose | Admin across all cloud services |
| Masking service role | Reads scoped source subset; writes sanitized target | Query entire prod or drop arbitrary DBs |
| DMS test generator | Seeds rows in designated sandbox tables | Write access to production tables |
| QA user | Reads sanitized tables; runs tests | Raw PII access or KMS decryption keys |
| Security reviewer | Reviews scan/audit outputs; approves exceptions | Reading raw data “just to double-check” |
| Cleanup automation role | Deletes expired datasets by exact prefix/DB/tag/TTL | Wildcard bucket or unrelated snapshot deletion |
| Incident responder | Audited, time-bound break-glass access | Permanent production secrets |

### 22.2. Protecting Masking Keys

When using deterministic HMAC/tokenization:
- Store keys in KMS/Secrets Manager or an equivalent vault.
- Grant key usage strictly to trusted pipeline roles—never to QA.
- Use short-lived credentials (RAM roles/STS) where supported.
- Track key versions, namespaces, and rotation schedules.
- Treat mapping tables/vaults as **high-sensitivity data**.
- Never reuse one key across tenants/projects without explicit cross-project join requirements.

### 22.3. VPC and Egress Controls

- Route extraction/masking over private VPC endpoints where supported.
- Lock Security Groups/CIDRs so staging accounts cannot reach production RDS.
- Manage DNS, TLS, and network routes intentionally.
- Deny or strictly allowlist external egress from staging to prevent real notifications/callbacks.
- Never download dumps to laptops to mask locally and re-upload when trusted cloud zones can process them.
- Verify cross-region transfers and approvals, especially under data residency rules.

### 22.4. Defense in Depth

Data masking is only one layer. Pair it with:
- Encryption at rest and in transit.
- Data classification and minimization.
- Access isolation and network segmentation.
- Monitoring and export approvals.
- Retention/cleanup and incident response.
- Automated privacy tests and human security reviews.

No single “masking enabled” toggle replaces those combined controls.

## 23. Automated Privacy Checks in CI/CD

Test-data pipelines must **fail closed**: any unmasked PII or broken mapping **blocks publication**.

### 23.1. Validation Gates

| Gate | Checks | Pass Condition |
| --- | --- | --- |
| Schema | Types, nullability, columns | Matches contract |
| Referential integrity | FKs, many-to-one joins | 0 orphans per rules |
| Uniqueness | PKs and email/test IDs | No unintended duplicates |
| Secret scan | API keys, passwords, tokens, certs/private keys | 0 unapproved secrets |
| Sensitive scan | Email/phone/ID patterns, free text, JSON | Zero raw values; approved exceptions only |
| Re-identification review | Rare quasi-ID buckets, cross-dataset joins | Risk within approved bounds |
| Distribution | Cardinalities, percentiles, skew | Sufficient realism for tests |
| Side effects | Outbound routes and endpoints | Mock/sandbox-only |
| Access control | Can QA roles read raw source? | No |
| Retention | TTL/owner/prefix/cleanup job | Present and cleanup dry-run verified |

### 23.2. Gate Pseudocode

~~~text
function publish_test_dataset(candidate, contract):
    require_approved_request(contract.ticket)
    require_source_scope_matches(contract)
    require_schema_validation(candidate)
    require_privacy_scanner(candidate).passed
    require_no_sensitive_secrets(candidate)
    require_fk_and_unique_checks(candidate).passed
    require_business_invariants(candidate).passed
    require_reidentification_risk_review(candidate).passed
    require_outbound_safety_checks(contract.environment)
    require_expiry_and_cleanup_owner(contract)
    publish_atomically_or_keep_quarantined(candidate)
    audit_metadata_only()
~~~

**Design pseudocode**, not an Alibaba Cloud API. When any gate fails, never manually copy the candidate to test “just this once.”

### 23.3. DLP Scans vs. Outcome Tests

Email regexes routinely miss PII inside:
- Initials and nicknames.
- Free-text order descriptions.
- Base64/JSON blobs.
- Images/documents.
- User-defined columns added in new schema migrations.

Combine DSC/DataWorks detectors with **custom rules, data-owner reviews, and negative tests**. Automated scanners alone never prove a dataset is completely clean.

### 23.4. Guarding Against Schema Drift

If production adds `emergency_contact_phone`, a pipeline masking only old columns leaks the new column. Fail-closed defense:
1. Diff source schema fingerprint against the dataset contract.
2. If **new columns** appear, block automatic publication.
3. Run automated classification/detection on new columns.
4. Have the Data Owner assign masking rules.
5. Update test fixtures and policies.
6. Re-run all privacy gates before publishing.

For flexible JSON columns, scan nested paths/schemas rather than top-level column names alone.

## 24. Scheduled Dataset Refreshes and CDC

Static test datasets quickly go stale as apps add columns, indexes, and new state transitions.

### 24.1. Refresh Models

| Approach | Best Fit | Risks / Costs |
| --- | --- | --- |
| Recreate synthetic in CI | Unit/integration tests | Requires maintaining schema-aware generators |
| Nightly synthetic snapshot | Stable staging | Storage and cleanup across versions |
| Approved periodic static-masked subset | Catching real skew/edge cases | Re-masking overhead and data movement |
| Incremental masked CDC | Testing near-live source behavior | Complex deletes/updates/key mapping; bypass risk |
| On-demand incident fixture | Reproducing specific bugs | Requires approval; avoid over-extracting |

### 24.2. Masked CDC Must Not Forget `DELETE`

If production deletes a customer under retention policy, sync pipelines must handle:
- Tombstone/delete events.
- Deleting the target test customer or maintaining synthetic-only test state.
- Cleaning expired maps/vault entries.
- Preserving `orders` FK rules per test contract.
- Preventing old snapshots from resurrecting deleted subjects.

You cannot mask `INSERT` and `UPDATE` while ignoring `DELETE` or consent changes.

### 24.3. Reproducibility and Seeds

Synthetic generators can use deterministic seeds to reproduce bug scenarios:
- Log generator version, seed, and schema version.
- Never use HMAC/KMS secrets as public generator seeds.
- Vary seeds intentionally when testing diversity.
- Verify reproducible FK mappings and state transitions.
- Tag with release ID / test suite ID instead of PII.

### 24.4. Freshness Does Not Equal Privacy

A fresher dataset is not automatically safer. Every refresh must **re-run the privacy gate**: yesterday’s passing static mask does not guarantee new columns added today are covered.

## 25. Lifecycle, TTL, and Safe Dataset Deletion

Every test dataset must carry an **expiration anchor** at creation time.

### 25.1. Sample Retention Policies

| Dataset | Illustrative TTL | Deletion Trigger |
| --- | --- | --- |
| Unit test fixtures | Duration of CI job | Immediately upon pipeline finish |
| Integration test DB | 7 days | After sprint/test cycle |
| Performance sandbox | 3 days | Upon approved load-test closeout |
| Incident masked fixture | 24 hours | After triage/ticket closure |
| Shared demo environment | 30 days | After demo/review cycle |
| Audit metadata | Per audit retention policy | Contains zero raw PII |

These TTLs are **illustrative**, not Alibaba Cloud defaults or legal mandates; base real TTLs on purpose and legal retention rules.

### 25.2. Deletion Goes Beyond Dropping Database Tables

Audit and purge:
- Related RDS/PolarDB snapshots and automated backups.
- OSS buckets, object versions, incomplete multipart uploads, inventories, and lifecycle states.
- Hologres/MaxCompute staging tables and materialized copies.
- SLS logs and trace exports.
- Kafka/MNS/DLQ/replay buffers.
- CI artifacts and download URLs.
- Local developer copies if permitted (better prohibited upfront).
- Token vaults and mapping tables in the trusted zone.

Never promise instant removal from **immutable backups or regulatory archives** under active retention. Document backup expiry or supported cryptographic erasure, restrict access, and capture verification proof.

### 25.3. Cleanup Automation

A sound cleanup job should:
1. Locate assets by exact **`dataset_id` and environment tags**.
2. Confirm owner approval, expiry, and zero active test runs.
3. Revoke access grants and signed URLs.
4. Delete datasets from the exact target manifest.
5. Guard against deleting unrelated resources.
6. Confirm completion via API/Console readback, accounting for asynchronous deletes.
7. Emit metadata-only audit events without content payloads.
8. Alert if resources survive past deadline.

**Never use wildcard deletes across shared buckets or databases** to clean one dataset; isolate shared storage with per-dataset prefixes and explicit policies.

## 26. Support Scope, Regions, Editions, and Costs

Security features are **scoped capabilities**, not automatically available across every database engine and region.

### 26.1. Never Conflate DMS, DataWorks, and DSC

| Product | Strength for Test Data | Limits to Verify |
| --- | --- | --- |
| **DMS Test Data Generation** | Ticketed synthetic generation into test tables | Supported DB engines, 1 table/task, max 1M rows/task |
| **DMS Sensitive Data** | Field-level Query/Export/Change grants and masked display | Enforced via DMS/DMS proxy only; doesn’t block direct JDBC |
| **DataWorks Data Security Guard** | Classification, dynamic display/engine masking, static Data Integration, risk audit | Edition, region, scenario, engine; rules must be Active |
| **Data Security Center (DSC)** | Asset discovery, static masking to new target, `ExecDatamask` API, risk monitoring | Asset types, source/target formats, region, licensing, authorizations |
| **RAM/KMS/OSS/VPC/SLS** | Isolation, key management, storage, networking, auditing | Do not automatically turn production records into synthetic data |

### 26.2. Watch OceanBase Cloud Marketplace Scope

**DSC Supported regions** documentation updated **2026-10-13** explicitly notes DSC database connections for OceanBase support **cloud OceanBase instances purchased through official Alibaba Cloud portals**, and **do not yet support OceanBase Cloud instances purchased via Marketplace** within that scope. In exercises, **never promise DSC static masking works on every OceanBase Cloud Marketplace instance**. Verify exact product/channel support; if unsupported, choose synthetic generation or another authorized pipeline.

### 26.3. Never Substitute One Service’s Docs for Another’s Support Matrix

- **DSC:** asset type + region + module/feature + authorization.
- **DataWorks:** edition + region + Data Security Guard version + masking scenario + compute engine.
- **DMS:** engine support + sensitive-data protection feature + DMS proxy path + privileges.
- **OSS:** source/destination + file format + encryption/access policy.
- **RDS/PolarDB:** engine version, instance permissions, and migration routes.

2026 Alibaba Cloud docs evolve continuously. Before live rollout, verify the **latest Console/docs** for your exact region, account, instance version, and service contract.

### 26.4. Cost of Test-Data Management

Total spend extends far beyond a single masking task:

\[
Cost_{\text{TDM}} \approx C_{\text{scan}}+C_{\text{mask}}+
C_{\text{compute}}+C_{\text{storage}}+C_{\text{transfer}}+
C_{\text{backup}}+C_{\text{audit}}
\]

This illustrates **cost categories**, not a price table or live billing formula. Account for:
- DMS/DataWorks/DSC editions and feature licenses where applicable.
- Trusted-zone and non-prod compute/databases.
- OSS scanning, egress, retention, and KMS requests.
- SLS audit storage, snapshots, and backups.
- DataWorks Data Integration runs and Flink/DTS if streaming.
- Cross-region networking and dual-running source/target DBs.
- Engineering effort to build synthetic generators, maintain rules, and review gates.

**Top cost saver:** minimize copies, default to synthetic-only whenever viable, extract minimal subsets, and enforce strict TTLs.

## 27. Quality Metrics and Risk Thresholds

A green Console status on a static masking job is merely a **processing step**, never final proof of safety.

### 27.1. Privacy Metrics

| Metric | Formula / Meaning | Interpretation |
| --- | --- | --- |
| Sensitive field coverage | Covered fields / classified fields needing masking | Missing even 1 column leaks data |
| Scanner findings | Unapproved PII/secret hits detected | Triage false positives/negatives |
| Raw-value leakage | Original source values matching target under secure check | Target = 0 across scope |
| Mapping exposure | Did any mapping/key leave the trusted zone? | Any occurrence = FAIL |
| Quasi-identifier risk | Small equivalence classes and post-mask linkability | Enforce context-specific bounds |
| Role bypass risk | Paths circumventing masking policy | Test both DMS and direct DB paths |
| Outbound side-effect risk | Any live credentials/endpoints left in staging? | Must block outbound in non-prod |

**Never include raw values in gate reports.** Run raw-matching comparisons inside the trusted zone, exporting only counts, booleans, and aggregated case IDs.

### 27.2. Utility Metrics

| Metric | Target |
| --- | --- |
| PK uniqueness | Zero unintended duplicate keys |
| Orphan rate | 0 for mandatory FKs |
| Business invariant error | 0 or within approved rules |
| `NULL` ratio | Matches dataset contract |
| Cardinality/skew | Sufficient to reproduce queries/benchmarks |
| Time distribution | Retains peak/off-peak and late-event fixtures |
| Unicode/JSON edge coverage | Covers required test cases |
| Reproducibility | Same generator version + seed produces identical fixtures |
| Data freshness | Aligns with current schema/release |
| Cleanup rate | 100% of expired assets purged per policy |

### 27.3. Scanner Precision vs. Recall

Detectors face two errors:
- **False positive:** dummy numbers flagged as card numbers.
- **False negative:** real PII hidden inside free-text notes, images, or unusual formats.

Avoid cranking sensitivity blindly so every digit string alarms, which trains QA to ignore alerts. Tune against diverse synthetic edge cases, gather data-owner feedback, and record time-bound exceptions.

### 27.4. Coverage Math

Suppose discovery flags 120 sensitive fields, and masking rules cover 114:

\[
Coverage = \frac{114}{120}\times100\%=95\%
\]

**95% is never enough to certify a dataset safe.** The missed 6 fields could hold passwords, national IDs, or payment tokens. Privacy gates must enforce **mandatory per-sensitivity coverage**, not average percentages.

## 28. Approval Governance and Audit Evidence

### 28.1. Segregation of Duties

A sound workflow separates:
- **Requester:** states purpose, constraints, and TTL.
- **Data owner:** approves source dataset and scope.
- **Security/privacy reviewer:** approves masking policies and exceptions.
- **Operator / pipeline identity:** runs authorized jobs.
- **QA consumer:** accesses sanitized outputs only.
- **Auditor:** reviews operational metadata without needing bulk raw data access.

Small teams may combine roles, yet restrict self-approval, unmasking, and raw exports by risk tier.

### 28.2. Release Manifest

~~~yaml
# INTERNAL GOVERNANCE MANIFEST; NOT AN OFFICIAL ALIBABA CLOUD API YAML.
dataset_id: "testdata-order-api-2026-11-29"
environment: "staging"
source:
  asset_group: "approved-orders-subset"
  classification: "contains-personal-and-financial-fields"
  region: "approved-source-region"
masking:
  policy_version: "2026-11-masking-v3"
  secrets_strategy: "drop-and-replace"
  fk_mapping: "trusted-zone-only"
destination:
  resource_tag: "test-data"
  prefix: "staging/testdata-order-api-2026-11-29/"
quality_gates:
  schema: PASS
  sensitive_scanner: PASS
  foreign_keys: PASS
  business_invariants: PASS
  egress_controls: PASS
approval:
  ticket: "DATA-TEST-EXAMPLE"
  owner_role: "data-owner"
lifecycle:
  expires_on: "2026-12-06"
  cleanup_required: true
~~~

Fields follow **internal naming conventions**. Never write encryption keys, raw customer IDs, real emails, passwords, or mapping vaults into manifests.

### 28.3. Questions Audits Must Answer

- Who requested the test dataset?
- Who approved extracting production data?
- Which sources and field types were extracted?
- Which masking policy version executed?
- When did the job finish, and did any errors occur?
- Did privacy and quality reviewers sign off on outputs?
- Who holds access to the published dataset?
- Did any exports/downloads occur?
- When does the dataset expire, and was cleanup verified?

Correlate DMS tickets, DataWorks audit/risk logs, ActionTrail, and SLS within enabled scopes. **Log operational lineage**, never secrets or raw sensitive data.

## 29. Incident Response When Raw PII Surfaces in Staging

### 29.1. Scenario

A QA engineer spots real emails/phones inside `shipping_note` in staging. The dataset came from an older snapshot where masking covered `customers.email` yet skipped free-text fields.

**Never forward CSVs or screenshots containing that PII in public chat channels.**

### 29.2. Runbook

1. **Contain:** suspend dataset/bucket access and export jobs immediately to stop spread.
2. **Preserve evidence safely:** log dataset ID, timestamp, schema/column, job/query ID, and reporter—minimize storing raw samples.
3. **Determine scope:** search across DBs, OSS exports, backups, caches, logs, search indexes, CI artifacts, and local downloads.
4. **Revoke:** rotate/revoke overly broad URLs, credentials, and permissions.
5. **Classify incident:** engage Security/Privacy and Data Owner; assess affected subjects, exposure window, and reach.
6. **Remediate:** update rules, re-sanitize inside the trusted zone, and republish only after gates pass.
7. **Purge:** delete the tainted copy and derivatives per policy, documenting immutable backup retention separately.
8. **Notify/escalate:** legal/security determine external notification duties under applicable laws and contracts.
9. **Prevent recurrence:** add negative tests for free text/JSON, tighten schema-drift gates, and tune detectors.
10. **Verify:** re-check all output paths, audits, and cleanup evidence.

### 29.3. Never Assume “Deleting the DB Row” Finishes Cleanup

If staging exported to OSS and logs captured query results, deleting the DB row **leaves leaked copies untouched**. Every derivative path belongs inside incident scope. For immutable backups, enforce retention bounds and access locks rather than falsely claiming complete erasure before expiry.

### 29.4. Post-Incident Metrics

- Time from detection to access containment.
- Count of derivative copies/output paths inventoried.
- Count of principals with potential access.
- Percentage of copies with verified cleanup.
- New fields covered by detection rules.
- New automated tests/controls and remediation proof.

Never claim “affected persons = 0” without exhaustive evidence.

## 30. Lab Exercise A: Generating Non-Production Test Data in DMS

**Environment:** RDS MySQL/PostgreSQL or an engine supported by DMS Test Data Generation, an isolated sandbox DB, and appropriate DMS privileges. If lacking cloud access, execute using the SQL fixtures in Section 16 and explicitly note DMS was not run live.

### 30.1. Objective

- Generate **synthetic** customers, orders, and order items in DMS.
- Preserve uniqueness, FKs, and valid statuses.
- Verify the dataset holds zero real PII or tokens.
- Record a dataset manifest with TTL.

### 30.2. Procedure

1. Confirm **RDS instance and database are a sandbox**.
2. Create the test tables from Section 16 if authorized.
3. Open DMS **Database Development → Environment Construction → Test Data Generation**.
4. Generate `customers` first using sequential unique IDs and fake names.
5. Use **`example.invalid`** or an approved synthetic email pattern.
6. Generate `orders` linked strictly to existing sandbox customer IDs.
7. Generate `order_items` tied to valid `order_id`s with sensible quantities/prices.
8. Use enumerations for statuses and synthetic date ranges.
9. Verify ticket approvals and **conflict handling** before execution.
10. Run the orphan/amount validation SQL from Section 16.
11. Confirm QA DB credentials have zero access to production.
12. Set expiry, run cleanup, and document results.

**Limits to remember:** DMS generates one table per task and caps tasks at 1 million rows per 2026 docs. DMS does not enforce cross-table FKs or business totals across separate table tasks—orchestrate and validate independently.

### 30.3. Verification Scorecard

| Check | Observed Result | Pass? |
| --- | --- | --- |
| Customers/orders/items row counts | ... | ... |
| Orphan orders/items | ... | ... |
| Unique email/key violations | ... | ... |
| Amount invariant violations | ... | ... |
| All contacts fake/non-routable | ... | ... |
| Can QA reach prod? | ... | ... |
| Dataset TTL / cleanup owner | ... | ... |

Never record figures as observed unless genuinely executed.

## 31. Lab Exercise B: DSC Static Masking on Synthetic Data

**Objective:** practice **source-to-target static masking** and verify the source stays unmodified, even when all initial inputs are synthetic.

### 31.1. Preparation

- Source **sandbox table** holding synthetic-format emails, phones, and notes.
- Separate destination sandbox table/bucket.
- DSC enabled for a supported asset, region, and format.
- Minimal permissions to configure and run static masking tasks.
- Rules for name, email, phone, and `free_text` as supported.
- Authorized privacy scanner/test script.

### 31.2. Procedure

1. Seed a few dozen synthetic rows **resembling sensitive formats** to exercise detectors.
2. Configure data asset authorization in DSC.
3. Create a static masking task pointing to the source table.
4. Configure columns and algorithms:
   - Email → substitution / test domain.
   - Phone → non-dialable placeholder values.
   - Name → synthetic replacement.
   - Notes → suppress or safe synthetic replacement.
5. Specify a **destination distinct from the source**.
6. Run a test execution and inspect job metadata logs.
7. Confirm source rows remain completely unchanged.
8. Confirm destination lacks any source values flagged for masking.
9. Run FK, uniqueness, and domain checks.
10. Verify a QA role can read only the destination, never the source.
11. Log job ID/policy version and clean up targets.

### 31.3. Negative Tests

- Intentionally omit `notes` from masking rules on **synthetic** data → scanner must FAIL.
- Insert an unusual synthetic PII pattern into free text → test for detector false negatives.
- Attempt setting destination = source table → workflow must reject/require review.
- Have a QA role query the raw source → must get Access Denied.
- Attempt exporting masked outputs to a publicly exposed bucket → policy must block.

Never feed real personal data “to test the scanner” when synthetic patterns test the exact same rules.

## 32. Lab Exercise C: Dynamic Masking and Bypass Testing

**Objective:** contrast **query-time masking** with **statically sanitized datasets**.

### 32.1. With DMS

1. Create a sandbox `customers` table holding strictly fake PII-like strings.
2. Enable Sensitive Data Protection on the eligible instance.
3. Classify email and phone as Medium/High appropriately.
4. Configure DMS masking policies.
5. Create a QA user permitted only masked reads in DMS SQLConsole.
6. Query via DMS and verify masked output.
7. Query via **direct JDBC** using an authorized test DB user to observe raw values still reside in the table.
8. Avoid mistaking DMS UI masking for direct-connection protection; lock down native DB privileges and provide static masked datasets where needed.
9. Revoke temporary grants and verify audits.

**Use synthetic values only.** Never attempt direct JDBC bypasses against production.

### 32.2. With DataWorks Data Security Guard

1. Create an eligible MaxCompute/Hologres sandbox dataset.
2. Configure classification/detection rules.
3. Pick a **dynamic display/engine masking** scenario.
4. Create the rule and flip it to **Active**.
5. For display scenarios, enable workspace-level masking if required.
6. Test both allowlisted and non-allowlisted users.
7. Switch to a Data Integration static scenario and inspect the **transformed destination table**.
8. Document clearly which controls enforce at UI, engine, or output-table layers.

If your workspace edition or region lacks support, submit the design/review notes **without pretending to have run Cloud tasks**.

## 33. Case Study: E-Commerce Platform on Alibaba Cloud

### 33.1. Hypothetical Baseline

An e-commerce platform runs:
- Spring Boot on ACK.
- RDS storing `customers`, `orders`, and `payments`.
- OSS storing invoices and product images.
- MaxCompute/Hologres serving reports.
- DataWorks running ETL.
- QA needs migration, coupon-logic, and 100k-order performance tests refreshed weekly without exposing PII to non-prod.

### 33.2. Proposed Architecture

~~~mermaid
flowchart TD
    PROD["RDS/OSS production: restricted"] --> SCAN["DSC / classification + scoped extract"]
    SCAN --> SAN["Trusted static masking + FK mapping"]
    SAN --> VERIFY["PII scan, FK/unique, business invariants"]
    VERIFY -->|PASS| TEST["Separate staging account/VPC"]
    VERIFY -->|FAIL| STOP["Quarantine, review rule"]
    SYN["DMS synthetic top-up + edge fixtures"] --> TEST
    TEST --> ACK["Spring Boot ACK QA env"]
    ACK --> FAKE["Mock SMS/Email/Payment adapters"]
    TEST --> REPORT["Test MaxCompute/Hologres marts if needed"]
    AUD["RAM/KMS/SLS audit and TTL cleanup"] -.-> SCAN
    AUD -.-> TEST
~~~

### 33.3. Test Dataset Design

- **Customers:** synthetic IDs and non-routable contacts; passwords/tokens stripped.
- **Orders:** retain quantity/amount/status distributions with synthetic FKs.
- **Payments:** simulate statuses/currencies/amounts without PSP tokens or card data.
- **Addresses:** mock region groups without real street numbers or coordinates.
- **OSS:** replace invoices and personal images with synthetic files.
- **Event streams:** point webhooks to mock endpoints; block external egress.
- **Analytics:** load strictly masked datasets into test MaxCompute/Hologres—never mix with live data.
- **Performance:** inject synthetic hot merchants and late events to reproduce skew.

### 33.4. Acceptance Criteria

| Condition | Verification |
| --- | --- |
| Zero PII in staging | Automated scan + manual sample review + edge-case inspection |
| Zero live credentials | Secret scan and app config review |
| Zero real notifications/charges | Egress blocks + mock adapter verification |
| Zero broken FKs | Orphan SQL count = 0 |
| Accurate amounts | Aggregate and business invariant checks |
| Edge cases present | Unicode, `NULL`, long notes, duplicates, skew |
| Developers blocked from prod | Negative IAM, DB-role, and network tests |
| Dataset carries TTL | Expiry metadata + cleanup dry-run |
| Safe refresh path | Schema-drift gate + full gate re-run |
| Complete audit trail | Ticket, policy version, job result, cleanup proof |

### 33.5. Handling Bugs Triggered by a Specific Customer Record

Instead of pasting customer emails or addresses into bug tickets:
1. Capture the **structural pattern** (e.g., Unicode combining marks, string length, null field).
2. Craft the **smallest synthetic fixture** reproducing the defect.
3. Link by test case ID rather than customer identifier.
4. Fix the code and add unit/integration regression tests.
5. Escalate to an approved masked subset only if minimal synthetic fixtures cannot isolate the flaw.

## 34. Troubleshooting and Misconceptions

### 34.1. Error Remediation Table

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| DMS Test Data Generation doesn’t show DB | Unsupported engine or missing grant | Verify supported DB list and roles |
| Task >1M rows rejected | Per-task row cap | Split tasks on sandbox and orchestrate FKs |
| DMS-generated orders hit FK errors | Unaligned parent customer IDs | Generate parents first; map and validate |
| DMS shows masked yet JDBC sees raw | DMS governs proxy/UI path only | Lock down native DB grants; static-mask non-prod |
| DataWorks rule has no effect | Inactive rule, wrong scenario, missing workspace setting | Verify edition/engine; set rule Active |
| DSC task cannot see source | Unsupported region/asset auth/format | Check asset support matrix and authorizations |
| DSC static source and destination match | Misconfigured target | Abort immediately, review, never overwrite source |
| Staging leaks PII inside `notes` | Detection covered structured columns only | Scan free text, suppress/mask, re-run gates |
| Fake emails still trigger mail delivery | Routable domain or live mail adapter | Use `example.invalid` + mock mail + egress block |
| Payment test creates real charge | Live PSP credentials/endpoint left active | Revoke immediately, swap to sandbox creds, open incident |
| `orders`/`customers` joins break | Inconsistent FK mapping | Use deterministic mapping / surrogate IDs |
| Unique violation post-masking | Distinct inputs collided onto one token | Add collision checks, namespaces, unique generators |
| Performance test runs unrealistically fast | Uniform synthetic data lacking size/skew | Build statistical synthetic skew model |
| Refreshed dataset exposes raw new column | Schema drift on fail-open pipeline | Enforce fail-closed schema check and classify |
| Dropped table yet data lingers | OSS exports/snapshots/logs | Run full asset inventory and retention cleanup |
| HMAC tokens remain linkable | Pseudonymization preserves correlation | Scope keys/namespaces, generalize, review risk |
| Masking disappears after region change | Regional feature parity differs | Verify support matrix before migrating data |
| Non-prod storage bills climb | Expired clones never deleted | Automate TTL cleanup and billing alerts |

### 34.2. Dangerous Misconceptions

| Misconception | Reality |
| --- | --- |
| “Masking email makes the dataset anonymous.” | Quasi-identifiers and linkages still identify individuals. |
| “`SHA256(email)` can never be reversed.” | Low-entropy emails/phones fall rapidly to dictionary attacks. |
| “KMS encryption prevents developers from seeing raw data.” | Anyone holding decryption permissions still reads cleartext. |
| “DMS SQLConsole masking protects every JDBC app.” | DMS policies do not intercept direct third-party DB connections. |
| “Creating a DataWorks rule enforces it automatically.” | Rules may default to Inactive and require workspace toggles. |
| “DSC static masking edits the source in place.” | Per DSC docs, static masking writes masked copies to a target. |
| “Independent random masking per table suffices.” | Breaks foreign keys and unique constraints. |
| “AI-generated synthetic data never contains PII.” | Generative models can memorize and emit real records. |
| “Drawing a black box in a PDF deletes underlying text.” | Underlying text, layers, and metadata often remain intact. |
| “Staging lacks Internet access so raw data is safe.” | DB dumps, logs, and internal permissions still leak data. |
| “Dropping the table deletes all data.” | Backups, object versions, and exports retain copies. |
| “95% field masking coverage is safe enough.” | The unmasked 5% can leak critical passwords or tokens. |
| “Test data is built once.” | Schema drift, refreshes, and retention require ongoing management. |
| “One masking policy works across all countries and tools.” | Must adapt to legal jurisdictions and asset/edition/region matrices. |

## 35. Operational Checklist

- [ ] Assign clear data owner, test purpose, and source scope.
- [ ] Exhaust synthetic-only approaches before requesting production subsets.
- [ ] Classify data across RDS, OSS, warehouses, logs, and attachments.
- [ ] Verify DMS/DataWorks/DSC scopes, editions, and regions.
- [ ] Never promise DMS display masking protects direct JDBC connections.
- [ ] Build static-masked datasets solely inside protected processing zones.
- [ ] Isolate destinations from production via separate accounts/VPCs/buckets/DBs.
- [ ] Cover direct PII, quasi-IDs, free text, and JSON with masking rules.
- [ ] Strip/replace password hashes, keys, refresh tokens, OTPs, and payment secrets.
- [ ] Use synthetic names, non-routable contacts, and sandbox PSP IDs.
- [ ] Preserve PKs, FKs, uniqueness, and business invariants.
- [ ] Scope deterministic mappings tightly; never publish mapping vaults.
- [ ] Isolate HMAC/KMS secrets outside test datasets.
- [ ] Enforce scanners, negative tests, and risk-based manual reviews.
- [ ] Enforce schema-drift gates blocking unknown columns until classified.
- [ ] Test rare quasi-ID groups, re-identification, and linkability.
- [ ] Preserve needed skew, cardinality, `NULL`, and temporal distributions.
- [ ] Scrub raw values and secrets from CI and app logs.
- [ ] Verify non-prod blocks real emails, SMS, payments, and webhooks.
- [ ] Archive approvals, tickets, run IDs, masking versions, and QA outcomes.
- [ ] Grant QA/dev access strictly to sanitized targets, never production sources.
- [ ] Assign TTLs, cleanup owners, and cover snapshots, OSS exports, and CI artifacts.
- [ ] Track dataset costs and resource tags.
- [ ] Maintain an incident runbook for unmasked PII discoveries.
- [ ] Periodically audit policies, permissions, source schemas, and compliance rules.

## 36. Review Questions

1. Why is static masking preferable to dynamic display masking for building test databases?
2. What table-per-task and row-count limits apply to DMS Test Data Generation?
3. When source `customer_id` appears in five tables, how do you preserve FKs without publishing raw mappings?
4. Why does hashing emails not make a dataset anonymous?
5. Give an example of re-identification risk from two quasi-identifiers after removing full names.
6. How do you guarantee staging cannot send real emails/SMS or issue live charges?
7. Why can a DataWorks dashboard show masked output while a JDBC app reads raw values?
8. Should a new JSON column added in a migration be published before classification?
9. When PII leaks into a dataset, where else outside the database must you search for copies?
10. Which metrics prove a dataset is both safe and realistic for performance testing?
11. How do DSC static masking, DataWorks static masking, and DMS field masking differ?
12. Why check product support by region, edition, engine, and Marketplace channel?
13. Does a nightly refreshed test dataset need to re-run privacy gates every night, or only on day one?
14. When does a masked subset still carry re-identification risk?
15. Why must cleanup verification include snapshots, OSS object versions, and audits?

## 37. Official Reference Documentation and Version Notes

The official references below reflect **2026** updates; re-verify Console options and docs for your exact account, region, edition, and engine version prior to rollout.

1. [DMS — Test data generation](https://www.alibabacloud.com/help/en/dms/generate-test-data) — Random/Custom/Enumeration algorithms, ticket approvals, 1 table/task, and 1M rows/task cap.
2. [DMS — Field sensitivity level](https://www.alibabacloud.com/help/en/dms/product-overview/field-security-level) — Low/Medium/High and DMS/proxy enforcement scope.
3. [DMS — Manage sensitive data](https://www.alibabacloud.com/help/en/dms/manage-sensitive-data) — Query/Export/Change grants, plaintext/masked modes, expiry, and revocation.
4. [DataWorks — Data Security Guard overview](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-security-guard/) — classification, masking, watermarks, risk monitoring, auditing.
5. [DataWorks — Getting started with Data Security Guard](https://www.alibabacloud.com/help/en/dataworks/user-guide/getting-started-with-data-security-guard) — detection/masking/risk workflow.
6. [DataWorks — Sensitive data classification](https://www.alibabacloud.com/help/en/dataworks/user-guide/mange-data-sensitivity-levels) — categories/levels and custom templates.
7. [DataWorks — Sensitive data detection rules](https://www.alibabacloud.com/help/en/dataworks/user-guide/identify-sensitive-data) — custom sensitive field types, rules, and detection tasks.
8. [DataWorks — Configure a data masking rule](https://www.alibabacloud.com/help/en/dataworks/user-guide/configure-a-data-masking-rule/) — masking scenarios, edition limits, allowlists, setting Active.
9. [DataWorks — Masking scenarios](https://www.alibabacloud.com/help/en/dataworks/user-guide/overview-of-data-desensitization-capability) — dynamic page/engine masking vs. static Data Integration masking.
10. [DataWorks — Risk identification](https://www.alibabacloud.com/help/en/dataworks/user-guide/risk-identification-rule-management) — risk rules for access/export/operations.
11. [DataWorks — Data classification and grading](https://www.alibabacloud.com/help/en/dataworks/user-guide/data-classification-grading) — asset labels/levels and governance.
12. [DSC — What is Data Security Center?](https://www.alibabacloud.com/help/en/dsc/data-security-center/product-overview/what-is-data-security-center) — inventory, classification, audit, risk detection, image masking.
13. [DSC — Configure and execute data masking](https://www.alibabacloud.com/help/en/dsc/data-security-center/user-guide/data-de-identification) — static/dynamic masking, sources/destinations, and algorithms.
14. [DSC — Does static data masking modify raw data?](https://www.alibabacloud.com/help/en/dsc/data-security-center/support/data-de-identification-1) — static outputs leave source unchanged across supported formats.
15. [DSC — Classify and grade sensitive data](https://www.alibabacloud.com/help/en/dsc/data-security-center/getting-started/quick-start) — authorized asset scanning.
16. [DSC — Supported regions](https://www.alibabacloud.com/help/en/dsc/data-security-center/product-overview/supported-regions) — regional/feature limits, including OceanBase Cloud Marketplace exclusion in DSC asset scope.
17. [DataWorks — New data security getting started](https://www.alibabacloud.com/help/en/dataworks/user-guide/new-user-guidance) — 2026 edition, region, and new security feature constraints.

**Note:** DSC `ExecDatamask` dynamic masking operates via API on JSON payloads per rules; never equate it with **DMS SQLConsole masking** or **DataWorks engine-level masking**. DataWorks Data Security Guard coverage varies by feature version/edition, and DSC static masking targets carry source/format limits. If a service or region lacks support, never work around it by granting public access to live production datasets.

**Conclusion:** Safe test-data management on Alibaba Cloud starts by **minimizing real data**, defaulting to **synthetic test data**, and extracting **masked subsets** only with clear purpose, approval, and a protected processing zone. **DMS** aids synthetic generation and proxy-scoped field governance; **DataWorks Data Security Guard** supplies scenario-based discovery/masking; **DSC** delivers static masking to clean destinations plus a separate dynamic API. Still, tools never automatically guarantee **FK integrity, zero re-identification risk, stripped secrets, isolated outbound side effects, schema-drift protection, backup hygiene, or timely cleanup**. A test dataset is ready only when **privacy, quality, access, and lifecycle gates** all pass with auditable expiration and deletion.
