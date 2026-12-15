# Data Pseudonymization

## Learning Objectives

After this lesson, learners can:

- Explain **pseudonymization** and its role in **access minimization**: reducing the number of people, systems, and environments exposed to direct identifiers while preserving necessary processing capabilities.
- Distinguish **pseudonymization**, **anonymization**, masking, encryption, hashing, HMAC, tokenization, data aggregation, and synthetic test data; never treat renaming or hashing a field as proof of anonymization.
- Identify **subjects requiring pseudonymization, linkability scope, processing purpose, identifier sources, and auxiliary data enabling re-identification** before selecting a technique.
- Design architectures separating **identity stores**, **pseudonym issuance services**, **mappings/secret keys**, **downstream datasets**, and **authorized re-identification workflows**.
- Evaluate residual risks: cross-purpose linking, dictionary attacks, inference from rare attributes, multi-source joins, mapping table exposure, key leaks, and plaintext in logs or exports.
- Design rollout processes across APIs, analytics, events, BI, partners, logs, backups, and staging/testing with least privilege, retention, deletion, and lifecycle verification.
- Build tests and evidence demonstrating **no original identifiers leak into paths requiring only pseudonyms**, while preserving legitimately needed identity access.

## 1. What Is Data Pseudonymization?

**Pseudonymization** is the processing of data in such a manner that information about an individual **can no longer be attributed directly to that person without the use of additional information**. Additional information—such as **mapping tables**, **secret keys**, or **cross-reference records**—must be kept separate and protected by appropriate technical and organizational measures.

For example, a sales system holds:

```text
customer_id = CUST-000157
email       = sample@example.invalid
phone       = 0900000000
order_id    = ORD-TEST-0042
```

An analytics system only needs to know **which orders and events belong to the same person within an analytical scope**, without needing email or phone. Instead of supplying the full customer record, the system can assign a code:

```text
analysis_subject_id = ANA-P9X4M2Q7
event_name          = checkout_completed
event_date          = 2026-11-30
```

In this example, `ANA-P9X4M2Q7` is a synthetic pseudonym. If an authorized service holds the mapping `CUST-000157 ↔ ANA-P9X4M2Q7`, the analytics dataset **remains linkable to a real person through additional information**. Removing emails or names from a dataset **does not turn the data into anonymous data**.

The term "pseudonymize" in this lesson refers to a **controlled architectural design**, not merely changing values in one column while ignoring where originals live.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this topic sits under the **Access Minimization** chapter because its core goal is **ensuring people or services receive only the exact level of identifying information needed for their work**. Implementation must tie into inventory, classification, purpose, masking, sharing limits, retention, deletion, and protecting logs/copies/tests.

> **Principle:** Use pseudonyms to reduce exposure to direct identifiers, while continuing to govern data linkable to individuals under applicable policies and obligations.

### 1.1. A Pseudonym Is Not a New Person

A pseudonym is a representative code scoped by design. If one individual shares the same pseudonym across multiple systems, observers can stitch together activity sequences. If each purpose uses a different pseudonym, cross-linking becomes harder, though legitimate join tasks must also be redesigned carefully.

Do not assume "one person = one company-wide pseudonym" is a good default. Choose the minimum scope satisfying the purpose.

### 1.2. Renaming Fields Is Not Pseudonymization

For instance, renaming `email` to `contact_ref` while keeping the email value **does not** make data less identifying. Likewise, an internal `customer_id` still links directly to profiles if all analytics staff can query the customers table.

Pseudonymization requires evaluating **how data can be traced back to individuals and how additional information is separated and protected**, not merely inspecting string formatting.

## 2. Why Is Pseudonymization an Access Minimization Measure?

In data systems, many functions require **continuity or event linkability** without needing to **know who the person is**.

Examples:

- Measuring weekly user retention requires connecting sessions belonging to the same subject over a timeframe.
- Analyzing application stability requires tracking errors per session or device over a short window.
- Building cohorts requires knowing one code belongs to the same group across multiple events.
- Testing pipeline correctness requires synthetic linked records rather than real customer details.
- Aggregate reports may only need counts; in that case, **per-person pseudonyms are unnecessary**.

Pseudonymization fits when **linking data carries legitimate business value**, whereas providing names, emails, phones, addresses, or easily queried account IDs is excessive.

### 2.1. Before and After Access Control

| Task | Over-privileged design | Access-minimized design |
|---|---|---|
| Count returning users | Analysts read `customer_id`, email, and full profile | Analysts read purpose-scoped pseudonyms and minimal events |
| Investigate session error | Logs hold phone, email, and request body | Logs hold protected request/trace references; look up source only when authorized |
| Funnel analytics | Warehouse receives `SELECT *` from orders | Analytics store receives subject pseudonym, step, needed timestamp, and status code |
| Test pipeline | Copy production dump to staging | Synthetic data or verified transformed subset with separate scope/TTL |
| Send to partner | Recipient gets company-wide customer ID | Minimal payload or partner-scoped ID; linkable only when purpose demands |
| Order count reports | Every row includes customer ID | Aggregated by period/group; no pseudonym needed if per-person tracking is unneeded |

**Removing identifiers does not automatically shrink column or row counts.** A dataset can still collect excessive behavioral, location, or sensitive note data even after replacing `email` with a token. Therefore pseudonymization must accompany **minimization of fields, granularity, purposes, recipients, and retention**.

### 2.2. Pseudonymization Is Not the Answer for Every Case

If a report only needs monthly total orders, it is better to **aggregate and transmit no individual-level data**. If a delivery worker needs a phone number to deliver an order, supplying only a pseudonym fails the task; instead, restrict access to **active orders, exact timing, and services permitted to view real numbers**.

The right question is "Who truly needs individual identity to do which job?" rather than "How do we turn every identifier into a token?"

## 3. Distinguishing Pseudonymization from Other Techniques

| Technique | What changes? | Residual identification/linkability | Limitations to remember |
|---|---|---|---|
| **Pseudonymization** | Separates identifiers from processing data via governed codes/keys/mappings | Usually still re-identifiable with extra info; can link events | Not automatically anonymous or exempt from controls |
| **Anonymization** | Processed so reasonable identification is no longer possible in context | Must assess re-identification risk from combined sources and reasonable means | Cannot be declared simply by dropping an ID column |
| **Masking** | Hides part/all of a value during display or transfer | Source and other copies may remain complete | UI masking does not mask APIs or databases |
| **Encryption** | Protects data with keys and cryptography | Decryptable by parties holding permissions/keys | Does not automatically restrict app privileges after decryption |
| **Unkeyed hashing** | Maps input to digest value | Vulnerable to matching, brute-force/dictionary attacks, and joins on guessable inputs | Hashing emails/phones is not anonymous by default |
| **HMAC/keyed transform** | Generates deterministic codes with a secret key per rules | Linkable within scope; risk if key or other sources leak | Requires key management and scoping |
| **Random tokenization** | Replaces value with random code mapped in separate vault | Recoverable via vault; stable tokens still allow tracking | Depends on vault security, lookup rights, and lifecycle |
| **Aggregation** | Keeps only group-level metrics | Reduces individual visibility, yet small groups leak | Must evaluate group counts and combined dimensions |
| **Synthetic data** | Generates artificial data matching test scenarios | Can avoid real individuals if properly generated and checked | Synthetic generators trained on production still require memorization/leak checks |

