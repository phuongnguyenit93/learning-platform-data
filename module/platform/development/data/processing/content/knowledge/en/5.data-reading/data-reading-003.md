# Separating Data Decoding from Computation

> **Chapter:** Data Reading  
> **Module:** DATA_PROCESSING  
> **Focus:** Establishing a clear boundary between reading/interpreting input data and executing processing rules, so data errors do not leak into results and pipelines remain easy to test, evolve, and recover.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish among **reading bytes**, **character decoding**, **structural parsing**, **contract validation and type conversion**, **normalization**, and **business computation**.
2. Design the inputs and outputs of each stage, separating unreadable/undecodable/unparseable errors from valid records used in computation.
3. Understand why `split()`, `parseLong()`, `filter()`, `join()`, and `reduce()` should not be chained together without error-handling boundaries.
4. Write a **Java 17 example using Collections and the Stream API** with strict decoding, validation, deduplication, and isolated aggregation.
5. Analyze how separating stages affects **batch, streaming, and distributed processing**, state, time windows, backpressure, retries, and result verification.

## 1. The Problem: Raw Input Data Is Not Yet Business Data

Suppose an application wants to calculate revenue per product from a sales source. Input may come from a file, queue, or API response, yet what arrives at the system boundary is usually **raw bytes or encoded messages**. To compute revenue, we must know:

- Are those bytes encoded in **UTF-8**, UTF-16, or another charset?
- Where does one record start and end? Is the data JSON, CSV, or another format?
- Is the `"quantity"` field the string `"2"`, the number 2, an empty string, or missing?
- Is `unitPriceVnd` in **whole VND**, and can it be negative or null?
- If an `eventId` is resent, should it increase revenue a second time?

Only after resolving those questions cleanly can we apply the formula:

\[
\text{revenue}=\sum_{\text{valid, unique sales events}}
  \text{quantity}\times\text{unitPrice}
\]

Mistakes such as using the wrong charset, misreading a delimiter, leaving quantity blank, or misinterpreting currency units can allow multiplication and addition to **run without crashing yet return wrong numbers**.

**Principle:** Never force the computation stage to guess what raw data means. Transform raw data into **validated business records** first, and let computation operate strictly on well-defined types and invariants.

## 2. Six Boundaries of Reading and Processing

~~~mermaid
flowchart LR
    A["Source: bytes / message"] --> B["Read + record framing"]
    B --> C["Character / format decoding"]
    C --> D["Parse data fields"]
    D --> E["Contract validation + type conversion"]
    E --> F["Record normalization"]
    F --> G["Filter, dedup, join, group, aggregate"]
    G --> H["Sink: results with metadata"]
    B -->|Read error| X["Error channel / retry"]
    C -->|Encoding error| X
    D -->|Malformed structure| Q["Quarantine + reason"]
    E -->|Contract violation| Q
~~~

Stage names may vary across formats and architectures, but **responsibilities** must remain clear:

| Stage | Input | Responsibility | Guaranteed Output |
| --- | --- | --- | --- |
| **1. Read / framing** | File, socket, message bytes | Identify record/message boundaries and source metadata | Byte units with clear position or offset |
| **2. Decode** | Bytes + chosen charset/format | Convert bytes to text or intermediate binary structure | Decoded text/object, or decoding error |
| **3. Parse** | Intermediate text/object | Split columns, fields, tokens, or objects per grammar | Raw record with fields and source position |
| **4. Validate + convert** | Raw record | Check schema, required fields, types, and ranges | Valid strongly-typed record, or error code |
| **5. Normalize** | Valid record | Standardize codes, units, and formats per contract | Canonical business record |
| **6. Compute** | Valid business record | Business filter, dedup, join, group, aggregate | Output with reconciliation invariants |

Some systems combine parsing, conversion, and validation within a single library; what matters is that **the output of the ingestion boundary no longer contains unverified data**. Validation and normalization can also interleave: for example, checking a valid SKU may require trimming whitespace first. In that case, document explicitly **which values are safely normalized** and **which values are rejected**, without silently altering arbitrary data.

