# Splitting and Joining Strings by Verifiable Rules

> **Chapter:** Data Transformation  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines using normalization, filtering, transformation, grouping, joining, and aggregation, combining Java Collections and the Stream API; distinguish batch, streaming, and distributed processing and manage state, time windows, backpressure, errors, and output verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Clearly specify **input formats, field structures, and split/join rules** before using `split`, `join`, or regular expressions.
2. Explain the difference between **literal character** delimiters and **regular expressions**, especially trailing empty fields and delimiters appearing inside field values.
3. Write a Java 17 stage that converts string records into typed records while checking column count, values, order, whitespace, and error codes.
4. Combine fields losslessly using quote/escape formats or length-prefix encoding; distinguish string joining from **key-based dataset joins**.
5. Verify properties such as `decode(encode(fields)) == fields`, `parse(serialize(record)) == record`, and record count reconciliation.
6. Integrate splitting and joining into pipelines using Java Collections and the Stream API while controlling memory, errors, and consistency across batch, streaming, and distributed execution.

## 2. String Splitting and Joining Are Part of the Data Contract

A source emits a line:

```text
evt-01|c-01|PAID|120000
```

We might guess the four fields are `eventId`, `customerId`, `status`, and `amountVnd`. Without a contract, however, several questions remain unanswered: is `|` a literal delimiter or a regex character? Can `|` appear inside `customerId`? Are trailing empty fields preserved? Are `paid` and `PAID` equivalent? If five columns appear, should the extra column be dropped or treated as an error?

For `DATA_PROCESSING`, splitting and joining must produce **trustworthy records** so downstream filtering, transformation, grouping, joining, and aggregation steps do not have to guess string structure.

```mermaid
flowchart LR
    A[(Source: line / message)] --> B["Split fields by format"]
    B --> C{"Validate structure"}
    C -->|Valid| D["Normalize and convert types"]
    D --> E["Filter / map / group / join / aggregate"]
    E --> F["Join / serialize per output standard"]
    F --> G[(Result sink)]
    C -->|Invalid| X[(Quarantine + error code)]
    D -->|Invalid| X
```

Three concepts must be distinguished:

| Operation | Input → Output | Example |
|---|---|---|
| **Split / tokenize** | One string → multiple fields | `"a|b|c"` → `["a","b","c"]` |
| **String join / serialize** | Multiple fields → one string | `["a","b","c"]` → `"a|b|c"` |
| **Data join (by key)** | Two record sets → combined records | `orders` combined with `customers` via `customerId` |

`String.join` does not perform a relational join, just as `String.split` is not a general CSV/JSON parser.

## 3. Declare the Split/Join Contract Before Coding

A contract can be described at both the field level and the whole-record level:

| Item | Rule in the Order Example |
|---|---|
| Encoding | UTF-8 when reading/writing files |
| One record | One physical line; newlines inside fields are disallowed |
| Delimiter | Literal `|` character |
| Column count and order | Exactly 4: `eventId`, `customerId`, `status`, `amountVnd` |
| Delimiter inside fields | Disallowed in this simple format |
| Empty fields | Rejected for all 4 columns |
| `eventId` | Pattern `evt-[0-9]{2}`; preserved as text identifier |
| `customerId` | Leading/trailing whitespace permitted and stripped with `strip()`; must then match `c-[0-9]{2}` |
| `status` | Strip outer whitespace, uppercase with `Locale.ROOT`, accept only `PAID`, `PENDING`, `FAILED` |
| `amountVnd` | ASCII digits only, no grouping separators or decimals; up to 18 digits, no leading zeros except `0` |
| Structural and value errors | Record error code and line position; never drop extra columns or substitute default values |
| Output | Normalized values in original column order |

The patterns and limits above are **conventions of this lesson**, not defaults for all datasets. Real orders with more digits, negative amounts for refunds, or fields containing `|` require a different contract.

**Key point:** splitting strings is a syntactic step. Validating structure and semantics comes next. `"evt-01|c-01|PAID|abc"` still has four columns, yet the amount is invalid.

## 4. Using `String.split` Correctly: Regex, Limit, and Empty Fields