### 3.1. Hashing Emails Is Not Enough

For example, taking `SHA-256(email)` and emitting it in every event. An email can be guessed from common email lists or known sources and matched against the hash. Stable hashes also enable stitching behavior across datasets.

Therefore:

- Never treat **unkeyed hashes of guessable identifiers** as safe by default.
- Never push the same email hash to every service just for convenient joins.
- Never treat adding a **single public shared salt** as solving all dictionary attack risks.
- When deterministic pseudonyms are needed, evaluate **approved keyed functions** or vaulted tokenization with explicit key scoping and controls.

A stable HMAC still carries linking risks and **does not create anonymity**.

### 3.2. Encryption and Pseudonymization Can Combine

Encrypting phone numbers at rest protects the storage layer, yet if BI teams hold decryption rights for all phone numbers, **the goal of reducing identifiability in BI fails**. Adding purpose-scoped pseudonyms and restricting decryption privileges can help.

Conversely, a random token stored in a warehouse avoids carrying real phone numbers, yet **the mapping store and reverse lookup paths** still require encryption, access control, monitoring, and retention.

### 3.3. Even Without a Mapping Table, Data May Not Be Anonymous

A dataset containing location histories or unique behavioral sequences can suffice to link back to real people when combined with external information. You cannot conclude "no mapping table means no personal data remains."

Evaluate **remaining attributes, linkable external sources, and join impacts**, even when identifiers were generated with strong cryptography.

## 4. Threat Model: Who and What Does Pseudonymization Protect Against?

Before building a pseudonym service, identify the risk scenarios to mitigate:

1. Analysts authorized to read datasets **do not need to know identities**.
2. Partners receiving event subsets **must not join data for other purposes**.
3. Log operators troubleshooting errors **should not read contact information**.
4. Accidental accessors to a data lake cannot find the mapping table in the same store.
5. A consumer holding a pseudonym cannot query an API for identifying info without authorization.
6. Infrastructure administrators do not automatically have rights to look up every user.
7. If tokens/vaults/keys leak, the organization can contain, revoke/rotate, and investigate impact.

### 4.1. Threat Actors and Capabilities

| Scenario | Data adversary can see | Residual risk | Controls to combine |
|---|---|---|---|
| Internal analyst | Pseudonym + events | Behavioral profiles, rare traits, join capability | Purpose scope, field reduction, access control, auditing |
| External recipient | Partner-scoped tokens | Cross-linking if tokens are shared | Per-recipient tokens, contracts, transfer controls |
| Unauthorized log reader | Request/trace refs | Joining to profiles if holding other sources/rights | No raw IDs in logs, protect indexes, TTLs |
| Unauthorized vault reader | Raw ↔ pseudonym mapping | Direct re-identification | Separation, strict IAM, monitoring, encryption |
| Secret key holder | Ability to compute/match tokens | Matching codes from candidate lists | KMS/HSM, least privilege, audits, rotation |
| Holder of multiple datasets | Pseudonyms and quasi-identifiers | Joins, clustering, identity inference | Coarsen precision, limit sources, linkability assessments |
| Abused application service | Allowed to call detokenize | Reading outside business scope | Object/purpose authorization, rate limits, auditing |

**Adversaries may be users authorized to read data for one function who misuse it outside purpose.** Thus pseudonymization is not purely cryptography; control **authorization, reverse-lookup authority, and data returned after lookup**.

### 4.2. Modeling Identifiability

Evaluate at least:

- **Direct identifiers:** name, email, phone, account, ID document number, address.
- **Indirect identifiers:** user/session/device ID, IP, linkable order code, trace reference.
- **Quasi-identifiers:** age, small geographic area, activity schedule, exact timestamps, rare attributes.
- **Inferred data:** behavioral scores, interest segments, predictions, or location histories.
- **Auxiliary sources:** customer tables, partner files, public data, caches, logs, exports.
- **Effective join rights:** who can access multiple sources, run queries, or invoke decryption services.

Strong random tokens prevent guessing directly from the code, yet do not prevent **distinctive behavioral patterns inside the same dataset** from revealing identity.

## 5. Choosing the Right Pseudonym Form

### 5.1. Random Tokens with Mappings

Each subject receives an unpredictable random code within a scope; a vault stores the mapping.

Example:

```text
purpose             = checkout-analytics
scope               = app-v1
real_subject_ref    = CUST-000157
pseudonym           = AN-CQ82Y6K9
mapping_repository  = identity-mapping-vault
```

Advantages: codes reveal nothing about emails/phones directly and decouple from source systems; suitable when controlled reverse lookup is required. Limitations: the vault is sensitive, requiring backup/recovery, uniqueness, access controls, versioning, TTLs, lifecycle, and lookup audits.

**Never generate sequential tokens** if observers can infer user counts or enumerate endpoints. Codes need randomness/unpredictability suited to the threat model and generated by approved mechanisms.

### 5.2. Deterministic Tokens via Keyed Functions

Some pipelines need consistent pseudonyms for the same subject without calling a vault on every event. An approved keyed transformation—such as **HMAC** within an appropriate namespace/scoping—can be considered.

Conceptual example:

```text
pseudonym =
    Encode(
      HMAC(approved_secret_for_purpose,
           canonical_subject_reference)
    )
```

This is an **illustrative formula**, not complete production guidance. Implementations must address input canonicalization, key versioning, key scoping, output length, encoding format, tenant/purpose separation, and key-exposure risks.

Advantages: avoids requiring a full mapping table to produce consistent codes; convenient for joins within one scope. Limitations: reusing the same secret or pseudonym across purposes creates **unnecessary linkability**; secret leaks enable candidate matching; rotation changes codes and breaks historical joins.

### 5.3. Session- or Time-Bounded Pseudonyms

If behavior only needs linking within one session, **session-scoped pseudonyms** carry lower risk than codes stable for months. For weekly analytics, period-scoped codes can fit.

Trade-offs:

- Narrower scope → less long-term linking, yet limits retention/cohort analysis.
- Broader scope → easier joins, yet builds more detailed profiles.
- Frequent rotation → mapping churn and migration costs.
- Per-tenant tokens → prevents linking customers across tenants, requiring clean namespace governance.

