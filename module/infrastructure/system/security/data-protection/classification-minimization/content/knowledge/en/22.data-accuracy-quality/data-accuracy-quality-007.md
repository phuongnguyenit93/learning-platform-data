# Conflicting source

## Learning objectives

After this lesson, learners can:

- Explain **conflicting sources** in data accuracy and quality governance: two or more sources make **differing assertions about the same attribute, subject, and context**, preventing safe system use until clarified.
- Distinguish **true conflicts** from valid differences caused by **purpose, effective time, granularity, units of measure, normalization, update authority, or processing state**.
- Build **authoritative source rules by field – purpose – object – time period**, avoiding mechanical shortcuts like "newest source always wins" or "highest-permission source always wins."
- Design **data provenance/lineage** metadata sufficient to show where a value came from, who verified it, when it was recorded and effective, what transforms it underwent, and its verification status.
- Detect, classify, and orchestrate **reconciliation** via workflows with owners, impact, evidence, options to preserve/split context/await verification/remediate safely, and downstream notifications.
- Apply **field projection, object-level authorization, consent/preference provenance, versioning, event idempotency, out-of-order handling, auditing, masking, and pseudonymization** within proper scope.
- Analyze impacts of conflicting sources on **privacy by design**, collection/storage/sharing minimization, personal data, logs, copies, backups, partners, and correction/deletion workflows.
- Build examples using **Java/Spring Boot, illustrative SQL, YAML metadata, decision tables, test matrices, and practice exercises**, verifiable without copying real customer data.

## 1. What is a conflicting source?

In multi-source systems, a **conflicting source** occurs when sources provide assertions that cannot simultaneously be treated as the valid value for **the same event, attribute, or state within the same usage context**.

For example, an active delivery has:

- **Order DB:** address confirmed by the buyer when placing the order.
- **Customer Profile:** default address edited by the buyer after placing the order.
- **Shipping Provider:** delivery address confirmed by a dispatcher after a phone call.
- **Analytics Warehouse:** stale snapshot address due to delayed ETL sync.

If all of these sit in a single `address` field, the system may easily conclude "inconsistent address." However, the **profile address for future orders** and the **fulfillment address for the current order** can both be valid. Conversely, two differing values both claiming to be the **official delivery address of the exact same shipment at the same time** represent a conflict requiring handling.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, resolving conflicting sources must follow the principle: **reconcile only data necessary for an approved purpose; never over-collect or copy full profiles from every source just to build a single universal "best copy" across the whole system**.

> **Foundational rule:** Before concluding two sources conflict, first verify whether they truly describe the **same subject, field, purpose, and effective timestamp**.

### 1.1. A conflict is not simply two differing strings

| Source A value | Source B value | Initial conclusion |
|---|---|---|
| Domestic-format phone number | Equivalent valid format with country code | Likely a representation difference |
| New profile address | Address on previously locked order | Likely differing context/time |
| `marketing_preference=UNSET` | `marketing_preference=OPTED_IN` set by backend default | Likely a provenance or default bug |
| Carrier reports `DELIVERED` | Order DB still `IN_TRANSIT` | Likely sync lag; inspect events and timestamps |
| Two customers sharing a name | Two different customer IDs | Insufficient basis to claim same person |
| System A stores `null` | System B lacks field | Insufficient basis to call one side wrong |
| `total_amount=100000` VND | `total_amount=100` thousand VND | Likely differing units |
| Data in UTC | Data in another timezone | Convert before comparing |

Normalization eliminates **false conflicts**, yet can also introduce bugs if it strips meaningful information. Never run `normalize`/`trim`/`lowercase` indiscriminately on fields where casing, diacritics, or formatting carry business semantics.

### 1.2. A source lacking a value is not necessarily wrong

`MISSING`, `NULL`, empty strings, and **unverified** values carry distinct semantics. In PATCH APIs, omitting a key may mean "unchanged"; `null` may mean "clear value" if specified by the contract. Another system lacking data does not prove Source A's value is wrong.

Never turn "unknown" into "confirmed absent" and propagate it as fact.

## 2. Why is conflicting source an accuracy and data quality problem?

**Accuracy** asks whether a value describes real-world business reality in the applicable context. **Data quality** also covers completeness, validity, consistency, timeliness, traceability, and fitness for use.

Conflicting sources affect multiple dimensions:

| Quality dimension | Question | Example |
|---|---|---|
| **Accuracy** | Does the info reflect the real fact needed? | Official delivery address recorded wrongly |
| **Consistency** | Do copies representing the same attribute/context align? | Order and Carrier both claim current state yet disagree |
| **Timeliness/Freshness** | Is the value still valid and updated on time? | Warehouse lags two hours behind sync |
| **Completeness** | Is mandatory data present for the decision? | Missing confirmation of address change |
| **Validity** | Does the value conform to schema/units/business rules? | Area code outside supported format |
| **Uniqueness/Identity** | Were subjects wrongly merged or split? | Two customers sharing a phone number merged |
| **Provenance** | Are source, actor, timestamp, and transformations known? | Unclear whether `opt_in=true` came from user or default |
| **Fit for purpose** | Does data suit the upcoming decision? | New profile address does not alter an already delivered order |

**Consistency does not equal accuracy.** Two systems can hold the same wrong address because both synced from one bad source. Conversely, two differing values can **each be accurate for their respective purpose or point in time**.

### 2.1. Limits of a "Single source of truth"

The phrase **single source of truth (SSOT)** helps identify accountability for a type of info. Yet rarely does one system hold absolute authority over **every field, purpose, point in time, and workflow**.

For example:

- Customer profile can be user-managed for **future preferred addresses**.
- Order snapshot is evidence of **the address confirmed at checkout**.
- A verified delivery workflow can be authoritative for an **adjusted delivery address on that specific shipment**.
- Analytics receives **derived data** and should never unilaterally overwrite source addresses just because ETL spotted a difference.

Therefore, design **field-level or purpose-scoped authority**, rather than declaring "CRM always beats Order DB."

## 3. Classification of common conflict types

### 3.1. Representation conflicts

Two sources carry identical meaning yet differ in format, timezone, units, country code, whitespace, address standards, or schema versions.

**Handling:** check contracts, apply field-specific canonicalization, preserve raw inputs within needed scope, and test conversion accuracy. Never assume strings that "look close" are identical.

### 3.2. Temporal conflicts

One source holds a snapshot at `t1`, while another records a change at `t2`. If the two serve distinct decisions, never overwrite historical snapshots with newer data.

**Handling:** distinguish **effective time**, **recorded/observed time**, event order, and business state; ask "at what point in time was this value valid?"

### 3.3. Update-source conflicts

Users, support agents, services, or partners may all update the same field, yet **not everyone has authority in every situation**.

**Handling:** specify workflows, owners, approval conditions, record scopes, and edit permissions; never let "whichever source sent last" overwrite without authority.

### 3.4. Semantic conflicts

Two systems share a field name with differing meanings:

- `customer_status`: account state or transaction state?
- `verified_at`: email verification or recipient verification?
- `address`: profile address, shipping address, or billing address?
- `active`: active order, in transit, or active account?

**Handling:** data dictionaries and purpose-scoped contracts; never blend values solely due to matching column names.

### 3.5. Out-of-order event conflicts

A `DELIVERED` event arrives before `IN_TRANSIT` due to retries or broker lag. If the consumer updates state by **receipt time**, state can move backward.

**Handling:** versioning/sequencing/event times and state-transition validation; control idempotency, replays, and event acceptance rules.

### 3.6. Identity-resolution conflicts

Records merged into one `customer_id` despite being two people, or one person split across multiple IDs as distinct subjects. **This can be more dangerous than a single-field error** because it corrupts every join and access permission.

**Handling:** verify identity/tenant scope, never auto-merge on shared email/phone/name; route to authorized review when evidence is insufficient.

### 3.7. Default and synthetic-data conflicts

Backend sets `newsletter=true`, the database auto-fills `UNKNOWN`, or staging fixtures resemble real strings; downstream may treat them as **confirmed user choices**.

**Handling:** provenance and `UNSET`/`SYSTEM_DEFAULT`/`USER_CONFIRMED` states, audit create/PATCH contracts, and block fake defaults from serving as action evidence.

