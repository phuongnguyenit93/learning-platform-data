# Impact-Based Classification

In data protection, the exact same field can carry vastly different consequences depending on usage purpose, record volume, authorized viewers, and linkability with other data. A single public contact email on a Contact Us page differs from hundreds of thousands of customer emails in an orders database. Therefore, *impact-based data classification* starts with the question: **If this data is exposed, corrupted, lost, or unavailable when needed, who is affected and how severely?**

This lesson belongs to the **Data Classification Basics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, spanning from data inventory and labeling to collection limits, sharing restrictions, masking, retention, deletion, and protecting derived copies across the entire lifecycle.

After this lesson, learners can:

- Identify types of data-incident impacts on individuals, organizations, and services.
- Assess **confidentiality (C)**, **integrity (I)**, and **availability (A)** consequences separately before deciding a classification label.
- Establish labeling rules with rationale, clear accountability, and auditability.
- Translate classification outcomes into requirements for minimal collection, access control, sharing, masking, retention, logs, backups, and test data.
- Recognize when labels must be re-evaluated due to changes in scale, purpose, or processing context.

## 1. Nature of Impact-Based Classification

Impact-based classification is the process of determining the **potential severity of consequences** if a data asset suffers an incident. Results help organizations prioritize proportionate safeguards and make consistent handling decisions.

For example, a monthly aggregated order-count table may be publishable after checking identity-inference risks; however, a detailed table holding names, phone numbers, shipping addresses, and purchase histories requires tighter limits because disclosure could violate the privacy of many individuals.

Three foundational questions:

1. **Data exposure:** What happens if unauthorized parties read or copy the data?
2. **Data corruption:** What happens if the data is altered without authorization, mistyped, or loses accuracy?
3. **Data unavailability:** What happens if the data is deleted, corrupted, or inaccessible when required?

Impacted parties may include customers, employees, partners, non-users, the operating organization, or the public. Assessments must examine both direct harm and cascading effects—for example, altered delivery details causing shipments to go to the wrong person.

**Distinguishing three easily confused concepts:**

| Concept | Core Question | Example |
|---|---|---|
| **Content / sensitivity classification** | What category does this data belong to? | Identity info, financial data, authentication secrets, public content |
| **Impact-based classification** | What consequences does an incident with this data cause, and how severe? | Bulk exposure of shipping addresses can cause major harm to customers |
| **Risk assessment** | How likely is an incident given current controls? | An account with bulk-export privileges is targeted via phishing |

Impact level measures **consequence severity**, not incident probability. A well-encrypted datastore can still carry high potential impact if the decryption key is exposed. Never downgrade a label merely because the system currently has strong protective controls.

## 2. Identifying the Right Subject and Evaluation Context

Labels cannot be reliably assigned from column names like *email*, *id*, *address*, or *amount* alone. Before assessing, document at minimum:

- **Data asset:** field, table, dataset, report, export file, event queue, log, or backup.
- **Subjects and scope:** whose data it is; one person or millions; whether vulnerable groups are included.
- **Processing purpose:** delivery, customer support, reconciliation, aggregate analytics, or other purpose.
- **Locations and flows:** operational database, caches, user devices, third parties, test environments, logs, backups.
- **Linkability:** whether it can join with other tables, look up identifiers, or re-identify individuals.
- **Lifecycle:** whether data is still needed for the purpose; when it expires; what obligation requires retention.

Two important notes:

1. **Identifiability depends on context.** A customer ID looks meaningless alone yet becomes identifying data when a mapping table exists. Encryption, hashing, or replacing names with pseudonyms does not automatically make data anonymous.
2. **Copies retain source risk until proven otherwise.** CSVs exported from production, backups, snapshots, logs recording sensitive values, and debugging datasets must be treated as independent data assets.

When classifying at field, table, or system level, state the unit under review clearly. A single field's label cannot automatically describe the availability requirement of an entire service; conversely, a table holding one very sensitive field must be controlled so that field cannot be retrieved through a lower-labeled channel.