There is no "tokens must always rotate daily" rule fitting every use case. Bind scope and duration to the **approved purpose**.

### 5.4. Format-Preserving Transformations

Some legacy systems require specifically formatted codes. Format-preserving techniques or encryption require careful review of **value space, guessability, length/frequency leakage, and decryption constraints**. Never tweak part of a phone number yourself and treat it as a safe pseudonym.

Use libraries and mechanisms reviewed by Security/Architecture rather than homegrown schemes like "adding a fixed offset to customer ID."

## 6. Scoping Rules: Link Only as Much as Needed

A stable pseudonym makes a subject's events easy to connect. This is both its benefit and a **source of profiling risk**.

### 6.1. Scope Matrix by Purpose

| Purpose | Required linkability | Pseudonym scope to evaluate |
|---|---|---|
| Count sessions with errors per release | Per-person linking likely unneeded | Aggregate/metrics, no pseudonym needed |
| Track errors within one session | Events belonging to same session | Session-scoped |
| Measure checkout funnel in a period | Link steps of a session or order | Per-session/order, matching duration |
| Weekly returning-user frequency | Link behavior within approved window | Period/purpose-scoped pseudonym, bounded retention |
| Fulfill customer order | Identify specific recipient | Do not substitute pseudonyms for required business data; enforce access control |
| Customer support on request | Look up exact case/order in scope | Verified request-based reverse lookup workflow |
| Share measurement data with partner | Link events in agreed scope | Partner-scoped pseudonym, minimal fields |
| Pipeline testing | Create fake data relationships | Synthetic subjects; no real people's pseudonyms needed |

### 6.2. Do Not Use One Global Pseudonym Across All Systems

A `global_subject_hash` attached to events, support tickets, payments, devices, and partners becomes a **super-identifier**: from one code, holders of multiple datasets can assemble highly detailed profiles.

Instead, use **purpose-scoped/recipient-scoped identifiers** when purposes do not need cross-joins, protect any service capable of bridging scopes, and document who may access them.

### 6.3. When Cross-Joining Is Genuinely Needed

Occasionally a valid business need requires joining data across two scopes. Do not "solve" this by issuing one shared pseudonym to every recipient.

Use an **authorized joining service** that accepts approved requests, returns only **needed objects/results**, minimizes fields, and logs evidence. This can run via mappings or scope-resolving workflows depending on architecture.

Define **specific purpose, authorized recipient, needed keys/mappings, duration, and impact of faulty joins**, especially when inferred data or sensitive attributes are involved.

## 7. Architecture Separating Identity, Mappings, and Processing Datasets

An illustrative architecture:

```mermaid
flowchart TD
    U[User / Customer] --> A[Business Application]
    A --> I[(Identity / Order DB)]
    A --> T[Tokenization / Pseudonym Service]
    T --> V[(Mapping Vault / Key Service)]
    T -->|Scoped pseudonym| E[Event Projection]
    E --> Q[(Queue)]
    Q --> W[(Analytics Warehouse)]
    W --> D[Aggregated Dashboard]
    H[Authorized Business Workflow] -->|Authenticated + purpose request| T
    T -->|Reverse lookup when permitted| V
    T -->|Bounded result| H
    A --> L[(Minimal metadata logs)]
    W --> B[(Policy-governed Backup / Archive)]
    W --> X[Export to approved recipient]
```

This diagram is **conceptual**. In practice, tokens can be generated in backends, data pipelines, or controlled tokenization services. What must be demonstrated:

- Downstream datasets **do not receive original identifiers by default**.
- Mappings/keys are **separated and privilege-restricted** from pseudonymized datasets.
- Reverse-lookup workflows enforce **authentication and object/purpose authorization**.
- Copies, logs, backups, BI, and vendors are **inventoried**.
- Pseudonyms, mapping tables, and technical IDs are **not treated as public data by default**.

### 7.1. Where Plaintext Lives vs. Where Only Pseudonyms Live

| Storage/Processing location | Data types to consider | Principle |
|---|---|---|
| Order/Identity DB | Identifiers and business data needed for orders | Business-scoped permissions, proper encryption, retention |
| Mapping Vault | Original identifier ↔ pseudonym link | Strong protection, separate IAM, auditing, TTL, controlled restores |
| Analytics events | Pseudonym + fields needed for purpose | Avoid raw IDs, free text, unneeded granular locations |
| Analytics Warehouse | Pseudonyms and derived event sets | Restrict joins, enforce scope/retention, block out-of-purpose exports |
| Logs/Traces | Request IDs, error categories, status | Avoid raw identifiers as well as unneeded mapping codes/keys/secrets |
| Aggregated Dashboards | Group-level metrics | Check small groups, drill-downs, exports |
| Third parties | Fields and codes per approved recipient | Never transfer global IDs or reverse-lookup rights automatically |
| Backup/Archive | Data copies and potentially mappings | Separate permissions, retention, post-restore recovery and deletion |
| Staging/Test | Synthetic relational data | Prefer synthetic data; never copy production vault |

### 7.2. The Mapping Vault Is Not an Ordinary Broad-Access Table

If every analyst can read both `customer_identity` and `analytics_pseudonym_mapping`, swapping IDs in the warehouse **fails to separate additional information** from dataset readers.

Implement **system separation or sufficiently strict permission boundaries and controls per the threat model**, alongside encryption/key management, auditing, and access reviews. Physical separation can increase protection, though no single topology fits every organization.

### 7.3. Avoid Turning the Mapping Service into a Bulk Identity Lookup Tool

Even when the mapping store is separate, an endpoint `GET /identity/{token}` lacking purpose and scope checks opens the door to re-identifying the entire dataset.

Design APIs around **approved business operations**, verifying the subject/request/order, returning only needed fields, and bounding query scope. Add approvals, quotas, anomaly monitoring, and dual-control checks for sensitive lookups depending on risk.

## 8. Conditional Access Control and Re-Identification

**Re-identification/detokenization** is using additional information to recover the individual or original identifier. It can be necessary for legitimate tasks, yet is a **high-risk point**.

### 8.1. Privileges That Should Be Separated

| Sample privilege | Purpose | Does not equate to |
|---|---|---|
| `issue_pseudonym` | Create codes within permitted scope | Permission to read all original records |
| `read_pseudonymized_data` | Read identifier-replaced datasets | Permission to view mappings or contact details |
| `resolve_pseudonym` | Look up original identifier per approved workflow | Permission for bulk or out-of-purpose lookups |
| `manage_mapping_keys` | Manage keys/vault | Permission to read customer contents for other tasks |
| `export_dataset` | Export data within scope and purpose | Permission to export all pseudonyms with full attributes |
| `change_scope_or_policy` | Modify scope/retention configs | Permission to downgrade classification without review |
| `view_audit_metadata` | Inspect who used the service and when | Permission to read all plaintext or secrets |