### 3.8. Unauthorized modification conflicts

Labels, statuses, or values altered via APIs lacking object-level authorization, abused tokens, or unaudited internal actions. This is a **security and integrity risk**, not merely data quality.

**Handling:** classify as an incident when indicators appear, preserve evidence safely, review permissions, audits, integrity, origins, and downstream scope; never "patch values to match" and ignore the root cause.

## 4. Temporal concepts that must be distinguished

A claim like "Source B updated later so it must be right" fails without understanding **clocks and update semantics**.

| Temporal attribute | Meaning | Example |
|---|---|---|
| `event_time` | When business event occurred | Order delivered at 10:00 |
| `effective_from` | When value becomes effective in business logic | New address applies only to orders placed from tomorrow |
| `effective_to` | When value expires | Temporary address code expires after delivery |
| `recorded_at` | When source system persisted it | Carrier logged into system at 10:05 |
| `ingested_at` | When pipeline received data | Warehouse synced at 11:30 |
| `processed_at` | When consumer processed it | Worker processed retry at 11:45 |
| `verified_at` | When source was checked per workflow | Support verified edit at 10:15 |
| `source_version` | State version at source | Order moved from version 8 to 9 |

### 4.1. Temporal conflict or temporal difference?

Suppose Order DB records "Deliver to Address A" at 09:00, Carrier logs "Confirmed switch to B" at 10:00, and Customer Profile updates to C at 10:10.

You cannot pick C merely as **latest**. Determine whether profile address C applies to **the active order**, whether B was authenticated/authorized to change, and whether A must remain as order history.

### 4.2. Bitemporal thinking

Some problems need two time axes:

- **Valid/effective time:** when a fact is considered valid in business terms.
- **System/transaction time:** when a system learned or recorded that fact.

For instance, "address change effective at 10:00" might only be entered at 10:30. Keeping both axes explains why a report run at 10:15 differs from one re-run later.

Not every table needs a full bitemporal database. Select metadata based on **the impact of decisions made on old/wrong data** and operational cost; avoid collecting/storing granular histories forever just because you can.

### 4.3. Clock skew and lost ordering

Timestamps from devices, partners, or skewed hosts may be untrustworthy for ordering. Where strict order matters, consider **authoritative source sequences/versions**, event causality, or state-transition validation.

Never use `max(updated_at)` as a universal reconciliation rule across all fields.

## 5. Data provenance: knowing where values originate

**Data provenance** describes origin and creation, transformation, or verification lineage. It is the basis for deciding when sources conflict.

A record may need:

- `asset_id`, `field_id`, `subject_ref`, or `business_object_ref`.
- `purpose_id`, field semantics, and units.
- `source_system`, `source_event_ref`, `source_version`.
- `source_actor_type`, checked update authority, and collection channel.
- `observed_at`, `effective_at`, `recorded_at` as needed.
- `transform_ref`, normalization/mapping version.
- `verification_state`, `verified_by_role` if required.
- `classification` and metadata protection/retention policy.
- `conflict_state`, `review_ref`, decision/owner.
- `retention_reference` and deletion path.

**Provenance does not mean storing full request bodies forever.** A controlled event ID, source name, version, and verification state often suffice; no need to copy real emails/phones/addresses into risk tickets or event audits.

### 5.1. Example metadata for a claim

```yaml
claim_id: CLAIM-SHIPMENT-TEST-007
asset_id: shipping.shipment_address
field_id: delivery_address
business_object_ref: SHIP-TEST-007
purpose_id: P-DELIVERY-FULFILLMENT

source:
  system: approved_carrier_adapter
  source_event_ref: CARRIER-EVENT-TEST-022
  actor_role: carrier_dispatcher
  source_version: 12
  authenticated_source: true

temporal:
  event_time: "2026-11-30T03:00:00Z"
  recorded_at: "2026-11-30T03:03:00Z"
  effective_from: "2026-11-30T03:00:00Z"

quality:
  verification_state: needs_business_validation
  normalization_version: address-format-v2
  conflict_state: detected
  conflict_reason: DIFFERENT_ACTIVE_DELIVERY_ADDRESS

governance:
  business_owner: logistics-operations
  technical_owner: shipping-platform
  classification_reference: organization-classification-policy
  resolution_policy_ref: shipment-address-authority-v1
  review_case_ref: REVIEW-TEST-017
  evidence_ref: controlled-metadata-only
  retention_reference: shipment-data-lifecycle
```

This is **hypothetical metadata**; it holds no real addresses, keys, tokens, or legal conclusions. `authenticated_source: true` is meaningful only when authentication and authorization are actually implemented and verified, never as a self-asserted sender flag.

### 5.2. Source status does not equal absolute reliability

A system named "master" or "golden record" can have bugs, sync lag, data-entry typos, or external tampering. Provenance metadata must support **inspection and challenge**, never turn a system label into uneditable truth.

### 5.3. Sensitive metadata

`subject_ref`, locations, exact timestamps, actor IDs, specialized processing sources, and tokens can enable individual linkage or disclose operations. Metadata classification and access controls must evaluate **indirect identifiability**, not just presence/absence of real names.

## 6. Authoritative sources by field, purpose, and time

An **authority matrix** should answer "under which conditions is which source authorized to create or confirm a value for this field?"

| Attribute and context | Sources typically evaluated | Must not accept blindly | Verification method |
|---|---|---|---|
| Preferred address for **future orders** | Customer Profile managed by account holder via valid workflow | Old order snapshots | Profile update provenance, version |
| Address on **locked order** | Order snapshot at checkout time | Profile edited later | Order version and lock timestamp |
| Adjusted delivery address for **active shipment** | Shipping workflow with proper verification/approval | Arbitrary text messages from vendor | Assignment, status, actor, verification |
| Payment status of a transaction | Payment system/confirmation per contract | Unverified UI "payment succeeded" | Transaction ref, event version, idempotency |
| Milestone delivery status | Authenticated carrier events and state machine | Late stale events or arbitrary consumers | Event sequence, transitions, shipment assignment |
| Current contact email | Appropriate account/profile workflow | Email once used on an old order | Verification state, effective time |
| Optional data usage preference | Governed choice/processing-condition flow | `true` from database default | `UNSET/OPTED_IN/OPTED_OUT` state, evidence |
| Statistical metrics | Aggregator following metric definitions | Client raw tables sharing column name | Metric definition, version, and scope |

This matrix is solely an **illustrative learning example**. Never assume every Carrier value always wins or every user request must overwrite records subject to historical retention. Permissions, purposes, processing conditions, and workflows must be defined by the organization.

### 6.1. Authority is a conditional relationship

Conceptually:

```text
authority(
  field,
  business_object,
  purpose,
  effective_period,
  source_role,
  verified_workflow
) -> permitted_claims_and_resolution_rules
```

This merely expresses the concept. A policy may conclude "no single source has sufficient authority; cross-check/human review required" for high-impact actions.

### 6.2. Do not "pick a winning source" when talking about two distinct truths

For example, invoices need the **address at issuance time**, whereas new orders need the **current address**. Forcing both into one `address_current` field destroys needed history or breaks re-issuance.

The solution is usually **separating fields/records/scopes** into clearer concepts, not forcing synchronization by overwriting one another.

### 6.3. Write permission differs from confirmation authority

A partner API allowed to submit delivery status observations is not automatically allowed to **alter source addresses** or optional data preferences. Separate:

- `submit_observation`;
- `propose_correction`;
- `verify_correction`;
- `approve_effective_value`;
- `publish_reconciled_state`.

High-impact edits may require approvals or extra checks; do not force every minor field through the same heavy process.

## 7. Identifying conflicts before deciding to edit

### 7.1. Confirm the exact object key

Reconcile `shipment_ref` only after verifying it is the same shipment and tenant/partner; never use matching names, phones, or emails to assume same person.

Identity mismatches can alter **someone else's data**, violating privacy and integrity.

### 7.2. Confirm fields share identical semantics

Before comparing `address`, consult the data dictionary:

- Delivery address, profile address, or billing address?
- At which timestamp and state?
- User-confirmed, staff-proposed, or machine-inferred?
- Which field holds area codes vs. full address?
- Which units and schema versions apply?

### 7.3. Versioned normalization rules

