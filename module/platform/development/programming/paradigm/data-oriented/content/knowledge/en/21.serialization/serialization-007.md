# Partial Reading and Decoding Only Needed Fields

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **full eager reading**, **sequential streaming**, **incremental parsing**, and **selective decoding / projection**.
2. Explain why streaming a large document does not automatically decode only needed fields; conversely, projection does not automatically make input bounded-memory streaming.
3. Design data contracts, validation, resource limits, and buffer ownership when handling JSON, NDJSON, CSV, Protocol Buffers, or columnar formats.
4. Use Java's **Jackson streaming parser** to process tokens one by one, retain a small projection, and skip unused JSON structures with `skipChildren()`.
5. Contrast this with parsing an entire JSON document into an object tree, highlighting heap cost, GC, time-to-first-result, and simplicity trade-offs.
6. Build streaming pipelines with **bounded memory, backpressure, cancellation, error handling, checkpoints, and idempotency** without accidentally publishing unvalidated data.
7. Understand limits of partial decoding regarding **nested JSON structures, UTF-8 text split mid-character, unbounded records, repeated fields, schema evolution**, and untrusted inputs.
8. Distinguish **field projection** from **predicate pushdown, row-group pruning, column projection, and compression/decompression** in structured storage formats.
9. Test correctness and measure performance by workload: bytes read, data actually decoded, allocations, throughput, p95/p99, CPU, GC, and peak memory.

---

## 1. Problem: Only Three Fields Needed, Yet Records Have Hundreds

An analytics service ingests sales event records. Each record can contain substantial data:

```json
{
  "eventId": "evt-401",
  "type": "purchase",
  "country": "VN",
  "amountCents": 12500,
  "occurredAt": "2026-01-20T09:00:00Z",
  "customer": {
    "name": "Ví dụ",
    "email": "example@example.test",
    "preferences": ["a", "b", "c"]
  },
  "device": {
    "model": "phone",
    "diagnostics": {"samples": [11, 12, 13]}
  },
  "metadata": {
    "traceId": "a1",
    "tags": ["campaign", "mobile"]
  }
}
```

The business requirement is simply:

> Compute the **total amount** from events where `type="purchase"` and `country="VN"`, in **cents**.

The data required for this computation is:

- `type` to filter the event kind.
- `country` to filter the country.
- `amountCents` to sum matching events.

`customer`, `device`, `metadata`, and `eventId` do not need to be materialized into application objects for this calculation. Loading a huge JSON dataset into object trees and copying DTOs increases heap usage, allocations, and GC pressure without changing the answer.

This is the classic scenario for **“Partial Reading and Decoding Only Needed Fields”** in the **Serialization** chapter of **DATA_ORIENTED_PROGRAMMING**.

### 1.1. Connection to Data-Oriented Thinking

**Data-Oriented Programming (DOP)** asks: “What is the data contract, which inputs does the transformation need, which errors must be distinguished, and where does state mutate?”

**Data-Oriented Design (DOD)** asks further: “How many bytes is each record? Is memory local? Can we reduce object allocations, touch fewer bytes, and process contiguous elements?”

Both suggest:

1. Clarify the schema and which fields are **truly needed**.
2. Read in appropriate units instead of building a full object graph.
3. Keep transformations or accumulators pure with explicit contracts.
4. Enforce resource limits, correctness, and publication timing.
5. Optimize deeper only when a profiler identifies decoding as the bottleneck.

### 1.2. Assumptions You Must Never Make Implicitly

- “Skipping JSON fields” **does not mean** skipping reading their bytes.
- “Streaming” **does not mean** \(O(1)\) RAM when a single record or string can grow unboundedly.
- “Selecting three fields” **does not mean** those three fields always appear in a fixed order.
- “Not building objects” **does not mean** every parser allocates nothing.
- “Selecting needed fields” **does not replace** validation, authorization, schema checks, or protecting sensitive data.
- “An output is computed” **does not mean** the whole input was valid or transactions can commit immediately.

---

## 2. Four Responsibilities Frequently Conflated

A decoding pipeline typically involves these steps:

```mermaid
flowchart LR
  A["Byte source<br/>file/network/object storage"] --> B["I/O + decompress"]
  B --> C["UTF-8 / binary framing"]
  C --> D["Tokenize / parse structure"]
  D --> E["Select fields + validate"]
  E --> F["Build projection<br/>or update accumulator"]
  F --> G["Compute / publish"]
```

We must distinguish **which steps must run** from **whether a full object must be built per record**.

### 2.1. Full Eager Reading (*eager full read*)

Pseudo-code:

```text
bytes = readEntireFile()
document = parseJsonTree(bytes)
events = document["events"]

for each event:
    if event.type == purchase and event.country == VN:
        sum += event.amountCents
```

Simple, convenient for repeated lookups and random access. Yet it holds the input and/or object tree in memory across one or more stages, depending on the API.

### 2.2. Streaming Input

```text
open input stream
while data remains:
    receive next chunk / record
    process
    do not retain previous records
```

Typically reduces **memory holding the entire dataset**. However, a parser call may still materialize a full object for **each record**. If individual records are huge, memory can still spike.

### 2.3. Incremental Parsing

The parser maintains state across input fragments:

```text
chunk 1: {"type":"pur
chunk 2: chase","country":"VN","amountC
chunk 3: ents":12500}
```

The parser must recognize this as **one JSON string and one key split across chunks**, rather than treating each chunk as an independent JSON document.

Streaming byte reads and incremental parsing **are related but distinct**. One API accepts an `InputStream` and manages internal buffers; another expects callers to feed chunks along with parser state management.

### 2.4. Selective Decoding / Projection

We construct only:

```java
record PurchaseProjection(
    String type,
    String country,
    long amountCents
) {}
```

or **skip creating a record altogether**, updating an accumulator as relevant fields appear.

Projection decides **which data becomes domain values**. It does not necessarily reduce physical bytes read for sequential JSON: the parser still traverses skipped sections to locate the next record.

### 2.5. Comparison Table

| Strategy | Holds Full Dataset? | Builds Every Field? | Can Stop After One Record? | Random Access |
|---|---|---|---|---|
| Full read + JSON tree | Usually yes | Usually yes | No, already loaded all | Convenient |
| InputStream + parse each record as full object | Not necessarily | **Yes, per record** | Yes if record framing supports it | Unnatural |
| Streaming token parser + projection | No | **No** | Yes when record boundaries are known | Difficult |
| Columnar format + projected columns | Reader/batch dependent | Only requested columns if supported | Yes | Row groups/offsets/indexes can help |
| Lazy object/view | Cache/lifetime dependent | Decoded on demand | Dependent | Possible, needs lifetime management |

**Goal of this lesson:** combine **streaming** with **projection** to avoid holding the whole dataset and avoid materializing unused fields on the hot path.

## 3. Understand the Format Before Deciding to “Skip”

### 3.1. JSON Is Nested Structure, Not Fixed-Offset Byte Lists

To skip:

```json
"customer": {"name":"A", "preferences":[{"key":"x"}, {"key":"y"}]}
```

the parser must accurately track objects, arrays, strings, and escape sequences. Using `indexOf("}")` or regexes to find closing braces **is unsafe** because strings can contain escaped `}` characters or arbitrary nesting.

### 3.2. Length-Prefixed/Tagged Binary Can Skip Differently from JSON

In a structured binary format:

```text
[tag][length][payload][tag][length][payload]...
```

when an unneeded field carries a valid encoded length, the reader can **jump over payload bytes** without decoding inner values. Still, it must:

- Read tag and length.
- Verify length does not exceed record/buffer bounds.
- Check offset math for overflow.
- Respect checksums and format validity rules.
- Defend against truncated records and malicious lengths.

Never apply TLV offset-skipping tricks to JSON text or unprefixed formats.

### 3.3. Compressed Data Is Another Boundary

If a large JSON file is gzipped as one stream, reaching the last record normally requires **decompressing the preceding byte stream** (unless the format/index specifically supports random access).

JSON projection after decompression cuts object allocations, not decompression CPU. In some columnar formats, independent pages/columns and codecs allow reading/decompressing only requested slices. Actual savings depend on **physical layout and the reader**, not query syntax alone.

### 3.4. A Single JSON Document Differs from NDJSON

- A **JSON document** may hold one large object with an `events` array formatted across arbitrary newlines.
- **NDJSON** (*newline-delimited JSON*) places **one complete JSON value per line**, usually an object, separated by line endings.
- A pretty-printed multi-line JSON document **is not NDJSON**.
- Embedded newlines inside JSON strings must be escaped rather than emitted as raw line breaks.

An NDJSON parser processes each record independently. A parser for one large document tracks overall nesting and field order.

## 4. Design the Contract Before Writing an Optimized Parser

Use one JSON envelope as our running example:

```json
{
  "schemaVersion": 1,
  "generatedAt": "2026-12-01T10:00:00Z",
  "events": [
    {
      "eventId": "e-1",
      "type": "purchase",
      "country": "VN",
      "amountCents": 12500,
      "customer": {"name": "A", "details": {"x": [1, 2, 3]}}
    },
    {
      "eventId": "e-2",
      "type": "purchase",
      "country": "US",
      "amountCents": 9000,
      "device": {"diagnostics": [1, 2, 3]}
    },
    {
      "eventId": "e-3",
      "type": "view",
      "country": "VN",
      "metadata": {"tags": ["home"]}
    },
    {
      "eventId": "e-4",
      "type": "purchase",
      "country": "VN",
      "amountCents": 7500
    }
  ]
}
```

Requirement: return **scanned event count**, **selected VN purchase count**, and **total `amountCents` for VN purchases**.

**Expected result:** 4 scanned events, 2 selected events, total **20,000 cents**.

### 4.1. Minimal Contract for Version 1

- Root is an object containing exactly one `schemaVersion` (integer 1) and one `events` array.
- Every element in `events` is an object.
- Each event has string `type` and `country` within agreed value sets.
- `amountCents` is a non-negative integer if present; mandatory for `purchase` events in `VN`.
- Selected fields (`type`, `country`, `amountCents`) **must not repeat** inside the same event. Events may carry unrelated extra fields.
- Results are published only after **the entire document** parses validly and version and shape are verified.
- Additions and counters must never silently overflow; use `Math.addExact` or equivalent error checks.
- Reject `"12500"` in place of integer `12500` when the contract forbids coercion.
- Never use `double` for monetary totals when exact cents in `long` range are required.

### 4.2. What Is **Not** Validated in This Projection

This example **does not verify `eventId` uniqueness**, because `eventId` is not needed for summation and is not materialized. If business logic requires deduplication or exactly-once processing, you must **read and check the ID** using appropriate memory, indexes, or durable state.

Similarly, skipping `customer` details does not mean the parser:

- Validated `customer`'s business schema.
- Checked emails, privacy rules, or retention policies.
- Detected every duplicate field if duplicate detection is disabled.
- Verified the JSON originated from an authorized source.

**Choosing which fields to decode chooses the scope of business validation**—it does not grant immunity from validation.

### 4.3. Why Still Parse the Entire Document?

In JSON, root field order is not a default API contract. `schemaVersion` can appear **after** `events`:

```json
{
  "events": [{"type":"purchase","country":"VN","amountCents":5}],
  "schemaVersion": 1
}
```

If a parser triggers payment notifications or DB writes immediately upon seeing an event, it can execute side effects **before knowing whether the version is valid**. Our example keeps an in-RAM accumulator and returns results only after validating the whole document. Systems needing streaming side effects must design staging, transactions, or idempotency accordingly.

## 5. Full Read Path vs. Projected Read Path

### 5.1. Full-Tree Parsing

Java pseudo-code using Jackson databind:

```java
// Illustrative; requires jackson-databind dependency.
JsonNode root = objectMapper.readTree(inputStream);
long sum = 0;

for (JsonNode event : root.get("events")) {
    if ("purchase".equals(event.path("type").asText()) &&
        "VN".equals(event.path("country").asText())) {
        sum = Math.addExact(
            sum,
            event.path("amountCents").longValue()
        );
    }
}
```

Do **not** use the snippet above as a production validator: `path(...).asText()` and `longValue()` perform default/coercion semantics depending on node type, and it omits type checks, required-field checks, `schemaVersion`, input overflow, and nulls. It solely illustrates building **an entire tree** before reading needed fields.

For huge JSON documents, a `JsonNode` tree can consume far more RAM than raw bytes due to node objects, strings, and metadata. Still, when random lookups and complex transformations across branches are needed, tree APIs are straightforward and practical.

### 5.2. Streaming Token Parser

Idea:

```text
root START_OBJECT
  field "schemaVersion" -> read int
  field "generatedAt"   -> skip value
  field "events" START_ARRAY
     event START_OBJECT
       field "type" -> read small String
       field "country" -> read small String
       field "amountCents" -> read long
       field "customer" START_OBJECT -> skipChildren()
       other fields -> skipChildren()
     END_OBJECT
  END_ARRAY
END_OBJECT
EOF -> return Summary
```

Here the parser advances through the data to locate boundaries without **building object trees for `customer`/`metadata`**. Instead of `List<Event>`, we retain only a few scalar values of the current event and the accumulator.

### 5.3. Memory Proportional to **Record and Token**, Not Full Dataset

When reading sequentially and keeping only one event projection, working heap approximates:

\[
M_{\mathrm{working}}
\approx M_{\mathrm{parser\ buffer}}
+M_{\mathrm{current\ field/token}}
+M_{\mathrm{parse\ stack}}
+M_{\mathrm{accumulator}}.
\]

Never claim “strictly \(O(1)\) RAM” unconditionally because:

- String tokens can be huge unless bounded.
- Nesting depth can be arbitrarily deep.
- Parsers keep internal buffers and allocate string values.
- Retaining `Set<ID>` for deduplication grows memory with cardinality.
- Group-by accumulators `Map<Country,Stats>` grow with country/group count.
- Inputs may still be buffered by an upstream layer (HTTP gateway, cache, eager byte-array read).

**Memory is bounded only when token sizes, nesting depth, aggregate cardinality, and buffers/queues are all contract-capped.**

## 6. Jackson Streaming API: Tokens, Position, and `skipChildren()`

The Java examples use **Jackson Core** (`JsonFactory`, `JsonParser`, `JsonToken`) in a version providing `StreamReadConstraints`, such as Jackson 2.15+. This is an external dependency beyond the JDK; this text does not claim to have executed a build.

### 6.1. Tokens to Distinguish

| Token | Meaning | Handling in Example |
|---|---|---|
| `START_OBJECT` | Object begins | Parse event or skip subtree |
| `END_OBJECT` | Object ends | Finish event/root |
| `START_ARRAY` | Array begins | Parse events or skip subtree |
| `END_ARRAY` | Array ends | Finish events |
| `FIELD_NAME` | JSON property name | Identify selected field |
| `VALUE_STRING` | String | Validate type/length, read `getText()` |
| `VALUE_NUMBER_INT` | Integer number | Read `getLongValue()` and check bounds |
| `VALUE_NUMBER_FLOAT` | Floating-point number | Rejected for `amountCents` |
| `VALUE_TRUE` / `VALUE_FALSE` | Boolean | Read only if required by contract |
| `VALUE_NULL` | Null | Distinguish explicitly from absent field |

**Avoid silent coercion:** never use `getValueAsLong(0)` to turn strings, null, or missing fields into 0 under monetary rules. Zero can be a valid amount; defaulting bad data turns an error into a “successful 0-cent transaction.”

### 6.2. Skipping a Subtree

When the parser stands at `START_OBJECT` or `START_ARRAY`, `skipChildren()` advances through nested structure and stops at the matching end token.

```java
if ("customer".equals(fieldName)) {
    parser.skipChildren();
}
```

If the value is scalar, `skipChildren()` does essentially nothing. The parser loop then calls `nextToken()` to advance to the next field.

Never expect a single `skipChildren()` call to skip **the entire file** or bypass decompression. For JSON text, the parser still scans structure, handles escape syntax, and identifies token boundaries.

### 6.3. Field Order and Duplicate Fields

Never parse JSON objects assuming “`amountCents` always follows `type`.” A projection parser must:

- Collect fields of interest regardless of order.
- Validate required fields **at the end of the event**.
- Detect duplicate critical fields rather than letting “first wins” or “last wins” decide silently.
- Define policies for unknown fields and nulls.

For instance, `{"type":"purchase","type":"refund"}` must not pass through monetary logic without a duplicate-key policy; depending on parser flags, without active checks the later value overwrites the earlier one.

## 7. Java 17 Example: Reading Large JSON and Materializing Only a Projection

This section builds a realistic Java example using **Jackson Core** to parse a JSON document containing an `events` array. It includes:

- Typed `Summary` and `ProjectedEvent`.
- Strict integer contracts.
- Parser limits on depth, string length, and number length.
- Checks for duplicate selected fields, missing fields, and wrong types.
- Skipping unneeded subtrees via `skipChildren()`.
- Failing/throwing on truncated input or invalid structure.
- Returning results **only after reading the entire document**, including checking for trailing tokens.

Place Sections `7.1` through `7.4` sequentially inside `StreamingSalesProjection.java`. The snippets are designed to assemble into **one class**.

### 7.1. Declarations and Parser Limits

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.StreamReadConstraints;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public final class StreamingSalesProjection {
    private StreamingSalesProjection() {}

    private static final JsonFactory FACTORY =
        JsonFactory.builder()
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(48)
                    .maxStringLength(16_384)
                    .maxNumberLength(40)
                    .build()
            )
            .build();

    public record Summary(
        int schemaVersion,
        long scannedEvents,
        long selectedPurchases,
        long totalAmountCents
    ) {}

    private record ProjectedEvent(
        String type,
        String country,
        Long amountCents
    ) {
        boolean matches() {
            return "purchase".equals(type)
                && "VN".equals(country);
        }
    }

    private static IOException invalid(String message) {
        return new IOException("Invalid JSON input: " + message);
    }

    private static void expect(
        JsonToken actual,
        JsonToken required,
        String message
    ) throws IOException {
        if (actual != required) {
            throw invalid(message);
        }
    }
```

**Limits and notes:**

- `maxStringLength`, `maxNumberLength`, and `maxNestingDepth` defend against inputs crafted with huge tokens or deep nesting. Exact API availability depends on the Jackson Core version.
- These parser limits **do not limit total document bytes**, record counts, CPU time, ingress rate, or array size. Enforce those at the boundary/service layer.
- `ProjectedEvent` holds at most the three selected values for **one event**, never the full `events` list.
- Nullable `Long` inside the **private record** distinguishes **absent `amountCents`** from `0`. Do not expose nullability in public business APIs without an explicit contract.
- If an event carries a gigantic payload, the parser still traverses it; token lengths and processing time must be protected separately.

### 7.2. Parsing One Event and Skipping Unneeded Fields

```java
    private static ProjectedEvent readEvent(
        JsonParser parser
    ) throws IOException {
        expect(
            parser.currentToken(),
            JsonToken.START_OBJECT,
            "Each event must be an object"
        );

        String type = null;
        String country = null;
        Long amountCents = null;

        boolean seenType = false;
        boolean seenCountry = false;
        boolean seenAmount = false;

        while (true) {
            JsonToken token = parser.nextToken();

            if (token == JsonToken.END_OBJECT) {
                break;
            }
            expect(
                token,
                JsonToken.FIELD_NAME,
                "Event must contain field or END_OBJECT"
            );

            String field = parser.currentName();
            JsonToken valueToken = parser.nextToken();

            if (valueToken == null) {
                throw invalid("Event truncated after field " + field);
            }

            switch (field) {
                case "type" -> {
                    if (seenType) {
                        throw invalid("type appeared multiple times");
                    }
                    seenType = true;
                    expect(
                        valueToken,
                        JsonToken.VALUE_STRING,
                        "type must be a string"
                    );
                    type = parser.getText();
                    if (type.isBlank() || type.length() > 64) {
                        throw invalid("type is blank or too long");
                    }
                }
                case "country" -> {
                    if (seenCountry) {
                        throw invalid("country appeared multiple times");
                    }
                    seenCountry = true;
                    expect(
                        valueToken,
                        JsonToken.VALUE_STRING,
                        "country must be a string"
                    );
                    country = parser.getText();
                    if (country.length() != 2
                        || !country.chars()
                            .allMatch(c -> c >= 'A' && c <= 'Z')) {
                        throw invalid("country requires 2 letters A-Z");
                    }
                }
                case "amountCents" -> {
                    if (seenAmount) {
                        throw invalid(
                            "amountCents appeared multiple times"
                        );
                    }
                    seenAmount = true;
                    expect(
                        valueToken,
                        JsonToken.VALUE_NUMBER_INT,
                        "amountCents must be an integer"
                    );

                    long amount = parser.getLongValue();
                    if (amount < 0) {
                        throw invalid(
                            "amountCents must be non-negative"
                        );
                    }
                    amountCents = amount;
                }
                default -> {
                    // Skip scalar value or entire object/array.
                    // Do not allocate JsonNode/DTO for unused fields.
                    parser.skipChildren();
                }
            }
        }

        if (!seenType || !seenCountry) {
            throw invalid("Event missing type or country");
        }

        if ("purchase".equals(type)
            && "VN".equals(country)
            && !seenAmount) {
            throw invalid(
                "VN purchase must include amountCents"
            );
        }

        return new ProjectedEvent(type, country, amountCents);
    }