### 8.2. Reverse-Lookup Workflow

Suppose a Support Agent must locate an order mentioned in an error report:

1. Verify employee identity and support permissions.
2. Verify the request/order falls within **permitted scope** with a valid business reason.
3. If the workflow permits, send the reference through an authorized service; never download mapping tables locally.
4. Service checks purpose, object, scope, data state, and policy.
5. Return only **needed identifiers or fields**, potentially still masked by role.
6. Write audit metadata: who, action, asset, reason, outcome, timestamp; **never log unneeded raw identifiers, secret tokens, or payloads**.

Not every operation requires manual human approval. Low-risk workflows can be automated with clear policies and testing. What matters is **never bypassing checks because a token is "just a technical code."**

### 8.3. Pseudonyms Also Require Authorization

A pseudonym ID is not a credential and should not prove account ownership or data read rights.

For example, a user passing `ANA-P9X4M2Q7` in a URL **does not earn permission to view datasets under that token**. Enforce authorization by actor, object, tenant, and purpose just like any other resource identifier.

## 9. Managing Mappings, Keys, and Versions

### 9.1. What Metadata Does a Mapping Need?

A mapping record can include:

- `scope_id`, `purpose_id`, `tenant_id` where appropriate.
- `pseudonym` and protected reference to the source identifier.
- `created_at`, `expires_at`, or retention reference.
- `key_version` / `tokenization_version` if technically needed.
- `owner`, issuing source, status, and necessary change history.
- Recovery/reverse-lookup rules, exceptions, and audit reference.

**Avoid stuffing emails, phones, addresses, and behavioral histories into the mapping vault** when the task only needs to link one code to a subject reference. Vaults should hold **minimal additional information**.

### 9.2. Example YAML Policy Profile

```yaml
policy_id: pseudonymization-checkout-analytics
policy_version: 1
status: design_example

source_asset: identity.customer
target_asset: analytics.checkout_events
purpose_id: P-CHECKOUT-FUNNEL
scope:
  type: purpose_and_period
  tenant_boundary: enforce
  period_reference: approved-analytics-window

input_identifier:
  field: customer_ref
  category: indirect_personal_identifier
output_identifier:
  field: analysis_subject_ref
  semantics: pseudonym_not_anonymous

mechanism:
  strategy: random_token_vault
  token_generator: approved_secure_random
  uniqueness: within_scope
  mapping_repository: restricted-mapping-vault
  mapping_access_policy: approved-reidentification-workflow

access:
  analytics_read: no_mapping_access
  mapping_read: restricted_service_only
  detokenization: explicit_business_purpose_check
  bulk_export_of_mapping: prohibited_by_default

data_minimization:
  excluded_from_analytics:
    - email
    - recipient_phone
    - delivery_address
    - raw_search_query
    - auth_headers
  downstream_fields_allowlist:
    - analysis_subject_ref
    - event_name
    - event_date
    - app_version
    - outcome

lifecycle:
  source_retention: referenced_source_policy
  pseudonym_retention: approved_analytics_window
  mapping_retention: restricted_mapping_lifecycle
  deletion_workflow: subject-data-deletion-and-reconciliation
  backup_restore_review: required

verification_state: pending_end_to_end_test
review_triggers:
  - new_purpose
  - new_recipient
  - new_identity_field
  - join_scope_change
  - key_or_mapping_change
  - retention_change
```

This is **illustrative metadata**, not an automatically enforced production config. Values such as `restricted-mapping-vault` and `approved_analytics_window` are references that must map to real systems and decisions.

### 9.3. Key Management for HMAC or Keyed Mechanisms

If using a keyed transformation:

- Generate and store keys via **approved key management mechanisms**; never hardcode secrets in source or sample files.
- Restrict permission to call token-generation functions by scope/purpose/tenant.
- Keep keys, sensitive inputs, and accessible tokens out of logs.
- Design versioning, rotation, and migration for key changes.
- Assess key-compromise incidents: matching scope, affected data, and consumers.
- Ensure data restores can recover keys compatibly with active retention and obligations.

Changing secrets can cause **all deterministic tokens to change**, breaking historical joins. Never assume rotation has zero analytical impact; plan controlled operations and rollbacks.

### 9.4. Do Not Use Tokens to Mask Missing Access Controls

Even well-protected tokens leave high profiling and linking risks if any employee can pull **token lists + detailed behavior**. Key security and access minimization must pair with **dataset read permissions, join limits, export controls, and retention**.

## 10. Designing Data Flows for Pseudonymization

### 10.1. Separating Business Flows and Analytics Flows

An order may require plaintext for delivery while downstream analytics only need minimal events:

```mermaid
flowchart LR
    U[Checkout User] --> A[Order API]
    A --> O[(Order DB: business data)]
    A --> S[Pseudonym Service]
    S --> V[(Mapping Vault)]
    S -->|analysis_subject_ref| E[Event Projection]
    E -->|Schema allowlist| Q[(Event Queue)]
    Q --> W[(Analytics Warehouse)]
    W --> D[Aggregated Dashboard]
    O --> B[Authorized Shipping Worker]
    B --> P[Carrier: minimal fields]
    A --> L[(Operational Log: request ref + code)]
```

Delivery workflows **do not use pseudonyms to hide phone numbers from the exact party that must place the call**, yet can limit who sees that number. Analytics does not need phone numbers in events either.

### 10.2. Contract for Pseudonymized Events

```json
{
  "event_name": "checkout_completed",
  "schema_version": 2,
  "analysis_subject_ref": "ANA-P9X4M2Q7",
  "event_date": "2026-11-30",
  "app_version": "2.5.0",
  "outcome": "success"
}
```

Values are synthetic. This event carries no email, address, phone, card number, raw request, full URL, or mapping table. Even so:

- `analysis_subject_ref` remains linkable across events within scope.
- `event_date` and other attributes can still create distinctive footprints when combined.
- Restrict permissions and retention per purpose.
- `schema_version` requires review when adding fields or changing token generation.

### 10.3. Routing Pseudonyms Across Consumers

Producers/collectors should enforce field allowlists and scope. Verify:

- Which consumers receive pseudonyms, and which actually need them?
- Is the same pseudonym synced to another purpose or partner?
- Do queue retries and DLQs store raw source data prior to tokenization?
- Can the data warehouse join back to the Order DB via `order_ref` or another path?
- Do analytics SDKs auto-collect emails/IPs/device IDs outside the event contract?
- When exporting CSVs, does the pseudonym become a universal key joinable with external sources?

**Replacing `customer_id` with `analysis_subject_ref` is insufficient if the dataset retains order codes, full URLs, or attributes enabling reverse joins.**

## 11. Java/Spring Boot Example: Using a Pseudonymization Service

