# Duplicate Detection with Immutable Business Keys

## 1. Why Are Immutable Business Keys Foundational for Measuring Uniqueness?

In **DATA_QUALITY**, data is evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. When an order-intake API, a CDC connector syncing records, or a message broker redelivers events, a source can produce multiple rows that look “similar”. However, **identical payloads**, **duplicate event IDs**, **duplicate business keys**, and **duplicate real-world entities** are four distinct concepts.

Consider these scenarios:

- A broker redelivers event `E16/v1` twice: that is **transport redelivery**; receiving it twice does not create two orders.
- A source publishes `E07/v1` and later updates it to `E07/v2`: that is a **revision** of a single logical event; both must not appear simultaneously in the current view.
- A source emits two distinct logical events `E02` and `E04` sharing `(tenant=A,order_number=INV-002)`: there is a **business-key collision** that must be detected.
- Tenants A and B both have order `INV-001`: this is not a duplicate if the contract states order numbers are unique **within a single tenant**.
- Two records share a business key yet differ in amount: you must **preserve evidence and investigate**, rather than using `DISTINCT` to pick one row and pretend the data is clean.

If a Java developer simply writes `new HashSet<>(rows)` or `Map.put(orderNo,row)`, records can be silently dropped **before the system ever scores data quality**. Conversely, `COUNT(*)-COUNT(DISTINCT event_id)` only captures one kind of transport/revision duplication and **does not inherently reflect business uniqueness**.

### 1.1. Lesson Objectives

After completing this lesson, you will be able to:

1. Define an **immutable business key** including its uniqueness scope, effective period, and canonicalization version.
2. Distinguish **physical receipt**, **source event identity**, **event revision**, **business key**, **entity identity**, and **business duplicate**.
3. Build a Java 17 pipeline that processes **retries**, **source revisions**, and **duplicate business keys** in the proper order.
4. Use Java `record`, `Map`, `Set`, `Comparator`, and immutable collections to detect collisions with evidence without silently dropping rows.
5. Construct a **test fixture with 20 physical receipts → 18 event versions → 17 current logical events → 16 records with valid business keys**, containing **5 duplicate business-key groups**.
6. Accurately compute `eligible_n`, `distinct_business_keys_n`, `duplicate_groups_n`, `extra_occurrences_n`, `records_in_duplicate_groups_n`, `invalid_key_n`, and their associated rates.
7. Reconcile Java logic against PostgreSQL `ROW_NUMBER`/`GROUP BY` and a properly scoped database uniqueness constraint.
8. Handle **business key changes, CDC tombstones, concurrency, race conditions, late updates, quarantine, redrive**, and auditing.
9. Design quality release gates, incident runbooks, benchmarks, and negative tests for hazardous edge cases.

### 1.2. Correct Mental Model

```mermaid
flowchart TD
    A["Physical receipts + source snapshot"]
    B["Validate event identity/version/payload"]
    C["Collapse verified retries only"]
    D["Choose authoritative current revision"]
    E["Verify immutable business-key invariant"]
    F["Canonicalize and validate business keys"]
    G["Group independent current events by business key"]
    H["Unique groups / duplicate groups + evidence"]
    I["DQ metrics, quality gate, quarantine/review"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

The key principle is **never group by business key too early**. First determine which arrivals are redeliveries and which are revisions of the same source event, and only then compare **active current logical events** by business key.

### 1.3. A Question You Must Answer Before Writing Code

“If two records have the same order number, are they definitely duplicates?”

**Not necessarily.** You need to know:

- Is `order_number` unique only per tenant, merchant, source system, or within a time range?
- Does an `UPDATE` event keep the same business key as `CREATE`, or spawn a new entity?
- Can an order code be reused in a new fiscal period or business unit?
- Could two events be **line items of the same order** rather than two records at **order-header grain**?
- Was key normalization approved by the system owner, or guessed by the pipeline?
- When a collision occurs, does the system hold enough evidence to tell **true duplicate orders** apart from **integration overlap**?

Detecting matching keys is a **deterministic collision signal under the declared rule**; automatically deleting a record additionally requires an **authoritative survivor policy** and usually a separate review step.

## 2. Identity Model: Four Layers That Must Never Be Mixed

### 2.1. Physical Receipt: A Single Delivery

`receipt_id` identifies each occasion a message/gateway/batch worker **receives** data. A broker can redeliver a message after a crash between write and ACK, network retry, or replay.

```text
receipt_id=r17, event_id=E16, revision=1, order=INV-008
receipt_id=r19, event_id=E16, revision=1, order=INV-008
```

If the payload and event identity are valid and identical, the two receipts represent **one event version** delivered twice. Increment `physical_receipts_n` and `verified_redeliveries_n`, but **do not increment the current logical event count**.

### 2.2. Source Event Version: A Logical Event at a Revision

Example:

```text
source=SYN_ORDERS tenant=A event_id=E07 revision=1
  order=INV-005 amount=500

source=SYN_ORDERS tenant=A event_id=E07 revision=2
  order=INV-005 amount=550
```

These are **two revisions of the same source event**, not two independent business orders. The authoritative current view selects revision 2 **based on confirmed source version/commit order**, not on whichever receipt arrived last when out-of-order delivery occurs.

**Immutability rule:** if the business key is truly immutable, both v1 and v2 of `E07` must map to the same normalized business key `(A,INV-005)`. If v2 changes it to `INV-999`, emit `IMMUTABLE_BUSINESS_KEY_CHANGED` or route to an authorized correction/rekey workflow; never silently treat v2 as a brand-new order.

### 2.3. Business Key: The Business Entity per Contract

In this lesson’s example:

\[
\mathrm{BusinessKey}
=\left(\mathrm{source\_system},
\mathrm{tenant\_id},
\mathrm{normalized\_order\_number}\right).
\]

Properties:

- **Stable:** unchanged when amount, status, shipping date, or metadata change.
- **Scoped:** order number `INV-001` can validly exist in both A and B.
- **Canonicalized:** trims whitespace and upper-cases according to the **versioned policy** of the synthetic source.
- **Validated:** missing/blank, malformed, or ambiguously normalized keys must never collapse into one shared “NULL” bucket.
- **Business-grain aware:** e.g., order header rather than order lines or shipment events.

If a company contract defines order IDs as unique across the **entire platform rather than per source**, omit `source` from the composite key once an authority mapping exists; if one order can appear across two mirrored sources, keeping `source_system` in the key would **hide cross-source duplicates**. No single composite key fits every business domain.

### 2.4. Entity Identity: May Differ from Business Key

A **customer master entity** may match across multiple profiles, and `customer_id` can change upon merge. An **invoice** may have a natural key scoped by legal entity, fiscal year, and invoice sequence. A reused system code may be unique only within effective dates.

| Layer | Illustrative Key | What It Counts |
|---|---|---|
| Physical | `receipt_id` | Message deliveries. |
| Event version | `(source,tenant,event_id,revision)` | Versioned source events. |
| Logical event | `(source,tenant,event_id)` plus authoritative current revision | Active current events. |
| Business key | `(source,tenant,canonical_order_number)` | Order headers sharing a business identifier. |
| Golden entity | `approved_entity_id` post-reconciliation | Verified enterprise entities. |

**Do not cite “the table has an auto-increment primary key” as proof of business uniqueness.** A database surrogate primary key protects row identity, whereas business uniqueness usually requires a **unique business constraint** at the proper grain.

### 2.5. An Immutable Key Is Not an Immutable Payload

Amount can legitimately change from 500 to 550 in a new revision. Including `(order_number,amount)` in the uniqueness key causes the system to:

1. Treat E07/v1 and E07/v2 as two different orders merely because amount changed.
2. Miss duplicate orders sharing an order number while having different amounts.
3. Cause “identity churn” whenever currency, item count, or address is updated.

Therefore, **exclude mutable attributes from the immutable key** unless the business contract states they are genuinely part of entity identity.

### 2.6. NULL Keys, Blank Keys, and Normalization

Examples:

```text
"INV-004"  → "INV-004"
" inv-004 " → "INV-004"
NULL       → INVALID_MISSING_BUSINESS_KEY
"   "      → INVALID_BLANK_BUSINESS_KEY
"INV 004"  → INVALID_FORMAT (policy allows only [A-Z0-9-]+)
```

Risky transformations:

- Calling `toUpperCase()` without a locale can vary by environment; pass `Locale.ROOT` if the contract specifies locale-independent case insensitivity.
- Unicode normalization (NFC/NFKC) can merge distinct strings if unapproved by policy.
- Stripping Vietnamese diacritics or transliterating can collapse non-equivalent codes.
- Using `strip()` vs `trim()` handles Unicode whitespace differently and must be tested.
- `NULL` must never be coerced into literal `"null"` or a shared bucket key.
- Sensitive source IDs may be stored via keyed digests for monitoring, yet a digest alone does not replace equality proof if collisions or salt rotations occur.

**Version `normalization_rule_version` and check for collisions across multiple source snapshots before rollout.**

### 2.7. What If Users Can Edit the Key?

If an “order code” can be edited, it is **not an immutable key** in the sense used here. You may need:

1. A source-authoritative stable surrogate ID such as `order_uuid`.
2. A separate alias/rekey history table `old_key,new_key,effective_from,approved_by`.
3. Domain-specific composite keys with valid-time constraints.
4. A manual entity-resolution workflow rather than automatic key collapsing.

Declaring a mutable field “immutable” in Java does not make business data immutable. A Java `record` prevents field mutation in memory, yet **does not stop a source from emitting a new version with a different key**; you must enforce that rule across revisions and in the database.

## 3. Correct Ordering: Retry → Revision → Business Duplicate

### 3.1. Step 1 — Verify and Collapse Exact Redeliveries

Group by:

```text
(source_system,tenant_id,event_id,event_revision)
```

Within each group, if payload fields **match** per contract:

- Retain one canonical representative (typically earliest valid source/ingestion commit).
- Count surplus receipts as `verified_redeliveries_n`.
- Keep all `receipt_id` values in the audit ledger.

If payloads differ for the same event version:

- **Do not pick the latest arrival**.
- Emit `EVENT_VERSION_PAYLOAD_CONFLICT`.
- Quarantine/hold the affected scope and consult source revision authority.

Never rely blindly on `BigDecimal.equals` when the contract considers `500.0` and `500.00` equal: in Java, `BigDecimal.equals` also compares scale. Define **payload semantic equality** per schema; our demo uses `BigDecimal.valueOf(long)` with uniform scale for exact retries.

### 3.2. Step 2 — Select the Authoritative Current Event Revision

Once each revision is verified, group by:

```text
(source_system,tenant_id,event_id)
```

Select the current revision using **source revision number, CDC LSN, or authoritative commit ordering**. Prior revisions remain in the historical ledger. During selection:

- Check monotonic versions and conflicts.
- Verify business-key immutability across revisions.
- Handle tombstones/deletes and valid-time semantics where applicable.
- Never assume `MAX(ingested_at)` is the newest revision.

If the source emits E07/v2 and E07/v1 is redelivered after v2, current remains **v2**. If `order_number` unexpectedly changes between v1 and v2, that is a **business key integrity violation**—never split it into two current orders under old and new keys.

### 3.3. Step 3 — Validate and Canonicalize Business Keys

From current logical events:

```text
raw order number null/blank/invalid
  → INVALID_BUSINESS_KEY + reason/evidence

valid order number
  → canonicalOrderNumber using known normalization version
  → BusinessKey(source,tenant,canonicalOrderNumber)
```

**Never** fold invalid-key records into the denominator of a **duplicate rate among eligible valid keys** unless the rule contract explicitly defines another denominator. Report `invalid_key_n`, `eligible_n`, and `unknown_n` independently so a `NULL` never disappears while dashboards report 100% uniqueness.

### 3.4. Step 4 — Group Independent Events by Business Key

Group only **current authoritative logical events with valid keys**:

```text
business key K
  1 event     → UNIQUE_KEY
  2+ events   → BUSINESS_KEY_COLLISION / DUPLICATE_GROUP
```

A collision group may contain events with the **same amount** or **different amounts**. Attach evidence:

- Key and source/tenant scope.
- Logical event count and member event IDs/revisions.
- First/last source commit times, source offsets/digests.
- Payload fields that differ.
- Impacted downstream datasets.
- Review status and authorized resolution action.

**Do not** automatically label every collision as “two guaranteed identical business entities” before checking source/alias domains. They are **violations of the active uniqueness rule**, sufficient to HOLD a CRITICAL gate, while resolution depends on policy.

### 3.5. Step 5 — Remediation and Audit

When duplicates are detected:

```mermaid
flowchart LR
    A["Collision on stable business key"]
    B["Keep all raw/source evidence"]
    C{"Has authoritative dedup/reconciliation policy?"}
    D["Quarantine / manual review + HOLD"]
    E["Apply authorized survivor/link/merge"]
    F["Versioned correction + replay"]
    G["Recompute unique groups / DQ metrics"]
    A --> B --> C
    C -->|"No"| D
    C -->|"Yes"| E --> F --> G
    D --> F