Steps may include:

- Normalizing phone formats per country/context.
- Normalizing currency/unit codes and timezones.
- Stripping insignificant technical whitespace per field.
- Checking status code aliases across old/new schemas.
- Normalizing addresses **only on verified parts** without altering recipient content.

Never strip diacritics, merge near-matching words, or transform ID numbers with arbitrary algorithms. **Normalization must never convert missing or uncertain info into confirmed data.**

### 7.4. Distinguish comparison types

| Comparison | When appropriate | Limitations |
|---|---|---|
| **Exact match** | Enums, status codes, normalized IDs | Differing representations with identical meaning look different |
| **Canonical match** | Units, timezones, contract-defined formats | Must control normalization versions |
| **Semantic comparison** | Free text or multi-part addresses | May confuse two people's data; needs review |
| **Temporal comparison** | Point-in-time states | Needs trusted event/effective times |
| **Rule-based state check** | Shipment or transaction states | Requires a business state machine |
| **Human verification** | High-impact claims, conflicting evidence | Cost/time; requires exposure access controls |

An ML model or heuristic can **propose** equivalence, yet should never unilaterally merge identities or modify sensitive data without proper policy and verification.

## 8. Architecture for detecting and reconciling conflicting sources

An illustrative flow may include:

```mermaid
flowchart LR
    A[Customer / Order Source] --> I[Ingest contract + identity validation]
    B[Carrier / Partner Source] --> I
    C[Support verified update] --> I
    I --> N[Versioned normalization]
    N --> D[Compare by field, purpose, effective time]
    P[(Authority / Purpose Registry)] --> D
    D --> Q{Conflict or uncertainty?}
    Q -->|No| S[Publish appropriate state]
    Q -->|Yes| R[Case + restricted review]
    R -->|Sufficient evidence| S
    R -->|Insufficient evidence| H[Hold / delay risky actions]
    S --> X[Purpose-bound API / Event]
    S --> L[(Minimal audit metadata)]
    R --> L
```

Actual paths also include queues, retries, DLQs, caches, indexes, backups, exports, and vendors. Every hop must be inventoried because **unverified** data can spread across consumers if published prematurely.

### 8.1. Do not dump raw records from all sources into a "conflict hub"

A harmful approach builds a central warehouse ingesting **full customer profiles, addresses, transactions, support notes, and behavioral histories** merely to detect single-field discrepancies.

Data-reduction strategies:

1. Select exact **business objects and fields** needed for comparison.
2. Filter **row scope** before entering the pipeline.
3. Compare inside an appropriate trusted zone; emit only **result/status + reference** where plaintext is unneeded.
4. Never log raw values from sources.
5. Retain minimal provenance metadata with clear lifecycles.
6. Purge temporary data and avoid keeping reconciliation snapshots indefinitely.

### 8.2. Trust boundaries to inspect

| Boundary | Risk | Control |
|---|---|---|
| Client → API | Spoofing source, purpose, or timestamp | Server-side identity/validation, distrust client metadata |
| Partner → Adapter | Sending fake claims, wrong tenant, or replays | AuthN/AuthZ, assignment, event/version checks |
| Ingest → Reconciliation | Merging wrong subject, field, or semantics | ID scopes, contracts, and data dictionary |
| Reconciliation → Source | Unauthorized overwrites | Authority matrix, optimistic locking, review |
| Source → Analytics | Publishing unverified data as truth | Quality state, projections, and consumer contracts |
| Service → Logs/APM | Leaking raw addresses, tokens, exceptions | Structured logging, field allowlists, error-path tests |
| Production → Test | Copies holding real data | Synthetic fixtures, isolated keys/permissions |
| Backup → Restore | Restoring wrong or expired versions | Versioning/reconciliation and lifecycle workflows |

## 9. Conflict statuses and resolution decisions

### 9.1. Do not collapse everything into true/false

A useful workflow can include:

- `UNASSESSED`: not yet compared.
- `CONSISTENT`: aligned per policy in evaluated scope.
- `APPARENT_CONFLICT`: raw difference, needs normalization and semantic check.
- `CONFLICT_CONFIRMED`: confirmed contradiction within same scope.
- `PENDING_VERIFICATION`: requires authoritative source or human verification.
- `RESOLVED`: decision recorded per policy.
- `DISPUTED`: contested/unsettled evidence; never treat resolved as absolute.
- `SUPERSEDED`: older claim expired yet may require retention for purpose/history.
- `REOPENED`: new evidence or downstream findings require re-review.

A `RESOLVED` status from an earlier release/version may become `STALE` if schemas/authority policies change. Never use one `verified=true` boolean for every verification type.

### 9.2. Distinct resolution actions

| Action | When appropriate | Watch out for |
|---|---|---|
| **Separate semantics** | Two values are each right for different purposes | Do not overwrite historical snapshots |
| **Select authoritative claim** | Clear policy, valid source/actor/version | Log policy version and evidence |
| **Pending verification** | High-impact conflict lacking sufficient info | Restrict risky actions; avoid blocking entire system |
| **Request supplement from subject/owner** | Only owner or subject can confirm | Do not transfer more data than necessary |
| **Versioned correction** | A value is genuinely wrong per workflow | CAS/optimistic locking, audits, downstream fixes |
| **Omit/stop using field** | Purpose does not genuinely need the field | Prioritize minimization over chasing a "golden value" |
| **Reduce precision** | Only region code/aggregate needed | Do not generalize if it breaks business logic |
| **Retain claims with provenance** | Needed for investigation/point-in-time decisions | Separate permissions/retention, avoid unlimited raw stores |
| **Escalate security incident** | Signs of unauthorized edits/tampering | Preserve evidence under control, never erase trails |

### 9.3. Uncertain states must retain accurate meaning

If two sources give different birth dates, never compute an average. If two unverified delivery addresses disagree, never pick one via `MAX(updated_at)` to send to carriers.

In certain statistical reports, you can **exclude unverified records from calculations** or report an `unknown` share per policy; assess analytical bias from exclusions and communicate uncertainty clearly.

## 10. Precedence rules: when to use and avoid

### 10.1. "Latest write wins" (LWW)

LWW can fit low-risk fields with uniform sources and clear update rules. Yet for delivery addresses, payment statuses, preferences, or deletions, it can let **stale data overwrite verified data**.

For example, an earlier `DELIVERED` event arriving late must not lose merely because of `received_at`; rely on **source sequences and state transitions**.

### 10.2. "Highest-ranked source wins"

A static ranking like `CRM > Order > Carrier` may fit one field yet fail another. A source trusted for **shipping status** has no automatic authority over **user marketing preferences**.

### 10.3. "Majority vote"

Three sources returning Address A and one returning B does not prove A is right: all three may have **copied from one wrong origin**. Counting sources without checking **lineage independence** creates false confidence.

### 10.4. "Merge all"

Merging all records into the "most complete" profile can combine info from **two different people** or gather out-of-purpose data, raising privacy risks. Never auto-fill missing fields from other sources without verifying identity, authority, and need.

### 10.5. "Never overwrite"

Retaining all claims forever to avoid losing proof has downsides too: creating sensitive copies, widening access, and breaking data lifecycles. Distinguish **minimal retained history with legal/business basis** from superfluous raw payloads.

### 10.6. Workable precedence rules

A trustworthy rule states:

```text
Claim C may be selected only when:
- business object + tenant match;
- field semantics and purpose align;
- source/caller is authorized to update in workflow;
- effective time and source version are valid;
- state transition is valid;
- claim has not been revoked/expired;
- no conflict signals require human review;
- record is updated atomically and version-safely.
```

This is a principle, not built-in framework logic. The outcome may be **selecting no claim** until verified.

## 11. Privacy-related fields needing special care

### 11.1. Marketing preferences and user choices

Suppose:

- UI does not show messaging opt-in options.
- Backend defaults `marketing_opt_in=true`.
- Preference Service shows `UNSET`.
- CRM shows `true` after a batch migration.

You cannot use "most frequent value" to conclude the user **actively opted in**. Distinguish **user-confirmed values, system-inferred values, unset states, and actual processing conditions**.

Where operations/legal conditions require affirmative action, metadata must accurately reflect that action. At the same time, do not assume **every processing activity** always requires consent: specific bases and duties must be evaluated in context.