```

**Intentional behaviors of this code:**

- `amountCents` can appear before `type` or `country`. Validation decisions happen at the end of the object.
- `amountCents=0` is treated as valid.
- `amountCents="1200"` is rejected, never coerced to `long`.
- `amountCents=1.5` is rejected since the token is not `VALUE_NUMBER_INT`.
- `amountCents` outside `long` range makes the parser error instead of silently wrapping.
- `customer`, `metadata`, and `device` are never materialized as Java business data.
- Duplicate selected fields explicitly error.
- Non-`purchase/VN` events may omit `amountCents` under this example contract; do not assume every real event format shares that rule.

**Limitation:** this code **does not check duplicates among unselected fields**, require `eventId`, or deduplicate events. Move such constraints into validation whenever required for business or security reasons.

### 7.3. Traversing Root and `events` Array with a Small Accumulator

```java
    public static Summary aggregate(InputStream input)
        throws IOException {
        Objects.requireNonNull(input, "input");

        // This API takes ownership of input and closes via parser.
        try (JsonParser parser = FACTORY.createParser(input)) {
            expect(
                parser.nextToken(),
                JsonToken.START_OBJECT,
                "Root must be an object"
            );

            Integer schemaVersion = null;
            boolean seenVersion = false;
            boolean seenEvents = false;

            long scanned = 0;
            long selected = 0;
            long total = 0;

            while (true) {
                JsonToken token = parser.nextToken();

                if (token == JsonToken.END_OBJECT) {
                    break;
                }
                expect(
                    token,
                    JsonToken.FIELD_NAME,
                    "Root must contain field or END_OBJECT"
                );

                String field = parser.currentName();
                JsonToken value = parser.nextToken();
                if (value == null) {
                    throw invalid("Root truncated at " + field);
                }

                switch (field) {
                    case "schemaVersion" -> {
                        if (seenVersion) {
                            throw invalid(
                                "schemaVersion repeated"
                            );
                        }
                        seenVersion = true;
                        expect(
                            value,
                            JsonToken.VALUE_NUMBER_INT,
                            "schemaVersion must be an integer"
                        );
                        schemaVersion = parser.getIntValue();
                    }
                    case "events" -> {
                        if (seenEvents) {
                            throw invalid("events repeated");
                        }
                        seenEvents = true;
                        expect(
                            value,
                            JsonToken.START_ARRAY,
                            "events must be an array"
                        );

                        while (true) {
                            JsonToken element = parser.nextToken();
                            if (element == JsonToken.END_ARRAY) {
                                break;
                            }
                            if (element == null) {
                                throw invalid(
                                    "events array truncated"
                                );
                            }

                            ProjectedEvent event = readEvent(parser);
                            scanned = Math.addExact(scanned, 1);

                            if (event.matches()) {
                                selected =
                                    Math.addExact(selected, 1);
                                total = Math.addExact(
                                    total,
                                    event.amountCents()
                                );
                            }
                        }
                    }
                    default -> parser.skipChildren();
                }
            }

            if (!seenVersion || schemaVersion != 1) {
                throw invalid(
                    "Missing or unsupported schemaVersion"
                );
            }
            if (!seenEvents) {
                throw invalid("Missing events");
            }
            if (parser.nextToken() != null) {
                throw invalid(
                    "Trailing tokens after JSON document"
                );
            }

            return new Summary(
                schemaVersion,
                scanned,
                selected,
                total
            );
        }
    }
```

**Root field ordering:** `events` may appear before `schemaVersion`. The method publishes `Summary` only after the whole document completes and version validates; it performs no I/O side effects during summation.

**Overflow:** `Math.addExact` throws `ArithmeticException` if counts or sums exceed `long`. That is an intentional failure rather than silent numeric wraparound. Applications can catch and map it to a domain `TOTAL_OVERFLOW` error at the boundary. Never “swallow the error and return a partial sum.”

**Input ownership:** this example adopts the convention that the method owns `InputStream`; closing the parser closes the underlying source per default auto-close configuration. In production APIs where callers must keep the stream open, change and document the lifecycle contract rather than relying on undocumented wrapper behavior.

### 7.4. Testing Valid Results, Invalid Data, and Unused Elements

```java
    public static void main(String[] args)
        throws Exception {
        String json = """
            {
              "events": [
                {
                  "type":"purchase",
                  "country":"VN",
                  "amountCents":12500,
                  "customer":{"name":"A",
                    "nested":{"xs":[1,2,3]}}
                },
                {
                  "type":"purchase",
                  "country":"US",
                  "amountCents":9000
                },
                {
                  "type":"view",
                  "country":"VN",
                  "extra":{"unknown":[true,false]}
                },
                {
                  "type":"purchase",
                  "country":"VN",
                  "amountCents":7500
                }
              ],
              "schemaVersion":1
            }
            """;

        Summary s = aggregate(
            new ByteArrayInputStream(
                json.getBytes(StandardCharsets.UTF_8)
            )
        );

        if (s.scannedEvents() != 4
            || s.selectedPurchases() != 2
            || s.totalAmountCents() != 20_000) {
            throw new AssertionError(
                "Incorrect projection result: " + s
            );
        }

        String broken = """
            {"schemaVersion":1,"events":[
              {"type":"purchase","country":"VN",
               "amountCents":"12500"}]}
            """;

        try {
            aggregate(new ByteArrayInputStream(
                broken.getBytes(StandardCharsets.UTF_8)
            ));
            throw new AssertionError(
                "Must reject string amountCents"
            );
        } catch (IOException expected) {
            // Type validation test.
        }

        System.out.println("Projection example: PASS");
    }
}
```

Since this text does not run a compiler/build, the steps below are for **learners to try themselves** in a project configured with an appropriate Jackson Core dependency:

```text
1. Create StreamingSalesProjection.java.
2. Combine sections 7.1–7.4 in order.
3. Add a jackson-core dependency supporting StreamReadConstraints.
4. Compile with JDK 17+ and run main.
5. Add test inputs with truncated JSON, duplicate fields, and amounts exceeding long.
```

### 7.5. Memory Analysis: One Record, Not One Million Records

From the example:

- Each loop iteration holds **one** `ProjectedEvent`.
- There is no `List<ProjectedEvent>` or `List<JsonNode>` scaling with total input.
- `Summary` contains only a few numbers.
- Unused fields create no domain DTOs, yet the parser still consumes their bytes and tokens.
- Memory still depends on parser buffers, depth, token limits, and any upstream buffering layers.

Adding `List<String> allEventIds` makes memory grow with N; that is **an algorithmic change**, not a Jackson limitation.

### 7.6. When Does Code Need to Change?

- Need **per-country totals**: add a country accumulator map and cap its cardinality.
- Need **top-k**: use a size-k heap and an explicit tie-break policy.
- Need **eventId deduplication**: read `eventId` and use bounded/durable state or indexes; you cannot skip the ID.
- Need **full validation of every field**: use schema validation or parse all required fields completely.
- Need **point lookup by ID**: sequential streaming must scan many records; consider indexes/offsets, databases, or random-access formats.
- Need **publishing incremental results**: define transactions, retries, checkpoints, and late-input error handling.

## 8. Limits Not to Forget: Any Individual Event Can Be Unusually Large

An implementation keeping only one record can still consume excessive RAM if one record carries a giant string or deeply nested array.

### 8.1. Distinguishing Three Types of Limits

| Limit Type | Example | What It Protects Against |
|---|---|---|
| **Total input bytes** | 500 MB per request (policy example) | Unbounded data / request-level DoS |
| **Token or depth** | Max string 16 Ki chars; nesting depth 48 | Oversized tokens or call stacks |
| **Record count / single record length** | 100k events/request; 256 KiB/row | Huge loops or massive individual objects |
| **Time** | Request deadline; max CPU time | Parser pinning resources too long |
| **Concurrency** | 10 concurrent decode requests | Multiple pipelines exhausting heap together |
| **Output cardinality** | Top 100, max 1000 keys | Accumulator growth |

These numbers are policy examples, **not universal defaults**. Set limits based on environment and business requirements.

### 8.2. Avoid Using `available()` as Input Size

On Java `InputStream`, `available()` is not remaining total file/network size; it is an estimate of bytes readable without blocking under that API's contract. Never use it to decide “body is small and safe.”

Instead, use:

- Trusted gateway `Content-Length` caps **combined with** counting actual bytes read.
- A bounded/counting input wrapper.
- Limits on record count, line size, and buffers.
- Deadlines/cancellation at the reading layer.
- Per-tenant/per-request quotas and concurrency caps.

### 8.3. A Skipped Field Can Still Demand Heavy CPU Work

If an unknown field contains an array of millions of small numbers, `skipChildren()` must still walk the structure to find where it ends. Skipping materialization **saves heap**, yet the parser cannot “jump over braces” without understanding syntax and escapes.

Thus **selective decoding may not reduce CPU proportionally to skipped fields** on JSON. On binary/columnar layouts with offsets, the picture changes.

## 9. NDJSON: Streaming Record-by-Record Without Holding the Whole File

When each event is an independent JSON object on its own line, records can be processed independently:

```text
{"type":"purchase","country":"VN","amountCents":12500}
{"type":"purchase","country":"US","amountCents":9000}
{"type":"view","country":"VN","metadata":{"tags":["x"]}}
{"type":"purchase","country":"VN","amountCents":7500}
```

An NDJSON pipeline typically follows:

```mermaid
flowchart LR
    A["NDJSON file/socket"] --> B["UTF-8 decoder"]
    B --> C["Read one bounded line"]
    C --> D["Parse one JSON object"]
    D --> E["Field projection + validation"]
    E --> F["Accumulator / bounded sink"]
    F --> G["Loop until EOF"]
```

Holding only one line keeps memory proportional to the **largest single line**, not total line count. Yet that guarantee holds only when **line length is bounded**.

### 9.1. `BufferedReader.readLine()` Does Not Bound Record Size

Calling:

```java
String line = reader.readLine();
```

reads until a newline or EOF. If a sender transmits a single 200 MB line, the resulting `String`/buffer memory can explode. `readLine()` accepts no `maxLineBytes` argument.

**“Reading one line” does not equal “small RAM.”** Enforce record size, byte, and concurrency limits.

### 9.2. Example Reading Lines with Character Bounds

The Java code below reads each line into a `String` no longer than `maxChars` UTF-16 code units. It illustrates **bounded line size**, not optimal character-by-character I/O performance.

```java
import java.io.BufferedReader;
import java.io.IOException;

public final class BoundedLines {
    private BoundedLines() {}

