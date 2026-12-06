# Normalizing a Transaction List with Explicit Missing-Data Rules

## Practice Objectives

In this integrated practice exercise, learners will build a pipeline that processes a transaction list from raw data to an aggregated report. The focus is on **explicitly defining and enforcing how missing data is handled**, avoiding arbitrary default assignments that distort results.

After completing this exercise, learners can:

1. Distinguish **absent fields**, **`null` values**, **blank strings**, **missing-value placeholders**, and **present values that violate rules**.
2. Write a contract for each field: required or optional, normalization rules, allowed fallback values, limits, and error codes.
3. Design a pipeline consisting of read → normalize/validate → business filter → group/aggregate → reconcile, with a dedicated output for invalid records.
4. Implement a **Java 17** program with Java Collections and the Stream API, using `BigDecimal`, `Instant`, `Map`, `record`, `Optional`, or explicit result types where appropriate.
5. Reconcile input, accepted, filtered, and rejected record counts; verify totals without mixing currencies.
6. Build a test matrix covering missing values, boundary values, errors, duplicate data, late-arriving data, and reprocessing.
7. Explain the changes required when moving from an in-memory list to **batch, streaming, or distributed processing**.

This is a practice exercise for the **DATA_PROCESSING** module. The rules chosen in this exercise are an **illustrative contract** and must be replaced with the actual data and business contract in production deployments.

## 1. Context: Normalizing Transaction Data Before Computation

A system receives transactions from multiple sources: end-of-day CSV exports, events published through a broker, and point-of-sale APIs. Each source may represent data differently.

| Raw data scenario | Impact if not handled explicitly |
| --- | --- |
| Customer ID `" c-01 "` has whitespace / mixed case | One customer may be split into multiple groups. |
| `amount = "25.50"` is a string | Must validate format and domain before summing. |
| Missing `amount` key | Cannot infer the amount; must record an error with provenance. |
| `amount` key present with `null` value | Field exists, but the data is missing at the source. |
| `amount = "  "` | Whitespace-only string; different from an absent key. |
| `amount = "N/A"` | Placeholder representing missing data per source convention; not the number 0. |
| Missing `channel` | Contract may allow grouping under `"UNKNOWN"` while recording value provenance. |
| Missing `customerId` | Must not fabricate a synthetic customer if transactions must map to real customers. |
| `occurredAt` lacks a time-zone offset | Cannot determine a unique `Instant` without a time-zone rule. |
| `status = "CANCELLED"` | May be a valid transaction to exclude from revenue, not a malformed record. |

For example, if `"N/A"` is treated as `0` and aggregated, the report still shows a monetary figure, but no one knows data was lost. If every transaction missing `channel` is dropped, revenue statistics may be skewed by source. Therefore, **data decisions** must be separated from **business decisions**.

### 1.1. Expected Outputs

The exercise produces three independently meaningful branches:

```text
Raw transactions (Map<String,String>)
                  |
                  v
     [Classify missingness]
                  |
                  v
     [Normalize + validate]
              /         \
             /           \
         invalid        valid
           |              |
           v              v
  REJECTED + Issues  [Filter status]
                         /     \
                   CANCELLED   PAID
                       |         |
                       v         v
                    FILTERED  ACCEPTED
                                  |
                                  v
                       [Group by currency, channel]
                                  |
                                  v
                         [BigDecimal sum]
                                  |
                                  v
                        [Reconcile + report]
```

In this example, every input row is classified into exactly one of three branches: `REJECTED`, `FILTERED`, `ACCEPTED`. There is no silent deletion of invalid records via `.filter(Objects::nonNull)` without accounting for them.

## 2. Classifying Missing Data Before Writing Code

### 2.1. States to Distinguish

Suppose the input represents a record as a `Map<String, String>`:

```java
Map<String, String> absent = Map.of("transactionId", "T-01");
// Key "amount" is not present.

Map<String, String> presentNull = new java.util.LinkedHashMap<>();
presentNull.put("transactionId", "T-02");
presentNull.put("amount", null);
// Key "amount" exists, but value == null.

Map<String, String> blank = Map.of("amount", "   ");
// Key exists with a whitespace-only string.

Map<String, String> placeholder = Map.of("amount", "N/A");
// String representing missing data according to the contract.
```

In Java, `map.get("amount") == null` **does not distinguish** an absent key from a present key with a `null` value. `map.containsKey("amount")` must also be checked when that distinction matters for reconciliation.

| State | Signal after inspection | Example | Rule in this exercise |
| --- | --- | --- | --- |
| `ABSENT` | Key not present | Missing `amount` | Required field: reject; `channel`: use `UNKNOWN`. |
| `NULL_VALUE` | Key present, value is `null` | `amount = null` | Reject if required; `channel`: use `UNKNOWN`. |
| `BLANK` | Empty string after `strip()` | `customerId = "  "` | Reject if required; `channel`: use `UNKNOWN`. |
| `PLACEHOLDER` | A declared missing-value token | `"N/A"`, `"NULL"`, `"?"`, `"-"` | Reject if required; `channel`: use `UNKNOWN`. |
| `PRESENT` | Value not in the four categories above | `"25.50"` | Proceed to format and semantic validation. |

**Note:** tokens `"NULL"` or `"-"` may be valid data in another domain. They are treated as missing-data markers **only because this exercise's contract chose them for the fields being processed**. Do not reuse this rule across projects without verifying with the source.

### 2.2. Missing Data Is Not Malformed Data

`amount = "abc"` has a present value that cannot be parsed as a number. This case must carry error code **`INVALID_AMOUNT_FORMAT`**, distinct from **`REQUIRED_MISSING`**. Similarly, `amount = "0.00"` is validly formatted but outside the positive-money domain; that is **`AMOUNT_OUT_OF_RANGE`**.

Distinguishing error codes reveals whether to fix the parser, the source system, the contract, or business data. It also helps evaluate whether a normalization-rule update changes the rejection rate.

### 2.3. Do Not Conflate Nullability with Default Values

Three distinct meanings:

- **Not allowed to be missing:** `amount`, `transactionId`, `customerId`, `currency`, `status`, `occurredAt` must be present and valid.
- **Allowed to be missing with an explicit default:** `channel` is converted to `"UNKNOWN"` if it falls into any of the four missing states above.
- **Allowed to be missing without a default:** for fields such as `note` or `couponCode` in an extended system, `Optional.empty()` or an absent state may be used; do not arbitrarily choose `"UNKNOWN"` or `0`.

A default must be permitted by **business semantics**, not merely because a default prevents the code from throwing an exception.

## 3. Locking Down the Illustrative Transaction Contract

### 3.1. Input Schema

| Field | Input type | Required? | Normalization | Validation and handling |
| --- | --- | --- | --- | --- |
| `transactionId` | String | Yes | `strip()`, uppercase `Locale.ROOT` | Must match `T-[0-9]{2}`; missing or invalid → reject. |
| `customerId` | String | Yes | `strip()`, uppercase `Locale.ROOT` | Must match `C-[0-9]{2}`; missing or invalid → reject. |
| `amount` | String | Yes | `strip()` | Syntactically non-negative decimal, at most two decimal places; actual value must be `> 0` and `<= 1_000_000.00`. |
| `currency` | String | Yes | `strip()`, uppercase | Only `VND` or `USD`; missing → reject, **do not infer from source**. |
| `status` | String | Yes | `strip()`, uppercase | `PAID` or `CANCELLED`; invalid status → reject. |
| `occurredAt` | String | Yes | `strip()`, parse offset date-time | Must parse to `Instant` with an explicit time-zone offset; missing or invalid → reject. |
| `channel` | String | No | `strip()`, uppercase | `WEB`, `STORE`, `PARTNER`; if missing → `UNKNOWN` with default provenance; if present outside allowed set → reject. |

