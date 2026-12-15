# Duplicate data — Safely detecting and handling duplicate data

## 1. What is duplicate data and why does it impact data protection?

**Duplicate data** occurs when multiple records, events, or data objects represent the **same business entity or event** under defined criteria, whereas the system ought to retain or process a single canonical representation for that purpose. For example, a delivery order recorded twice after an API retry, or a customer having two profiles because name/contact details were entered in different formats.

In the **Accuracy and quality** chapter, duplicate data is first an **accuracy and integrity** issue: one customer counted as two people, one order counted twice in revenue, or a deletion request applied to only one of two profiles. In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, duplicates also impact **classification, minimization, sharing scope, masking, retention, deletion, logs, copies, and test data**.

Example: the same customer has two profiles:

~~~text
customers
CUST-0142 | tenant_A | "Nguyen Van An"  | contact_ref_1
CUST-0885 | tenant_A | "Nguyễn Văn An"  | contact_ref_1
~~~

The two rows appear related, yet **lack sufficient proof** to automatically conclude they are the same person. If verified as two profiles for the same subject, keeping both beyond need can cause:

- Sending duplicate notifications or counting two accounts in statistics.
- Inconsistent access permissions and data labels.
- One record receiving an address update while the other stays stale.
- One profile deleted upon request while the other still retains data.
- Data warehouses, CRMs, and vendors receiving duplicate info, expanding data footprint.
- Erroneous merges **assigning one person's orders or personal data to someone else**.

**The goal is not deleting everything that looks similar**, but defining what counts as duplicate, proving when merging is permitted, preventing new duplicates, and handling related copies across the lifecycle.

### Learning outcomes

After this lesson, learners can:

1. Distinguish duplicate records, duplicate events, duplicate deliveries, redundant copies, and legitimate repeated values.
2. Define business keys, tenant scopes, and domain-specific duplicate detection rules.
3. Design exact-match, normalized-match, and probabilistic/fuzzy-match checks with review thresholds.
4. Apply SQL techniques like `GROUP BY`, `ROW_NUMBER()`, unique constraints, and upserts in proper context.
5. Design idempotency for APIs, consumers, and batch/ETL to prevent retry-induced duplicates.
6. Merge records via workflows handling provenance, attribute conflicts, and authorization checks.
7. Analyze deduplication impacts on classification, purpose, permissions, copies, retention, and deletion.
8. Design tests and quality metrics without collecting or leaking additional personal data.

## 2. Cases that look alike yet do not mean duplicates

To handle duplicates properly, define the **entity/event unit** and **purpose** before comparing.

| Phenomenon | Example | Is it a duplicate to remove? |
|---|---|---|
| **Exact duplicate record** | Two rows sharing tenant, external event ID, and content representing one event | Usually yes, after constraint checks |
| **Semantic duplicate** | Two customer profiles with variant names/contacts, verified same person | Potentially, with sufficient evidence and authority |
| **Duplicate delivery** | Broker delivers same event ID multiple times due to at-least-once | Consumer must process idempotently |
| **Redundant copy** | Same data in staging, cache, warehouse | This is a copy; review storage minimization, not necessarily row merging |
| **Legitimate repetition** | Customer buys the same product twice | Two valid transactions, do not delete |
| **Shared attribute** | Two family members share a household phone number | Do not infer same person |
| **Coincidental match** | Two customers share the same full name | Insufficient evidence to merge |
| **Historical version** | Two address versions in change history | May require retention for audit/reconciliation |
| **Multi-valued relation** | One user holds multiple roles or multiple orders | Never wrongly DISTINCT/merge relationships |
| **Event recurrence** | `page_view` on each visit to the same page | Potentially valid independent events |

### 2.1. "Identical strings" and "same entity" are distinct claims

Two rows sharing `email` do not always represent one person; two rows with different `email`s can also belong to one person. Decisions depend on the domain: orders, legal entities, accounts, contacts, transactions, and notifications have **different uniqueness criteria**.

Before deduplicating, answer:

- Which entity needs uniqueness: `customer_profile`, `account`, `order`, `shipment`, or `event`?
- Unique within a **tenant**, provider, or entire platform?
- Unique at a point in time or across the whole lifecycle?
- Are there valid cases where one person holds two accounts?
- Must data be retained to prove history and transactions?
- Which constraints depend on purpose or contracts?

**Do not place global unique constraints** on email or phone number just to keep data "clean" if business allows shared contacts or multi-tenant accounts.

## 3. Taxonomy of duplicate errors by origin

| Origin | How it arises | Symptoms | Appropriate control |
|---|---|---|---|
| **Form/UI** | User clicks Submit twice | Close requests, identical intent | Disable duplicate submission + backend idempotency |
| **API retry** | Client times out and retries | Same idempotency key | Store outcome and return prior result |
| **Message broker** | At-least-once delivery, re-delivery after crash | Same event ID delivered repeatedly | Inbox/idempotent consumer |
| **ETL replay** | Backfill job reruns already-loaded period | Duplicate source event/business keys | Merge keys, checkpoints, replay strategy |
| **CDC/replication** | Snapshot + stream overlap | Same record/LSN across pipeline | Snapshot boundaries and ordering |
| **Manual entry** | Re-entered because search missed it | Similar names/contacts | Search-before-create and review |
| **Data migration** | Two source systems issue different IDs | Multiple profiles for one person | Identity resolution with provenance |
| **Normalization** | Unicode, whitespace, diacritics, number formats | Different strings, same canonical value | Controlled canonicalization |
| **Multi-source merge** | CRM and support both store contacts | Duplicate entities, differing metadata | Entity resolution and ownership |
| **Join fan-out** | One-to-many JOIN duplicates order rows | Row count inflates after JOIN | Check cardinality/proper aggregation |
| **Caches and indexes** | Rebuild fails to delete old keys | Duplicate search entries | Versioning, upserts, and cleanup |
| **Restore/rollback** | Snapshot restore replays past wrong milestone | Re-applies already-applied events | Restore gates and idempotent replay |

Distinguishing **source duplicates** from **query-induced duplicates** is vital. If `orders` has one row yet joining two `order_items` makes the order appear twice in results, never conclude the database holds two orders and delete an `order_item`.

## 4. Data accuracy, quality, and duplicate data

Duplicate data impacts multiple data quality dimensions:

| Dimension | Impact of duplicates | Example |
|---|---|---|
| **Uniqueness** | Multiple representations of the same business entity/event | One event ID appears 3 times |
| **Accuracy** | Values misrepresent reality | A customer is counted twice |
| **Consistency** | Duplicate records hold conflicting data | One profile holds old number, one holds new |
| **Completeness** | Multiple records exist yet all lack a key field | Neither profile holds valid consent |
| **Timeliness** | Outdated data gets chosen as canonical | Old address overwrites new address |
| **Validity** | Records fail standards or key requirements | Event lacks `source_event_id` |
| **Integrity** | Referential links break upon deletion/merge | Orders point to deleted profile |

### 4.1. Do not improve one metric by breaking another

Mass-deleting exact duplicate rows can boost uniqueness while destroying audit history or breaking foreign keys. Conversely, retaining history for valid obligations can yield multiple versions sharing a business key: in that case distinguish **version records** from **current active records** rather than deleting all but one.

### 4.2. Duplicate rates need clear denominators and scopes

Examples:

~~~text
duplicate_record_rate =
    number_of_extra_records_beyond_one_per_valid_business_key
    / number_of_records_in_scope

duplicate_key_group_rate =
    number_of_business_key_groups_with_more_than_one_record
    / number_of_valid_business_key_groups
~~~

These two rates differ and lack universal meaning without specifying **business key, tenant scope, point in time, validity criteria, and missing-value handling**.

## 5. Choosing a business key: prerequisite for deduplication

A **business key** is a combination of business attributes identifying an entity/event within a defined scope, unlike a **surrogate key** which is just a technical row ID.