    public static String nextLine(
        BufferedReader reader,
        int maxChars
    ) throws IOException {
        if (maxChars <= 0) {
            throw new IllegalArgumentException(
                "maxChars must be > 0"
            );
        }

        StringBuilder line = new StringBuilder();
        boolean seenAny = false;

        while (true) {
            int ch = reader.read();
            if (ch == -1) {
                if (!seenAny) return null;
                return checkedLine(line.toString(), maxChars);
            }

            seenAny = true;
            if (ch == '\n') {
                return checkedLine(line.toString(), maxChars);
            }

            line.append((char) ch);
            if (line.length() > maxChars + 1L) {
                throw new IOException("Line too long");
            }
        }
    }

    private static String checkedLine(
        String raw,
        int maxChars
    ) throws IOException {
        String value = raw.endsWith("\r")
            ? raw.substring(0, raw.length() - 1)
            : raw;

        if (value.length() > maxChars) {
            throw new IOException("Line too long");
        }
        return value;
    }
}
```

Here the `maxChars + 1` allowance accommodates `\r` before `\n` in CRLF lines. `checkedLine(...)` then ensures the returned content **does not exceed `maxChars`**, including a final line ending at EOF. Production implementations should define boundaries cleanly in **bytes or characters**, without mixing both.

### 9.3. Watch Out for UTF-8 and Multi-Code-Unit Characters

One character can consume multiple UTF-8 bytes; in Java `String.length()` measures **UTF-16 code units**, not UTF-8 bytes or Unicode code points.

If a system caps requests at 64 KiB, `maxChars=65536` **does not guarantee** the body stays under 64 KiB. Add a byte-counting stream at ingress.

### 9.4. Use a Strict Decoder for Malformed UTF-8

Example creating a `Reader` that errors on invalid UTF-8 rather than silently inserting replacement characters:

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static BufferedReader strictUtf8Reader(InputStream in) {
    var decoder = StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

    return new BufferedReader(
        new InputStreamReader(in, decoder)
    );
}
```

This helper belongs inside a utility class with matching imports. When streaming via `InputStreamReader`, the decoder maintains multi-byte UTF-8 state across reads; never decode each network chunk independently and concatenate strings if characters may split across boundaries.

### 9.5. From One Line to One Event Projection

For NDJSON, two options exist:

1. Parse each line's `String` and extract only fields of interest.
2. Use an incremental/non-blocking parser feeding bytes and emitting tokens across the stream under record limits.

Option 1 is simpler to write and debug; it still allocates the **line `String`**, scaling memory with record size. Option 2 can reduce copies, at the cost of more complex framing, buffers, and lifetimes.

**Contract limit:** when NDJSON restricts each line to a single JSON object, verify the parser consumed **the entire line** with no trailing tokens. Skipping end-of-line checks can let `{}{}` pass as one line containing two JSON values depending on API behavior.

### 9.6. Blank Lines, Line Numbers, and Partial Failures

A pipeline must decide:

- Are blank lines **skipped** or format errors?
- Is a final line without a trailing newline valid? NDJSON normally permits it.
- If line 250,000 fails, does the error report the line number?
- If 249,999 lines already committed, can they roll back?
- On retry from the failed line, how do you avoid double processing?
- Over HTTP chunked transfer, chunk boundaries **are not** line boundaries.

If the business contract requires all-or-nothing across the whole file, processing line-by-line straight into DB writes **is insufficient**. Use staging/transactions or atomic publication after validating the entire stream.

## 10. CSV: Keeping Only Three Columns While Respecting Quoting

A CSV with headers:

```csv
orderId,status,country,amountCents,customerComment
o-1,paid,VN,12500,"Sản phẩm, giao nhanh"
o-2,paid,US,9000,"Gửi sau"
o-3,cancelled,VN,7500,"Không thu tiền"
```

To sum paid orders in VN, we need `status`, `country`, and `amountCents`. We can keep only those three values in an accumulator without building objects containing every column.

### 10.1. Why `String.split(",")` Usually Fails

Valid CSV allows commas inside quoted fields:

```csv
"Sản phẩm, giao nhanh",VN,12500
```

`split(",")` produces the wrong column count. CSV fields can also contain newlines, escaped quotes, and varied header conventions.

**Use a CSV parser supporting proper escaping/quoting contracts**, never splitting manually on commas unless the **data source has a strictly limited, published format**.

### 10.2. Iterating CSV Records and Reading Only Needed Columns

Illustrative example using Apache Commons CSV, requiring the library dependency and corresponding API version:

```java
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;

import java.io.Reader;

static long sumPaidVn(Reader reader) throws Exception {
    long sum = 0;

    CSVFormat format = CSVFormat.DEFAULT.builder()
        .setHeader()
        .setSkipHeaderRecord(true)
        .build();

    try (CSVParser csv = format.parse(reader)) {
        for (CSVRecord row : csv) {
            String status = row.get("status");
            String country = row.get("country");

            if (!"paid".equals(status) ||
                !"VN".equals(country)) {
                continue;
            }

            long amount = Long.parseLong(
                row.get("amountCents")
            );
            if (amount < 0) {
                throw new IllegalArgumentException(
                    "Negative amountCents in CSV record"
                );
            }

            sum = Math.addExact(sum, amount);
        }
    }

    return sum;
}
```

**Important:** this snippet demonstrates projecting columns inside the loop; it **lacks full validation** such as checking duplicate headers, record lengths, missing columns, value ranges, or huge records. A CSV parser usually still **tokenizes** skipped columns to find boundaries. Thus “reading only three columns via getters” does not mean zero decode/allocation cost for other columns.

### 10.3. Header-to-Index Mapping Needs to Run Only Once

With a parser supporting indexed access, you can:

1. Read the header once to resolve `statusIndex`, `countryIndex`, and `amountIndex`.
2. Validate the header has no missing or duplicate column names.
3. For each record, convert only values at those indexes.
4. Cap record/column lengths and report errors with line/record numbers.

This exemplifies **turning dynamic boundary data into a static contract**. Inside the core, use typed schemas rather than arbitrary string-key lookups on every hot path.

### 10.4. When Is CSV Unsuitable?

If data has complex nesting, binary payloads, multi-version schema evolution, or requires columnar random access, CSV typically forces full-file parsing and offers no built-in indexing or typed schemas. Choose formats by workload rather than forcing CSV everywhere just because text editors can open it.

## 11. Binary TLV: Length-Prefixed Fields Allow Skipping Payloads

A *Type–Length–Value (TLV)* format has structure:

```text
record:
  fieldTag:   1 byte (example)
  length:     4 bytes unsigned (example)
  payload:    length bytes

record = (tag,length,payload)*
```

If an app needs only tags 1, 3, and 8, it can skip payloads of other tags based on **length** once validated.

### 11.1. Safety Rule for Length-Prefixed Fields

For a buffer of length \(B\), parser at offset \(o\), and field declaring length \(L\), enforce:

\[
0 \le o \le B,\qquad
0 \le L \le B-o.
\]

**Do not** check `o+L <= B` if `o+L` can suffer integer overflow.

Pseudo-code:

```text
while cursor < recordEnd:
    tag = readTag()
    length = readLengthChecked()
    if length > recordEnd - cursor:
        reject truncated/malicious field

    if tag in neededFields:
        decodeFromBoundedSlice(cursor, length)
    else:
        skipExactly(length)

    cursor += length
```

`skipExactly` must ensure the stream truly advances `length` bytes; one call to Java's `InputStream.skip(n)` **must never be assumed to skip all `n` bytes**, since it can skip fewer. Loop with EOF/zero-progress checks or use an exact-skip API with error handling.

### 11.2. Anti-Pattern: Skipping Unchecked Lengths

```text
length = read32()
cursor += length       // No overflow, recordEnd, or EOF check.
```

Malicious input can send `cursor` past the buffer, flip signs, jump into subsequent records, or trick the parser into accepting invalid data. **Selective decoding never relaxes framing checks.**

### 11.3. TLV Does Not Automatically Carry a Schema

Tag 5 could be a float32 temperature, an int64 reading, or a UTF-8 string. The schema must define:

- Field type.
- Units/encoding/endianness.
- Repeatability, required vs. optional.
- Version compatibility.
- Length limits.
- Ordering and duplicate handling.

Changing a tag's meaning without bumping schema version or field number causes old readers to produce silent wrong values.

## 12. Protocol Buffers: Unknown Fields and Wire Types

Protocol Buffers is an example binary format with **field numbers and wire types**. A parser can determine boundaries of unused fields to skip them, depending on wire type.

Example message:

```proto
syntax = "proto3";

message Event {
  string event_id = 1;
  string type = 2;
  string country = 3;
  int64 amount_cents = 4;
  bytes diagnostics = 5;
}
```

### 12.1. What Can Be Leveraged?

- Unused fields can be skipped by wire type/length in an appropriate parser.
- Readers using generated types have explicit schemas aiding boundary type checks.
- Binary formats can reduce overhead compared to JSON text in some workloads.
- When inputs are chunked by message, each message can be processed and released.

### 12.2. Do Not Confuse “Protobuf Supports Unknown Fields” with “Automatic Projection”

Many generated parser APIs **parse the entire message** and build an object holding known schema fields, possibly retaining unknown fields depending on runtime/version. Reading only a few fields without full message materialization requires a **streaming/low-level reader** or specialized library/schema design.

Details to distinguish:

- `string`/`bytes` fields are length-delimited, yet the parser still validates length.
- Varint wire values must be scanned to locate their end.
- Repeated fields and packed repeated fields differ in semantics from scalars.
- Proto3 has specific presence/default rules; **missing** and **default values** cannot be distinguished automatically for every scalar unless presence (`optional`) is enabled as needed.
- Untrusted inputs require recursion depth, message size, and byte limits.
- Skipping a field does not verify that field's business invariants.

### 12.3. Discipline with Field Numbers

When evolving schemas:

- Never reuse a field number previously used for a different meaning.
- Never assume changing wire types is always compatible.
- Maintain migration guidance for older clients.
- Enforce business-level required fields even when the format supplies default values.
- Consider `optional` presence for fields where missing must be distinguished from default.

Projection is a capability of a **schema-aware read path**; it never excuses skipping schema governance.

## 13. Avro, Parquet, Arrow: Which Projection Truly Reduces I/O?

Three key models exist:

1. **Row-oriented:** records sit contiguously; easy to read full records, yet selecting few columns may still scan bytes of other fields.
2. **Column-oriented storage:** values of the same column sit together or in separate pages; reading few columns can cut I/O bytes and decompression.
3. **Columnar in-memory:** multiple columns sit in contiguous typed buffers; boosts vectorized scans without automatically speeding up I/O if source files remain row-based text.

### 13.1. Avro and Reader Schemas

Avro defines schemas describing fields/ordering and schema resolution. A reader can supply a schema requesting only needed fields when **writer/reader schemas are compatible**, using a library capable of skipping unneeded data.

Keep in mind:

- Avro object container files have block framing and compression.
- Binary record values are encoded per writer schema; **not every field carries a TLV-style tag + length**.
- To skip a field, the reader must know how to read/skip according to the **field's schema**.
- If a compressed block spans multiple records/fields, the block may still have to be decompressed even when reading only a few fields.