```

If you do not know **which record is right**, “keep earliest row” can delete a legitimate transaction or retain a corrupted one. Duplicate detection and duplicate *resolution* are separate workflows.

## 4. Golden Fixture: 20 Receipts, 18 Versioned Events, 17 Current Events

So SQL and Java can verify results independently, we use a **purely synthetic dataset**, source `SYN_ORDERS`, two tenants `A` and `B`, with uniqueness enforced at **order-header grain**. The source guarantees `event_id` uniqueness per tenant with monotonically increasing `revision`. The business key is:

\[
K=(\mathrm{SYN\_ORDERS},\mathrm{tenant},\mathrm{normalizedOrderNo}).
\]

Normalization version `ORDER_KEY_V1`: `strip()` then `toUpperCase(Locale.ROOT)`; valid codes match regex `[A-Z0-9-]{1,32}`. NULL/blank values return invalid status rather than generating synthetic keys.

### 4.1. Table of 20 Physical Receipts

| Receipt | Tenant | Event/revision | Raw order no | Amount | Classification |
|---|---|---|---|---:|---|
| r01 | A | E01/v1 | INV-001 | 100 | Original. |
| r02 | A | E02/v1 | INV-002 | 200 | Original. |
| r03 | A | E03/v1 | INV-003 | 300 | Original. |
| r04 | A | E04/v1 | INV-002 | 200 | **Business key duplicate** with E02. |
| r05 | A | E05/v1 | INV-004 | 400 | Original. |
| r06 | A | E06/v1 | ` inv-004 ` | 400 | **Business key duplicate** with E05 after normalization. |
| r07 | A | E07/v1 | INV-005 | 500 | Historical revision. |
| r08 | A | E07/v2 | INV-005 | 550 | **Current revision** superseding v1, immutable key. |
| r09 | B | E08/v1 | INV-001 | 800 | **Not duplicate** with A/INV-001. |
| r10 | B | E09/v1 | INV-002 | 900 | Original. |
| r11 | B | E10/v1 | INV-002 | 900 | **Business key duplicate** with E09. |
| r12 | B | E11/v1 | INV-003 | 1000 | Original. |
| r13 | B | E12/v1 | NULL | 1100 | **INVALID_MISSING_BUSINESS_KEY**. |
| r14 | A | E13/v1 | INV-006 | 1200 | Original. |
| r15 | A | E14/v1 | INV-006 | 1250 | **Business duplicate** with E13; differing amount. |
| r16 | A | E15/v1 | INV-007 | 1300 | Original. |
| r17 | A | E16/v1 | INV-008 | 1400 | Original. |
| r18 | B | E17/v1 | `inv-003 ` | 1000 | **Business duplicate** with E11 after normalization. |
| r19 | A | E16/v1 | INV-008 | 1400 | **Verified exact retry** of r17. |
| r20 | B | E11/v1 | INV-003 | 1000 | **Verified exact retry** of r12. |

Receipts r19 and r20 have **distinct physical receipt IDs and ingestion timestamps**, yet identical source event ID/revision/payload. Event revision E07/v2 is a **valid update**; independent events E13/E14 represent a **business collision with conflicting amounts**, not versioning.

### 4.2. Business Key Groups After Canonicalization

| Tenant | Normalized order no | Current event IDs | Events | Result |
|---|---|---|---:|---|
| A | INV-001 | E01 | 1 | UNIQUE. |
| A | INV-002 | E02,E04 | 2 | **DUPLICATE_GROUP**. |
| A | INV-003 | E03 | 1 | UNIQUE. |
| A | INV-004 | E05,E06 | 2 | **DUPLICATE_GROUP**. |
| A | INV-005 | E07/v2 | 1 | UNIQUE. |
| A | INV-006 | E13,E14 | 2 | **DUPLICATE_GROUP, amount conflict**. |
| A | INV-007 | E15 | 1 | UNIQUE. |
| A | INV-008 | E16 | 1 | UNIQUE. |
| B | INV-001 | E08 | 1 | UNIQUE. |
| B | INV-002 | E09,E10 | 2 | **DUPLICATE_GROUP**. |
| B | INV-003 | E11,E17 | 2 | **DUPLICATE_GROUP**. |

Event E12 has a NULL order number and therefore is **excluded from the 11 key groups**; it appears in the separate invalid business-key report.

### 4.3. Checking Denominators Carefully

```text
Physical receipts                         = 20
Verified transport retry surplus         =  2 (r19,r20)
Distinct source event/version tuples     = 18
Superseded historical event versions     =  1 (E07/v1)
Authoritative current logical events     = 17
Invalid current business keys            =  1 (E12)
Eligible current events (valid key)      = 16
Distinct scoped business keys            = 11
Business-key duplicate groups            =  5
Additional occurrences beyond one/key    =  5
Records belonging to duplicate groups    = 10
Current valid-key events in unique groups=  6
```

Conservation identities:

\[
\begin{aligned}
20&=18+2 && \text{(versioned rows + exact retries)},\\
18&=17+1 && \text{(current events + superseded versions)},\\
17&=16+1 && \text{(eligible + invalid key)},\\
16&=11+5 && \text{(scoped distinct keys + extra occurrences)},\\
16&=10+6 && \text{(events in duplicate groups + unique-only events)}.
\end{aligned}
\]

If a dashboard reports `20−11=9 duplicates`, it mixes **transport retries**, **source revisions**, **invalid keys**, and **business collisions**. The count of **5 extra occurrences** is meaningful only relative to the **16 current events with valid business keys**.

### 4.4. Three Different “Duplicate” Rates

\[
\begin{aligned}
\mathrm{ExtraOccurrenceRate}
&=\frac{\sum_K\max(0,n_K-1)}{eligible_n}
=\frac5{16}=\boxed{31{.}25\%},\\
\mathrm{AffectedRecordRate}
&=\frac{\sum_{K:n_K>1}n_K}{eligible_n}
=\frac{10}{16}=\boxed{62{.}5\%},\\
\mathrm{DuplicateKeyGroupShare}
&=\frac{\#\{K:n_K>1\}}{\#\{K\}}
=\frac5{11}\approx\boxed{45{.}45\%}.
\end{aligned}
\]

These are **distinct metrics**:

- `5/16`: at least five occurrences must be resolved to leave one record per business key; this **does not** specify which ones to remove.
- `10/16`: ten current events belong to collision groups and require review.
- `5/11`: five out of eleven scoped keys are currently non-unique.

**Never fold invalid-key E12 into the denominator of 16 to artificially lower the duplicate rate.** Instead, also publish `invalid_business_key_rate=1/17≈5.88%` and coverage `16/17≈94.12%`; if policy requires uniqueness across all 17 events, report **NOT_FULLY_EVALUATED/FAIL_VALIDITY** rather than claiming “uniqueness of all events = 68.75%”.

### 4.5. Counts and Amounts to Catch Double-Counting Bugs

In the current authoritative view, amounts are:

```text
E01 100, E02 200, E03 300, E04 200
E05 400, E06 400, E07/v2 550
E08 800, E09 900, E10 900
E11 1000, E12 1100 (invalid business key)
E13 1200, E14 1250, E15 1300
E16 1400, E17 1000
```

Sum of all **17 current logical events**:

\[
T_{\mathrm{current}}=\boxed{13000}.
\]

Excluding E12 from the **eligible-key population**:

\[
T_{\mathrm{eligible}}=13000-1100=\boxed{11900}.
\]

Raw physical receipts additionally include **E07/v1=500**, retry E16 `1400`, retry E11 `1000`:

\[
T_{\mathrm{raw}}=13000+500+1400+1000
=\boxed{15900}.
\]

These totals only help **verify parity and detect over-counting**, **not** pick survivors within duplicate groups. Post-resolution totals are defined only once an approved **resolution policy** and source proof exist.

### 4.6. Cross-Tenant Copy and Amount-Updating Revision

Two crucial negative checks:

1. **A/INV-001 E01 and B/INV-001 E08** do not collide because tenant is part of the business key.
2. **E07/v1 amount 500 and E07/v2 amount 550** do not collide because only `E07/v2` is an authoritative current logical event.

If your code finds **6 duplicate groups** instead of 5, check whether it merges two tenants or treats E07’s two revisions as two separate orders. If it finds **4 groups** instead of 5, check whether normalization for `inv-004` or `inv-003` was skipped.

## 5. Java 17: Immutable Design and Duplicate Detection Algorithm

### 5.1. Why Use `record` and Structured Keys?

Java 17 provides `record` types for concise value objects. A `BusinessKey` should include only business-identifying components, never amount or receipt time:

```java
record BusinessKey(
    String source, String tenant, String normalizedOrderNo
) {}
```

Java generates `equals`/`hashCode` from those three components. Two `BusinessKey("SYN_ORDERS","A","INV-001")` instances are equal; `BusinessKey("SYN_ORDERS","B","INV-001")` is **distinct**.

Do not rely on ad-hoc string concatenation like `tenant+"|"+orderNo` when values may contain `|`. Value objects and compound database keys eliminate ambiguous delimiter parsing. When serializing IDs for logs/evidence, use a versioned format with explicit escaping.

### 5.2. Two-Stage Deduplication Pipeline

Instead of:

```java
// Bug: overwrites earlier events, losing duplicate evidence.
Map<String, Event> orders = new HashMap<>();
for (Event event : events) {
    orders.put(event.rawOrderNo(), event);
}
```

use:

```text
receipts
→ Map<EventVersionKey,Receipt>
  - exact repeats → count verified retries
  - payload mismatch under same version → reject
→ Map<EventIdentity,Event> current versions
  - choose highest source-authoritative revision
  - verify immutable business key across revisions
→ Map<BusinessKey,List<Event>> current eligible events
  - group size 1 = unique
  - group size >1 = collision evidence
→ Metrics + failed-key group details
```

`HashMap` has unstable iteration order, so when **generating reports** sort by tenant/business key/source event ID to keep logs and tests deterministic. Canonical state selection must rely on version, never iteration order.

### 5.3. Pure JDK 17 Java Code, Part 1: Model and Fixture

This and the following sections form **a single Java file** named `ImmutableBusinessKeyDedupDemo.java`. The code blocks are split for explanation; to run it, **concatenate sections 5.3–5.6 in order inside the same class**. Do not create extra project files during knowledge authoring.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class ImmutableBusinessKeyDedupDemo {
    static final String SOURCE="SYN_ORDERS";
    static final Instant BASE =
        Instant.parse("2026-12-09T09:00:00Z");
    static final Pattern ORDER_FORMAT =
        Pattern.compile("[A-Z0-9-]{1,32}");

    record BusinessKey(
        String source,String tenant,String normalizedOrderNo
    ) {}

    record EventIdentity(
        String source,String tenant,String eventId
    ) {}

    record EventVersionKey(
        EventIdentity identity,int revision
    ) {}

    record Event(
        String source,String tenant,String eventId,
        int revision,String rawOrderNo,BigDecimal amount
    ) {
        EventIdentity identity() {
            return new EventIdentity(source,tenant,eventId);
        }
        EventVersionKey versionKey() {
            return new EventVersionKey(identity(),revision);
        }
        String ref() {
            return eventId+"/v"+revision;
        }
    }

    record Receipt(
        String receiptId,Event event,Instant ingestedAt
    ) {}

    // key=null is only used when reason differs from "OK".
    record KeyCheck(BusinessKey key,String reason) {
        boolean valid() {
            return "OK".equals(reason);
        }
    }

    record DuplicateGroup(
        BusinessKey key,List<String> eventRefs,
        boolean amountDisagreement
    ) {}

    record InvalidKeyEvent(
        String eventRef,String tenant,String reason
    ) {}

    record Report(
        int physicalReceipts,int eventVersionRows,
        int verifiedRetries,int supersededRevisions,
        int currentEvents,int eligibleEvents,
        int invalidKeyEvents,int distinctBusinessKeys,
        int duplicateGroups,int extraOccurrences,
        int recordsInDuplicateGroups,int uniqueOnlyRecords,
        BigDecimal rawAmountSum,BigDecimal currentAmountSum,
        BigDecimal eligibleAmountSum,
        List<DuplicateGroup> duplicateDetails,
        List<InvalidKeyEvent> invalidDetails
    ) {}

    private ImmutableBusinessKeyDedupDemo() {}

    static Event event(
        String tenant,String id,int version,
        String rawOrderNo,long amount
    ) {
        return new Event(
            SOURCE,tenant,id,version,rawOrderNo,
            BigDecimal.valueOf(amount));
    }

    static Receipt receipt(int physicalNo,Event e) {
        return new Receipt(
            String.format(Locale.ROOT,"r%02d",physicalNo),
            e,BASE.plusSeconds(physicalNo*60L));
    }

    static List<Receipt> goldenReceipts() {
        Event e11=event("B","E11",1,"INV-003",1000);
        Event e16=event("A","E16",1,"INV-008",1400);

        return List.of(
            receipt( 1,event("A","E01",1,"INV-001", 100)),
            receipt( 2,event("A","E02",1,"INV-002", 200)),
            receipt( 3,event("A","E03",1,"INV-003", 300)),
            receipt( 4,event("A","E04",1,"INV-002", 200)),
            receipt( 5,event("A","E05",1,"INV-004", 400)),
            receipt( 6,event("A","E06",1," inv-004 ",400)),
            receipt( 7,event("A","E07",1,"INV-005", 500)),
            receipt( 8,event("A","E07",2,"INV-005", 550)),
            receipt( 9,event("B","E08",1,"INV-001", 800)),
            receipt(10,event("B","E09",1,"INV-002", 900)),
            receipt(11,event("B","E10",1,"INV-002", 900)),
            receipt(12,e11),
            receipt(13,event("B","E12",1,null,      1100)),
            receipt(14,event("A","E13",1,"INV-006",1200)),
            receipt(15,event("A","E14",1,"INV-006",1250)),
            receipt(16,event("A","E15",1,"INV-007",1300)),
            receipt(17,e16),
            receipt(18,event("B","E17",1,"inv-003 ",1000)),
            receipt(19,e16), // exact retry of r17
            receipt(20,e11)  // exact retry of r12
        );
    }

    // Remaining methods of the class continue in sections 5.4-5.6.
```

In this fixture, `ingestedAt` differs across retries because each physical receipt has its own arrival time, yet it is **excluded from the Event payload**. The policy collapsing exact retries compares **source event identity/version/payload**, rather than requiring identical ingestion timestamps.

### 5.4. Java Code Part 2: Key Normalization and Message Verification

Append directly below `goldenReceipts()`, **without closing the class brace yet**:

```java
    static KeyCheck checkBusinessKey(Event e) {
        String raw=e.rawOrderNo();
        if (raw==null) {
            return new KeyCheck(
                null,"INVALID_MISSING_BUSINESS_KEY");
        }

        String normalized=raw.strip()
            .toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            return new KeyCheck(
                null,"INVALID_BLANK_BUSINESS_KEY");
        }
        if (!ORDER_FORMAT.matcher(normalized).matches()) {
            return new KeyCheck(
                null,"INVALID_FORMAT_BUSINESS_KEY");
        }
        return new KeyCheck(
            new BusinessKey(
                e.source(),e.tenant(),normalized),
            "OK");
    }

    static void require(boolean ok,String label) {
        if (!ok) throw new IllegalStateException(label);
    }

    static Map<EventVersionKey,Receipt> dedupeVersions(
        List<Receipt> receipts
    ) {
        Map<EventVersionKey,Receipt> accepted=new HashMap<>();
        Set<String> receiptIds=new HashSet<>();

        for (Receipt r : receipts) {
            Objects.requireNonNull(r,"receipt");
            Objects.requireNonNull(r.event(),"event");
            Objects.requireNonNull(r.ingestedAt(),"ingestedAt");
            require(receiptIds.add(r.receiptId()),
                "DUPLICATE_RECEIPT_ID");
            Event e=r.event();
            require(
                SOURCE.equals(e.source())
                && e.tenant()!=null && !e.tenant().isBlank()
                && e.eventId()!=null && !e.eventId().isBlank()
                && e.revision()>0
                && e.amount()!=null,
                "INVALID_EVENT_ENVELOPE");

            EventVersionKey key=e.versionKey();
            Receipt previous=accepted.putIfAbsent(key,r);
            if (previous!=null) {
                // In this fixture, exact payload record equality is
                // used; production needs a schema/digest contract.
                if (!previous.event().equals(e)) {
                    throw new IllegalStateException(
                        "EVENT_VERSION_PAYLOAD_CONFLICT: "+key);
                }
                if (r.ingestedAt().isBefore(
                        previous.ingestedAt())) {
                    accepted.put(key,r);
                }
            }
        }
        return Map.copyOf(accepted);
    }

    static String invariantKeySignature(Event e) {
        KeyCheck check=checkBusinessKey(e);
        if (check.valid()) {
            BusinessKey k=check.key();
            return "VALID|"+k.source()+"|"+
                k.tenant()+"|"+k.normalizedOrderNo();
        }
        // Invalid-key revisions must not collapse under the same
        // identity if raw key shifts NULL -> blank, etc.
        return check.reason()+"|"+
            String.valueOf(e.rawOrderNo());
    }

    static Map<EventIdentity,Event> latestCurrentEvents(
        Map<EventVersionKey,Receipt> acceptedVersions
    ) {
        Map<EventIdentity,Event> current=new HashMap<>();
        Map<EventIdentity,String> keySignatures=
            new HashMap<>();

        for (Receipt r : acceptedVersions.values()) {
            Event e=r.event();
            EventIdentity identity=e.identity();
            String signature=invariantKeySignature(e);
            String previousSignature=
                keySignatures.putIfAbsent(identity,signature);
            if (previousSignature!=null
                && !previousSignature.equals(signature)) {
                throw new IllegalStateException(
                    "IMMUTABLE_BUSINESS_KEY_CHANGED: "+identity);
            }

            Event previous=current.get(identity);
            if (previous==null ||
                e.revision()>previous.revision()) {
                current.put(identity,e);
            }
        }
        return Map.copyOf(current);
    }
```

**Safety guarantees:** `dedupeVersions` **does not** use `Map.put` to overwrite payload conflicts; it checks `equals` first. `latestCurrentEvents` verifies key immutability across revisions via `invariantKeySignature` before selecting the highest revision, ensuring unauthorized source rekeys FAIL rather than splitting identities silently.

Caveat in the example: a `String` signature joined with `|` is just a compact shortcut for a fixture with a restricted key regex; production should compare **structured BusinessKey or typed key-check states** directly, since delimiters inside tenant/source strings can introduce ambiguity if unvalidated. Source commit ordering and CDC tombstones are discussed in later sections; this code assumes source revisions are trusted integers where larger versions are authoritative.

### 5.5. Java Code Part 3: Grouping and Statistics

