# Combining AND, OR, and NOT Conditions Meaningfully

## 1. Why Can One Pair of Parentheses Break an Entire Pipeline?

In **DATA_PROCESSING**, after reading and normalizing data, a pipeline typically must **filter** eligible records, **route** them to different processing branches, and only then transform, join, group, or aggregate. Java Collections and the Stream API support these operations conveniently, but the result is only correct when the condition expression accurately reflects the business rule.

Suppose a delivery system has the requirement:

> Route active orders belonging to a domestic region, **with high priority or a VIP customer**, and **not suspected of fraud**, into the fast-processing lane.

The following expression easily appears when written hastily:

~~~java
boolean fast = isVip || priority >= 8 && !suspectedFraud;
~~~

Java evaluates `&&` before `||`, so the program interprets this as:

~~~java
boolean fast = isVip || (priority >= 8 && !suspectedFraud);
~~~

A VIP order flagged for suspected fraud still gets `fast = true`. Meanwhile, the actual business requirement needs:

~~~java
boolean fast = (isVip || priority >= 8) && !suspectedFraud;
~~~

This is a **semantic bug**, even though the code compiles and runs normally. Before implementing, you must determine what each condition means, how groups are combined, and how missing/invalid cases are handled.

Within the **Filtering and Routing** chapter, this lesson's goal is to translate business conditions into testable AND, OR, NOT expressions and integrate them into the pipeline without dropping records or misrouting them.

## 2. Understanding the Three Logical Operators Properly

Assume A and B are two well-defined conditions that both return `boolean` (only `true` or `false`).

| A | B | A AND B (`A && B`) | A OR B (`A \|\| B`) | NOT A (`!A`) |
| --- | --- | --- | --- | --- |
| false | false | false | false | true |
| false | true | false | true | true |
| true | false | false | true | false |
| true | true | true | true | false |

- **AND (`&&`)**: all required conditions must be true. For example, the order must be *active* **and** *in a valid region*.
- **OR (`||`)**: at least one condition is true. For example, prioritized if *VIP* **or** *priority score is 8 or higher*. OR in programming defaults to **inclusive OR**: both conditions being true still yields true.
- **NOT (`!`)**: inverts the result of **a well-defined condition**. For example, `!suspectedFraud` means "not flagged for suspected fraud" when `suspectedFraud` is a reliable boolean. It does not prove an order is safe when fraud suspicion data is missing.

The phrase "select VIP customers **or** high-priority customers" is sometimes meant by requirement authors as "only one of the two". That is **XOR**, different from inclusive OR. For booleans, XOR is expressed with `A ^ B` or `A != B`, but only use it when the business truly requires **exactly one** condition to hold.

### 2.1. Translating Prose into Condition Groups

Distinguish these statements:

| Requirement | Expression | Key Point |
| --- | --- | --- |
| Has A and B | `A && B` | Both are mandatory |
| Has A or B | `A \|\| B` | Both true is still accepted |
| Does not have A | `!A` | A must have well-defined boolean semantics |
| A, along with either B or C | `A && (B \|\| C)` | A is required for both branch B and branch C |
| A or B, but not C | `(A \|\| B) && !C` | C blocks **both** A and B |
| Neither A nor B | `!A && !B` | Equivalent to `!(A \|\| B)` |
| Not both A and B simultaneously | `!(A && B)` | Can still have A alone or B alone |

When a requirement uses "**and**", "**or**", "**except**", "**provided that**", "**if**", or "**unless**", the implementer should confirm the **scope** of each clause instead of chaining operators by intuition.

## 3. Precedence, Parentheses, and Short-Circuiting in Java

### 3.1. Operator Precedence

Among the logical operators considered here, Java evaluates syntactic precedence in this order:

1. `!` — NOT.
2. `&&` — AND.
3. `||` — OR.

Example:

~~~java
boolean result = a || b && !c;
// Equivalent to: a || (b && (!c))
// Not equivalent to: (a || b) && (!c)
~~~