## 3. Impact Dimensions to Evaluate

The three **Confidentiality – Integrity – Availability (CIA)** dimensions serve as a starting framework.

| Dimension | Assumed Incident | Consequences to Analyze |
|---|---|---|
| **C — Confidentiality** | Unauthorized parties view, copy, share, or infer data | Privacy infringement; trade-secret leaks; fraud; targeted abuse |
| **I — Integrity** | Data is altered, inserted, deleted, or miscalculated | Misdelivery; wrong decisions; incorrect amounts; lost evidence; harm to users |
| **A — Availability** | Data is lost, unreadable, or accessed slower than acceptable | Business halt; inability to recover transactions; customer support disruption |

Within each dimension, analyze multiple forms of impact:

- **On individuals:** loss of control over information, harassment, fraud, financial harm, or physical safety risks.
- **On business operations:** bad decisions, operational downtime, revenue loss, or remediation costs.
- **On legal and contractual compliance:** breaches of confidentiality duties, personal-data obligations, or partner agreements.
- **On reputation and trust:** customers and partners losing confidence in how data is handled.
- **On recoverability:** lacking a trustworthy source of truth, inability to roll back, or inability to prove exactly what happened.

These consequences need not be summed into a pseudo-precise number. They serve as **explanatory criteria** for why C, I, or A is rated low, medium, or high. When legal, contractual, or internal obligations set a minimum control floor, the reviewer must satisfy that floor even if operational impact estimates are low.

### Example: Same Public Data, Different Dimension Impacts

A price list published by a merchant has **low confidentiality impact** because everyone is allowed to see it. However, if an attacker alters a price from 2,000,000 VND to 20,000 VND, **integrity impact can be high**. A public label for read access **does not mean** anyone is allowed to edit.

Similarly, public documentation can suffer major consequences if modified to give dangerous instructions. Therefore, always keep C, I, and A ratings separate in documentation, even when the system also uses an overall summary label.

## 4. Impact Tiers and Labeling Rules

A practical model has four tiers. **Tier names and examples below are illustrative policy**, which organizations must calibrate to laws, contracts, operational scale, and impact tolerance.

| Illustrative Tier | Incident Consequence Criteria | Common Examples |
|---|---|---|
| **T0 — Low / Public** | Negligible consequences for the dimension under review, or data is approved for public release | Approved promotional content; aggregate metrics verified for public release conditions |
| **T1 — Minor / Internal** | Minor inconvenience or disruption handled in routine workflows; minimal impact on individuals | Operational docs free of secrets; routine internal meeting plans |
| **T2 — Significant / Confidential** | Could cause considerable harm to privacy, business decisions, finances, or contractual duties | Customer contact records; unpublished detailed revenue reports |
| **T3 — Severe / Restricted** | Could cause major, widespread, hard-to-recover harm or exceptionally severe impact on individuals/organizations | Large identity repositories; privileged auth keys; data whose corruption causes severe consequences |

**Not every organization must have exactly four labels.** An organization may choose three levels (low–medium–high) or dedicated regulatory labels. What matters is that each tier has clear consequence descriptions, verifiable examples, and handling requirements.

For each data asset, record **C, I, A** separately, then determine the overall control tier. A common conservative rule takes the highest level across dimensions and mandatory baseline floors:

> Overall tier = highest tier across C, I, A, and mandatory baseline requirements.

This rule prevents overlooking a severe impact dimension. However, it **does not replace dimension-specific controls**: publicly readable data may still demand strict edit controls; low-confidentiality services may require high availability.

### When to Escalate the Tier?

Consider elevating the tier if one or more conditions arise:

- Number of individuals, record count, granularity, or coverage timeframe increases sharply.
- Combining multiple fields can reveal behavior, identity, or newly sensitive insights.
- Access expands to partners or regions outside the original purpose.
- Data is used to drive higher-impact decisions.
- Recoverability drops; data lacks a trustworthy reconciliation source.
- Legal, contractual, or internal policy obligations demand stronger protection.