### 11.2. Personal data subject to rectification requests

A historical source may still require retention under specific obligations while operational systems must use corrected values. Separate **current operational views**, **historical records**, and **correction/rectification states**.

Never cite "legacy systems haven't synced yet" to keep sharing a verified-inaccurate field when risks and obligations demand remediation. Maintain scoped downstream notification/sync workflows.

### 11.3. Pseudonyms and identity mappings

Matching pseudonyms across **two different scopes** do not prove the same person. A global hashed email can accidentally link data across purposes; a shared household phone number is not a unique person identifier.

Identity-resolution conflicts require special review because errors can **mix access rights, behavioral histories, or correction/deletion requests of two individuals**.

### 11.4. Sensitive data in free text

Delivery notes, support tickets, or incident descriptions can contain unpredictable personal data. Never send raw notes to reconciliation engines or logs for "semantic matching" if safer statuses/flags meet the goal.

## 12. Privacy by design during comparison and correction

Resolving conflicting sources can **increase collection** if teams copy every store into a "golden record hub." Enforce minimization **inside reconciliation itself**.

### 12.1. Preferred practices

1. **Identify the exact decision needed:** which shipment to deliver? which metric to report? which preference to honor?
2. **Select only fields/subjects/times** needing comparison—never pull full profiles.
3. **Compare at the source or restricted zones** where possible; return status/conflict codes where plaintext is unneeded.
4. **Keep only needed provenance metadata** for accountability; never store raw copies forever.
5. **Separate permissions** for reading claims, proposing, verifying, editing, exporting, and auditing.
6. **Limit retention** of case evidence, raw samples, caches, retries, and exports; assess exceptions.
7. **Reapply accurate data** downstream per purpose—never fan out full history when only one field changed.

### 12.2. Encryption does not fix data quality

Encrypting a wrong address still yields a wrong address. A service authorized to decrypt can send **wrong copies** to partners. Validation, authority rules, correction workflows, and provenance are needed alongside IAM/encryption.

### 12.3. Masking and pseudonymization have limits

Dashboard masking lets operators see only partial characters, yet source records still need accuracy checks. Pseudonymization limits identifier exposure in analytics, yet a pseudonym bound to the wrong person corrupts joins with major impact.

Never treat unkeyed hashes of emails/phones as "anonymous matching" by default; dictionary attacks and linkability risks persist.

### 12.4. Wrong sources cause harm not captured by row counts

One person's wrong address can expose a home location or misdeliver goods; one group's wrong preferences can cause unwanted marketing; one bad identity mapping can leak one person's history to another. Never use **high aggregate match percentages** to overlook severe individual-level impacts.

## 13. Owner-backed conflict resolution workflow

### Step 1 — Verifiable detection

Receive alerts from contract tests, diff jobs, event consumers, partners, users, or support. Record `conflict_ref` and discrepancy type without attaching full raw payloads.

### Step 2 — Scope containment

Verify subject/tenant, field, purpose, time, and source lineage; eliminate format/unit/time differences. Never let someone authorized in Tenant A view Tenant B's claims just because they share a conflict queue.

### Step 3 — Impact assessment

Do active business decisions depend on this field? Was data shared externally, logged, reported, or used for identity verification? Are there unauthorized-edit indicators needing security escalation?

### Step 4 — Temporary protective states

For high-risk actions, **hold exports or require verification**; for features not needing the conflicted field, continue using reduced projections. Never apply mechanical `fail open` or `fail closed` system-wide; design by impact and essential needs.

### Step 5 — Select authoritative source/person

Using the approved authority matrix, verify actor, workflow, and evidence. Cases lacking sufficient basis must stay `PENDING_VERIFICATION` rather than guessing.

### Step 6 — Versioned decision

Record choice and rationale: split context, accept claim, request correction, retain history, drop unneeded field, or escalate. Enforce concurrency controls so newer updates do not overwrite verified outcomes.

### Step 7 — Emit minimal correction events

For downstream consumers truly using the field, emit scoped events/commands under proper authorization. Never broadcast whole profiles to every consumer just to "sync safely."

### Step 8 — Check copies and prior impact

Identify which analytics, caches, search indexes, exports, logs, vendors, backups, and test datasets received wrong data. Never mark resolved just because the primary DB changed.

### Step 9 — Track and close case

Record execution state, verification results, exceptions, owner, review date, and residual risk. If an authoritative source supplies new evidence, allow reopening.

```mermaid
flowchart TD
    A[Detect conflicting claim] --> B[Same identity/field/purpose/time?]
    B -->|No| C[Separate semantics or scope, do not overwrite]
    B -->|Yes| D[Normalize/version/provenance]
    D --> E{Authority rules sufficient?}
    E -->|Yes| F[Select state per policy and version]
    E -->|Not yet| G[Pending verification + reduce risky actions]
    G --> H[Owner/reviewer assesses evidence]
    H --> F
    F --> I[Publish correction to right consumers]
    I --> J[Check cache/export/log/vendor/retention]
    J --> K[Audit metadata + verification]
    K --> L{New evidence or drift?}
    L -->|Yes| B
    L -->|No| M[Close case with residual risk]
```

## 14. API and service design in Java/Spring Boot

The goal of these examples is **verifiable decisions**, not building an auto-reconciler that replaces all business logic.

### 14.1. Minimal claim model

```java
// Java illustration: omits validation, storage, auth, or crypto.
public record FieldClaim(
    String businessObjectRef,
    String fieldId,
    String purposeId,
    String sourceId,
    long sourceVersion,
    java.time.Instant effectiveFrom,
    java.time.Instant recordedAt,
    String protectedValueRef,
    VerificationState verificationState
) {}

public enum VerificationState {
    UNASSESSED,
    VERIFIED,
    REJECTED,
    DISPUTED
}

public enum ResolutionDecision {
    SAME_SEMANTIC_VALUE,
    DIFFERENT_CONTEXT,
    APPLY_AUTHORIZED_CLAIM,
    PENDING_VERIFICATION,
    REJECT_UNAUTHORIZED_SOURCE
}
```

`protectedValueRef` is an illustrative reference to a protected value. Never place raw addresses, emails, or tokens in objects used for logging/metrics. Values needing comparison must be read **in an authorized environment/flow** with proper scope.

### 14.2. Policy-based resolution rules

```java
public ResolutionDecision evaluate(
        AuthenticatedWorkload caller,
        FieldClaim oldClaim,
        FieldClaim newClaim,
        ResolutionPolicy policy) {

    authorization.requireCanSubmitClaim(caller, newClaim);

    if (!sameTenantAndObject(oldClaim, newClaim)) {
        return ResolutionDecision.REJECT_UNAUTHORIZED_SOURCE;
    }
    if (!samePurposeAndFieldSemantics(oldClaim, newClaim)) {
        return ResolutionDecision.DIFFERENT_CONTEXT;
    }
    if (!policy.canSourceUpdate(
            newClaim.sourceId(),
            newClaim.fieldId(),
            newClaim.purposeId())) {
        return ResolutionDecision.REJECT_UNAUTHORIZED_SOURCE;
    }
    if (!hasValidSourceVersionAndTime(oldClaim, newClaim)) {
        return ResolutionDecision.PENDING_VERIFICATION;
    }
    if (!isApprovedTransition(oldClaim, newClaim, policy)) {
        return ResolutionDecision.PENDING_VERIFICATION;
    }
    return policy.requiresHumanVerification(newClaim)
        ? ResolutionDecision.PENDING_VERIFICATION
        : ResolutionDecision.APPLY_AUTHORIZED_CLAIM;
}
```

This is **Java pseudocode**: `AuthenticatedWorkload`, `ResolutionPolicy`, `authorization`, and helper methods are not built-in Spring APIs. Real implementations still require actor/tenant authentication, input contracts, comparison data handling, transactions, errors, idempotency, concurrency, and audits.

**Never let policy selection trust client-supplied `sourceId=trusted` or `verified=true`.** Sources/actors/versions must be authenticated via trusted infrastructure and workflows.

### 14.3. Optimistic concurrency control

If a reviewer confirms state at version 8 while a valid concurrent event advances it to version 9, an `UPDATE` based on stale assumptions must be caught:

```sql
-- Illustrative SQL; pass typed parameters and check affected rows.
UPDATE shipment_current_state
SET status_code = :new_status,
    state_version = state_version + 1
WHERE shipment_ref = :shipment_ref
  AND tenant_ref = :authorized_tenant
  AND state_version = :expected_version;
```

If affected rows equal **0**, do not treat the update as successful. Re-read authorized state and evaluate the new conflict. For complex workflows, design transactions, uniqueness, and isolation around actual database and business mechanics.

### 14.4. Do not return raw claims to all users

An operations dashboard API may only need:

```json
{
  "conflict_ref": "CONFLICT-TEST-032",
  "asset_ref": "shipping.shipment_address",
  "field_id": "delivery_address",
  "reason_code": "DIFFERENT_ACTIVE_DELIVERY_ADDRESS",
  "verification_state": "PENDING_VERIFICATION",
  "owner_role": "logistics-reviewer"
}
```

This is a simulated fixture—no real addresses or dual raw payloads in the response. Authorized verifiers can use a **separate scoped flow** with strict access and auditing.

### 14.5. Handling missing sources and registry outages

If the authority registry or an upstream service is unavailable, never auto-pick the latest value to overwrite or treat unverified data as official. Options:

- Keep current state if still suitable and **avoid risky actions**.
- Queue requests in a restricted TTL queue with retries and idempotency.
- Route cases to `PENDING_VERIFICATION`.
- Block exports or sensitive changes until verified.
- Allow tasks unaffected by the conflicted field to proceed.

Fallbacks must fit purpose, user safety, and operability rather than locking down the entire service by default.

## 15. SQL and derived data: controlled discrepancy detection

### 15.1. Comparing fields with matching semantics

A reconciliation query must **join on verified keys**, scope by tenant and purpose, and avoid `SELECT *`:

```sql
-- Illustrative schema example inside an authorized reconciliation zone.
SELECT
    o.shipment_ref,
    o.state_version AS order_version,
    c.source_version AS carrier_version
FROM order_shipping_state o
JOIN carrier_shipping_state c
  ON c.shipment_ref = o.shipment_ref
 AND c.tenant_ref = o.tenant_ref
WHERE o.tenant_ref = :authorized_tenant
  AND o.purpose_code = 'P-DELIVERY'
  AND c.purpose_code = 'P-DELIVERY'
  AND o.status_code <> c.status_code;
```

This shows only **raw status disagreement**, without proving which side is right. Inspect effective times, event versions, and state transitions; edits or `NULL`s may need special comparison logic. Avoid putting raw addresses or personal info into wide-audience report outputs.

### 15.2. Do not turn `NULL` into "no conflict"

In SQL, `A <> B` returns UNKNOWN when `NULL` is involved and drops from `WHERE` results. When checking unknown fields, specify clearly:

- Do two `NULL`s share the meaning "no info" in this workflow?
- Does a `NULL` mean "not yet entered" or "deletion requested"?
- Are there correction or deletion events needing separate handling?

Some DBs provide null-safe operators like `IS DISTINCT FROM`; do not use them arbitrarily if contract semantics differ or the DBMS lacks support. **Comparing data is a business decision, not just a SQL operator.**

### 15.3. Normalization and reconciliation logs

Running batch normalization on personal fields can produce temp tables with raw addresses/phones. Limit retention, permissions, field types, temp storage, and logging; retain only justified raw records. **Unkeyed hashes** of email/phone do not automatically render comparison tables anonymous.

### 15.4. Change Data Capture (CDC)

A CDC pipeline streams changes from source to warehouse, yet:

- Derived data can lag behind the source.
- Retried events may arrive repeatedly.
- New schemas may inject sensitive fields into the stream.
- Initial snapshots and incremental events can overlap.
- Producer and consumer clocks may drift.

Distinguish **replication lag** from **source conflicts**. Consumers should use scoped source versions/ordering and versioned transforms, never treating `ingested_at` as effective truth time.

## 16. Distributed systems: eventual consistency and out-of-order events

### 16.1. Shipment status example

A carrier emits:

```text
event #101: PICKED_UP at 09:00
event #102: IN_TRANSIT at 09:20
event #103: DELIVERED at 10:15
```

Due to retries, the consumer might receive `#103` before `#102`. If the consumer updates state by arrival time, status can regress from `DELIVERED` to `IN_TRANSIT`.

**Control:** check event identity, source/tenant/shipment, sequence, state transitions, and idempotency. If ordering is unclear, hold at `PENDING_VERIFICATION` or resync from an approved API rather than guessing.

### 16.2. Duplicates differ from conflicts

Two events **sharing event ID and content** arriving twice are likely retry/idempotent duplicates, not two conflicting claims. Two distinct events sharing a source version yet differing in payload can be a serious integrity issue requiring investigation.

Never deduplicate merely by dropping rows with the same `shipment_ref`, as one shipment has many valid events.

### 16.3. Idempotency does not replace authorization

An event with a unique ID emitted by an **unauthorized source** must still be rejected. Authenticate producers, permissions, and scope **before** or during state persistence.

### 16.4. Reconciling after outages

When a consumer goes down, backlogs mix old and new events. Rather than replaying all raw customer data across every system, sync **only needed states/fields** by verified source version and purpose.

Resynchronization must also check deletion/restriction requests raised during the outage so disallowed data is never resurrected.

## 17. Recipients, exports, and downstream remediation

A shared record can persist **beyond the source system's direct overwrite reach**.

### 17.1. Scoped correction events

If a delivery address for an **active shipment** is validly corrected, the correction event may only need:

```json
{
  "event_name": "shipment_delivery_details_corrected",
  "schema_version": 2,
  "shipment_ref": "SHIP-TEST-007",
  "purpose_ref": "P-DELIVERY",
  "correction_ref": "CORR-TEST-011",
  "source_version": 14,
  "recipient_scope": "assigned_carrier_only"
}
```

This example **contains no raw address**. The authenticated carrier retrieves needed data via an authorized workflow. Other systems may require protected payloads directly depending on integration constraints, yet **never broadcast full customer profiles by default**.

### 17.2. Onward sharing and misuse

If a shipping partner shared data with a last-mile subcontractor, fixing the source may not reach onward recipients. Track:

- Primary recipients and authorized onward recipients.
- Contracts and correction/revocation mechanisms.
- Field sets, row scopes, and usage timestamps.
- Retention, caches, exports, backups, and active permissions.
- Confirmation evidence that corrections were applied per agreements and obligations.

### 17.3. BI and historical reporting

A metric in last week's report can change after a retroactive transaction correction. Decide between **report-as-known-at-time** and **report-restated-with-corrections** per metric definition and accountability needs.

Never silently rewrite historical reports if that destroys explainability; equally, never retain raw personal data forever just for reconciliation.

### 17.4. Halt sharing when state is uncertain

If a conflict could send an **unrelated person's** address to a carrier or wrong preferences to a marketing vendor, consider **blocking the risky sharing action itself** until verified, rather than emitting values picked by unfounded heuristics.

## 18. Logs, audits, and evidence: avoid duplicating conflicts into superfluous data

### 18.1. Better log lines

Avoid:

```text
ERROR Conflict found:
sourceA={"email":"...", "address":"...", "phone":"..."}
sourceB={"email":"...", "address":"...", "phone":"..."}
```

Prefer:

```text
WARN event=data_conflict_detected
     conflict_ref=CONFLICT-TEST-032
     asset_ref=shipping.shipment_address
     field_id=delivery_address
     reason_code=DIFFERENT_ACTIVE_DELIVERY_ADDRESS
     decision=PENDING_VERIFICATION
     source_count=2
     schema_version=3
```

If `conflict_ref` can link to a real person, logs remain metadata requiring access limits, classification, and retention. Never use logs to store **dual raw copies** for debugging convenience.

### 18.2. What should correction audits record?

- Authenticated actor/service and valid role.
- Business object/field and purpose.
- Conflict/review reference, source version, and policy version.
- Decision, state, timestamp, outcome, and downstream correction reference.
- Permission-check evidence and recovery mechanisms per policy.
- Change rationale **as controlled codes or metadata**, without unneeded private notes.

Some investigations need finer evidence in time-bound, restricted stores under separate workflows. Never retain raw copies of every claim forever in application logs.