With `a = true`, `b = false`, and `c = true`, the first expression returns true, whereas the parenthesized expression `(a || b) && !c` returns false. A test using only values where both expressions produce the same result can miss the bug; actively pick cases that **distinguish the two interpretations**.

**Convention to follow:** use parentheses to express business grouping even when you already remember operator precedence. Readers can verify the contract without mentally computing precedence.

### 3.2. Short-Circuiting Is Expression Evaluation Behavior, Not a Business Rule

In Java:

- For `A && B`, if A is false then B **is not evaluated**.
- For `A || B`, if A is true then B **is not evaluated**.
- `!A` takes the negation of A after A is evaluated.

This is useful for null checks before accessing values:

~~~java
boolean hasRegion = order != null
        && order.region() != null
        && !order.region().isBlank();
~~~

If `order == null`, the subsequent expressions do not execute. Writing them in the reverse order can cause a `NullPointerException`.

However, **do not rely on whether a filter invokes a function to perform side effects**. For instance, `isVip || sendAuditEvent(order)` would skip auditing VIP orders. If auditing is mandatory for every record, place it in a separate step rather than hiding it inside a predicate.

The `&` and `|` operators can also be applied to booleans in Java, but they **evaluate both sides**, unlike the short-circuit behavior of `&&` and `||`. Avoid substituting them arbitrarily, especially when one side may be null or incur query cost.

## 4. Negating the Right Scope: De Morgan's Laws

Two classic logical laws help read and verify complex expressions:

\[
\neg(A\lor B)=(\neg A)\land(\neg B)
\]

\[
\neg(A\land B)=(\neg A)\lor(\neg B)
\]

In Java booleans:

~~~java
!(isVip || priority >= 8)
// Equivalent to:
!isVip && priority < 8

!(isVip && priority >= 8)
// Equivalent to:
!isVip || priority < 8
~~~

These substitutions assume `priority` is a valid number with no undefined case requiring separate handling.

Distinguish:

- **Not (VIP or high priority):** must be both *not VIP* **and** *not high priority*.
- **Not (VIP and high priority):** only needs to be *not VIP* **or** *not high priority*.

If you mistakenly rewrite `!(A || B)` as `!A || !B`, an order with A = true and B = false will be handled wrongly: the left side is false, the right side is true.

**NOT requires an explicit scope.** For example, "not VIP **or** high priority" can be interpreted as `!isVip || high` or `!(isVip || high)`. Rewrite the requirement into an unambiguous sentence before translating it into code.

## 5. Null, Missing Fields, and Invalid Data Can Change the Meaning of NOT

Primitive Java booleans have two values, but data arriving from JSON, SQL, CSV, or streaming events can have a **missing field**, `null`, an empty string, wrong type, or an "unverified" state. Do not coerce them to false just so a NOT expression evaluates to true.

Suppose `suspectedFraud` means "flagged as suspicious by the fraud checker". Three business states must be distinguished:

| Source State | Meaning | Safe to Infer `!suspectedFraud`? |
| --- | --- | --- |
| `true` | Flagged as suspicious | No, must route to review |
| Valid checked `false` | Checked and not flagged | Can proceed to remaining conditions |
| Missing/null/no check result yet | Unknown or input error | **No**; route to pending check/quarantine per contract |

The Java example below guards the condition when using a nullable `Boolean`:

~~~java
Boolean fraudFlag = null; // Verification result not available yet.
boolean verifiedNotFraud = Boolean.FALSE.equals(fraudFlag);
// false when fraudFlag == null; does not pass through via !.
~~~

`Boolean.FALSE.equals(flag)` is only appropriate if the contract states that **only an explicit false** counts as "verified not suspicious". For JSON with missing keys, distinguishing missing from explicit null requires preserving presence from the parser; a single nullable `Boolean` may not suffice.

### 5.1. SQL Has Three-Valued Logic

In SQL, a comparison against `NULL` typically returns **UNKNOWN**, distinct from false. For example:

~~~sql
SELECT order_id
FROM orders
WHERE NOT (region = 'HCM');
~~~