To avoid ad-hoc cryptography inside business services, define an interface for a **controlled tokenization service**.

### 11.1. Illustrative Interface and DTO

```java
// Illustrative interface: implementation requires IAM, scope,
// auditing, key/mapping lifecycle, and error handling.
public interface PseudonymizationService {
    String issuePseudonym(
        String sourceSubjectRef,
        String purposeId,
        String tenantId
    );
}

public record AnalyticsCheckoutEvent(
    String eventName,
    int schemaVersion,
    String analysisSubjectRef,
    String eventDate,
    String appVersion,
    String outcome
) {}
```

### 11.2. Producer Does Not Pass Raw Objects

```java
public AnalyticsCheckoutEvent toAnalyticsEvent(
        CheckoutCompletedEvent source,
        PseudonymizationService pseudonymizationService) {

    String scopedRef = pseudonymizationService.issuePseudonym(
        source.customerRef(),
        "P-CHECKOUT-FUNNEL",
        source.tenantRef()
    );

    return new AnalyticsCheckoutEvent(
        "checkout_completed",
        2,
        scopedRef,
        source.completedDate().toString(),
        source.appVersion(),
        "success"
    );
}
```

This is **architectural** code, not a complete security implementation. `source.customerRef()` must still be protected and **never enter logs, events, or exception messages**. The pseudonymization service must enforce caller permissions, scope, tenant isolation, input canonicalization, mapping lifecycle, and error/timeout handling.

If the token service fails, **never fall back to email, original customer ID, or unkeyed hashes** just to "keep analytics running." Explicitly decide whether to drop the event, retry safely, or halt the pipeline per policy and operational needs.

### 11.3. SQL: Selecting Only Needed Fields

Instead of:

```sql
-- Avoid: pulling full customer records into the analytics zone.
SELECT *
FROM customer_orders;
```

Use a projection from an **appropriately pseudonymized source**:

```sql
-- Illustrative table/schema; pseudonyms already generated per approved scope.
SELECT
    analysis_subject_ref,
    event_date,
    app_version,
    outcome
FROM analytics_checkout_events
WHERE event_date >= :approved_start
  AND event_date < :approved_end;
```

Do not generate pseudonyms inside SQL using an unkeyed hash over emails and treat data as protected. Furthermore, **SQL projections alone do not control all copies**: query caches, result exports, BI downloads, and query logs still need review.

## 12. Re-Identification and Linking Risks to Check

### 12.1. Dictionary and Known-Input Attacks

If pseudonyms derive from unkeyed `hash(email)`, observers can test email lists, compute matching hashes, and correlate them. Keyed deterministic tokens reduce direct guessing while the secret remains secure, yet **do not eliminate linkability or key-compromise risks**.

Check whether the secret is reused across other purposes; identical pseudonyms in multiple places ease profile reconstruction.

### 12.2. Linking Through Remaining Attributes

A nameless dataset may still include:

- Exact location at a rare timestamp.
- Sequences of activities at fixed hours.
- A distinctive order or waybill code known to another party.
- Combinations of age, very small geographic area, and occupation.
- Sensitive inferred attributes attached to a stable pseudonym.

Never assume these fields are harmless merely because none individually contains an email. **Coarsening precision, dropping unneeded fields, bounding timeframes, and assessing joins** are mandatory parts of design.

### 12.3. Small Groups After Aggregation

Aggregating pseudonymized data into single-person groups and displaying metrics still lets viewers infer that individual's behavior. When publishing or widening dashboard access, evaluate **small groups, high dimensionality, drill-downs, and external datasets**.

An aggregate table is not automatically anonymous; protection levels must reflect context and reasonable identifiability.

### 12.4. Pseudonym Becoming a De Facto Primary Identifier

If all support tools, logs, APM, and partners adopt `analysis_subject_ref` as a shared key, it gradually becomes a **primary identifier** for users. Even without directly looking up names, it enables consistent cross-system tracking.

Review **stability, recipients, and usage purposes** of the pseudonym itself, not only mapping table security.

## 13. Pseudonymization and Data Classification

Pseudonymized data can **remain personal data** whenever linkability to a person persists via additional information or other datasets. Internal labeling must reflect content, impact, identifiability, and recipients.

| Asset | Content | Classification/control guidance |
|---|---|---|
| Source Order DB | Name, phone, address, orders | Policy labels for personal/business data; tight access |
| Mapping Vault | Token link to original identifiers/keys | High-sensitivity asset; tightly restrict reverse lookups |
| Analytics events | Pseudonym + behavior/attributes | Assess profiling, linkability, and retention risks |
| Summary reports | Periodic/group metrics | Assess small groups and inference before opening access |
| Error logs | Request/trace refs and error codes | Keep minimal, restrict access if linkable |
| Vendor exports | Pseudonyms or needed payloads | Scope by recipient, purpose, contract, TTL |
| Backup/Archive | Originals or pseudonymized copies | Label per copy content and recovery/lookup path |
| Test fixtures | Synthetic events not tied to real people | Verify provenance; never use "test" label to lower protection |

Labels `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED`, if used, serve strictly as an **illustrative taxonomy**. There is no universal legal rule that pseudonymization always drops data by exactly one sensitivity level.

### 13.1. Labels Do Not Replace Authorization

A dataset labeled `CONFIDENTIAL` and pseudonymized can still be exported out of purpose if APIs fail to verify actor, scope, or recipient. Enforce based on **role, object, purpose, action, and policy state**, not badges alone.

### 13.2. Mappings Are Additional Information Requiring Separate Governance

Mapping records can be more sensitive than individual events because they link an entire behavioral trail to a specific person. This asset must appear in data inventories/data maps with its own **owner, purpose, key/access controls, retention, backups, and deletion path**.

## 14. Distribution to Analytics, Partners, Logs, and Test Data

### 14.1. Analytics and BI

A BI analyst may need to count returning users without seeing names. Datasets should:

- Strip direct identifiers and out-of-purpose fields.
- Use pseudonyms with the minimum scope satisfying analysis.
- Coarsen time/location granularity and drop extra join columns.
- Expose only needed tables/objects; restrict drill-downs.
- Enforce access control, auditing, retention, and export protection.
- Check whether early aggregation can replace per-subject rows.

A BI dataset with long-lived pseudonyms and thousands of individual events still carries major **profiling risk**, especially when combined with other sources.

### 14.2. Sharing with Third Parties

Issuing a partner-specific code reduces the partner's ability to join across other systems, yet **does not automatically make sharing appropriate**. Still verify purpose, processing conditions, field necessity, recipient, safeguards, and contractual responsibilities.

Specifically, never ship global pseudonyms and mapping tables together, or grant vendors out-of-scope reverse lookups. When partners need real delivery details, send **only the minimal fields for delivery**, rather than pseudonymizing in ways that break the workflow.