### 18.3. Do not overlook framework and SDK logs

Even when business services log only metadata, HTTP middleware, gateways, ORM SQL parameters, tracing baggage, exception messages, collector error logs, and APM can capture raw claims. Test **happy paths, conflict paths, timeouts, retries, DLQs, and exceptions**.

### 18.4. Bad-data reports should not hold real data

To prove a reconciliation engine detects conflicts, use **synthetic fixtures** and statistics by field/reason/version. When production inspection is required, only workflow-authorized staff may view real values; never paste raw record screenshots into tickets.

## 19. Retention, copies, and post-correction deletion

### 19.1. "Selecting the right source" does not automatically delete wrong copies

A successful update in Order DB may leave unchanged:

- Shipping Service's cache.
- Search indexes and data warehouses.
- Retry queues/DLQs carrying old payloads.
- Downloaded or partner-sent CSV exports.
- Error logs, APM, and archives.
- Backups, snapshots, and restores.
- Production dumps used in testing.
- Mappings or other pseudonymous profiles linked from wrong data.

Data maps and explicit correction workflows are needed wherever copies actually exist.

### 19.2. Distinguish historical data from superfluous data

An address snapshot at order placement may need retention to explain business decisions under approved purposes/conditions. Temporary files copying full customer profiles to debug a conflict generally do not.

Never invoke "accuracy" to justify keeping every data version forever. Evaluate retention by **purpose, obligations, access rights, impact, and deletability**.

### 19.3. Handling valid rectification/deletion requests

Reference workflow:

1. Verify request, subject/scope, and applicable conditions/exceptions.
2. Locate exact assets, fields, and relevant claims by purpose/time.
3. Determine current state, necessary history, and copies/recipients.
4. Execute correction/deletion or appropriate measures per policy.
5. Emit minimal events, sync downstream, and verify outcomes.
6. Handle failures/retries, track exceptions, and keep execution evidence.
7. When restoring old backups, reapply corrected/deleted/expired states before normal serving.

Never assume every request triggers immediate deletion everywhere; retention duties, exceptions, or technical constraints may require assessment. **Never declare completion without evidence across key storage points.**

### 19.4. Restoring backups can reintroduce conflicts

Yesterday's backup may hold old claims and older authority policy versions. Post-restore:

- Prevent old snapshots from overwriting later valid states/corrections.
- Replay or reconcile needed correction events/mappings from trusted sources.
- Verify lifecycles and lawfully expired/deleted data.
- Check keys/versions, permissions, and consumer reprocessing.
- Maintain runbooks and test restores using synthetic data.

## 20. Managing conflicting sources in analytics and dashboards

### 20.1. Do not turn a "golden record" into an unbounded personal profile

An analytics pipeline joining CRM, shipping, payment, and support to build the "most complete" profile can exceed reporting purposes. Choose **projections/aggregates tailored to analytical questions**, rather than building unified identity tables merely because joins are possible.

### 20.2. Separate missingness, conflicts, and invalidity

A summary table can display:

- `valid_records`;
- `missing_field_count`;
- `conflict_count`;
- `pending_verification_count`;
- `out_of_scope_count`.

These counts **need not expose lists of names/addresses** to everyone. Account for small groups and individual inference across filter combinations.

### 20.3. Do not silently drop records from reports without disclosing impact

If 10% of records are dropped due to missing info, delivery success rates over the remainder can skew. Quality gates must state **missing/conflict handling rules**, metric scope, and uncertainty so readers do not draw overconfident conclusions.

### 20.4. Metric definitions are a semantic source

Two "delivery success rate" dashboards may differ due to **denominators, cutoffs, or included statuses**. That is a metric-definition conflict, not necessarily corrupt source data.

Solution: metric contracts/versions, source lineage, and distinguishing report-as-of times rather than picking one winner without reviewing purpose.

## 21. Risk assessment and remediation prioritization

Not every conflict demands halting services or identical escalation. Evaluate:

| Criterion | Question |
|---|---|
| **Data category** | Does the field hold personal data, context-sensitive data, secrets, or critical business data? |
| **Decision impact** | Can values cause misdelivery, lost access, wrongful sharing, bad payments, or personal harm? |
| **Propagation** | How many systems/recipients/copies did it reach? |
| **Time sensitivity** | Is a decision immediate, or can it await verification? |
| **Confidence/evidence** | Are source/provenance authenticated with trusted version and timestamp? |
| **Reversibility** | How easily can mistakes be corrected or recalled? |
| **Likelihood** | Is the bug path frequent or exposed? |
| **Privacy impact** | Risk of profiling, address exposure, wrong subject, or out-of-purpose use? |
| **Availability** | Would blocking the decision disrupt essential services? |
| **Obligations** | Do processing conditions, rectification requests, or duties need review? |

### 21.1. Illustrative severity tiers

- **Low:** non-functional formatting differences with verified canonicalization.
- **Medium:** derived state mismatch where reports can pause or resync.
- **High:** differing active delivery addresses, permission/preference shifts, or externally shared data lacking verified source.
- **Context-critical:** signs of mixed identities/tenants, exposing another person's data, or large-scale unauthorized modification.

This is an **illustrative rubric**, not a legal scorecard or mandatory formula. Even a single record with severe personal impact warrants high priority.

### 21.2. Risk registers should separate inherent and residual risk

Record threat scenarios, proposed controls, implementation status, verification evidence, and remaining risk. Never lower risk ratings merely because a policy says "prefer CRM" before testing field- and purpose-scoped source authority.

## 22. Test matrix for conflicting sources

| Check | Scenario | Expected outcome |
|---|---|---|
| **Same semantics, different format** | Valid phone in two formats | No false conflict after versioned normalization |
| **Different purpose** | Profile address differs from order snapshot | Split context; do not overwrite snapshot |
| **Effective time** | Address edited after order locked | Use right value per stage |
| **Out-of-order events** | `DELIVERED` arrives before `IN_TRANSIT` | Valid state not rolled back |
| **Duplicate event** | Same event ID redelivered | Idempotent; no duplicate corrections |
| **Invalid actor** | Caller spoofs `verified=true` | Claim not promoted to verified |
| **Wrong tenant/object** | Tenant A claim targets Tenant B order | Rejected without leaking Tenant B data |
| **Missing/null/empty** | Absent, `null`, or empty string | Handled per contract, no guessing |
| **Consent/default** | Backend defaults true while preference UNSET | No fake affirmative evidence created |
| **Simultaneous updates** | Two updates against version 8 | CAS/optimistic lock detects conflict |
| **Source compromise** | Metadata/event from unauthorized source | Ignored regardless of timestamp, security finding logged if apt |
| **Identity collision** | Two users share name/phone | Identities not auto-merged |
| **Schema evolution** | Sensitive field added to DTO | Not auto-copied to reconciliation/analytics |
| **Source outage** | Authority registry/partner unavailable | Fallback avoids fail-open or bad overwrites |
| **Audit/logs** | Error carries fake canary sensitive marker | Raw payload absent from app/gateway/collector |
| **Recipient correction** | Address fixed after sending to Carrier A | Only authorized recipient notified per contract |
| **Warehouse lag** | CDC lags 2 hours | Stale replica distinguished from official conflict |
| **Export** | Download quality report | No raw PII when counts/reasons suffice |
| **Backup restore** | Restore snapshot predating correction | Correction state and retention/deletion reapplied |
| **Staging/test** | Run conflict cases with fixtures | No production dumps or production keys |
| **Retention** | Case closed and purpose ended | Temp data/copies disposed per policy |
| **Reopen case** | New evidence arrives post-resolution | Versioned workflow re-evaluates without blind overwrite |

### 22.1. Tests must inspect outputs and copies

A unit test on `resolve()` does not prove event consumers, DLQs, logs, vendors, or backups behave rightly. Run integration/end-to-end tests using **synthetic data** and boundary permissions.

### 22.2. Positive and negative tests

- **Positive:** verified source updates right field in right scope; authorized downstream gets right projection.
- **Negative:** wrong purpose/tenant, stale version, unverified claim, or wrong-recipient export denied.
- **Regression:** fixed bugs stay fixed across schema/SDK/consumer updates.
- **Lifecycle:** corrections and deletions survive backup/restore.