| Object | Surrogate key | Potentially suitable business key | Notes |
|---|---|---|---|
| Order | `orders.id` UUID | `(tenant_id, external_order_ref)` | Source code must be unique per contract |
| Shipment | `shipment_id` | `(provider_id, provider_shipment_ref)` | Same order may have multiple shipments |
| Payment attempt | `attempt_id` | `(tenant_id, provider, provider_attempt_id)` | Do not merge valid separate payment attempts |
| Event | `event_row_id` | `(source_system, source_event_id)` | Distinguish new events from re-deliveries |
| Customer profile | `customer_id` | Often lacks a simple global key | Requires entity resolution decisions |
| Ticket | `ticket_uuid` | `(tenant_id, external_ticket_id)` | Duplicate ticket content ≠ same case |

### 5.1. Keys must be scoped

`order_number = 1001` can validly exist in Tenant A and Tenant B. Uniqueness on `order_number` alone can cause collisions or leak the existence of another tenant's order via creation errors.

Consider:

~~~text
business_key = (source_system, tenant_id, external_order_ref)
~~~

If `source_system` and `tenant_id` are trusted verifiable components, a unique constraint on all three prevents accidental duplicate external IDs **within the right source scope**.

### 5.2. Missing/NULL business keys

A `NULL` does not equal another `NULL` in standard SQL semantics. Never write `GROUP BY COALESCE(email, 'UNKNOWN')` and merge all emailless profiles into one customer.

When a business key is mandatory, **enforce NOT NULL** or quarantine keyless records. If no key is possible, match on other attributes with a review workflow—never force merges without evidence.

### 5.3. Business keys can change

Phone numbers, emails, names, and addresses can change, be recycled, or be shared. Avoid picking them as immutable canonical keys for human beings unless business semantics justify it. Systems can use stable internal IDs, treating email/phone as **signals for candidate duplicates** subject to extra verification.

## 6. Exact duplicates: detecting duplication by key and content

Exact duplicates are usually clearest when contracts stipulate an event occurs only once.

Suppose a staging table:

~~~text
raw_order_events(
  ingest_id,
  tenant_id,
  source_system,
  source_event_id,
  order_ref,
  event_type,
  payload_hash,
  observed_at,
  ingested_at
)
~~~

If `(tenant_id, source_system, source_event_id)` must be unique, find duplicated groups:

~~~sql
SELECT
    tenant_id,
    source_system,
    source_event_id,
    COUNT(*) AS copies_count
FROM raw_order_events
WHERE source_event_id IS NOT NULL
GROUP BY tenant_id, source_system, source_event_id
HAVING COUNT(*) > 1;
~~~

**Reading results:** the query finds **repeated key groups** under contract assumptions. It does not prove payloads match or merging is safe: two events sharing an ID yet differing in content may indicate **source bugs, ID reuse, attacks, or corruption**.

### 6.1. Same ID, different payload

If a repeated event ID carries two different payload hashes, never blindly pick the "newer" one. Instead:

1. Quarantine the conflicting group per policy.
2. Inspect contract version, producer, timestamp, ordering, and signatures if present.
3. Determine whether the ID was reused or an update error occurred.
4. Apply the action approved by the authoritative owner.
5. Retain audit metadata sufficient for investigation without copying unnecessary raw PII.

Content hashes help detect **whether changes occurred**, yet matching hashes are not absolute legal proof of the same entity, and hashes of personal data remain linkable.

### 6.2. Principle on legitimate repeated values

Identical `order_total`, `customer_id`, or close timestamps do not suffice to call records duplicates. One customer can place two identical orders within a minute. Merge only when business key/idempotency context shows two records represent a single action.

## 7. SQL ROW_NUMBER to select canonical candidates without hasty deletion

One way to pick a representative row inside a duplicate group:

~~~sql
WITH ranked AS (
    SELECT
        ingest_id,
        tenant_id,
        source_system,
        source_event_id,
        payload_hash,
        observed_at,
        ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, source_system, source_event_id
            ORDER BY observed_at DESC NULLS LAST,
                     ingested_at DESC,
                     ingest_id DESC
        ) AS rn
    FROM raw_order_events
    WHERE source_event_id IS NOT NULL
)
SELECT *
FROM ranked
WHERE rn > 1;
~~~

Here `rn > 1` only produces a **list of secondary rows under an illustrative ranking rule**. Do not run `DELETE` just because `rn > 1`:

- Events may carry authorized revisions/corrections.
- Client-supplied `observed_at` may be untrustworthy.
- Differing payloads may require review.
- Some rows may already be referenced by downstream jobs.
- Audit obligations may require retaining event history.

**Canonical selection must be deterministic with explicit tiebreakers**, or two runs may select different records. For human profiles, never use `ROW_NUMBER` by latest date as verification of "same person."

### 7.1. Preview first, execute second

Risk-reducing workflow:

~~~text
Detect candidate groups
    -> inspect key/payload conflicts
    -> classify impact and authorized scope
    -> choose canonical rule
    -> dry-run on synthetic/protected test data
    -> approve remediation
    -> migrate references / handle duplicates
    -> verify quality + rights + lifecycle
~~~

A SQL query deleting N rows **does not confirm success** if BI reports, APIs, search, or deletion requests still hold broken references.

## 8. Preventing duplicates at the database: unique constraints and UPSERT

Preventing duplicate creation is usually far less risky than cleaning up propagated duplicates.

### 8.1. Unique keys for objects with trusted business identifiers

PostgreSQL example:

~~~sql
CREATE TABLE external_orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    source_system TEXT NOT NULL,
    external_order_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_external_order_per_source
        UNIQUE (tenant_id, source_system, external_order_ref)
);
~~~

**Preconditions:** the organization verified `external_order_ref` is genuinely unique per order within that source and tenant. If a source reuses codes by period, add the corresponding business-key component. Do not copy this constraint blindly across every domain.

### 8.2. Conditional upsert

~~~sql
INSERT INTO external_orders (
    id, tenant_id, source_system, external_order_ref, status
)
VALUES (
    :new_id, :trusted_tenant_id, :source_system,
    :external_order_ref, :status
)
ON CONFLICT (tenant_id, source_system, external_order_ref)
DO NOTHING;
~~~

`DO NOTHING` fits when duplicate means "already recorded" and no update is needed. It **does not verify** the new payload matches the old payload. For transactional or payment events, handle **same key + different payload** per explicit conflict policy rather than silently dropping info.

If using `DO UPDATE`, define:

- Which fields may change.
- Version/ordering/concurrency conditions.
- Whether `tenant_id`, owner, or classification may change.
- Whether accurate values could be overwritten by stale data.
- Whether before/after audit and actor permissions are required.

### 8.3. Unique NULLs, soft deletes, and historical data

In PostgreSQL and many SQL DBs, traditional unique constraints have special `NULL` semantics allowing multiple NULLs. PostgreSQL supports `NULLS NOT DISTINCT` on newer versions—use only if business semantics genuinely treat NULLs as equal.

With soft deletes, a partial unique index like "unique only when `deleted_at IS NULL`" fits some entities, yet allows re-creating the same code once an old record is soft-deleted. Analyze identity, retention, restores, and whether key reuse is permitted before adding partial indexes merely to bypass constraints.

### 8.4. Constraints do not replace authorization

A unique violation can reveal that an ID or email already exists. Limit error messages, apply appropriate rate limiting, and prevent users from inferring another tenant's data via detailed DB error messages. CREATE/UPDATE permissions must still check actor, tenant, and purpose.

## 9. API idempotency: retries without duplicate transactions

A request may succeed on the server while the client sees a timeout. When the client retries, the system must tell **same intent** apart from **valid new transaction**.

### 9.1. Idempotency key

An order-creation API might accept:

~~~text
POST /orders
Idempotency-Key: idem-test-7f21

body: {
  tenant_ref: "TENANT-TEST-A",
  cart_ref: "CART-TEST-42",
  delivery_option: "STANDARD"
}
~~~