### 14.3. Logs and Tracing

Pseudonyms can appear in logs to correlate events, yet if logs do not require subject correlation, **do not log pseudonyms either**. Safely generated TTL-bound `request_ref` values can suffice to investigate errors.

Common original-data leak points:

- Exception messages containing raw requests.
- HTTP client/server interceptors logging headers/queries/bodies.
- SQL parameter logging.
- Tracing spans/baggage carrying emails or user IDs.
- Retries, DLQs, and collector error logs.
- APM SDKs auto-capturing attributes/attachments.

Making analytics events pseudonymous while letting the gateway log full URLs or emails in tracing **fails the goal of system-wide identifier minimization**.

### 14.4. Staging and Test

**Prefer synthetic data** matching business relational structures and fake IDs, rather than copying real data and pseudonymizing emails. A pseudonymized production dump can still retain behavioral histories, locations, orders, and rare re-identifying traits.

If transformed production data is approved by exception, assess re-identification risk, block test access to the production vault, and enforce appropriate permissions/retention/cleanup.

### 14.5. Caches, Search Indexes, and Exports

A system may keep plaintext in caches for speed, or store source fields in search indexes. Inventory **every copy**; pseudonymization in the warehouse does not automatically pseudonymize caches, search indexes, downloaded CSVs, or email-shared copies.

## 15. Retention, Data Deletion, and Pseudonymization

### 15.1. Lifecycles of Three Data Categories

There are at least three assets with distinct lifecycles:

1. **Original data** serving business workflows, with its own purpose and retention.
2. **Pseudonymized datasets** serving analytics, with matching timeframe/scope.
3. **Mappings/additional keys** enabling linking or re-identification, with separate policies and permissions.

Do not assume all three share identical retention periods. Nor arbitrarily delete mappings while the system still holds obligations to handle subject requests over the dataset or needs valid recovery/accountability.

### 15.2. Deleting Mappings Is Not Necessarily Deleting All Personal Data

Destroying a mapping may hinder reversing a pseudonym via the main path, yet:

- Datasets may still retain quasi-identifiers or rare behavioral combinations.
- Other tables may hold join codes or copied mappings.
- Backups/exports still hold old mappings.
- Tokens might be recomputable if keys remain.
- Raw operational data still resides in other systems.

Never claim data is anonymous or completely deleted merely by **deleting a mapping row**.

### 15.3. Handling Valid Individual Requests

A reference workflow:

1. Verify request, identity, scope, and applicable conditions/exceptions.
2. From the authorized source system, look up pseudonyms across relevant **purposes/scopes and key versions**.
3. Using the inventory/data map, locate analytics, caches, indexes, events, exports, vendors, backups, and derived assets potentially holding data.
4. Decide whether to delete, rectify, restrict processing, or apply another policy action; govern related derived data as needed.
5. Execute jobs, inspect outcomes, retry failures, and track remaining items.
6. When restoring old snapshots, re-apply deletion/expiration lists before normal service resumes.
7. Retain **necessary metadata evidence** without building a separate table storing excessive sensitive info.

### 15.4. Pseudonymization Does Not Replace Lifecycle Obligations

When a dataset no longer serves its purpose, "keeping it because names were replaced with tokens" causes over-retention. Retention must rest on **purpose, obligations, and necessity**, paired with further minimization or deletion options. Safely aggregated sets may be evaluated separately based on actual identifiability.

## 16. Handling Compromised Mapping or Key Incidents

### 16.1. Common Risks

- Vault granted bulk read privileges to analysts or unneeded services.
- A tokenization endpoint fails to check tenant/purpose.
- HMAC keys embedded in source code or logs.
- Tokens reused across multiple partners.
- Mapping backups restored into broadly accessible environments.
- Pseudonymized datasets include other indirect identifiers making joins trivial.

### 16.2. Response Process

```mermaid
flowchart TD
    F[Detect mapping/key risk] --> C[Contain and protect flow]
    C --> I[Inventory tokens, keys, vault, scope, and consumers]
    I --> A[Assess used privileges and linkability]
    A --> D{Signs of key or mapping leak?}
    D -->|Yes| R[Respond, appropriate revocation/rotation/migration]
    D -->|Unclear/No| V[Verify scope and impact level]
    R --> V
    V --> U[Check datasets, exports, logs, backups, vendors]
    U --> T[Test new policies/IDs and lookup workflows]
    T --> E[Close finding with owner and evidence]
```

Do not assume an external breach occurred solely from a misconfigured permission, yet **investigate actual access feasibility** and assess obligations under applicable regulations. When real secrets face compromise, follow security incident procedures without copying secrets into tickets.

### 16.3. Rotation Can Affect Data Continuity

When deterministic tokens change across key versions or scopes, old and new data may stop joining. Decide:

- Must history be migrated to new codes?
- Should temporary cross-version mappings be protected?
- Are consumers using the code as a primary key?
- Did exports or vendors already receive old codes?
- How will transition mappings be time-bounded?

Do not let restoring analytics functionality create a **permanent global crosswalk** lacking purpose. Crosswalks are sensitive assets requiring separate governance.

## 17. Verifying Pseudonymization: Do Not Test Only Token Format

A test proving only that "email is absent from `subject_ref`" is insufficient. Verify the **entire path**, including authorization, linkability, copies, and lifecycle.

### 17.1. Test Matrix

| Check | Scenario | Expected outcome |
|---|---|---|
| **Scope isolation** | Same subject across two different purposes | Cannot share same pseudonym or join unless policy permits |
| **Tenant isolation** | Same local user ID in two tenants | Subjects never confused and mappings never leaked |
| **Consistency within scope** | Two events for same subject in permitted scope | Generates/resolves identical pseudonym per contract |
| **Token unpredictability** | Outsider observes tokens | No predictable sequences; uses reviewed mechanism |
| **Dictionary risk** | Guessable inputs like emails | Never relies on unkeyed hashes as safe default pseudonyms |
| **Mapping vault ACL** | BI analyst requests reading mappings | Denied and appropriately audited |
| **Detokenization authorization** | Service holds key yet requests out-of-scope record | Denied by business object/purpose |
| **Client spoofing** | Client asserts another purpose/tenant | Backend ignores info outside verified identity/authz |
| **No raw IDs in events** | Checkout event emitted | Excludes name, email, phone, raw customer ID outside allowed fields |
| **SDK/logs/traces** | Errors, timeouts, retries | Never copy raw identifiers or secrets into logs/baggage |
| **Export** | Dashboard-only viewer | No permission to bulk-export pseudonym history |
| **Re-identification assessment** | Dataset holds timestamps/locations/rare traits | Residual linkability reviewed |
| **Key rotation** | Rotate key/token version | Joins/migrations run per plan without widening permissions |
| **Mapping unavailable** | Vault/KMS failure | Never falls back to raw IDs/weak hashes or emits out-of-policy events |
| **Retention/deletion** | Expiration or valid request | Sources, datasets, mappings, and copies handled within scope |
| **Backup restore** | Restore old mapping/dataset snapshot | Permissions and deletion/expiry states re-applied |
| **Staging/test** | Run test pipeline | Requires no production vault/keys or real users |

