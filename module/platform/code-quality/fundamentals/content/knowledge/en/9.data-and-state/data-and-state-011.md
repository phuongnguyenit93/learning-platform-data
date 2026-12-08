# Tracing Data Lineage and Transformations

## Learning Objectives

After this lesson, you can:

1. Explain what roles **data lineage** and **data provenance** play in correctness, reliability, and maintainability of source code.
2. Describe the journey from **input sources**, through **validation, normalization, calculation, and combination**, to **outputs and storage**.
3. Distinguish data sources, transformation rule versions, change history, application logs, and request traces.
4. Design Java code capable of tracing a computed result back to its source data and applied rules.
5. Ask diagnostic questions, write tests, and select appropriate metadata to pinpoint root causes when output values are wrong.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties determining whether source code is **reliable, understandable, and easy to change**. Data traceability relates directly to those properties: when an unexpected outcome appears, maintainers need to know **where the value came from, which steps it passed through, and which rules gave it its current shape**.

A program can return the right number in a few tests and still be hard to trust if it cannot explain that number when real data changes. This lesson aims to build the habit of designing data paths that are **understandable, verifiable, and investigable**.

## 1. Why Is Data Traceability Needed?

Suppose an admin dashboard displays **an order total of 480,000 VND**, while the customer insists they bought two items priced at 250,000 VND each. A simple question—"Why does the total differ from 500,000 VND?"—may require checking many possibilities:

- Was the price on the order screen already discounted or the base price?
- Was the quantity from the client read and validated properly?
- By what convention was the unit price parsed from text to a number?
- Did the system apply a promotion, tax, or shipping fee?
- Was data fetched from the current price list or the price list at order time?
- Did any background job modify the order after creation?
- Did the API pull the result from the primary record, an aggregation table, or a stale cache?

Looking solely at a **calculateTotal()** method cannot answer with certainty. You must examine **the data's journey** across creation, transformation, storage, and consumption.

~~~mermaid
flowchart LR
    A[Order source] --> B[Input validation]
    B --> C[Data normalization]
    C --> D[Price list lookup]
    D --> E[Apply pricing rules]
    E --> F[Persist result]
    F --> G[Reporting API]
    G --> H[User interface]
~~~

Every arrow is an assumption requiring verification: **which data is passed along, which version it belongs to, and where meaning might change or information be lost**. When systems span multiple layers or services, implicit assumptions are frequent sources of hard-to-spot bugs.

### What Does Data Traceability Help With?

| Need | Question to answer | Benefit to codebase |
| --- | --- | --- |
| Bug investigation | At which step was the bad value produced? | Narrows debugging scope; avoids guesswork fixes |
| Impact analysis | Which outputs will a new rule affect? | Predicts impact and guides regression test selection |
| Business verification | Did the result use the right data and policy version? | Improves correctness and explainability |
| Anomaly detection | Which values are missing, duplicated, unit-shifted, or malformed? | Catches discrepancies early at boundaries |
| Operations and support | Which output ties to which source event or run? | Shortens root-cause identification time |
| Auditing or reconciliation | Is there evidence of source and calculation method? | Supports tracing per business rules and data policies |

**Traceability does not guarantee data is right.** If source data is already wrong or business rules were specified inaccurately, a fully logged pipeline still produces wrong answers. Traceability's strength is making bugs **explainable and verifiable**.

## 2. Distinguishing Related Concepts

### 2.1. Data Lineage: Paths and Transformations

**Data lineage** is information showing which sources produced an output, which systems or transformation steps it passed through, and which rules it depends on.

For example: the **total_amount** column in a revenue report derives from **order_items.unit_price**, **order_items.quantity**, the discount table at transaction time, and daily aggregation rules. This is a **source → transformation → target** relationship.

There are multiple levels of granularity:

- **System level:** data flows from the order service to the data warehouse and reports.
- **Table or dataset level:** which tables or topics the revenue report depends on.
- **Column level:** which unit prices, quantities, and adjustments feed the total column.
- **Record or value level:** which exact order lines produced the result for order **O-123**.

Not every system needs the finest granularity. Greater detail increases the cost of recording, storing, and securing that metadata.

### 2.2. Data Provenance: Evidence of Origin

**Data provenance** emphasizes **the source that created or supplied the data and supporting evidence**: source event, record ID, integration source, ingestion timestamp, or dataset version.