```java
    static BigDecimal sumRaw(List<Receipt> receipts) {
        BigDecimal total=BigDecimal.ZERO;
        for (Receipt r : receipts) {
            total=total.add(r.event().amount());
        }
        return total;
    }

    static BigDecimal sumEvents(Iterable<Event> events) {
        BigDecimal total=BigDecimal.ZERO;
        for (Event e : events) {
            total=total.add(e.amount());
        }
        return total;
    }

    static Report detect(List<Receipt> receipts) {
        Map<EventVersionKey,Receipt> versioned=
            dedupeVersions(receipts);
        Map<EventIdentity,Event> current=
            latestCurrentEvents(versioned);

        Map<BusinessKey,List<Event>> byBusinessKey=
            new HashMap<>();
        List<InvalidKeyEvent> invalid=new ArrayList<>();
        List<Event> eligible=new ArrayList<>();

        for (Event e : current.values()) {
            KeyCheck check=checkBusinessKey(e);
            if (!check.valid()) {
                invalid.add(new InvalidKeyEvent(
                    e.ref(),e.tenant(),check.reason()));
                continue;
            }
            eligible.add(e);
            byBusinessKey.computeIfAbsent(
                check.key(),ignored -> new ArrayList<>()
            ).add(e);
        }

        List<DuplicateGroup> duplicates=new ArrayList<>();
        int extra=0;
        int affected=0;
        int uniqueOnly=0;

        for (Map.Entry<BusinessKey,List<Event>> entry
                : byBusinessKey.entrySet()) {
            List<Event> events=entry.getValue();
            if (events.size()==1) {
                uniqueOnly++;
                continue;
            }
            extra+=events.size()-1;
            affected+=events.size();

            List<String> refs=events.stream()
                .map(Event::ref)
                .sorted()
                .toList();
            boolean amountsDiffer=false;
            BigDecimal first=events.get(0).amount();
            for (Event e : events) {
                if (first.compareTo(e.amount())!=0) {
                    amountsDiffer=true;
                    break;
                }
            }
            duplicates.add(new DuplicateGroup(
                entry.getKey(),refs,amountsDiffer));
        }

        duplicates.sort(Comparator
            .comparing((DuplicateGroup g)->g.key().tenant())
            .thenComparing(g->g.key().normalizedOrderNo()));
        invalid.sort(Comparator
            .comparing(InvalidKeyEvent::tenant)
            .thenComparing(InvalidKeyEvent::eventRef));

        Report result=new Report(
            receipts.size(),versioned.size(),
            receipts.size()-versioned.size(),
            versioned.size()-current.size(),
            current.size(),eligible.size(),invalid.size(),
            byBusinessKey.size(),duplicates.size(),extra,
            affected,uniqueOnly,
            sumRaw(receipts),sumEvents(current.values()),
            sumEvents(eligible),
            List.copyOf(duplicates),List.copyOf(invalid));

        require(
            result.physicalReceipts()
                ==result.eventVersionRows()
                 +result.verifiedRetries(),
            "RETRY_COUNT_INVARIANT");
        require(
            result.eventVersionRows()
                ==result.currentEvents()
                 +result.supersededRevisions(),
            "REVISION_COUNT_INVARIANT");
        require(
            result.currentEvents()
                ==result.eligibleEvents()
                 +result.invalidKeyEvents(),
            "ELIGIBILITY_INVARIANT");
        require(
            result.eligibleEvents()
                ==result.distinctBusinessKeys()
                 +result.extraOccurrences(),
            "DISTINCT_KEY_INVARIANT");
        require(
            result.eligibleEvents()
                ==result.recordsInDuplicateGroups()
                 +result.uniqueOnlyRecords(),
            "DUPLICATE_GROUP_INVARIANT");

        return result;
    }
```

No `removeIf` or `Map.put` discards duplicate business events. `duplicates` is strictly an **evidence list**; all records remain intact for quarantine, review, and authorized remediation.

### 5.6. Java Code Part 4: Unit Assertions and `main` Method

Final section of the class:

```java
    static void sameAmount(
        BigDecimal actual,String expected
    ) {
        require(
            actual.compareTo(new BigDecimal(expected))==0,
            "AMOUNT_EXPECTED_"+expected);
    }

    static DuplicateGroup findGroup(
        Report r,String tenant,String orderNo
    ) {
        return r.duplicateDetails().stream()
            .filter(g->g.key().tenant().equals(tenant)
                && g.key().normalizedOrderNo().equals(orderNo))
            .findFirst().orElseThrow();
    }

    static void goldenOracle(Report r) {
        require(r.physicalReceipts()==20,"PHYSICAL_20");
        require(r.eventVersionRows()==18,"VERSIONED_18");
        require(r.verifiedRetries()==2,"RETRIES_2");
        require(r.supersededRevisions()==1,"SUPERSEDED_1");
        require(r.currentEvents()==17,"CURRENT_17");
        require(r.eligibleEvents()==16,"ELIGIBLE_16");
        require(r.invalidKeyEvents()==1,"INVALID_1");
        require(r.distinctBusinessKeys()==11,"KEYS_11");
        require(r.duplicateGroups()==5,"GROUPS_5");
        require(r.extraOccurrences()==5,"EXTRA_5");
        require(r.recordsInDuplicateGroups()==10,"AFFECTED_10");
        require(r.uniqueOnlyRecords()==6,"UNIQUE_ONLY_6");
        sameAmount(r.rawAmountSum(),"15900");
        sameAmount(r.currentAmountSum(),"13000");
        sameAmount(r.eligibleAmountSum(),"11900");

        require(r.invalidDetails().equals(List.of(
            new InvalidKeyEvent(
                "E12/v1","B","INVALID_MISSING_BUSINESS_KEY")
        )), "INVALID_E12_ORACLE");

        require(findGroup(r,"A","INV-002").eventRefs()
                .equals(List.of("E02/v1","E04/v1")),
            "A_INV_002");
        require(findGroup(r,"A","INV-004").eventRefs()
                .equals(List.of("E05/v1","E06/v1")),
            "A_INV_004_NORMALIZATION");
        require(findGroup(r,"A","INV-006").eventRefs()
                .equals(List.of("E13/v1","E14/v1")),
            "A_INV_006_CONFLICT");
        require(findGroup(r,"B","INV-002").eventRefs()
                .equals(List.of("E09/v1","E10/v1")),
            "B_INV_002");
        require(findGroup(r,"B","INV-003").eventRefs()
                .equals(List.of("E11/v1","E17/v1")),
            "B_INV_003_NORMALIZATION");
        require(findGroup(r,"A","INV-006")
                .amountDisagreement(),
            "AMOUNT_DISAGREEMENT_MUST_REMAIN_EVIDENCE");
        require(r.duplicateDetails().stream()
                .noneMatch(g->g.key().normalizedOrderNo()
                    .equals("INV-001")),
            "CROSS_TENANT_FALSE_POSITIVE");
        require(r.duplicateDetails().stream()
                .noneMatch(g->g.key().normalizedOrderNo()
                    .equals("INV-005")),
            "REVISION_FALSE_POSITIVE");
    }

    static void sameVersionConflictNegativeTest(
        List<Receipt> fixture
    ) {
        List<Receipt> corrupted=new ArrayList<>(fixture);
        corrupted.add(receipt(
            21,event("A","E16",1,"INV-008",9999)));
        boolean caught=false;
        try {
            detect(corrupted);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "EVENT_VERSION_PAYLOAD_CONFLICT");
        }
        require(caught,"MUST_REJECT_SAME_VERSION_CONFLICT");
    }

    static void immutableKeyChangeNegativeTest(
        List<Receipt> fixture
    ) {
        List<Receipt> corrupted=new ArrayList<>(fixture);
        corrupted.add(receipt(
            21,event("A","E07",3,"INV-999",550)));
        boolean caught=false;
        try {
            detect(corrupted);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "IMMUTABLE_BUSINESS_KEY_CHANGED");
        }
        require(caught,"MUST_REJECT_BUSINESS_KEY_CHANGE");
    }

    public static void main(String[] args) {
        List<Receipt> data=goldenReceipts();
        Report report=detect(data);
        goldenOracle(report);
        sameVersionConflictNegativeTest(data);
        immutableKeyChangeNegativeTest(data);

        System.out.println(
            "RECEIPTS=20 VERSIONS=18 RETRIES=2"
            +" SUPERSEDED=1 CURRENT=17");
        System.out.println(
            "ELIGIBLE=16 INVALID_KEY=1 DISTINCT_KEYS=11"
            +" DUPLICATE_GROUPS=5 EXTRA=5"
            +" AFFECTED=10 UNIQUE_ONLY=6");
        System.out.println(
            "AMOUNTS raw=15900 current=13000 eligible=11900");
        for (DuplicateGroup g : report.duplicateDetails()) {
            System.out.println(
                "DUP "+g.key().tenant()+"/"+
                g.key().normalizedOrderNo()+" "+
                String.join(",",g.eventRefs())+
                " amount_disagreement="+
                g.amountDisagreement());
        }
        for (InvalidKeyEvent bad : report.invalidDetails()) {
            System.out.println(
                "INVALID "+bad.tenant()+"/"+bad.eventRef()
                +" "+bad.reason());
        }
        System.out.println(
            "PASS: exact duplicate keys, retry/revision"
            +" and negative conflict oracles");
    }
}
```

### 5.7. Why Doesn't `Report` Use `double` for Denominators?

Integer counts are stored as `int` in this small fixture, whereas production may use `long` and high-precision measurements may use `BigInteger`/`BigDecimal`. Here is how to compute an exact rate against the published denominator:

```java
// Illustrative snippet, outside the class main method if added
// to an executable source file.
BigDecimal extraOccurrenceRate =
    BigDecimal.valueOf(report.extraOccurrences())
      .divide(
          BigDecimal.valueOf(report.eligibleEvents()),
          6,java.math.RoundingMode.HALF_UP
      );
// 0.312500 = 31.25%
```

If `eligibleEvents()==0`, **never divide by 0** or default to 0%: use `NOT_APPLICABLE` when expected to be genuinely empty, or `NOT_EVALUATED/UNKNOWN` when inputs cannot be verified. A metric must carry **numerator, denominator, grain, validity status, source snapshot, and rule version**, not a bare floating-point ratio.

### 5.8. Expected Output

After assembling sections 5.3–5.6 into one class, if JDK 17 is available:

```text
javac ImmutableBusinessKeyDedupDemo.java
java ImmutableBusinessKeyDedupDemo
```

**Expected output inferred from the fixture and code** (without claiming it was compiled/executed during STEP4):

```text
RECEIPTS=20 VERSIONS=18 RETRIES=2 SUPERSEDED=1 CURRENT=17
ELIGIBLE=16 INVALID_KEY=1 DISTINCT_KEYS=11 DUPLICATE_GROUPS=5 EXTRA=5 AFFECTED=10 UNIQUE_ONLY=6
AMOUNTS raw=15900 current=13000 eligible=11900
DUP A/INV-002 E02/v1,E04/v1 amount_disagreement=false
DUP A/INV-004 E05/v1,E06/v1 amount_disagreement=false
DUP A/INV-006 E13/v1,E14/v1 amount_disagreement=true
DUP B/INV-002 E09/v1,E10/v1 amount_disagreement=false
DUP B/INV-003 E11/v1,E17/v1 amount_disagreement=false
INVALID B/E12/v1 INVALID_MISSING_BUSINESS_KEY
PASS: exact duplicate keys, retry/revision and negative conflict oracles
```

`DUP` lines are sorted by tenant and normalized order number; output order does not depend on `HashMap` iteration order.

### 5.9. Explicit Limitations of the Sample Code

- **Single JVM, immutable snapshot:** data sits in memory; production needs a durable event ledger, committed snapshots, and thread/concurrency control.
- **Integer source revisions:** v2 is authoritative by synthetic contract; production must check CDC LSN/source commit sequences, out-of-order handling, and tombstones.
- **String/record equality:** the demo uses `Event.equals` on a typed record; production needs raw digest/schema/semantic equality with canonicalization versions and hash-collision defenses.
- **Normalization V1:** `strip + uppercase ROOT` is approved for the fixture; it is not automatically right for every locale, country, or document numbering scheme.
- **Simplified key signature:** production should compare typed key states and validate source/tenant strings, avoiding unescaped delimiters.
- **No auto-remediation of duplicates:** `Report` only records groups and evidence; business owners decide merge/delete/rekey actions.
- **Privacy:** source/tenant/order IDs here are synthetic; real systems need masking/ACL and must avoid logging PII or restricted merchant identifiers.

**Why layer the pipeline:** only after resolving retries and revisions can you state “there are 5 extra business-key occurrences” across 16 current eligible events. If source event identities are untrusted, you cannot run a business duplicate gate as if canonicalization were complete.

## 6. PostgreSQL Reconciliation for Java: Canonicalize Source Events Before GROUP BY Business Key

### 6.1. SQL Must Not Use `DISTINCT` to Silently “Fix” Duplicates

Java is the centerpiece of this lesson, yet an **independent SQL check** helps catch bugs in the Java logic. The corresponding sequence is:

```text
raw receipts → (source,eventId,revision) validation
→ one representative per event version
→ newest authoritative revision per source event
→ normalized eligible business key
→ duplicate group metrics + reasons
```

A common anti-pattern query:

```sql
-- Semantically WRONG: keeps one row while discarding evidence
SELECT DISTINCT ON (tenant_id,order_no) *
FROM raw_receipts
ORDER BY tenant_id,order_no,ingested_at DESC;
```

This can drop `E02` or `E04` arbitrarily by arrival time while **mixing retries and revisions**. An approved current view may require a canonical representative, yet **duplicate measurement must occur prior to resolution and preserve all event IDs**.

### 6.2. Self-Contained SQL: 20 Receipts and Golden Counts

The following query uses PostgreSQL `VALUES`/CTEs, **creating no tables and reading no production data**. It reproduces section 4’s fixture exactly. `ingested_at` is omitted from this counting query because same-version retries carry identical payloads; production requires committed snapshots and explicit canonical receipt selection.

```sql
WITH
raw (
    receipt_id,source_name,tenant_id,event_id,
    revision,raw_order_no,amount
) AS (
    VALUES
      ('r01'::text,'SYN_ORDERS'::text,'A'::text,
       'E01'::text,1,'INV-001'::text,100::numeric),
      ('r02','SYN_ORDERS','A','E02',1,'INV-002',200),
      ('r03','SYN_ORDERS','A','E03',1,'INV-003',300),
      ('r04','SYN_ORDERS','A','E04',1,'INV-002',200),
      ('r05','SYN_ORDERS','A','E05',1,'INV-004',400),
      ('r06','SYN_ORDERS','A','E06',1,' inv-004 ',400),
      ('r07','SYN_ORDERS','A','E07',1,'INV-005',500),
      ('r08','SYN_ORDERS','A','E07',2,'INV-005',550),
      ('r09','SYN_ORDERS','B','E08',1,'INV-001',800),
      ('r10','SYN_ORDERS','B','E09',1,'INV-002',900),
      ('r11','SYN_ORDERS','B','E10',1,'INV-002',900),
      ('r12','SYN_ORDERS','B','E11',1,'INV-003',1000),
      ('r13','SYN_ORDERS','B','E12',1,NULL::text,1100),
      ('r14','SYN_ORDERS','A','E13',1,'INV-006',1200),
      ('r15','SYN_ORDERS','A','E14',1,'INV-006',1250),
      ('r16','SYN_ORDERS','A','E15',1,'INV-007',1300),
      ('r17','SYN_ORDERS','A','E16',1,'INV-008',1400),
      ('r18','SYN_ORDERS','B','E17',1,'inv-003 ',1000),
      ('r19','SYN_ORDERS','A','E16',1,'INV-008',1400),
      ('r20','SYN_ORDERS','B','E11',1,'INV-003',1000)
),
version_profiles AS (
    SELECT
      source_name,tenant_id,event_id,revision,
      COUNT(*)::bigint AS physical_n,
      COUNT(DISTINCT ROW(raw_order_no,amount))::bigint
        AS payload_variants
    FROM raw
    GROUP BY source_name,tenant_id,event_id,revision
),
version_rows AS (
    SELECT DISTINCT ON (
      r.source_name,r.tenant_id,r.event_id,r.revision
    )
      r.*
    FROM raw AS r
    JOIN version_profiles AS p
      ON p.source_name=r.source_name
     AND p.tenant_id=r.tenant_id
     AND p.event_id=r.event_id
     AND p.revision=r.revision
    WHERE p.payload_variants=1
    ORDER BY r.source_name,r.tenant_id,
             r.event_id,r.revision,r.receipt_id
),
revision_key_check AS (
    SELECT
      source_name,tenant_id,event_id,
      COUNT(DISTINCT
        COALESCE(UPPER(BTRIM(raw_order_no)),'<NULL>')
      ) AS invariant_key_variants
    FROM version_rows
    GROUP BY source_name,tenant_id,event_id
),
ranked_revisions AS (
    SELECT
      v.*,
      ROW_NUMBER() OVER (
        PARTITION BY source_name,tenant_id,event_id
        ORDER BY revision DESC
      ) AS revision_rank
    FROM version_rows AS v
),
current_events AS (
    SELECT r.*
    FROM ranked_revisions AS r
    WHERE r.revision_rank=1
),
key_checks AS (
    SELECT
      c.*,
      UPPER(BTRIM(c.raw_order_no)) AS canonical_order_no,
      CASE
        WHEN c.raw_order_no IS NULL
          THEN 'INVALID_MISSING_BUSINESS_KEY'
        WHEN BTRIM(c.raw_order_no)=''
          THEN 'INVALID_BLANK_BUSINESS_KEY'
        WHEN UPPER(BTRIM(c.raw_order_no))
               !~ '^[A-Z0-9-]{1,32}$'
          THEN 'INVALID_FORMAT_BUSINESS_KEY'
        ELSE 'OK'
      END AS key_state
    FROM current_events AS c
),
eligible AS (
    SELECT * FROM key_checks WHERE key_state='OK'
),
business_groups AS (
    SELECT
      source_name,tenant_id,canonical_order_no,
      COUNT(*)::bigint AS group_n,
      COUNT(DISTINCT amount)::bigint AS amount_variants,
      STRING_AGG(
        event_id||'/v'||revision::text,','
        ORDER BY event_id,revision
      ) AS member_events
    FROM eligible
    GROUP BY source_name,tenant_id,canonical_order_no
),
summary AS (
    SELECT
      (SELECT COUNT(*) FROM raw) AS physical_receipts,
      (SELECT COUNT(*) FROM version_rows) AS versioned_events,
      (SELECT COUNT(*) FROM current_events) AS current_events,
      (SELECT COUNT(*) FROM eligible) AS eligible_events,
      (SELECT COUNT(*) FROM key_checks
       WHERE key_state<>'OK') AS invalid_key_events,
      (SELECT COUNT(*) FROM business_groups) AS distinct_keys,
      (SELECT COUNT(*) FROM business_groups
       WHERE group_n>1) AS duplicate_groups,
      (SELECT COALESCE(SUM(group_n-1),0)
       FROM business_groups WHERE group_n>1)
         AS extra_occurrences,
      (SELECT COALESCE(SUM(group_n),0)
       FROM business_groups WHERE group_n>1)
         AS affected_events,
      (SELECT COUNT(*) FROM business_groups
       WHERE group_n=1) AS unique_only_events,
      (SELECT SUM(amount) FROM raw) AS raw_sum,
      (SELECT SUM(amount) FROM current_events) AS current_sum,
      (SELECT SUM(amount) FROM eligible) AS eligible_sum,
      (SELECT COUNT(*) FROM version_profiles
       WHERE payload_variants>1) AS payload_conflicts,
      (SELECT COUNT(*) FROM revision_key_check
       WHERE invariant_key_variants>1) AS key_change_conflicts
)
SELECT *,
  physical_receipts-versioned_events
    AS verified_retry_surplus_if_no_conflicts,
  versioned_events-current_events AS superseded_revisions
FROM summary;
```