Idempotency keys must be **scoped properly by principal/tenant/operation**; never assume random keys replace authorization. The backend persists request state and outcome for a business-appropriate duration.

| Scenario | Appropriate behavior |
|---|---|
| New key, valid payload | Execute exactly once per contract |
| Same key, same payload, already completed | Return recorded outcome, create no second order |
| Same key while request is in flight | Block/wait or return in-progress status per design |
| Same key with different payload | Return conflict; never silently create or alter order |
| Key expired | Needs clear policy on retries, reuse, and consequences |
| Key from another tenant | Never share outcome/data; still authenticate and authorize |

### 9.2. Safe handling pseudocode

~~~text
function createOrder(request, principal):
    authorize(principal, action="orders.create", tenant=request.tenant)
    key = requireValidIdempotencyKey(request.header)
    scope = (principal.tenantId, principal.subjectId, "orders.create", key)
    payloadDigest = computeSafeCanonicalDigest(request.businessPayload)

    transaction:
        state = lockOrInsertIdempotencyRecord(scope, payloadDigest)

        if state.existsWithDifferentDigest:
            return CONFLICT

        if state.completed:
            return authorizedReplayOfStoredOutcome(state)

        if state.inProgressByAnotherRequest:
            return RETRY_LATER_OR_WAIT

        order = createOnceWithBusinessConstraints(request, principal)
        persistOutcomeAndMarkCompleted(scope, order.reference)

    return minimalOrderResponse(order)
~~~

This is **pseudocode**, not production code. Distributed systems may require transactions/outbox/sagas; API keys alone cannot claim end-to-end exactly-once. Handle crashes around commits, timeouts, and side effects like sending emails, payments, or creating shipments.

### 9.3. Do not log unneeded bodies or idempotency tokens

Idempotency keys, references, and digests can remain sensitive metadata. Never store raw credit card/payment fields or request bodies in idempotency tables just for comparison. Safer digests must account for data guessability to prevent leaks via exposed hashes.

## 10. Message brokers: at-least-once and idempotent consumers

Many brokers and pipelines **redeliver the same event** after timeouts, consumer crashes, or rebalances. "Received twice" does not mean "two business events."

### 10.1. Minimal event envelope

~~~json
{
  "eventId": "evt-test-1042",
  "eventType": "shipment.delivered",
  "sourceSystem": "shipping-platform",
  "tenantRef": "TENANT-TEST-A",
  "shipmentRef": "SHIP-TEST-42",
  "eventVersion": 3,
  "occurredAt": "2026-11-30T08:00:00Z"
}
~~~

Real events need classification by payload and purpose. This example **omits** customer names, emails, phones, or addresses because a consumer counting completed shipments does not need them.

### 10.2. Per-consumer inbox/dedup registry

~~~text
function onMessage(message):
    validateTrustedProducerAndSchema(message)
    authorizeProcessingPurpose(message)

    transaction:
        inserted = insertInboxIfAbsent(
            consumerName, message.sourceSystem, message.eventId
        )

        if not inserted:
            return ACK_ALREADY_PROCESSED

        updateBusinessStateIdempotently(message)
        writeMinimalOutboxEventIfNeeded(message)

    return ACK_SUCCESS
~~~

Important:

- `insertInboxIfAbsent` and business state updates must be synchronized **within the same transactional boundary**, or have equivalent recovery design.
- If the consumer triggers external side effects, apply idempotency at the **external target** or use separate outbox/workflow mechanisms.
- Inbox keys must be scoped by source and consumer to avoid collisions.
- **Dedup windows** must cover replay/retention windows and potential late events.
- Do not purge inbox keys too early if replays can reapply old events.
- Any reused event ID with conflicting payloads must follow conflict policy, never silently ACK as an exact duplicate.

### 10.3. Late arrivals and event ordering

A shipment may emit `IN_TRANSIT`, `DELIVERED`, and then a delayed retry of `IN_TRANSIT`. Idempotency by event ID **does not prevent state regression** when those are two distinct events. Check trusted version/sequence/timestamps and transition rules.

~~~text
if incoming.eventVersion <= stored.lastAppliedEventVersion:
    ignoreAsStaleOrReview(incoming)
else:
    validateAllowedStateTransition()
    applyAndRecordVersion()
~~~

Event versions may be guaranteed by producers per aggregate; without that guarantee, use another ordering model. Never assume a larger `ingested_at` means truer content.

## 11. ETL, batch, CDC, and duplicate errors from JOINs

### 11.1. Batch replay

A job re-running a monthly period may append duplicate rows if it uses `INSERT` without a merge key or partition strategy.

Approaches:

- Choose clear business keys and ingestion IDs.
- Use `MERGE`/upsert matching engine semantics.
- Maintain checkpoints and idempotent backfills.
- Separate snapshot sources from CDC streams.
- Inspect staging data after job failures/retries.
- Check data held in queues, landing buckets, and DLQs.

Never truncate-and-reload when audit obligations, access rules, or active queries exist without designing safe transitions.

### 11.2. JOIN fan-out is not source record duplication

Suppose:

~~~text
orders:
ORD-1, total=100

order_items:
ORD-1, ITEM-A
ORD-1, ITEM-B
~~~

Query:

~~~sql
SELECT o.order_id, o.total, i.item_id
FROM orders o
JOIN order_items i ON i.order_id = o.order_id;
~~~

Returns two rows containing `ORD-1`, representing **two valid item relationships**. Computing `SUM(o.total)` post-JOIN would double-count revenue. The fix is **choosing the right grain or pre-aggregating properly**, not deleting the second item.

Example:

~~~sql
SELECT SUM(total) AS total_revenue
FROM orders
WHERE status = 'COMPLETED';
~~~

When reports filter by item conditions, define order-level vs. item-level grain explicitly, using `EXISTS`, pre-aggregation, or another semantics-preserving strategy.

### 11.3. Cardinality checks

~~~text
source_order_rows = count_distinct_orders(orders)
joined_order_rows = count(joined_result)
joined_distinct_orders = count_distinct_orders(joined_result)

if joined_order_rows > joined_distinct_orders:
    investigate_expected_one_to_many_relationship()
~~~

Row growth after a JOIN can be valid; **alert when it violates the contract**, rather than automatically flagging every fan-out as duplicate data to delete.

## 12. Normalization and canonicalization — standardizing before matching

Many records "look different as strings" due to representation variance. Yet faulty normalization can also make two distinct entities look identical.

| Data type | Common variants | Approach |
|---|---|---|
| Unicode | Composed vs. decomposed characters | Tested Unicode normalization |
| Names | Diacritics, whitespace, casing | Normalize to generate candidates; never treat matching names as proof of identity |
| Emails | Casing, whitespace | Evaluate domain, provider semantics, and linkability |
| Phones | Domestic/international prefixes, spaces | Normalize per country/context; validate numbers |
| Addresses | Abbreviations, component order | Normalize per language/locality, combine with other evidence |
| Product codes | Hyphens, leading zeros | Follow canonical codes and source contracts |
| Timestamps | Offsets and timezones | Convert comparison anchors while keeping business semantics |
| Units | kg/g, VND/other units | Versioned conversions and rounding rules |

### 12.1. Email is not an all-purpose business key

Do not blindly strip dots, plus-tags, or case differences across all email providers: those semantics **vary by provider** and some addresses are shared. Use justified normalization, limit processing purpose, and never use email as an absolute human identifier.

### 12.2. Unicode and Vietnamese

The name `Nguyễn Văn An` can be encoded in Unicode NFC (precomposed) or NFD (combining marks). Unicode normalization makes comparisons consistent, yet:

- Stripping all diacritics can collapse **two distinct valid names** into one string.
- Given-name and middle-name order can vary.
- One person can change names.
- Many people share the same full name.

Hence **normalized names should serve only as a matching feature**, never an automatic merge command for customer profiles.