For example, an order line might carry: "came from POS system, external record #9821, received at 10:15 UTC, schema v2." Such metadata identifies which source to inspect when results look unusual.

In practice, *lineage* and *provenance* overlap and vary across tools. Here we use a practical distinction: **provenance focuses more on origin evidence**, while **lineage describes paths and transformations**.

### 2.3. Audit Trails, Logs, and Distributed Tracing Are Not Identical to Lineage

| Concept | Primary record | Example | Limitation |
| --- | --- | --- | --- |
| **Data lineage** | Dependencies from sources to outputs and transformation steps | Which two tables and formula produced a report column | Does not necessarily record who edited something |
| **Data provenance** | Origin and source evidence | Event ID, POS source, data version | Does not automatically describe every transformation |
| **Audit trail** | Who or which component made a change, when, before/after per policy | Staff member updated address at 14:20 | May not record full inputs of computed values |
| **Application log** | Operational and diagnostic events | "parse price failed" | May be dropped, sampled, and is not a trusted ledger |
| **Distributed trace** | Call chain and timings across services in one execution | Request X passed through gateway, order, and pricing | Does not necessarily hold value dependencies or long-term data history |

A **traceId** locates an execution flow; **sourceRecordId** locates the original record; **ruleVersion** explains which logic applied. Combining these identifiers is very helpful, yet they carry **different meanings** and do not replace one another.

## 3. A Typical Data Journey

Consider an order arriving from an external system. A clean path typically includes:

1. **Ingestion:** read payload from API, queue, or file. Identify integration source and event/record ID per contract.
2. **Validation:** check required fields, types, domain bounds, units, formats, and sender authorization.
3. **Normalization:** convert data to a unified internal contract, such as SKU codes, currency codes, timestamps, and numeric types.
4. **Enrichment:** join with reference data like price lists, product info, or customer policies.
5. **Business transformation:** calculate totals, taxes, discounts, fees, or state transitions per rule version.
6. **Storage and publishing:** persist records, emit events, or update summary tables consumed downstream.
7. **Presentation:** format values for APIs, reports, UIs, or downstream systems.

### What Should Be Known at Each Step

| Step | Inputs to know | Outputs to establish | Common bugs |
| --- | --- | --- | --- |
| Ingestion | Source, event ID, emitted/received timestamps | Identified raw record | Wrong source attribution, duplicate event processing |
| Validation | Schema, units, required fields | Valid data or reasoned error | Accepting negative prices, ambiguous formats |
| Normalization | Code, date-time, currency conventions | Consistent internal model | Stripping meaningful characters; wrong unit conversion |
| Enrichment | Lookup keys, reference data version | Joined output and lookup basis | Wrong join key, using current price instead of historical price |
| Calculation | Rules, parameters, policy version | Output value with clear unit and meaning | Boundary cases, rounding, operation order |
| Storage | Business ID, status, concurrency rules | Durable, queryable record | Overwrites, lost history, retry duplicates |
| Reporting | Metric definitions, time windows | Reported value and scope | Wrong time zone or missing status filters |

Crucially, each step should have a **semantic boundary**: readers can tell which step merely interprets input data and which step genuinely alters business values.

## 4. Raw Data, Normalized Data, and Outputs Are Not the Same Thing

A common design flaw is passing a single mutable object across multiple stages:

~~~java
// Illustrating a design prone to losing information.
class OrderLineData {
    String sku;
    String price;
    int quantity;
    String source;
}

// Step A: assign sku = trim(sku)
// Step B: replace price with a rounded string
// Step C: overwrite source with the current system name
~~~

After those steps, it becomes hard to determine:

- Did **sku** originally have whitespace or lowercase letters?
- What format and unit was **price** sent in?
- Does **source** refer to the sender or the component that transformed it?
- Which change was **valid normalization**, and which was **data loss**?

To avoid mixing meanings, use distinct data types at different stages:

~~~text
RawLine
  └── normalize / validate ──> NormalizedLine
                                └── calculate ──> PricedLine
                                                   └── persist ──> StoredLine
~~~

These types do not have to exist in every system. If transformations are trivial, too many DTOs can make code verbose. However, when data has **different contracts or units before and after transformation**, separate types keep readers from getting confused and help test each stage accurately.