### 2.1. Distinguishing decoding, parsing, and computation

Consider the character sequence:

~~~text
E-01|WEB| PEN |2|5000|2026-11-01T10:00:00Z
~~~

**Decoding:** UTF-8 bytes become the text above. At this point, we cannot yet conclude the fourth column is a quantity.

**Parsing:** following a six-column `|`-delimited contract, produce text fields: `eventId="E-01"`, `channel="WEB"`, `sku=" PEN "`, `quantityText="2"`, `unitPriceText="5000"`, `occurredAtText="2026-11-01T10:00:00Z"`.

**Validation/conversion:** verify column count, non-empty ID, positive integer `quantityText`, non-negative unit price, parseable timestamp; construct a Java record with `long quantity`, `long unitPriceVnd`, `Instant occurredAt`.

**Normalization:** trim whitespace and normalize `sku` to `PEN` if permitted by the contract.

**Computation:** deduplicate by `eventId`, compute `2 × 5000 = 10000 VND`, group by SKU, and aggregate revenue.

If all these operations are mixed into one giant function, `"abc"` in the unit price column might be caught by `catch (Exception)` and **accidentally turned into a price of 0**. When boundaries are separated, type errors are classified explicitly and that record **never enters the revenue summation stage**.

## 3. Decoding at the Source Boundary

### 3.1. Charset must be part of the contract

Bytes `0xC3 0xA9` mean different things depending on the charset; decoding with the wrong charset can corrupt Vietnamese diacritics or identifiers. For text data, the contract must specify:

- Charset, e.g., **UTF-8**.
- Whether a **BOM (Byte Order Mark)** is allowed and how it is handled when present.
- Line terminators or message/length-based framing.
- Maximum byte size per record to prevent memory exhaustion.
- Policy for invalid byte sequences: **reject/quarantine**, or replace characters under an approved rule.

In Java, `new String(bytes, StandardCharsets.UTF_8)` is convenient but **silently replaces malformed byte sequences with replacement characters**. When identifiers must never be distorted, use a decoder in **REPORT** mode:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharacterCodingException;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
~~~

This snippet rejects invalid UTF-8 input instead of silently substituting characters. If the contract allows character replacement, that must be a **deliberate data decision**, measured by error metrics and kept away from business keys.

**An important streaming note:** a UTF-8 character can span multiple bytes and **be split across two network chunks**. Do not decode each chunk independently with a fresh decoder hoping bytes always fall on character boundaries. Use a **stateful incremental decoder** or the system's framing/decoding library, then determine message boundaries.

### 3.2. Framing is not synonymous with newlines

| Format or source | How records are delimited | Watch out for |
| --- | --- | --- |
| **Line-delimited text** | Specified newline sequence | Are newlines inside field values allowed? |
| **Standard quoted CSV** | CSV parser handling quoted fields | Commas and newlines can appear inside quoted fields |
| **NDJSON** | Each line is one JSON value per contract | A multi-line formatted JSON document is not NDJSON |
| **Message broker** | Message boundaries provided by the broker | A single message may contain one or multiple logical records |
| **Length-prefixed binary** | Length prefix / protocol framing | Cannot arbitrarily split on newlines or chunk sizes |

For example, code using `split(",")` **is not a general-purpose CSV parser**; it breaks whenever a column contains a comma inside quotes or a quoted newline. Use a library or parser matching the agreed grammar instead of inventing incomplete string-splitting rules.

### 3.3. Separating decoding failures from record failures

**I/O or timeout** errors may be transient issues needing retries by offset/batch. **Invalid byte** errors are usually data issues that retrying the exact same bytes will not fix. **Malformed structure** or **invalid data types** must have distinct error codes:

| Stage | Example error | Suggested initial policy |
| --- | --- | --- |
| Read | Socket timeout, locked file | Bounded retry with backoff and position logging |
| Decode | Corrupt UTF-8 bytes, wrong charset | Quarantine source unit or notify source owner |
| Parse | Missing column, unclosed quote, invalid JSON | Quarantine record with source/offset |
| Validate | Quantity `"abc"`, missing ID, bad timestamp | Quarantine with a stable error code |
| Compute | Sum overflow, conflicting `eventId` | Halt publication or isolate per business rules |
| Sink | DB write timeout after possible commit | Idempotent retry, inspect written results |