### 22.3. Evidence to retain

- Policy/authority matrix versions.
- Scoped data dictionary, contracts, DFDs, and lineage.
- Test cases, fixtures, code/schema versions, and environments.
- Decision audit metadata, actors, owners, and downstream statuses.
- Unchecked gaps/exceptions and review deadlines.

Never store real customer names, emails, phones, or addresses in test reports when dummy IDs and metadata suffice.

## 23. Quality metrics and alert thresholds

Systems need drift detection, yet **counting conflicts alone cannot explain accuracy**.

| Metric | Interpretation | Pitfalls to avoid |
|---|---|---|
| `conflict_rate` | Share of objects with conflicts in same scope/purpose | Lumping fields/sources with differing semantics |
| `false_conflict_rate` | Share of conflicts caused by format/lag/semantics | Overlooking genuine source tampering |
| `pending_verification_age` | Age of unresolved cases | Auto-resolving recklessly just to shrink queue age |
| `time_to_detect` | Detection time from triggering event | Unsynced clocks skewing measurements |
| `time_to_resolve` | Detection to verified resolution | Equating "ticket closed" with downstream fixed |
| `propagation_lag` | Latency from correction to consumer | Specify exact source/target and version |
| `reopen_rate` | Cases reopened due to new evidence/contract changes | Treating reopens as individual failure by default |
| `unauthorized_claim_rejections` | Claims rejected due to permissions/scope | Putting raw payloads into metric labels |
| `downstream_correction_coverage` | Mandatory recipients confirmed updated | Confusing "event emitted" with "applied" |
| `stale_backup_reappearance` | Bugs resurfacing post-restore | Needs lifecycle workflows and separate access |

### 23.1. Thresholds should depend on field/purpose

A 0.1% conflict rate on display names differs sharply from 0.1% on **active delivery addresses, identities, or permissions**. Base alert thresholds on impact, pipeline SLAs, allowable reconciliation windows, and evidence rather than one fixed percentage everywhere.

### 23.2. Monitoring must not create a second PII store

Metric labels should exclude `email`, `phone`, `customer_id`, or raw `address`. Use `asset_id`, `field_id`, `reason_code`, `source_type`, and reviewed dimensions; avoid high cardinality and identifying info.

## 24. End-to-end case study: four sources for a delivery address

### 24.1. System and purposes

An e-commerce platform has:

- **Customer Profile:** preferred address for future orders.
- **Order DB:** address snapshot when the customer placed the order.
- **Shipping Workflow:** active delivery address, adjustable per workflow.
- **Carrier Adapter:** adjustment feedback or execution status.
- **Analytics Warehouse:** delivery metrics, unneeded full addresses.
- **Support Tool:** verifies correction requests on tickets.
- **Logs/Backups/Staging:** copies for operations, recovery, and testing.

Primary purpose for processing addresses is **delivering the right shipment and contacting the right recipient**. A secondary purpose is **delivery success rate statistics**, needing only region codes/aggregates.

### 24.2. Timeline scenario

| Illustrative time | Source | Claim | Context |
|---|---|---|---|
| 09:00 | Order DB | Address A | Snapshot at order creation |
| 09:20 | Customer Profile | Address B | Default updated for future orders |
| 09:40 | Carrier Adapter | Address C | Partner sent adjustment request, unverified |
| 09:50 | Support Workflow | Address D | Authorized agent logged customer request, pending verification |
| 10:00 | Shipping Workflow | Address A | Official active delivery address still in use |
| 10:10 | BI Warehouse | Address A | Snapshot copy; BI actually needs only region codes |

**Address A/B/C/D** are all dummy labels, not real addresses. You cannot assume **D is latest so it wins**, or **Carrier knows ground reality so C wins**.

### 24.3. Classifying the claims

- **A in Order DB:** right in snapshot context, not automatically right for all later steps.
- **B in Profile:** right for future orders, must not auto-apply to active deliveries.
- **C from Carrier:** a **proposal** needing source authentication, assignment, and workflow validation.
- **D from Support:** may hold update authority, yet remains **unverified**.
- **A in Shipping Workflow:** current effective state under active policy; assess whether to hold delivery for adjustment.
- **A in BI:** may lag, though if BI only needs statistics it should **omit full addresses**.

### 24.4. Recommended decisions

1. Retain Snapshot A in Order History per appropriate purpose/retention.
2. Do not let B overwrite the active order.
3. Verify Carrier C matches the assigned partner and shipment; store restricted claim metadata.
4. Route C and D through delivery address verification at `PENDING_VERIFICATION`.
5. Depending on risk, withhold sending unverified new addresses to Carrier until decided.
6. Upon valid decision, update Shipping Workflow with **source_version**.
7. Notify correction only to the assigned Carrier and consumers truly needing the field.
8. Keep BI aggregated rather than copying all of A/B/C/D for comparison.
9. Audit logs, retries/DLQs, exports, and old copies; apply retention and correction workflows.
10. Record audit metadata, owners, assumptions, and handling of unresolved claims.

### 24.5. Risks to log

| Risk ID | Scenario | Impact | Control |
|---|---|---|---|
| `R-ADDR-01` | LWW lets Profile B overwrite order address | Misdelivery, lost integrity | Purpose scoping, order snapshots |
| `R-ADDR-02` | Carrier C lacks shipment assignment yet gets accepted | Unauthorized address exposure or edit | Identity/assignment checks |
| `R-ADDR-03` | Unverified D sent externally | Sharing inaccurate value | Risk-based verification gates |
| `R-ADDR-04` | BI retains A/B/C/D and customer IDs | Exposure beyond statistical purpose | Aggregation, field minimization |
| `R-ADDR-05` | Debug logs print both raw addresses | Secondary PII in collectors/vendors | Log allowlists, error/retry tests |
| `R-ADDR-06` | Old snapshot restore lets A beat post-correction state | Discrepancy returns | Restore reconciliation/versioning |

### 24.6. Design acceptance evidence

- Data dictionary separating `profile_default_address`, `order_address_snapshot`, and `active_delivery_address`.
- Authority matrix specifying sources and workflows per field.
- Test confirming Profile edits post-order do not alter snapshots.
- Test confirming unassigned Carrier submissions are rejected.
- Test confirming late old/new events do not trigger backward rollbacks.
- Test confirming unverified Support claims do not auto-publish.
- Test confirming analytics events exclude raw addresses.
- Test confirming logs/collectors contain no real payloads.
- Test confirming corrections reach only authorized recipients.
- Test confirming backup restores and expired copies follow policy.

## 25. Practice exercise: resolving conflicting sources for profiles and delivery

**Scenario:** A Spring Boot system manages customer profiles, shipments, email notifications, and a data warehouse. Users edit profile emails; old orders store email at checkout; Support logs a different email on a ticket; Email Provider reports a bounce; backend uses `DEFAULT 'UNKNOWN'` on contact fields; CDC lags and pushes old states. BI wants to "pick one single right email" for reporting.

### 25.1. Tasks

1. Write **purpose statements** for: account login/contact, old order notifications, support outreach, and BI reporting.
2. List which claims can **differ yet both be valid by time/purpose**, and which require verification.
3. Design a **data dictionary** for `account_email`, `order_notification_email_snapshot`, `support_contact_email_proposal`, and `email_delivery_status`.
4. Build an **authority matrix** by field, actor, effective time, and workflow—never rank one source across all fields.
5. Draw a DFD from Profile/Order/Support/Email Provider to reconciliation, notifications, BI, logs, backups, and staging.
6. Distinguish `MISSING`, `NULL`, `UNSET`, `UNKNOWN`, verified addresses, and bounced emails; avoid turning delivery failures into proof an address does not belong to the user.
7. Design **minimal provenance** metadata for two claims, including source ID/version, time, purpose, verification state, and owner, with zero real emails.
8. Propose handling for out-of-order or duplicate CDC events.
9. Design endpoints/DTOs **returning only needed fields** for Notification Service and aggregates for BI.
10. Write 8–12 test cases covering wrong accounts, stale events, defaults, concurrency, source spoofing, raw logging, corrections, vendors, and restores.
11. Analyze privacy impact if someone else's old email receives order details.
12. Build a **risk register** with qualitative likelihood/impact, controls, residual risk, owners, unknowns, and evidence.
13. Propose handling for misdirected data in logs, exports, vendors, and backups under authorized procedures.