Rows with `region IS NULL` typically **do not** appear, because `NOT UNKNOWN` is still UNKNOWN and `WHERE` only keeps rows whose condition evaluates to TRUE. In Java, the expression:

~~~java
boolean notHcm = !"HCM".equals(region);
~~~

returns true when `region == null`. Therefore, the same wording "not HCM" can yield different outcomes without an explicit null policy.

If the business wants to **explicitly include** records without a region, SQL can write `region IS NULL OR region <> 'HCM'`; if records missing a region should be quarantined, filter/route errors first instead of quietly sending them into a "non-HCM" branch.

Condition expressions must be tested under the **semantics of each technology**. SQL `AND`, `OR`, `NOT` follow three-valued logic with null; Java `&&`, `||`, `!` operate on booleans. Porting predicates across layers requires tests with the same boundary data.

## 6. Designing Filtering and Routing Rules from a Business Contract

The illustrative problem continues with normalized delivery orders. Each order has:

- `orderId`: unique order identifier.
- `region`: region code (HCM, HN, DN are domestic regions in the **example**; SG is another region still allowed on the standard route).
- `status`: `ACTIVE` or `PAUSED`.
- `vip`: whether the customer is verified VIP.
- `priority`: integer from 0 to 10.
- `suspectedFraud`: fraud suspicion state already checked by the source, with a valid boolean value.

Select **one and only one** route for each record:

| Route | Condition in Priority Order | Example Action |
| --- | --- | --- |
| **QUARANTINE** | Record fails schema, misses required fields, or has out-of-range values | Quarantine with reason; exclude from business processing |
| **REVIEW** | Valid record, but has the fraud suspicion flag set | Route to review workflow |
| **HOLD** | Not suspicious, but order is no longer ACTIVE | Hold; do not proceed with delivery |
| **EXPRESS** | ACTIVE order, not suspicious, domestic, **VIP or priority ≥ 8** | Fast processing |
| **STANDARD** | Remaining valid records | Standard processing |

Evaluation order is **part of the contract**: a VIP order with a fraud flag must go to REVIEW; an order missing `region` must go to QUARANTINE regardless of a high priority score. "First-match" branching ensures each order reaches only one route.

For the EXPRESS route, the full condition is:

\[
E=V\land \neg F\land A\land D\land (P\lor H)
\]

Where V = valid record; F = suspected fraud; A = ACTIVE status; D = domestic; P = VIP; H = priority ≥ 8. The parentheses clearly show that "VIP **or** high priority" sits inside the group of remaining mandatory conditions.

### 6.1. Examples Covering All Distinguishing Cases

| Order | Status | Region | VIP | Score | Suspicious | Expected Route | Reason |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| DH01 | ACTIVE | HCM | false | 9 | false | EXPRESS | Domestic, high priority |
| DH02 | ACTIVE | HN | true | 2 | false | EXPRESS | Domestic, VIP |
| DH03 | ACTIVE | SG | false | 9 | false | STANDARD | Not in selected domestic group |
| DH04 | PAUSED | HCM | true | 10 | false | HOLD | Not ACTIVE despite meeting priority conditions |
| DH05 | ACTIVE | HCM | true | 9 | true | REVIEW | Fraud flag blocks both VIP and high priority |
| DH06 | ACTIVE | *missing* | false | 8 | false | QUARANTINE | Missing required field |
| DH07 | ACTIVE | DN | false | 3 | false | STANDARD | Domestic but neither VIP nor high priority |
| DH08 | ACTIVE | HCM | false | 8 | false | EXPRESS | Score right on threshold 8 |
| DH09 | ACTIVE | HCM | false | 7 | false | STANDARD | Score below threshold 8 |

These records total **9 orders**: 3 EXPRESS, 3 STANDARD, 1 HOLD, 1 REVIEW, 1 QUARANTINE. A system that merely filters `express = true` and drops everything else lacks the information needed to reconcile orders on hold, under review, or quarantined.