### 12.3. Do not log extra plaintext due to normalization

If sensitive names/emails are already present, normalization creates another linkable representation. Treat it as **protected data**—restrict permissions, retention, and keep raw/normalized values out of routine logs or tickets.

## 13. Fuzzy matching and entity resolution

When no trusted business key exists, systems may need **entity resolution**: deciding whether two records represent the same person, organization, or business entity.

Typical workflow:

1. **Blocking/candidate generation:** group likely duplicate candidates rather than comparing every pair.
2. **Feature computation:** compute similarity across permitted attributes (name, contact, address, links, source ID, context).
3. **Scoring:** rules or models estimating match likelihood.
4. **Thresholding:** split into high-confidence, ambiguous, and non-match.
5. **Human review:** resolve uncertain zones under proper authority.
6. **Merge/Link decision:** persist decision, provenance, and rationale.
7. **Monitoring:** track false merges, missed matches, and drift as data evolves.

~~~mermaid
flowchart TD
    A["Records from approved sources"] --> B["Normalize inside protected zone"]
    B --> C["Candidate blocking<br/>reduce pair comparisons"]
    C --> D["Feature matching<br/>per purpose and permissions"]
    D --> E{"Confidence + risk"}
    E -->|"High confidence<br/>per policy"| F["Approved automatic link<br/>if valid"]
    E -->|"Uncertain"| G["Human review<br/>minimal evidence"]
    E -->|"Non-match"| H["Keep separate"]
    G --> I{"Decision"}
    I -->|"Same entity"| J["Merge/link plan<br/>provenance + permissions"]
    I -->|"Different"| H
    F --> J
    J --> K["Downstream remediation<br/>test + audit + lifecycle"]
~~~

### 13.1. Confidence does not replace evidence and authority

A model returning score 0.97 **does not automatically mean a 97% probability of correctness** unless calibrated and tested on representative data. Especially for personal data, the harm of a **false merge** can far exceed missing a duplicate: User A may see User B's transactions or have wrong history attached to their account.

### 13.2. Risk-based thresholds

| Matching outcome | Reference handling |
|---|---|
| Certain match on verified keys | Auto-handle if domain policy allows |
| Strong supporting evidence yet uncertain | Route to review, do not open access |
| Similar name lacking verified identifiers | Keep separate, require additional evidence |
| Two profiles with same name in different tenants | Never cross-merge without authority and purpose |
| Match conflicts on sensitive data | Escalate, maintain conservative protection |
| Detector flags "candidate duplicate" | Record suspected status, do not mark confirmed |

Never apply the same threshold to **event replays** and **human profiles**; the consequences of a wrong merge differ vastly.

### 13.3. Privacy when running matching

Entity resolution often combines data across sources, risking creating **richer profiles**. Before running:

- Confirm approved purpose and recipients.
- Use only attributes genuinely needed for matching.
- Keep processing in authorized zones; limit raw exports and notebooks.
- Do not widen read access merely because two datasets sit in the same warehouse.
- Limit retention of candidate pairs/features and review evidence.
- Log matcher versions and decisions without copying whole profiles into tickets.

**Matching to fix duplicates does not grant permission to use linked profiles for marketing or new analytics purposes.**

## 14. Merge, link, and golden records — not always deletion

For customer data, three distinct handling paths exist:

| Action | Meaning | When potentially appropriate |
|---|---|---|
| **Ignore replay/duplicate event** | Discard redelivery of the same event | Event ID and semantics verified |
| **Link records** | Both records remain while referencing a verified entity | Need to preserve source/contracts or system history |
| **Merge records** | Create/select canonical profile and migrate links | Business needs single current profile with conflict rules |
| **Retain separate** | Keep two separate profiles | Insufficient proof or valid business reason |
| **Quarantine** | Hold for reviewer decision | Conflicts in identity, permissions, purpose, or sensitive info |

### 14.1. What is a golden record?

A **golden record** is the canonical representation used for an entity in a specific business context. It may combine attributes from multiple sources yet must track **provenance**—where each field came from, who approved it, which version, when updated, and trust level.

Example, two sources:

~~~text
CRM:
  customer_ref: CRM-42
  phone: contact_ref_old
  address: address_ref_new
  verified_at: 2026-10-10

Support:
  customer_ref: SPT-105
  phone: contact_ref_new
  address: address_ref_old
  verified_at: 2026-11-20
~~~

Do not pick **all of Support** merely because `verified_at` is newer. Phone and address may have been verified under different criteria. Some attributes may require re-confirming with the subject or checking trusted sources per policy.

### 14.2. Field-level survivorship rules

| Attribute | Rule to consider | Notes |
|---|---|---|
| `tenant_id` | Never auto-change/merge tenants | Security boundary takes top priority |
| `customer_id` | Pick canonical ID per registry and provenance | Keep controlled alias mapping |
| `contact_channel` | Use only verified and permitted contacts | Never guess truth from timestamps alone |
| `delivery_address` | Depends on shipment/usage milestone | Historical addresses may be needed for reconciliation |
| `support_consent_or_preference` | Requires provenance, purpose, and expiration | Never "pick the broadest consent" |
| `classification` | Assess sensitivity of merged output | Do not downgrade labels when picking canonical record |
| `retention` | Check separate obligations of each source/field | Do not extend all data to the longest-lived record |
| `security_notes` | Restrict permissions and reclassify | Never pull security content into general profiles |

**Never default to "newest wins" for every attribute.** When values conflict, record verification-needed status rather than synthesizing plausible-looking unverified data.

### 14.3. Merging can unintentionally expand permissions

If Profile A is readable only by Support Team A while Profile B belongs to a different purpose, merging both into a golden record and exposing it to Team A can disclose B's data out of scope. Design **field/record-level provenance, purpose restrictions, and tenant/actor scope** before merging.

### 14.4. When should you only link?

Sometimes two sources must retain separate identities:

- CRM and accounting use distinct codes under contracts.
- Records carry audit evidence disallowing historical edits.
- One customer validly holds multiple accounts.
- Parent/child or household relationships are not one person.
- Original IDs must remain traceable for downstream deletion, correction, and notifications.

**Linking** eliminates duplicate counting in reports without deleting source records; still, alias/link tables remain identity-linkable data requiring classification, access controls, and lifecycle limits.

## 15. Approved and traceable duplicate-handling workflow

A safe workflow includes:

1. **Define uniqueness policy:** business entity, key, tenant scope, and valid repetitions.
2. **Detect:** generate candidate pairs/groups from authorized sources.
3. **Classify:** exact replay, data-entry duplicate, fuzzy identity, join fan-out, copy redundancy.
4. **Assess impact:** check business state, permissions, labels, purposes, recipients, FKs, exports, and retention obligations.
5. **Verify evidence:** verify matches/conflicts; handle false positives and missing info.
6. **Decide:** ignore, link, merge, quarantine, or keep separate under proper authority.
7. **Prepare execution:** pick canonical, mapping, rollback/compensation plan, reference migrations.
8. **Apply safely:** use transactions/idempotency where possible, control concurrency.
9. **Propagate:** update caches, indexes, BI, CRM, search, vendors, and deletion/lifecycle requests.
10. **Verify:** query assertions, permissions, data quality, audits, and target statuses.
11. **Prevent recurrence:** fix APIs, unique keys, message consumers, or ETL sources.
12. **Review metrics:** track false merges, duplicate recurrence, and remediation backlog.

