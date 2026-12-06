# Normalizing Whitespace and String Representations

> **Data Normalization · DATA_PROCESSING** — Before filtering, transforming, joining, grouping, and aggregating, a pipeline must standardize how it interprets strings arriving from CSV, JSON, databases, APIs, or events. Two values that look identical may contain **different whitespace or Unicode code points**; two values that look different may sometimes carry the same business code. This lesson guides you through building **per-attribute** normalization rules using Java Collections and the Stream API while preserving verifiability in batch, streaming, and distributed processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why leading/trailing whitespace, consecutive whitespace, control characters, and Unicode variants affect `equals`, `HashMap`, `join`, and `groupingBy`.
2. Distinguish `trim()`, `strip()`, `stripLeading()`, `stripTrailing()`, `isBlank()`, and whitespace replacement with regex in Java.
3. Distinguish Unicode normalization **NFC/NFD** from **NFKC/NFKD**, and know when not to automatically change representations.
4. Define separate normalization policies for **identifiers, statuses, display labels, free text, and sensitive data**, instead of using one function for everything.
5. Build a Java 17 pipeline that executes **normalize → validate → deduplicate → filter → join → aggregate**, collecting metrics for every stage.
6. Design consistent rules for batch, streaming, and distributed processing, including when changing normalization versions, re-running, or handling late events.

## 2. The Problem: Visual Equality Does Not Guarantee Data Equality

Consider these strings representing a customer ID:

```text
"C01"
" C01 "
"c01"
"C01\u00A0"          (has trailing U+00A0: NO-BREAK SPACE)
"C\u200B01"          (has U+200B in the middle: ZERO WIDTH SPACE)
```

A human might think they are the same code. However, the program compares `String.equals()` by string content, so they are different. For example:

```java
Map<String, String> regionByCustomer = Map.of("C01", "North");

regionByCustomer.get("C01");   // "North"
regionByCustomer.get(" C01 "); // null
regionByCustomer.get("c01");   // null
```

If order data uses `" c01 "` while the reference table uses `"C01"`, a string-key join will not match. If grouping by the `region` field produces `"Miền Bắc"`, `" Miền Bắc "`, and `"Miền  Bắc"`, the system may create **three groups** instead of one group as required.

However, not every pair of visually similar strings is allowed to be merged:

- Codes `"AB-01"` and `"AB01"` may represent two different items.
- Two person names that differ only in diacritics or capitalization may need to be preserved.
- Spaces in free text, addresses, expressions, or passwords can carry meaning.
- Invisible characters in identifiers may be caused by input errors or spoofing behavior; they should not be silently stripped without a business rule.

**Normalization** is applying a published set of rules to transform equivalent representations into a **canonical representation**. Rules must preserve field semantics and record values that cannot be safely normalized.

## 3. Types of Whitespace to Recognize

In Java, a string is a sequence of UTF-16 code units. Characters that look like "whitespace" to users are not always the same Unicode code point.

| Character | Unicode | Example source | Notes |
|---|---|---|---|
| Regular SPACE | `U+0020` | `" A "` | Standard space |
| TAB | `U+0009` | `"A\tB"` | Appears when reading TSV, copy/paste |
| LF / CR | `U+000A` / `U+000D` | Multi-line data | May be meaningful line breaks |
| NO-BREAK SPACE | `U+00A0` | Copied from web or editors | `strip()` does not remove this at boundaries in Java |
| NARROW NO-BREAK SPACE | `U+202F` | Narrow non-breaking space | Also needs a dedicated policy |
| IDEOGRAPHIC SPACE | `U+3000` | East Asian text | Can be handled by `strip()` |
| ZERO WIDTH SPACE | `U+200B` | Some content copied from the web | Invisible formatting character, not a regular space |
| ZERO WIDTH NO-BREAK SPACE/BOM | `U+FEFF` | Sometimes at the start of text | Distinguish file BOM from characters inside data |

**Three questions to decide separately:**