Do not use a single generic `BAD_DATA` error for everything: failures differ in ownership, recoverability, and reconciliation procedures.

## 4. Contract Between Decoder and Computation

The output of the reading layer should be represented by **an intermediate type carrying clear provenance** rather than passing `String[]` straight into aggregation.

Example:

~~~java
record RawSale(
    int lineNo, String eventId, String channel, String sku,
    String quantityText, String unitPriceText, String occurredAtText
) {}

record Sale(
    String eventId, String channel, String sku,
    long quantity, long unitPriceVnd, java.time.Instant occurredAt
) {}

record Problem(int lineNo, String code) {}
~~~

**RawSale** holds untrusted external strings and source location for error tracing. **Sale** holds type-converted, validated values. **Problem** represents an item that cannot enter computation.

A stage should explicitly publish:

| Property | Recommended contract |
| --- | --- |
| **Input** | Bytes/message, charset, schema version, source position |
| **Success output** | `Sale` with normalized, properly typed fields |
| **Error output** | `Problem` with reason code, line/offset, source, and payload reference |
| **Bounds** | Record size limit, supported charsets/formats |
| **Purity** | Same input, schema, and config yield identical parse/validate results |
| **No guessing** | Missing fields/units/versions are rejected or receive **documented** defaults |
| **Traceability** | Links each source record to its computed output or rejection reason |

**Never pass `null` or a "half-valid" `Sale` down to computation.** If a *pending* state is needed while awaiting reference data or metadata, define a separate output type with explicit policies and retention limits.

### 4.1. Conversion and normalization contract

Suppose the input contract requires:

| Field | Rule | Why |
| --- | --- | --- |
| `eventId` | Required, non-blank; trimmed; case-sensitive | Reliably identifies a single event across retries |
| `channel` | Only `WEB` or `STORE`, uppercase | Prevents multiple names for the same meaning |
| `sku` | Required; trimmed, uppercased with `Locale.ROOT` | Groups identical SKUs per agreed convention |
| `quantity` | Positive integer within `long` range | Rejects sales records with zero or negative quantity |
| `unitPriceVnd` | Non-negative integer; VND unit | Avoids mixing currency types or units |
| `occurredAt` | ISO-8601 string parseable to `Instant` | Supports tracing and event-time processing |
| Duplicate `eventId` | Counted once if normalized content matches | Mitigates retry duplication |

This example **does not support refunds or discounts**: those event types require their own contract and formulas. The unit price in a transaction is a business fact and must not be replaced by current catalog price unless the contract explicitly dictates it.

## 5. Java 17 Example: Reading Bytes, Parsing, Validating, Then Computing Revenue

The example uses an **illustrative six-column text format delimited by `|`**, one record per line, **disallowing `|` or newlines inside field values**. This is a **simplified format contract specific to this lesson**, not general RFC 4180 CSV.

### 5.1. Dataset

~~~text
eventId|channel|sku|quantity|unitPriceVnd|occurredAt
E-01|WEB| pen |2|5000|2026-11-01T10:00:00Z
E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z
E-03|WEB|PEN|0|5000|2026-11-01T10:02:00Z
E-04|WEB|PEN|1|abc|2026-11-01T10:03:00Z
E-05|STORE|PEN|3|5000|2026-11-01T10:04:00Z
E-06|STORE|BOOK|1|20000|bad-time
E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z
~~~

Expected breakdown: **7 data records** (excluding header); **3 unique valid events**, **1 replayed record** (`E-02`), and **3 rejected records** (quantity 0, invalid price type, bad timestamp). Revenue: **PEN = 25,000 VND**, **BOOK = 20,000 VND**, total **45,000 VND**.

### 5.2. Complete program