~~~mermaid
flowchart TD
    A["Detect candidate duplicate"] --> B["Check business key<br/>tenant + purpose"]
    B --> C{"Duplicate type?"}
    C -->|"Clear event replay"| D["Idempotency / ignore duplicate"]
    C -->|"Join fan-out"| E["Fix grain and query logic"]
    C -->|"Possible identity duplicate"| F["Evidence + classification<br/>privacy risk review"]
    F --> G{"Sufficient evidence?"}
    G -->|"No"| H["Quarantine / human review"]
    G -->|"Yes"| I{"Merge or link?"}
    I --> J["Canonical + survivorship plan"]
    J --> K["Reference migration<br/>audit + rollback/compensation"]
    K --> L["Downstream sync<br/>access, index, cache, BI"]
    L --> M{"Verification PASS?"}
    M -->|"Not yet"| N["Open remediation + retry"]
    M -->|"Yes"| O["Close case + prevent recurrence"]
    D --> O
    E --> O
~~~

### 15.1. Do not delete before reviewing references

A `customer_id` can appear in:

- `orders.customer_id` and `payments.customer_id`.
- Support tickets/chats, notifications, subscriptions.
- Warehouses or feature stores.
- Search/vector indexes and caches.
- Vendor exports and partner systems.
- Logs, audit histories, and backups.

Deleting a duplicate record before handling mappings can break relationships, orphan transaction history, or cause synced sources to recreate the profile.

### 15.2. Illustrative decision record

~~~yaml
dedup_case_id: dup-review-2026-014
entity_type: customer_profile
scope:
  tenant_ref: TENANT-TEST-A
  source_systems: [crm, support]
candidates:
  - customer_ref: CRM-42
  - customer_ref: SPT-105
matching:
  result: confirmed_same_entity
  evidence_refs:
    - protected-review/dup-review-2026-014/verification
  matcher_version: match-v3
  reviewer_role: data-steward
decision:
  action: link_then_merge_current_profile
  canonical_ref: CRM-42
  link_ref: SPT-105
  conflict_resolution_status: reviewed
  tenant_boundary_review: passed
  purpose_and_recipient_review: required
execution:
  relationship_migration: pending
  access_policy_review: pending
  downstream_verification: pending
  backup_restore_plan: required
closure:
  status: open
  owner: customer-data-owner
~~~

Do not copy real full names, emails, phones, or account info into ticket metadata when **protected references** suffice. `confirmed_same_entity` here assumes verified evidence; never assign this status solely because a model score crossed a threshold.

## 16. Merging while preserving integrity, history, and recoverability

### 16.1. Ref mapping plan

Before merging, map out:

~~~text
alias_mapping:
    SPT-105 -> CRM-42

affected references:
    support_tickets.customer_ref
    orders.customer_ref
    notification_preferences.customer_ref
    analytics_customer_mapping.customer_ref
    search_index.customer_ref
~~~

You do not necessarily **update every historical record** to the canonical ID. For audit data or external source systems, you can keep original IDs and join via a provenance-backed alias table. The choice depends on business correctness and retention needs.

### 16.2. Guarding against concurrent merges

If two reviewers merge the same profiles in opposite directions concurrently, they can create alias cycles or split-brain identities. Enforce:

- Versioning/optimistic concurrency on cases and entities.
- Appropriate locks or transactions on mappings.
- Checks preventing alias cycles.
- Rules blocking unauthorized cross-tenant merges.
- Idempotent merge operations on retry.
- Compensation plans if downstream updates fail partially.

Pseudocode:

~~~text
function executeApprovedMerge(case):
    require(case.decision == APPROVED)
    requireAuthorizedOperator(case.operator, case.scope)
    requireNoUnresolvedIdentityConflict(case)

    transaction:
        verifyExpectedEntityVersions(case)
        assertSameAuthorizedTenantScope(case.candidates)
        createImmutableMergeDecision(case)
        writeAliasMappingWithoutCycles(case.alias, case.canonical)
        updateApprovedCurrentReferences(case)
        enqueueDownstreamJobsWithIdempotencyKey(case.id)

    return "MERGE_APPROVED_PENDING_DOWNSTREAM_VERIFICATION"
~~~

In distributed architectures, `transaction` above is a **logical boundary**; DB, search index, SaaS, and broker cannot commit atomically together. Use outbox, retries, idempotency, per-target state tracking, and compensation as needed.

### 16.3. Unmerging and fixing wrong decisions

Not every merge is right. If later evidence shows two profiles belong to two different people, ensure capability to:

1. Identify original records and sources.
2. Split mappings under authorized control.
3. Audit mislinked transactions and granted permissions.
4. Fix derived data, caches, search, and reports.
5. Assess whether disclosure or erroneous business decisions occurred.
6. Keep audit history of both the decision and subsequent fix without erasing trails.

Never promise "complete unmerge" when external recipients or executed actions cannot be reliably reversed; clearly report what remains unverifiable.

## 17. Duplicate data, classification, and access permissions

Duplicate data still requires **classification based on actual content**; merging never automatically lowers sensitivity.

For instance, Profile A is Confidential containing customer codes, while Profile B is Restricted containing contact numbers and support notes. A golden record combining A and B can produce a **more sensitive** dataset due to information linkability.

### 17.1. Dimensions requiring separate review

| Dimension | Question during dedup/merge | Control |
|---|---|---|
| **Classification** | Is the result more sensitive than individual sources? | Reclassification with evidence |
| **Actor/row scope** | Should viewer of A see B? | Tenant/owner/assignment enforcement |
| **Field scope** | Which fields does operations actually need? | Projection/masking, do not auto-open full profile |
| **Purpose** | Does newly linked data fit the old purpose? | Purpose change review if different |
| **Recipient** | Which data mart/vendor receives mappings or merged profiles? | Data map and recipient review |
| **Consent/permission metadata** | Which permissions/preferences remain valid? | Provenance, never pick "broadest" |
| **Retention** | Do sources/fields carry distinct retention duties? | Lifecycle by asset/field and source |
| **Audit** | What evidence explains the merge? | Immutable decision metadata, least privilege |

### 17.2. Never blindly deduplicate cross-tenant

One person can exist in two tenants with the **same email**, yet cross-tenant data typically carries separate access boundaries and purposes. Linking identities platform-wide can reveal to Tenant A that the user transacts with Tenant B.

Even when an internal identity service needs cross-tenant mapping, it requires a completely different **purpose, scope, authority, and safeguards** than an ordinary CRM report.

### 17.3. Do not put full match evidence onto dashboards

Reviewers may need restricted-access evidence to verify identity; analysts only need duplicate group counts by source. Serve **aggregated dashboards** and restrict detailed evidence access to authorized reviewers inside the workflow.

## 18. Duplicate data and data minimization in analytics

Duplicate events or entities skew metrics:

- **Conversion:** retries yield two conversions instead of one.
- **Revenue:** JOIN fan-outs or duplicate orders inflate revenue.
- **Unique customers:** one person with two profiles is counted twice without proper identity resolution.
- **Support tickets:** retries create two tickets, inflating backlogs.
- **Fraud/model features:** identical behavior counted repeatedly.
- **Retention reports:** multiple copies make "deleted" counts misleading.

### 18.1. Distinguishing event counts and unique entities

~~~sql
SELECT
    report_month,
    COUNT(*) AS source_event_rows,
    COUNT(DISTINCT source_event_id) AS distinct_events
FROM authorized_order_event_summary
GROUP BY report_month;
~~~

This query works **if** `source_event_id` is trustworthy and non-NULL. It does not solve two different IDs representing one business action, or two valid events on the same order.

Metrics must specify **grain**:

~~~text
event_count: unique events by source event ID
order_count: unique orders by business order identity
payment_attempt_count: valid payment attempts
unique_customer_count: unique subjects under approved identity resolution
~~~

**Do not use `COUNT(DISTINCT customer_id)` to claim real person counts** if the system allows multiple profiles per person. Conversely, never merge customers on shared phone numbers just to boost "unique quality" KPIs.

### 18.2. Minimizing data for dedup reporting

A quality dashboard may only need:

~~~text
report_month
source_system
tenant_group
candidate_duplicate_groups
confirmed_duplicate_groups
false_merge_cases
remediation_pending
~~~

No need to send email lists, phone numbers, or raw match evidence to BI when the goal is simply tracking quality.