1. Should **leading/trailing whitespace be removed**? Usually yes for identifiers and enumerated/selected fields.
2. Should **consecutive internal whitespace be collapsed** into a single space? May be appropriate for display labels, but not necessarily for codes, names, or free text.
3. Should **invisible characters, non-breaking spaces, or control characters be removed**? Only when a rule exists and you have verified it does not accidentally merge two distinct values.

### `trim()` vs `strip()`

In Java:

```java
String text = "\u00A0  C01  \u00A0";

System.out.println("[" + text.trim() + "]");
System.out.println("[" + text.strip() + "]");
```

In this example, both methods **keep `U+00A0` at both ends**. The reasons differ:

- `trim()` removes leading/trailing code units with values no greater than `U+0020`; this is a legacy rule and does not handle all Unicode whitespace.
- `strip()` (Java 11+) uses `Character.isWhitespace` per Unicode, handling more whitespace types than `trim()` but **excluding** some non-breaking spaces such as `U+00A0` and `U+202F`.
- `stripLeading()` and `stripTrailing()` handle only one side, useful when a format specifies removing only left or right padding.
- `isBlank()` checks whether a string is empty or consists solely of characters recognized by `Character.isWhitespace`; a string containing only `U+00A0` is not necessarily considered blank.

To handle `U+00A0` at boundaries, you can **intentionally convert** it to a regular space and then call `strip()`, while also defining how to handle it when it appears **between** two characters.

### Regex and Unicode Whitespace

`String.replaceAll("\\s+", " ")` is often used to collapse whitespace. In Java regex, `\\s` defaults primarily to ASCII whitespace; to use Unicode character classes, you can enable the `UNICODE_CHARACTER_CLASS` flag:

```java
String input = "  Miền\u00A0   Bắc\t";
String cleaned = input.replaceAll("(?U)\\s+", " ").strip();
System.out.println(cleaned); // Miền Bắc
```

`(?U)` enables Unicode character class mode for the regular expression. This rule **can also replace line breaks**, so use it only when the contract permits flattening content into a single line. In particular, whitespace collapsing must run before/after Unicode handling and validation in the published order; do not arbitrarily "clean everything."

## 4. Unicode Normalization: Visually Identical Characters May Have Different Codes

An accented character can be encoded as **one precomposed code point** or **base letter + combining mark(s)**. For example:

```text
"Café"       : the character é may be U+00E9
"Cafe\u0301" : the letter e (U+0065) + combining acute accent (U+0301)
```

The two strings usually display identically, yet they are not necessarily equal under `String.equals()` before Unicode normalization.

Java provides `java.text.Normalizer`:

```java
import java.text.Normalizer;

String a = "Café";
String b = "Cafe\u0301";

System.out.println(a.equals(b)); // false
System.out.println(
    Normalizer.normalize(a, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(b, Normalizer.Form.NFC))
); // true
```

| Form | Meaning | When to consider |
|---|---|---|
| **NFC** | Canonical composition where possible | Suitable for unifying Unicode representations of valid text |
| **NFD** | Canonical decomposition | When needing to process base characters and combining marks separately |
| **NFKC** | Compatibility decomposition followed by canonical composition | Can merge compatibility characters into another representation; use only if business rules allow |
| **NFKD** | Compatibility decomposition | Suitable for specific search/transformation tasks, not the default for raw data |

**NFC** is a reasonable starting choice for many Unicode strings that must preserve accented characters. **NFKC/NFKD** can alter differences in font styling, symbols, width, or compatibility forms and thus can create **key collisions**. Do not apply NFKC to identifiers, proper names, or legal data without a decision from the data owner.

**Do not automatically strip Vietnamese diacritics** to create canonical forms for person names or place names. For example, `"Hòa"` and `"Hoa"` are not merely two spellings of the same value. Diacritic-insensitive search can be a **separate search index**, while the original value remains stored.

### Case Conversion and Locale

Calling `toUpperCase()`/`toLowerCase()` without passing a `Locale` can depend on the environment's default locale. For **ASCII technical codes** whose contract specifies case-insensitivity:

```java
String normalizedId = "c01".toUpperCase(Locale.ROOT); // C01
```