### 6.3. Expected SQL Result

```text
physical_receipts                    = 20
versioned_events                     = 18
current_events                       = 17
eligible_events                      = 16
invalid_key_events                   =  1
distinct_keys                        = 11
duplicate_groups                     =  5
extra_occurrences                    =  5
affected_events                      = 10
unique_only_events                   =  6
raw_sum                              = 15900
current_sum                          = 13000
eligible_sum                         = 11900
payload_conflicts                    =  0
key_change_conflicts                 =  0
verified_retry_surplus_if_no_conflicts= 2
superseded_revisions                 =  1
```

This result must match Java on **counts, amounts, and member event IDs**. An aggregation query returning numbers while `payload_conflicts>0` or `key_change_conflicts>0` **must not PASS**. Notice the SQL demo excludes conflicted event versions from `version_rows`; production must **gate before reading summary** so fewer duplicates aren’t reported simply because conflicted records were filtered out.

### 6.4. SQL Listing Exactly the Five Collision Groups

To independently verify ordering and member IDs without relying on section 6.2’s query, we can start from a **pre-canonicalized** table of values (only current eligible source events). This is a **business-grouping layer test**, not a substitute for identity validation in the main query:

```sql
WITH current_eligible(
    source_name,tenant_id,event_id,raw_order_no,amount
) AS (
    VALUES
      ('SYN_ORDERS'::text,'A'::text,'E01'::text,
       'INV-001'::text,100::numeric),
      ('SYN_ORDERS','A','E02','INV-002',200),
      ('SYN_ORDERS','A','E03','INV-003',300),
      ('SYN_ORDERS','A','E04','INV-002',200),
      ('SYN_ORDERS','A','E05','INV-004',400),
      ('SYN_ORDERS','A','E06',' inv-004 ',400),
      ('SYN_ORDERS','A','E07','INV-005',550),
      ('SYN_ORDERS','B','E08','INV-001',800),
      ('SYN_ORDERS','B','E09','INV-002',900),
      ('SYN_ORDERS','B','E10','INV-002',900),
      ('SYN_ORDERS','B','E11','INV-003',1000),
      ('SYN_ORDERS','A','E13','INV-006',1200),
      ('SYN_ORDERS','A','E14','INV-006',1250),
      ('SYN_ORDERS','A','E15','INV-007',1300),
      ('SYN_ORDERS','A','E16','INV-008',1400),
      ('SYN_ORDERS','B','E17','inv-003 ',1000)
)
SELECT
    tenant_id,UPPER(BTRIM(raw_order_no)) AS order_no,
    COUNT(*) AS group_n,
    COUNT(DISTINCT amount)>1 AS amount_disagreement,
    STRING_AGG(event_id,',' ORDER BY event_id) AS event_ids
FROM current_eligible
GROUP BY source_name,tenant_id,UPPER(BTRIM(raw_order_no))
HAVING COUNT(*)>1
ORDER BY tenant_id,order_no;
```

| Tenant | Order no | Events | Different amount |
|---|---|---|---|
| A | INV-002 | E02,E04 | false |
| A | INV-004 | E05,E06 | false |
| A | INV-006 | E13,E14 | **true** |
| B | INV-002 | E09,E10 | false |
| B | INV-003 | E11,E17 | false |

**Normalization parity warning:** PostgreSQL `BTRIM + UPPER` in this example matches Java `strip + toUpperCase(Locale.ROOT)` for **ASCII characters** in the fixture; under Unicode or special locales, the two engines may diverge. Before going to production, establish a single canonicalization source of truth (library/ICU/version, collation, Unicode normalization, business aliases), test them together, and avoid cross-engine duplicate measurement before canonicalization equivalence is proven.

### 6.5. Does a Database UNIQUE Constraint Replace DQ Detection?

If the business rule genuinely requires **one current order per tenant/order number**, the database can protect that invariant on a **current authoritative orders** table, for example:

```sql
-- Standalone schema example: do not run against tables already
-- holding duplicate data without migration/backfill/exception policies.
CREATE TABLE current_order_headers (
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    order_no_norm text NOT NULL,
    source_event_id text NOT NULL,
    source_revision bigint NOT NULL,
    amount numeric(18,2) NOT NULL,
    CONSTRAINT current_order_business_key_unique
      UNIQUE (source_name,tenant_id,order_no_norm),
    CONSTRAINT current_order_key_not_blank
      CHECK (order_no_norm<>'')
);
```

A `UNIQUE` constraint prevents **two current rows with the same key from committing** under the DB’s transaction concurrency model, yet:

- It does not distinguish source retries, event revisions, business conflicts, or case normalization.
- It does not fix pre-existing duplicates; batch loads may fail and require staging/quarantine.
- It does not guarantee all external sources/partitions are present.
- If the current table supports `soft_deleted` or valid-time states, the constraint must match state and history.
- It does not replace storing **rejected records and evidence**, nor does it replace uniqueness quality metrics/reports.
- If tenant/source is not part of the real business scope, this constraint can mask cross-source duplicates.

Production systems typically need **both write-time protection** (constraints/transactions) **and read-time quality controls** (profiling/monitoring/auditing). `UNIQUE` is never proof that upstream systems are duplicate-free.

### 6.6. Distinguishing Unique Constraints and Unique Indexes with NULL

If `order_no_norm` is NULL, many database semantics allow multiple NULLs in a unique constraint unless special constraint options are used. Here, business keys **must be valid and NOT NULL**, so enforce `NOT NULL` and **evaluate missing-key quality rules separately**.

Never use `NULL` as a “shared bucket key” to group all records missing an ID and label them duplicates. A missing key is a **completeness/validity** failure, not proof that two entities are the same.

## 7. Key Choices That Cause False Positives and False Negatives

### 7.1. Omitting Tenant from Key: False Positive

Suppose Java groups solely by `normalizedOrderNo`:

```text
A/INV-001 → E01
B/INV-001 → E08
```

It classifies two valid orders in separate tenants as duplicates. Under `(source,tenant,order)`, there must be **two distinct business keys**. Grouping without tenant can report **6 duplicate groups** or more depending on the dataset, generating false-positive quality alerts.

### 7.2. Including Amount/Status in Key: False Negative

Two events:

```text
A/INV-006 E13 amount=1200
A/INV-006 E14 amount=1250
```

If grouped by `(tenant,order_no,amount)`, they fall into two groups and the duplicate is **missed**. Amount is a business attribute **to compare** as evidence, not part of immutable identity.

### 7.3. Skipping Normalization: Missing Character-Case/Whitespace Duplicates

```text
A raw "INV-004"  from E05
A raw " inv-004 " from E06
```

Raw string equality yields **different**; once normalized per source contract, both yield the exact same business key. Omitting normalization or normalizing inconsistently between SQL and Java causes **false negatives**.

### 7.4. Over-Aggressive Normalization: Merging Distinct Valid Keys

Suppose a domain has two valid distinct codes:

```text
INV-A-01
INVA-01
```

Arbitrarily **stripping all hyphens** turns both into `INVA01`, creating a false-positive collision. Never apply `replaceAll("[^A-Z0-9]","")` to identifiers if whitespace or hyphens carry meaning. Normalization rules must be approved by the **domain owner** with regression tests.

### 7.5. Grouping Line Items as Order Headers

An order has three line items with `order_no=INV-100` and `line_no=1,2,3`. If the grain is **order line**, the proper business key may be `(tenant,order_no,line_no)`. Grouping solely by `order_no` flags three **completely valid** rows as duplicates.

Conversely, if the rule measures **order-header uniqueness**, line-item records must be aggregated or resolved to header grain before checking rather than changing keys ad hoc across queries.

### 7.6. Reusing Business IDs Over Time

A legacy system might reset invoice sequence numbers each year. If the contract states `invoice_no` is unique only per `(legal_entity,fiscal_year)`, checking `invoice_no` globally across all time creates false positives. Dropping `fiscal_year` when multi-year history exists is incorrect.

For keys with **valid-time overlap constraints**, an identifier may be reused **after prior validity ends** without overlapping. Uniqueness then becomes **temporal uniqueness**, not `GROUP BY(key) HAVING COUNT(*)>1` across all history.

### 7.7. Multisource Mirrors and Entity Resolution

If ERP and CRM both store copies of **the same invoice**, keying by `(source,tenant,invoice)` treats them as distinct and misses cross-source duplicates. Conversely, dropping `source` creates false positives when two systems maintain independent namespaces.

You need an authoritative **cross-source canonical identifier map** (e.g., source-system mapping table, approved global invoice ID, or entity matching policy), with confidence scores and evidence if matching is probabilistic. Never turn fuzzy match scores into deterministic duplicates by merging raw keys haphazardly.

### 7.8. Hash Collisions and Canonical Digests

Using `hashCode()` or a truncated hash instead of the original canonical key risks **hash collisions**. A Java `HashMap` still checks `equals`, so a hash collision is just a bucket collision, not a business duplicate. Storing **only a 32-bit hash** in a DB as key identity, however, can merge two distinct values into one.

For huge identifiers, strong digests help fast lookups, **provided** you retain raw canonical keys in authorized storage and enforce exact equality / collision checks. For PII, keyed hashes/HMAC plus ACLs are preferable to raw logs; never declare a hash “non-sensitive” by default.

### 7.9. Key Changes Across Revisions Are Not Duplicates

If E07/v3 changes `INV-005→INV-999`:

- Under an immutable-key contract, this is an **identity invariant violation** or an unhandled authorized rekey.
- Do not create `INV-999` as a second order, nor delete `INV-005` without lineage.
- Use an old→new alias/rekey workflow with effective timelines and assess impacted consumers.
- Preserve the revision ledger and approvals so replay does not drop records.

When a source confirms a business key truly is mutable, **update the invariant definition** and select another stable source ID rather than fighting the source in code.

## 8. Multi-Worker Java Execution: Concurrency, Idempotency, and Uniqueness Cannot Rely on `HashMap` Alone

### 8.1. Classic Race Condition

Suppose two consumers simultaneously receive:

```text
Worker W1: E02, tenant A, INV-002
Worker W2: E04, tenant A, INV-002
```

If each worker runs in a separate JVM:

```text
W1: local Map does not contain INV-002 → insert
W2: local Map does not contain INV-002 → insert
```

Both observe “unique”, even though the source emitted two events sharing one key. **Even a thread-safe `ConcurrentHashMap` cannot enforce uniqueness across multiple JVMs, processes, or partitions** without shared durable authoritative state.

### 8.2. Layered Controls

| Layer | Control | Limitation |
|---|---|---|
| Java local batch | `Map<BusinessKey,List<Event>>` to detect collisions | Scoped strictly to the batch/snapshot being scanned |
| Shared state store | State keyed by canonical business key with fencing/versions/TX | Requires eviction/replay policies and consistency guarantees |
| Relational database | `UNIQUE(source,tenant,order_no_norm)` on authoritative current view | May reject writes; needs staging/quarantine evidence |
| CDC/event log | Immutable event revisions, source commit ordering, idempotent processing | Does not enforce business uniqueness by itself |
| Periodic DQ reconciliation | Full/snapshot scan catching violations that bypassed ingest checks | Runs on schedule lag; must verify source coverage |

Many systems require **both ingest-time protection and periodic verification** because data may arrive via alternate write paths, legacy imports, or out-of-band backfills.

### 8.3. Transactional Business-Key Claim Design

Illustrative claim tables:

```sql
CREATE TABLE dq_current_key_claims (
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    order_no_norm text NOT NULL,
    authoritative_event_id text NOT NULL,
    current_revision bigint NOT NULL,
    source_snapshot_id text NOT NULL,
    PRIMARY KEY (
      source_name,tenant_id,order_no_norm
    )
);

CREATE TABLE dq_key_collision_cases (
    case_id text PRIMARY KEY,
    source_name text NOT NULL,
    tenant_id text NOT NULL,
    order_no_norm text NOT NULL,
    first_event_id text NOT NULL,
    conflicting_event_id text NOT NULL,
    detection_snapshot_id text NOT NULL,
    case_state text NOT NULL,
    detected_at timestamptz NOT NULL
);
```

When processing an incoming keyed event:

```text
BEGIN TRANSACTION
  1. Insert/verify physical receipt idempotently.
  2. Check source identity and event version conflict.
  3. Resolve authorized current revision with revision fence.
  4. Validate immutable normalized business key.
  5. Try claim/update business key in durable store.
     - no owner: create claim for this source event.
     - same owner/source logical event: revision update.
     - different owner: create collision case + quarantine/HOLD.
  6. Store DQ outcome + outbox event in same transaction.
COMMIT
ACK message after durable commit
```

A PostgreSQL pattern for initial claiming:

```sql
INSERT INTO dq_current_key_claims (
  source_name,tenant_id,order_no_norm,
  authoritative_event_id,current_revision,source_snapshot_id
) VALUES (
  :source,:tenant,:order_no_norm,
  :event_id,:revision,:snapshot_id
)
ON CONFLICT (
  source_name,tenant_id,order_no_norm
) DO NOTHING
RETURNING authoritative_event_id;
```

If `RETURNING` yields no row, code **must read the current claim inside the transaction and compare authoritative event identities**, then record collision evidence or apply an update from the same owner. **`DO NOTHING` by itself is not duplicate detection**—it silently drops requests unless conflicts are inspected.

Under concurrency, handle races between `INSERT` and `SELECT`, select proper transaction isolation/locking, handle retries, and use an idempotent outbox; unique constraints are the last line of defense, never a substitute for a sound transaction state machine. Never rely on “SELECT then INSERT” without a unique constraint.

### 8.4. Idempotency Keys Differ from Business Keys

```text
Receipt idempotency:
  (source,physical_receipt_id)

Source event/version idempotency:
  (source,tenant,event_id,revision)

Business uniqueness:
  (source,tenant,normalized_order_no)

Collision-case idempotency:
  (rule_version,snapshot_scope,business_key,
   sorted_event_identity_set_digest)
```

A new `receipt_id` can redeliver the **same event version**. A distinct `event_id` can carry the **same business key**. A new revision can keep the **same event ID and business key** with an updated payload. **Never reuse a single key across all idempotency and uniqueness layers.**

### 8.5. At-Least-Once, Exactly-Once, and ACK After Commit