### 17.2. Do Not Test with Out-of-Scope Real Data

Use **synthetic subjects**, example domains, non-real phone numbers, and synthetic events. Never capture screenshots showing real mappings or place production tokens/keys in reports. When production verification is required, follow **authorized procedures** and store minimal metadata evidence.

### 17.3. Reference Governance Metrics

- Percentage of datasets with direct identifiers reviewed for necessity.
- Percentage of subject-level analytics flows using appropriate scoping.
- Count of assets still using **global pseudonyms** beyond approved purposes.
- Count of consumers holding `resolve_pseudonym` privileges and anomalous usage events.
- Count of raw IDs detected in events, logs, exports, or staging.
- Count of mappings/vaults lacking retention, owners, backups, and deletion paths.
- Pass rate of scope isolation, IAM, and lifecycle tests on current releases.
- Count of open re-identification join findings.

Metrics do not replace **qualitative and contextual reviews**. A pipeline where 100% of events carry pseudonyms can still over-collect attributes or share too broadly.

## 18. End-to-End Example: Analyzing Checkout Behavior and Delivery

### 18.1. Context

An online store has components:

- `Order DB` containing `customer_ref`, email, phone, address, order info.
- `Checkout Service` emitting `checkout_started`, `payment_failed`, and `checkout_completed`.
- `Shipping Service` handling active deliveries and needing contact info.
- `Analytics Warehouse` analyzing weekly checkout success rates.
- `Support Tool` handling customer order inquiries.
- `Log Collector`, `Backup`, `BI Export`, and an analytics partner.

Initial design emitted events containing `customer_ref`, email, IP, session ID, full URL, cart, delivery notes, and exact timestamps. The warehouse could join directly to customer tables; analytics teams could view many unneeded fields.

### 18.2. Defining Purpose and Choosing an Approach

**Reference purpose statement:** "Measure completion rates of checkout steps by app version and identify returning-user patterns within an approved timeframe to improve the purchase flow."

From this purpose:

- If measuring only per-version rates, prefer **aggregates/metrics** without per-person pseudonyms.
- If measuring returning users within a timeframe, **analytics-scoped pseudonyms** may be needed.
- Keep addresses, phone numbers, raw URLs, and private details out of analytics.
- Shipping still views fields needed for **assigned orders**, under separate permissions and purpose.
- Support accesses data only per verified inquiries, with no bulk mapping export privileges.

### 18.3. Before and After Matrix

| Component | Before | After access minimization |
|---|---|---|
| Analytics events | Email, customer ID, full URL, behavior | Minimal events + pseudonym if needed |
| Warehouse | Joinable with customer profiles | No mapping access; restrict joins to identity sources |
| Shipping | Full customer profiles | Only recipient info needed for active orders |
| Support | Arbitrary lookup from analytics codes | Order/customer workflow with verification and permissions |
| Logs/Traces | Raw requests and emails | Request refs, error codes, minimal metadata |
| Vendor analytics | System-wide shared IDs | Dedicated scope or aggregates only as needed |
| Backups | All copies under identical rights | Separated assets/keys/permissions and policy-based retention |
| Staging | Production dump with renamed emails | Synthetic cases, no production vault access |

### 18.4. Object-Level Tokenization Choice

Suppose the design picks random tokens via a vault:

```text
Identity DB:
  customer_ref       = CUST-000157
  contact_data       = [authorized business use only]

Restricted Mapping Vault:
  scope              = P-CHECKOUT-FUNNEL/APP-WINDOW
  customer_ref       = CUST-000157
  analysis_subject   = ANA-P9X4M2Q7

Analytics Event:
  analysis_subject   = ANA-P9X4M2Q7
  event              = checkout_completed
  app_version        = 2.5.0
  event_date         = 2026-11-30
```

Never supply the mapping table to BI. If an analytics tool only needs to count successful orders by version, **`analysis_subject` can be dropped entirely** from the final dataset.

### 18.5. A Residual Flaw to Catch

The team implemented event pseudonymization, yet the same pipeline still emitted `order_ref`, `exact_timestamp`, `delivery_location`, and `full_search_query`. Analysts could still link orders with external data or infer sensitive behavior.

**Lesson:** Pseudonymization does not replace reviewing **the entire schema, linkability, scope, and recipients**. Reduce fields, coarsen precision, and restrict joins alongside swapping IDs.

### 18.6. Evidence of Meeting Requirements

- Purpose and field mappings reviewed by owners.
- Event/consumer contract tests pass with no raw IDs outside allowed fields.
- Mapping Vault permits only authorized lookup services; analysts are denied.
- Cross-tenant/purpose token isolation tested.
- Logs/gateways/APM capture no excess identifiers.
- Exports enforce permission and field limits, TTL/retention, and recipient lists.
- Backups and restores handle mappings and deletion states per policy.
- Analytics dashboards deliver required metrics even after dropping unneeded identifiers.

## 19. Practical Exercise: Pseudonymizing an Analytics Dataset

**Scenario:** The Product team wants to analyze returning app users over four weeks. The database holds `customer_id`, email, phone, address, region, device, timestamps, search history, and events. The analytics pipeline currently sends everything to a warehouse and copies it to staging for testing. A partner hired to build dashboards also receives the event table.

### 19.1. Tasks

1. Write a clear **purpose statement**: what behavior is measured, at session or individual level, and over what window?
2. Classify each field as **keep**, **evaluate**, or **drop** for the purpose. Explain why email/phone are unnecessary for retention metrics when another linking mechanism exists.
3. Decide whether pseudonyms are genuinely needed or early aggregation suffices. If needed, select **purpose/period/tenant scope** and describe privacy-vs.-linkability trade-offs.
4. Recommend between a random token vault and a keyed transformation; list **at least three trade-offs** around joins, keys/mappings, rotation, and security.
5. Diagram data flows from Identity DB to pseudonym service/vault, warehouse, dashboards, vendor, logs, backups, and staging.
6. Separate `read_pseudonymized_data`, `resolve_pseudonym`, `manage_mapping_keys`, and `export_data` privileges.
7. Identify attributes that can cause **re-identification even after dropping email**, such as exact timestamps/locations and rare search histories.
8. Design fallbacks when the mapping service fails: never send raw IDs or unkeyed hashes as a quick fix.
9. Describe handling a valid individual deletion request across sources, mappings, derived datasets, exports, vendors, and backups.
10. Propose at least **eight tests** demonstrating scope isolation, IAM, zero raw IDs in logs, copy management, and retention.