### Useful Patterns

- **Untrusted input:** external data must be validated before entering the domain model.
- **Pure transformations:** functions accept data and produce new results without hidden I/O or silently mutating inputs.
- **Immutable objects:** preserve value info and source evidence at creation time, limiting accidental mutation.
- **Versioned rules:** know which policy version produced a result when rules evolve.
- **Clear ownership:** prevent the same normalization or calculation from being implemented differently in multiple places.

## 5. Java Example: Tracing an Order Line from Source to Line Total

Suppose a system ingests order lines from a trusted integration source. The external payload contains:

- Source system and that system's line ID.
- Product SKU that may have whitespace or lowercase letters.
- Unit price as a text string in **VND**.
- Positive integer quantity.

Illustrative rules: **SKUs are case-insensitive and normalized to uppercase; VND unit prices have no fractional part; line total = unit price × quantity**. These rules are learning assumptions and must be confirmed against a real system's contract. In particular, never automatically uppercase SKUs if product codes are actually case-sensitive.

### 5.1. Data Model and Transformation Functions

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

public final class OrderLineLineage {
    private static final String RULE_VERSION = "LINE_TOTAL_V1";

    private OrderLineLineage() {
    }

    public record SourceRef(String system, String externalLineId) {
        public SourceRef {
            Objects.requireNonNull(system, "system");
            Objects.requireNonNull(externalLineId, "externalLineId");
            if (system.isBlank() || externalLineId.isBlank()) {
                throw new IllegalArgumentException("source reference is blank");
            }
        }
    }

    // Preserves how the sender represented price and item code.
    public record RawLine(
            SourceRef source,
            String rawSku,
            String rawUnitPriceVnd,
            int quantity) {
        public RawLine {
            Objects.requireNonNull(source, "source");
        }
    }

    // Internal model after validation and normalization.
    public record NormalizedLine(
            SourceRef source,
            String sku,
            BigDecimal unitPriceVnd,
            int quantity) {
        public NormalizedLine {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(unitPriceVnd, "unitPriceVnd");
            if (sku.isBlank()
                    || quantity <= 0
                    || unitPriceVnd.signum() < 0
                    || unitPriceVnd.stripTrailingZeros().scale() > 0) {
                throw new IllegalArgumentException("invalid normalized line");
            }
        }
    }

    // Result carrying source evidence and formula version.
    public record PricedLine(
            SourceRef source,
            String sku,
            BigDecimal lineTotalVnd,
            String ruleVersion) {
        public PricedLine {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(lineTotalVnd, "lineTotalVnd");
            Objects.requireNonNull(ruleVersion, "ruleVersion");
            if (sku.isBlank() || ruleVersion.isBlank()
                    || lineTotalVnd.signum() < 0) {
                throw new IllegalArgumentException("invalid priced line");
            }
        }
    }

    public static NormalizedLine normalize(RawLine raw) {
        Objects.requireNonNull(raw, "raw");
        String sku = Objects.requireNonNull(raw.rawSku(), "rawSku")
                .trim().toUpperCase(Locale.ROOT);

        String rawPrice = Objects.requireNonNull(
                raw.rawUnitPriceVnd(), "rawUnitPriceVnd").trim();
        BigDecimal price;
        try {
            price = new BigDecimal(rawPrice);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                    "unit price is not a decimal number", error);
        }

        return new NormalizedLine(
                raw.source(), sku, price, raw.quantity());
    }

    public static PricedLine calculate(NormalizedLine line) {
        Objects.requireNonNull(line, "line");
        BigDecimal total = line.unitPriceVnd()
                .multiply(BigDecimal.valueOf(line.quantity()));
        return new PricedLine(
                line.source(), line.sku(), total, RULE_VERSION);
    }

    public static void main(String[] args) {
        var input = new RawLine(
                new SourceRef("POS", "line-9821"),
                " sku-01 ", "50000", 2);

        var normalized = normalize(input);
        var priced = calculate(normalized);

        System.out.println(normalized.sku());       // SKU-01
        System.out.println(priced.lineTotalVnd());    // 100000
        System.out.println(priced.source());          // SourceRef[...]
        System.out.println(priced.ruleVersion());     // LINE_TOTAL_V1
    }
}
~~~