In Java, `String.split(String regex)` accepts a **regular expression**. Thus `"|"` is not interpreted as a literal `|` in regex: it is the alternation operator. Likewise, `.` is a special metacharacter matching almost any character.

Two ways to split by a literal `|` character:

```java
String line = "evt-01|c-01|PAID|120000";

// Escape | in regex, then escape \ in the Java string literal.
String[] a = line.split("\\|", -1);

// Or use Pattern.quote when the delimiter is held in a variable.
String delimiter = "|";
String[] b = line.split(Pattern.quote(delimiter), -1);
```

This snippet requires `import java.util.regex.Pattern;` when using `Pattern.quote`. Never concatenate a delimiter from configuration directly into a regex if the contract requires a **literal character**.

### Role of `limit`

```java
String raw = "a|b|";

System.out.println(Arrays.toString(raw.split("\\|")));
// [a, b]             (default limit 0: drops trailing empty fields)

System.out.println(Arrays.toString(raw.split("\\|", -1)));
// [a, b, ]           (keeps trailing empty fields)

System.out.println(Arrays.toString("a|b|c|d".split("\\|", 3)));
// [a, b, c|d]        (at most 3 parts; the last retains the remainder)
```

This snippet requires `import java.util.Arrays;`. When checking **exact column count**, `split(regex, -1)` is usually the right choice because it does not discard trailing empty columns.

| Input | `split("\\|", -1)` | Consequence if Exactly 4 Columns Are Required |
|---|---|---|
| `evt-01|c-01|PAID|120000` | 4 parts | Structurally valid |
| `evt-01|c-01|PAID|` | 4 parts, last is empty | Column count valid, but `amountVnd` fails |
| `evt-01|c-01|PAID` | 3 parts | Missing column |
| `evt-01|c-01|PAID|120000|extra` | 5 parts | Extra column |
| `|c-01|PAID|120000` | 4 parts, first is empty | `eventId` fails |

Correct column count **does not mean** all values are valid. Conversely, splitting with `limit = 4` fails to detect a fifth column because the remainder gets folded into the last field. Use a positive limit only when the contract genuinely defines "the rest of the line" as a free-form trailing field.

### Multi-Character Delimiters and Whitespace

For a literal multi-character delimiter `"||"`, use `Pattern.quote("||")`. If data is separated by whitespace under a rule of "one or more whitespace characters," regex `"\\s+"` works, but that is a **different contract**: it preserves neither exact whitespace counts nor empty fields. For uncertain input formats, never replace `split("\\|", -1)` with `split("\\s+")` merely to avoid parse errors.

## 5. `String.join`: Preserves Order, Not Enough to Guarantee Safe Re-Splitting

To emit a normalized record when all fields are forbidden from containing the delimiter:

```java
String encoded = String.join("|", "evt-01", "c-01", "PAID", "120000");
// evt-01|c-01|PAID|120000
```

However, `String.join` does not validate column counts, enums, amounts, or delimiters inside fields. Specifically, it **provides no escaping mechanism**.

```java
String left  = String.join("|", "A|B", "C");
String right = String.join("|", "A", "B|C");

System.out.println(left.equals(right)); // true: both are "A|B|C"
```

Two distinct field tuples produce the exact same output string. If that string is used as an aggregation key, record identifier, or join key, **key collisions** and corrupt results can occur. You must either:

- Forbid delimiters inside fields and validate that invariant before joining; **or**
- Use a format with explicit quote/escape rules, length prefixes, or structured serialization such as JSON/Avro/Protobuf per system contract.

Each option has different compatibility tradeoffs. Never invent ad-hoc rules like "replace `|` with space" because that destroys original data. For identifiers, lossy transformations introduce subtle lineage bugs.

## 6. Complete Java 17 Example: Split, Validate, Normalize, and Re-Join

Sample data:

```text
evt-01| c-01 |PAID|120000
evt-02|c-02|PENDING|50000
evt-03|c-01|PAID|30000
evt-04|c-04|PAID|
evt-05|c-05|PAID|100|EXTRA
```