This is an **exercise using mock identifiers**, so the two-digit ID pattern, monetary cap, and two currencies only serve to construct illustrative scenarios. A real application must have an agreed schema, unit definitions, rounding conditions, and compatibility rules signed off by stakeholders.

### 3.2. Contract for `amount`

Accepted decimal grammar:

```text
(0|[1-9][0-9]*)(\.[0-9]{1,2})?
```

In a Java string literal, the backslash before the dot must be escaped as `\\.`. Examples:

| Raw amount | Format check | Domain check | Result |
| --- | --- | --- | --- |
| `"0.01"` | Valid | Valid | Accept. |
| `"1000000.00"` | Valid | Upper bound inclusive | Accept. |
| `"0"` or `"0.00"` | Valid | `<= 0` | Reject `AMOUNT_OUT_OF_RANGE`. |
| `"1000000.01"` | Valid | Exceeds upper bound | Reject `AMOUNT_OUT_OF_RANGE`. |
| `"-1.00"` | Invalid | Domain not checked | Reject `INVALID_AMOUNT_FORMAT`. |
| `"1.234"` | Invalid | Domain not checked | Reject `INVALID_AMOUNT_FORMAT`. |
| `"001.00"` | Invalid | Domain not checked | Reject `INVALID_AMOUNT_FORMAT`. |
| `"1e3"`, `"1,000.00"` | Invalid | Domain not checked | Reject `INVALID_AMOUNT_FORMAT`. |
| `"N/A"` | `PLACEHOLDER` | Domain not checked | Reject `REQUIRED_MISSING`. |
| `null` | `NULL_VALUE` | Domain not checked | Reject `REQUIRED_MISSING`. |

Do not use `double` to sum money. Constructing `BigDecimal` from a string preserves exact decimal values; `compareTo` compares values without requiring identical scale. Rounding and currency-conversion rules **are outside the scope of this illustrative pipeline**.

### 3.3. Contract for the Timestamp Field

`occurredAt` uses offset date-time syntax, for example:

```text
2026-01-01T08:00:00Z
2026-01-01T15:00:00+07:00
```

Both strings above represent the exact same `Instant`. The value `"2026-01-01T08:00:00"` has no offset and is therefore rejected under this contract. Do not attach the host server's time zone to "fix" missing offsets without a rule.

### 3.4. Routing Contract

After normalizing and validating **the entire record**:

1. If any required, format, domain, or allowed-value rule is violated → `REJECTED`.
2. If valid and `status == CANCELLED` → `FILTERED`; the transaction does not contribute to revenue.
3. If valid and `status == PAID` → `ACCEPTED`; participates in aggregation.
4. Missing `channel` is normalized to `UNKNOWN`, with `channelOrigin = DEFAULT_MISSING`.
5. `channel = "UNKNOWN"` sent by the source **is not accepted** as a normal value: the contract only allows `UNKNOWN` to be produced by the defaulting step, preserving clear data provenance.

Condition (5) is a deliberate choice for this exercise. In a real system, the data team might agree to accept `"UNKNOWN"` from the source and attach a different `origin`.

## 4. Pipeline Boundaries and Reconciliation Invariants

Steps in this exercise:

```text
[RawTxn]
   |
   +-- readField: ABSENT / NULL_VALUE / BLANK / PLACEHOLDER / PRESENT
   |
   +-- validate required / parse amount / parse time / validate enum
   |
   +-- outcome: Transaction or list of Issues
   |
   +-- status filter: CANCELLED -> filtered; PAID -> accepted
   |
   +-- group accepted by (currency, channel)
   |
   +-- sum amount with BigDecimal
   |
   +-- report: accepted, filtered, rejected, totals, imputation count
```

Because each raw transaction takes exactly one branch, we require:

\[
N_{\text{input}}
=
N_{\text{accepted}}+
N_{\text{filtered}}+
N_{\text{rejected}}
\]

When aggregating, sum only validated `PAID` records. **Do not add USD and VND into a single number.** For a given currency \(c\), the invariant is:

\[
\sum_{\substack{t\in accepted\\t.currency=c}} t.amount
=
\sum_{\substack{g\in groups\\g.currency=c}} total(g)
\]

For defaulted values, we also require:

\[
N_{\text{defaulted-channel}}
=
\left|\{t\in accepted\cup filtered : t.channelOrigin=DEFAULT\_MISSING\}\right|
\]

The counter in this example counts across **valid records**, consisting of accepted and filtered; rejected records might also be missing `channel` but are not counted toward successfully normalized transactions.

## 5. Structured Error Model Without Losing Evidence

The normalization result should express:

- Which records were accepted and what their normalized fields are.
- Which records failed, which field failed, and whether it was due to missingness or an invalid value.
- If an optional field received a default, **why** and **at which step**.
- Source position or reference for reprocessing.

In this example, `Issue(field, code, detail)` does not store the raw payload. `detail` contains the missing-state name or a short tag, avoiding accidental logging of sensitive values. A record with multiple errors returns **a list of issues**, not just the first error encountered. This allows detecting missing `amount` and invalid `customerId` simultaneously.

A `null` input at the list level differs from a `null` at the element level: calling `process(null)` is rejected as an API contract violation, whereas a `null` element inside the list is recorded as a `REJECTED` record so it does not abort the entire batch.

## 6. Java 17: Standalone Integrated Program

The following program uses standard Java 17; no external libraries are required. To practice, save it as `NormalizeTransactionPractice.java`, then compile and run it in a Java 17 environment suitable for your learning machine.

The example intentionally keeps input data as `Map<String,String>` because it must distinguish **absent keys** from **present keys with a null value**. In a real system, the CSV/JSON reader layer may parse into another model; the normalization layer must receive equivalent metadata so this distinction is not lost.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

public class NormalizeTransactionPractice {

    enum MissingKind {
        ABSENT, NULL_VALUE, BLANK, PLACEHOLDER, PRESENT
    }

    enum ChannelOrigin {
        SUPPLIED, DEFAULT_MISSING
    }

    enum TxStatus {
        PAID, CANCELLED
    }

    record FieldValue(String text, MissingKind kind) {}

    // Map preserves the ability to distinguish absent from present-null.
    record RawTxn(Map<String, String> fields) {}

    record Txn(
            String transactionId,
            String customerId,
            BigDecimal amount,
            String currency,
            TxStatus status,
            Instant occurredAt,
            String channel,
            ChannelOrigin channelOrigin
    ) {}

    record Issue(String field, String code, String detail) {}

    record Validation(Txn value, List<Issue> issues) {
        Validation {
            issues = List.copyOf(issues);
        }
        boolean isValid() {
            return value != null && issues.isEmpty();
        }
    }

    record Rejected(int inputIndex, List<Issue> issues) {
        Rejected {
            issues = List.copyOf(issues);
            if (issues.isEmpty()) {
                throw new IllegalArgumentException("rejection needs an issue");
            }
        }
    }