`Locale.ROOT` keeps the rule stable across machines. However, case conversion **is not a one-to-one transformation for all Unicode characters**; some characters expand into multiple characters when uppercased. Therefore, if a code is allowed to contain **only ASCII letters/digits/hyphens**, validate the allowed character set before changing case to avoid turning an out-of-domain string into a valid-looking new code.

Using `equalsIgnoreCase()` does not automatically solve Unicode equivalence, combining-mark normalization, or all language-specific casing rules. You must explicitly choose between **identifier comparison** and **natural-language comparison**.

## 5. One Normalization Function Does Not Fit All Fields

The contract should specify **which columns are modified**, **how they are modified**, **rejection conditions**, and **whether to retain the original value**.

| Field type | Suggested rule in example | What not to do automatically |
|---|---|---|
| `orderId`, `customerId` | Map listed non-breaking spaces to space, strip boundaries, require ASCII `[A-Za-z0-9-]+`, then uppercase with `Locale.ROOT` | Delete all internal spaces, convert non-ASCII characters into valid codes |
| `status` | Strip boundary whitespace, uppercase with `Locale.ROOT`, check membership in allowed set | Replace unknown statuses with `PAID` or ignore errors |
| Region label | Strip boundary whitespace, collapse consecutive Unicode whitespace, apply NFC | Strip diacritics, translate languages, or turn labels into identifier keys |
| Person/company name | May apply NFC and Unicode checks, but whitespace policy must be approved by the data owner | Strip diacritics, merge words, or alter spelling without keeping the original value |
| Multi-line address | Dedicated rules for newlines and spaces | Collapse all newlines into one space if structure must be preserved |
| Free text | Prefer preserving as-is; optionally create a secondary display/search copy | Delete punctuation, replace all whitespace, or implicitly "spell-check" |
| Passwords, signatures, tokens, auth codes | Preserve exact bytes/strings per the corresponding security protocol | Arbitrarily apply `strip()` or case folding |
| String-formatted money/dates | Strip boundaries per source format then parse into the designated type | Collapse or remove all spaces if doing so changes number/time meaning |

A common design stores simultaneously:

- **`rawValue`**: the original value received, for reconciliation and data remediation.
- **`canonicalValue`**: the value normalized under a specific rule, used for joins and grouping keys.
- **`normalizationVersion`**: the version of the rule applied.
- **`validationResult`**: accepted, rejected, or needing review with a specific error code.

Not every system must store every raw value forever. Retention periods and access permissions must match the data classification; the goal is **traceability**, without unnecessarily exposing data.

## 6. Step Order in the Pipeline

A reference sequence for **order IDs and customer IDs**:

```mermaid
flowchart LR
    A["Source: CSV / JSON / API / event"] --> B["Check type and null values"]
    B --> C["Normalize whitespace per field"]
    C --> D["Normalize Unicode form if allowed"]
    D --> E["Validate character set / value domain"]
    E --> F["Produce canonical key"]
    F --> G["Detect duplicates or conflicts"]
    G --> H["Filter, join, group, aggregate"]
    E -->|invalid| Q["Error record + reason code"]
    G -->|conflict| Q
```

Several important ordering choices:

1. **Check `null` first:** calling `strip()` directly on `null` throws a `NullPointerException`.
2. **Convert targeted whitespace before `strip()`:** for leading/trailing `U+00A0`, `strip()` alone is not enough.
3. **Validate ID against the allowed domain before uppercasing:** prevents unintended transformation of Unicode characters outside the code definition.
4. **Deduplicate on the normalized key:** `" o-01 "` and `"O-01"` must be detected as duplicates if the contract treats them as the same ID.
5. **Normalize both sides of a join with the same rule:** fixing only the order-side key without fixing the customer table key can still cause join misses.
6. **Preserve evidence before aggregating:** after `groupingBy`, individual raw values may no longer be visible; it becomes hard to trace dropped or multiplied records.

### Three Properties to Verify in a Normalization Function