## 7. Java 17: Building Meaningful Predicates and Total Routing

The code below uses Java Collections and the Stream API. Data has already undergone type parsing; the `valid` check guards required fields before comparisons in other branches run. Each order returns a single `Route` value, with no side effects inside predicates.

~~~java
import java.util.*;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class FilteringAndRouting {
    private FilteringAndRouting() {}

    enum Status { ACTIVE, PAUSED }
    enum Route { QUARANTINE, REVIEW, HOLD, EXPRESS, STANDARD }

    record Order(
            String orderId,
            String region,
            Status status,
            boolean vip,
            int priority,
            boolean suspectedFraud) {}

    private static final Set<String> DOMESTIC = Set.of("HCM", "HN", "DN");

    static boolean valid(Order o) {
        return o != null
                && o.orderId() != null
                && !o.orderId().isBlank()
                && o.region() != null
                && !o.region().isBlank()
                && o.status() != null
                && o.priority() >= 0
                && o.priority() <= 10;
    }

    static boolean express(Order o) {
        return valid(o)
                && o.status() == Status.ACTIVE
                && !o.suspectedFraud()
                && DOMESTIC.contains(o.region())
                && (o.vip() || o.priority() >= 8);
    }

    // First-match routing: only one Route per Order.
    static Route route(Order o) {
        if (!valid(o)) return Route.QUARANTINE;
        if (o.suspectedFraud()) return Route.REVIEW;
        if (o.status() != Status.ACTIVE) return Route.HOLD;
        if (express(o)) return Route.EXPRESS;
        return Route.STANDARD;
    }

    static Map<Route, Long> countByRoute(List<Order> input) {
        return input.stream()
                .collect(Collectors.groupingBy(
                        FilteringAndRouting::route,
                        () -> new EnumMap<>(Route.class),
                        Collectors.counting()));
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("DH01", "HCM", Status.ACTIVE, false, 9, false),
                new Order("DH02", "HN",  Status.ACTIVE, true,  2, false),
                new Order("DH03", "SG",  Status.ACTIVE, false, 9, false),
                new Order("DH04", "HCM", Status.PAUSED, true, 10, false),
                new Order("DH05", "HCM", Status.ACTIVE, true,  9, true),
                new Order("DH06", null,  Status.ACTIVE, false, 8, false),
                new Order("DH07", "DN",  Status.ACTIVE, false, 3, false),
                new Order("DH08", "HCM", Status.ACTIVE, false, 8, false),
                new Order("DH09", "HCM", Status.ACTIVE, false, 7, false));

        Map<Route, Long> counts = countByRoute(orders);
        for (Route route : Route.values()) {
            System.out.println(route + ": "
                    + counts.getOrDefault(route, 0L));
        }

        // Filter EXPRESS route separately when forwarding to its sink.
        Predicate<Order> isExpress = FilteringAndRouting::express;
        List<Order> expressOrders = orders.stream()
                .filter(isExpress)
                .toList();
        System.out.println("EXPRESS order count: " + expressOrders.size());
    }
}
~~~

Expected counts: `QUARANTINE: 1`, `REVIEW: 1`, `HOLD: 1`, `EXPRESS: 3`, and `STANDARD: 3`. With one route per order, the sum of counts must equal 9.

In practice, `region` and flags should be normalized and domain-validated upfront. For example, SG is chosen as a valid region code outside DOMESTIC; if the real system does not support SG, it must go to QUARANTINE first. A `suspectedFraud` field lacking a check result **must not** be defaulted to false merely to fit a `boolean` field in code. A missing-data state or policy must be added before constructing `Order`.

### 7.1. Combining with `Predicate.and()`, `or()`, `negate()`

Java's `Predicate<T>` lets you compose small, named, testable conditions:

~~~java
Predicate<FilteringAndRouting.Order> valid =
        FilteringAndRouting::valid;
Predicate<FilteringAndRouting.Order> active =
        o -> o.status() == FilteringAndRouting.Status.ACTIVE;