Projection capabilities and I/O savings depend on implementation, compression, and physical layout.

### 13.2. Parquet and Reading Few Columns

A Parquet file typically stores **column chunks** inside row groups, along with metadata/statistics and page encodings. If a query needs only `country` and `amountCents`, the reader can skip loading `customerNote` or other cold column chunks when the format/reader supports projection.

```text
Row group 1:
  country column chunks
  amountCents column chunks
  customerNote column chunks

Query reads only:
  country
  amountCents

If reader pushes projection down to storage:
  no need to load/decode customerNote column chunks.
```

This is selective decoding that can save **real I/O bytes**, not merely object allocations. Still, if columns are packed or compressed differently, savings depend on reader, pages, and caches.

### 13.3. Projection Pushdown Differs from Predicate Pushdown

- **Projection pushdown:** reading/decoding only requested **columns**.
- **Predicate pushdown:** pushing filter conditions close to the source/reader, potentially skipping rows, pages, or row groups early when metadata/statistics allow.
- **Partition pruning:** skipping partitions that cannot match the filter.
- **Row-group/page pruning:** skipping chunks when statistics prove no match is possible.

Example:

```sql
SELECT country, amount_cents
FROM events
WHERE event_type = 'purchase'
  AND country = 'VN';
```

Filters and projections must ensure **all columns needed for filtering are read**. If the output selects only `amount_cents` while filtering on `event_type` and `country`, the engine still needs those two filter columns (or equivalent metadata) to decide.

### 13.4. Statistics Are Opportunities to Skip, Not Replacements for Exact Checks

If a row group reports `amountCents` min 100 and max 500 for filter `amountCents > 1000`, metadata lets the reader skip that row group—provided statistics are trustworthy and comparison/NULL semantics align.

Never skip filtering rows inside unpruned groups just because row-group stats look close. With malformed data, NaN, nulls, and version differences, obey the format/query engine's exact semantics.

### 13.5. Arrow Is Primarily an In-Memory Columnar Representation

Apache Arrow specifies an in-memory columnar format along with an IPC protocol and utilities. It helps transmit/read typed batches and cut object materialization in certain pipelines. Yet an Arrow array **does not automatically make every query fast**, nor guarantee zero copies across every step.

Safe *zero-copy* or vectorized scans require:

- Proper buffer alignment and offsets.
- Validity/null bitmap semantics.
- Lifetimes and ownership.
- Logical length vs. physical capacity.
- Endianness/encoding/cross-language compatibility.
- Knowing whether the transport genuinely shares or copies buffers.

## 14. Schema Evolution: Reading Few Fields Still Requires Understanding Versions

### 14.1. Unused New Fields

A producer adds `deviceFirmware` to events. If it is an optional field not changing summation rules, older readers can skip it under a **forward-compatibility policy**.

However, ignoring a new field is unsafe if it alters the **meaning** of existing fields. For example, if a producer adds `currency` and `amount` now spans multiple currencies, an old reader summing everything as cents of one currency will produce wrong totals.

### 14.2. Old Fields Renamed or Re-Typed

- `amountCents` becomes `amount` float64: old typed readers fail; requires version/adapter.
- `country` becomes numeric country ID: requires mapping/version.
- `type` splits into `eventType`: may require supporting both versions during migration.
- `eventId` changes from optional to required for deduplication: projections must update; IDs can no longer be skipped.

**Schema evolution is a contract transformation**, not a parser flag you flip on to solve automatically.

### 14.3. Do Not Use `getValueAs...` for “Universal Compatibility”

Auto-coercing Strings to Numbers may ease temporary migrations, yet hides malformed inputs, loses precision, or turns nulls into zero. When supporting multiple schemas:

1. Read `schemaVersion`.
2. Select the matching decoder for that version.
3. Convert to a **canonical typed model**.
4. Validate invariants.
5. Only then compute or publish.

A versioned decoder can branch internally while keeping the **downstream typed API stable**.

## 15. UTF-8, Chunk Boundaries, and True Incremental Parsing

### 15.1. Example of a Character Split Across Chunks

The `€` character encodes in UTF-8 bytes as:

```text
UTF-8 bytes for €: E2 82 AC

Chunk A: E2 82
Chunk B: AC
```

Doing:

```text
textA = decodeUtf8(chunkA)
textB = decodeUtf8(chunkB)
text = textA + textB
```

with a decoder that **keeps no state across chunks** yields replacement characters or errors even though the original byte sequence was completely valid.

Use stateful `CharsetDecoder`/`InputStreamReader` or byte-level incremental parsers properly. With non-blocking JSON parsers, follow their buffer-feeding API and “need more input” states.

### 15.2. JSON Escapes Can Split Across Chunks

```text
Chunk A: {"text":"abc\\u
Chunk B: 0041def"}
```

This describes a character inside a **split string**, not two JSON documents. The parser must remember it is mid-escape and reassemble a valid character per syntax.

Never use `String.split("}{")`, `indexOf('}')`, or raw newline searches on arbitrary JSON documents to locate record boundaries.

### 15.3. Framing Must Be Explicit

A TCP stream is simply a **byte sequence**, with no guarantee that each `read` returns one message. An HTTP chunk likewise does not guarantee one record. To separate messages:

- Use validated length prefixes.
- Use NDJSON where each JSON value sits on one line and strings escape newlines properly.
- Use a framed container format.
- Use a stateful JSON parser reading one complete document at a time.

**Never confuse network chunk boundaries with business record boundaries.**

### 15.4. UTF-8 Strictness and Canonicalization

For IDs, Unicode characters can have visually equivalent representations. A valid UTF-8 parser does not automatically apply ID-specific Unicode normalization.

When IDs are used for deduplication, permissions, or DB joins, define:

- Canonical encoding and normalization.
- Case sensitivity.
- Permitted Unicode characters.
- Whether whitespace is trimmed.
- Which records count as duplicates after canonicalization.

Never apply different normalization across two layers hoping `Set<String>` stays consistent.

## 16. Backpressure: Consumers Must Prevent Unbounded Producer Buffers

Shrinking parser memory does no good if the pipeline builds an unbounded queue between network and consumer.

```text
Producer: 50,000 records/s
                  |
                  v
              Unbounded queue
                  |
Consumer: 20,000 records/s

Backlog grows by 30,000 records/s.
After 60 seconds: ~1,800,000 queued records.
```

Even if the parser uses tiny RAM per record, the **queued parsed records** still grow with backlog.

### 16.1. Pipeline-Level Memory Budgets

Total working memory approximates:

\[
M \approx M_\text{decoder}
+ M_\text{queue}
+ M_\text{active workers}
+ M_\text{aggregator}
+ M_\text{output}.
\]

If each queued record holds 2 KiB and backlog reaches 1,800,000, nominal payload alone hits ~3.6 GB before object/GC overhead. **Never call a pipeline bounded-memory just because the JSON parser streams.**

A pipeline needs:

- Queue capacity bounded by records and/or bytes.
- Caps on in-flight requests/batches.
- Full-queue policies: pause reading, backpressure, retry, or reject.
- Deadlines/cancellation and resource cleanup.
- Queue depth/bytes/age metrics.
- Cardinality bounds on aggregate state keys.

### 16.2. Bounded Batches Bridge Streaming and SIMD

We can accumulate up to \(B\) projections in a buffer:

```mermaid
flowchart LR
    S["Source bytes"] --> P["Incremental parser"]
    P --> Q["Bounded batch<br/>at most B rows"]
    Q --> T["Pure transform<br/>vector/chunk if helpful"]
    T --> A["Small accumulator"]
    A --> O["Committed result"]
```

Pros: avoids holding one object per record across the whole dataset while providing large enough chunks for columnar scans or SIMD. Trade-offs: higher first-record latency, \(O(B)\) buffer memory, and handling partial trailing batches below \(B\).

Never pick \(B\) merely because “CPUs like 1024 elements”; size it against throughput, bandwidth, queue wait, deadlines, and use-case semantics.

### 16.3. Reactive Streaming via Reactor/Flow Does Not Exempt Resources

In Java, pipelines can use `Flow.Publisher`/`Subscriber` or similar reactive libraries. Demand signals let consumers throttle emitted items **only if sources and operators obey backpressure**.

If the source already read 5 GB into a `byte[]` before emitting chunks, using a publisher will not restore streaming I/O benefits.

If `buffer` or `groupBy` operators retain unbounded state, upstream backpressure alone is not enough.

### 16.4. Slow Producers Do Not Make Parsers Automatically Safe

Networks stall, throttle, or drop mid-token. Pipelines must:

- Preserve parser state across reads.
- Never publish incomplete records.
- Enforce timeouts/deadlines.
- Detect unexpected EOF.
- Close inputs on cancellation.
- Distinguish network errors from schema/syntax errors.

Never treat “socket closed” as sole proof that the final record is valid when the format requires lengths, checksums, or explicit end-of-document markers.

## 17. Errors and Commits: Partial Reading Does Not Mean Partial Committing

If a file has one million events and the very last record is corrupted, a streaming parser may already have summed 999,999 prior records. **May that sum be returned?** It depends on the contract.

### 17.1. Three Common Policies

| Policy | Behavior | Requirement |
|---|---|---|
| **All-or-nothing** | Any error → publish nothing | Staging or uncommitted accumulator; validate whole source |
| **Partial success with reporting** | Return good results + per-record errors | Explicit `processed/skipped/failed`, cursors, and retries |
| **At-least-once streaming** | Commit per record/chunk with retries | Idempotency, offsets/checkpoints, duplicate handling |

An `aggregate(InputStream)` returning one `Summary` after EOF as in Section 7 suits **not publishing partial results**. Yet it does not automatically ensure durable storage or rollback of external side effects.

### 17.2. Checkpointing at Clean Data Boundaries

In NDJSON, checkpoints can track:

- Byte offset after a **complete record**.
- Queue message/partition/offset IDs.
- Container format internal checkpoints.
- Batch ID, `schemaVersion`, and source revision.

Never checkpoint mid-UTF-8 code point, mid-JSON escape, or mid-object unless the resume mechanism explicitly persists that parser state.

If input is gzipped end-to-end, a **decompressed text** offset does not allow directly seeking into the compressed file. You need a resumable format/index or replay from a valid checkpoint.

### 17.3. Exactly-Once Does Not Come from `skipChildren()`

A stream delivering two events with the same `eventId` will count both unless deduplicated. When switching from full parsing to projection:

- If earlier code used `eventId` for deduplication, **`eventId` remains a needed field**, even though it is absent from the sum formula.
- To prevent double charges, enforce transactional/idempotency keys at commit time.
- With multi-tenant events, IDs may need tenant namespacing to avoid collisions or leaks.
- ACKing after commit or retrying after crashes can generate duplicates; define an explicit policy.