This example uses Java 17 **records**. **SourceRef** here is assumed to be assigned by a **trusted ingestion component** after authenticating the integration source; never treat a self-reported source name inside an unauthenticated payload as reliable provenance evidence.

This model carries useful context from start to finish: **PricedLine** knows which line it originated from, and that it applied **LINE_TOTAL_V1**. An investigator can use the source line ID to look up the received payload and re-verify normalization and calculation.

### 5.2. What Improved?

- **Provenance travels across transformations:** references are not lost moving from `RawLine` to `NormalizedLine` and `PricedLine`.
- **Each stage has its own contract:** `RawLine` holds external data; `NormalizedLine` enforces code, quantity, and price invariants; `PricedLine` ensures non-negative output.
- **Normalization is explicitly named:** readers see at which step codes are trimmed and uppercased.
- **Calculation rules are versioned:** when upgrading policy, historical results remain distinguishable from new ones.
- **Functions are easy to test:** `normalize` and `calculate` do not read databases or make network calls.

Note that **records do not guarantee deep immutability** if they contain mutable lists or objects. Here fields are strings, numbers, `BigDecimal`, and records with immutable fields, making them suitable for illustration. For lists, maps, or mutable objects, apply defensive copying or define data ownership.

### 5.3. Limitations of This Example

The code processes only **one order line** and **one simple formula**. It does not yet address:

- How source data is persisted and for how long.
- Whether receiving the same event multiple times creates duplicate records.
- How a normalized SKU maps to an internal product.
- Whether the source price matched the pricing policy at order time.
- Taxes, promotions, shipping fees, rounding, and multiple currencies.
- Cases where multiple order lines combine into an aggregated result.
- Security and data-retention rules for source payloads.

These belong to business and infrastructure context and must be designed in real implementations. **Carrying `source` ID and `ruleVersion` is a starting point**, not a complete lineage system by itself.

## 6. Testing Traceability and Transformations

Tests should verify not just the final amount, but also properties proving the result was constructed properly.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderLineLineageTest {
    private static final OrderLineLineage.SourceRef SOURCE =
            new OrderLineLineage.SourceRef("POS", "line-9821");

    @Test
    void normalizesSkuAndPreservesSource() {
        var raw = new OrderLineLineage.RawLine(
                SOURCE, " sku-01 ", "50000", 2);

        var normalized = OrderLineLineage.normalize(raw);

        assertEquals("SKU-01", normalized.sku());
        assertEquals(SOURCE, normalized.source());
        assertEquals(" sku-01 ", raw.rawSku());
    }

    @Test
    void calculatesTotalAndRecordsRuleVersion() {
        var normalized = OrderLineLineage.normalize(
                new OrderLineLineage.RawLine(
                        SOURCE, "sku-01", "50000", 2));

        var result = OrderLineLineage.calculate(normalized);

        assertEquals(new BigDecimal("100000"), result.lineTotalVnd());
        assertEquals(SOURCE, result.source());
        assertEquals("LINE_TOTAL_V1", result.ruleVersion());
    }

    @Test
    void rejectsInvalidSourcePriceInsteadOfReplacingItWithZero() {
        var raw = new OrderLineLineage.RawLine(
                SOURCE, "sku-01", "khong-phai-so", 2);

        assertThrows(IllegalArgumentException.class,
                () -> OrderLineLineage.normalize(raw));
    }

    @Test
    void rejectsFractionalPriceForThisVndContract() {
        var raw = new OrderLineLineage.RawLine(
                SOURCE, "sku-01", "1000.25", 1);

        assertThrows(IllegalArgumentException.class,
                () -> OrderLineLineage.normalize(raw));
    }
}
~~~

In this example, tests check not only **100000**, but also that **the source is preserved**, **the rule is versioned**, **input data is unmodified**, and **errors are surfaced clearly**. These guarantees matter when tracking down the cause of a wrong result.

Additional cases to cover in real systems: negative prices, zero quantity, huge numbers, blank SKUs, missing event source IDs, duplicate event handling, schema version changes, and new rules producing differences on historical data.

**Never silently replace bad data with harmless-looking defaults.** For example, catching a price parse failure and setting **price = 0** can let a fake valid order slip through while investigators remain unaware the source data was corrupt. If business rules genuinely specify a default fallback policy, that policy must be explicit and the output should indicate a fallback applied.

## 7. When a Value Comes from Multiple Sources