- **Determinism:** the same value and the same policy version produce the same canonical value, independent of default locale or system clock.
- **Idempotence:** ideally `N(N(x)) = N(x)` for all valid canonical values. This ensures re-runs do not distort data.
- **No accidental merges:** if two distinct raw values normalize to the same key, there must be a policy determining whether they are **equivalent representations**, **duplicate records**, or **conflicts requiring handling**.

You cannot judge business correctness by these three properties alone. For example, a function that deletes all spaces is deterministic and idempotent, yet it turns `"AB 01"` into `"AB01"`, causing unintended collisions.

## 7. Java 17: Normalizing Strings Before Filtering, Joining, and Aggregating

The example below simulates an in-memory batch of orders and a customer lookup table. Normalization functions do not read the database, write logs, or mutate raw records in place; errors are recorded separately in the orchestration step.

**Sample contract:** `orderId`/`customerId` are case-insensitive ASCII alphanumeric/hyphen codes; `U+00A0` and `U+202F` are accepted as boundary spaces; internal `U+200B` is not silently removed. Region labels are Unicode text, normalized for whitespace and NFC while **preserving diacritics and casing**. Amounts are positive integer VND; dates follow `yyyy-MM-dd`; statuses are only `PAID`/`CANCELLED`. Duplicate `orderId` records in the batch keep one record if normalized contents match identically; conflicting duplicates require separate handling.

```java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class StringNormalizationDemo {
    record RawOrder(String orderId, String customerId,
                    String statusText, String amountText, String dayText) {}

    record Order(String orderId, String customerId,
                 String status, BigDecimal amount, LocalDate day) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Order order) implements ParseResult {}
    record Rejected(String code) implements ParseResult {}

    // Only replace the 2 published non-breaking characters; then strip boundary whitespace.
    static String stripKnownBoundarySpaces(String input) {
        if (input == null) return null;
        return input.replace('\u00A0', ' ')
                    .replace('\u202F', ' ')
                    .strip();
    }

    // Identifier key: check ASCII before converting to uppercase.
    static String normalizeId(String raw) {
        String value = stripKnownBoundarySpaces(raw);
        if (value == null || !value.matches("[A-Za-z0-9-]+"))
            return null;
        return value.toUpperCase(Locale.ROOT);
    }

    // Display label: collapse Unicode whitespace, use NFC form, preserve diacritics.
    static String normalizeRegion(String raw) {
        String value = stripKnownBoundarySpaces(raw);
        if (value == null) return null;
        String collapsed = value.replaceAll("(?U)\\s+", " ");
        String normalized = Normalizer.normalize(
            collapsed, Normalizer.Form.NFC);
        return normalized.isBlank() ? null : normalized;
    }

    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Rejected("NULL_RECORD");

        String orderId = normalizeId(raw.orderId());
        String customerId = normalizeId(raw.customerId());
        String status = stripKnownBoundarySpaces(raw.statusText());

        if (orderId == null)
            return new Rejected("INVALID_ORDER_ID");
        if (customerId == null)
            return new Rejected("INVALID_CUSTOMER_ID");
        if (status == null)
            return new Rejected("MISSING_STATUS");

        status = status.toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED"))
            return new Rejected("INVALID_STATUS");

        String money = stripKnownBoundarySpaces(raw.amountText());
        if (money == null || !money.matches("[0-9]+"))
            return new Rejected("INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(money);
        if (amount.signum() <= 0)
            return new Rejected("INVALID_AMOUNT");

        String dayText = stripKnownBoundarySpaces(raw.dayText());
        if (dayText == null) return new Rejected("MISSING_DAY");

        try {
            return new Accepted(new Order(orderId, customerId,
                status, amount, LocalDate.parse(dayText)));
        } catch (DateTimeParseException ex) {
            return new Rejected("INVALID_DAY");
        }
    }

    public static void main(String[] args) {
        // The same rule is applied to keys in the reference table.
        Map<String, String> rawRegions = Map.of(
            " c01\u00A0", " Miền\u00A0   Bắc ",
            "C02", "Nam"
        );
        Map<String, String> regions = new HashMap<>();
        for (var entry : rawRegions.entrySet()) {
            String key = normalizeId(entry.getKey());
            String region = normalizeRegion(entry.getValue());

            if (key == null || region == null
                    || regions.putIfAbsent(key, region) != null)
                throw new IllegalArgumentException(
                    "Invalid or duplicate customer reference");
        }

        List<RawOrder> input = List.of(
            new RawOrder(" O-01 ", " c01 ", " paid ",
                "100000", "2026-11-01"),
            new RawOrder("o-02", "C02", "PAID",
                "60000", "2026-11-01"),
            new RawOrder("O-03", "C01", "CANCELLED",
                "90000", "2026-11-01"),
            new RawOrder("O-04", "C99", "PAID",
                "20000", "2026-11-01"),
            new RawOrder("O-05", "C01\u200B", "PAID",
                "40000", "2026-11-01"),
            new RawOrder("O-06", "C01", "PAID",
                "abc", "2026-11-01"),
            new RawOrder("O-07", "c01", "paid",
                "20000", "2026-11-01"),
            new RawOrder(" O-01\u00A0", "C01", "PAID",
                "100000", "2026-11-01")
        );

        Map<String, Order> unique = new LinkedHashMap<>();
        List<String> invalid = new ArrayList<>();
        int parsedOk = 0, duplicate = 0, conflicting = 0;

        for (int i = 0; i < input.size(); i++) {
            ParseResult parsed = parse(input.get(i));
            if (parsed instanceof Rejected error) {
                invalid.add("row=" + (i + 1) + " " + error.code());
                continue;
            }

            parsedOk++;
            Order order = ((Accepted) parsed).order();
            Order previous = unique.putIfAbsent(order.orderId(), order);
            if (previous != null) {
                if (previous.equals(order)) {
                    duplicate++;
                } else {
                    conflicting++;
                    invalid.add("row=" + (i + 1)
                        + " CONFLICTING_DUPLICATE");
                }
            }
        }

        List<Order> paid = unique.values().stream()
            .filter(order -> order.status().equals("PAID"))
            .toList();

        List<Order> joined = paid.stream()
            .filter(order -> regions.containsKey(order.customerId()))
            .toList();

        Map<GroupKey, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                o -> new GroupKey(o.day(),
                    regions.get(o.customerId())),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    o -> new Totals(1L, o.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "raw=%d valid=%d invalid=%d duplicate=%d conflict=%d unique=%d%n",
            input.size(), parsedOk, invalid.size() - conflicting,
            duplicate, conflicting, unique.size());
        System.out.printf(
            "paid=%d unmatched=%d included=%d groups=%d%n",
            paid.size(), paid.size() - joined.size(),
            joined.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf(
                "%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(),
                e.getValue().count(),
                e.getValue().revenue().toPlainString()));

        invalid.forEach(System.out::println);
    }
}
```