Save the following as **ReadingSeparationDemo.java** (to run standalone, outside the lesson's operational scope):

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ReadingSeparationDemo {
    // After parsing, fields are still untrusted strings.
    record RawSale(
        int lineNo, String eventId, String channel, String sku,
        String quantityText, String unitPriceText, String occurredAtText
    ) {}

    // Constructed only after contract validation and type conversion.
    record Sale(
        String eventId, String channel, String sku,
        long quantity, long unitPriceVnd, Instant occurredAt
    ) {}

    record Problem(int lineNo, String code) {}

    // Step 1: bytes -> text. Never silently replace invalid bytes.
    static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    // Step 2: split columns per the example's simple | format.
    static RawSale parseLine(int lineNo, String line) {
        String[] c = line.split("\\|", -1);
        if (c.length != 6) {
            throw new IllegalArgumentException("COLUMN_COUNT");
        }
        return new RawSale(lineNo, c[0], c[1], c[2],
            c[3], c[4], c[5]);
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(code);
        }
        return value.trim();
    }

    // Step 3: validate contract, convert types, and normalize.
    static Sale validateAndConvert(RawSale raw) {
        String eventId = required(raw.eventId(), "MISSING_EVENT_ID");
        String channel = required(raw.channel(), "MISSING_CHANNEL")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("WEB", "STORE").contains(channel)) {
            throw new IllegalArgumentException("UNKNOWN_CHANNEL");
        }
        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);

        long qty;
        try {
            qty = Long.parseLong(
                required(raw.quantityText(), "MISSING_QUANTITY"));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("INVALID_QUANTITY_FORMAT");
        }
        if (qty <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price;
        try {
            price = Long.parseLong(
                required(raw.unitPriceText(), "MISSING_PRICE"));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("INVALID_PRICE_FORMAT");
        }
        if (price < 0) {
            throw new IllegalArgumentException("INVALID_PRICE");
        }

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAtText(), "MISSING_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_TIME");
        }

        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }
        return new Sale(eventId, channel, sku, qty, price, time);
    }

    public static void main(String[] args)
            throws CharacterCodingException {
        // In a real system, bytes arrive from a file, API, or broker.
        String payload = String.join("\n",
            "eventId|channel|sku|quantity|unitPriceVnd|occurredAt",
            "E-01|WEB| pen |2|5000|2026-11-01T10:00:00Z",
            "E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z",
            "E-03|WEB|PEN|0|5000|2026-11-01T10:02:00Z",
            "E-04|WEB|PEN|1|abc|2026-11-01T10:03:00Z",
            "E-05|STORE|PEN|3|5000|2026-11-01T10:04:00Z",
            "E-06|STORE|BOOK|1|20000|bad-time",
            "E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z"
        );
        byte[] inputBytes = payload.getBytes(StandardCharsets.UTF_8);

        // Complete decoding before starting computation.
        String text = decodeUtf8Strict(inputBytes);
        List<String> lines = text.lines().toList();
        String header =
            "eventId|channel|sku|quantity|unitPriceVnd|occurredAt";
        if (lines.isEmpty() || !header.equals(lines.get(0))) {
            throw new IllegalStateException("UNSUPPORTED_SCHEMA");
        }

        // Parse: preserve lineNo to trace errors back.
        List<RawSale> parsed = new ArrayList<>();
        List<Problem> problems = new ArrayList<>();
        for (int i = 1; i < lines.size(); i++) {
            int lineNo = i + 1;
            try {
                parsed.add(parseLine(lineNo, lines.get(i)));
            } catch (IllegalArgumentException ex) {
                problems.add(new Problem(lineNo, ex.getMessage()));
            }
        }

        // Validate/convert: do not compute revenue here yet.
        List<Sale> valid = new ArrayList<>();
        for (RawSale raw : parsed) {
            try {
                valid.add(validateAndConvert(raw));
            } catch (IllegalArgumentException ex) {
                problems.add(new Problem(raw.lineNo(), ex.getMessage()));
            }
        }

        // Computation: accepts only validated Sale records.
        // Dedup within batch scope, keeping the first record.
        Map<String, Sale> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Sale sale : valid) {
            Sale previous = unique.putIfAbsent(sale.eventId(), sale);
            if (previous != null) {
                if (previous.equals(sale)) {
                    duplicates++;
                } else {
                    problems.add(new Problem(
                        -1, "CONFLICTING_EVENT_ID"));
                }
            }
        }

        // Group + aggregate, no more string parsing needed.
        Map<String, Long> revenueBySku = unique.values().stream()
            .collect(Collectors.toMap(
                Sale::sku,
                s -> Math.multiplyExact(
                    s.quantity(), s.unitPriceVnd()),
                Math::addExact,
                TreeMap::new
            ));
        long total = revenueBySku.values().stream()
            .reduce(0L, Math::addExact);

        // Reconcile non-overlapping data paths.
        int inputRows = lines.size() - 1;
        if (inputRows != unique.size()
                + duplicates + problems.size()
                || unique.size() != 3 || duplicates != 1
                || problems.size() != 3 || total != 45_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueBySku.forEach((sku, vnd) ->
            System.out.printf("%s=%d VND%n", sku, vnd));
        System.out.printf(
            "inputRows=%d parsed=%d accepted=%d duplicates=%d rejected=%d%n",
            inputRows, parsed.size(), unique.size(),
            duplicates, problems.size());
        System.out.println("total=" + total + " VND");
        problems.forEach(p ->
            System.out.printf("error.line=%d code=%s%n",
                p.lineNo(), p.code()));
    }
}
~~~