In reports and aggregations, a single output rarely corresponds to one single source record.

Suppose daily revenue is computed as:

~~~text
dailyRevenue =
    sum of PAID orders for the day
    - sum of REFUND amounts attributed to the day
~~~

A single **dailyRevenue** figure can depend on thousands of orders and hundreds of refunds. To trace it, you must at least define:

1. Metric definition: which statuses count, whether tax or shipping is included, transaction date vs. posting date.
2. Source datasets: orders table, refund transactions, and related tables.
3. Filter criteria: status, date window, time zone, transaction types.
4. Joins and aggregations: join keys, how duplicate records are avoided, formula.
5. Data version or snapshot timestamp: which snapshot the report ran against.
6. Execution marker: job/run ID, report generation timestamp, code or rule version.

### Column-Level Lineage Example

| Output field | Source | Transformation | Metadata to store or document |
| --- | --- | --- | --- |
| **report_date** | Transaction timestamp | Convert to date in reporting time zone | Time zone and day-boundary definition |
| **gross_amount** | Paid orders | Filter status then sum | Filter condition, currency unit, and snapshot |
| **refund_amount** | Refund records | Sum by posting date | Deduplication rule, refund status |
| **net_amount** | gross_amount and refund_amount | Subtract refund from gross | Formula version and rounding rule |

If a formula changes without recording **the metric definition version**, two identically named reports generated at different times may no longer be comparable. That is a **data semantics** risk, not just a coding detail.

### Set-Based Lineage: One Result with Many Contributors

When data is **joined**, **grouped**, or **aggregated**, keeping one **sourceRecordId** is not enough. You may need:

- The set of contributing record IDs, or a query path to reconstruct them.
- The run ID and snapshot version.
- Aggregation formulas and filter configurations.
- Source metadata for reference tables.
- A way to drill down from an aggregated result to the matching source records.

You do not always need to copy every ID onto every report row; for large data, that can be too costly. You can store a **run ID** linked to metadata and versioned datasets, then rerun the query when historical sources remain available.

## 8. Transformations Can Lose Information

Not every transformation is reversible:

| Transformation | Data that can be lost | Consequence for tracing |
| --- | --- | --- |
| **trim / uppercase** | Original whitespace and casing | Cannot reconstruct exact raw string from normalized string |
| **Rounding money** | Fractional digits before rounding | Explaining differences requires knowing pre-rounded value and rounding rule |
| **Masking sensitive data** | Full data contents | Requires controlled access to protected source storage if business permits lookup |
| **Daily aggregation** | Individual record contributions if source links aren't kept | Hard to trace errors backward without snapshots or lookup keys |
| **Filtering records** | Rows excluded from output | Need to know filter criteria and excluded record counts |
| **Joins** | Relationship semantics and row multiplication if keys aren't unique | Totals can inflate; must check cardinality |
| **Overwriting state** | Previous value and change timestamp | Insufficient evidence to investigate history |

This does not mean storing **all raw data forever**. Retention decisions must balance audit needs, recomputation, cost, security, and data protection policies. Sometimes storing only a **safe reference**, a **purpose-appropriate hash**, a **data version**, or **summary metadata** suffices. A hash alone does not prove source data was right or trustworthy; it only verifies integrity under specific conditions.

For lossy transformations, what matters is **knowing the loss is intentional**, having a clear contract, and preserving committed explainability.

## 9. Versions and Timestamps: Two Frequently Confused Factors

A result generated today does not necessarily use the same data, rules, or context as a result generated last month.

### 9.1. Rule Versions

Suppose a promotion policy previously used a threshold of **500,000 VND**, and later changed to **700,000 VND**. If the system stores only the final discount without **policyVersion**, investigators struggle to tell which policy applied.

Useful metadata includes:
- **ruleId / policyVersion**: business policy identifier.
- **schemaVersion**: event or record data structure.
- **applicationVersion** or build identifier: running implementation version when diagnosing code bugs.
- **referenceDataVersion**: version of price lists, exchange rates, or product catalogs.
- **calculationTime**: timestamp when the calculation ran.

Distinguish **policy version** from **software version**. One deployment can host multiple policies, or one policy can stay unchanged across many releases.

### 9.2. Event Time and Processing Time

In asynchronous event-driven systems, there are at least two timestamps:

- **Event time:** when the event was created or occurred at the source, per source contract.
- **Processing time:** when the current system received or processed the event.

For example, a transaction occurs at 23:58 yet arrives at 00:03 the next day. A report grouped by **transaction** date will differ from one grouped by **ingestion** date. Both can be valid if metric names state their meaning clearly; mixing them unknowingly causes bugs.

Timestamps should have explicit units and time zones. In Java, **Instant** suits representing a point on the UTC timeline, while **LocalDate** fits business calendar dates once a **ZoneId** is specified. Avoid treating a date-time string without a time zone as an absolute instant.

### 9.3. "Current" Data Can Change

Suppose you query today's price list to explain an old order. Because the price list changed, recalculating today will not reproduce the result computed at order time. For **reproducibility**, you may need price snapshots at transaction time, price list versions, or historical data sources.

Never assume "having a source ID" guarantees exact recomputation. An ID helps only when the corresponding data still exists and is interpreted with the right schema, rules, and point in time.

## 10. Tracing Transformations Across Multiple Services

In multi-service systems, data may pass through steps like:

~~~mermaid
flowchart LR
    A[POS / API] --> B[Ingestion]
    B --> C[Order Service]
    C --> D[Pricing Service]
    D --> E[Database]
    E --> F[Reporting Job]
    F --> G[Dashboard]
~~~

The question is not only *which service* was called. We also need to know which **business entity IDs** correspond across boundaries.

A set of identifiers may include:

| Identifier | Role |
| --- | --- |
| **sourceSystem + sourceRecordId** | Locate the external record that supplied the data |
| **eventId** | Identify a specific event; supports deduplication |
| **orderId** | Identify the internal business entity |
| **traceId / correlationId** | Locate the call chain or related operational events |
| **jobRunId** | Identify a single batch or reporting execution |
| **ruleVersion** | Identify which calculation rules applied |

Do not use one single ID for every purpose. For example, the same **orderId** can be updated multiple times across many traces and included in many reporting jobs. Conversely, one trace can process many records. Relationships must be modeled accurately.

### Notable Constraints

**Trusted source:** if an external client sends **sourceSystem = "ERP"**, that string alone does not prove the data came from ERP. Ingestion must tag the source based on authenticated channels or trusted integration contracts.

**Idempotency:** the same event can arrive multiple times due to retries or broker delivery semantics. Recording complete lineage does not prevent double-counting revenue. Deduplication/identification and transactions aligned with processing semantics are required.

**Data–event consistency:** if saving an order succeeds while publishing the event fails, downstream systems may miss the update. When reliable data updates and event emission are needed together, consider a **transactional outbox** or suitable coordination mechanism, chosen according to storage and guarantee requirements.

**Cross-system lineage:** a service may remap keys, drop fields, or aggregate multiple records. Mapping documentation or metadata is needed; connecting trace IDs alone does not explain value logic.

## 11. Observing Without Leaking Data

Debugging needs do not permit logging full payloads, tokens, personal information, or payment details.

A suitable strategy can include:

1. Log **correlation IDs**, step names, rule versions, outcome types, processing durations, and error categories.
2. Log only business values genuinely required for diagnostics when permitted by data policy.
3. Avoid putting **high-cardinality unique identifiers** into metric labels; use controlled traces or logs for per-request tracing.
4. Restrict access and retention periods of logs/audits by sensitivity level.
5. Sanitize or mask sensitive fields and ensure raw source records, if retained, are protected separately.
6. Never return internal details or stack traces that could leak data in client error responses.

Conceptual log example:

~~~text
event=order_line_priced
orderId=O-123
sourceSystem=POS
sourceRecordId=line-9821
ruleVersion=LINE_TOTAL_V1
result=SUCCESS
traceId=...
~~~

The example omits card numbers, tokens, addresses, and payload bodies. In real systems, **orderId** and **sourceRecordId** can still be sensitive depending on context and must be protected accordingly.

## 12. Design Flaws That Make Lineage Difficult