**Expected output:**

```text
raw=8 valid=6 invalid=2 duplicate=1 conflict=0 unique=5
paid=4 unmatched=1 included=3 groups=2
2026-11-01 | Miền Bắc | 2 | 120000
2026-11-01 | Nam | 1 | 60000
row=5 INVALID_CUSTOMER_ID
row=6 INVALID_AMOUNT
```

Step-by-step explanation:

1. **`raw=8`:** there are eight input records, including extra whitespace, differing casing, and one duplicate.
2. **`valid=6`, `invalid=2`:** `O-05` contains `U+200B` inside `customerId` and is rejected; `O-06` contains amount `"abc"` and is rejected.
3. **`duplicate=1`:** the last record has ID `" O-01\u00A0"`, normalized to `O-01`, and matches the first record identically in content, so it is not added twice.
4. **`unique=5`:** five valid unique orders remain; one is `CANCELLED` and four are `PAID`.
5. **`unmatched=1`:** `O-04` has customer `C99` which does not exist in the reference table, so it is excluded from the inner join result.
6. **`included=3`:** the remaining three orders are aggregated into two groups, with total revenue `120000 + 60000 = 180000` VND.

**Branch reconciliation invariant:**

```text
raw = invalid + duplicate + conflict + businessFiltered
      + unmatched + included
    = 2 + 1 + 0 + 1 + 1 + 3
    = 8

SUM(group.count) = included = 3
SUM(group.revenue) = 120000 + 60000 = 180000
```