**The set of fields to read is every field required for *process correctness*, not merely the operands on one line of math.**

### 17.4. Never “Ignore Errors” with a Catch-All

```java
// Anti-pattern:
try {
    processOneRecord();
} catch (Exception ignored) {
    // Continue as if nothing happened.
}
```

This masks:

- Malformed or truncated JSON.
- Numeric tokens overflowing `long`.
- Schema violations.
- I/O errors, truncated files, socket timeouts.
- Tenant permission violations.
- Logic bugs in computations.

When policies permit skipping bad records, **classify errors**, locate safe record boundaries, and emit bounded metrics/audit logs. Inside a single large JSON array document, you cannot assume the parser can cleanly jump to the next object after arbitrary syntax errors.

## 18. Validation and Safety: Decoding Fewer Fields Does Not Make Input Safe

A misleading rule of thumb:

> “We don't use the `customer` field, so we don't care what's inside it.”

Partly true: you need not build a domain object for `customer` when unused. Yet the parser must still guard **structure, limits, encoding, permissions, and behavior on untrusted data**.

### 18.1. Bad-Input Categories to Test

| Scenario | Risk | Mitigation |
|---|---|---|
| Oversized JSON | Excessive I/O, CPU, latency | Max bytes/deadlines/quotas |
| Giant string | Allocation/GC | Token/string length limits |
| Thousands of nesting levels | Stack/depth exhaustion | Nesting limits |
| Infinite event array | Runtime/accumulator overflow | Event count/time limits |
| Huge number | Parser/precision overflow | Number length and range checks |
| Duplicate `amountCents` | First/last-wins discrepancies | Explicit duplicate policy |
| `amountCents="100"` | Coercion hides bugs | Strict token-type checks |
| Truncated UTF-8 | Corrupted encoding | Strict decoder |
| Null/missing values | Contract violations | Presence/nullable policies |
| Invalid country/timestamp | Wrong filter results | Typed validation |
| Compressed payload expanding huge | Decompression bomb | Decompressed byte limits |
| Metadata with sensitive data | Log/cache leaks | Never log raw payloads; control retention |
| Future field changes meaning | Schema errors | Versioning/compatibility policies |

### 18.2. Stopping Decompression Bombs Downstream of Codecs

If a 2 MB gzip body inflates to 5 GB, checking **compressed body length** alone fails. Cap **decompressed bytes** and parse time matching service capacity.

For compressed JSON, pipeline stages look like:

```text
Compressed InputStream
      |
      v
GZIP decoder
      |
      v
Byte-counting limit [decompressed]
      |
      v
JSON streaming parser
```

Where you place the limiter determines **which bytes** it caps. You often need limits on both compressed bytes (protecting network/storage) and decompressed bytes (protecting CPU/RAM).

### 18.3. Never Log Whole Raw Objects When Projecting

One benefit of selective decoding is **reducing private data held in domain objects and logs**. That collapses if code runs:

```java
logger.info("incoming: {}", entireJsonBody);
```

Logging full bodies exposes unneeded customer details, defeating data minimization. Log instead:

- Request ID / correlation ID.
- Schema version, scanned count, selected count.
- Parse duration and error code.
- Sanitized error location (offset/line), without echoing sensitive values.
- Bytes read and resource usage metrics.

“Not materializing” does not erase bytes sitting in network buffers, proxy logs, object storage, or traces.

### 18.4. Never Use Field Projection to Bypass Authorization

If events include `tenantId` and rules permit reading only the caller's tenant, `tenantId` is a **required field for access control**, even though it never enters the arithmetic sum.

Skipping `tenantId` and summing every record leaks cross-tenant aggregates. **Needed fields include fields required for security and correctness**, not merely output fields.

## 19. Java 17 Binary Example: Skipping Unneeded Payloads Without Allocating Arrays

To contrast **parsing JSON text** with **skipping length-delimited binary fields**, consider a simple lesson-defined TLV format:

```text
Each field:
  1 byte tag (unsigned)
  4 bytes length (signed int, big-endian, must be >= 0)
  length bytes payload

Tag 7:
  payload must be exactly 8 bytes, big-endian signed int64
  representing non-negative amountCents.

All other tags:
  not decoded, skipped by length after validation.
```

This is an **illustrative custom format**, not Protobuf, Avro, or Parquet wire syntax.

### 19.1. Code Reading Fields from One Stream

```java
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

public final class TlvProjection {
    private static final int MAX_FIELD_BYTES = 1_048_576;

    private TlvProjection() {}

    public static long sumTag7(InputStream input)
        throws IOException {
        Objects.requireNonNull(input);
        DataInputStream stream = new DataInputStream(input);
        long sum = 0;

        while (true) {
            int tag = stream.read();

            if (tag == -1) {
                // Clean EOF at field boundary.
                return sum;
            }

            // readInt() throws EOFException on truncated header.
            int length = stream.readInt();

            if (length < 0 || length > MAX_FIELD_BYTES) {
                throw new IOException(
                    "Negative length or limit exceeded"
                );
            }

            if (tag == 7) {
                if (length != Long.BYTES) {
                    throw new IOException(
                        "Tag 7 requires an 8-byte payload"
                    );
                }
                long amountCents = stream.readLong();
                if (amountCents < 0) {
                    throw new IOException(
                        "Amount cannot be negative"
                    );
                }
                sum = Math.addExact(sum, amountCents);
            } else {
                // Java 12+: skip exact bytes or throw IOException.
                stream.skipNBytes(length);
            }
        }
    }
}
```

The code never allocates `byte[] payload` for unknown tags. It reads the header, validates length, and asks the stream to skip exact bytes. **However**, skipping bytes does not mean every input stream supports random seek; `skipNBytes` may still consume bytes sequentially to advance.

### 19.2. Hardening Needed for Production Use

- **Total bytes/document** still need an external cap.
- **Record framing:** this format is a flat field sequence with no field count or record CRC.
- **Checksums:** if corruption detection is required, contracts cannot skip verifying checksums.
- **Versioning:** add a version/magic header or negotiation; never silently change tag 7's meaning.
- **Overflow:** `Math.addExact` throws when total exceeds `long`; map to domain errors at boundaries.
- **Ownership:** this example **does not close** `InputStream`; the caller must close it, unlike the JSON example where the parser owns the input.
- **Truncated payload:** `readLong` and `skipNBytes` throw EOF errors on short reads.
- **Invalid tags:** the example allows any tag besides 7; production needs an explicit unknown-field policy.
- **Security:** cap decompressed bytes and field counts; authenticate sources and tenants.

### 19.3. Testing the Custom Format

Binary input:

```text
tag=1, length=3, payload=[11,22,33]
tag=7, length=8, payload=12500 (int64 big-endian)
tag=2, length=0, payload=[]
tag=7, length=8, payload=7500  (int64 big-endian)
EOF
```

Sum must equal `20,000`. Also test:

- Header truncated inside `length`.
- Tag 7 with length 4 or 9.
- Payload shorter than declared length.
- Negative or over-max length.
- Negative amount values.
- Total overflow.

Never verify only the happy-path sum and declare the format safe: test **field boundaries and structural errors** too.

## 20. Concurrency: A Parser Usually Owns Stream State Exclusively

A stateful parser holds current token, structural stack, input buffer, and read cursor. **Never let multiple workers call `nextToken()` on the same `JsonParser` without a coordination protocol.**

### 20.1. One Reader, Multiple Workers Processing Projections

A clean architecture:

```mermaid
flowchart LR
    A["Reader / Parser<br/>single owner"] --> B["Bounded queue of projections"]
    B --> C1["Worker 1<br/>pure compute"]
    B --> C2["Worker 2<br/>pure compute"]
    B --> C3["Worker ..."]
    C1 --> D["Merge results"]
    C2 --> D
    C3 --> D
    D --> E["Commit"]
```

Conditions:

1. Only the parser owner advances stream tokens.
2. Projections are handed off as immutable values or clearly owned buffers.
3. Workers process independent tasks.
4. Queues are bounded to avoid retaining infinite projections.
5. Worker outputs merge correctly with ordering/overflow policies.
6. Commit steps uphold transactions/idempotency for side effects.

### 20.2. Parallelism Does Not Always Speed Up Parser-Bound Jobs

If the bottleneck is **one gzip decompressor** or one sequential JSON parser scanning text, adding downstream compute workers cannot raise throughput once the producer saturates. Conversely, when each projection triggers heavy CPU compute, a chunked worker pool helps.

**Measure each stage first**: I/O, decompression, tokenization, validation/projection, compute, merge, and commit.

### 20.3. Splitting Files by Arbitrary Byte Offsets Can Corrupt Records

If worker A reads bytes `[0, 1000000)` and worker B reads `[1000000, 2000000)`, the split can cut across:

- A multi-byte UTF-8 character.
- A JSON escape.
- A JSON string.
- An open event object.
- A CSV row containing a quoted newline.
- A length-prefixed binary record.

Parallelize only along **valid framed/indexed record boundaries**. Parquet row groups or independent partition files split far more cleanly than monolithic JSON documents.

### 20.4. Merging Results and Associativity

Non-overflowing integer sums per contract merge easily across chunks. However:

- Deduplication needs cross-chunk ID/state or key-based partitioning.
- Finding “earliest event by timestamp” needs ordering/tie-breaks.
- `double` reductions can vary bit-wise when addition order changes.
- One failing chunk can block committing the whole result or require a partial-success policy.

DOP demands explicit merge contracts; never parallelize algorithms blindly just because inputs were partitioned.

## 21. Cost Model for Selective Decoding: What Does It Save?

### 21.1. JSON: Usually Saves Materialization More Than Bytes

Simplified model:

\[
T_{\text{full}}
\approx T_{\text{I/O}}
+T_{\text{decompress}}
+T_{\text{parse}}
+T_{\text{build-all}}
+T_{\text{compute}}.
\]

\[
T_{\text{projection}}
\approx T_{\text{I/O}}
+T_{\text{decompress}}
+T_{\text{scan/skip}}
+T_{\text{decode-selected}}
+T_{\text{compute}}.
\]

When the input still must be read byte-by-byte and fully decompressed, \(T_{\text{I/O}}\) and \(T_{\text{decompress}}\) stay similar. Savings come primarily from **cutting `build-all`, object counts, and GC**, plus skipping string/number conversions for unused fields.

Yet projection may not be faster if:

- Files are small and tree parsing is already cheap.
- Most fields are needed anyway.
- Trees must be traversed repeatedly.
- Full-bind libraries are better optimized than hand-rolled streaming code.
- Unused fields hold huge nested structures making `scan/skip` CPU-heavy.
- Custom code introduces unexpected branches, checks, and allocations.

### 21.2. Columnar Storage: Can Save Both I/O and Decompression