If evidence is lacking for assessment, mark **undetermined**, apply appropriate interim safeguards, and escalate to the accountable owner. Never default a label down to "internal" merely because no harm is immediately visible.

## 5. Impact-Based Classification Workflow

~~~mermaid
flowchart TD
    A["Inventory assets and storage locations"] --> B["Record purpose, subjects, and sharing flows"]
    B --> C["Construct exposure / tampering / unavailability scenarios"]
    C --> D["Assess C, I, A impacts"]
    D --> E["Apply obligations and minimum floors"]
    E --> F["Assign label, state rationale, identify approver"]
    F --> G["Deploy controls and register in catalog"]
    G --> H["Review on change and periodically"]
    H --> B
~~~

**Step 1 — Inventory.** Record asset name, hosting system, creation source, business owner, processors, key data fields, copies, and export destinations. Do not overlook API responses, file downloads, logs, caches, analytics tools, dev environments, and backups.

**Step 2 — Define purpose.** State the business operation genuinely needing the data and who may use it for that purpose. Check whether fields are collected "just in case needed later." Data lacking a clear purpose should be proposed for removal or paused from collection pending decision.

**Step 3 — Describe incident scenarios.** For each C/I/A dimension, hypothesize plausible incidents and trace reasonable consequences. For example: a support agent has permission to export all phone numbers; the system sends the wrong address; order status cannot be queried during peak hours.

**Step 4 — Rate impact levels.** Specify affected parties, scale, harm severity, detectability, and recoverability. Quantitative thresholds, if used, must be predefined in internal policy; never invent ad-hoc thresholds as universal legal standards.

**Step 5 — Apply minimum requirements.** Check obligations regarding personal data, contractual confidentiality, financial data, mandatory record preservation, and industry rules. Retention obligations and deletion obligations can coexist across different datasets or purposes; handle each according to its specific basis and scope.

**Step 6 — Label and approve.** Record classification rationale, proposer, approver, timestamp, review cycle, and control requirements. Business owners are accountable for valuing data and impact; security/privacy teams help validate criteria and safeguards.

**Step 7 — Enforce and review.** Apply labels to the data catalog and actual processing flows; verify read, export, sharing, retention, and deletion controls. When purposes change, new integrations arise, or linkage risks emerge, re-evaluate rather than keeping stale labels indefinitely.

### Short Decision Record Template

| Field | What to Record |
|---|---|
| Asset / version | Table, report, or data-flow name and assessment date |
| Allowed purpose | Business function and legitimate users |
| Subjects / scope | Who is affected, volume, and granularity |
| C / I / A | Impact level per dimension with illustrative scenarios |
| Obligations / exceptions | Applicable policies, contracts, and legal requirements |
| Overall label | Selected protection tier and rationale |
| Owner / approver | Accountable person and next review date |
| Controls | Access, minimal collection, masking, sharing, retention, logs, backups, testing |

## 6. Practical Example: Order System

Suppose a sales platform manages buyers, orders, and shipping. The table below uses the four illustrative labels from Section 4. C/I/A ratings are **assessments for each stated scenario**, not universal defaults for every sales product.

| Asset and Context | C | I | A | Suggested Overall Label and Rationale |
|---|---|---|---|---|
| Promotional content approved for public posting | T0 | T1 | T1 | **T1** if edit control and publishing continuity matter; read access remains public |
| Team meeting schedule containing no sensitive info | T1 | T1 | T1 | **T1 — Internal**, mainly restricts sharing |
| Customer name, email, phone per individual order | T2 | T2 | T1 | **T2 — Confidential**, as exposure or misdelivery causes harm |
| Complete shipping profiles of many customers in one store | T3 | T3 | T2 | **T3 — Restricted**, due to exposure scale and bulk-tampering potential |
| API key allowing broad read/export of customer data | T3 | T3 | T2 | **T3**, as exposure opens access to further data and actions |
| Logs with customer ID, IP, event data, secrets filtered out | T2 | T2 | T1 | **T2**, as still linkable to individuals and accuracy must remain intact for investigations |
| Backup of the entire customer database | T3 | T3 | T2 | **T3**, even when encrypted, because content and scale match the source |
| Monthly aggregated order counts checked for inference risk | T0 | T1 | T1 | **T1** for integrity/operations; aggregate output **publishable** via approval workflow |