Run with Java 17:

~~~bash
javac ReadingSeparationDemo.java
java ReadingSeparationDemo
~~~

Expected output for the dataset:

~~~text
BOOK=20000 VND
PEN=25000 VND
inputRows=7 parsed=7 accepted=3 duplicates=1 rejected=3
total=45000 VND
error.line=4 code=INVALID_QUANTITY
error.line=5 code=INVALID_PRICE_FORMAT
error.line=7 code=INVALID_TIME
~~~

### 5.3. Why does the code have clear boundaries?

| Function/block | Responsibility | Must NOT do |
| --- | --- | --- |
| `decodeUtf8Strict` | Convert bytes to text or report encoding errors | Guess amounts, alter SKU codes |
| `parseLine` | Extract six columns and preserve `lineNo` | Sum revenue or decide event duplication |
| `validateAndConvert` | Convert strings to strong types, check contract, normalize | Write to sink or sum the batch |
| `unique` | Suppress duplicate effects by `eventId` | Reinterpret raw data formats |
| `revenueBySku` | Group and sum validated numbers | Parse source strings, silently ignore errors |
| `problems` and reconciliation | Track error paths, ensure record count conservation | Mark quarantined records as successfully processed |

This sequence is easy to test independently: bad bytes → decoder errors; wrong column count → parser errors; `"abc"` → type validator errors; twice-sent event → computation adds only once.

**Limitations of the example:** Byte data is constructed in memory so the program is self-contained and repeatable; real systems must read from files, brokers, or APIs, persist offsets, and write errors to durable storage. Lines disallow quotes/escapes per the simple contract. The example uses `long` for whole VND and checks overflow; monetary domains with fractional values or multiple currencies must use an appropriate money model, such as `BigDecimal` paired with currency. `problems` only stores line numbers and error codes; production systems need source references, positions, and access-controlled payload/trace data. Detecting replays across restarts requires durable deduplication state or an idempotent sink, not just an in-memory `LinkedHashMap`.

If the same `eventId` appears with different content, the computation block logs `CONFLICTING_EVENT_ID` and **does not overwrite the already-accepted record**. In production, carry `source line/offset` into `Sale` or a provenance wrapper so you know exactly where the conflicting record sits, instead of using `-1` as in the illustrative code.

## 6. Verifying Boundaries: From Unit to End-to-End

Separating decoding from computation enables multi-level tests without mixing data errors with formula bugs.

### 6.1. Testing the decoder

