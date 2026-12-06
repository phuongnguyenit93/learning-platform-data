# Building Business Record Selection Conditions

> **Chapter:** Filtering and Routing  
> **Module:** DATA_PROCESSING  
> **Focus:** Turning business statements into clear, testable, and reconcilable filter conditions; not conflating out-of-scope records with invalid data records.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **validation** from **business selection**, duplicate detection, and data routing.
2. Write filter conditions as **predicates**, combining `AND`, `OR`, `NOT` and explicitly specifying precedence, boundaries, null values, time, and units.
3. Choose the order of normalization, validation, deduplication, filtering, joining, grouping, and aggregation stages so that results are correct.
4. Assign **reason codes to unselected records**, distinguish `SELECTED`, `OUT_OF_SCOPE`, `INVALID`, and `DUPLICATE`, and reconcile the groups.
5. Implement rules using **Java 17, Collections, and the Stream API**, test boundary cases, and recognize additional requirements in batch, streaming, and distributed processing.

## 1. What Is a Business Record Selection Condition?

**A business record selection condition** answers the question: *"Among meaningful and valid records, which records belong to the current task's scope?"*

For example, the business team requests:

> Generate a report of the total amount for transactions that are **paid**, **not test data**, occurred in **Vietnam**, via the **WEB or STORE** channel, have an amount of **100,000 VND or more**, and occurred on **2026-11-01 in UTC**.

From this statement, we identify the independent conditions:

| Condition | Field | Check | Notes |
| --- | --- | --- | --- |
| Paid | `status` | Equals `PAID` | `PENDING` is not considered a paid transaction |
| Correct country | `country` | Equals `VN` | Standard country code per the contract |
| Supported channel | `channel` | In `{WEB, STORE}` | `WEB OR STORE` condition, not both |
| Not a test event | `testEvent` | Equals `false` | Do not infer from the ID name or text in the description |
| Sufficient value | `amountVnd` | `>= 100_000` | The 100,000 boundary **is selected** |
| Correct date | `occurredAt` | `>= start` and `< end` | Half-open interval `[start, end)` |

A valid record with `status=PENDING` is still meaningful data; it simply **does not belong to this report**. Conversely, a record with `amountVnd=-1` may **violate the input contract** rather than simply being excluded for being below the 100,000 threshold.

Separating these two cases keeps the report from **conflating out-of-scope transactions with corrupted data**, protecting downstream steps such as normalization, joining, grouping, and aggregation.

## 2. Where Do Filter Conditions Sit in a Pipeline?

A controlled pipeline can follow this sequence:

~~~mermaid
flowchart LR
    A["Source / decode / parse"] --> B["Normalize"]
    B --> C{"Valid per contract?"}
    C -->|No| X["INVALID / quarantine"]
    C -->|Yes| D{"eventId already seen?"}
    D -->|Identical replay| Y["DUPLICATE"]
    D -->|Duplicate ID, conflict| X
    D -->|New event| E{"Within report scope?"}
    E -->|No| F["OUT_OF_SCOPE + reason"]
    E -->|Yes| G["SELECTED"]
    G --> H["Join / group / aggregate"]
    H --> I["Sink + reconciliation"]
~~~

The diagram is one option for the **example's contract**; the exact order may differ when sources, deduplication keys, or business dependencies change. However, the core rule is: **do not let unchecked data mix into calculations just because a `filter()` returns `true`**.

### 2.1. Four Non-Overlapping Outcomes

| Outcome | Meaning | Included in report revenue? |
| --- | --- | --- |
| `SELECTED` | Valid, unique, within scope | **Yes** |
| `OUT_OF_SCOPE` | Valid, unique, but does not meet selection rules | **No**, though not invalid data |
| `INVALID` | Violates contract, required fields, or has key conflict | **No**; requires separate data handling |
| `DUPLICATE` | Same already-known event with equivalent business content | **Do not count again** |

For a fully classified batch, each **record delivery** has only one primary outcome:

\[
N_{\text{input}} =
N_{\text{selected}} +
N_{\text{outOfScope}} +
N_{\text{invalid}} +
N_{\text{duplicate}}
\]

In streaming, there may also be `PENDING` when waiting for status verification or reference data. In that case, the equation must be extended and must specify **source scope, cutoff time, delivery count, and current state**. Do not add retry counters to the unique source record count and treat that as valid reconciliation.

### 2.2. Why Deduplicate Before Business Filtering?

Suppose the same event `E-01` is sent twice. If you only filter matching records and sum them, both deliveries may reach `sum` and double the revenue. A **dedup** step by `eventId` and the business contract usually needs to happen before aggregation.

You also need to check the **uniqueness scope of `eventId`**: an ID may be globally unique across the system or only unique per source. When an ID is only unique per source, the dedup key must also carry the source, such as `(source, eventId)`. If the same key has a different payload, **do not automatically pick the later arrival**; a revision/version policy or conflict classification is needed.

## 3. From Business Wording to Condition Expressions

### 3.1. Exact Logical Expression

For data that is **already valid and normalized**, the rule in section 1 is:

\[
\begin{aligned}
\text{select}(e) ={}&
 (e.status = \mathrm{PAID}) \\
& \land (e.country = \mathrm{VN}) \\
& \land (e.channel = \mathrm{WEB} \lor e.channel = \mathrm{STORE}) \\
& \land \neg e.testEvent \\
& \land (e.amountVnd \ge 100000) \\
& \land (start \le e.occurredAt < end)
\end{aligned}
\]

Where:

- `start = 2026-11-01T00:00:00Z`;
- `end = 2026-11-02T00:00:00Z`;
- timestamp data uses UTC `Instant`;
- monetary units are **whole VND** and have already passed contract checks.

**Do not interpret `WEB OR STORE` as `WEB AND STORE`.** A transaction typically has one channel and cannot simultaneously have `channel=WEB` and `channel=STORE`. Using `Set.contains()` is a clearer way to express this than a long chain of `||` operators.

### 3.2. AND, OR, NOT, and Parentheses

| Operator | Meaning | Example |
| --- | --- | --- |
| `&&` (AND) | All conditions must be true | `paid && isVietnam` |
| `||` (OR) | At least one condition is true | `web || store` |
| `!` (NOT) | Negates a boolean condition | `!testEvent` |
| `>=`, `<` | Threshold and boundary comparisons | `amountVnd >= 100_000` |
| `Set.contains(x)` | Belongs to an approved set of values | `allowedChannels.contains(channel)` |

In Java, `&&` has higher precedence than `||`, but **you should use parentheses** to express business intent:

~~~java
boolean selected = paid && isVietnam && (isWeb || isStore) && !testEvent;
~~~

If you omit parentheses and write `paid && isVietnam && isWeb || isStore && !testEvent`, an unpaid STORE transaction could slip through because the OR branch is no longer bound to all the preceding conditions.

### 3.3. Short-Circuit Evaluation

Java evaluates `&&` and `||` from left to right, stopping once the result is known. For example:

~~~java
boolean eligible = event != null
    && event.status() != null
    && event.status().equals("PAID");
~~~

`event.status()` is not called when `event == null`. However, **you should not rely on short-circuiting as the sole validation mechanism**: if the input is wrong or missing fields, return a **traceable error code** instead of silently treating null as an out-of-scope transaction.

### 3.4. Configuration Is Part of the Rule

Values such as the channel list, country, thresholds, and date range should not be buried across multiple pieces of code. They can be represented by a validated configuration:

~~~text
ruleId: high_value_paid_sales_v1
country: VN
allowedChannels: [WEB, STORE]
minAmountVndInclusive: 100000
fromInclusive: 2026-11-01T00:00:00Z
toExclusive: 2026-11-02T00:00:00Z
excludeTestEvents: true
~~~

This is a **design pattern**, not the lesson's YAML or a mandatory configuration format. In a real environment, you should attach `ruleId`, version, owner, effective date, and change history so that re-runs produce results matching the rule in effect at that time.

## 4. Boundaries to Define Before Writing `filter()`

### 4.1. Missing Data Differs from Out-of-Scope Data

| Value | Handling under the example contract |
| --- | --- |
| `status=PAID` | Can proceed to further evaluation |
| `status=PENDING` | Valid, but **OUT_OF_SCOPE** |
| `status=null` | **INVALID**, missing required information |
| `status=UNKNOWN_VALUE` | **INVALID** if outside the supported status set |
| `amountVnd=90_000` | Valid, but **OUT_OF_SCOPE** |
| `amountVnd=-1` | **INVALID** if the contract requires a positive amount |
| `occurredAt=null` | **INVALID**, cannot determine reporting period |

If the contract treats a new status as valid yet unselected, you must **update the valid status set** first; do not default unknown values to `PENDING` or `CANCELLED`.

### 4.2. Normalize Keys Before Comparing

You can normalize `" web "` to `WEB` and country code `"vn"` to `VN` if the contract allows it. Use `Locale.ROOT` to avoid depending on the machine's locale:

~~~java
static String canonicalCode(String raw) {
    return raw == null ? null : raw.trim().toUpperCase(Locale.ROOT);
}
~~~

However, **do not normalize all IDs by uppercasing** if `eventId` is case-sensitive: `"a1"` and `"A1"` may be two distinct IDs. Normalization rules **must be per-field**, not a single method imposed blindly on all data.

### 4.3. Numeric Boundaries and Units

"Value from 100,000 VND and up" means `>= 100_000`, not `> 100_000`.

- 99,999 VND: not selected;
- 100,000 VND: **selected**;
- 100,001 VND: selected if the remaining conditions hold.

If the data is in USD, has fractional amounts, or is stored in **cents**, do not compare it directly against a whole-VND threshold. You need a contract for currency, exchange-rate timestamp, and rounding rules; for money with fractional parts, `BigDecimal` with an explicit unit is usually preferable.

### 4.4. Half-Open Time Intervals

For the **2026-11-01 UTC** report:

\[
[2026\text{-}11\text{-}01T00{:}00{:}00Z,\;
 2026\text{-}11\text{-}02T00{:}00{:}00Z)
\]