| Symptom | Why does it hurt? | How to improve |
| --- | --- | --- |
| Passing **Map<String, Object>** across many layers without a schema | Unknown which fields exist and what they mean | Define clear input/output types or contracts |
| Overwriting source variables during normalization | Loses original value and format | Separate source data from normalized data |
| Catching errors and returning 0, empty, or null without policy | Bad outputs look like valid data | Return semantic errors or explicitly marked fallbacks |
| Duplicating calculation rules in multiple places | Same input can produce different outputs | Establish rule ownership and test contracts |
| Not storing rule or reference-data versions | Cannot explain differences across runs | Carry appropriate version metadata |
| Taking source ID directly from client-declared fields | Cannot prove true origin | Determine source via authenticated integration |
| Treating processing time as business event time | Aggregates or classifies into wrong time windows | Distinguish event time, processing time, and time zones |
| Joining on non-unique keys before aggregating | Double-counts records and inflates totals | Verify cardinality, keys, and join predicates |
| Relying solely on debug logs that may be deleted/sampled | No durable lineage evidence | Persist metadata or audit records as required |
| Storing all payloads indefinitely | Increases breach risk, storage cost, and retention liability | Design data retention around purpose and policy |

A recurring pattern behind many flaws is **data meaning existing only in the author's head**. When rules, units, keys, and time scopes are expressed in types, contracts, and tests, changes and checks become much more reliable.

## 13. Designing Traceability Proportional to Risk

Not every method needs an elaborate lineage system. A small in-memory calculation can be verified with clear types, tests, and good variable names. When results affect money, access control, reporting, or multiple systems, traceability needs rise.

### Step 1 — Define the Questions to Answer

For example: "Why does this order line total 100,000 VND?", "Which sources contributed to November 12 revenue?", "After updating the price list, which reports are affected?"

Concrete questions reveal whether you need **field-level, record-level, dataset-level**, or only service-level tracing.

### Step 2 — Identify Sources and Meaning Changes

Map the data path from input to output. Mark where parsing, normalization, ID mapping, unit conversion, joins, calculations, filtering, grouping, persistence, and publishing occur.

Pay special attention to **lossy transformations** and **steps reading time-varying reference data**.

### Step 3 — Define Data Contracts

For each step, clarify:

- Which fields are required, and can any be null?
- Which units or time zones apply?
- Is malformed data rejected or given a fallback?
- Which invalid states must be prevented?
- If reprocessed, is the outcome identical?
- If an event arrives twice, does it duplicate side effects?

### Step 4 — Pick Minimal Yet Sufficient Metadata

A simple pricing API may need only the source record reference and rule version. A financial report may require snapshots, time policies, filter criteria, source lists, and job run IDs. Avoid recording excessive metadata with no consumer, as it adds storage cost and security risk.

### Step 5 — Test Both Values and Transformation Paths

Check outputs, boundary cases, bad inputs, source preservation, correct rule version application, and ensuring inputs are not mutated against contract. For pipelines, add integration tests covering mapping, joins, transactions, and event replays.

### Step 6 — Test Real Investigability

Pick a hypothetical wrong output and try answering: "Which source? Which step? Which rule? Which time? Is data available to verify?" If you still cannot answer, evaluate adding metadata or retention mechanisms as needed.

### Step 7 — Control Cost and Access

Lineage may hold business identifiers and links to sensitive data. Define who can view it, how long it is kept, which fields must be masked, how deletion requests are handled, and how to keep references useful without over-retaining.

## 14. Synthesis Scenario: Wrong Revenue Report After a Release

A team receives an alert: **yesterday's revenue jumped unusually by 15%** after a system upgrade. They discover:

- The order service emits **ORDER_PAID** events.
- A new sync job consumes the same events from the broker and writes to a staging table.
- A retry occurred after a timeout, causing some events to be processed twice.
- The reporting job joins staging with a discount table on a non-unique key.
- The report stores only the final total revenue, with no run ID or query version.

### Analysis

At least two causes could multiply the figures:

1. **Duplicate records from retries or event delivery semantics.** Without proper deduplication, one order can be counted multiple times.
2. **Unexpected many-to-many join.** If one order matches multiple discount rows, totals inflate even when staging has no duplicates.

Do not pick one cause by gut feeling. Inspect **eventId, orderId, staging record counts per key, pre-/post-join row counts**, SQL version, and execution timestamps.

### Verifiable Remediation Path

- Confirm the contract for how many times **one event or one order** counts in the report.
- Verify key-based deduplication and appropriate transaction handling.
- Define join keys and expected cardinality; write tests with multiple reference rows.
- Record **jobRunId**, query or rule version, input snapshots, and pre-/post-transformation row counts.
- Reconcile totals and record counts over a fixed time window.
- If recomputing, use the exact dataset and time definitions of the reporting period.