Predicate<FilteringAndRouting.Order> notFraud =
        o -> !o.suspectedFraud();
Predicate<FilteringAndRouting.Order> domestic =
        o -> Set.of("HCM", "HN", "DN").contains(o.region());
Predicate<FilteringAndRouting.Order> vip =
        FilteringAndRouting.Order::vip;
Predicate<FilteringAndRouting.Order> highPriority =
        o -> o.priority() >= 8;

Predicate<FilteringAndRouting.Order> expressRule =
        valid.and(active)
             .and(notFraud)
             .and(domestic)
             .and(vip.or(highPriority));

Predicate<FilteringAndRouting.Order> notExpress =
        expressRule.negate();
~~~

This snippet shows how to **construct** predicates; it can live in the same package or inside the class to access non-public nested types. `Predicate`'s `and()` and `or()` methods perform short-circuit combination; `negate()` negates **the entire composed predicate**. Putting `valid` first ensures later parts only operate on records with complete fields.

**Be careful with `notExpress`:** it means "not on the EXPRESS route", which includes **QUARANTINE**, **REVIEW**, **HOLD**, and **STANDARD** records. It does **not** mean "eligible for the STANDARD route". Therefore, to route safely, classify every record via `route()`; never use the negation of one business condition to automatically infer the opposite route.

## 8. Filtering Differs from Routing: Clarifying Output Semantics

**Filtering** generally answers the question "may this record continue through the current step?". With the Stream API:

~~~java
List<FilteringAndRouting.Order> fastLane = orders.stream()
        .filter(FilteringAndRouting::express)
        .toList();
~~~

A row dropped from `fastLane` is not necessarily an error record. It might belong on the STANDARD, HOLD, or REVIEW route. If a pipeline has only one `filter` without recording how many records left the stream, "absent" is easily misread as "no orders".

**Exclusive routing** picks **exactly one route** by priority order, like `route()`. You can use `groupingBy(FilteringAndRouting::route)` to form buckets or send each route to its corresponding sink. Routes like QUARANTINE and REVIEW have their own storage, monitoring, and retry criteria.

**Fan-out routing** lets **one record travel to multiple branches** when required by the contract—for example, an order undergoes business processing and is simultaneously sent to a quality-observability branch. In that case, you cannot require the sum of records **across all branches** to equal the source count, because one order can appear across multiple branches. You must distinguish **unique entities** from **forwarding deliveries**.

~~~mermaid
flowchart TD
    S["Parsed order"] --> V{"Valid?"}
    V -- "No" --> Q["QUARANTINE"]
    V -- "Yes" --> R{"Suspected fraud?"}
    R -- "Yes" --> F["REVIEW"]
    R -- "No" --> A{"ACTIVE?"}
    A -- "No" --> H["HOLD"]
    A -- "Yes" --> E{"Domestic AND (VIP OR priority >= 8)?"}
    E -- "Yes" --> X["EXPRESS"]
    E -- "No" --> T["STANDARD"]
~~~

The diagram puts validation and fraud checks ahead of other branches, letting reviewers directly compare priority order between code and contract.

### 8.1. Common Faulty Expressions

| Intent | Error-Prone Expression | Why Wrong? | Correct Expression per Example |
| --- | --- | --- | --- |
| VIP or high priority, but not fraud | `vip \|\| high && !fraud` | Fraud flag does not block VIP | `(vip \|\| high) && !fraud` |
| In neither group | `!vip \|\| !high` | Accepts records still in one group | `!(vip \|\| high)` |
| Requires ACTIVE and (VIP or high) | `active && vip \|\| high` | High can slip through even if inactive | `active && (vip \|\| high)` |
| Only valid standard orders | `!express` | Also includes REVIEW and QUARANTINE | `route(o) == STANDARD` |
| Exclude records missing region | `!"HCM".equals(region)` | Null is treated as "not HCM" | Validate region first, then classify |
| Keep all orders for audit but output only EXPRESS | `filter(express)` and discard the rest | Loses metrics for other routes | Route all records, then handle each route |