Under the contract in Section 3, the first three lines are valid; line 4 has an empty `amountVnd`, and line 5 has an extra column. Line 1 normalizes `customerId` from `" c-01 "` to `"c-01"`.

The program below can be saved as `StringTransformExample.java` and run on Java 17. For illustration, inputs sit in a small `List`; large pipelines should stream lines/chunks from the actual source and write accepted/rejected records to appropriate sinks.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public class StringTransformExample {
    enum Status { PAID, PENDING, FAILED }

    record Event(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    record RowError(int rowNumber, String reasonCode) {}

    static final class BadRow extends IllegalArgumentException {
        BadRow(String reasonCode) {
            super(reasonCode);
        }
    }

    private static final String DELIMITER_REGEX = Pattern.quote("|");

    static Event parse(String line) {
        if (line == null) {
            throw new BadRow("NULL_ROW");
        }
        String[] columns = line.split(DELIMITER_REGEX, -1);
        if (columns.length != 4) {
            throw new BadRow("COLUMN_COUNT");
        }

        String eventId = columns[0];
        if (!eventId.matches("evt-[0-9]{2}")) {
            throw new BadRow("EVENT_ID_FORMAT");
        }

        // Contract allows strip() only on customerId.
        String customerId = columns[1].strip();
        if (!customerId.matches("c-[0-9]{2}")) {
            throw new BadRow("CUSTOMER_ID_FORMAT");
        }

        String normalizedStatus = columns[2]
            .strip().toUpperCase(Locale.ROOT);
        Status status;
        try {
            status = Status.valueOf(normalizedStatus);
        } catch (IllegalArgumentException ex) {
            throw new BadRow("STATUS_VALUE");
        }

        String amountText = columns[3];
        // 0 or positive integer <= 18 digits, no leading zeros.
        if (!amountText.matches("(?:0|[1-9][0-9]{0,17})")) {
            throw new BadRow("AMOUNT_FORMAT");
        }
        BigDecimal amount = new BigDecimal(amountText);
        return new Event(eventId, customerId, status, amount);
    }

    static String serialize(Event event) {
        Objects.requireNonNull(event, "event");
        String encoded = String.join("|",
            Objects.requireNonNull(event.eventId()),
            Objects.requireNonNull(event.customerId()),
            Objects.requireNonNull(event.status()).name(),
            Objects.requireNonNull(event.amountVnd()).toPlainString()
        );

        // Reject manually constructed Event values outside the contract.
        if (!parse(encoded).equals(event)) {
            throw new IllegalArgumentException("NOT_CANONICAL_EVENT");
        }
        return encoded;
    }

    public static void main(String[] args) {
        List<String> source = List.of(
            "evt-01| c-01 |PAID|120000",
            "evt-02|c-02|PENDING|50000",
            "evt-03|c-01|PAID|30000",
            "evt-04|c-04|PAID|",
            "evt-05|c-05|PAID|100|EXTRA"
        );

        List<Event> accepted = new ArrayList<>();
        List<RowError> rejected = new ArrayList<>();
        for (int i = 0; i < source.size(); i++) {
            try {
                accepted.add(parse(source.get(i)));
            } catch (BadRow ex) {
                rejected.add(new RowError(i + 1, ex.getMessage()));
            }
        }

        BigDecimal paidTotal = accepted.stream()
            .filter(e -> e.status() == Status.PAID)
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Serialize only records already normalized per contract.
        List<String> canonicalLines = accepted.stream()
            .map(StringTransformExample::serialize)
            .toList();
        for (int i = 0; i < accepted.size(); i++) {
            if (!parse(canonicalLines.get(i)).equals(accepted.get(i))) {
                throw new AssertionError("ROUND_TRIP_FAILURE");
            }
        }

        System.out.println("Accepted=" + accepted.size());
        System.out.println("Rejected=" + rejected.size());
        System.out.println("Paid total VND=" + paidTotal.toPlainString());
        System.out.println("First canonical=" + canonicalLines.get(0));
        rejected.forEach(e -> System.out.println(
            "row=" + e.rowNumber() + " reason=" + e.reasonCode()
        ));
    }
}
```

Expected output:

```text
Accepted=3
Rejected=2
Paid total VND=150000
First canonical=evt-01|c-01|PAID|120000
row=4 reason=AMOUNT_FORMAT
row=5 reason=COLUMN_COUNT
```

The example intentionally distinguishes **structural validation** (`COLUMN_COUNT`), **field-level validation** (`AMOUNT_FORMAT`, `STATUS_VALUE`), and **business filtering** (`status == PAID`). The `PENDING` row is valid; it simply does not contribute to paid revenue.

In the example, `parse(serialize(event))` must return the exact `event`; meanwhile, `serialize(parse(raw))` may differ from `raw` because normalization strips whitespace around `customerId`. Both directions must be evaluated independently.

## 7. When Fields Can Contain the Delimiter: Designing an Unambiguous Protocol

Suppose a customer name contains `|`: `"An|Bình"`. A simply joined line lacks enough information to distinguish column delimiters from field content. Three common approaches exist:

1. **Quote/escape** using a fully specified standard. For example, CSV formatting defines how commas, double quotes, and newlines are quoted; both writer and reader must implement the exact same convention.
2. **Length prefix:** write each field's length before its content so the reader knows precisely how many characters/bytes to consume.
3. **Structured formats:** serialize fields with JSON, Avro, Protobuf, or another schema-managed format.

### Length-Prefixed Encoding Example

To demonstrate avoiding ambiguity without building a CSV parser, the following convention encodes **a list with a known field count**:

```text
<length>:<field><length>:<field>...
```

`length` here counts **Java String UTF-16 code units**, i.e., `String.length()`, rather than UTF-8 bytes or visible grapheme clusters. This protocol works for Java ↔ Java exchanges using the same unit convention. When exchanging with other systems or over byte streams, agree on byte counting and encoding, and build an explicit byte-level decoder.

For example, three fields `["a|b", "", "x:y"]` encode as `"3:a|b0:3:x:y"`. Embedded `|` and `:` characters inside values are recovered intact.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class LengthPrefixCodec {
    static String encode(List<String> fields) {
        StringBuilder out = new StringBuilder();
        for (String field : fields) {
            Objects.requireNonNull(field, "field");
            out.append(field.length()).append(':').append(field);
        }
        return out.toString();
    }

    static List<String> decode(String encoded, int expectedFields) {
        if (encoded == null || expectedFields < 0 || expectedFields > 100) {
            throw new IllegalArgumentException("INVALID_INPUT");
        }

        List<String> result = new ArrayList<>();
        int offset = 0;
        for (int i = 0; i < expectedFields; i++) {
            int colon = encoded.indexOf(':', offset);
            if (colon < 0) {
                throw new IllegalArgumentException("MISSING_LENGTH");
            }
            String lengthText = encoded.substring(offset, colon);
            if (!lengthText.matches("(?:0|[1-9][0-9]*)")) {
                throw new IllegalArgumentException("INVALID_LENGTH");
            }

            final int length;
            try {
                length = Integer.parseInt(lengthText);
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException("LENGTH_OVERFLOW", ex);
            }

            int begin = colon + 1;
            if (length > encoded.length() - begin) {
                throw new IllegalArgumentException("TRUNCATED_FIELD");
            }
            result.add(encoded.substring(begin, begin + length));
            offset = begin + length;
        }

        if (offset != encoded.length()) {
            throw new IllegalArgumentException("TRAILING_DATA");
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<String> original = List.of("a|b", "", "x:y");
        String wire = encode(original);
        System.out.println(wire); // 3:a|b0:3:x:y
        System.out.println(decode(wire, 3).equals(original)); // true
    }
}
```

The decoder rejects malformed lengths, `int` overflow, truncated fields, and trailing data. It takes `expectedFields` from the schema rather than guessing field counts; the limit of 100 illustrates input bounding. Production codecs should add **total message size** limits, per-field length caps, protocol versioning, and cross-platform Unicode rules.

This length-prefixed format is purely a **codec design exercise**. When systems already speak CSV, JSON, or standard wire formats, use compliant parser/serializer libraries and test compatibility with the producer.

## 8. Why `split(",")` Is Not a CSV Parser

Consider this CSV row:

```text
orderId,customerName,note
o-01,"An, Bình","Deliver before 9:00"
```

Calling `split(",", -1)` breaks `"An, Bình"` into two columns because the comma inside quotes is field data. In quoted CSV, a field can even contain newlines; therefore "one physical line = one record" does not always hold either.

A CSV parser adhering to source conventions must handle:

- Column delimiter and quote character.
- Escaping quotes inside fields, such as doubled quotes (`""`) in standard CSV.
- Embedded newlines inside quoted fields.
- Encoding, BOM, headers, column count, and malformed-row policy.
- Rules on preserving versus normalizing whitespace.

For full CSV files, use a configured CSV parser with schema validation; `String.split` applies only when the contract guarantees flat unescaped/unquoted text. For JSON, never split on commas or colons because values can nest and contain escaped characters; use a structural JSON parser.

## 9. Whitespace, Unicode, and Irreversible Changes

String normalization directly impacts data recoverability:

| Transformation | Property | Note |
|---|---|---|
| `strip()` | Removes leading/trailing whitespace per Java rules | Original whitespace count cannot be recovered unless stored |
| `trim()` | Removes leading/trailing characters using Java's legacy code threshold | Differs from `strip()` on some Unicode whitespace characters |
| `toUpperCase(Locale.ROOT)` | Locale-independent uppercasing | Not always a 1-to-1 reversible mapping in all languages |
| `Normalizer.normalize(text, Form.NFC)` | Canonical Unicode normalization | Must be specified when matching keys across heterogeneous sources |
| `replaceAll(regex, replacement)` | Regex replacement | May unintentionally modify multiple substrings |
| `replace(old, new)` | Literal substring replacement | Does not automatically guarantee reversibility |

When a customer code is an identifier, specify explicitly whether stripping whitespace, changing case, or Unicode normalization is allowed. For example, `"abc"` and `"ABC"` may denote two distinct entities in one system and the same entity in another. Accidental key normalization breaks joins and reconciliation.

Java's `String.length()` measures UTF-16 code units, not user-perceived characters. One emoji can occupy two UTF-16 code units; a character with combining diacritics can span multiple code points. Never `substring` based on "visible character count" unless the protocol explicitly defines counting semantics.

## 10. Verification Rules: From Examples to Invariants

Testing a few sample rows is not enough. Define **invariants** (properties) that must always hold across valid datasets.

| Invariant | Meaning | How to Test |
|---|---|---|
| `decode(encode(fields)) = fields` | Joining then splitting is lossless | Empty fields, fields containing delimiters, Unicode, quotes |
| `parse(serialize(event)) = event` | Canonical record round-trips without changing meaning | All statuses, zero and boundary amounts |
| `recordsRead = accepted + rejected` | No record is silently dropped during parsing | Missing, extra, null, or malformed fields |
| Same input + same rule version → same output | Deterministic conversion | Multiple reruns, reordered record batches |
| Trailing/extra data rejected | No silently ignored trailing columns or bytes | Append a 5th column, append trailing bytes |
| Single canonical output representation | Normalized records serialize deterministically | Whitespace, letter case, leading zeros |

**One direction does not imply the reverse.** `parse(serialize(record)) = record` can hold while `serialize(parse(raw)) != raw` because `strip()` or uppercasing removed raw formatting. For a length-prefixed codec with a single canonical form, you can also assert `encode(decode(canonical)) = canonical`. When exact raw bytes are needed for auditing, retain the raw record or an immutable reference separately.

### Minimal Test Matrix

| Case | Data | Expectation |
|---|---|---|
| Exact four columns | `evt-01|c-01|PAID|120000` | Parses successfully |
| Empty trailing column | `evt-01|c-01|PAID|` | `AMOUNT_FORMAT` |
| Missing column | `evt-01|PAID|120000` | `COLUMN_COUNT` |
| Extra column | `evt-01|c-01|PAID|120000|x` | `COLUMN_COUNT` |
| Unknown status | `evt-01|c-01|UNKNOWN|120000` | `STATUS_VALUE` |
| Grouped amount | `evt-01|c-01|PAID|1.000` | `AMOUNT_FORMAT` per contract |
| Empty customer ID | `evt-01||PAID|120000` | `CUSTOMER_ID_FORMAT` |
| Field containing delimiter | `["A|B","C"]` | Length-prefix codec recovers cleanly; naive join fails |
| Unicode strings | `["cà phê","😀",""]` | Length-prefix codec round-trips under UTF-16 semantics |
| Swapped fields | Swap `status` and `amountVnd` | Rejected or caught by validation |
| Oversized field | String exceeding allowed bound | Rejected early; prevents unbounded memory growth |

For systematic testing, generate valid tuples of varied lengths and special characters to verify round-trips. Then perform **data mutation testing**: delete delimiters, insert delimiters, alter lengths, truncate strings, and mutate enums; tests must catch every contract violation.

## 11. Placing String Split/Join in Java Collections and Stream API Pipelines

In a data pipeline, `split` belongs inside the `map` step from raw records to typed records. Once valid objects exist, downstream business logic can use `filter`, `map`, `groupingBy`, or `reduce`:

```java
// accepted is List<Event> after parse/validate from the previous example.
Map<String, BigDecimal> paidByCustomer = accepted.stream()
    .filter(event -> event.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Event::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Event::amountVnd,
            BigDecimal::add
        )
    ));
```

This snippet requires `import java.util.Map;` and `import java.util.stream.Collectors;`, within scope of the example's `Event` and `Status` types.

**Only serialize/join strings at serialization or presentation boundaries.** For instance, to compute revenue by `customerId`, use the normalized `customerId` string key rather than building a composite string `customerId + "|" + day` without an escaping contract. For multi-part keys, a `record` holding typed fields is much clearer:

```java
record RevenueKey(String customerId, LocalDate businessDate) {}
// Map<RevenueKey, BigDecimal> keeps both key parts strongly typed.
```

Manually concatenating keys into a `String` risks delimiter collisions and loses the date type; restrict string serialization to sink boundaries where a consistent codec is established.

**Normalize before joining two tables:** if `orders.customerId` is `" C-01 "` and `customers.id` is `"c-01"`, establish a contract to unify key representation before joining. Never normalize only one side or apply `toLowerCase` arbitrarily, which can merge distinct identifiers.

## 12. Batch, Streaming, and Distributed Processing: Same Rules, Different Execution

| Environment | How Split/Join Applies | What Must Be Managed |
|---|---|---|
| **Batch** | Read bounded files line-by-line/chunk-by-chunk, parse records, write output | Schema version, per-job error counts, file/partition replay, end-of-batch error handling |
| **Streaming** | Parse each event or micro-batch, write continuously to sink | Bad data must not stall a partition indefinitely; checkpoints, backpressure, latency |
| **Distributed** | Workers parse independent partitions, serialize across stages | Identical charset, contract, and rule version; collision-free partition keys |

At scale, do not buffer all raw lines in memory just to call `split`. Stream lines via `BufferedReader` or `Files.lines` in `try-with-resources`, turn each line into a valid/error result, and forward downstream. Note that `collect(toList())` or `groupingBy` can still grow memory with record/key counts; streaming the reader alone does not bound downstream state size.

In unbounded streams, bound queue capacity, write batch sizes, and pending error buffers. When the sink slows down, apply **backpressure** or throttle reading. Storing every error record in an in-memory `List` still leaks memory even if the parser processes one line at a time.

**State and time windows:** string split/join itself is typically stateless, yet the fields it produces often key windowed aggregations. Parse timestamps and time zones before building window keys. Malformed `eventTime` values need an explicit error policy—never fall back to `now()`, which places events into the wrong window.

**Recovery:** if a job crashes after writing to the sink but before committing a checkpoint, the same line may be parsed and serialized again. Outputs must be deterministic and sink writes/idempotency keys consistent; exactly-once semantics cannot be inferred solely because `split` and `join` are deterministic functions.

## 13. Observability, Error Handling, and Data Safety

Track metrics broken down by source, schema version, and runtime:

| Metric | Meaning |
|---|---|
| `records_read` | Records entering the split stage |
| `records_accepted` / `records_rejected` | Records passing or failing contract validation |
| `column_count_errors` | Records with missing or extra columns |
| `invalid_field_errors` | Records with invalid values or out-of-domain fields |
| `serialization_failures` | Typed records that fail serialization to the output contract |
| `record_size_bytes` and field lengths | Detects oversized payloads |
| `stage_latency`, `queue_depth`, `retry_count` | Tracks throughput and congestion |

Error records should include `sourceId`, file/line position or partition/offset, `schemaVersion`, `errorCode`, and a safe reference to the source input. Never log raw personal data directly; if raw inputs must be retained for replay, enforce proper access controls and retention policies.

**Bound untrusted inputs:** before splitting or parsing, cap message size, column count, field length, and regex complexity. Never construct dynamic regexes from untrusted input. For complex formats, use parsers that report precise errors and support early abort on resource limits.

When ingesting multiple sources, do not silently share one rule across incompatible formats. A source sending quoted CSV and another sending unescaped `|` need separate adapters, both mapping into a unified normalized `Event` type for downstream business stages.

## 14. Process for Designing a New Split or Join Step

1. **Define the goal:** parse input records, extract fields, build keys, or serialize for a sink.
2. **Document the format contract:** encoding, column count, order, literal vs. regex delimiter, quote/escape, empty fields, length limits.
3. **Decide normalization depth:** whether to `strip`, Unicode-normalize, or change case; protect keys and meaningful values.
4. **Choose parser/serializer:** `split` for strict simple contracts; compliant parsers when quotes, escapes, nested fields, or embedded newlines exist.
5. **Separate structural checks from business rules:** column count, types, value domains, enums; invalid records receive clear error codes.
6. **Verify round-trip properties:** encode → decode preserves valid fields; parse → serialize yields canonical form; test special characters, empties, large lengths, and trailing data.
7. **Integrate into the pipeline:** configure valid/error sinks, bound memory/backpressure, coordinate checkpoints, and ensure idempotency on rerun.

Minimum design deliverables include a schema table, valid/invalid record examples, error codes, normalization rules, and round-trip tests. For keys or revenue data, add post-join and post-aggregation reconciliation checks.

## 15. Practice Exercises

**Exercise 1 — Analyzing `split`.** Predict the array length and final element when applying `split("\\|")`, `split("\\|", -1)`, and `split("\\|", 2)` to `"a|b|"`. Explain which choice is appropriate for checking that a record has exactly three columns.

**Exercise 2 — Preventing key collisions.** Prove that `["A|B", "C"]` and `["A", "B|C"]` yield the exact same string under `String.join("|", ...)`. Write a two-field `record` key or use `LengthPrefixCodec` to store and recover both unambiguously.

**Exercise 3 — Designing a CSV contract.** A `customerName` field may contain commas, double quotes, and newlines. List the quote/escape rules, required-column checks, encoding, and malformed-record handling that a CSV parser must support. Explain why `String.split(",")` cannot work.

**Exercise 4 — Extending the Java pipeline.** Starting from `StringTransformExample`, add an ISO-8601 `eventTime` field with offset, parse it into `Instant`, group revenue by date in `Asia/Ho_Chi_Minh`, and handle late-arriving events under a declared policy. Verify all workers use the same time zone and parser version.

**Exercise 5 — Integrity testing.** Construct a field list containing empty strings, `|`, `:`, emojis, Vietnamese diacritics, and long strings. Verify `decode(encode(fields))` equals `fields`. Then alter a length digit in the encoded string and confirm the decoder raises an error instead of returning truncated data.

### Key Takeaway

Safe string splitting and joining start with a **format contract**, followed by **structural and value validation**, and then **round-trip verification**. `String.split` and `String.join` suit simple, tightly bounded formats; whenever fields may contain delimiters, use an explicit codec or standard structured format. These practices preserve record semantics across Java Collections/Stream API stages, batch, streaming, and distributed execution.