### 25.2. Solution hints

**There is no "single right email" for all purposes.**

- Current account email belongs to **profile verification workflows**.
- Checkout email on old orders can be a **historical snapshot**.
- Support-proposed email may not yet be **verified or authorized to alter accounts**.
- Bounce events prove only **one failed delivery per provider status**, not that the address belongs to someone else.
- BI aggregating bounce rates does not need **all real emails** or merged customer identities.

**Condensed matrix:**

| Field/purpose | Value to use | Data to avoid using |
|---|---|---|
| Account login/verification | Workflow-governed and verified email | Email seen only in tickets lacking authority/verification |
| Order notifications | Recipient per order notification policy and contact status | All emails across every customer order |
| Ticket support | Authorized claim/provenance, verification-needed status | Auto-merging two accounts sharing a name |
| Bounce reporting | Time, error type, counts, or needed groupings | Lists of emails/raw payloads |
| Reconciliation | Source/version/purpose/time/status | Unrelated full customer profiles |

### 25.3. Example test

```text
Given:
  Account A verified current email E2.
  Order O holds earlier email snapshot E1.
  Support created claim E3 with verification=PENDING.
  Provider reported a bounce on a send to E1.

When:
  Email update event v11 arrives before event v10;
  consumer retries and BI requests metrics.

Then:
  current account email remains E2 per verified source;
  snapshot O is not rewritten merely because account changed;
  E3 does not auto-become verified;
  bounce does not auto-edit account email;
  Notification Service uses recipient per purpose/policy;
  BI receives only needed metrics, zero raw E1/E2/E3;
  logs contain no emails, tokens, or order details;
  correction/retention statuses have owners and evidence.
```

`E1/E2/E3` are dummy placeholders, not real contacts. Final answers must depend on actual system **policies/authority/processing conditions**, rather than treating the example as universal obligations.

### 25.4. Self-grading criteria

A passing solution:

- Does not conflate **latest value, majority value across sources, and authoritative value**.
- Scopes by subject, purpose, time, and field semantics.
- Includes `PENDING_VERIFICATION` workflows, source provenance, and version-safe updates.
- Proposes minimization **in reconciliation itself**, never copying raw data from all sources.
- Includes tests for bad permissions/tenants, event ordering, logging, exports, backups, and downstream corrections.
- Never invents universal legal retention periods, consent flows, or a single "true source" for all cases.

## 26. Common pitfalls

| Pitfall | Consequence | Better approach |
|---|---|---|
| "Latest value is always right." | Stale/retried events or new profiles overwrite valid snapshots | Use effective time, authority, and source versions |
| "Master source beats everything." | Wrong purpose/field ownership | Context-aware authority matrix |
| "Majority match means true." | Sources may all copy from one wrong origin | Inspect lineage and independent sources |
| "Matching name/email/phone means same person." | Wrongful identity merges expose another person's data | Subject/tenant verification and controlled matching |
| "Two different values always mean conflict." | Differing snapshots, units, or semantics | Data dictionary, temporal context |
| "NULL means user requested deletion." | Wrong PATCH/CREATE semantics | Presence contracts and provenance |
| "Default true means user confirmed." | Fabricates affirmative evidence | Tri-state and proper confirmation sources |
| "Central warehouse with all raw sources simplifies diffing." | Collects and retains data beyond purpose | Narrow-scope comparisons, minimal metadata |
| "Email hashes allow public joining." | Guessability and linkability remain | Protect identifiers, purpose-scoped linkage |
| "TLS/TDE guarantees accurate values." | Encryption does not solve business integrity | Verification, authorization, state transitions |
| "Just fix the source row." | Caches, exports, logs, vendors, and backups stay wrong | Lineage and downstream corrections |
| "Correction event emitted means everywhere is fixed." | Failing consumers, DLQs, offline, or stale permissions | Track acknowledgments/verification |
| "Conflict logs must store both raw copies." | Duplicates sensitive data | Reason codes and audit metadata |
| "Fix historical data only by overwriting." | Loses needed provenance/history | Separate current view, history, and retention |
| "Let analysts query every record to find bugs." | Over-access and overly broad purposes | Role/field/row controls, aggregates |
| "Ticket closed = conflict gone." | Stale data persists downstream or resurfaces | End-to-end tests and residual risk |
| "Missing source defaults to PUBLIC/UNVERIFIED OK." | Bypasses classification or publishes unverified info | Risk-based conservative fallback |
| "One conflict-rate threshold fits all data." | Overlooks severe individual harms | Tier impact by field/purpose |
| "Encrypted backups need no restore drills." | Restores stale states or lacks keys | Restore drills + correction/deletion reconciliation |
| "Staging production dumps with swapped emails are safe." | Behaviors/locations remain identifying | Synthetic fixtures and reviewed exceptions |
| "Fixing future bugs clears old logs automatically." | Archives, indexes, vendors/exports persist | Policy-driven historical remediation |
| "High-quality data means keeping all history." | Breaches minimization/retention | Retain only needed provenance/evidence |

## 27. Conflicting source implementation checklist

- [ ] Defined **business object, tenant, field, purpose, and effective time** before reconciling.
- [ ] Maintained a data dictionary separating semantics of identically named fields.
- [ ] Established an authority matrix by field/purpose/time and approval workflows.
- [ ] Distinguished data quality dimensions: accuracy, completeness, consistency, timeliness, validity, and provenance.
- [ ] Avoided mechanical LWW, master-source, majority-vote, or merge-all rules.
- [ ] Captured trusted provenance: source ID, actor/role, version, event/effective/recorded times.
- [ ] Refused unverified client-declared `verified`, `tenant`, `purpose`, or `source`.
- [ ] Versioned normalizations and tested they do not strip business semantics.
- [ ] Distinguished `MISSING`, `NULL`, `EMPTY`, `UNSET`, defaults, and genuine choices.
- [ ] Assessed risks of mixed identities, cross-tenant leakage, and re-identification.
- [ ] Implemented `PENDING_VERIFICATION`, `RESOLVED`, `DISPUTED`, and reopen workflows.
- [ ] Selected controls proportional to personal, security, business, and obligation impacts.
- [ ] Used **minimal** data for reconciliation—no copying full unrelated profiles.
- [ ] Separated permissions to read claims, propose, verify, edit, export, and audit.
- [ ] Enforced optimistic locking/idempotency, out-of-order checks, replay, and CDC lag handling.
- [ ] Enforced field/row/purpose projections on APIs/events/BI without serializing whole entities.
- [ ] Omitted raw claims, credentials, or unneeded personal info from conflict/error/retry logs.
- [ ] Audited gateways, SQL debug logs, tracing/APM, collectors, DLQs, and vendors on conflicts.
- [ ] Maintained correction paths across caches, indexes, analytics, exports, recipients, and approved copies.
- [ ] Backup/restore and deletion reconciliation prevent resurfacing wrong/expired data outside policy.
- [ ] Staging/test prefer synthetic data and avoid production keys/vaults by default.
- [ ] Clear owners/conditions for retention of claim history, review records, evidence, and copies.
- [ ] Positive, negative, concurrency, identity, wrong-purpose, source-spoofing, recovery, and lifecycle tests.
- [ ] Quality metrics exclude PII from labels and never treat % match scores as absolute proof.
- [ ] Risk register tracks unknowns, owners, residual risk, versions, and reassessment points.
- [ ] Review triggers cover new sources/fields, schema shifts, consent/defaults, vendors, purposes, keys, backups, or permissions.
- [ ] Correction/deletion workflows for valid requests reviewed against applicable obligations, without inventing universal legal rules.

**Takeaway:** **A conflicting source is a clash between assertions differing in origin, time, and purpose—not merely two cells with different values.** Proper handling starts with **data dictionaries, provenance, field/purpose/time authority, identity checks, and versioning**, followed by **controlled resolution and downstream verification**. In systems prioritizing classification and minimization, improving data quality **must never justify building excessive copy hubs**: collect and compare only what is needed, protect permissions/metadata/logs, and manage retention, corrections, and deletions across the entire lifecycle.