With Parquet or physical layouts separating columns/pages, omitting a cold column can **avoid loading its chunks altogether**. With predicate pushdown to the reader, fewer row groups/pages are read.

Actual gains depend on:

- Compression/layout and page/row-group sizes.
- Warm vs. cold caches.
- Usable metadata/statistics.
- Whether the reader/engine truly pushes projection/filters down to I/O.
- Ratio of selected columns to total columns.
- Cost to convert columnar batches into final DTOs.

**Never compare full JSON parsing directly against projected Parquet scans and credit all gains to “projection”**: you changed format, codec, schema, layout, and I/O patterns simultaneously.

### 21.3. Simplicity Is Also a Cost

A 300-line manual streaming parser is harder to maintain than one `ObjectMapper.readValue(...)` call for a 5 KiB config file read once an hour. Evaluate:

\[
\text{Net benefit} =
\text{saved CPU/GC/I/O}
-\text{build, testing, ops, and potential bug cost}.
\]

**Never optimize with partial decoding just because it feels “lower level.”** Pick it when workloads and memory/CPU profiles prove real value.

## 22. Benchmarks and Profilers: Comparing Equivalent Work

### 22.1. Two Separate Hypotheses

**Hypothesis A:** For JSON rich in unneeded metadata, streaming token projection reduces allocations and peak heap compared to full-tree parsing.

**Hypothesis B:** For columnar formats and narrow-column queries, column projection reduces physical bytes read and scan duration.

These are two separate experiments; never blend them into one conclusion.

### 22.2. Workload Matrix

| Dataset | Characteristics | Purpose |
|---|---|---|
| 100 small records | Minimal metadata | Observe manual parser overhead |
| 100,000 records | 3 used fields, 40 skipped | Measure allocation/GC |
| 1,000,000 records | Deeply nested unknown subtrees | Measure scan/skip CPU and depth |
| 1 huge record | String/payload near limit | Verify per-record peak memory |
| NDJSON with one long line | Single oversized record | Prove line limits are needed |
| Multi-byte UTF-8 split across chunks | Fragmented reads | Verify incremental correctness |
| Gzipped file | Compressed input | Measure decompression bottleneck |
| Parquet selecting 3/100 columns | Pushdown-eligible projection | Measure physical I/O bytes |
| Parquet predicate selecting 1% rows | Row-group/page pruning if supported | Measure pruning and filter correctness |
| 50 concurrent requests | Shared heap/CPU | Measure p99, quotas, backpressure |

### 22.3. Verify Correctness Before Measuring Speed

Both paths must produce the **exact same Summary**:

```text
scannedEvents = 4
selectedPurchases = 2
totalAmountCents = 20000
```

With realistic data:

- Test arbitrary field orderings.
- Test nulls, missing fields, duplicate selected fields, and out-of-range numbers.
- Test nested unknown fields and valid/invalid UTF-8.
- Test documents with trailing garbage.
- Test `schemaVersion` placed after the `events` array.
- Test inputs truncated at every awkward byte position.

If a fast parser **skips validation** to win, the comparison is unfair: it is performing **less business work**.

### 22.4. Measuring on the JVM

Use a profiler and, for microbenchmarks, JMH with:

- JIT warm-up, multiple forks/iterations.
- Fixed, identical inputs across variants.
- Data generation outside timed sections for parse-only benchmarks; add separate end-to-end measurements.
- Identical JSON schemas, validation, and outputs.
- `alloc.rate`, allocation bytes/op, GC pauses.
- CPU/op, throughput, peak heap, and RSS.
- Physical bytes read from source, compressed and decompressed.
- Stream open/close costs when part of real execution.
- Response latency under concurrent requests.

Small inputs finish quickly enough to defeat naive timers; never call `System.nanoTime()` once per variant and draw conclusions.

### 22.5. Claims You Cannot Extrapolate from One Measurement

- “Streaming always uses O(1) RAM”: false when records/tokens/queues are unbounded.
- “`skipChildren()` cuts I/O bytes proportionally to skipped fields”: usually false for JSON text.
- “Parquet always skips row groups for every predicate”: false if metadata is insufficient or readers lack pushdown.
- “`ObjectMapper` is always slower than streaming”: cannot be claimed across every workload.
- “Zero-copy is always cheaper than copying”: false when lifetime/coordination costs exceed copies.
- “More workers speed up JSON parsing linearly”: false when parser/codec/I/O is sequential.

## 23. Case Study: High-Volume Event Statistics Service

Suppose an enterprise processes a multi-gigabyte end-of-day sales event file. It contains:

- Transaction fields: `eventId`, `tenantId`, `type`, `country`, `amountCents`, `currency`.
- Metadata: device, session, campaign, customer details.
- Envelope: `schemaVersion`, `batchId`, creation timestamp, format-level checksums.
- Late-arriving or retry-duplicated events.

Concrete requirement:

> Sum `purchase` amounts in country `VN`, authorized tenant, currency `USD` in cents; guarantee no duplicate event counting per source policy and publish only when the batch is valid.

### 23.1. Step 1 — Identify Every Field Needed for **Correctness**

Looking solely at the sum, only `type`, `country`, and `amountCents` seem necessary.

Yet a real system may also need:

| Field | Why Needed |
|---|---|
| `tenantId` | Authorization, preventing cross-tenant aggregation |
| `currency` | Never sum different currencies together |
| `eventId` | Deduplication/idempotency when sources retry |
| `batchId` | Auditing/checkpointing/retries |
| `schemaVersion` | Selecting contract-matching decoder |
| `occurredAt` | If filtering by time window or watermark |
| `type`, `country` | Selection predicates |
| `amountCents` | Monetary value to sum |

Thus “read only needed fields” **does not mean** picking the mathematical minimum. It means selecting **every field needed for validation, authorization, identity, filtering, aggregation, and recovery**.

### 23.2. Step 2 — Define Data Boundaries

If the file is one large JSON document:

- Can use Jackson streaming parser.
- Still must parse envelope and huge array structure.
- Cannot arbitrarily split by byte offsets across workers.

If the source is NDJSON:

- Can checkpoint at complete-line offsets.
- Needs line-length caps and proper UTF-8 decoding.
- Framed records can be dispatched to workers via bounded queues.

If the source is Parquet partitioned by `event_date` and `tenantId`:

- Can leverage partition pruning.
- Read only columns required for filtering and aggregation.
- Row-group metadata may prune mismatched chunks.
- Must verify output, null semantics, and cross-file/partition duplicate rules.

### 23.3. Step 3 — Keep Only a Small Projection

Canonical downstream representation:

```java
record AuthorizedEventProjection(
    String tenantId,
    String eventId,
    String type,
    String country,
    String currency,
    long amountCents
) {}
```

If computing a single accumulator for one tenant already verified at the source boundary, per-event records need not even be allocated; the parser can feed a pure `consider(...)` step directly.

However, ID deduplication still keeps seen-event state somewhere. An in-RAM `Set<String>` grows huge over millions of IDs; you may need:

- Bounded durable indexes.
- Key-partitioned processing with checkpointed state.
- Broker/database deduplication when contracted.
- Explicit TTLs/watermarks based on event retention and retry windows.

**Never hide auxiliary state costs by measuring only the parser.**

### 23.4. Step 4 — Bounded Processing

```mermaid
flowchart TD
    A["Authenticated source<br/>tenant/batch ID"] --> B["Byte & codec limits"]
    B --> C["Incremental parser<br/>schemaVersion"]
    C --> D["Typed projection<br/>validation"]
    D --> E["Bounded dedupe/partition"]
    E --> F["Pure aggregation<br/>per chunk"]
    F --> G["Merge + verify invariants"]
    G --> H["Staging/transaction commit"]
    H --> I["Checkpoint/ACK"]
```

If the source lacks stable sequential checkpointing, retry plans must adapt. When DB transactions cannot span an entire file, use chunked checkpoints with idempotency or staging mechanisms to publish exact final outputs.

### 23.5. Step 5 — Rollback Choices and Operability

Two implementation strategies:

- **Atomic final publication:** read and validate the entire file into bounded accumulators/staging, committing one result revision on success.
- **Incremental commit:** process per partition/chunk, committing with ID/version and resumability; final result marks complete only once all chunks confirm.

Never wrap everything in one `try/catch` assuming all side effects roll back automatically. Once a worker emits an event or updates a database, later parser failures must reconcile via **idempotency/reconciliation**.

### 23.6. Concrete Operational Targets

Illustrative operational goals (tune to real system needs):

- Never retain the entire dataset on the heap.
- Never allocate domain objects for unused sensitive metadata fields.
- Parser rejects invalid schemas/formats rather than silently coercing.
- Every batch enforces max input bytes, event counts, and deadlines.
- Outputs carry traceable batch IDs, schema versions, and counters.
- Queues and in-flight memory stay bounded.
- Processing time/GB, peak heap, GC, and error rates are observable.
- Outputs from full reference and projected readers match per contract.
- Crash/retry recovery never double-counts.

This bridges **data contracts** with **layout and pipeline optimizations**, instead of rewriting parsers blindly.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `Files.readString` while calling it streaming | Holds whole file in RAM | Stream from `InputStream`/Reader |
| Unbounded `readLine()` | One giant line causes OOM | Bounded line parser / byte limit |
| Decoding each UTF-8 chunk with a fresh decoder | Multi-byte chars split incorrectly | Stateful decoder |
| Splitting JSON with regexes looking for `}` | Breaks on nesting/escapes | Real JSON parser |
| Using `split(",")` on general CSV | Breaks on quoted commas/newlines | Standard CSV parser |
| Assuming `skipChildren()` reads zero bytes | Wrong I/O/CPU conclusions | Measure bytes, parse, allocations separately |
| Using `getValueAsLong(0)` for money | Strings/null/missing turn into 0 | Strict token/range checks |
| Skipping `schemaVersion` since omitted from formula | Misreads future schemas | Versioned decoder |
| Skipping `tenantId` when summing | Risk of cross-tenant leakage | Authorization inside projection |
| Skipping `eventId` when dedupe is required | Double counting on retries | Retain ID and dedupe state |
| Bounding only compressed bytes | Decompression bombs | Cap decompressed bytes |
| Parsing whole JSON tree then removing unused fields | Already paid materialization cost | Streaming projection if workload warrants |
| Hand-rolled TLV `cursor += length` without checks | Overflow/OOB | Check `length <= end-cursor` |
| Calling `InputStream.skip(n)` once | Can short-skip | Exact-skip loop with EOF checks |
| Calling parser from multiple threads | Corrupts parser state | Single parser owner, fan out projections |
| Splitting files at arbitrary byte offsets | Cuts mid-record/mid-token | Valid framing/index boundaries |
| Unbounded queue behind parser | Memory still grows unboundedly | Backpressure and bounded queues |
| Emitting results before finishing document | Trailing errors leave committed side effects | Staging/commit boundary |
| Assuming Parquet projection always pushes down | Unexpectedly reads many columns | Inspect query plans and actual bytes |
| Assuming row-group stats prove every predicate | Wrong pruning with null/NaN | Respect query semantics |
| Comparing benchmarks with validation dropped in fast variant | Compares two different contracts | Contract tests before timing |
| Adding manual streaming to tiny, rarely read files | Unnecessary maintenance burden | Keep simple typed binding when fast enough |