In Java:

~~~java
boolean inWindow =
    !event.occurredAt().isBefore(fromInclusive)
    && event.occurredAt().isBefore(toExclusive);
~~~

| `occurredAt` | Falls within the requested UTC day? |
| --- | --- |
| `2026-10-31T23:59:59Z` | No |
| `2026-11-01T00:00:00Z` | **Yes** |
| `2026-11-01T23:59:59Z` | **Yes** |
| `2026-11-02T00:00:00Z` | No |

The `[start, end)` interval prevents two consecutive periods from double-counting an event at the exact boundary. If the business asks for "Vietnam date", you must specify the timezone such as `Asia/Ho_Chi_Minh` and **convert local date boundaries to `Instant`**; never equate a UTC day with a local day on your own.

### 4.5. Event Time vs. Ingestion Time

If an event occurs at 23:59 on 11/01 but arrives at the system at 00:05 on 11/02, **which date does it belong to**?

- Filtering by `occurredAt` (**event time**): belongs to 11/01.
- Filtering by arrival time (**ingestion time**): belongs to 11/02.

This is a business distinction, not just an implementation detail. In **streaming**, you also need policies for watermarks, allowed lateness, provisional/final results, and late-event adjustments. Never mark a late-arriving record as **INVALID** if it still satisfies the contract.

## 5. Predicates in Java Collections and the Stream API

In Java, `java.util.function.Predicate<T>` represents a function that takes a `T` and returns a `boolean`. A good predicate should be **side-effect-free**, semantically clear, and independently testable.

Example of configured conditions:

~~~java
Predicate<OrderEvent> paid =
    e -> e.status().equals("PAID");
Predicate<OrderEvent> inVietnam =
    e -> e.country().equals("VN");
Predicate<OrderEvent> supportedChannel =
    e -> Set.of("WEB", "STORE").contains(e.channel());
Predicate<OrderEvent> notTest =
    e -> !e.testEvent();
Predicate<OrderEvent> highValue =
    e -> e.amountVnd() >= 100_000;

Predicate<OrderEvent> selectedRule =
    paid.and(inVietnam)
        .and(supportedChannel)
        .and(notTest)
        .and(highValue);
~~~

**Illustrative snippet:** `OrderEvent` is an already-validated business record type; the time condition is omitted in this short example. The full program below includes the time condition and reason classification path.

Useful combinators:

- `a.and(b)`: requires both conditions to be true.
- `a.or(b)`: requires at least one of the two conditions to be true.
- `a.negate()`: negates the condition.
- `.filter(predicate)`: keeps elements evaluating to `true` in a Stream.
- `Collectors.partitioningBy(predicate)`: splits a dataset into `true`/`false` groups.

### 5.1. Filtering Records Differs from Routing Records

~~~java
List<OrderEvent> selected = validated.stream()
    .filter(selectedRule)
    .toList();
~~~

Using `filter()` alone like this **does not show where unselected records go**. If a full report and reasons are needed, classify using a function that returns a **structured decision**, then extract elements from the `SELECTED` group.

~~~java
record SelectionResult(OrderEvent event, boolean selected, String reason) {}

List<SelectionResult> decisions = validated.stream()
    .map(e -> new SelectionResult(
        e,
        selectedRule.test(e),
        selectedRule.test(e) ? "SELECTED" : "OUT_OF_SCOPE"
    ))
    .toList();
~~~

This example illustrates **retaining the decision**, though it calls `selectedRule.test(e)` twice. In real code, you should **evaluate once** and store the result; moreover, a generic `OUT_OF_SCOPE` reason is not enough for operators to know which condition failed. The program below uses a single classification function that returns the first reason in a deliberate order.

### 5.2. Rule Precedence and Exclusion Reasons

If an event is both `PENDING` and outside `VN`, it violates multiple conditions. To get a consistent primary reason, you can choose:

- **First-match exclusion:** check in a prioritized order; return the first reason.
- **Collect-all reasons:** keep all violated reasons when multidimensional analysis is needed.

Both approaches are valid if the rule is clearly documented. **Do not let `HashMap` iteration order or parallel worker order determine `reasonCode`**. If multiple reasons are needed, use a structured collection and distinguish **excluded record count** from **violation occurrence count**; the total reason count can exceed the record count.

## 6. Data Example: Building a Business Test Suite

**Context:** Filter events for the paid transactions report with value >= 100,000 VND on 2026-11-01 UTC. Records are assumed to have passed the decode/parse stage; the validation step still checks each field's validity.