## 9. From Collections to Batch, Streaming, and Distributed Processing

### 9.1. Batch

In batch, you can filter and route an entire finalized snapshot. Store `ruleVersion`, reference data versions (e.g., region catalog), threshold parameters, and the `asOf` timestamp if predicates depend on time. Re-running with the same data and same rules must assign the same routes.

A common mistake is applying `filter` before a count used as a KPI **denominator**. If a metric requires "share of EXPRESS orders out of total valid orders", the denominator must be all **orders valid by definition**; you cannot use the rows remaining after `filter(express)` as the denominator. If invalid data is quarantined before computing the KPI, report quarantined count and reasons separately.

### 9.2. Streaming: Ordering, Windows, and State Changes

In streaming, an order's `status`, `priority`, or `suspectedFraud` can change with new events. The contract must decide whether to route **each event** or the **current order state**:

- If routing per event, each event receives its own route from its normalized payload; retries must avoid emitting the same event multiple times when the sink requires uniqueness.
- If routing order state, a new event can move the route from STANDARD to EXPRESS or from EXPRESS to REVIEW. The pipeline must handle updates, retractions, or corrections to previous counts per rule rather than merely incrementing the new bucket.
- When using time conditions ("within 15 minutes of receiving the order"), distinguish event time from processing time. Reading the system clock inside a predicate can route the same event differently on replay; timestamps and thresholds need reproducible definitions.

When computing KPIs over time windows, watermarks and late-event policies determine when results can be published or adjusted. **Watermarks do not replace** defining AND/OR/NOT conditions and missing-data states.

### 9.3. Distributed Processing and Backpressure

All workers/partitions must use the **same rule version, region catalog, and error-data policy**. If worker A treats the rule as `vip || high` while worker B uses `vip && high`, the same input set can produce different route distributions depending on partition.

Predicates should be pure functions over normalized data and a fixed version context. Avoid calling time-varying APIs inside every `filter`. If external verification is genuinely needed, isolate that step into timestamped/versioned input data, then apply routing rules to the confirmed state.

When the REVIEW or QUARANTINE sink slows down, other branches may experience **backpressure**, require separate queues, or throttle ingestion per policy. Never "shed load" by silently dropping records that do not match EXPRESS. Invalid events must go to a dead-letter queue (DLQ)/quarantine with key, reason, and sufficient metadata for inspection.

For recovery, source checkpoints/offsets must stay consistent with classification state and written outputs. When reprocessing an event, deduplication, upserts, or idempotent sinks must prevent duplicating side effects. **A correct predicate alone does not guarantee exactly-once output writes**.

## 10. Verifying Expressions, Precedence, and Invariants

A test suite needs **truth tables**, **boundary cases**, and **total-routing checks**, not just a few "happy path" orders.

| Case | Input Conditions | Expected |
| --- | --- | --- |
| OR left true, OR right false | VIP=true, priority=2, not suspicious | EXPRESS if ACTIVE, domestic, valid |
| OR left false, OR right true | VIP=false, priority=9, not suspicious | EXPRESS if other conditions hold |
| Both OR sides true | VIP=true, priority=9 | Still EXPRESS once when not suspicious |
| Both OR sides false | VIP=false, priority=7 | STANDARD when ACTIVE, valid, not suspicious |
| NOT applies to whole group | VIP=true, suspectedFraud=true | REVIEW even though VIP |
| Mandatory condition false | PAUSED, VIP=true, priority=10 | HOLD, not EXPRESS |
| Region scope | Valid SG, VIP=true, priority=10 | STANDARD per illustrative contract |
| Threshold | Priority=8 and priority=7 | 8 meets threshold, 7 does not |
| Missing field | region=null, otherwise eligible priority | QUARANTINE |
| Wrong data type | JSON priority="high" | Parse/validation error, do not coerce arbitrarily |
| Null fraud flag | Check result not available yet | Do not treat as false; error/pending branch |
| Changed input order | Reversed order list | Each `orderId` still receives the same route |
| Re-sent same event | Retry due to network error | Does not increase unique order count per route |
| Rule version change | Threshold from 8 to 9 | Treated as new rule version, report impact |