## 25. Practice Exercises

### Exercise 1 — Full Parse or Selective Parse?

A 3 GB JSON file contains 100 fields/record; only the sum of `amountCents` for `VN` `purchase` events is required.

**Task:** compare full-tree parsing vs. streaming projection in input bytes, object allocations, peak memory, and ability to re-read old records.

**Hint:** JSON text still must be scanned to locate boundaries; projection cuts materialization without adding random access.

### Exercise 2 — Distinguishing Four Terms

Explain with examples the differences between *streaming I/O*, *incremental parsing*, *projection*, and *predicate pushdown*.

**Hint:** each solves a distinct problem: byte ingestion, parser state, fields kept, and filtering near storage.

### Exercise 3 — Field Order

Two inputs represent the same event with swapped field order:

```json
{"type":"purchase","country":"VN","amountCents":12500}
```

and:

```json
{"amountCents":12500,"country":"VN","type":"purchase"}
```

**Task:** design an order-independent parser. When can the event finally be judged valid?

**Hint:** collect selected values into a small projection and validate at `END_OBJECT`.

### Exercise 4 — String Amounts and Missing Values

Compare:

```json
{"type":"purchase","country":"VN","amountCents":0}
```

```json
{"type":"purchase","country":"VN","amountCents":"0"}
```

```json
{"type":"purchase","country":"VN"}
```

**Task:** determine which inputs are valid under the lesson schema. Why is `getValueAsLong(0)` dangerous?

**Hint:** only integer `0` is valid; string/missing must be rejected.

### Exercise 5 — Nested JSON

A `customer` field holds nested objects/arrays containing `}` inside a JSON string.

**Task:** explain why `indexOf('}')` fails to find boundaries. What does `skipChildren()` help with, and what does it not eliminate?

**Hint:** the parser tracks tokens, escapes, and depth; it still consumes the skipped structure.

### Exercise 6 — Memory Analysis

A pipeline queues at most 100 projections averaging 128 bytes payload each, plus a 64 KiB parser buffer and a tiny accumulator.

**Task:** estimate queue payload memory and list overheads missing from this estimate.

**Hint:** 12,800 payload bytes; object/queue headers, strings, GC, buffers, and metadata are not yet counted.

### Exercise 7 — Backlog

A producer sends 50,000 events/s; the consumer processes 20,000 events/s.

**Task:** compute backlog after 60 seconds without backpressure. If each queued projection retains 2 KiB, how much payload accumulates?

**Hint:** 1,800,000 events, roughly 3,686,400,000 bytes (~3.69 GB decimal, ~3.43 GiB) at 2 KiB/event, excluding object/queue overhead.

### Exercise 8 — Gzipped Input

A 4 MB gzip file inflates to 3 GB of JSON.

**Task:** specify two limits to enforce. Why is `Content-Length` alone insufficient?

**Hint:** cap compressed bytes and decompressed bytes, plus timeouts and concurrency.

### Exercise 9 — NDJSON and One Giant Line

An NDJSON stream has 1 million short lines and one 100 MB line.

**Task:** does `BufferedReader.readLine()` guarantee bounded memory? Which limit must be added?

**Hint:** no; enforce per-line/record and byte limits.

### Exercise 10 — Fragmented UTF-8

A `€` character (`E2 82 AC`) arrives across two reads: `E2 82` and `AC`.

**Task:** explain why decoding two chunks independently fails and how to fix it.

**Hint:** use a stateful decoder or byte-level incremental parser.

### Exercise 11 — TLV Length Validation

A TLV record has `cursor=100`, `recordEnd=120`, `length=30`.

**Task:** may the payload be skipped? Write the overflow-safe check inequality.

**Hint:** no; `length > recordEnd - cursor = 20`.

### Exercise 12 — Testing `skipNBytes`

A binary input declares length 16 with only 5 bytes remaining.

**Task:** how must the reader behave? Why is calling `InputStream.skip(16)` and ignoring its return value wrong?

**Hint:** throw EOF/truncated error and never publish partial records.

### Exercise 13 — Protobuf Unknown Fields

A new schema adds field #8 carrying bytes. An older reader needs only fields 2, 3, and 4.

**Task:** state when field 8 can safely be skipped and when the reader must still update its contract.

**Hint:** skip only if wire/schema compatibility permits and the new field does not alter monetary/event-type semantics.

### Exercise 14 — Parquet Projection Pushdown

A Parquet file has 100 columns; a query needs 3 output columns and 2 filter columns.

**Task:** at most how many distinct columns may the reader need (assuming no overlap and metadata alone cannot satisfy the filter)? Why not always 3?

**Hint:** 5 columns, depending on metadata and execution plan.

### Exercise 15 — Predicate Pushdown

A row group has `amountCents` statistics min 100, max 500. The query filters `amountCents > 1000`.

**Task:** when metadata is trustworthy, can the row group be skipped? State risks if data contains null/NaN or unreliable stats.

**Hint:** pruning applies under matching semantics once stats trustworthiness is verified.

### Exercise 16 — Schema Evolution

A producer adds `currency`, allowing events in multiple currencies; an older reader reads only `amountCents`.

**Task:** why does ignoring `currency` yield wrong sums even when JSON is completely valid?

**Hint:** the new field changes semantics of existing values rather than being cold metadata.

### Exercise 17 — Checkpointing After Records

An NDJSON reader commits every 1,000 records and crashes at record #2,400.

**Task:** if the last checkpoint is 2,000, how do you handle retries/idempotency? Can you checkpoint mid-JSON-string?

**Hint:** records 2,001–2,400 may replay; deduplication and complete-record checkpoints are required.

### Exercise 18 — Authorization in Projections

A stream mixes events from two tenants, yet the calculation filters only by country/type.

**Task:** identify which field must join the projection and where access checks occur.

**Hint:** `tenantId` or equivalent scope, verified at ingress/record boundaries before summing.

### Exercise 19 — Fair Benchmarks

A benchmark compares `ObjectMapper.readTree` (with full validation) against a manual parser skipping duplicate-field and type checks.

**Task:** is this fair? List everything that must match.

**Hint:** identical schemas, errors, field orderings, overflow rules, input bytes, outputs, and concurrency.

### Exercise 20 — Design Choice

Two workloads: (A) a 15 KiB config file read at startup; (B) 200 GB of NDJSON requiring only aggregate stats with no record revisits.

**Task:** propose parsing strategies for each, explaining complexity, RAM, I/O, and maintenance trade-offs.

**Hint:** A fits full typed binding; B fits streaming/projection with resource limits, checkpoints, and bounded queues.

## 26. Checklist for Designing Safe Selective Decoding

- [ ] Identified **physical format**: JSON, NDJSON, CSV, TLV, Protobuf, Avro, Parquet, or other.
- [ ] Distinguished **streaming bytes**, **incremental parsing**, **field projection**, and **predicate pushdown**.
- [ ] Identified **every field needed for correctness**, including tenant, version, currency, ID, and permissions.
- [ ] Defined typed projections/accumulators with explicit ranges, units, and nullability.
- [ ] Enforced `schemaVersion` checks and unknown/missing/duplicate field policies.
- [ ] Used format- and escape-aware parsers—never regex-splitting JSON or comma-splitting arbitrary CSV.
- [ ] Tested **arbitrary field ordering** and trailing tokens.
- [ ] Distinguished numbers/strings/nulls without implicit coercion on money or IDs.
- [ ] Guarded against overflow in counters, sums, lengths, offsets, and limit math.
- [ ] Bounded compressed/decompressed bytes, token sizes, nesting depth, record counts, and deadlines.
- [ ] Bounded single NDJSON/CSV record sizes, not just record counts.
- [ ] Used stateful UTF-8 decoders handling characters/escapes split across chunks.
- [ ] Defined record framing/EOF policies and truncated-payload checks.
- [ ] When skipping binary fields, validated lengths and skipped exact bytes.
- [ ] For columnar formats, verified projection/predicate pushdown actually happens.
- [ ] Bounded queues, worker counts, batch sizes, and accumulator cardinality.
- [ ] Defined input/output ownership, closing, cancellation, and resource cleanup.
- [ ] Chose all-or-nothing vs. partial-success/at-least-once semantics explicitly.
- [ ] Where retries exist, added checkpoints and idempotency/deduplication.
- [ ] Protected sensitive data without gratuitously logging raw payloads.
- [ ] Ran reference tests for missing, duplicate, overflow, malformed encoding, and schema evolution.
- [ ] Benchmarked with equivalent correctness, measuring CPU/I/O/allocations/GC/peak memory/p95/p99 on real workloads.
- [ ] Weighed maintenance cost of custom parsers against simple typed binding.

## 27. Key Takeaways

- **Streaming** avoids holding entire datasets; **selective decoding/projection** avoids materializing unused fields. Both complement each other without being synonyms.
- On **JSON text**, parsers still read and track structure for unknown fields; `skipChildren()` primarily cuts object materialization rather than guaranteeing I/O byte savings.
- **NDJSON** fits record-by-record streaming, yet `readLine()` is unbounded; cap record sizes and handle UTF-8/line framing properly.
- **CSV** supports quoting and embedded newlines; never replace real parsers with `split(",")` on general inputs.
- In **length-prefixed binary formats**, payloads can be skipped by offset after validating headers, lengths, EOF, and overflow.
- **Protobuf/Avro** require schema compatibility; **Parquet** can save actual I/O via column projection and row-group pruning when supported by readers.
- **Needed fields** include validation, authorization, schema versioning, currency, deduplication, and commit semantics—not just calculation operands.
- **Resource limits** must guard the entire pipeline: compressed/decompressed bytes, depth, tokens, records, queues, workers, deadlines, and accumulators.
- **Finishing reads is not committing**: publish results only per defined all-or-nothing/partial-success policies, backed by checkpoints and idempotency where needed.
- **Measurements justify complexity**. For small inputs, full typed binding stays easy to maintain; for massive streams, streaming projection can cut heap and GC dramatically.

In Data-Oriented Programming, the key question is not **“how many fields can we skip?”**, but **“which data is genuinely required for correctness, and how do we keep only that in memory at each stage?”**. When contracts, parser states, framing, ownership, and resource limits are explicit, partial reading and selective decoding become practical tools for scaling large data pipelines **without sacrificing correctness, security, or recoverability**.