Message brokers commonly redeliver after consumer crashes. Safe flow:

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Java Consumer
    participant D as Durable DQ DB
    B->>C: event E04/v1
    C->>D: TX: receipt, identity, business-key claim
    D-->>C: Collision A/INV-002 committed
    C->>B: ACK after commit
    Note over C,D: Retry cannot erase collision evidence
```

ACKing **before** durable commit risks losing the event on crash and turning a collision into a false PASS. If the broker redelivers **after** commit but before ACK, idempotency state prevents duplicate collision cases or double-counted events.

Stream-engine “exactly-once” does not automatically guarantee exactly-once across **external side effects** like databases, emails, or downstream APIs. You still need transactional outboxes/inboxes, stable keys, and disciplined replay policies.

### 8.6. CDC Updates, Deletes, and Current-vs-History

Event E07/v2 keeps business key INV-005 while updating amount. A consumer receiving v2 should:

1. Verify the source revision is newer than v1.
2. Preserve the immutable key.
3. Update current amount 500→550.
4. Keep current order count unchanged and avoid emitting a duplicate.
5. Retain historical v1 for audit.

If an authoritative `DELETE`/tombstone removes E07:

- The current view can remove E07 per domain state rules.
- Key claim `INV-005` may be released, tombstoned, or reserved permanently depending on the **key reuse policy**.
- Historical duplicates remain preserved by as-of snapshot.
- All indexed/aggregated metrics require **retraction/recomputation**, not append-only updates.
- If keys can be reused after deletion, establish an explicit effective-time contract rather than assuming “delete immediately frees the code for reuse”.

### 8.7. Out-of-Order Versions and Source Authority

```text
09:00 receive E07/v2 amount550
09:01 receive E07/v1 amount500 (redelivery delayed)
```

Current must still remain **v2** rather than choosing `MAX(ingested_at)`. If the source permits version gaps (`v1→v3`), you may temporarily emit `WAITING_FOR_MISSING_REVISION` per contract or accept v3 when source commit ordering proves completeness. Never turn version gaps into business duplicates.

If the same `event_id/revision` carries two differing payloads, emit **`EVENT_VERSION_PAYLOAD_CONFLICT`**. Source sequence/LSN/transaction ID, digests, and schema versions drive the investigation; ingestion arrival order is not source truth.

### 8.8. State TTL and Time-Bounded Uniqueness

A state store cannot keep every business key forever without a retention policy. Yet evicting keys too early allows a replayed old order to look like a “new order” and slip past duplicate detection.

Distinguish clearly:

- **Transport dedupe TTL:** retention window for source event/version idempotency against retries.
- **Business key uniqueness horizon:** the full lifetime of an order or the effective period defined in the business contract.
- **Audit retention:** how long collision evidence and historical decisions are kept.
- **Late-event window:** how late a source may send corrections or backfills.

Never use a 24-hour broker retry retention as a business uniqueness horizon if keys must remain unique across years. To evict old state safely, maintain committed checkpoints/snapshots, durable claims, or an authoritative partitioned historical uniqueness index.

### 8.9. Key Partitioning and Global Grouping

If a stream partitions by `event_id`, E02 and E04 (having different event IDs) can land on **two different shards** even though both carry business key INV-002. Each shard’s local Map sees no collision. Strategies:

1. Repartition by **canonical BusinessKey** prior to uniqueness checks.
2. Use a centralized/transactional key registry.
3. Run global batch reconciliation with full key/identity coverage.

Summing per-shard `COUNT(DISTINCT)` values does not equal global distinct count when a business key spans partitions. Sketches (such as HyperLogLog) can estimate key cardinality for profiling, but **never replace exact member IDs and evidence** when making quarantine decisions.

### 8.10. Kafka Keys, Tenants, and Security Pitfalls

A topic partition key may embed tenant/order info and leak sensitive identifiers into logs or metrics if unhandled. Best practices:

- Encode partition keys via a versioned schema rather than concatenating unescaped delimited fields.
- Enforce tenant isolation, authorization, and PII masking.
- Guarantee the same `BusinessKey` routes to the same authority/partition **whenever** relying on partition-local detection.
- Account for repartitioning, topic migrations, and consumer-group scaling altering local state affinity.
- Ensure recovery/rebalances restore state from checkpoints and replay without inflating counts.

**Concurrency safety does not imply business correctness**: a serializable transaction using the wrong key grain still yields wrong conclusions. You need both sound business contracts and sound engineering.

## 9. Metric Design and Quality Gates: Publishing Both Duplicates and Coverage Accurately

### 9.1. Numbers That Must Align on the Same Snapshot

| Metric | Golden fixture | Meaning |
|---|---:|---|
| `physical_receipts_n` | 20 | Total physical deliveries. |
| `event_version_rows_n` | 18 | Unique source/event/version tuples after verified retries. |
| `verified_redeliveries_n` | 2 | Surplus deliveries. |
| `current_logical_events_n` | 17 | Active current events after revision reconciliation. |
| `invalid_business_key_n` | 1 | E12 with NULL key. |
| `eligible_business_key_events_n` | 16 | Current events carrying valid keys. |
| `distinct_business_keys_n` | 11 | Scoped unique business identifiers. |
| `duplicate_groups_n` | 5 | Keys having at least 2 current events. |
| `extra_occurrences_n` | 5 | Sum of `group_size−1`. |
| `affected_events_n` | 10 | Events belonging to duplicate groups. |
| `unique_only_events_n` | 6 | Events in size-1 groups. |
| `payload_conflicts_n` | 0 | Same source/event/revision with differing payloads. |
| `immutable_key_change_n` | 0 | Same source/event changing keys across revisions. |

**Duplicate group count cannot substitute for affected event count.** One group of size 100 is still just one duplicate group, yet represents **99 extra occurrences and 100 affected events**; reporting only “1 faulty group” drastically understates impact.

### 9.2. Denominators and Unevaluated States

Named rates with explicit denominators:

\[
\begin{aligned}
\mathrm{EligibleCoverage}
&=\frac{16}{17}=94{.}1176\ldots\%,\\
\mathrm{InvalidKeyRate}
&=\frac1{17}=5{.}8823\ldots\%,\\
\mathrm{ExtraOccurrenceRate}
&=\frac5{16}=31{.}25\%,\\
\mathrm{AffectedRecordRate}
&=\frac{10}{16}=62{.}5\%,\\
\mathrm{DuplicateGroupShare}
&=\frac5{11}\approx45{.}45\%.
\end{aligned}
\]

If `eligible_n=0` and the source manifest is not final, never report `0/0=0% duplicates`; use **`NOT_EVALUATED_SOURCE_INCOMPLETE`**. If the population is proven genuinely empty per contract, report **`NOT_APPLICABLE_EXPECTED_EMPTY`** per policy.

If canonicalization hits an event-version conflict, never compute “PASS uniqueness” across just the remaining 16 eligible current events. Whenever events are quarantined, track `unknown/undetermined_n` explicitly to avoid fabricated denominators.

### 9.3. Uniqueness Dimension vs Validity/Completeness Dimension

E12 has a NULL order number. It should emit:

```text
DQ business key validity/completeness:
  E12 → INVALID_MISSING_BUSINESS_KEY

DQ scoped uniqueness:
  E12 → NOT_ASSESSED_NO_VALID_BUSINESS_KEY
```

Never do:

```text
NULL, NULL, NULL → one "duplicate NULL key" group
```

unless the domain contract genuinely assigns meaning to NULL as a business identifier (rare in order numbering). A **key validity** violation does not prove **duplicate entity identity**.

### 9.4. Criticality-Based Quality Gate

An illustrative policy (not a universal mandatory SLA):

```text
Critical order-header uniqueness:
  source manifest final and complete? otherwise HOLD
  event/version integrity verified? otherwise HOLD
  immutable key invariant satisfied? otherwise HOLD
  invalid business keys == 0? otherwise FAIL_VALIDITY
  duplicate business key groups == 0? otherwise FAIL_UNIQUENESS
  all applicable records evaluated? otherwise NOT_EVALUATED
  if all gates PASS → release eligible data
```

The golden fixture has **1 invalid key** and **5 duplicate groups**, so it **FAILS** both validity/completeness and uniqueness. If the source manifest is incomplete, it may simultaneously carry `NOT_EVALUATED_SOURCE_INCOMPLETE`; a clean subset **must never** be declared globally unique across the entire source.

For profiling/WARN policies, release might proceed while logging affected records/IDs and tracking owner follow-up. Any business-approved exception must specify **reason, scope, expiry, approver, and consumer impact**, without changing the historical FAIL metric to PASS.

### 9.5. Result JSON with Explicit Metadata

```json
{
  "evaluation_run_id": "SYN-DQ-JAVA-008",
  "dataset": "synthetic_order_headers",
  "source_system": "SYN_ORDERS",
  "tenant_scope": ["A", "B"],
  "source_snapshot_id": "SYN-S1",
  "manifest_id": "SYN-EVENTS-17-FINAL",
  "source_event_grain": "source+tenant+event_id",
  "business_key_schema": ["source","tenant","normalized_order_no"],
  "normalization_version": "ORDER_KEY_V1",
  "rule_id": "DQ-ORDER-UNIQUE",
  "rule_version": "v1",
  "counts": {
    "physical_receipts": 20,
    "versioned_events": 18,
    "verified_redeliveries": 2,
    "current_events": 17,
    "valid_key_events": 16,
    "invalid_key_events": 1,
    "distinct_business_keys": 11,
    "duplicate_key_groups": 5,
    "extra_occurrences": 5,
    "affected_events": 10
  },
  "rates": {
    "eligible_coverage": 0.9411764705882353,
    "extra_occurrence_rate": 0.3125,
    "affected_record_rate": 0.625
  },
  "decision": {
    "status": "FAIL",
    "reason_codes": [
      "INVALID_BUSINESS_KEY",
      "DUPLICATE_BUSINESS_KEY"
    ],
    "publish_allowed": false
  },
  "evidence_ref": "restricted://synthetic/dq/order-unique-008"
}
```

This is an **illustrative contract**, not a live API response. `source_snapshot_id`/`manifest_id` are synthetic labels. Production must possess an expected source manifest or CDC cutoff aligned with the source; never assume `17 current events` is everything expected just because `Map.size()==17`.

### 9.6. DQ Metrics Cannot Be Isolated from Data Profiling and Lineage

When group INV-006 carries two amounts (1200 and 1250), beyond uniqueness you must investigate:

- **Accuracy:** which source/ledger holds the authoritative amount?
- **Consistency:** do customer order totals match invoice ledger totals?
- **Completeness:** was a source event/revision dropped, leaving the wrong current winner?
- **Timeliness:** did one event arrive past the cutoff?
- **Validity:** does the order number conform to the source schema version?

Knowing `duplicate_groups_n=5` alone is insufficient for RCA. Data profiling by **tenant/source/day/batch**, schema/identity checks, and payload lineage uncover upstream defects instead of blindly deleting rows downstream.

### 9.7. Detecting Duplicates Is Not Resolving Duplicates

Never do:

```text
detect collision → pick MAX(ingested_at) as winner
  → DROP other event → reset duplicate_groups=0 → PASS
```

A valid resolver must define:

- **Who owns truth?** System of record or human reviewer?
- **Decision criteria:** verified source commit ordering, business state, signed correction/merge.
- **Scope of correction:** current view, historical as-of views, downstream foreign keys.
- **Reversibility/audit:** retain both event IDs, payload digests, and revision IDs.
- **Revalidation:** after correction/replay, re-run exact uniqueness and dependent quality rules.

When authority is absent or amounts disagree, **HOLD/REVIEW_PENDING** is often the only safe choice.

## 10. Distributed Monitoring: Late Duplicates, Source Gaps, and Drift Over Time

### 10.1. Do Not Check Uniqueness Only Within One Input Batch

Suppose E04 arrives today while E02 landed yesterday. If Java groups only today’s batch, `INV-002` has size 1 locally and looks **unique**, even though the full current snapshot holds both E02 and E04.

You need **cross-batch state** or reconciliation over the authoritative source snapshot:

```text
batch_duplicate = same key appears >1 inside this batch
global_current_duplicate = same business key has >1
  authoritative current source events in full scope
```

These are distinct metrics. Business uniqueness DQ gates generally require **global current scope**, not a batch-local slice.

### 10.2. Event Time Differs from Ingest Time

A source event may have `business_day=2026-12-08` while `ingested_at=2026-12-10` due to backfill. If the uniqueness window tracks **business day**, filtering solely by ingestion day misses an older event sharing that key.

Persist:

```text
source_event_time
business_valid_from/business_day
source_commit_time/offset
receipt_ingested_at
as_of_evaluation
source_snapshot_id
```

Compare records using the **time scope of the business-key contract**, govern snapshot visibility using **source commit/snapshot authority**, and measure SLAs using arrival timing. Never collapse these timestamps into one.

### 10.3. Missing Source Partitions Can Hide Duplicates

If a tenant partition is missing, `COUNT(DISTINCT)` across observed rows can look unique while duplicate records sit inside the missing partition. The independent expected manifest should track:

```text
expected_partitions_n
observed_partitions_n
expected_event_ids_or_control_totals
observed_event_identity_coverage
missing_source_events
evaluation_coverage
```

When the expected manifest is not final, mark subset uniqueness results as **PARTIAL/NOT_EVALUATED**, never PASS merely because `duplicate_groups=0`.

### 10.4. Cross-Window Corrections

Suppose E13’s `business_day` is corrected from the 8th to the 9th while keeping order key INV-006. If uniqueness is scoped per day, reconcile:

- **Old day 08:** retract E13’s contribution.
- **New day 09:** add E13 and re-check for collisions.
- **Historical views:** preserve old and new states per authoritative revisions.
- **Global key uniqueness:** still the same business key if day is not part of the key; must not fabricate extra logical orders.

If the source key genuinely uses `(tenant,year,order_no)`, changing year may represent an **immutable key mutation**, requiring an authorized rekey policy rather than a simple partition move.

### 10.5. Proving “Zero Duplicates” Requires Bounded Completeness

An exact check across a full **observed** snapshot can prove:

```text
No duplicate business keys among observed canonical
  eligible events of source snapshot S1.
```

It **does not** automatically prove:

```text
No duplicate business keys among all source events
  that were expected by business deadline.
```

Proving the latter requires an expected manifest, producer completeness/finality, and evaluation coverage. For zero-tolerance duplicate rules, a single observed collision is enough to prove FAIL; **zero observed collisions, however, is insufficient to prove whole-source PASS** when source data is incomplete.

### 10.6. Use Approximate Cardinality Only Where Appropriate

HyperLogLog can estimate `COUNT(DISTINCT business_key)` for large-scale trend monitoring with bounded memory; it **cannot supply exact member IDs** or deterministic proof that two events share a key. If a release gate requires exact uniqueness, use full keyed comparisons or durable keyed state.

Sampling can also **miss rare duplicates**; finding zero collisions in a sample never proves zero collisions in the population. Use sampling/sketches to **prioritize investigations** (reporting proper RSE/confidence intervals where applicable), never to turn an exact gate into an approximate PASS.

### 10.7. Benchmarks: Optimize Without Breaking Key Groups

A valid benchmark must hold constant:

```text
same source snapshot/manifest
same canonicalization & event revision contract
same BusinessKey schema + normalization version
same tenant/day/scope
same exact group members and invalid key IDs
same duplicate metrics/denominators/reason codes
same security boundary
```

Measure `physical bytes, CPU, memory/shuffle, p50/p95 latency, conflict backlog, revision replay latency`. When comparing Java local grouping against distributed grouping, never claim a performance win if it **drops cross-shard collisions** or shortens state TTL contrary to the business contract.

## 11. Runbook for Handling Business Duplicates in Java Pipelines

### 11.1. From Detection to Investigation

An operational runbook should execute in order:

1. **Lock context:** source/tenant/business grain, source snapshot, cutoff, rule version, and normalization version.
2. **Verify source completeness:** are manifest/partition control totals complete and did the evaluator finish?
3. **Reconcile transport:** physical receipts, exact retries, and same-version payload conflicts.
4. **Reconcile revisions:** were current events chosen by authoritative version/LSN?
5. **Check immutable-key violations:** are there any unapproved source rekeys?
6. **Check invalid keys:** missing/blank/invalid business keys quarantined and reported separately.
7. **Group current eligible events:** capture exact group members, keys, and counts.
8. **Classify collisions:** identical business content, conflicting attributes, multi-source mirrors, or order-line granularity errors.
9. **Identify owner and blast radius:** which source is accountable and which consumers already read the data?
10. **Apply approved resolution policy if present:** merge/link/delete/hold by source authority, never pick winner by arrival time.
11. **Controlled replay:** persist audit history, old/new revisions, and idempotent alerts/outbox events.
12. **Re-evaluate quality gates:** uniqueness, completeness, accuracy, consistency, and consumer reconciliation.

### 11.2. When a System Reports Too Many Duplicate Groups

If duplicate groups spike unexpectedly:

- Check whether `tenant/source/legal_entity/fiscal_year` was dropped from the composite business key.
- Check whether order-line rows are being evaluated with an order-header key.
- Check whether event revisions are mistakenly treated as independent events.
- Check overly aggressive normalization—especially hyphens, Unicode, casefolding, and empty strings.
- Check recent source mapping changes or rekey migrations.
- Check whether stream rebalance/replay duplicated source events vs merely replaying physical receipts.
- Compare against golden fixtures and exact member IDs before loosening thresholds.

**Resist raising tolerated duplicates from 0 to 5** just to clear red alerts; business-key schema drift may signal a serious identity-layer defect.

### 11.3. When Duplicate Counts Drop Suddenly After a Deploy

A drop from 5 groups to 0 may stem from:

```text
good cause:
  source fixed the upstream bug and authorized corrections landed.