**Useful invariants for exclusive routing:**

1. Every record deduplicated by source key must receive **exactly one** route or a traced error state per contract.
2. `N_input = N_quarantine + N_review + N_hold + N_express + N_standard` counted with the same observation unit and source scope.
3. No fraud-suspected order in EXPRESS; no non-ACTIVE or non-domestic order in EXPRESS.
4. All EXPRESS orders are valid and satisfy `(VIP || priority >= 8)`.
5. Routing of an order does not change with processing order if data, rule version, and parameters are unchanged.
6. Under retries, business-key aggregations and post-commit sink state must equal a single successful processing.

### 10.1. Property-Based Testing and Java Examples

Property-based tests can generate all combinations of `vip`, `suspectedFraud`, `status`, `domestic`, priority scores on both sides of the threshold, and missing-data states. Comparing against an approved decision table catches misplaced `&&`/`||` parentheses.

~~~java
// Placed in the FilteringAndRouting class or an appropriate test environment.
Order vipFraud = new Order(
        "T01", "HCM", Status.ACTIVE, true, 2, true);
assert route(vipFraud) == Route.REVIEW;
assert !express(vipFraud);

Order highInactive = new Order(
        "T02", "HN", Status.PAUSED, false, 10, false);
assert route(highInactive) == Route.HOLD;

Order threshold = new Order(
        "T03", "DN", Status.ACTIVE, false, 8, false);
assert route(threshold) == Route.EXPRESS;

Order missingRegion = new Order(
        "T04", null, Status.ACTIVE, true, 10, false);
assert route(missingRegion) == Route.QUARANTINE;
~~~

In JUnit tests, use the framework's assertions; standard Java `assert` may be disabled if the JVM does not enable assertions. The snippet mainly shows the need to directly test **precedence rules** with error-revealing values.

## 11. Self-Check Exercise: Which Expression Is Correct?

Suppose the rule is: "Only accept ACTIVE orders in HCM or HN, with VIP or priority at least 8, and not suspected of fraud." Given valid boolean variables: `active`, `hcm`, `hn`, `vip`, `high`, `fraud`.

**Question 1.** Choose the correct expression:

~~~java
// A
active && hcm || hn && (vip || high) && !fraud

// B
active && (hcm || hn) && (vip || high) && !fraud

// C
(active && (hcm || hn) && vip) || (high && !fraud)
~~~

**Answer: B.** A can let an ACTIVE HCM order in while bypassing VIP/high score and fraud; C can let a non-ACTIVE or out-of-region high-priority order in. B applies **all mandatory conditions** to both options in each OR group.

**Question 2.** Is `!(vip || high)` equal to `!vip || !high`? — **No.** By De Morgan's law, it equals `!vip && !high`.

**Question 3.** If `suspectedFraud` is null in the source record, can `!suspectedFraud` be used directly? — **No.** With a nullable `Boolean` it can cause unboxing and a `NullPointerException`; defaulting to false risks sending unchecked orders to EXPRESS. You must define a rule for unknown states.

**Question 4.** When filtering only EXPRESS orders, can every order failing the filter be treated as STANDARD? — **No.** There may be REVIEW, HOLD, and QUARANTINE orders. Classify all records across the contracted branches.

**Question 5.** If after deduplication there are 100 input orders, yet the sum across exclusive routes is only 97, what must you investigate? — Check the 3 records dropped at parse/filter, exception branches, or sink, as well as whether counts share the same source scope. **Never pad STANDARD** to make counts match.

A proper filtering and routing pipeline must specify **which attributes must satisfy all conditions, which only need one among alternatives, which group negation applies to, where missing data goes, and which routes each record must appear in**. By parenthesizing according to business semantics, verifying with truth tables, and reconciling outputs, filtering steps in Java Streams or batch, streaming, and distributed systems will deliver data to the right place without silently corrupting results.