### 18.3. Identity resolution for analytics is a separate use case

When marketing wants to "unify all accounts to understand behavior", that is not necessarily the original purpose of **fixing duplicate bugs**. Review purpose, permissions, necessity, recipients, data linkage, and retention. Never treat a canonical ID table as license to aggregate all personal histories.

## 19. Retention and deletion across duplicate profiles

Data deletion tasks can fail if they only know one `customer_id` while duplicate/alias profiles, data marts, or external copies persist.

### 19.1. Handling valid requests

1. Verify the subject and request scope under proper workflows.
2. Look up **verified identifiers/aliases** belonging to that subject within authorized scope.
3. Separate data to delete/restrict from data with valid retention obligations.
4. Trace downstream locations: CRM, warehouse, support, caches, indexes, vendors, exports.
5. Enforce deletion/restriction at each target with retries and verification.
6. Prevent re-ingestion from recreating profiles from sources or retry queues.
7. Manage backups per approved lifecycle, reapplying deletion records on restore.
8. Record status per target; never close as "deleted everywhere" until verified.

### 19.2. Illustrative status table

~~~yaml
case_id: lifecycle-2026-029
identity_scope:
  canonical_ref: CUST-TEST-42
  verified_aliases: [CRM-42, SPT-105]
  unresolved_candidates: [CANDIDATE-7]
  unresolved_candidate_action: review_not_automatically_link
processing:
  primary_profile:
    status: verified_under_policy
  verified_alias_profile:
    status: pending_verification
  support_index:
    status: pending_verification
  analytics_personal_features:
    status: pending_verification
  approved_aggregate_report:
    status: evaluated_under_output_policy
  vendor_recipient:
    status: follow_up_required
  backup:
    status: controlled_retention_and_restore_gate
case_status: not_fully_verified
~~~

`unresolved_candidates` must never trigger auto-deletion of **someone else's potentially mis-matched data**. Resolve identity confidence and verification authority before irreversible actions.

### 19.3. Merge mapping data also requires retention

Alias tables and merge histories may be needed to preserve integrity, prevent duplicate recreation, or trace deletion requests. Yet they remain identity-linkable data. Define purpose, retention limits, and post-obligation disposal; never retain indefinitely just because "it's only metadata."

### 19.4. Legal holds and retention obligations

If a transaction or profile falls under a valid retention obligation, never delete it solely to lower duplicate counts. Restrict access or mark inactive in current profiles while maintaining scoped, time-bound evidence per process. A "duplicate" tag **does not erase retention obligations**.

## 20. Duplicates and copies in logs, caches, QA, backups, and AI

A chapter on duplicate data in data protection must separate **data quality** from **storage minimization**.

### 20.1. Record duplication vs. physical copies

~~~text
orders table:
  ORD-1 appears twice due to retry       -> duplicate record

production DB -> read replica            -> potentially needed data copy
production DB -> backup snapshot         -> potentially needed data copy
production DB -> QA full clone            -> copy requiring scrutiny
event source -> log raw request body     -> unwanted copy
~~~

Never delete necessary backups just to cut dashboard duplicate counts. Conversely, never leave staging or QA clones running indefinitely merely because they do not duplicate `business key`s in the primary table.

### 20.2. Logs and DLQs

- Never log raw PII, secrets, or full candidate pairs to debug matchers.
- Record `case_id`, `rule_version`, `source_ref`, `decision`, `conflict_type`, and timestamps as needed.
- Bound retention of retry queues/DLQs per purpose and obligations.
- When replaying old data, check idempotency and current deletion/retention states.
- If original evidence is needed, isolate it in restricted stores and audit reads.

### 20.3. QA/testing

Create synthetic cases simulating:

- Precomposed and decomposed Vietnamese Unicode.
- Two individuals sharing a name.
- Shared phone numbers.
- Two orders with identical contents yet distinct transactions.
- Same event ID with differing payloads.
- Tenant A/B sharing an external order ref.
- API retry after timeout and broker re-delivery.
- Identity merge later found to be a false positive.

Never copy production customer tables into QA just to get near-duplicate pairs. If an edge case cannot be reproduced with synthetic fixtures, require a justified exception, narrow scope, and a purge plan.

### 20.4. Search and AI indexes

When merging customer profiles:

- Search indexes may still return both `CRM-42` and `SPT-105`.
- Vector indexes/embeddings may retain fragments of the old profile.
- Chatbots may retrieve documents reflecting outdated permissions.
- Cached answers may repeat info already merged/edited/deleted.

Control lineage, reindexing/invalidation, retrieval authorization, and lifecycle. Updating the primary DB alone is never sufficient.

## 21. Audit, accountability, and permissions in dedup workflows

### 21.1. Role separation

| Role | Appropriate responsibility |
|---|---|
| **Data owner** | Define business entities, uniqueness semantics, and business impacts |
| **Data steward** | Maintain quality rules, case reviews, catalogs, and lineage |
| **Engineering** | Constraints, idempotency, ETL/replays, transactions, and backfills |
| **Security** | Permission scopes, tenant isolation, logging, integrity, and incidents |
| **Privacy/compliance** | Purpose, identity linkage, retention, processing requests, and obligations |
| **Analytics owner** | Metric grain, quality tests, avoiding JOIN fan-out and skewed counts |
| **Operations/SRE** | Retries, DLQs, restores, monitoring, and runtime recovery |
| **Auditor** | Verify evidence and workflow invariants without opening raw PII |

One person may wear multiple hats in small teams, yet anyone benefiting from a merge should not unilaterally widen their own access without proper review.

### 21.2. Audit event for decisions

~~~json
{
  "eventId": "audit-dedup-014",
  "occurredAt": "2026-11-30T08:00:00Z",
  "operation": "customer_profile_link",
  "caseRef": "dup-review-2026-014",
  "actorRef": "steward-opaque-4",
  "tenantRef": "TENANT-TEST-A",
  "sourceRefs": ["CRM-42", "SPT-105"],
  "canonicalRef": "CRM-42",
  "decision": "approved",
  "policyVersion": "identity-resolution-v3",
  "rawPersonalDataIncluded": false
}
~~~

`sourceRefs` and `canonicalRef` remain linkable to individuals, so audit logs need access controls, retention, and exclusion from general chat/email. When detailed evidence is needed for disputes, point to a protected store rather than copying raw PII into alerts.

### 21.3. Distinguish data quality findings from security incidents

A duplicate profile does not prove unauthorized access occurred. However, a **false merge exposing Customer A's orders to Customer B** may require incident response. Track clearly:

- `duplicate_detected`: candidate identified.
- `confirmed_duplicate`: verified true duplicate.
- `merge_error`: erroneous merge decision confirmed.
- `potential_exposure`: suspected scope/permission breach.
- `confirmed_unauthorized_access`: evidence of unauthorized access/transmission.

Never use a "duplicate fixed" label to mask unfinished investigations; equally, never label every duplicate a confirmed security incident.

## 22. Metrics for measuring dedup quality and business impact

### 22.1. Matching quality

On an evaluation set built under authorized procedures:

| Metric | Meaning | Limitations |
|---|---|---|
| **Precision** | Among pairs predicted duplicate, how many truly are? | False merges can be highly dangerous |
| **Recall** | Among true duplicates, how many were caught? | Hard to know if ground-truth labels are incomplete |
| **False merge rate** | Rate of distinct people/entities wrongly merged | Must measure by severity and entity type |
| **Missed duplicate rate** | True duplicates undetected | Can skew counts or leave redundant data |
| **Review workload** | Cases needing human verification | If too high, improve blocking/matching |
| **Time-to-remediation** | Detection → verification → downstream sync | Separate urgent cases |
| **Recurrent duplicate rate** | Duplicates reappearing after pipeline fixes | Reflects source idempotency/quality |
| **Downstream verification** | Share of targets verified to apply mappings | Source metadata alone proves nothing |