bad causes:
  Map.put() kept only one event per business key.
  DISTINCT ON raw_order_no erased evidence.
  amount/status was added to BusinessKey.
  scan covered only one partition/tenant instead of full scope.
  invalid/unavailable items dropped from denominator.
  canonicalizer hit conflicts and silently skipped records.
```

Before celebrating improved quality, check the **group membership oracle, expected source coverage, invalid/unknown counts, source snapshot, and rule/normalization version diffs**.

### 11.4. When E13 and E14 Share a Key with Differing Amounts

Golden case:

```text
A/INV-006:
  E13/v1 amount=1200
  E14/v1 amount=1250
```

Differing amounts **neither change the business key** nor **automatically prove** which record should win. Procedure:

1. Open a collision case recording both event identities, payload/source digests, and amounts.
2. Inspect system of record, source commit IDs, authoritative order header, and external invoice/ledger references.
3. Determine whether this is duplicate ingestion, duplicate business creation, or two entities reusing a code by mistake.
4. Once a correction is approved, apply an audited event revision/alias/merge and update downstream foreign keys/aggregates.
5. While unresolved, remain **REVIEW_PENDING/HOLD**; never use `MAX(amount)` or `MAX(ingested_at)` to pick a winner.
6. Re-run impacted rules and control totals against the updated snapshot.

### 11.5. When E07/v2 Arrives Before E07/v1

If a worker receives v2 first and v1 afterward:

- Source event identity remains `E07`; v2 stays current under authoritative source ordering.
- v1 enters history only and does not create another current order.
- Business key across revisions must remain `A/INV-005`.
- Replay must not downgrade current amount 550 back to 500 just because v1 arrived late.
- Monitoring should track `late_revision_delivery` separately from business duplicates.

If the source-version contract itself is unverified, HOLD rather than guessing update order from wall-clock times.

### 11.6. When Record E12 Is Missing a Business Key

```text
B/E12/v1 rawOrderNo=NULL
amount=1100
```

It is a **current event** and must still be reconciled and audited. Yet it lacks a scoped valid `BusinessKey` for uniqueness evaluation:

```text
invalid_business_key_n += 1
eligible_business_key_n unchanged
unique_key_group membership = none
quality outcome = FAIL_REQUIRED_BUSINESS_KEY
uniqueness applicability = NOT_ASSESSED_INVALID_KEY
```

Do not classify E12 as a business duplicate of any other NULL; never omit E12 from `current_logical_events_n` to make the source appear 100% valid.

### 11.7. When Kafka/Queues Deliver the Same Event Multiple Times

For example, r19 redelivers E16/v1:

- `physical_receipts_n` increases by 1.
- `verified_redeliveries_n` increases by 1 if same-version payload matches identically.
- `event_version_rows_n`, `current_events_n`, and `duplicate_groups_n` **remain unchanged**.
- Offset/ACK/receipt ledger and outbox processing must be idempotent.
- Do not open a collision case for E16 when only one current logical event holds INV-008.

If a retry arrives with amount 9999 under the same E16/v1 identity, it is **not a verified retry**—raise a payload conflict. Never let “idempotent skip by ID” hide payload mismatches that may indicate corruption or security incidents.

### 11.8. When a Business Key Changes After Correction

Suppose E07/v3 sends `INV-999`:

```text
old authoritative event: E07/v2 → A/INV-005
new source revision:      E07/v3 → A/INV-999
```

Under an immutable-key contract, Java raises **`IMMUTABLE_BUSINESS_KEY_CHANGED`**, HOLDs processing, and triggers rekey authority review. If the domain authorizes rekeying, maintain an old→new mapping table with effective time, source commit sequence, approvals, and consumer lineage. Never overwrite `raw_order_no` in history and erase the original violation.

### 11.9. When Duplicates Land on Two Different Shards

E02 and E04 can route to two partitions. A local batch scan on shard 1 sees only E02, and shard 2 sees only E04—both look locally “unique”.

- Check whether the partition key uses the canonical business key.
- Enforce global key registry/claim uniqueness.
- Reconcile against snapshot inventory and cross-shard sort/grouping.
- Ensure state restored after rebalances replays idempotently.
- If a source partition is missing, HOLD because subset uniqueness is insufficient.

**A Java Map that is algorithmically sound over the wrong scope still delivers the wrong quality verdict.**

### 11.10. Tracking Business-Key Collisions and Investigation Latency

Operational dashboards should track:

```text
current_duplicate_key_groups
current_affected_event_count
extra_occurrence_count
invalid_key_count
identity_payload_conflict_count
immutable_key_change_count
pending_review_cases
case_age_p50_p95,oldest_open_case_age
recovered/reconciled_case_rate
source_manifest_coverage
current_evaluation_coverage
redelivery_rate,revision_out_of_order_rate
incident_owner,consumer_impact,rule_version
```

Distinguish **current snapshot metrics** from **historical cases ever opened**. One duplicate group persisting across 30 evaluator runs should not be counted as 30 current duplicate groups; track historical incident counts via a separate metric.

### 11.11. Protecting Evidence and Sensitive Data

Collision keys may contain invoice numbers, customer references, or merchant identifiers. Never broadcast raw keys or amounts into chat channels, pagers, or public dashboards without authorization:

- Expose case IDs, aggregate metrics, and restricted evidence refs.
- Enforce row-level security / tenant isolation across both the current key registry and history.
- Mask/parameterize logs; avoid logging raw payloads or customer PII unnecessarily.
- Audit who has authority to approve merges/deletes, enforcing dual control for high-risk actions.
- Expose actual records only to authorized incident-resolution groups.

**Data security does not conflict with auditability:** retain full evidence in secured storage and surface opaque IDs/digests retrievable by authorized reviewers.

## 12. Anti-Patterns to Eliminate Before Deployment

### 12.1. `Map.put(key,row)` Drops Records

If you write:

```java
Map<String,Event> lastWins=new HashMap<>();
for (Event e : currentEvents) {
    lastWins.put(e.rawOrderNo(),e);
}
```

Java silently **overwrites** an event on key collision, potentially dropping `duplicate_groups_n` to 0. That is **data loss inside a quality pipeline**. For detection, use `Map<BusinessKey,List<Event>>` or a count/claim ledger—never select a survivor before capturing evidence.

### 12.2. `Set<Event>` Does Not Enforce Business-Key Uniqueness

Java `record.equals` compares every component. E02 and E04 have distinct event IDs so they are **not equal**, despite sharing a `BusinessKey`. `HashSet<Event>` deduplicates only full-value identical records, failing to measure business uniqueness.

### 12.3. Deduplicating by Raw Payload Hash Without Source Identity

Two separate orders can share amount, customer, and timestamp. Matching payload hashes do not prove the same source event. Conversely, revisions of the same order have differing payloads. Preserve distinct roles for **source event identity, revision, and business key**. Raw digests verify exact retries, never replace business uniqueness.

### 12.4. Choosing `MAX(ingested_at)` as the Authoritative Revision

E07/v1 can arrive after v2 due to queue replay. Selecting the latest arrival reverts current amount from 550 back to 500 erroneously. Always use source-authoritative revision/LSN.

### 12.5. Treating All NULL Keys as Duplicates of Each Other

Lacking an identifier never proves two business entities are the same entity. Missing-key rows must emit `INVALID_MISSING_BUSINESS_KEY` rather than forming a “duplicate NULL group”.

### 12.6. Normalizing with Unapproved Locales or Regexes

`toUpperCase()` depends on the default locale; `replaceAll("[^A-Z0-9]","")` can strip meaningful delimiters; `strip()` and `BTRIM()` can differ on Unicode whitespace. Test SQL–Java parity and pin normalization versions instead of relying on environment defaults.

### 12.7. Treating an Observed Current Snapshot as Source-Complete

`Map.size()` on received rows tells you nothing about unreceived partitions or missing producer events. If the source manifest is unfinalized or a shard dropped, zero duplicates can be a false green. Require independent source completeness.

### 12.8. Running Local Maps on Parallel Workers and Summing Counts

Two colliding keys on two separate workers each have local size 1; summing local duplicate groups yields 0 while the global count is 1. Partition by business key or use global keyed state.

### 12.9. Writing a Duplicate Resolver That “Keeps the Larger Value”

E13 has amount 1200 and E14 has 1250; picking MAX amount has zero basis as proof that 1250 is the real order. Duplicates can stem from fraud, manual entry errors, or legitimate reissues; require source of truth and formal approval.

### 12.10. Flattening Groups with `DISTINCT` Before Computing Metrics

`SELECT DISTINCT business_key` always yields one row per key. Subsequent `HAVING COUNT(*)>1` then finds zero duplicates—a bug easily hidden if pipelines output key lists rather than member events. Measure uniqueness **across canonical source events** prior to resolution.

### 12.11. Equating Duplicate Group Count with Faulty Record Count

When one key has 100 events, `duplicate_groups=1`, yet `affected_events=100` and `extra=99`. Metrics must surface both group counts and member counts/denominators. Never track an ill-defined single count against SLAs.

### 12.12. ACKing the Broker Before Transaction Commit

If an ACK happens and the worker crashes before persisting the event or collision case, data is permanently lost and uniqueness falsely PASSES. Commit durably before ACK with idempotent replay and outbox patterns; never promise absolute exactly-once when external side effects are uncovered.

### 12.13. Discarding Historical Revisions as Soon as v2 Arrives

Deleting v1 from the source ledger makes it impossible to audit why E07 currently holds 550, when it changed, or whether its business key stayed immutable across all revisions. Keep history under retention/permission controls separately from current state.

### 12.14. Evicting Business-Key Claims Early Using Broker TTLs

Business identities may remain unique for years; broker retries span days. An overly short TTL causes false negatives during backfills or migrations. Size uniqueness TTLs to the **business reuse horizon**, not queue defaults.

### 12.15. Wrong Scopes for Uniqueness and Validity

Dropping tenant creates false positives on A/INV-001 and B/INV-001; dropping invalid E12 from `current_n` inflates `eligible coverage`. Always report **scope and numerator/denominator** for every metric.

### 12.16. Testing Totals Only Instead of Exact Group Membership

Broken logic can still output **5 duplicate groups** while misgrouping E01/E08 and missing E05/E06. Golden tests must assert exact `(BusinessKey, event members, reason codes)`, not just aggregate counts.

## 13. Exercises

Exercises 1–9 use the **golden fixture from section 4**, unless explicitly stated as an **isolated variant**. Mutations do not accumulate across exercises. Exercise 10 is an integrated production design task. When answering, distinguish **event/receipt/business grain**, snapshot, and authority, and compute exact **denominators** rather than a single Boolean `duplicate`.

### Exercise 1 — Identity and Immutable Business Keys

1. Explain the differences among `receipt_id`, `event_id`, `event_revision`, and `BusinessKey`.
2. When a broker redelivers E16/v1, how do counts change across the four layers?
3. Are E07/v1 and E07/v2 two business orders? Why or why not?
4. Why should `amount` be excluded from an order-header business key?
5. Do A/INV-001 and B/INV-001 collide under the fixture contract?
6. If invoice numbers are unique only within `(legal_entity,fiscal_year)`, what must the composite key contain?
7. If a table has a unique auto-increment surrogate `id`, does that prove `order_number` is duplicate-free?
8. If a source permits editing order numbers across revisions, how should you handle the “immutable key” assumption?
9. Distinguish a business-key collision from a confirmed duplicate real-world entity requiring source-of-truth review.

### Exercise 2 — Golden Fixture: Counts and Groups

1. How many physical receipts, verified retries, and distinct source event/version tuples exist?
2. How many superseded revisions and authoritative current events exist?
3. List the current event with an invalid key and its reason code.
4. Calculate current eligible events and distinct scoped business keys.
5. List the exact five colliding `BusinessKey` instances along with their member event IDs.
6. Which group exhibits an amount disagreement? What are the two amounts?
7. Does E07 appear inside any duplicate group?
8. Why do E01 and E08 not belong to the same duplicate group despite identical raw order numbers?
9. Compute `extra_occurrences_n, affected_events_n, unique_only_events_n`.
10. Verify conservation equations `20=18+2`, `18=17+1`, `17=16+1`, `16=11+5`, and `16=10+6`.

### Exercise 3 — Quality Rates and Denominators

1. Calculate `ExtraOccurrenceRate` with the eligible denominator.
2. Calculate `AffectedRecordRate`.
3. Calculate `DuplicateGroupShare`.
4. Calculate `InvalidBusinessKeyRate` with the current denominator.
5. Calculate `EligibleCoverage` and explain why it is not `UniquenessRate`.
6. Why is `20−11` not a valid count of business duplicates?
7. Compute raw, current, and eligible amount totals.
8. If `eligible_n=0` while the manifest is unavailable, should uniqueness report PASS=100%?
9. If one group holds 100 current events, what are the group, extra, and affected counts?
10. Can we say “5 duplicate groups ⇒ 5 faulty records”? Explain.

### Exercise 4 — Java Model and Canonicalization

1. Why is Java `BusinessKey` a `record(source,tenant,normalizedOrderNo)`?
2. How do `EventVersionKey` and `EventIdentity` differ?
3. What are the roles of `dedupeVersions` and `latestCurrentEvents`?
4. Why does `dedupeVersions` verify payload equality before accepting a retry?
5. If E07/v1 arrives after v2, which version should be current?
6. When E07/v3 changes `INV-005→INV-999`, what error is expected?
7. Why is `Map<BusinessKey,List<Event>>` safer than `Map<BusinessKey,Event>` in a detector?
8. If `Event.equals` compares both amount and ID, are E13 and E14 considered equal? How does that relate to uniqueness?
9. Why does the code sort `DuplicateGroup` and member refs before printing output?
10. If normalization version changes between two runs, should raw counts be compared as if the rule remained identical?

### Exercise 5 — Key Normalization and False Results

1. Write the normalized order numbers for `" inv-004 "` and `"inv-003 "` under ORDER_KEY_V1.
2. Why does omitting normalization reduce detected duplicate groups?
3. Why can stripping all hyphens cause false positives?
4. What risks arise from calling `toUpperCase()` with the default locale, and how do you mitigate them?
5. Why do SQL `BTRIM/UPPER` and Java `strip/toUpperCase(ROOT)` require parity tests?
6. An order has three order lines. What could the right key for line-level uniqueness be?
7. When a key is null, should all null rows be grouped into one duplicate group?
8. If a natural business key can be reused after order closure, what additional elements must be defined?
9. Why can storing a 32-bit hash as the final key introduce false collisions?
10. If a source assigns the same order code to two real entities, what does detection know and what does it not yet know?

### Exercise 6 — SQL and Database Constraints

1. Why can `SELECT DISTINCT ON (tenant,order_no)` prior to metric calculation hide duplicates?
2. Why must `version_profiles` group by source/tenant/event/revision?
3. What does `COUNT(DISTINCT ROW(order_no,amount))` detect, and what does it fail to prove?
4. What is the purpose of `ROW_NUMBER() PARTITION BY source,tenant,event ORDER BY revision DESC`?
5. In SQL, what does `UPPER(BTRIM(raw_order_no))` return for E06, E17, and E12?
6. Why must `GROUP BY(source,tenant,canonical_order_no) HAVING COUNT(*)>1` run only after canonicalization?
7. If SQL finds `payload_conflicts=1` while summary shows 4 duplicate groups, can this count as PASS?
8. What does a `UNIQUE` constraint on `(source,tenant,order_no_norm)` protect, and what does it fail to protect?
9. Is `ON CONFLICT DO NOTHING` alone enough to create audit collision cases?
10. Why must `NOT NULL` / invalid-key controls accompany `UNIQUE`?

### Exercise 7 — Concurrency, Idempotency, and Distributed State

1. W1 handles E02 and W2 handles E04 across two JVMs. Will local Maps catch the global collision?
2. When two workers race to claim A/INV-002, how does a DB unique constraint help resolve the race?
3. Distinguish receipt idempotency keys, source event-version keys, and business uniqueness keys.
4. Why can ACKing the broker before durable commit lose collision evidence?
5. When a broker retries after commit, which counts must stay unchanged?
6. If a stateful stream partitions by `event_id`, why do E02 and E04 land on separate shards?
7. Can you sum local `COUNT(DISTINCT business_key)` across two shards to get global distinct count?
8. Why doesn’t `ConcurrentHashMap` solve concurrency across multiple service instances?
9. State two risks of setting state TTL shorter than the business-key reuse horizon.
10. When an outbox job fails after DB commit, how should it replay without creating duplicate incidents?

### Exercise 8 — CDC Revisions, Deletes, and Business Rekeying

1. E07/v1 has amount 500, v2 has amount 550: what are the current amount and historical evidence?
2. If v1 is redelivered after v2, does current change?
3. If E07/v3 has amount 600 with key remaining INV-005, does it create a new duplicate group?
4. If v3 changes the key to INV-999, what should the system do?
5. When an event is DELETED, when may the business-key claim be released?
6. If a correction moves `business_day` from the 8th to the 9th, which partitions must be updated?
7. If a source lacks event revision numbers and only provides arrival timestamps, should you automatically treat latest ingestion as authoritative?
8. If the same `event_id/version` carries different payloads, can you call one a retry and delete the other?
9. Why preserve historical as-of metrics after a duplicate is remediated?
10. When the final source partition has not arrived yet, what status must current observed uniqueness report?

### Exercise 9 — Incident Response and Quality Gates

1. Which rule failures does the golden fixture trigger?
2. E13 and E14 have differing amounts; may `MAX(amount)` be selected as the winner?
3. If duplicate groups drop from 5 to 0 after a deployment, list four potentially buggy technical causes.
4. When the source manifest is absent, is `duplicate_groups=0` enough to declare PASS?
5. If a collision key is flagged every minute for 30 minutes, should 30 incidents be opened?
6. May `FAIL_UNIQUENESS` flip automatically to PASS once an on-call engineer ACKs the alert?
7. What fields must collision evidence retain for RCA?
8. What security considerations apply when exposing multi-tenant dashboards?
9. If Java code reports 5 duplicate groups while member IDs differ from the oracle, is the result trustworthy?
10. Distinguish `REVIEW_PENDING` from `RESOLVED` and `SOURCE_INCOMPLETE`.

### Exercise 10 — Multi-Source System Design

A system ingests orders from APIs, ERP CDC, and message queues across multiple tenants, featuring line items, corrections, soft deletes, and bulk backfills. Design the following:

1. Select the source event ID and business key at **order-header grain**, including valid scope.
2. Design a separate key for **order-line uniqueness**.
3. Specify canonicalization/normalization rules and version metadata.
4. Outline the Java pipeline from raw receipts to duplicate collision cases.
5. Design database constraints/claims to protect concurrent writes.
6. Specify handling for same event/version differing payloads, source revisions updating amount, and revisions altering business keys.
7. Design CDC tombstone/rekey behavior and state TTL aligned to the business horizon.
8. Define release gates and `NOT_EVALUATED` states when sources/references/manifests are missing.
9. List at least 20 audit fields for evaluation and collision evidence.
10. Design benchmark/shadow canary criteria, stop/rollback triggers, and post-rollout operations runbook.

## 14. Solutions and Explanations

### 14.1. Exercise 1 — Identity Layers

1. `receipt_id` identifies a **single delivery attempt**; `event_id` identifies an event within source/tenant scope; `revision` tracks versions of that source event; `BusinessKey` identifies the **business order header** by source/tenant/canonical order number. Their grains differ.
2. Redelivering E16/v1 increments **physical receipts +1** and **verified redelivery surplus +1** when payloads match, leaving **event-version count**, **current logical event count**, and **business-key counts/duplicates** unchanged.
3. E07/v1→v2 represents a single logical event `E07` receiving a newer source revision. Only v2 is active in the current snapshot; v1 is history, not a business duplicate.
4. Amount can legitimately change while order identity stays fixed; including amount in the key would miss E13/E14 sharing an order number with amounts 1200/1250 and spawn spurious identities during corrections.
5. **No.** Tenant A and Tenant B are separate namespaces per contract. `BusinessKey(A,INV-001) != BusinessKey(B,INV-001)`.
6. If `invoice_no` resets by fiscal year and legal entity, the business key may be `(legal_entity,fiscal_year,invoice_no)` enforced under appropriate effective times, never invoice number alone.
7. Surrogate `id` guarantees only unique database row IDs. Two rows with `id=101` and `102` can still share `order_no=INV-002`; business uniqueness checks/constraints are still required.
8. If business keys are mutable, switch to a stable source UUID/entity ID or govern an **authorized rekey/alias history**, rather than using an immutable Java `record` to pretend the key never changes.
9. A collision means **two current logical events share the same key under the rule**; it does not guarantee two real-world entities are one. Resolution demands source-of-truth proof, authority, and typically human review.

### 14.2. Exercise 2 — Counts and Exact Member Groups

```text
physical receipts=20
source event versions=18
verified retries=2 (r19/r17 and r20/r12)
superseded revisions=1 (E07/v1)
authoritative current logical events=17
invalid current key=1 (B/E12/v1, NULL order number)
eligible current events=16
distinct scoped business keys=11
duplicate groups=5
extra occurrences=5
affected events=10
unique-only events=6
```

The five groups:

| BusinessKey | Members | Count |
|---|---|---:|
| `(SYN_ORDERS,A,INV-002)` | E02/v1,E04/v1 | 2 |
| `(SYN_ORDERS,A,INV-004)` | E05/v1,E06/v1 | 2 |
| `(SYN_ORDERS,A,INV-006)` | E13/v1,E14/v1 | 2 |
| `(SYN_ORDERS,B,INV-002)` | E09/v1,E10/v1 | 2 |
| `(SYN_ORDERS,B,INV-003)` | E11/v1,E17/v1 | 2 |

Only **A/INV-006** exhibits amount disagreement **1200 vs 1250**. Current E07/v2 sits in **A/INV-005 (group size 1)** and is not a duplicate. E01 and E08 share raw `INV-001` across **different tenants**, making them two separate keys.

Conservation equations:

\[
20=18+2,\quad
18=17+1,\quad
17=16+1,\quad
16=11+5,\quad
16=10+6.
\]

Each equation accounts for a distinct filtering/canonicalization step. Matching aggregate totals alone **is insufficient**; you must verify exact member IDs and reason codes.

### 14.3. Exercise 3 — Denominators and Amounts

\[
\begin{aligned}
\mathrm{ExtraOccurrenceRate}
&=5/16=31{.}25\%,\\
\mathrm{AffectedRecordRate}
&=10/16=62{.}5\%,\\
\mathrm{DuplicateGroupShare}
&=5/11\approx45{.}45\%,\\
\mathrm{InvalidKeyRate}
&=1/17\approx5{.}88\%,\\
\mathrm{EligibleCoverage}
&=16/17\approx94{.}12\%.
\end{aligned}
\]

Eligible coverage measures **how many current events have valid keys eligible for uniqueness checks**, not whether keys are unique. `DuplicateGroupShare` uses denominator **11 key groups**, not **16 records**, so never call it “45.45% faulty records”.

`20−11=9` is wrong because the 20 receipts contain two exact transport retries, one superseded revision, and one event lacking a business key. The true extra count across **16 eligible current events** is `16−11=5`.

Amount totals:

```text
raw physical receipts sum=15900
current logical events sum=13000
eligible-key current events sum=11900
invalid E12 amount=1100
raw extra over current=2900
  E07/v1 500 + E16 retry 1400 + E11 retry 1000