The lesson from this scenario is that **a single successful request trace is not enough to explain a wrong aggregated number**. You need **source**, **transformations**, **record identifiers**, **versions**, and **aggregation criteria** together.

## 15. Practice Exercises

### Exercise 1 — Map a Price's Journey

An application receives **unitPriceText**, **quantity**, and **productCode** from an API, normalizes the product code, looks up tax rates from a policy table, and produces **payableAmount**.

Draw the chain source → validate → normalize → enrich → calculate → persist. At each step, indicate **inputs, outputs, and any version or timestamp that might need saving** to explain the amount in the future.

*Hint:* Distinguish client-submitted price from system-confirmed price, tax policy at transaction time, rounding rules, and the value persisted on the order.

### Exercise 2 — Find Lost Information

Given the snippet:

~~~java
String code = request.productCode().trim().toUpperCase();
BigDecimal price = new BigDecimal(request.priceText());
order.setProductCode(code);
order.setUnitPrice(price);
~~~

Answer:

1. What information is lost if only **order** is persisted?
2. When could uppercasing corrupt data?
3. Should the entire raw request be retained indefinitely just for debugging?
4. How would you record provenance, rule version, and access controls?

*Hint:* Original raw input, string formatting, sender source, and timestamps may vanish. Payload retention must follow traceability needs and data policies; raw records can often be replaced by appropriate references.

### Exercise 3 — Distinguish Trace and Lineage

A shipping fee request has a **traceId** showing the call went through API Gateway → Order Service → Pricing Service. The result is **30,000 VND**.

**Is `traceId` enough to know why the fee was 30,000 VND?** Name at least three additional pieces of information.

*Hint:* Input values, delivery zone, fee policy and applied version, reference data sources, effective timestamp.

### Exercise 4 — Build Provenance Tests

Extend the **OrderLineLineage** example to verify:

1. The exact same source ID is preserved end-to-end.
2. Missing or malformed data is not turned into 0.
3. The formula uses the validated quantity.
4. Updating the rule version does not drop the source reference.

*Hint:* Tests should assert on **values**, **metadata**, and **rejected cases**, not merely that a method throws no exception.

### Exercise 5 — Choose Traceability Depth

Compare three features:
- Calculating string length for a UI label.
- Calculating the payable amount.
- Aggregating daily revenue from multiple sources.

For each feature, propose an appropriate metadata level and explain cost vs. benefit. Do not force the same audit and lineage system onto all three.

## 16. Knowledge Self-Check

**Question 1.** If a result has a **sourceRecordId**, is exact recomputation guaranteed?

*Answer:* No. You also need the source data to remain accessible, rule versions, reference tables, units, and context tied to calculation time.

**Question 2.** Are logs containing **traceId** and method names enough to replace data lineage?

*Answer:* No. They help follow execution calls, yet do not necessarily reveal which output fields depend on which input fields or through what transformations.

**Question 3.** Why separate raw data from normalized data?

*Answer:* The two stages have different contracts. Separating them prevents accidentally overwriting source values, marks validation points, and makes transformations easier to verify.

**Question 4.** Can a reporting job with the right formula still produce wrong numbers due to a wrong join key?

*Answer:* Yes. Data relationships and join cardinality determine which records enter the calculation; a right formula on the wrong joined dataset still produces wrong results.

**Question 5.** Should full payloads of every request be logged to guarantee traceability?

*Answer:* Not by default. Design metadata, references, storage, and access permissions according to need, retention windows, and data sensitivity.

**Question 6.** Is an aggregation that loses individual source record attribution always a bug?

*Answer:* Not necessarily. It can be a deliberate trade-off based on cost and requirements. However, know the tracing limits and maintain reconciliation or recomputation sufficient for business goals.

## Key Takeaways

**Tracing data lineage and transformations** answers three questions: **where did the data come from, how did it change, and what evidence supports the current result?** In maintainable codebases, this is supported by clear data contracts, validation and normalization boundaries, testable transformations, source identifiers, rule versions, and risk-proportional metadata. Good lineage does more than speed up debugging; it supports impact analysis, result reconciliation, and system reliability while balancing storage cost and data protection.