In the last example, **publication rights** and **integrity protection level** are two distinct attributes. Read access can be open to everyone while still restricting who can modify the report.

### Interpreting a Decision

Consider the *delivery_profiles* table with 120,000 customers, each row holding name, phone, address, and past delivered orders.

- **C = T3:** if the entire table is exported without authorization, many people lose control over contact details and delivery histories.
- **I = T3:** mass alteration of addresses or customer–order mappings could cause widespread misdeliveries, losses, and disputes.
- **A = T2:** access outages slow deliveries; if the service has valid fallback procedures, impact may remain contained at significant.
- **Overall tier = T3:** restrict access and extraction, monitor anomalous usage, apply appropriate encryption, and exclude real data from tests.
- **Minimization:** store only attributes needed for shipping and related obligations; delete or separate expired-purpose data when permitted.

If extracting only a single record to support an active order, the scale impact of that **individual extract** may be lower than the source set, yet remaining attributes and linkage paths must still be checked. Never use the extract's label to downgrade the source database.

## 7. Translating Classification Labels into Handling Measures

Labels only help when they govern system and human behavior. The table below provides **control guidance**, not an exhaustive list for every obligation or a substitute for concrete security design.

| Activity | T0/T1 — Low Impact | T2 — Significant Impact | T3 — Severe Impact |
|---|---|---|---|
| **Collection** | Collect only fields serving the purpose | Review each identifying field and usage scope | Explicit approval; prefer skipping collection or isolating from general flows if unneeded |
| **Access** | Role-appropriate rights; controlled edits | Role-based, least privilege, periodic access reviews | Strictly limited grants, strong authentication, action and export monitoring |
| **Display / export** | Per publication rights | Mask fields, limit search/exports | Avoid bulk exports; purpose-based approval, field filtering, and recipient checks |
| **Storage / transit** | Protect per app context | Appropriate encryption, key management, and permissions | Isolate access scope, strict key management, copy protection, and behavioral monitoring |
| **Logs / observability** | Do not log secrets unnecessarily | Log reference IDs, filter personal values | Block secrets and sensitive payloads at source; tighten log access controls |
| **Testing / analytics** | Use approved public data | Prefer aggregated, synthetic, or verified de-identified data | Use synthetic/mock data; exceptions for real data require assessment and approval |
| **Retention / deletion** | Duration per purpose | Define retention limits and copy-deletion procedures | Control retention, legal exceptions, destroy/lock backup access, and record execution |

### 7.1. Masking Does Not Replace Authorization

For example, a customer support UI only needs to confirm the last four digits of a phone number for verification:

~~~text
Original phone number (stored only with basis): 0901234567
Displayed to support agent:                   ******4567
Activity log entry:                           customer_ref=usr_83a...
~~~

UI masking reduces exposure during display, yet underlying data still requires authorization across APIs, databases, and export tools. If the API returns the full phone number and the frontend masks it, a viewer can still read the full number in the network response. Reduce data right at the returning source whenever a role does not need full values.

Distinctions:

- **Masking:** hiding part or all of a value on display.
- **Pseudonymization:** replacing identifiers with codes linkable via a key or mapping table; still potentially personal-related data.
- **True anonymization:** processing so re-identification is no longer feasible by reasonable means in context; must evaluate inference risk and linkable data.
- **Encryption:** protecting confidentiality at rest/in transit with appropriate keys; decrypted data still requires access and lifecycle policies.

### 7.2. Purpose-Based Minimization

Before collecting, ask: which specific action does this field support; can it be computed from less sensitive data; must it be kept long-term; must it be sent to third parties?