```

If `eligible_n=0` and the manifest is missing, **never** report 100% uniqueness or 0% duplicates; report `NOT_EVALUATED_SOURCE_INCOMPLETE`. If one key group holds 100 current events, it produces **1 duplicate group, 99 extra occurrences, and 100 affected events**.

“5 duplicate groups ⇒ 5 faulty records” is inaccurate: the fixture has **10 records inside collision groups**, whereas **5 extra** is only the minimum surplus needing resolution to reach one record per key; choosing which records stay requires a resolution policy.

### 14.4. Exercise 4 — Java Identity and Revision Pipeline

1. `BusinessKey` is a `record` over `(source, tenant, normalizedOrderNo)`, binding `equals`/`hashCode` strictly to business-key semantics inside an immutable value object.
2. `EventVersionKey` pairs `EventIdentity` with `revision`; `EventIdentity` omits revision so versions of the **same** source event are grouped together.
3. `dedupeVersions` collapses verified identical-version retries; `latestCurrentEvents` selects the authoritative revision per source event and verifies key immutability across revisions.
4. Differing payloads under the same event/version may signal corruption, buggy revision numbering, or tampering; skipping by ID without comparing payloads conceals **`EVENT_VERSION_PAYLOAD_CONFLICT`**.
5. E07/v2 stays current even if v1 arrives later; authoritative source revision beats ingestion arrival order.
6. E07/v3 changing `INV-005→INV-999` triggers **`IMMUTABLE_BUSINESS_KEY_CHANGED`** and requires rekey authority review.
7. `Map<BusinessKey,List<Event>>` preserves **every independent current event** and collision evidence. `Map<BusinessKey,Event>` would overwrite entries and erase the very records under inspection.
8. `Event.equals` compares `eventId` and all fields, so E13 and E14 are unequal despite sharing `A/INV-006`. Uniqueness detection must group by `BusinessKey`, not full event equality.
9. Sorting by tenant, business key, and member refs guarantees deterministic outputs and tests regardless of `HashMap` iteration order.
10. Changing normalization versions or source scope changes **rule semantics**. Run cross-version parity, record version metadata, and do not compare metrics directly as if measured identically.

### 14.5. Exercise 5 — Normalization and False Results

1. `" inv-004 "→"INV-004"` and `"inv-003 "→"INV-003"` after `strip()` and `toUpperCase(Locale.ROOT)`.
2. Omitting normalization splits E05/E06 and E11/E17 into separate keys and **misses two duplicate groups** in the fixture.
3. A domain may distinguish `INV-A-01` from `INVA-01`; stripping hyphens arbitrarily merges distinct keys into a false positive.
4. `String.toUpperCase()` without a locale can behave differently depending on OS/JVM default locale. If the domain expects locale-independent case folding, pass `Locale.ROOT` under an approved policy and test Unicode inputs.
5. Java `strip` and SQL `BTRIM` handle whitespace differently, and case mapping/collations can diverge; verify with golden Unicode/locale tests under one agreed normalization contract/version.
6. For order lines, the key might be `(source,tenant,order_number,line_number)` rather than folding all lines into one order-header collision.
7. **No.** NULL keys emit `INVALID_MISSING_BUSINESS_KEY` and remain uniqueness not-assessed; they never prove shared entity identity.
8. For time-reused keys, specify an **effective-time/lifecycle contract or widened scope** (fiscal year, entity/period) with temporal uniqueness policies.
9. 32-bit hashes can collide across distinct keys; storing **hash alone** as authoritative ID can merge unrelated records. While Java `HashMap` falls back to `equals`, DB unique constraints on hashes alone carry collision risk.
10. Detection proves **a rule collision occurred**, not authoritative business entity truth or which record to merge/delete. That requires source/master truth and review.

### 14.6. Exercise 6 — SQL Reconciliation and UNIQUE Constraints

1. `DISTINCT ON (tenant,order_no)` keeps only one row per business key, **discarding source event members** prior to measurement so downstream queries cannot reconstruct exact collision counts or evidence.
2. `version_profiles` groups by `(source,tenant,event_id,revision)` to separate same-version retries from newer revisions. Omitting revision would falsely flag E07/v1 and E07/v2 as a conflict.
3. `COUNT(DISTINCT ROW(raw_order_no,amount))` detects **typed payload variants** in the fixture; it does not prove equivalence of raw JSON/bytes/unknown fields/digests or source authority.
4. `ROW_NUMBER()...ORDER BY revision DESC` picks the highest revision of **each logical event**, not one event per business key.
5. `UPPER(BTRIM())` returns `INV-004` for E06, `INV-003` for E17, and `NULL` for E12. E12 must be tagged `INVALID_MISSING_BUSINESS_KEY` rather than forming a key group.
6. Running `GROUP BY(source,tenant,canonical_order_no)` after canonicalization operates purely on **independent current source events**, preventing physical retries and superseded revisions from inflating counts.
7. **No.** `payload_conflicts=1` shows an event version is untrusted; dropping conflicted records before summary hides potential duplicates. The gate must HOLD and preserve evidence rather than declaring uniqueness across the remaining subset.
8. `UNIQUE(source,tenant,order_no_norm)` stops two current DB rows from sharing a key within **one database transaction boundary**, yet proves nothing about source completeness, retry/version semantics, or normalization correctness, nor does it automatically classify/quarantine rejected writes.
9. `ON CONFLICT DO NOTHING` merely suppresses insertion without writing collision evidence. You must inspect `RETURNING`, read existing owner/ID, and persist transactional claims/review cases/outbox events.
10. When keys are NULL, databases often exempt NULLs from unique checks; here business keys are mandatory and meaningful. Combine `NOT NULL` with separate validity checks so missing identities never pass silently.

### 14.7. Exercise 7 — Concurrency and Idempotent Processing

1. No. Each JVM maintains isolated state, so E02 on W1 and E04 on W2 both see local group size 1; **global collision A/INV-002 goes undetected**.
2. Use a durable transactional business-key claim with uniqueness enforcement: only one claimant wins initial ownership; the second claimant reads the existing owner and writes a collision/review case (or authorized revision update), never silently discarding the row.
3. Receipt idempotency is `(source,receipt_id)`; event-version idempotency is `(source,tenant,event_id,revision)`; business uniqueness is `(source,tenant,normalized_order_no)`. These protect **delivery**, **source event state**, and **business identity** respectively.
4. ACKing before commit lets the broker consider delivery complete before the DB persists the receipt/collision; a crash drops the event and yields false PASS. Commit durably before ACK with idempotent retries.
5. After commit, retries may increment physical delivery / duplicate receipt counters if logged, yet **authoritative current event count, business-key groups, collision cases, and current DQ metrics** must stay invariant.
6. Hash-partitioning by `event_id` sends E02 and E04 (different IDs) to different shards despite sharing a `BusinessKey`, hiding the collision from shard-local state.
7. No. Distinct counts add only when partitions are disjoint by business key. When a key spans shards, summing local distincts overstates global distincts; you need globally keyed merges or exact state.
8. `ConcurrentHashMap` synchronizes threads within **a single JVM process**, not across separate service instances or database transactions.
9. An overly short TTL risks **(a)** treating an old event retry/backfill as a new event, and **(b)** allowing premature reuse of an evicted business key contrary to contract. Size retention to the business validity/reuse horizon.
10. Persist the collision case and an **outbox event** atomically in one transaction with a stable case key; the outbox dispatcher retries with an idempotency key while downstream dedupes. Never spawn a new incident per delivery retry.

### 14.8. Exercise 8 — CDC and Immutable-Key Enforcement

1. Current E07/v2 holds amount **550**, while historical v1 amount **500** remains in the version ledger. Business key `A/INV-005` stays unchanged.
2. No. A delayed v1 arrival must never overwrite active v2; authoritative source revision order determines current state, not ingestion time.
3. E07/v3 with amount 600 and key INV-005 simply **updates current**; it creates neither a new logical event nor a business duplicate.
4. If `INV-005→INV-999` violates the immutable-key contract, flag **`IMMUTABLE_BUSINESS_KEY_CHANGED`**, HOLD/quarantine, and require an approved rekey workflow if permitted by the domain.
5. Claim release/retention/aliasing follows **source/business reuse policy**, tombstone authority, and retention rules—never automatically on seeing a DELETE or TTL expiry alone.
6. Reconcile **both old day 08 and new day 09** along with expected manifests and current aggregates, honoring domain event-identity and business-key contracts.
7. No. Arrival order can be scrambled by retries, late arrivals, and backfills. Without authoritative source commit order, HOLD or reconcile via explicit authority.
8. No. Differing payloads on the same event/version raise **`EVENT_VERSION_PAYLOAD_CONFLICT`**, not a verified retry; preserve evidence and prevent silent data loss.
9. Historical as-of results show when uniqueness failed, who consumed the data, what correction was approved, and whether downstream outputs were published prior to remediation.
10. When a source partition is missing, mark full-population evaluation as **`PARTIAL/NOT_EVALUATED_SOURCE_INCOMPLETE`**, regardless of whether observed rows show collisions (though an observed collision can already prove FAIL).

### 14.9. Exercise 9 — Incidents, Decisions, and Security

1. The golden fixture FAILS **business-key uniqueness** (5 duplicate groups) and **required business-key validity/completeness** (E12 NULL). Event/version payload and immutable-key revision checks PASS.
2. No. Amounts 1200 and 1250 serve as **disagreement evidence**, not winner-selection authority. Inspect master/source transactions, commit/revision lineage, and reviewer approvals before merging.
3. Four false-drop causes: **(a)** `Map.put` overwriting duplicate events; **(b)** adding amount to the business key; **(c)** dropping normalization, splitting E05/E06 and E11/E17; **(d)** dropping a source shard/tenant partition, or using `DISTINCT` before counting.
4. No. With an unavailable source manifest, zero observed collisions do not prove whole-source uniqueness; emit `NOT_EVALUATED_SOURCE_INCOMPLETE` and HOLD if critical.
5. No. Incident keys should remain stable across `(source,tenant,business_key,rule,scope)`; repeated checks update the existing case’s timestamps/history rather than creating 30 duplicate current incidents.
6. An ACK only confirms an engineer saw the alert, **not** that the collision is resolved. Preserve historical FAILs; mark resolved only after authorized remediation and re-evaluation.
7. Retain source/tenant/business key, key schema/version, member event IDs/revisions, receipt IDs, payload digests, source commit offsets, snapshots/cutoffs, amount discrepancies, impacted consumers, owner, and approval/replay history.
8. Enforce tenant isolation, ACLs, masking, scoped aggregate views, and restricted evidence refs; never leak unauthorized raw order/customer identifiers or transaction amounts.
9. No. Broken logic can still report 5 groups while wrongly pairing E01/E08 and omitting E05/E06. Exact group membership is part of the correctness oracle.
10. `REVIEW_PENDING`: collision confirmed with evidence, awaiting authoritative decision. `RESOLVED`: approved correction/merge applied and re-evaluated. `SOURCE_INCOMPLETE`: missing expected source evidence across the full population; never treat as resolved.

### 14.10. Exercise 10 — Reference Production Design

**(1) Identity/grain:** for source events, key `(source_system,tenant_id,event_id,source_revision)` for versioned source events and `(source_system,tenant_id,event_id)` for current logical events. Order-header business key can be `(legal_entity,tenant_id,authoritative_order_uuid)` if a global UUID exists, or `(source_scope,tenant_id,canonical_order_no)` per source contract; never use surrogate row IDs for business uniqueness.

**(2) Order-line key:** when orders contain multiple lines, use `(header_business_key,line_number_or_line_uuid)` per business contract so three lines never masquerade as three duplicate headers.

**(3) Canonicalization:** trim/Unicode/casefold/aliases/collation agreed with the domain owner, pinned by `normalization_rule_version,source_schema_version,code_build_digest`, cross-tested across SQL and Java on Unicode, NULLs, separators, and source migrations.

**(4) Java pipeline:** raw receipt ledger → envelope/source-version/payload-digest checks → collapse verified retries → resolve current revision/tombstone → enforce immutable business key → validate/normalize scoped key → global grouping/claim → collision/invalid reason codes + evidence → release gate/outbox/replay.

**(5) Concurrency:** durable unique key claim/constraint in the authoritative current DB, transactional updates fenced by source revision, idempotent receipt/event keys, and outbox pattern. Key-claim conflicts must record collision cases rather than silently dropping via `DO NOTHING`.

**(6) Error handling:** same event/version differing payload ⇒ HOLD conflict; newer authoritative revision changing amount/keeping key ⇒ update current and retain history; revision mutating immutable key ⇒ reject pending approved rekey/alias workflow.

**(7) CDC/tombstones:** track source commit LSN, old/new revisions, valid time, tombstones, and retractions; set uniqueness TTL to the business horizon rather than queue retry retention. Reconcile historical and consumer references after rekeys.

**(8) Release gates:** verify source manifest completeness, identity/version integrity, key validity, exact full-scope uniqueness, evaluation coverage, and evidence retention. Missing source/reference data ⇒ `NOT_EVALUATED`/HOLD, never fake PASS.

**(9) Audit fields (20+):**

```text
evaluation_run_id,environment,source_system,tenant_id
dataset_id,entity_grain,rule_id,rule_version
business_key_schema,normalization_version
raw_order_no_ref,canonical_business_key_ref
receipt_id,source_event_id,event_revision
source_commit_LSN,source_snapshot_id,manifest_ref
raw_payload_digest,canonical_payload_digest
source_event_time,received_at,ingested_at,evaluated_at
physical_receipts_n,versioned_events_n
current_logical_events_n,invalid_key_n,eligible_n
distinct_business_keys_n,duplicate_groups_n
extra_occurrences_n,affected_events_n
duplicate_member_event_refs,amount_disagreement
payload_conflict_n,immutable_key_change_n
source_presence_state,evaluation_coverage
quality_decision,case_id,case_state,owner
resolution_action,approval_id,replay_run_id
evidence_ref,retention_policy,policy_version
```

Never expose raw sensitive values on dashboards; use restricted refs and audit access rights. Record `UNKNOWN/NOT_AVAILABLE` when fields are missing rather than coercing to 0.

**(10) Benchmark/canary and rollback:** run exact Java↔SQL parity over identical source snapshots verifying every key/member ID, invalid/unknown count, extra/affected count, revision behavior, and negative tests. Measure CPU, memory, I/O, p95 latency, cross-shard grouping, late replay, and collision-resolution backlog. **STOP/rollback** on any: key scope mismatch, dropped/duplicated source events, decreased source completeness, hidden same-version conflict, unapproved key mutation accepted, group member parity mismatch, privacy leak, or critical gate false PASS. Maintain versioned old/new metrics during shadow rollout. Execute section 11’s runbook with clear ownership, recovery proof, and consumer reconciliation.

## 15. Java Duplicate Detection Implementation Checklist

### 15.1. Before Defining BusinessKey

1. **Signed-off business grain:** order header differs from order line, invoice differs from payment event.
2. **Clear source authority:** identified system of record and canonical mapping if entities span sources.
3. **Proper tenant/scope:** keys never drop tenant or legal entity across independent namespaces.
4. **Clear validity horizon:** lifetime uniqueness vs fiscal-year / valid-time scoping.
5. **Truly immutable fields:** mutable attributes (amount/status/address) excluded from identity.
6. **Explicit rekey model:** alias/history/approvals for identifiers permitted to change.
7. **Versioned normalization:** locale, whitespace, Unicode, case, and separators approved by domain owner.
8. **Clear key validity:** NULL, blank, malformed, and mixed-case handled with explicit reason codes.
9. **Hashes as accelerators only:** never replace exact structured equality proof on business-critical checks.
10. **Scoped business exceptions:** planned reuse/reissued invoices modeled as approved rules, never arbitrary key edits.

### 15.2. During Receipt and Revision Ingestion

11. **Verified receipt IDs:** duplicate receipt IDs cannot silently overwrite payloads.
12. **Clear event ID/version scope:** source/tenant/event/revision kept distinct from `BusinessKey`.
13. **Payload-verified retries:** identical event/version/digest, not merely identical event ID.
14. **HOLD on payload conflicts:** never pick latest raw receipt.
15. **Authority-based revisions:** select by source commit/CDC version, never `ingested_at`.
16. **Cross-revision immutability:** E07/v1/v2 preserve identical canonical `BusinessKey`.
17. **Separate current vs history:** never count both v1 and v2 in current uniqueness metrics.
18. **Governed deletes/tombstones:** current view and claim retention/reuse policies enforced.
19. **Replayed late updates:** old/new windows and partitions reconciled per snapshot.
20. **Independent source manifest:** never infer completeness from `Map.size()` of observed rows.

### 15.3. During DATA_QUALITY Detection and Reporting

21. **Group only current eligible events:** exclude physical retries and invalid NULL keys from uniqueness groups.
22. **Retain all member event IDs:** never drop evidence with `Map.put` or `DISTINCT`.
23. **Test cross-tenant false positives:** A/INV-001 differs from B/INV-001.
24. **Test mutable-field false negatives:** differing amounts on E13/E14 still collide under INV-006.
25. **Test normalization collisions:** E05/E06 and E11/E17 share keys cleanly.
26. **Test revision false positives:** E07/v1/v2 do not report a business duplicate.
27. **Enumerate true duplicate groups:** all five golden groups with exact event members.
28. **Accurate denominators:** 16 eligible differs from 17 current and 20 receipts.
29. **Full metric breakdown:** 5 groups, 5 extra, 10 affected, 11 distinct keys, 6 unique-only.
30. **Separate validity from uniqueness:** E12 invalid key reported independently.

### 15.4. In Multi-Worker Deployment and Operations

31. **Shared/global authority:** local `HashMap` cannot catch cross-JVM collisions.
32. **Durable unique claim/constraint:** transactional upsert/rollback with audit cases.
33. **No silent `DO NOTHING`:** every conflict inspected and classified.
34. **Commit before ACK:** at-least-once replay backed by idempotency keys and outbox.
35. **Business-horizon state TTL:** never sized solely to broker retry windows.
36. **Per-group correctness oracle:** assert members, reasons, revisions, and amounts, not merely count 5.
37. **Shadow benchmark/parity:** Java↔SQL over identical snapshots/config; measure memory, CPU, I/O, p95.
38. **Release HOLD on untrusted states:** missing source, payload conflict, illegal key mutation, incomplete evaluation.
39. **Privacy/authorization:** business identifiers and claims/evidence access-controlled per tenant.
40. **RCA and post-fix replay:** owner, approvals, case history, consumer reconciliation, and regression tests.

## 16. Summary and Quick-Reference Tables

### 16.1. Memorable Flow Diagram

```text
20 physical receipts
    |
    | Verify 2 exact same-version redeliveries:
    v