    record GroupKey(String currency, String channel)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byCurrency = currency.compareTo(other.currency);
            return byCurrency != 0
                    ? byCurrency : channel.compareTo(other.channel);
        }
    }

    record Report(
            List<Txn> accepted,
            List<Txn> filtered,
            List<Rejected> rejected,
            Map<GroupKey, BigDecimal> totals
    ) {
        Report {
            accepted = List.copyOf(accepted);
            filtered = List.copyOf(filtered);
            rejected = List.copyOf(rejected);
            totals = Collections.unmodifiableMap(new TreeMap<>(totals));
        }
    }

    private static final Pattern MONEY = Pattern.compile(
            "(?:0|[1-9][0-9]*)(?:\\.[0-9]{1,2})?"
    );
    private static final Pattern TX_ID = Pattern.compile("T-[0-9]{2}");
    private static final Pattern CUSTOMER_ID = Pattern.compile("C-[0-9]{2}");
    private static final BigDecimal MAX_AMOUNT =
            new BigDecimal("1000000.00");

    private static final Set<String> PLACEHOLDERS =
            Set.of("N/A", "NULL", "?", "-");
    private static final Set<String> CURRENCIES =
            Set.of("VND", "USD");
    private static final Set<String> CHANNELS =
            Set.of("WEB", "STORE", "PARTNER");

    static FieldValue readField(Map<String, String> fields, String key) {
        if (!fields.containsKey(key)) {
            return new FieldValue(null, MissingKind.ABSENT);
        }
        String raw = fields.get(key);
        if (raw == null) {
            return new FieldValue(null, MissingKind.NULL_VALUE);
        }
        String normalized = raw.strip();
        if (normalized.isEmpty()) {
            return new FieldValue(null, MissingKind.BLANK);
        }
        if (PLACEHOLDERS.contains(normalized.toUpperCase(Locale.ROOT))) {
            return new FieldValue(null, MissingKind.PLACEHOLDER);
        }
        return new FieldValue(normalized, MissingKind.PRESENT);
    }

    static String required(
            Map<String, String> fields,
            String key,
            List<Issue> issues
    ) {
        FieldValue field = readField(fields, key);
        if (field.kind() != MissingKind.PRESENT) {
            issues.add(new Issue(
                    key, "REQUIRED_MISSING", field.kind().name()
            ));
            return null;
        }
        return field.text();
    }

    static Validation normalize(RawTxn raw) {
        if (raw == null) {
            return new Validation(null, List.of(
                    new Issue("record", "NULL_ROW", "NULL_VALUE")
            ));
        }
        if (raw.fields() == null) {
            return new Validation(null, List.of(
                    new Issue("record", "MISSING_FIELDS_OBJECT", "NULL_VALUE")
            ));
        }

        List<Issue> issues = new ArrayList<>();
        Map<String, String> f = raw.fields();

        String id = required(f, "transactionId", issues);
        if (id != null) {
            id = id.toUpperCase(Locale.ROOT);
            if (!TX_ID.matcher(id).matches()) {
                issues.add(new Issue(
                        "transactionId", "INVALID_ID", "PATTERN"
                ));
            }
        }

        String customerId = required(f, "customerId", issues);
        if (customerId != null) {
            customerId = customerId.toUpperCase(Locale.ROOT);
            if (!CUSTOMER_ID.matcher(customerId).matches()) {
                issues.add(new Issue(
                        "customerId", "INVALID_CUSTOMER_ID", "PATTERN"
                ));
            }
        }

        String moneyText = required(f, "amount", issues);
        BigDecimal amount = null;
        if (moneyText != null) {
            if (!MONEY.matcher(moneyText).matches()) {
                issues.add(new Issue(
                        "amount", "INVALID_AMOUNT_FORMAT", "GRAMMAR"
                ));
            } else {
                amount = new BigDecimal(moneyText);
                if (amount.signum() <= 0
                        || amount.compareTo(MAX_AMOUNT) > 0) {
                    issues.add(new Issue(
                            "amount", "AMOUNT_OUT_OF_RANGE", "DOMAIN"
                    ));
                }
            }
        }

        String currency = required(f, "currency", issues);
        if (currency != null) {
            currency = currency.toUpperCase(Locale.ROOT);
            if (!CURRENCIES.contains(currency)) {
                issues.add(new Issue(
                        "currency", "INVALID_CURRENCY", "ALLOWED_VALUES"
                ));
            }
        }

        String statusText = required(f, "status", issues);
        TxStatus status = null;
        if (statusText != null) {
            try {
                status = TxStatus.valueOf(
                        statusText.toUpperCase(Locale.ROOT)
                );
            } catch (IllegalArgumentException invalid) {
                issues.add(new Issue(
                        "status", "INVALID_STATUS", "ALLOWED_VALUES"
                ));
            }
        }

        String occurredAtText = required(f, "occurredAt", issues);
        Instant occurredAt = null;
        if (occurredAtText != null) {
            try {
                occurredAt = OffsetDateTime.parse(
                        occurredAtText,
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME
                ).toInstant();
            } catch (DateTimeParseException invalid) {
                issues.add(new Issue(
                        "occurredAt", "INVALID_TIMESTAMP", "FORMAT"
                ));
            }
        }

        FieldValue channelField = readField(f, "channel");
        String channel;
        ChannelOrigin origin;
        if (channelField.kind() == MissingKind.PRESENT) {
            channel = channelField.text().toUpperCase(Locale.ROOT);
            origin = ChannelOrigin.SUPPLIED;
            if (!CHANNELS.contains(channel)) {
                issues.add(new Issue(
                        "channel", "INVALID_CHANNEL", "ALLOWED_VALUES"
                ));
            }
        } else {
            // This default is an explicit rule for an optional field.
            channel = "UNKNOWN";
            origin = ChannelOrigin.DEFAULT_MISSING;
        }

        if (!issues.isEmpty()) {
            return new Validation(null, issues);
        }
        return new Validation(new Txn(
                id, customerId, amount, currency,
                status, occurredAt, channel, origin
        ), List.of());
    }

    static Report process(List<RawTxn> source) {
        if (source == null) {
            throw new IllegalArgumentException("source must not be null");
        }

        List<Txn> accepted = new ArrayList<>();
        List<Txn> filtered = new ArrayList<>();
        List<Rejected> rejected = new ArrayList<>();

        for (int i = 0; i < source.size(); i++) {
            Validation result = normalize(source.get(i));
            if (!result.isValid()) {
                rejected.add(new Rejected(i, result.issues()));
            } else if (result.value().status() == TxStatus.CANCELLED) {
                filtered.add(result.value());
            } else {
                accepted.add(result.value());
            }
        }

        Map<GroupKey, BigDecimal> totals = accepted.stream()
                .collect(Collectors.groupingBy(
                        tx -> new GroupKey(tx.currency(), tx.channel()),
                        TreeMap::new,
                        Collectors.mapping(
                                Txn::amount,
                                Collectors.reducing(
                                        BigDecimal.ZERO, BigDecimal::add
                                )
                        )
                ));

        return new Report(accepted, filtered, rejected, totals);
    }

    static RawTxn raw(
            String id, String customer, String amount,
            String currency, String status, String time, String channel
    ) {
        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("transactionId", id);
        fields.put("customerId", customer);
        fields.put("amount", amount);
        fields.put("currency", currency);
        fields.put("status", status);
        fields.put("occurredAt", time);
        fields.put("channel", channel);
        return new RawTxn(fields);
    }

    // Create a copy missing only one key, preserving original data for fixtures.
    static RawTxn without(RawTxn row, String key) {
        Map<String, String> copy = new LinkedHashMap<>(row.fields());
        copy.remove(key);
        return new RawTxn(copy);
    }

    static boolean hasIssue(
            Report report, int index, String field,
            String code, String detail
    ) {
        return report.rejected().stream()
                .filter(r -> r.inputIndex() == index)
                .flatMap(r -> r.issues().stream())
                .anyMatch(i -> i.field().equals(field)
                        && i.code().equals(code)
                        && i.detail().equals(detail));
    }

    static void check(boolean actual, String label) {
        if (!actual) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        String utc = "2026-01-01T08:00:00Z";
        List<RawTxn> rows = new ArrayList<>();

        // 0..5: 5 valid PAID transactions and 1 valid CANCELLED.
        rows.add(raw(" t-01 ", "c-01", "100.00", "vnd",
                "paid", utc, " web "));
        rows.add(without(raw("T-02", "C-02", "25.50", "VND",
                "PAID", "2026-01-01T15:05:00+07:00", "WEB"), "channel"));
        rows.add(raw("T-03", "C-01", "20.00", "USD",
                "PAID", utc, "STORE"));
        rows.add(raw("T-04", "C-01", "9.00", "VND",
                "CANCELLED", utc, "WEB"));
        rows.add(raw("T-05", "C-03", "1.50", "VND",
                "PAID", utc, null));
        rows.add(raw("T-06", "C-03", "3.50", "VND",
                "PAID", utc, "  "));

        // 6..17: various missing or contract-violating cases.
        rows.add(without(raw("T-07", "C-01", "7.00", "VND",
                "PAID", utc, "WEB"), "amount"));
        rows.add(raw("T-08", "C-02", null, "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-09", "C-02", "   ", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-10", "C-02", "N/A", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-11", "  ", "10.00", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-12", "C-01", "0.00", "VND",
                "PAID", utc, "WEB"));
        rows.add(raw("T-13", "C-01", "8.00", "VND",
                "PAID", "bad-time", "WEB"));
        rows.add(null); // ArrayList can contain null.
        rows.add(raw("T-14", "C-03", "8.00", null,
                "PAID", utc, "WEB"));
        rows.add(raw("T-15", "C-03", "8.00", "USD",
                "UNKNOWN", utc, "WEB"));
        rows.add(raw("T-16", "C-03", "8.00", "VND",
                "PAID", utc, "MOBILE"));
        rows.add(raw("T-17", "C-03", "1.234", "VND",
                "PAID", utc, "WEB"));

        Report report = process(rows);

        check(rows.size() == 18, "input count");
        check(report.accepted().size() == 5, "accepted count");
        check(report.filtered().size() == 1, "filtered count");
        check(report.rejected().size() == 12, "rejected count");
        check(rows.size() == report.accepted().size()
                + report.filtered().size()
                + report.rejected().size(), "count reconciliation");

        check(hasIssue(report, 6, "amount", "REQUIRED_MISSING",
                "ABSENT"), "absent amount");
        check(hasIssue(report, 7, "amount", "REQUIRED_MISSING",
                "NULL_VALUE"), "null amount");
        check(hasIssue(report, 8, "amount", "REQUIRED_MISSING",
                "BLANK"), "blank amount");
        check(hasIssue(report, 9, "amount", "REQUIRED_MISSING",
                "PLACEHOLDER"), "placeholder amount");
        check(hasIssue(report, 10, "customerId", "REQUIRED_MISSING",
                "BLANK"), "blank customer");
        check(hasIssue(report, 11, "amount", "AMOUNT_OUT_OF_RANGE",
                "DOMAIN"), "zero amount");
        check(hasIssue(report, 12, "occurredAt", "INVALID_TIMESTAMP",
                "FORMAT"), "bad time");
        check(hasIssue(report, 13, "record", "NULL_ROW",
                "NULL_VALUE"), "null row");
        check(hasIssue(report, 14, "currency", "REQUIRED_MISSING",
                "NULL_VALUE"), "null currency");
        check(hasIssue(report, 15, "status", "INVALID_STATUS",
                "ALLOWED_VALUES"), "bad status");
        check(hasIssue(report, 16, "channel", "INVALID_CHANNEL",
                "ALLOWED_VALUES"), "bad channel");
        check(hasIssue(report, 17, "amount", "INVALID_AMOUNT_FORMAT",
                "GRAMMAR"), "bad amount precision");

        long defaulted = java.util.stream.Stream.concat(
                report.accepted().stream(), report.filtered().stream()
        ).filter(t -> t.channelOrigin() == ChannelOrigin.DEFAULT_MISSING)
                .count();
        check(defaulted == 3, "defaulted channel count");

        check(report.totals().size() == 3, "group count");
        check(report.totals()
                .get(new GroupKey("USD", "STORE"))
                .compareTo(new BigDecimal("20.00")) == 0, "USD total");
        check(report.totals()
                .get(new GroupKey("VND", "UNKNOWN"))
                .compareTo(new BigDecimal("30.50")) == 0,
                "VND unknown channel total");
        check(report.totals()
                .get(new GroupKey("VND", "WEB"))
                .compareTo(new BigDecimal("100.00")) == 0,
                "VND web total");

        // Reconcile totals within the same currency; do not add VND and USD.
        for (String currency : CURRENCIES) {
            BigDecimal fromRows = report.accepted().stream()
                    .filter(t -> t.currency().equals(currency))
                    .map(Txn::amount)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            BigDecimal fromGroups = report.totals().entrySet().stream()
                    .filter(e -> e.getKey().currency().equals(currency))
                    .map(Map.Entry::getValue)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            check(fromRows.compareTo(fromGroups) == 0,
                    "currency reconciliation: " + currency);
        }

        String summary = report.totals().entrySet().stream()
                .map(e -> e.getKey().currency()
                        + "/" + e.getKey().channel()
                        + "=" + e.getValue().toPlainString())
                .collect(Collectors.joining(", "));

        System.out.println("input=" + rows.size()
                + " accepted=" + report.accepted().size()
                + " filtered=" + report.filtered().size()
                + " rejected=" + report.rejected().size());
        System.out.println("defaultedChannel=" + defaulted);
        System.out.println("totals={" + summary + "}");
        System.out.println("CHECKS=PASS");
    }
}
```

Expected output:

```text
input=18 accepted=5 filtered=1 rejected=12
defaultedChannel=3
totals={USD/STORE=20.00, VND/UNKNOWN=30.50, VND/WEB=100.00}
CHECKS=PASS
```

This example **does not read files directly, make network calls, or write to a real sink**. The fixture data represents the output after a parser has extracted field names and string values. When connecting to a real source, check encoding, schema, and source metadata before constructing `RawTxn`.

### 6.1. Why Does `readField` Check `containsKey` First?

`Map.get` returns `null` both when a key is absent and when a key has a `null` value. For a contract that needs separate counts of `ABSENT` and `NULL_VALUE`, checking `containsKey` first preserves the root cause.

Using `LinkedHashMap` for the fixture has the added benefit of preserving insertion order for tracing during learning. In large systems, do not rely on the iteration order of a `HashMap` to define results. Input records must be immutably snapshotted or protected against concurrent modification throughout processing.

### 6.2. Why Validate Before Branching on Status?

A `CANCELLED` record can still contain an invalid amount or a missing `customerId`. Under the chosen contract, it must be reported as `REJECTED`, rather than skipping all checks whenever `status` is `CANCELLED`. Consequently, `FILTERED` contains only data that **complies with the contract** but is excluded by a business predicate.

If the business chooses a different policy—for example, not requiring `amount` on `CANCELLED` records—it must define a **status-dependent schema** and test it separately. Never silently waive validation without updating the contract.

### 6.3. Why Does `channelOrigin` Matter?

Two transactions with `channel = "UNKNOWN"` due to missing data can be grouped together in aggregations, yet evidence must be retained that this was a **default-assigned value**.

Other optional rules require similar provenance: `createdAt` falling back to ingest time, country inferred from a source code, or a reference value fetched from a cache. Without provenance, final metrics can mislead users into believing `"UNKNOWN"` was the original value sent by the source.

### 6.4. Limitations of the Illustrative Implementation

- No **deduplication by `transactionId`** or protection against replay from the source.
- No join with a customer catalog; only validates ID format, without verifying that the ID exists in a reference system.
- Does not model multi-version transactions, adjustments/refunds, valid negative amounts, or cross-currency conversion.
- No watermarks, windows, checkpoints, or sink commits.
- No constraints on total digit count, byte size, or memory quotas for oversized payloads; production needs limits to prevent unintended resource allocation.
- `RawTxn` wraps a mutable `Map`, which is convenient for building fixtures. At real boundaries, take a defensive copy and prevent concurrent mutation.
- `Rejected` stores a list index; in real batch/file/stream systems, also record file+line or topic+partition+offset, run ID, and version.

These limitations **are not hidden behind function names**. The exercise contract only guarantees classifying/normalizing/aggregating data already loaded into memory according to the rules in Section 3.

## 7. Reading Line-by-Line Results and Rejection Reasons

Based on the example fixture:

| Index | Characteristics | Outcome | Explanation |
| --- | --- | --- | --- |
| 0 | `" t-01 "`, `"c-01"`, `"vnd"`, `"paid"`, `" web "` | ACCEPTED | ID/status/channel normalized; `VND/WEB += 100.00`. |
| 1 | Missing `channel` key, `+07:00` timestamp | ACCEPTED | Defaulted to `UNKNOWN`, marked `DEFAULT_MISSING`; `VND/UNKNOWN += 25.50`. |
| 2 | `USD`, `STORE`, `20.00` | ACCEPTED | Separate total `USD/STORE += 20.00`. |
| 3 | Valid `CANCELLED` | FILTERED | Contributes no revenue. |
| 4 | Present `channel = null` | ACCEPTED | Defaulted to `UNKNOWN`; `VND/UNKNOWN += 1.50`. |
| 5 | Present `channel = "  "` | ACCEPTED | Defaulted to `UNKNOWN`; `VND/UNKNOWN += 3.50`. |
| 6 | Missing `amount` key | REJECTED | `REQUIRED_MISSING` + `ABSENT`. |
| 7 | `amount = null` | REJECTED | `REQUIRED_MISSING` + `NULL_VALUE`. |
| 8 | `amount = "   "` | REJECTED | `REQUIRED_MISSING` + `BLANK`. |
| 9 | `amount = "N/A"` | REJECTED | `REQUIRED_MISSING` + `PLACEHOLDER`. |
| 10 | `customerId = "  "` | REJECTED | `REQUIRED_MISSING` + `BLANK`. |
| 11 | `amount = "0.00"` | REJECTED | `AMOUNT_OUT_OF_RANGE`. |
| 12 | `occurredAt = "bad-time"` | REJECTED | `INVALID_TIMESTAMP`. |
| 13 | `null` element | REJECTED | `NULL_ROW`. |
| 14 | `currency = null` | REJECTED | `REQUIRED_MISSING` + `NULL_VALUE`. |
| 15 | `status = "UNKNOWN"` | REJECTED | `INVALID_STATUS`. |
| 16 | `channel = "MOBILE"` | REJECTED | `INVALID_CHANNEL`. |
| 17 | `amount = "1.234"` | REJECTED | `INVALID_AMOUNT_FORMAT`. |

The six valid transactions consist of 5 `PAID` and 1 `CANCELLED`. Total `VND` from accepted transactions is `100.00 + 25.50 + 1.50 + 3.50 = 130.50`; the `USD` portion is `20.00`. The `CANCELLED` record is not added to revenue.

**Do not produce a combined total of `150.50` and call it overall revenue**: the two currencies are different. If the business requires a converted total, you must add a sourced exchange rate, effective timestamp, precision, rounding rule, and reproducibility tests.

## 8. Testing Missing-Data Scenarios and Boundary Values

### 8.1. Mandatory Test Matrix

| Test | Input | Expected |
| --- | --- | --- |
| T01 | `process(List.of())` | All three branches and totals map are empty. |
| T02 | `process(null)` | `IllegalArgumentException` at the API boundary. |
| T03 | `ArrayList` containing a `null` element | One rejected with `NULL_ROW`. |
| T04 | `RawTxn(null)` | One rejected with `MISSING_FIELDS_OBJECT`. |
| T05 | Missing `amount` key | `REQUIRED_MISSING/ABSENT`. |
| T06 | Present `amount = null` | `REQUIRED_MISSING/NULL_VALUE`. |
| T07 | `amount = "   "` | `REQUIRED_MISSING/BLANK`. |
| T08 | `amount = "N/A"` | `REQUIRED_MISSING/PLACEHOLDER`. |
| T09 | `amount = "abc"` | `INVALID_AMOUNT_FORMAT`. |
| T10 | `amount = "0.00"` | `AMOUNT_OUT_OF_RANGE`. |
| T11 | `amount = "0.01"` | Accepted if other fields are valid. |
| T12 | `amount = "1000000.00"` | Accepted right at the upper bound. |
| T13 | `amount = "1000000.01"` | `AMOUNT_OUT_OF_RANGE`. |
| T14 | `amount = "1.234"` | `INVALID_AMOUNT_FORMAT`. |
| T15 | `amount = "001.00"` or `"1e3"` | `INVALID_AMOUNT_FORMAT` under the chosen grammar. |
| T16 | `transactionId = " t-01 "` | Normalized to `"T-01"`. |
| T17 | `customerId = null` | `REQUIRED_MISSING/NULL_VALUE`. |
| T18 | `customerId = "c_01"` | `INVALID_CUSTOMER_ID`. |
| T19 | `currency = " usd "` | Normalized to `"USD"`. |
| T20 | Missing `currency` key | `REQUIRED_MISSING/ABSENT`. |
| T21 | `currency = "EUR"` | `INVALID_CURRENCY`. |
| T22 | `status = " cancelled "` | Valid data, routed to `FILTERED`. |
| T23 | `status = "UNKNOWN"` | `INVALID_STATUS`. |
| T24 | Missing `channel` key | Assigned `UNKNOWN` + `DEFAULT_MISSING`. |
| T25 | `channel = null` | Assigned `UNKNOWN` + `DEFAULT_MISSING`. |
| T26 | `channel = "?"` | Assigned `UNKNOWN` + `DEFAULT_MISSING`. |
| T27 | `channel = " mobile "` | `INVALID_CHANNEL`. |
| T28 | Timestamps with `+07:00` and `Z` at the same instant | Both `Instant` results are equal. |
| T29 | Timestamp missing offset | `INVALID_TIMESTAMP`. |
| T30 | Single record with two required-field errors | `Issue` list contains both, not only the first error. |

Tests T01–T30 form an extended matrix. The `main` program above checks the core cases and **is not yet an executable suite covering all of T01–T30**. When migrating to JUnit, use `@ParameterizedTest`/`@MethodSource` to manage small cases and separate integration tests for parsers, databases, and sinks.

### 8.2. Do Not Build Invalid Fixtures Before Calling the Function

`List.of(null)` throws `NullPointerException` when constructing the list; that error does not test the function's handling of a `null` element. Use:

```java
List<NormalizeTransactionPractice.RawTxn> withNull =
        new java.util.ArrayList<>();