| Row | ID | Status | Channel | Country | Amount (VND) | Test? | Timestamp / Outcome |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| R-01 | E-01 | PAID | WEB | VN | 150,000 | No | 11/01 01:00Z → **SELECTED** |
| R-02 | E-02 | PAID | STORE | VN | 120,000 | No | 11/01 10:00Z → **SELECTED** |
| R-03 | E-03 | PENDING | WEB | VN | 250,000 | No | 11/01 11:00Z → `NOT_PAID` |
| R-04 | E-04 | PAID | APP | VN | 250,000 | No | 11/01 12:00Z → `CHANNEL_NOT_ALLOWED` |
| R-05 | E-05 | PAID | WEB | TH | 180,000 | No | 11/01 13:00Z → `OUTSIDE_COUNTRY` |
| R-06 | E-06 | PAID | WEB | VN | 90,000 | No | 11/01 14:00Z → `BELOW_MIN_AMOUNT` |
| R-07 | E-07 | PAID | WEB | VN | 200,000 | Yes | 11/01 15:00Z → `TEST_EVENT` |
| R-08 | E-08 | PAID | STORE | VN | 400,000 | No | 11/02 00:00Z → `OUTSIDE_TIME_WINDOW` |
| R-09 | E-09 | PAID | WEB | VN | 100,000 | No | 11/01 23:59:59Z → **SELECTED** |
| R-10 | E-10 | PAID | WEB | VN | **-1** | No | 11/01 16:00Z → **INVALID** |
| R-11 | E-01 | PAID | WEB | VN | 150,000 | No | Same as R-01 → **DUPLICATE** |

For rows without special notes, the `occurredAt` field is a valid ISO-8601 string already parsed into an `Instant`.

**Expected results:**

| Outcome | Delivery Count |
| --- | ---: |
| `SELECTED` | **3** |
| `OUT_OF_SCOPE` | **6** |
| `INVALID` | **1** |
| `DUPLICATE` | **1** |
| **Total input** | **11** |

Value of selected transactions:

\[
150000+120000+100000=\boxed{370000\ \text{VND}}
\]

**11 = 3 + 6 + 1 + 1**. If you only count `selected=3` without knowing where the remaining eight records went, you cannot distinguish a **properly scoped report** from a **pipeline dropping data**.

## 7. Complete Java 17 Program: Single Source of Truth for Conditions and Reasons

The code below uses `record`, `List`, `Map`, `Set`, `Stream`, `Collectors`, and `Instant`. It:

1. Normalizes code fields allowed by the contract.
2. Validates data integrity.
3. Deduplicates by `eventId` and detects conflicts.
4. Evaluates business conditions with a fixed reason priority order.
5. Aggregates only `SELECTED` events.
6. Reconciles record counts across all branches.

Save as **BusinessFilteringDemo.java** and run on **Java 17 or later**:

~~~java
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class BusinessFilteringDemo {
    enum Outcome { SELECTED, OUT_OF_SCOPE, INVALID, DUPLICATE }

    record OrderEvent(
        String eventId,
        String status,
        String channel,
        String country,
        long amountVnd,
        Instant occurredAt,
        boolean testEvent
    ) {}

    record RuleConfig(
        String country,
        Set<String> channels,
        long minAmountInclusive,
        Instant fromInclusive,
        Instant toExclusive
    ) {}

    record Decision(
        OrderEvent event,
        Outcome outcome,
        String reason
    ) {}

    static String canonicalCode(String value) {
        return value == null ? null :
            value.trim().toUpperCase(Locale.ROOT);
    }

    // Controlled normalization; only trim ID, do not change case.
    static OrderEvent normalize(OrderEvent e) {
        if (e == null) {
            return null;
        }
        return new OrderEvent(
            e.eventId() == null ? null : e.eventId().trim(),
            canonicalCode(e.status()),
            canonicalCode(e.channel()),
            canonicalCode(e.country()),
            e.amountVnd(),
            e.occurredAt(),
            e.testEvent()
        );
    }

    // Report contract errors; DO NOT mark them as OUT_OF_SCOPE.
    static String validationError(OrderEvent e) {
        if (e == null) return "NULL_EVENT";
        if (e.eventId() == null || e.eventId().isBlank()) {
            return "MISSING_EVENT_ID";
        }
        if (e.status() == null ||
                !Set.of("PAID", "PENDING", "CANCELLED")
                    .contains(e.status())) {
            return "INVALID_STATUS";
        }
        if (e.channel() == null || e.channel().isBlank()) {
            return "MISSING_CHANNEL";
        }
        if (e.country() == null || e.country().isBlank()) {
            return "MISSING_COUNTRY";
        }
        if (e.amountVnd() <= 0) return "INVALID_AMOUNT";
        if (e.occurredAt() == null) return "MISSING_EVENT_TIME";
        return null;
    }

    // Single source of truth for selection condition and reasonCode.
    // null means all conditions are satisfied.
    static String exclusionReason(OrderEvent e, RuleConfig rule) {
        if (!e.status().equals("PAID")) return "NOT_PAID";
        if (!e.country().equals(rule.country())) {
            return "OUTSIDE_COUNTRY";
        }
        if (!rule.channels().contains(e.channel())) {
            return "CHANNEL_NOT_ALLOWED";
        }
        if (e.testEvent()) return "TEST_EVENT";
        if (e.amountVnd() < rule.minAmountInclusive()) {
            return "BELOW_MIN_AMOUNT";
        }
        if (e.occurredAt().isBefore(rule.fromInclusive())
                || !e.occurredAt().isBefore(rule.toExclusive())) {
            return "OUTSIDE_TIME_WINDOW";
        }
        return null;
    }

    static OrderEvent e(
        String id, String status, String channel, String country,
        long amountVnd, String when, boolean testEvent
    ) {
        return new OrderEvent(
            id, status, channel, country, amountVnd,
            Instant.parse(when), testEvent
        );
    }

    public static void main(String[] args) {
        RuleConfig rule = new RuleConfig(
            "VN",
            Set.of("WEB", "STORE"),
            100_000L,
            Instant.parse("2026-11-01T00:00:00Z"),
            Instant.parse("2026-11-02T00:00:00Z")
        );

        List<OrderEvent> input = List.of(
            e("E-01", "PAID", "WEB", "VN",
                150_000, "2026-11-01T01:00:00Z", false),
            e("E-02", "PAID", "STORE", "VN",
                120_000, "2026-11-01T10:00:00Z", false),
            e("E-03", "PENDING", "WEB", "VN",
                250_000, "2026-11-01T11:00:00Z", false),
            e("E-04", "PAID", "APP", "VN",
                250_000, "2026-11-01T12:00:00Z", false),
            e("E-05", "PAID", "WEB", "TH",
                180_000, "2026-11-01T13:00:00Z", false),
            e("E-06", "PAID", "WEB", "VN",
                90_000, "2026-11-01T14:00:00Z", false),
            e("E-07", "PAID", "WEB", "VN",
                200_000, "2026-11-01T15:00:00Z", true),
            e("E-08", "PAID", "STORE", "VN",
                400_000, "2026-11-02T00:00:00Z", false),
            e("E-09", "PAID", "WEB", "VN",
                100_000, "2026-11-01T23:59:59Z", false),
            e("E-10", "PAID", "WEB", "VN",
                -1, "2026-11-01T16:00:00Z", false),
            e("E-01", "PAID", "WEB", "VN",
                150_000, "2026-11-01T01:00:00Z", false)
        );

        Map<String, OrderEvent> firstById = new LinkedHashMap<>();
        List<Decision> decisions = new ArrayList<>();

        for (OrderEvent raw : input) {
            OrderEvent event = normalize(raw);
            String invalid = validationError(event);
            if (invalid != null) {
                decisions.add(new Decision(event, Outcome.INVALID, invalid));
                continue;
            }

            OrderEvent first = firstById.putIfAbsent(
                event.eventId(), event);
            if (first != null) {
                if (first.equals(event)) {
                    decisions.add(new Decision(
                        event, Outcome.DUPLICATE, "EXACT_REPLAY"));
                } else {
                    decisions.add(new Decision(
                        event, Outcome.INVALID, "EVENT_ID_CONFLICT"));
                }
                continue;
            }

            String reason = exclusionReason(event, rule);
            decisions.add(reason == null
                ? new Decision(event, Outcome.SELECTED, "SELECTED")
                : new Decision(event, Outcome.OUT_OF_SCOPE, reason));
        }

        List<OrderEvent> selected = decisions.stream()
            .filter(d -> d.outcome() == Outcome.SELECTED)
            .map(Decision::event)
            .toList();

        long outOfScope = decisions.stream()
            .filter(d -> d.outcome() == Outcome.OUT_OF_SCOPE)
            .count();
        long invalid = decisions.stream()
            .filter(d -> d.outcome() == Outcome.INVALID)
            .count();
        long duplicates = decisions.stream()
            .filter(d -> d.outcome() == Outcome.DUPLICATE)
            .count();

        long totalVnd = selected.stream()
            .mapToLong(OrderEvent::amountVnd)
            .reduce(0L, Math::addExact);

        Map<String, Long> excludedReasons = decisions.stream()
            .filter(d -> d.outcome() == Outcome.OUT_OF_SCOPE)
            .collect(Collectors.groupingBy(
                Decision::reason,
                TreeMap::new,
                Collectors.counting()
            ));

        // Classification invariant and known dataset results.
        if (input.size() !=
                selected.size() + outOfScope + invalid + duplicates
            || selected.size() != 3 || outOfScope != 6
            || invalid != 1 || duplicates != 1
            || totalVnd != 370_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        System.out.println("selectedIds=" +
            selected.stream().map(OrderEvent::eventId).toList());
        System.out.printf(
            "input=%d selected=%d outOfScope=%d invalid=%d duplicate=%d%n",
            input.size(), selected.size(), outOfScope, invalid, duplicates);
        System.out.println("totalSelectedVnd=" + totalVnd);
        excludedReasons.forEach((reason, count) ->
            System.out.printf("excluded.%s=%d%n", reason, count));
    }
}
~~~

Run:

~~~bash
javac BusinessFilteringDemo.java
java BusinessFilteringDemo
~~~

Expected output:

~~~text
selectedIds=[E-01, E-02, E-09]
input=11 selected=3 outOfScope=6 invalid=1 duplicate=1
totalSelectedVnd=370000
excluded.BELOW_MIN_AMOUNT=1
excluded.CHANNEL_NOT_ALLOWED=1
excluded.NOT_PAID=1
excluded.OUTSIDE_COUNTRY=1
excluded.OUTSIDE_TIME_WINDOW=1
excluded.TEST_EVENT=1
~~~

### 7.1. Program Boundaries

| Component | Responsibility | What Must Not Be Implicitly Assumed |
| --- | --- | --- |
| `normalize` | Trim whitespace, canonicalize codes per contract | Do not change case of `eventId` |
| `validationError` | Reject records failing schema and domain checks | Do not turn negative amounts into OUT_OF_SCOPE |
| `firstById` | Eliminate replays and detect ID conflicts | Do not blindly use `distinct()` without a clear key |
| `exclusionReason` | Consistent selection rules and exclusion reasons | Do not auto-fix errors or call external services |
| `Decision` | Record the path of each delivery | Do not equate delivery count with unique event count |
| `selected` | Sole input to aggregation | Do not include INVALID/OUT_OF_SCOPE in revenue |
| `excludedReasons` | Tally reasons for failing selection conditions | Do not sum multiple reasons as record counts when using collect-all |

Notably, **only a single function `exclusionReason()` serves as the source of selection rules**: if it returns `null`, the record is selected; if it returns an error code, the record is valid but out of scope. Consequently, the reason-tracking branch and the selection branch never drift apart when thresholds change.

### 7.2. Limitations of the Example

The program above demonstrates a **batch with typed in-memory data**:

- `OrderEvent` already has `long` and `Instant`. Raw records containing numeric strings or malformed timestamps must go through **decode/parse/validation** before constructing this type.
- `eventId` is assumed globally unique across sources; multi-source applications need an appropriately namespaced dedup key.
- `firstById` only protects within a single run and **is insufficient against replays across restarts** or across workers.
- `validationError` intentionally applies a sample status set `{PAID, PENDING, CANCELLED}`; a real system must confirm valid statuses with the producer, such as `REFUNDED`.
- Because the program only sums **the amounts of independent PAID events**, it does not model refunds, order status updates, or amendments to recorded transactions. Those problems require separate state and adjustment contracts.
- Parse errors, null records, out-of-policy timestamps, misconfigurations, or `long` overflow require explicit tests and error reporting in a real system.
- `selectedIds` reflects appearance order in the batch; it is not a guarantee of **global ordering** for streaming or parallel processing.

## 8. Common Logic Mistakes When Writing Conditions

| Error-Prone Practice | Consequence | Correct Practice |
| --- | --- | --- |
| Using `status == "PAID"` | Compares `String` references, not contents | `"PAID".equals(status)` or `status.equals(...)` after validation |
| Using `paid && web || store` without grouping | STORE may slip through even when not PAID | `paid && (web || store)` |
| Using `>` instead of `>=` | Wrongly excludes records exactly at the threshold | Confirm inclusive/exclusive boundary conditions |
| Using `end <= eventTime` in the wrong direction | Wrong time boundary | `!time.isBefore(start) && time.isBefore(end)` |
| Unintentionally using ingestion time instead of event time | Assigns late events to the wrong period | Specify the time basis explicitly |
| Using the machine's default timezone | Report dates differ across environments | Choose an explicit timezone and convert to `Instant` |
| Treating null as `false` and silently dropping | Hides data errors | Validation and dedicated error codes |
| Mixing different currencies against a VND threshold | Meaningless filter results | Convert units per contract or separate by currency |
| Calling DB/API inside per-record predicates | Results depend on external systems, adds latency | Join or fetch a validated reference snapshot |
| Predicates with side effects | Retries/parallelism can duplicate effects | Pure predicates; controlled side effects at the sink |
| Filtering then summing without deduplicating | Replayed transactions are double-counted | Dedup by a key with appropriate guarantees |
| Changing rules while a batch is running | A single batch has mixed filtering semantics | Pin version/config snapshot per run |
| Reporting only total selected count | No visibility into where remaining records went | Reconcile every outcome with `reasonCode` |

### 8.1. Pure Conditions and Repeatability

A predicate should return the same result for the **same record and same configuration**. Avoid writing:

~~~java
// Hard-to-control pattern: reference time changes on every call.
boolean eligible = event.occurredAt().isAfter(Instant.now().minusSeconds(3600));
~~~

This rule shifts as time passes. If the business genuinely needs "within the last 60 minutes", **capture `referenceTime` once per evaluation run or explicit window** and pass it into the function. In streaming, define whether the reference time is processing time or event time, along with the windowing policy.

## 9. Business Filtering in Batch, Streaming, and Distributed Processing

### 9.1. Batch

With a bounded batch, you can inspect all records, form subsets, reconcile, and then compute results:

- Pin `batchId`, data scope, `ruleVersion`, and reference catalog snapshot.
- Read all records and classify `INVALID`, `DUPLICATE`, `OUT_OF_SCOPE`, `SELECTED`.
- Store counts by reason; if severe errors occur, decide whether to **publish a partial report** or halt per contract.
- When re-running, use the same dataset and the same condition version to reproduce results; the sink must prevent duplicate side effects.

Optimize by reducing data before expensive join/aggregation steps **only when early filtering does not alter semantics**. For example, if a join is used to determine whether a record is valid, you cannot skip the join and assume passing records are valid.

### 9.2. Streaming

In streaming, a record can be evaluated as it arrives, with special attention to:

| Concern | Contract Must Specify |
| --- | --- |
| **Rule version** | When do rules change, and which version do in-flight records use? |
| **Event time** | Filter by when the event occurred or when the system received it? |
| **Watermark/window** | Which period is relatively complete, and how do late events adjust it? |
| **Duplicate/state** | How long are IDs retained to guard against late replays? |
| **State ordering** | Does a `PAID` event after `CANCELLED` require a valid sequence? |
| **Backpressure** | If the quarantine branch or downstream is slow, how are buffers and sources handled? |
| **Retry** | The same event may be re-evaluated; how does the sink handle idempotency? |

**Key point:** If the business selects "orders **currently** PAID" rather than "PAID payment events", the pipeline must **reconstruct order state in proper order** before filtering final status. Filtering individual events independently cannot replace handling state transitions like `PENDING → PAID → REFUNDED`.

### 9.3. Distributed

When multiple workers perform filtering:

- All workers must use **compatible rule versions, schemas, timezones, and reference data**.
- Normalize keys before partitioning if the key affects dedup/join.
- Do not assume `distinct()` on local data guarantees system-wide deduplication.
- Combine counts per partition and batch/window with **explicit identifiers** to avoid aggregating the same delivery multiple times.
- Check key skew, join cost, CPU/RAM, queues, and sinks.
- For monetary aggregations, enforce consistent units and uniform overflow/precision handling.

A faster pipeline is not better if the result is wrong because **one worker applied a different rule version** or duplicate records were counted across two partitions.

## 10. Designing a Test Suite for Selection Conditions

Every condition must be tested for **true**, **false**, **boundary**, and **error data**. A test suite must not consist solely of transactions guaranteed to be selected.

| Test Group | Sample Data | Expected Outcome |
| --- | --- | --- |
| Valid status | `PAID` | Continue evaluating remaining conditions |
| Out-of-scope status | `PENDING` | `NOT_PAID` |
| Missing/unsupported status | `null`/unknown code | `INVALID_STATUS` |
| Channel OR | `WEB`, `STORE` | Both channels proceed to evaluation |
| Other channel | `APP` | `CHANNEL_NOT_ALLOWED` |
| Other country | `TH` | `OUTSIDE_COUNTRY` |
| Test flag | `true` | `TEST_EVENT` |
| Amount below threshold | 99,999 VND | `BELOW_MIN_AMOUNT` |
| Amount at threshold | 100,000 VND | Selected if other conditions hold |
| Negative amount | -1 VND | `INVALID_AMOUNT` |
| Exact period start | 11/01 00:00:00Z | Inside window |
| Before period start | 10/31 23:59:59Z | `OUTSIDE_TIME_WINDOW` |
| Exclusive period end | 11/02 00:00:00Z | `OUTSIDE_TIME_WINDOW` |
| Replayed `eventId` | Same content | `DUPLICATE`, total unchanged |
| Same ID, different payload | Different amount or status | `EVENT_ID_CONFLICT` |
| Rule change | Threshold raised to 200,000 VND | New version present, compare before/after results |
| Source has no events | Empty dataset | `selected=0`; reconciliation succeeds |

### 10.1. Invariants Suitable for Automated Checking

1. **Complete classification:** each delivery receives exactly one primary outcome.
2. **No double counting:** inserting an exact replay does not change `totalSelectedVnd`.
3. **No invalid data in report:** adding a negative-amount record only increments `INVALID`.
4. **Exact boundaries:** 100,000 VND is selected; 99,999 VND is excluded.
5. **Non-overlapping time intervals:** an event right at the start of a day belongs to one day and not the previous day.
6. **Order independence for independent transactions:** shuffling unique events does not change the total when rules are well-defined.
7. **Intentional rule changes:** the same data and rule version yield the same result; rule changes have traceable impact.

With "keep **first record**" dedup on ID conflict, arrival order can affect which record is kept. Therefore invariant 6 must be restricted to **independent, non-conflicting** events; conflicts need an authoritative resolution policy or reconciliation halt rather than depending on arbitrary arrival order.

### 10.2. Metrics to Include on a Dashboard

| Metric | Question to Answer |
| --- | --- |
| `input_count` | How many records were received within the report scope? |
| `selected_count` | How many valid, unique events were selected? |
| `out_of_scope_count_by_reason` | Which reasons caused most records to be excluded? |
| `invalid_count_by_reason` | Are there anomalies in data quality or contract compliance? |
| `duplicate_count`, `conflict_count` | How many replays and ID conflicts occurred? |
| `selected_amount_vnd` | Total selected amount in the exact unit |
| `rule_version`, `contract_version` | Are all workers running the same rules? |
| `event_to_publish_latency`, `consumer_lag` | Are results fresh and keeping up with the source? |
| `cpu`, `heap`, `backlog`, `quarantine_storage` | Are filtering and error branches exhausting resources? |

**Do not treat a low `selected/input` ratio as proof of a bad data source**: the filter may be intentionally narrow. Inspect `INVALID` rate, `DUPLICATE` rate, missing data, and rule change history to evaluate quality.

## 11. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "A record failing the filter is an error record." | It may be valid but out of business scope. |
| "If the predicate returns false, we can drop the record without counting it." | Store the reason/reconciliation if the system requires explaining results. |
| "`WEB || STORE` never needs parentheses in any expression." | You must group logic properly with the remaining AND conditions. |
| "Null data can automatically default to `PENDING`." | Only if the contract explicitly defines null handling. |
| "A 100,000 VND threshold excludes transactions of exactly 100,000." | "From ... and up" includes the equality boundary. |
| "November 1 is always identical in every timezone." | UTC and local day boundaries can differ. |
| "Events arriving after the report date are invalid data." | Requires event-time semantics and a late-event policy. |
| "Two sources with the same ID definitely refer to the same event." | Requires global uniqueness scope or a source-qualified composite key. |
| "Enabling parallel streams always makes filters faster." | Introduces overhead, contention, state issues, and downstream limits. |
| "A `filter()` that calls an API is still pure." | Results depend on the API/timeouts; use snapshots, versioned caches, or separate dependency handling. |
| "The Java Stream API is distributed streaming." | It is an in-process Java data-processing API; it does not provide checkpoints, watermarks, or backpressure. |

## 12. Self-Check

### Questions

1. For the rule "PAID, WEB or STORE, in VN", why is `paid && web || store && vn` not equivalent to `paid && (web || store) && vn`?
2. A transaction has `amountVnd=100_000` and all other conditions are true. Is it selected? What about 99,999 VND?
3. Do `status=PENDING` and `status=null` have the same meaning when excluded from a payment report?
4. In the window `[2026-11-01T00:00:00Z, 2026-11-02T00:00:00Z)`, is an event at exactly `2026-11-02T00:00:00Z` selected?
5. A WEB event `E-01` is replayed intact twice. Why is calling `.filter()` alone insufficient to guarantee the correct total?
6. Two records share the same `eventId` but have different amounts. Can you default to taking the later record and treating the earlier one as a replay?
7. A batch has 11 records: 3 selected, 6 out-of-scope, 1 invalid, 1 duplicate. If the system reports selected=3, out-of-scope=5, invalid=1, duplicate=1, what must you do?
8. A dashboard shows selected record count dropped when the threshold changed from 100,000 to 200,000 VND. Why can you not conclude the source data is corrupted?
9. If the report uses Vietnam date instead of UTC date, what must change in the time condition?
10. If a transaction stream has events `PENDING → PAID → REFUNDED` for the same order, when is filtering individual `PAID` events insufficient to know the current status?

### Suggested Answers

1. Because `&&` has higher precedence than `||`; missing parentheses can allow one OR branch to bypass shared constraints. You must explicitly group **(WEB or STORE)**.
2. **100,000 VND is selected** because of `>=`; 99,999 VND fails with `BELOW_MIN_AMOUNT`.
3. **No.** `PENDING` can be valid but out of scope, whereas `null` violates a required field if mandated by the contract.
4. **No.** The exclusive end boundary `toExclusive` does not belong to the window.
5. Because `filter()` only evaluates conditions; you need **dedup/idempotency** so a replay does not contribute a second time.
6. **No.** That is a conflict requiring revision/version rules or investigation; do not pick arbitrarily by arrival order.
7. **Reconciliation failed** because 3 + 5 + 1 + 1 = 10, missing one record; you must trace it before publishing a complete report.
8. Changing the rule **changes the selection scope**. Compare by rule version and measure the invalid data rate independently.
9. Determine start/end boundaries in **`Asia/Ho_Chi_Minh`** and convert them to the corresponding `Instant`; do not default to the previous UTC day boundaries.
10. When you need the **final state of the order** rather than just counting events that were ever PAID; you must apply ordering/versioning and refund policies first.

## Key Takeaways

- **Selection conditions are a business contract:** clearly specify scope, logical operators, allowed values, numeric boundaries, and time boundaries.
- **Validation, deduplication, and business selection have distinct responsibilities**; valid out-of-scope data is not corrupted data.
- **Predicates should be pure, use fixed configuration/versions, and avoid depending on wall-clock time or uncontrolled external sources**.
- **Do not just `filter()` and forget records:** reconcile `SELECTED`, `OUT_OF_SCOPE`, `INVALID`, `DUPLICATE`, and their corresponding reasons.
- **Java Collections and the Stream API** are well suited for expressing filters and grouping over validated data, but do not replace tools that manage state, windows, backpressure, retries, or distributed processing.
- Across **batch, streaming, and distributed processing**, maintain consistency in **rule version, time, ordering, deduplication keys, state, and output correctness**.

In **DATA_PROCESSING**, a proper filter does not only select the desired records—it also clearly explains **why each record was or was not selected**. When conditions are expressed consistently and verifiably, downstream **normalization, filtering, transformation, joining, grouping, and aggregation** stages can produce trustworthy results.