18 distinct source event/revision states
    |
    | Supersede E07/v1 with E07/v2:
    v
17 authoritative current logical events
    |
    | Flag E12 missing business key:
    v
16 current events with valid immutable business keys
    |
    | Group by (source,tenant,canonical order number):
    v
11 distinct business keys
    |
    +--  5 duplicate key groups
    |     (10 affected events, 5 extra occurrences)
    |
    +--  6 unique-only business keys/events
```

Throughout this pipeline, **no suspected business-duplicate source event is deleted**; only exact transport retries are collapsed and authoritative revisions selected so the evaluation population is clean prior to scoring.

### 16.2. Comparing Three Things Commonly Lumped Together as “Duplicate”

| Scenario | Example | Handling |
|---|---|---|
| Transport redelivery | r17/r19 share E16/v1; r12/r20 share E11/v1 | Verify same event/version/payload; handle receipts idempotently. |
| Source revision | E07/v1 amount 500, E07/v2 amount 550 | Select v2 as current; archive v1; verify immutable key. |
| Business-key duplicate | E02 and E04 share A/INV-002 | Keep both independent events; report collision and route to owner review. |
| Invalid key | E12 orderNo=NULL | Emit FAIL required key, uniqueness NOT_ASSESSED for E12. |
| Different tenant, same order no | E01 A/INV-001 and E08 B/INV-001 | Two valid business keys; no collision under contract. |
| Same key, different amount | E13/E14 A/INV-006 amounts 1200/1250 | Duplicate group + amount disagreement; never pick a winner automatically. |

### 16.3. Golden Fixture Summary Numbers

| Question | Answer |
|---|---|
| Physical receipts? | **20**. |
| Verified exact retries? | **2**. |
| Source event/revision tuples? | **18**. |
| Superseded revisions? | **1** — E07/v1. |
| Current logical events? | **17**. |
| Current events missing/invalid key? | **1** — E12/v1. |
| Eligible current events? | **16**. |
| Scoped distinct business keys? | **11**. |
| Duplicate groups? | **5**. |
| Extra occurrences? | **5** = 16−11. |
| Affected events in duplicate groups? | **10**. |
| Unique-only events? | **6**. |
| Duplicate extra occurrence rate? | **5/16 = 31.25%**. |
| Affected record rate? | **10/16 = 62.5%**. |
| Duplicate key group share? | **5/11 ≈ 45.45%**. |
| Key validity coverage? | **16/17 ≈ 94.12%**. |
| Amount SUM raw/current/eligible? | **15900 / 13000 / 11900**. |
| Auto-delete E13 or E14? | **No**, requires source truth and resolution policy. |

### 16.4. Five Closing Review Questions

**Question 1.** Why do E07/v1 and E07/v2 not increase duplicate groups?

**Answer:** Both rows share source/tenant/event ID because they are **two revisions of a single logical event**. Only **v2** enters the current snapshot under business key `A/INV-005`; v1 stays in history.

**Question 2.** Why do A/INV-001 and B/INV-001 not collide?

**Answer:** In the fixture, order-number namespaces are scoped per **tenant**. Since `BusinessKey` includes tenant, the two keys are distinct despite matching raw order numbers.

**Question 3.** If Java groups by `(orderNo,amount)`, what happens to E13/E14?

**Answer:** E13 (1200) and E14 (1250) split into separate groups, letting duplicate **A/INV-006** slip through undetected. Amount must be compared as evidence, **not placed inside immutable identity**.

**Question 4.** Why is `Map.put(businessKey,event)` not a safe detector in Java?

**Answer:** It overwrites prior entries on collision, losing a current event and member evidence so `duplicate_groups` can drop to 0. Use `Map<BusinessKey,List<Event>>` or durable key claims/collision ledgers, preserving full evidence prior to resolution.

**Question 5.** One worker reads shard A and another reads shard B; neither finds collisions. Can we declare the whole system duplicate-free?

**Answer:** **No.** Independent events E02/E04 can sit on different shards while sharing a business key. Global keyed grouping/claim authority and a complete source manifest are required; zero local collisions never prove global uniqueness.

### 16.5. Production Decision Flow

```text
1. Has source manifest/finality and evaluation scope been verified?
   NO → NOT_EVALUATED_SOURCE_INCOMPLETE / HOLD.

2. Have physical receipts been checked against versioned identity?
   CONFLICT → HOLD + identity evidence.
   EXACT REDELIVERY → count physical only; do not multiply events.

3. Is authoritative current revision known?
   NO → HOLD / authority reconciliation.
   KEY MUTATION → IMMUTABLE_BUSINESS_KEY_CHANGED + review.

4. Does every applicable current event have a valid BusinessKey?
   NO → FAIL_REQUIRED_KEY / NOT_ASSESSED uniqueness for those.

5. Do distinct current events share a scoped BusinessKey?
   YES → FAIL_UNIQUENESS + duplicate member evidence.
   NO  → PASS uniqueness if scope complete and policy satisfied.

6. Is there an approved collision resolution?
   YES → versioned correction + replay + re-evaluation.
   NO  → QUARANTINE / REVIEW_PENDING / HOLD.
```

### 16.6. Closing Remarks

**Duplicate detection with immutable business keys** in Java demands getting the **definition of business identity right** before optimizing code. Keys must exclude status or amount, preserve required tenant/grain scoping, and normalize strictly within contract bounds. Java `record` types and `Map<BusinessKey,List<Event>>` express keys cleanly, retain every member, and capture evidence; yet production correctness across distributed pipelines still depends on **source revisions, transactional state, source manifests, CDC replay, and concurrency controls**.

In this fixture, **20 physical receipts** do not mean 20 orders: two are exact retries, one older revision was superseded, and one current event lacked a business key. After canonicalization, **16 eligible current events** collapse into **11 scoped keys**, of which **5 keys collide** across **10 affected events**. That output is a detection and quality assessment verdict, **not a license to auto-delete five records**.

**Takeaway:** **A duplicate delivery is not a duplicate event; a revised version is not a second order; only shared business keys across independent logical events form a collision subject to the business contract.** In **DATA_QUALITY**, preserve full evidence, report exact denominators and unevaluated states, cross-check **Java 17 against SQL**, verify revisions and manifests, and remediate duplicates only under verified authority, impact analysis, and controlled replay.