withNull.add(null);
NormalizeTransactionPractice.Report result =
        NormalizeTransactionPractice.process(withNull);
```

Similarly, `Map.of("amount", null)` throws because `Map.of` forbids null values. Use `LinkedHashMap` or another Map that permits null to simulate source data.

### 8.3. Testing Timestamp Cases

Beyond parsing, test cases are needed for:

- `2026-01-01T08:00:00Z` and `2026-01-01T15:00:00+07:00` must produce the same `Instant`.
- A timestamp without an offset must be rejected under this contract.
- For window `[08:00Z,09:00Z)`, a record at exactly `08:00Z` belongs to this window and a record at `09:00Z` belongs to the next window.
- If processing in local time, test DST transition times in a region that actually observes DST and never default to the machine's local time zone.

## 9. Reconciling Results and Invariant Properties

### 9.1. One-Record-One-Branch Partition

The count invariant `input = accepted + filtered + rejected` holds when each input row is processed exactly once and assigned a single outcome. If a downstream stage multiplies records due to a 1–n join or fan-out, do not apply this formula directly to that stage's output row count.

Useful metamorphic tests:

- **Add an invalid record:** `rejected` increases by one; group totals remain unchanged.
- **Add a valid `CANCELLED` record:** `filtered` increases by one; group totals remain unchanged.
- **Add a valid `PAID` record:** `accepted` increases by one; the corresponding group increases by the exact amount of the new record.
- **Permute input order:** totals by `(currency,channel)` remain unchanged here because `BigDecimal` addition is associative and order-independent.
- **Normalize casing/whitespace per the rules:** equivalent records yield identical normalized output.
- **Change an optional field from absent to null:** the normalized `channel` remains `UNKNOWN`; the original missing kind changes and must be preserved if the system reports counts per cause.

**Note:** in the sample program, `Txn` only stores `ChannelOrigin.DEFAULT_MISSING`, so it cannot distinguish the *specific missing kind* of `channel` after normalization. If a dashboard needs separate counts for `ABSENT`, `NULL_VALUE`, `BLANK`, and `PLACEHOLDER`, add `channelMissingKind` or emit metrics at the `readField` boundary before assigning defaults. Do not claim you can trace back the missing kind once that information has been discarded.

### 9.2. Verifying Totals Within the Same Currency

Before publishing a report, reconcile per currency:

```text
Currency VND:
  accepted rows = 4
  WEB            = 100.00
  UNKNOWN        = 30.50
  total VND      = 130.50