Where:

~~~text
TP = predicted duplicate and truly duplicate
FP = predicted duplicate yet actually distinct entities
FN = missed true duplicate

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
~~~

When denominators equal 0, define clear reporting rules (N/A or undefined) rather than displaying misleading 100%s.

### 22.2. Evaluate at the right unit

- **Pair-level metrics:** whether individual pairs match rightly.
- **Entity-cluster metrics:** whether multi-record groups cluster properly.
- **Business-impact metrics:** double-counted transactions, duplicate notifications, permission errors.
- **Lifecycle metrics:** how many targets have verified alias/copy handling.

High pair precision can still cause major harm if **one bad cluster links two customer groups**. Evaluate both cluster quality and permission risk.

### 22.3. Slice metrics across subgroups

Data varies by language, source, account type, or completeness. If a matcher works well on unaccented names yet poorly on accented Vietnamese names, evaluate across representative subsets so aggregate metrics do not hide disparities.

Do not collect unneeded sensitive attributes solely to slice quality reports; measurements must obey purpose and minimization.

## 23. Testing duplicate handling: from exact keys to false merges

| Test | Data/scenario | Expectation |
|---|---|---|
| Exact duplicate event | Same source+tenant+event ID, matching payload | Business effect runs once |
| Same ID, different payload | Repeated event ID with differing hash | Conflict/quarantine, never silently dropped |
| Distinct valid orders | Same customer, item, close times, different order refs | Keep two valid orders |
| Cross-tenant key reuse | `ORD-1042` in two tenants | No collision/cross-merge |
| Null key | Two records missing email | Never assumed same identity |
| Unicode equivalence | Precomposed vs. decomposed diacritics | Consistent candidate match, still needs evidence |
| Same name, different people | Two customers with identical names | Do not merge on name alone |
| Shared phone | Two family members sharing one number | Do not merge without other evidence |
| Changed email | One customer changes email | Keep identity/alias per policy without breaking history |
| API retry after timeout | Client retries with same key | No second order or side effect |
| Same key, different body | Idempotency key reused with different payload | Conflict, no mutation of prior outcome |
| Concurrent requests | Two requests with same key arrive simultaneously | Transaction/lock enforces single execution |
| Broker redelivery | Consumer crashes, message redelivered | No duplicate business state updates |
| Out-of-order events | `IN_TRANSIT` arrives after `DELIVERED` | State does not regress |
| Batch rerun | ETL backfills same period | Idempotent output, counts do not rise |
| Snapshot+CDC overlap | Record appears on both paths | Deduplicated by source/version boundary |
| JOIN 1:N | One order with two items | Item preserved, revenue not doubled |
| Concurrent merge | Two reviewers pick opposite canonicals | Conflict detected, no alias cycle |
| False merge | A/B merged then disproven | Correction/unmerge, review permissions and outputs |
| Assignment change | Support permissions change post-merge | No exposure outside assignment |
| Classification post-merge | Golden record joins sensitive info | Re-evaluate labels and masking |
| Data subject request | Verified alias plus uncertain candidate | Scoped properly, others not wrongly deleted |
| Downstream index | Old alias remains in search | Reindex/update and verify |
| QA clone | Synthetic fixtures used | Zero raw production PII |
| Log safety | Matcher encounters raw contacts | Audit holds metadata/references only |
| Backup restore | Old snapshot + replay | No duplicate recreation or deletion breach |
| Legal hold | Duplicate is held evidence | Not deleted against obligations |
| Vendor sync | Third-party CRM retains old alias | Reconciliation and verification status |

### 23.1. Invariant-based tests

~~~text
for each event_id_in_scope:
    assert business_side_effect_occurs_at_most_once_under_retries()

for each canonical_identity:
    assert alias_graph_has_no_cycles()
    assert tenant_authorization_is_preserved()
    assert provenance_and_merge_decision_are_traceable()

for each confirmed_merge:
    assert foreign_key_relationships_are_valid()
    assert no_unauthorized_cross_tenant_links()
    assert downstream_status_is_explicit()

for each deletion_case:
    assert verified_aliases_are_in_scope()
    assert unresolved_matches_are_not_automatically_deleted()
    assert retention_exceptions_are_recorded()
~~~

These are **target invariants**, not runnable scripts. One test cannot promise end-to-end exactly-once across external systems; design idempotent side effects and test crash/partial-failure cases.

### 23.2. Testing without raw PII

Use synthetic generated data, dummy UUIDs, `.invalid` emails, and inactive contact codes. For name matching, test Unicode, spaces, diacritics, and homonyms. If real data inspection is unavoidable, use authorized environments, minimal samples, and never copy to CI or routine tickets.

## 24. Practical scenario: duplicate data in a commerce platform

A commerce system has:

~~~text
customers(
  customer_id, tenant_id, full_name,
  contact_ref, verified_at, profile_status
)

orders(
  order_id, tenant_id, customer_id,
  external_order_ref, status, order_total
)

shipments(
  shipment_id, tenant_id, order_id,
  provider_id, provider_shipment_ref, status
)

raw_events(
  ingest_id, tenant_id, source_system,
  source_event_id, entity_ref, event_type,
  observed_at, payload_hash
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  issue_category, opened_at
)
~~~

Illustrative policy labels: contacts and addresses are highly protected; `customer_id` linked to transactions is Confidential; support tickets may contain Restricted data depending on content. Source tables flow through queues, ETL, warehouse, search index, and backups.

### 24.1. Six scenarios

**A — API retry:** after a timeout, a customer retries an order creation request. Two rows in `orders` share `external_order_ref`, and it is unclear how many times the backend notified or created shipments.

**B — Queue replay:** `shipment.delivered` appears three times in `raw_events` with the same event ID and hash. Reports count three successful deliveries.

**C — Join fan-out:** a revenue report JOINs `orders` with `shipments`; one order has two deliveries, doubling total revenue.

**D — Fuzzy customer match:** two profiles in the same tenant have similar names and one matching contact field, yet differ in update dates and addresses. Support wants an immediate merge to lower account counts.

**E — Cross-tenant identity:** the same contact number is registered in two tenants. Analytics wants to merge them into one platform-wide user.

**F — Deletion request:** a customer has a primary profile, a verified alias, an unverified candidate duplicate, copies in warehouse and vendor, plus backups holding prior versions.

### 24.2. Learner tasks

1. Across A–F, distinguish **exact duplicate, replay, fan-out, possible entity duplicate, and legitimate cross-tenant record**.
2. Choose appropriate business keys and scopes for `orders`, `shipments`, and `raw_events`.
3. Write SQL to detect duplicate events and a test guarding against JOIN fan-out.
4. Design an idempotency key and outcome state table for order creation APIs.
5. Explain how to prevent duplicate notifications/shipments after crashes.
6. For D, build an evidence checklist and conditions prohibiting auto-merging.
7. For E, analyze tenant/purpose boundaries and behavior-linking risks.
8. For F, design handling for verified aliases and uncertain candidates without deleting someone else's data.
9. Draw lineage from primary to caches, queues, BI, search, vendors, and backups.
10. Propose field-level golden-record survivorship rules and audit/rollback/compensation.
11. Propose at least eight tests, including same-key-different-payload, concurrency, restore, and false merge.
12. Design quality metrics: duplicate rate, precision, false merges, and downstream verification.
13. Propose improvements minimizing analytics data without exporting contact lists to measure matching quality.
14. Identify who holds authority to approve merges, label downgrades, and new purposes.

### 24.3. Reference guidance