The amount of valid deduplicated `PAID` orders **before joining** is `200000` VND; the `20000` difference is order `O-04`, which lacks a matching reference customer. This must be documented when publishing the report, because correct normalization alone does not guarantee reference table completeness.

**Example limitations:** the policy "keep first by `orderId`, drop identical duplicates, isolate conflicting duplicates" fits a simple snapshot. If order versions or update/cancellation events exist, you must use `version`, effective timestamps, and adjustment rules. Here the reference table checks key conflicts after normalization; a production system should route invalid reference records to a dedicated handling stream rather than merely throwing an exception.

## 8. String Normalization and Correctness of Joins and Grouping

### 8.1. Both Sides of a Join Must Use the Same Contract

Suppose the order side applies `strip().toUpperCase(Locale.ROOT)`, while the customer side keeps the raw input string. Key `" c01 "` becomes `"C01"` on one side but remains `" c01 "` on the other; the join still fails.

Rules must specify the **exact key scope**: the same algorithm for the same code type and the same version. If sources assign different meanings to IDs, there should be an adapter converting source codes to a **controlled common key**, rather than merging arbitrarily.

### 8.2. Normalization Can Reduce the Number of Distinct Keys

For example:

| Raw value | Canonical code per contract | Consequence |
|---|---|---|
| `" O-01 "` | `O-01` | Duplicates an existing `O-01` |
| `"o-01"` | `O-01` | Requires duplicate/version check |
| `"O 01"` | Rejected | Contract disallows spaces in ID |
| `"O\u200B-01"` | Rejected | Do not silently strip invisible characters |
| `"O-01\u00A0"` | `O-01` | Non-breaking space handled explicitly at boundaries |

If normalization maps two values to the same `canonicalId`, that is a **collision requiring a policy**. It could be a valid redelivery, two sources sharing an ID, or conflicting records. Simply calling `distinct()` or `Collectors.toMap(..., (a,b)->a)` hides what happened without proper counters and error logs.

### 8.3. Distinguish Canonical Keys from Display Labels

A region might have `regionCode="NORTH"` and `regionName="Miền Bắc"`. When business rules allow, use the **stable code** as the join/group key, while the display name is a mutable attribute. If using the region name as the grouping key, you must strictly govern renames, diacritics, whitespace, and Unicode rules.

A report computed by `regionCode` can be presented using labels from a reference version, avoiding recomputation just because a region name's formatting was corrected.

## 9. When Should Whitespace Be Preserved As-Is?

Two consecutive spaces are not automatically an error. Consider:

- **Fixed-width formatted data:** some protocols use character positions to delimit fields.
- **Multi-line text:** newlines separate paragraphs or meaning; replacing them with one space loses information.
- **Addresses or legal descriptions:** spelling and punctuation may be part of an approved record.
- **Security codes and credentials:** digital signatures, tokens, or passwords must be preserved exactly per the authentication contract.
- **Natural language:** special whitespace, combining marks, and glyph forms may carry meaning in certain contexts.

For these fields, you can design **two representations**: the original for storage/official display and a canonical form for search or matching. Verify whether users are allowed diacritic-insensitive, case-insensitive, or whitespace-collapsed search; those features usually belong to **search policy**, not rules that mutate original data.

## 10. Batch, Streaming, and Distributed: Execution Differs, Contract Stays the Same

| Aspect | Batch | Streaming | Distributed Processing |
|---|---|---|---|
| **Source** | Files, snapshots, or bounded queries | Continuous events, possibly replayable | Multiple partitions/workers/nodes |
| **String normalization** | Applied before deduplication and join within a batch | Applied before key selection, partitioning, and state updates | Every worker must use the same version/rules |
| **Deduplication** | Can inspect entire snapshot | State by `eventId` or business key; retention/TTL | Same key must be routed consistently |
| **Grouping key** | Finite set of groups per batch | Key + window by event time | Partition/shuffle by canonical key |
| **Errors** | Error file/table tagged with `runId` | Dead-letter/side output, bounded retries | Aggregate errors across all workers |
| **Verification** | Snapshot + reconciliation totals | Replay, late events, watermarks, checkpoints | Verify results after partitioning and merging |