Currency USD:
  accepted rows = 1
  STORE          = 20.00
  total USD      = 20.00
```

To compare `BigDecimal` by numeric value, use `compareTo(...) == 0`. `equals` also checks `scale`, so `"1.0"` and `"1.00"` compare unequal under `equals` despite having the same numeric value.

### 9.3. Reconciling Rejected Data

Do not check only `rejected.size()`. Verify:

1. Every rejected record has at least one `Issue`.
2. Error codes belong to the published catalog and identify the responsible field.
3. Source position, contract version, detection timestamp, and a quarantine/remediation path are recorded in a real system.
4. No rejected record appears in the accepted list or in totals.
5. On retry, logical rejected cases are not multiplied if the same payload is simply replayed.

## 10. Missing-Data Rules and Report Fairness

A defaulting rule affects statistical meaning as well.

Suppose the `UNKNOWN` group jumps from 1% to 40% of total transactions after a parser change. Total revenue may still be accurate, but channel-level reporting loses explanatory power. Therefore, also track:

- `missingChannelRate`: fraction of valid records assigned the default channel.
- Missing rates segmented by source, schema version, day, region, and originating system.
- Number of records rejected due to missing `amount` and its share of total records.
- Breakdown by cause: `ABSENT`, `NULL_VALUE`, `BLANK`, `PLACEHOLDER`.
- Correlation between missingness and transaction status or ingestion source.

Do not assume missing records occur at random. For example, a partner omitting `channel` only on high-value transactions can skew channel revenue attribution. When a report drives decisions, readers need to know the `UNKNOWN` share and data coverage.

### 10.1. Required Missing Fields Must Not Be Imputed with Statistical Averages

Filling missing `amount` with the mean of valid transactions is **statistical imputation**, no longer syntactic normalization. That technique can be useful in certain analytics tasks, provided methodology, an imputed flag, uncertainty, and bias controls are present; it is inappropriate when a pipeline produces official transactional revenue figures.

Similarly, replacing a missing `customerId` with `"C-00"` can cause a synthetic customer to accumulate revenue from many people. Never fabricate business keys when the contract forbids it.

### 10.2. Null, Zero, and Unknown Are Three Different Values

- **`null`/missing:** no usable value is present.
- **`0`:** numeric value zero, when permitted by the business domain.
- **`UNKNOWN`:** a category representing missing information assigned by an explicit rule.

These representations differ in addition, filter predicates, statistical denominators, and publication semantics.

## 11. Filtering, Deduplication, and Normalization Must Have a Clear Order

The pipeline chose **normalize/validate first, filter by status second**. This ensures filtered records are valid records. When adding deduplication, choose its position to match the data contract.

For example:

```text
Raw input
  -> validate/normalize (error -> reject)
  -> detect duplicate/conflict (requires state)
  -> filter status (valid CANCELLED -> filtered)
  -> aggregate paid