### 19.2. Suggested Solution

**Sample purpose:** "Compute weekly returning account rates over four weeks to measure changes after UX improvements, using only events and timing info necessary for approved analysis."

**Decision table:**

| Field | Treatment for sample purpose | Reason |
|---|---|---|
| `customer_id` | Do not pass directly; replace with scoped pseudonym if genuinely needed | Reduces BI access to source identifiers |
| `email`, `phone`, `address` | Drop from analytics dataset | Unnecessary to measure retention |
| `event_name` | Keep event groups needed for measurement | Identifies return activity |
| `event_date` or weekly bucket | Consider coarsening precision from timestamps | Lowers risk if weekly analysis suffices |
| `app_version` | Keep if serving comparison questions | Needed technical metadata |
| `device_id` | Evaluate; likely drop | Can enable out-of-purpose tracking |
| `exact_location` | Drop unless specific approved purpose exists | Strongly increases identifiability |
| `search_query` | Drop | Unneeded for retention and potentially sensitive |
| `analysis_subject_ref` | Keep strictly within verified analytics scope | Remains a linkable code |

**Sample permissions:** BI Analysts read only pseudonymized datasets and dashboards; Mapping Service holds lookup rights strictly for approved workflows; Security/Key Admins manage keys per role without reading all profiles; third parties receive scoped codes or aggregates only as genuinely needed.

**Pitfalls to avoid:** Do not solve everything by exporting a `SHA256(email)` column to all groups. Never auto-downgrade labels without evaluating residual linkability. Never treat deleting mappings as proof every copy was deleted.

### 19.3. Self-Grading Criteria

A passing solution clearly explains:

- **Who needs to link with what, why, and for how long?**
- **Where does reverse-lookup additional info reside, and who can touch it?**
- **Which fields still allow identification or profiling after swapping IDs?**
- **What happens when tokens/keys/vaults change, fail, or leak?**
- **How are copies, permissions, retention, and deletion workflows verified?**

There is no need to invent a generic legal retention period, homemade cryptography, or declare data anonymous.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Hashing email makes it anonymous." | Easily matched; shared values enable tracking | Evaluate inputs, keys/scope, and re-identification risk |
| "Removing names makes data non-personal." | IDs, behaviors, and rare traits still identify | Review indirect links and combined sources |
| "Pseudonymization means one global token." | Enables cross-purpose profile stitching | Scope by purpose/recipient/period |
| "Random tokens can be public." | Stable tokens still permit profiling and joins | Classify, restrict access, set TTLs and export limits |
| "Encrypted mapping vault means analysts can read it." | Turns pseudonyms back into easy lookups | Separate vault privileges from datasets |
| "KMS access grants profile read access." | Confuses key permissions with business authorization | Check actor, object, purpose on the server |
| "Just pseudonymize one column." | Other raw IDs, logs, and vendors still link | Field minimization and full-flow data maps |
| "Same token for every partner reduces complexity." | Recipients easily stitch behaviors | Recipient-scoped tokens or aggregates |
| "No mapping means definitely anonymous." | Quasi-identifiers or other sources still link | Contextual re-identification assessment |
| "Pseudonymized so keep forever." | Grows behavioral histories and copies | Purpose-based retention and deletion workflows |
| "Rotation doesn't affect data." | Breaks joins or creates risky new crosswalks | Key/token versioning, controlled migrations |
| "Vault down → fall back to raw customer IDs for analytics." | Fail-open identity exposure | Safe fallback without bypassing policy |
| "Swapping names in production dumps suffices for testing." | Behavior/location data remains real people's data | Prefer synthetic data and review exceptions |
| "Deleting mappings deletes all personal data." | Datasets, caches, backups, exports, inferences remain | Inventory and verify deletion per asset |
| "Pseudonyms are credentials for data access." | Anyone knowing a code accesses records if APIs are weak | Separate authorization; never trust IDs as proof |
| "Using JSON schema means data is minimized." | Free-text fields or full profiles stay in payloads | Allowlists, value tests, error-path checks |
| "Aggregated reports are always safe to publish." | Small groups can disclose individuals | Assess small groups, drill-downs, combined sources |

## 21. Controlled Pseudonymization Implementation Checklist

- [ ] Defined purposes and justified when per-person linking is needed vs. aggregation.
- [ ] Inventoried sources, downstream datasets, mappings, keys, logs, caches, queues, exports, backups, vendors, and tests.
- [ ] Classified direct/indirect identifiers, quasi-identifiers, and inferred data.
- [ ] Threat-modeled who views datasets and who needs vs. does not need real identities.
- [ ] Selected pseudonym scopes aligned with purpose, tenant, recipient, and time period.
- [ ] Avoided unkeyed hashes of emails/phones as default anonymization solutions.
- [ ] For random tokens, ensured unpredictable generation, mapping vault, and uniqueness/scope controls.
- [ ] For keyed mechanisms, enforced key management, tight access, versioning, and rotation plans.
- [ ] Separated mappings/keys from datasets using pseudonyms; denied reverse lookups to general readers.
- [ ] Separated privileges for issuing, reading datasets, reverse lookup, key admin, and exporting.
- [ ] Re-identification workflows check actor, object, purpose, scope, and log audit metadata.
- [ ] APIs/events/warehouses exclude raw identifiers and excess fields outside purpose.
- [ ] Evaluated joins, profiling, and inference from timestamps/locations/rare attributes post-swap.
- [ ] Gateways, SDKs, logs, tracing, exceptions, SQL, DLQs, and collectors avoid policy-violating raw copies.
- [ ] Provided partner guidance and per-recipient scoping; avoided sharing mappings/global pseudonyms unnecessarily.
- [ ] Staging and testing prefer synthetic data and block default access to production vaults/keys.
- [ ] Separate retention and deletion paths cover sources, pseudonymized datasets, mappings/keys, and copies.
- [ ] Backup restores do not resurrect legitimately expired or deleted permissions or data.
- [ ] Incident response exists for compromised vaults/keys/tokens plus rotation/migration impact plans.
- [ ] Tested scope isolation, IAM, fallbacks, data contracts, exports, logs, retention, and restores.
- [ ] Assigned owners, policy versions, review triggers, verification states, and evidence per flow.

**Key takeaway:** **Pseudonymizing data reduces exposure to identifying information without automatically removing its nature as personal data.** Good designs establish **which purpose needs linking, pseudonym scope, where reverse-lookup info lives, decryption/mapping privileges, and inference risks from remaining attributes**. Sustainable effectiveness comes only from combining **field minimization, authorization, log and copy protection, sharing limits, retention, and deletion** across the full lifecycle.