For instance, an order-trend report only needs order counts by day and product group. Do not send names, phone numbers, and addresses to analytics merely to compute totals. If group sizes are too small and allow inferring individuals, merge groups or apply other risk-reduction measures before publishing.

**Principle:** for data unnecessary for a valid purpose, even strong encryption provides no justification for continuing collection.

### 7.3. Retention, Deletion, and Copies

Retention durations must stem from actual purposes and obligations, not solely from tiers T0–T3. T3 data does not automatically have the shortest retention; some records must be kept under obligations, yet purposes and access rights must remain restricted during that window.

Upon expiration:

1. Stop using the data for the ended purpose.
2. Delete or handle per valid retention rules in primary stores, caches, export files, analytics systems, and managed data recipients.
3. For backups where single-record deletion is impractical, define expiration/rotation cycles, restrict restores, and ensure deletion requests re-apply after restores if needed.
4. Record outcomes or exception rationales; never let restored copies accidentally resurrect data past its deletion deadline.

**Do not bring T2/T3 production data into dev/test environments** via routine copy operations. Use mock, synthetic, or processed data assessed for re-identification; if real data is unavoidable, apply commensurate controls and obtain proper sign-off.

## 8. Storing Policies in Inspectable Form

Below is an illustrative configuration example for a data asset. This is **not** a lesson-metadata YAML file; field names, labels, and retention values must be defined and approved by the organization.

~~~yaml
asset: orders.delivery_profiles
owner: delivery-operations
purpose:
  - fulfill_customer_delivery
data_subjects: customers
fields:
  - customer_reference
  - recipient_name
  - recipient_phone
  - shipping_address
impact:
  confidentiality: T3
  integrity: T3
  availability: T2
classification: T3
rationale:
  - large_scale_personal_contact_data
  - incorrect_address_can_cause_misdelivery
handling:
  approved_roles:
    - delivery_service
    - authorized_support
  export: approval_required
  display: minimum_fields_for_task
  logs: reference_ids_only
  test_data: synthetic
  encryption: required
  sharing: approved_delivery_partners_only
retention:
  rule: "Per approved business window and obligations"
  deletion_scope:
    - primary_store
    - exports
    - caches
    - downstream_processors
    - backups_on_defined_rotation
review:
  on_change:
    - purpose
    - record_volume
    - sharing_scope
    - fields
  owner_approval: required
~~~

A real system can map this configuration into a data catalog, access policies, export controls, log filters, and deletion jobs. Policy definitions must carry versions, effective dates, and accountable owners; **declaring YAML alone does not ensure controls are enforced**.

For systems with multiple labels, avoid labeling solely at the database level if fields vary sharply in sensitivity. Combine field-level, table-level, and export-level labels to serve specific usage permissions.

## 9. Assessment Practice Scenarios

### Scenario A — Is Aggregated Data Truly Public?

The marketing team wants to share order counts by district and age bracket. One district has only a single buyer in the selected age bracket. Even without names or emails in the table, outsiders could combine public information to infer the buyer.

**Analysis:** evaluate C based on re-identification potential; check counts per group, auxiliary data, and recipients; merge groups or suppress risky cells. After transformation, re-evaluate the **output dataset** before allowing public release.

### Scenario B — A Small Change Causing Major Impact

An exchange-rate table used to compute payment totals contains no personal data. If someone modifies the exchange rate, thousands of transactions could be miscalculated.

**Analysis:** C may be low, I is very high, and A depends on continuity requirements. Even if the data is publicly readable, write permissions must be controlled, approved, reconciled against sources, and reversible.

### Scenario C — Does a Backup Carry a Lower Label?

A backup of the customer profile store is encrypted and located at another storage provider.

**Analysis:** encryption lowers exploitation likelihood under certain incidents, yet the backup still holds the same content and scale as the source. Maintain the commensurate impact level and protect keys, download permissions, storage locations, deletion schedules, and restore procedures. If restored to test, reapply commensurate requirements.