| Case | Expected outcome |
| --- | --- |
| Valid UTF-8 bytes with Vietnamese diacritics | Content preserved intact |
| Malformed UTF-8 byte sequence | `CharacterCodingException` or defined decode error |
| Unexpected BOM | Rejected or handled strictly per contract |
| Text split across network chunks | Incremental decoder reassembles characters without replacement chars |
| Single record exceeding size limit | Source/record error reported without unbounded allocation |
| Non-UTF-8 bytes declared as UTF-8 | Does not silently guess the encoding |

### 6.2. Testing the parser and validator

| Case | Expected outcome |
| --- | --- |
| Exact six columns | Creates `RawSale` with accurate `lineNo` |
| Too few or too many columns | `COLUMN_COUNT`, does not enter compute |
| Blank `sku` | `MISSING_SKU` |
| `quantity=0` | `INVALID_QUANTITY` |
| `quantity="abc"` | `INVALID_QUANTITY_FORMAT` |
| `unitPriceVnd="-1"` | `INVALID_PRICE` |
| Price × quantity exceeds `long` | `AMOUNT_OVERFLOW` |
| Malformed `occurredAt` | `INVALID_TIME` |
| Two records with identical `eventId`/payload | One accepted, one duplicate |
| Two records with same `eventId` but differing payload | One accepted, one conflict per contract |

### 6.3. Testing the computation stage

For the three valid events in the dataset, the invariants hold:

\[
7=3_{\text{accepted}}+1_{\text{duplicate}}+3_{\text{rejected}}
\]

and:

\[
45000=10000+20000+15000
=25000_{\text{PEN}}+20000_{\text{BOOK}}
\]

Never drop invalid data and claim that **all source transactions have been reflected**. Pipeline results are accurate only **within the scope of accepted events** and must publish pending/exception counts.

In broader testing, include **empty datasets**, very large records, day-boundary timestamps, duplicate keys across batches, changing reference data, sink failures after commit, and mid-run restarts.

### 6.4. Property-based and reproducibility tests

- **Identical input bytes + identical schema/version + identical config** ⇒ identical parse/validate output.
- **Reordering independent events** ⇒ final total unchanged when computation is commutative and deduplication is correct.
- **Inserting an exact replay record** ⇒ revenue unchanged, duplicate metric increments.
- **Inserting an out-of-contract record** ⇒ accepted count and total unchanged, error count increments.
- **Rerunning the same batch** ⇒ sink writes with proper versioning/idempotency, without double-counting revenue.

These are **invariants to verify**, not built-in guarantees of the Java Stream API.

## 7. Designing Boundaries for Batch, Streaming, and Distributed Processing

### 7.1. Batch

For bounded batches, reading, decoding, parsing, and validation can be separate stages producing typed intermediate lists (`List<RawSale>`/`List<Sale>`) or versioned intermediate files:

- Record **batchId**, source snapshot, schema, and charset.
- Track bytes/records read, decode/parse/validate successes, and error counts by reason.
- Define a **fail whole batch** or **per-record quarantine** policy.
- If intermediate files exist, attach checksums/versions so computation consumes only verified input.
- On rerun, aggregate outputs and sink state must be reproducible without doubling side effects.

**Trade-off:** Materializing multiple `List`s improves observability at the cost of RAM. For large datasets, use iterators/lazy streams, bounded chunks/batches, or disk-backed intermediate formats; even with optimizations, **responsibility and error boundaries** must still exist.

### 7.2. Streaming

For continuously arriving events:

~~~mermaid
flowchart LR
    A["Broker / network bytes"] --> B["Framing + decoder"]
    B --> C["Parser + schema validation"]
    C --> D["Valid typed record"]
    D --> E["Dedup / event-time window"]
    E --> F["Join + aggregate + sink"]
    C -->|Contract violation| Q["Dead-letter / quarantine"]
    B -->|Message error| Q
    F -->|Retry| R["State / checkpoint"]
~~~

Additional requirements here include:

1. **Proper framing across chunks/messages.** Never equate a single socket read with one complete event.
2. **Rate control:** if decode/parse outpaces compute, inter-stage queues grow; if compute lags, apply **backpressure** to the source or bounded durable buffers.
3. **Freshness and time:** `eventTime` is trustworthy only after validation; only then can it drive windows, watermarks, and allowed lateness. Never place events into windows using unparsed time strings.
4. **Classified errors:** a structural error in one message need not halt the consumer permanently; route it via policy and a dedicated channel.
5. **Recovery:** checkpoints/offsets, deduplication state, and sink writes must align so retries do not inflate metrics.

**Note:** If decoding fails at the frame/message level, an `eventId` may not yet be available; use **topic/partition/offset, file path, byte range, or transport message ID** for traceability.

### 7.3. Distributed

In distributed systems, each worker may decode and parse a subset of data. In that setting:

| Concern | Design requirement |
| --- | --- |
| **Schema/version** | All workers run compatible contracts/versions |
| **Charset and time zone** | Never depend on host OS defaults |
| **Partition keys** | Normalize keys before partitioning by business key |
| **Dedup** | Idempotency scope must hold across workers and restarts |
| **Join** | Reference data requires consistent versioning/effective-time conditions |
| **Aggregation** | Identical merge formulas and overflow policies |
| **Reconciliation** | Aggregate accepted/rejected/duplicate metrics across partitions without double-counting |
| **Buffers and load** | Manage pressure between stages to prevent OOM on hot nodes |

Parallelizing the parse stage does not automatically ensure accurate aggregates. For instance, two workers receiving replayed copies of the same `eventId` can **each count it once** unless a consistent deduplication strategy is in place.

## 8. Performance: Separating Responsibilities Does Not Mean Writing Multiple Times

Separating **logic** and **responsibilities** does not force every stage to materialize files or copy entire datasets. An architecture can:

- Use an `Iterator` or streaming pipeline with **clear parse/validate boundaries in code**, passing valid `Sale` objects into computation.
- Use small batches to amortize I/O overhead while avoiding full-source retention in RAM.
- Maintain separate error collections and counters without materializing every intermediate record.
- Deliberately fuse certain `map`/`filter` steps once contracts are clear, without losing error classification.

An optimization must never alter semantics:

| Change | Potential benefit | Risk if uncontrolled |
| --- | --- | --- |
| Chunked decode/parse | Bounds memory | Splitting multi-byte chars or records, wrong boundaries |
| Parallelize parser | Higher CPU-bound throughput | Reordering, harder position tracking, contention |
| Fuse parse and validate in one operator | Fewer intermediate objects | Harder to separate encoding, structural, and business errors |
| Cache join lookups | Less I/O | Stale reference data |
| Early filtering | Less data entering compute | Lost audit trail for filtered records if unrecorded |
| Retry from offset | Recovery after failure | Double-counting if state/sink is not idempotent |

**How to evaluate:** measure accuracy/reconciliation alongside throughput, p95/p99 latency, CPU, heap, GC, network/disk I/O, and per-stage error counts. Never trade away contract validation for higher throughput.

## 9. Common Design Mistakes

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Relying on OS default charset | Data corruption on different hosts | Specify charset explicitly from contract |
| `new String(bytes)` ignoring replacement chars | Data loss or altered keys | Strict decoder or approved replacement policy |
| `split(",")` for all CSVs | Broken columns on quotes or embedded commas | Parser matching full CSV grammar |
| `Long.parseLong` inside `mapToLong` without isolating errors | One bad row kills the batch or gets silently skipped depending on catch | Validate/convert with reason codes |
| Defaulting empty strings to 0 | Wrong business figures | Distinguish null/missing/zero per contract |
| Using raw `String` as group key | `" pen "` and `PEN` split into separate groups | Normalize keys per approved rules |
| Deduplicating after summing revenue | Revenue double-counted | Deduplicate before aggregation, enforce idempotency |
| Dropping unparseable rows without counting | Impossible to reconcile | Quarantine and save source/offset/reason |
| Changing schema without bumping version or notifying downstream | Parser misreads fields | Schema versioning + compatibility tests |
| Parsing timestamps with default time zone | Wrong time windows | Explicit `Instant`/offset, never guess timezone |
| Passing `RawSale` directly into compute | Every stage re-interprets types/formats | Pass only validated typed records |
| Treating Java `Stream` as an event streaming engine | No built-in checkpoints/backpressure/state | Design proper streaming runtime where needed |