```

Do not deduplicate using only `stream().distinct()` if `Txn.equals()` includes amount/time/channel while the business defines duplicates by `transactionId`. Same ID with different contents could be an **update**, a **conflict**, or **two accidental submissions**; there must be a policy.

### 11.1. Deduplication Matrix to Clarify

| Case | Decision to specify |
| --- | --- |
| Same `transactionId` and identical normalized payload | May be an exact replay; process once according to state/offset. |
| Same ID and newer version | May be a valid update; requires version ordering, correction, or retraction. |
| Same ID + same version but different payload | Conflict: preserve evidence and prevent arbitrary order-dependent "last wins" without a rule. |
| Two transactions with different IDs but same amount/customer | Do not treat as duplicates; multiple transactions can legitimately look identical. |
| Duplicate ID across two batches or partitions | Requires cross-batch/cross-partition state scope and retention long enough per SLA. |

The Java example in Section 6 **does not yet implement deduplication**. Feeding input containing two valid transactions with the same `transactionId` will sum both. That fits the illustrative scope, but is insufficient to claim duplicate-free revenue when a transaction source can replay.

## 12. Joining Reference Data After Normalization

When a transaction list must join with a customer or product table, normalizing keys before joining prevents `" c-01 "` and `"C-01"` from being treated as two different keys.

### 12.1. Join Contract

Before joining, verify:

- Key types and normalization rules on **both sides** are compatible.
- How many records exist per customer ID in the reference table (cardinality 1–1, 1–n, etc.).
- Whether unmatched cases must be dropped, quarantined, assigned `"UNKNOWN"`, or kept as null per policy.
- If the reference table is time-effective, join the version valid at `occurredAt`.
- No record missing `customerId` is silently joined to a default customer group.

A 1–n inner join can duplicate `amount`, producing wrong totals even though post-join records look valid. If each transaction is expected to match exactly one customer, verify key uniqueness in the catalog and reconcile row counts/totals after the join.

### 12.2. In-Memory Hash Join

For small reference tables, building a `Map<CustomerId,Customer>` index and looking up normalized transactions is typically more efficient than scanning the entire catalog per transaction. However, `Collectors.toMap` throws on duplicate keys unless a merge function is provided; avoid blindly merging with `(a,b) -> a` when duplicates indicate a data violation.

When the catalog exceeds RAM, use database indexes, partitioned joins, or distributed processing; account for timeouts, backpressure, missing reference data, and retry policies.

## 13. Applying to Batch Processing

In batch processing, sources are typically files or database chunks. A practical flow:

1. Verify file format, encoding, size, schema version, and checksum if available.
2. Read each record while retaining `sourceFile`, `lineNumber`, or offset in metadata.
3. Distinguish a field missing due to a parser error from one explicitly supplied as null by the source.
4. Normalize according to `contractVersion`, separating `accepted`, `filtered`, and `rejected`; record reasons.
5. Deduplicate within the batch or across batches if the source can deliver duplicates.
6. Join reference data and aggregate by the defined key.
7. Reconcile row counts, per-currency totals, quarantined record counts, and resources.
8. Write to staging, verify, and publish under the system's commit protocol.
9. Mark the batch ID/version as processed so reruns do not duplicate data.

### 13.1. An Empty Batch Can Be Valid

If a file contains only a header, total transactions is 0, `accepted=filtered=rejected=0`, and there are no total groups. This can be a valid batch. However, **the source failing to send a file** and **a valid empty file** are two distinct states; define SLAs and arrival checks accordingly.

When a batch has 100% missing required data, do not publish a zero report as if there were no transactions; retain rejected row counts and enforce appropriate stop/quarantine thresholds.

### 13.2. Chunked Processing

If a file contains tens of millions of records, you cannot always use `Files.readAllLines` or hold the full `List<RawTxn>`. You can process in chunks and accumulate into `Map<GroupKey, BigDecimal>`. Because `BigDecimal` addition is value-associative, merging partial totals within the same currency/channel yields the right total—**provided** no intermediate per-chunk rounding error occurs and no records are lost or duplicated.

However, deduplication state or `transactionId`-based update rules may need to span chunks. Do not treat chunking as a harmless transformation if business rules depend on order or keys repeat across chunks.

## 14. Applying to Streaming and Time Windows

For an event stream, records arrive over time and may be late or out of order.

- **Event time** comes from `occurredAt`; missing/invalid timestamps go to the error branch per contract, never silently replaced with `Instant.now()`.
- **Processing time** is when the worker processes the event; it differs from event time under network delay, retries, or backlog.
- **Watermark** estimates event-time progress and governs window closing in the framework.
- **Windows** may use half-open intervals `[start,end)`: an event at exact `end` belongs to the next window.
- **Late events** require a policy: update published results, route to a late branch, or hold within allowed lateness.
- **State** holds dedup keys, window totals, and join references; requires appropriate TTL and checkpointing.

A valid `PAID` event arriving after window close may be routed to a separate **late-data** branch; it is not necessarily a schema-invalid record. Thus, streaming pipeline metrics may include `late` or `retracted` alongside the three branches in the example.

### 14.1. Missing Timestamp Rules Should Not Be Silently Patched

If `occurredAt` is missing while the broker provides `ingestedAt`, the business might permit falling back to ingest time **with a provenance flag**. However, doing so alters window semantics, and a record from yesterday could be counted into today.

This exercise chooses to **reject missing timestamps** so revenue over time is not silently shifted. If extending the policy, add tests for windows, latency, defaulted-data metrics, and recovery.

### 14.2. Backpressure and Resources

Rejected or quarantined records also consume CPU, RAM, network, and storage. During an incident where a source sends 80% invalid records, the quarantine branch can become the bottleneck even when `accepted` is small.

To control this:

- Bound in-flight records, batch sizes, concurrent requests, and error-branch capacity.
- Track queue depth, retry rates, unique rejected counts, and wait times.
- Distinguish permanent data errors from transient timeouts; never infinitely retry schema errors or invalid amounts.
- Apply platform checkpoint/ACK protocols so records are not lost when the error branch backs up.

## 15. Moving to Distributed Processing

In a distributed system, each partition processes part of the source. Normalization choices must be consistent across all workers:

1. **Contract version:** all workers in a controlled run must share the same `PLACEHOLDER` definitions, amount domain, allowed channels, and time-zone rules.
2. **Partition key:** if deduplicating by `transactionId`, events with the same key must reach the same state owner or use a consistent distributed state mechanism.
3. **Partial aggregation:** sum by `(currency,channel)` and merge properly without mixing currencies.
4. **Commit/offset:** checkpoints must align with state, source, and sink; lost ACKs can trigger replay.
5. **Hot keys:** if most transactions missing `channel` become `UNKNOWN`, partitioning by `channel` can create a severe hot key.
6. **Versioned reference:** join reference data at the proper effective time, avoiding workers reading different versions.
7. **Repartition/shuffle:** measure network bytes and latency; bound memory/state and handle failures.
8. **Fencing:** an old worker that lost its lease must not keep writing results/offsets as the current owner.

`parallelStream()` on a single JVM does not replace these concerns. It can also alter execution order, and a poorly written shared stateful accumulator will corrupt reports. Before parallelizing, verify associativity of the combiner and output map correctness across multiple input orders.

## 16. Error Handling, Quarantine, and Untrusted Data

### 16.1. Decisions by Error Type

| Type | Example | Reference action |
| --- | --- | --- |
| Permanent record error | `amount = "N/A"`, `currency = null` | Reject/quarantine with error code; do not blindly retry. |
| Transient error | Reference-data lookup timeout | Bounded retry with backoff and idempotency. |
| Bulk contract failure | Source suddenly bumps schema version | Alert, pause, or quarantine the batch per policy. |
| Rule-recoverable omission | `channel` absent, contract permits default | Assign `UNKNOWN` and record `DEFAULT_MISSING`. |
| Key conflict | Same ID + version but different payload | Block or isolate conflict; do not pick arbitrarily. |
| Infrastructure failure | Storage full or broker unreachable | Throttle source, preserve state/ACK properly. |

The quarantine area may contain raw payloads, including personal information and untrusted strings. Enforce access control, encryption at rest and in transit, retention, and auditing; do not log full `Map.toString()` of failed records. Metadata containing index, error code, and contract version is usually sufficient for dashboards.

### 16.2. Reprocessing After Data Remediation

When the source resupplies a valid `amount` for a previously rejected record:

1. Link the fix to the old ID/offset or error case per source rules.
2. Validate under a predetermined contract version.
3. Apply dedup/correction policy so previously committed records do not double-count revenue.
4. Reconcile before/after: rejected decreases, accepted increases, and the corresponding group updates accurately.
5. Retain necessary audit trails for version and remediation reason.

If a schema failure stemmed from parser code, replaying large volumes under the same version must be tested against a representative source sample before bulk execution.

## 17. Observing Data Quality in Production

### 17.1. Recommended Metrics

| Metric | Meaning | Boundary note |
| --- | --- | --- |
| `input_records_total` | Records read by source/run. | Retries may cause attempt counts to differ from logical records. |
| `accepted_records_total` | Valid records entering aggregation. | Excludes filtered records. |
| `filtered_records_total` | Valid records excluded by status. | Do not treat filtered as schema errors. |
| `rejected_records_total` | Records failing validation. | Tag with stage, version, reason. |
| `missing_fields_total{field,kind}` | Missingness kind per field. | Count at `readField` before defaults erase detail. |
| `defaulted_fields_total{field}` | Fields filled by policy. | Do not treat defaulted values as original source values. |
| `invalid_field_total{field,code}` | Format/domain/allowed-value violations. | Never use raw values as metric labels. |
| `quarantine_backlog` | Unresolved error cases. | Enforce quotas, data age, and retention. |
| `duplicate_events_total` | Duplicates by chosen key/scope. | Distinguish replay from correction. |
| `publish_committed_total` | Outputs published after commit. | Do not count attempts as commits. |

When computing a missing rate:

\[
missingRate(field)=
\frac{\text{records with missing field}}{\text{observed records}}
\]

If the denominator is 0, the rate is **undefined**—do not default to 0% and conclude quality is good. The denominator must also share the agreed source, time window, and scope.

### 17.2. Tracking Source Characteristics

Segmenting statistics by `sourceSystem`, `schemaVersion`, `stage`, and `contractVersion` reveals which source changed behavior. Avoid using `customerId` or `transactionId` as metric labels due to high cardinality and potential data exposure; source IDs belong in access-controlled traces or quarantine records.

In business reports, display `UNKNOWN` revenue and rejected transaction counts separately. If rejection rates spike, consider attaching a data-quality status to the report rather than publishing a single total without coverage context.

## 18. Performance and Java Collections/Stream API Choices

The sample program holds the input list in RAM so learners can verify easily. At scale, notable costs include:

- **Parsing:** allocating `String`, `BigDecimal`, `OffsetDateTime`; measure CPU and allocations.
- **Map + record:** flexible when sources have absent fields, but `Map<String,String>` carries overhead; convert to a fixed-schema `Txn` after validation.
- **Result lists:** `accepted/filtered/rejected` are all retained; in large batches, split processing streams, write by chunk, or retain only aggregates per contract.
- **Grouping:** `TreeMap` maintains key order for predictable output, at `O(log K)` update cost for `K` groups. `HashMap` can be cheaper when order is not needed, sorting only at publication time.
- **High cardinality:** grouping by many fields or dynamic keys can cause state to grow rapidly.
- **Parallelism:** before using `parallelStream`, verify accumulators, associativity, shared mutable state, and correctness across input orders.
- **Network I/O:** if joining against a DB/API, use bounded pools and concurrency; never spawn unbounded parallel requests.

### 18.1. Optimizations Must Preserve Data Semantics

For example, replacing `BigDecimal` with `double` may speed up arithmetic while losing decimal precision. Dropping the `rejected` branch may boost apparent throughput while silently losing error data.

Only claim an improvement when comparing **the same input, contract version, accepted/filtered/rejected counts, and per-currency totals**, alongside reproducible throughput, latency, heap, and GC measurements.

## 19. Exercise Extension Roadmap

### Exercise 1. Separate Missing-Data Subtypes

Add `MissingKind` to `channel` metadata in `Txn`. When reporting, count `ABSENT`, `NULL_VALUE`, `BLANK`, and `PLACEHOLDER` separately across valid transactions. Prove that the sum of all missing subtypes equals `defaultedChannel`.

### Exercise 2. Optional Field Without a Default Value

Add `note` to `RawTxn` and `Txn` (using `Optional<String>` if appropriate). Preserve the distinction between "no note" and "empty note" if required by the contract. Do not include `note` in the grouping key; check for sensitive data in logs.

### Exercise 3. Status-Dependent Schema

Change the contract: `CANCELLED` transactions do not require `amount` but must have a cancellation reason. Redesign validation by status while keeping `amount` mandatory for `PAID`. Write test cases with multiple errors and reconcile all branches.

### Exercise 4. Deduplication by ID/Version

Add `version` and `eventId`. Distinguish exact replay, newer-version updates, and same-version conflicts. Block publication when unresolved conflicts exist; rerun with reversed input order to prove latest-record selection is deterministic.

### Exercise 5. Reference Join

Build a customer catalog using a `Map`. Write tests for missing IDs, duplicate catalog keys, and time-effective customer region changes. Reconcile pre/post-join record counts and per-currency totals.

### Exercise 6. Large Batches and Chunks

Replace the single list with multiple chunks. Incrementally update `totals`, emit errors via a side output, and release old chunks. Compare results with the original program, measure memory and CPU, and add cross-chunk dedup state.

### Exercise 7. Streaming Windows

Group by `currency`, `channel`, and `hourWindow`. Feed events at exact window start/end, late events, and replays after checkpoint. Document watermark rules, allowed lateness, corrections, and sink idempotency.

### Exercise 8. Property-Based Testing

Randomly generate raw lists (using a fixed seed) containing missing and invalid fields. Verify partition counts, absence of rejected records in totals, and invariance of group totals under input permutation. Keep a small hand-calculated reference table to avoid testing the algorithm only against itself.

### Exercise 9. Missing-Data Dashboard

Design a dashboard segmented by source and version: missing `amount` rate, rejected record count, transactions with defaulted channel, `UNKNOWN` revenue, latency, and quarantine backlog. Explain alert thresholds, zero-denominator handling, and label cardinality limits.

## 20. Practice Completion Checklist

- [ ] Clearly defined `ABSENT`, `NULL_VALUE`, `BLANK`, `PLACEHOLDER`, and `PRESENT`.
- [ ] Identified which fields are required, which are optional, and which defaults are permitted by business rules.
- [ ] Defined explicit behavior for `null` at list, element, and field levels.
- [ ] Avoided using `Map.get()` alone to distinguish absent from present-null when the contract requires distinguishing them.
- [ ] Never turned missing or invalid `amount` into `0`.
- [ ] Used `BigDecimal` for money; grammar, domain, scale, and currency are explicit.
- [ ] Normalized offset timestamps to `Instant` without guessing time zones.
- [ ] Normalized identifiers and labels consistently, with tests.
- [ ] Kept `ACCEPTED`, `FILTERED`, and `REJECTED` separate; every input takes exactly one branch within the example's scope.
- [ ] Retained index/metadata and at least one error code on every rejected record.
- [ ] Recorded provenance for defaulted fields; measured missingness before defaulting erases cause.
- [ ] Reconciled `(currency,channel)` totals against accepted records.
- [ ] Never summed different currencies directly.
- [ ] Tested empty input, null, blank, placeholder, negative numbers, lower/upper bounds, bad timestamps, and invalid statuses.
- [ ] Understood the example's boundaries regarding missing dedup, joins, checkpoints, and real sinks.
- [ ] Preserved state and metric consistency when scaling to batch/chunks.
- [ ] Defined event time, watermarks, late events, and retries when extending to streaming.
- [ ] Kept key/state ownership, generation, partitioning, and merge associative when scaling to distributed execution.
- [ ] Ensured quarantine/logs/audits do not leak sensitive payloads.
- [ ] Tracked contract versions and backward/forward compatibility tests when changing missing-data policies.
- [ ] Verified performance optimizations do not drop errors, corrupt totals, or lose lineage.

## Conclusion

**Normalizing a transaction list with explicit missing-data rules** is a core **DATA_PROCESSING** exercise. A pipeline's value lies not in turning every input into a processable Java object, but in **explicitly stating which data is trusted, which is defaulted by contract, which is excluded by business rules, and which must be rejected with a reason**. Combining Java Collections, the Stream API, `BigDecimal`, and structured result types enables learners to build verifiable aggregated reports. The same principles carry over when scaling to batch, streaming, distributed processing, state management, time windows, backpressure, failures, and safe result publication.