| Scenario | Analysis | Primary action |
|---|---|---|
| **A** | Potential retry-induced order duplicate | Verify scope/order intent, idempotency, check side effects, do not delete hastily |
| **B** | Signs of duplicate delivery sharing event ID | Inbox/idempotent consumer, fix metrics, distinguish event ID reuse |
| **C** | Fan-out from one-to-many relationship | Fix query/metric grain, do not delete valid shipments |
| **D** | Semantic duplicate candidate lacking proof | Review/verification, conflict analysis, link/merge only once approved |
| **E** | Cross-tenant contact match insufficient to merge identity | Keep tenant/purpose boundaries, link only with basis/authority |
| **F** | Lifecycle spans aliases and downstream | Verify identity, process each target, backup restore gate, do not delete uncertain candidates |

### 24.4. Uniqueness contract example

~~~yaml
contract_id: orders-unique-per-source
entity: order
business_key:
  fields: [tenant_id, source_system, external_order_ref]
  missing_key: reject_or_quarantine
idempotency:
  scope: [tenant_id, operation, key]
  same_key_same_payload: reuse_recorded_outcome
  same_key_different_payload: reject_conflict
  concurrency_control: required
data_quality:
  detect_duplicate_keys: required
  detect_conflicting_payloads: required
  monitor_retry_side_effects: required
governance:
  owner: commerce-data-owner
  data_contract_version: 2
  audit_without_raw_pii: true
  review_on: [source_change, schema_change, purpose_change]
~~~

This is a sample contract, not self-executing config. Names and enforcement methods must map to actual databases, APIs, or ETL.

### 24.5. SQL pattern avoiding revenue double-counting when filtering shipments

Suppose we need revenue of orders with at least one Delivered shipment:

~~~sql
SELECT SUM(o.order_total) AS delivered_order_revenue
FROM orders AS o
WHERE o.status = 'COMPLETED'
  AND EXISTS (
      SELECT 1
      FROM shipments AS s
      WHERE s.order_id = o.order_id
        AND s.tenant_id = o.tenant_id
        AND s.status = 'DELIVERED'
  );
~~~

`EXISTS` evaluates an existence predicate rather than multiplying order rows by shipment count. **However**, revenue and reporting-period definitions still depend on business logic (refunds, taxes, partial shipments, currencies). This illustrates grain correctness, not production accounting logic.

### 24.6. Completion criteria

A complete solution must include:

- Scoped business keys and legitimate repetition examples.
- Idempotency mechanisms for retries, brokers, and ETL replays.
- Distinctions among duplicate records, fan-out queries, and redundant copies.
- Merge/link workflow with evidence, provenance, authorization, and error reversibility.
- Downstream/retention/deletion plan with verification statuses.
- Tests proving data is not wrongly merged across people/tenants.
- Quality metrics with clear definitions and denominators.

## 25. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating all identical values as duplicates | Deletes valid transactions or links | Define entity/grain/business key |
| Using `SELECT DISTINCT` to "fix data" | Masks JOIN/ingestion bugs, drops semantics | Fix root cause and data accuracy |
| Unique key on email/phone alone | Merges users sharing contacts | Verify domain and scope |
| Using random IDs as proof of non-duplication | Two distinct IDs can still share an entity | Business keys and entity resolution |
| Omitting tenant from keys | Collisions and cross-tenant leak risk | Tenant-scoped uniqueness/authorization |
| Merging all records lacking email | Mass false merges | Missing key → review, never treat NULL as identity |
| Concluding from normalized names | Distinct people with similar names merged | Multiple evidence signals and human review |
| Picking newest record regardless of source | Overwrites right values | Field-level survivorship + provenance |
| Auto-merging on high model scores | False merges leak data | Risk thresholds, calibration, and review |
| Running `DELETE` on `rn > 1` without dry-run | Breaks FKs/audits and loses valid data | Preview, decide, migrate, verify |
| Using `DO NOTHING` on conflicting payloads | Silently loses or ignores buggy events | Same ID/different payload → conflict |
| Trusting API idempotency handles all side effects | Emails/shipments can still duplicate | Outbox and target-side idempotency |
| Deduping by event ID alone everywhere | Two distinct events can share state/intent | Event identity and business state transitions |
| Ignoring replays/restores | Duplicates resurface post-backup | Inbox keys, replay boundaries, restore gates |
| Running `SUM` after 1:N JOIN | Double-counts metrics | Aggregate at right grain, `EXISTS`/pre-aggregate |
| Merge opens all permissions on golden record | Exposes data outside purpose/tenant | Scope/field-level policies, recipient review |
| Deleting old profile while forgetting aliases | FKs, search, vendors retain bad data | Lineage, mapping, downstream verification |
| Forgetting unverified candidates on deletion | Risk deleting wrong person or missing copy | Identity review and separate states |
| Treating hashes/encrypted values as non-sensitive | Data remains linkable | Classify by actual risk |
| Logging raw contacts to inspect matches | Logs become PII copies | Opaque references and restricted evidence |
| Copying production to QA to test duplicate names | Expands exposure of real data | Synthetic data/controlled exceptions |
| Equating duplicate bugs with data breaches | Overclaims beyond evidence | Separate quality findings, potential exposures, incidents |
| Measuring only falling duplicate rates | Can result from bad merges or dropped signals | Track precision, false merges, and business impact |

## 26. Safe Duplicate data implementation checklist

- [ ] Defined entities/events/grains requiring uniqueness per business workflow.
- [ ] Distinguished exact duplicates, semantic duplicates, event retries, fan-outs, and data copies.
- [ ] Defined business keys with verified source/tenant/time scope.
- [ ] Considered NULLs, soft deletes, key reuse, and legitimate repetitions.
- [ ] Applied appropriate unique constraints/upserts where domain permits.
- [ ] Resource-creation APIs enforce scoped idempotency and same-key-different-payload checks.
- [ ] External DB side effects have designed outbox/idempotency/retry handling.
- [ ] Broker consumers handle at-least-once and out-of-order events.
- [ ] ETL/backfill/CDC maintain checkpoints, merge keys, and rerun tests.
- [ ] Dashboards measure at right grain without masking JOIN fan-out via `DISTINCT`.
- [ ] Language- and source-aware normalization; never use name/email as sole identity proof.
- [ ] Fuzzy matchers tested for precision/recall, false merges, and representative data.
- [ ] Uncertain cases go to review—never auto-merged or deleted.
- [ ] Each merge/link decision records owner, evidence, policy/model version, and audit.
- [ ] Field-level survivorship rules and source provenance defined.
- [ ] Post-merge permission checks cover tenant, owner, assignment, and purpose.
- [ ] Labels of golden records and derived outputs re-evaluated.
- [ ] Never automatically expand permissions to use linked data for new purposes.
- [ ] Alias mappings and merge history protected as identity-linkable data.
- [ ] Migration plan covers FKs, caches, indexes, BI, vendors, and other downstream targets.
- [ ] Versioning/concurrency guards prevent alias cycles and conflicting merges.
- [ ] Correction/unmerge or compensation capability exists when errors surface.
- [ ] Retention and hold obligations reviewed before deleting duplicate records.
- [ ] Deletion/correction requests evaluate verified aliases and uncertain candidates.
- [ ] Re-ingestion/restores do not recreate duplicates or lawfully restricted/deleted data.
- [ ] Logs/alerts/tickets contain no unneeded raw PII/secrets.
- [ ] QA uses synthetic fixtures testing look-alike yet distinct entities.
- [ ] Metrics state denominators, business scope, and ground-truth methods clearly.
- [ ] Track downstream verification, false merges, and recurrence post-remediation.
- [ ] Every exception documents rationale, scope, approval authority, and review triggers.

**Key takeaway:** *Duplicate data* does more than skew reports; it multiplies personal data, causes inconsistent labels and permissions, leaves deletion requests incomplete, or leaks data when two profiles are wrongly merged. Proper handling starts with **business- and tenant-scoped uniqueness definitions**, preventing duplication via **constraints/idempotency**, detecting duplicates with **evidence and confidence**, and **merging/linking with accountability, permissions, provenance, and downstream verification**. A high-quality system does not merely have fewer duplicates—it **never loses valid data, never merges the wrong individuals, and never retains or shares copies outside purpose**.