## 10. Self-Check Exercises

### Questions

1. In the revenue pipeline, at which step is `"5000"` converted to `long 5000`? Which step owns multiplying `quantity × unitPriceVnd`?
2. Why might `new String(bytes, UTF_8)` be unsuitable when verifying exact `eventId` values from bytes?
3. A CSV contains `"E-01,\"Blue, Pen\",2"`. Why is `split(",")` insufficient? What tool is needed?
4. Should `" pen "` and `"PEN"` be merged under the same SKU? Who decides that rule?
5. A record has `quantity="abc"` and a valid timestamp. What is the expected behavior of a properly bounded pipeline?
6. An event parses and validates cleanly, then the broker replays it after a restart. Why is a good decoder alone insufficient to guarantee accurate revenue?
7. In the example batch, 7 source records yield 3 accepted, 1 duplicate, and 3 rejected. If the system reports accepted=3, duplicate=1, rejected=2, what must be done?
8. When streaming over a socket, a UTF-8 character is split across two chunks. What can happen if each chunk is decoded independently?
9. If the source switches from whole VND to another unit while keeping the field name `unitPriceVnd`, which step must catch or block miscalculation?
10. Why does separating decoding from computation not require holding two full copies of the entire dataset in RAM?

### Suggested Answers

1. Converting `"5000"` to `long` belongs to **validate/convert**; multiplying money belongs to **compute** after contract verification.
2. The default byte-to-`String` conversion can replace malformed byte sequences with replacement characters; a **strict decoder** surfaces the error instead of silently altering IDs.
3. A comma inside a quoted field is **data**, not a column delimiter. You need a **CSV parser supporting quotes and the agreed grammar**.
4. Only merge if the **business contract** permits trimming whitespace and case-insensitive normalization; never decide arbitrarily by coding habit.
5. Report **INVALID_QUANTITY_FORMAT**, record the error/source, and **exclude** that row from revenue computation.
6. A decoder only determines content; **deduplication/idempotency** is needed to stop the same event from contributing twice, including across retries and restarts.
7. **Reconciliation failed** because 3+1+2=6; one record is unaccounted for. Investigate and trace before declaring results complete.
8. It may be rejected or produce spurious replacement characters if the decoder does not maintain state across chunks. Use an incremental decoder and proper framing.
9. Schema/version contracts and **currency-unit semantic validation** must block or reroute the new data; the summation step must never guess.
10. You can use iterators, controlled streams, small batches, or lazy pipelines. What is needed is **clear logical and error boundaries**, not materializing every intermediate dataset.

## Key Takeaways

- **Decode** turns encoded bytes into readable representation; **parse** extracts structure; **validate/convert** builds strongly-typed records under explicit rules; **compute** runs business logic on accepted data.
- Separate boundaries to **report errors at the right layer**, preserve record lineage, and prevent silent defaults from corrupting metrics.
- Invalid records must have a **dedicated handling path and reconciliation metrics**, never silently disappearing from the dataset.
- Valid events can still be **duplicated, late, or out-of-order**; deduplication, state, time, and sink rules are needed alongside decoding.
- **Java Collections and the Stream API** support filtering, transforming, grouping, joining, and aggregating typed records; they do not automatically become a streaming runtime with checkpoints, backpressure, or distributed execution.
- Across **batch, streaming, and distributed processing**, responsibility boundaries remain intact, while chunked reading, durable state, retries, watermarks, load control, and end-to-end verification must be added as appropriate.

For **DATA_PROCESSING**, separating data decoding from computation makes pipelines **understandable, testable, and repairable**: raw input is interpreted once against a contract; **normalization, filtering, transformation, joining, grouping, and aggregation** consume only qualified records, while all unqualified cases are captured for policy-driven handling.