### 10.1. Streaming: Normalize Before Partitioning by Key

If events for the same customer have `customerId=" C01 "` and `"c01"`, partitioning on the raw string may route them to **two different partitions**. The system may maintain two separate states, corrupting totals when a single customer key is required.

A keyed stream should be structured as:

```text
Raw event
  -> parse + canonicalize customerId (fixed contractVersion)
  -> validate / quarantine
  -> deduplicate by eventId or business key
  -> keyBy(canonicalCustomerId)
  -> join / window / aggregate with state keyed by canonical key
  -> idempotent sink + reconciliation
```

Deduplication state and accumulated metrics must be managed under a time policy. If the source replays events after a checkpoint, normalizing the key alone is not enough to prevent double-counting. Reading progress, state, and sink must be coordinated; claiming `exactly-once` requires checking actual engine and connector guarantees.

### 10.2. Changing Normalization Version Can Shift State Placement

Suppose V1 treats `" C01 "` and `"C01"` as two distinct keys, while V2 merges them. When upgrading a stateful streaming job:

- Some old keys may require **state migration and merging**.
- `groupBy` or joins before/after the upgrade may produce different group counts.
- Stored data in the message log still carries the old representation; replaying under the new rules may produce different reports.
- If hash partitioning changes, events for the same customer may move to a different worker.

Therefore, you must **version the policy**, decide on migration or state rebuild from a defined source/snapshot, check before/after totals, and plan revisions to published reports. This is a **data contract and state** concern, not merely changing a `strip()` call.

### 10.3. Backpressure and the Cost of Normalization

String normalization incurs CPU cost, object allocation, and potentially memory overhead, especially when processing Unicode at scale. When source throughput exceeds processing capacity, the streaming engine needs **backpressure**, concurrency limits, and lag monitoring; in batch, measure throughput, heap/GC, and error counts.

You can avoid redundant work by normalizing **once at an appropriate boundary** and passing the canonical record to downstream joins/groups, rather than calling `strip()`/regex repeatedly across operators. For inputs larger than RAM, read sequentially or in chunks and retain only required state; using the `Stream API` does not by itself reduce the memory of `List` collections already loaded in full.

## 11. Designing Verification for String Normalization

Checking only that an input string "looks cleaner" is insufficient. A test suite should cover:

1. **Boundary whitespace:** test SPACE, TAB, `U+00A0`, `U+202F`, and other Unicode characters per the contract.
2. **Inter-word whitespace:** test multiple SPACEs, TABs, and newlines; verify which fields may collapse whitespace and which must preserve it.
3. **Unicode representations:** test `"Café"` and `"Cafe\u0301"`; both normalize to identical NFC without stripping diacritics.
4. **No accidental merges:** `"AB 01"`, `"AB01"`, `"AB\u200B01"` must be handled per policy, never silently becoming one ID.
5. **`null` and empty checks:** `null`, `""`, `"   "`, and all-NBSP strings must yield clear outcomes.
6. **Collisions:** two different records yielding the same post-normalization ID must be counted; data conflicts must be handled per rule.
7. **Idempotence:** running normalization again on an already-canonical value does not change it.
8. **Two-sided joins:** apply the same normalization contract to orders and customer table; track unmatched count and detect duplicate reference keys post-normalization.
9. **Grouping and totals:** `SUM(group.count)` equals accepted row count, `SUM(revenue)` equals the sum of amounts for that exact set.
10. **Versions and replay:** same snapshot and same version yield identical results; version changes produce an impact report prior to publication.

### Measuring Data Quality

Track explainable metrics:

| Metric | Meaning |
|---|---|
| `input_count` | Number of records received |
| `normalized_key_changed_count` | How many keys changed after normalization |
| `invalid_unicode_or_id_count` | How many records violated character set or identifier rules |
| `normalization_collision_count` | How many times different representations or rows mapped to the same key |
| `duplicate_identical_count` | Identical repeats after normalization |
| `conflicting_duplicate_count` | Records with the same key but different content |
| `unmatched_join_count` | Keys normalized yet still missing a reference record |
| `output_group_count` / `output_revenue` | Output scale and totals after processing |

Tag metrics with `sourceVersion`, `normalizationVersion`, `runId`, or time window. When storing sample invalid values, avoid leaking sensitive information into public logs; use source/offset identifiers or an appropriately access-controlled quarantine store.

### Example Verification Checks in Java

```java
String once = normalizeRegion("  Miền\u00A0  Bắc ");
String twice = normalizeRegion(once);
if (!Objects.equals(once, twice)) {
    throw new AssertionError("Normalization is not idempotent");
}

if (!"C01".equals(normalizeId(" c01\u00A0"))) {
    throw new AssertionError("Boundary whitespace normalization failed");
}

if (normalizeId("C\u200B01") != null) {
    throw new AssertionError("An invisible character was silently accepted");
}
```

This snippet uses methods defined in `StringNormalizationDemo` above (when placed in the same class or accessed with the proper class qualifier). These test only **a few selected cases** and do not replace a full test suite covering the Unicode domain or production contract.

## 12. Common Design Mistakes

- Using `trim()` and assuming all Unicode whitespace has been removed.
- Calling `strip()` on `null` and letting one malformed record crash the entire batch.
- Deleting all spaces inside IDs, causing two distinct business codes to become one.
- Using regex `\\s+` without specifying whether Unicode, TAB, NBSP, or newlines are included.
- Stripping all Vietnamese diacritics to "normalize," altering proper names or business labels.
- Applying NFKC across all fields without checking the risk of merging compatibility characters.
- Performing case conversion dependent on the default locale, causing two machines to normalize differently.
- Normalizing only one side of a join, or normalizing only new data while forgetting historical data.
- Using `distinct()` to deduplicate without distinguishing identical records from same-key conflicting records.
- Changing normalization rules in streaming without migrating state or evaluating partition-key impact.
- Silently dropping invalid records; reports still run while revenue is missing without clear cause.
- Normalizing free text, passwords, or digital signatures using rules meant for identifiers.

## 13. Self-Practice Exercises

1. Distinguish `trim()` and `strip()` when input contains `U+00A0`, `U+3000`, or TAB. Why are per-attribute rules still necessary?
2. How should `"Miền\u00A0   Bắc"` be normalized if it is a **region label**? What if it is **user text that must be stored verbatim**?
3. Why might `"Café"` and `"Cafe\u0301"` not be equal before NFC yet equal after NFC? Should diacritics be stripped so `"Cafe"` also equals them?
4. Given two `orderId`s `" AB-01 "` and `"AB-01"`, how should you distinguish an identical duplicate from a same-key record with a different `amount`?
5. Why is normalizing the key only on the order side insufficient when the customer table also receives raw data from another source?
6. If V2 normalization collapses additional whitespace forms that V1 did not, what can happen to existing state/windows in streaming?
7. Extend `StringNormalizationDemo` to store `normalizationVersion` and track `normalized_key_changed_count` while preserving reconcilable re-runs.
8. A source sends 1 million records across only 20 regions. How would you organize normalization and grouping to avoid holding the entire `List` in memory? Which error details must still be stored?
9. If a distributed pipeline runs two different ICU/Unicode versions or normalization rules across workers, how do you detect discrepancies and protect the correctness of joins, grouping, and aggregation?

**Key takeaway:** Normalizing whitespace and string representations is part of the **data contract**, directly affecting keys, joins, deduplication, group counts, and aggregation results. In Java, apply `strip`, Unicode regex, `Normalizer`, and `Locale.ROOT` under **per-field rules**; validate and record invalid values rather than blindly deleting characters. When scaling to batch, streaming, and distributed processing, keep the normalization version consistent and verify state, time windows, backpressure, error handling, and replayability.