### Scenario D — Are Error Logs Harmless?

A developer adds full-request logging whenever an API returns an error. Requests occasionally carry addresses, phone numbers, or session tokens.

**Analysis:** new logs can become a T2/T3 data store or create an entry path into the system. Fix the logging source to filter or drop fields, restrict access to existing logs, determine the scope of mistakenly logged data, and handle per incident procedures.

## 10. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Appropriate Practice |
|---|---|---|
| Assigning tiers by field name alone | Ignores scale, linkability, and purpose | Evaluate the asset in real usage context |
| Equating "public" with "needs no protection" | Overlooks integrity/availability impacts | Record C, I, and A separately; separate read from edit permissions |
| Using risk probability to lower impact tier | Obscures consequences when safeguards fail | Classify consequences first; evaluate likelihood and control effectiveness afterward |
| Assuming encryption or masking makes data harmless | Source data, keys, and access paths still exist | Control storage, decryption, display, APIs, and exports |
| Failing to classify logs, export files, and backups | Leaks via lightly monitored copies | Bring all copies and derived flows into inventory |
| Keeping data indefinitely because "it is stored securely" | Increases exposure scale and duration | Set limits based on purpose and obligations; verify deletion |
| Copying real data to test | Expands access unnecessarily | Use mock data; govern exceptions using real data |
| Labeling once and leaving it untouched | Labels fail to reflect new uses | Review on change events and periodically |
| Marking everything highest tier without explanation | Hinders prioritizing protection and blocks valid use | Define consequence criteria, state rationale, and handle by impact dimension |

## 11. Completion Criteria for a Classification Decision

A classification decision is **sufficiently justified for implementation** when others can answer these questions without guessing:

- Which asset is classified, and does it include related copies and data flows?
- Who or which operations suffer impact if data is exposed, corrupted, or unavailable?
- Why were C, I, and A assigned those levels; what facts and assumptions were used?
- Are there mandatory requirements setting a higher baseline protection level?
- Which fields genuinely need to be collected, displayed, shared, and retained for the purpose?
- What safeguards apply at APIs, storage, export permissions, logs, backups, tests, and deletion workflows?
- Who approves, when must it be re-reviewed, and how do we verify the policy is enforced?

Verification can use concrete checks: support accounts view only masked phone numbers; APIs return no extraneous fields; logs contain no tokens; export files retain appropriate labels and access scope; backups expire on approved schedules; data past deletion deadlines does not reappear after restores.

## 12. Knowledge Self-Check

**Question 1.** A guide published to all customers could cause users to perform data-losing actions if altered. Should overall impact be rated low simply because the guide is public?

**Hint:** No. C may be low, yet I can be high. Public read rights do not imply public edit rights.

**Question 2.** Is a dataset containing customer IDs instead of names automatically considered anonymous and safe for test environments?

**Hint:** Not necessarily. Account for mapping tables, auxiliary data, linkability, and identification context; prefer mock data.

**Question 3.** A T3 datastore is encrypted at rest—can its label be changed to T1?

**Hint:** Not solely because of encryption. Labels reflect potential consequences; encryption is a risk-reducing control that does not erase the content's sensitivity.

**Question 4.** If an aggregate report can no longer identify customers and is approved for public release, does integrity still matter?

**Hint:** Yes. The report still needs protection against misleading tampering, even when everyone may read it.

**Question 5.** When adding a feature to share data with a shipping partner, what assessments must be updated?

**Hint:** Sharing purpose and scope, recipient, required fields, linkability, C/I/A, contractual duties, access controls, retention, and deletion capability at the recipient side.

---

**Takeaway:** Impact-based classification requires describing **consequences in context** and keeping confidentiality, integrity, and availability distinct. Selected labels must drive concrete decisions to collect less, stay purpose-bound, limit recipients, protect copies, retain for bounded periods, and delete across the right scope. A label has value only when backed by rationale, an accountable owner, and a re-review mechanism.
