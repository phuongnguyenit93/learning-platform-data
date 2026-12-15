# Splitting a Complex Processing Pipeline into Meaningful Local Variables (Java 10+)

## 1. Problem and Goal of the Hands-on Lesson

In Java applications, a long processing chain often starts from **raw data**, then runs sequentially through **parse → validate → filter → sort → aggregate → format**. The Stream API lets these operations be written very concisely:

~~~java
var output = input.stream()
        .map(this::parse)
        .filter(this::isEligible)
        .sorted(this::compare)
        .map(this::format)
        .collect(Collectors.joining(", "));
~~~

The snippet above is a **structural illustration**, not a standalone program. It shows a problem that looks simple to read: we know several operations occur, yet we must inspect each method to understand **what state the data is in** and **which business rule** applies at each step.

One refactoring technique is **splitting intermediate results into meaningfully named local variables**:

~~~java
var parsedRecords = parseRecords(input);
var eligibleRecords = onlyEligible(parsedRecords);
var sortedRecords = sortForPresentation(eligibleRecords);
var output = formatRecords(sortedRecords);
~~~

Each name answers a question:
- `parsedRecords`: has the input been parsed yet?
- `eligibleRecords`: which data passed the condition?
- `sortedRecords`: is ordering guaranteed yet?
- `output`: is it already a human-readable string?

This lesson belongs to the **Hands-on Project** group in the **Java 10** module. It demonstrates combining **local-variable type inference with `var` (JEP 286)** and the principle of **naming by data meaning**; these concepts still apply in JDK 17, 21, 25, and modern Java releases.

**Key takeaway:** Simply adding more variables or replacing every explicit type with `var` does not automatically improve code. The goal is to clarify **valuable processing boundaries**, preserve the original code's results and side effects, and balance memory cost.

After this lesson, you can:
1. Break down a long Stream chain into logical stages.
2. Name local variables after the *meaning of the result* rather than `a`, `tmp`, or `list2`.
3. Use `var` in accordance with Java 10's **static typing** rules.
4. Keep results stable when converting from a single pipeline to multiple steps.
5. Make business rules explicit, such as date ranges, status, sort order, and currency units.
6. Distinguish a lazy Stream from a materialized List.
7. Understand trade-offs in heap, allocation, GC, and number of data passes.
8. Run a Java 17+ example compatible with Java 10 language/APIs.
9. Verify both normal results and edge cases.
10. Decide when to introduce variables versus extracting named helper methods.

## 2. How Does Java 10's `var` Support This Technique?

**JEP 286 — Local-Variable Type Inference** lets you write:

~~~java
var firstDay = LocalDate.of(2026, 10, 1);
var nextMonth = firstDay.plusMonths(1);
~~~

instead of:

~~~java
LocalDate firstDay = LocalDate.of(2026, 10, 1);
LocalDate nextMonth = firstDay.plusMonths(1);
~~~

In both forms, **each variable still has static type `LocalDate`**. The compiler determines the type from the initializer at compile time, without waiting for runtime and without changing the type on later assignments.

~~~java
var count = 4;    // int
count = 5;        // valid
// count = "five"; // compile-time error
~~~

`var` is a **reserved type name** for valid declaration positions, not a data type named `var`, and not like JavaScript's `var`.

### Why Is `var` Useful When Splitting a Pipeline?

With long generic types, repeating the type on the left can obscure the variable name:

~~~java
List<Order> parsedOrders = rawLines.stream()
        .map(Order::parse)
        .collect(Collectors.toList());
~~~

From Java 10 onward:

~~~java
var parsedOrders = rawLines.stream()
        .map(Order::parse)
        .collect(Collectors.toList());
~~~

When `Order.parse` returns `Order`, the compiler infers the type of `parsedOrders` from the collector's result. The variable name `parsedOrders` becomes the readable focal point.

However, **do not overuse it**:

~~~java
var x = factory.create();
var y = transform(x);
~~~

If `factory.create()` or `transform(x)` does not make clear what value is produced, an explicit type declaration or better method/variable names may be easier to understand.

### Limitations to Remember

Invalid in Java 10:

~~~java
// var a;                 // missing initializer
// var a = null;          // null literal provides no type
// var fn = x -> x;       // lambda needs a target functional-interface type
// var make = String::new;// method reference needs a target type
// var a = 1, b = 2;      // cannot declare multiple variables this way
~~~

`var` cannot be used for **fields**, **regular method parameters**, or **return types**. Java 11 added `var` syntax for **lambda parameters** under specific conditions; that does not make Java dynamically typed.

You must also be careful with the diamond operator:

~~~java
var names = new ArrayList<>();
// Typically inferred as ArrayList<Object>.

var typedNames = new ArrayList<String>();
// ArrayList<String>.

List<String> namesAsInterface = new ArrayList<>();
// List<String> as specified by the author.
~~~

If you need to preserve an **interface type** or generic target typing, writing an explicit type can still be better.

## 3. When Is an Intermediate Local Variable Worth Creating?

| Situation | Suggested name | Benefit |
| --- | --- | --- |
| External data, unvalidated | `rawOrderLines` | Avoids confusing raw text with domain objects |
| Parsed data | `parsedOrders` | Provides a checkpoint for parsing errors |
| Passed business filters | `paidInMonth` | Expresses semantics directly in the name |
| Deterministic ordering | `rankedOrders` | Easy to inspect sorting/tie-breaking |
| Key computed value | `totalPaidVnd` | Includes meaning and unit |
| Boundary timestamp/date | `endExclusive` | Clarifies date-range policy |
| Comparison rule | `amountDescendingThenId` | Comparator can be reviewed/reused |
| Elements for rendering | `displayParts` | Separates domain model from presentation |
| Final result | `orderSummary` | Avoids generic names like `result` |

A variable should carry **new information** about the data or how it was processed. Conversely, names like `data1`, `list2`, or `temp3` only lengthen the pipeline without improving readability.

Splitting a step makes sense when:
- A result has a clear business name;
- You need to set a breakpoint or write a unit test;
- The value is used more than once;
- There is a validation, side effect, or potential failure point to isolate;
- A comparator/predicate is too long;
- There is a boundary between domain data and presentation.

**There is no need to create a variable** for a trivial one-off expression if the name adds no meaning. Nor does every Stream step have to end with `collect(toList())`; later sections show the cost of doing so.

## 4. Hands-on Problem: Paid Orders Report

To have a genuinely runnable example, we use simulated order data in the format:

~~~text
id|customer|date|status|amountVnd
~~~

Data:

~~~text
ORD-104|Lan|2026-10-02|PAID|150000
ORD-101|Minh|2026-10-04|PAID|200000
ORD-102|Lan|2026-09-30|PAID|300000
ORD-103|Mai|2026-10-05|PENDING|500000
ORD-106|Binh|2026-10-02|PAID|200000
ORD-107|Ha|2026-10-08|PAID|75000
ORD-108|Ha|2026-11-01|PAID|99000
ORD-109|Linh|2026-10-11|REFUNDED|100000
~~~

Requirements:
1. Convert each line into an `Order` object.
2. Malformed data must be **explicitly rejected**, not silently skipped.
3. Include only `PAID` orders.
4. Include only orders in **October 2026**.
5. Sort by **amount descending**, and if tied, by **ID ascending**.
6. Compute **order count**, **total VND**, and a string of `ID(amount)` joined by `, `.
7. Compare the result against a single combined pipeline to verify the refactor did not alter behavior.

The qualifying orders are:
- `ORD-101`: 200000;
- `ORD-106`: 200000;
- `ORD-104`: 150000;
- `ORD-107`: 75000.

The total must be exact: **625000 VND**. The two orders with 200000 are ordered by ID. `PENDING`, `REFUNDED`, September orders, and November orders are excluded.

### Why Choose `LocalDate` and `BigDecimal`?

**`LocalDate`** represents a calendar date without time-of-day or timezone. For a daily reporting exercise, it produces results independent of the system clock.

**`BigDecimal`** fits when the business model requires exact decimal arithmetic. The program accepts amounts only as positive integer VND; `toPlainString()` ensures stable output independent of locale or scientific notation.

For money in production, rounding policy, currency, and minor units must be defined at the domain boundary. This example uses integer VND to avoid introducing an unspecified rounding policy.

## 5. "Before Refactoring": Combined Pipeline

A processing snippet might look like this:

~~~java
var details = inputLines.stream()
        .map(Order::parse)
        .filter(order -> order.status == Status.PAID
                && !order.date.isBefore(firstDay)
                && order.date.isBefore(firstDay.plusMonths(1)))
        .sorted(Comparator.comparing(
                (Order order) -> order.amountVnd)
                .reversed()
                .thenComparing(order -> order.id))
        .map(order -> order.id + "("
                + order.amountVnd.toPlainString() + ")")
        .collect(Collectors.joining(", "));
~~~

This is an **excerpt inside a method context**, not a standalone program; the `Order` class, `Status` enum, and imports are included in the complete code.

Maintenance issues:
- Date and status conditions are mixed inside one lambda;
- A long comparator sits in the middle;
- `String` → `Order` → `String` happens inside a single expression;
- Hard to inspect intermediate data in a debugger;
- When needing a total amount as well, it is tempting to write a second pipeline that parses and filters again;
- Easy to forget the tie-breaker, leaving the result nondeterministic.

Even so, **a continuous Stream chain is not wrong merely for being long**. On large datasets, it can even be more efficient by avoiding intermediate Lists. The goal of refactoring is to **clarify responsibilities**, not blindly apply a rigid pattern.

## 6. "After Refactoring": Named Steps

One way to split it:

~~~java
var endExclusive = firstDay.plusMonths(1);

var parsedOrders = inputLines.stream()
        .map(Order::parse)
        .collect(Collectors.toList());

var paidInMonth = parsedOrders.stream()
        .filter(order -> order.status == Status.PAID)
        .filter(order -> !order.date.isBefore(firstDay)
                && order.date.isBefore(endExclusive))
        .collect(Collectors.toList());

var ranking = Comparator.comparing(
        (Order order) -> order.amountVnd)
        .reversed()
        .thenComparing(order -> order.id);

var rankedOrders = paidInMonth.stream()
        .sorted(ranking)
        .collect(Collectors.toList());

var displayParts = rankedOrders.stream()
        .map(order -> order.id + "("
                + order.amountVnd.toPlainString() + ")")
        .collect(Collectors.toList());

var details = String.join(", ", displayParts);
var totalPaidVnd = rankedOrders.stream()
        .map(order -> order.amountVnd)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

**The data flow becomes easier to read:**

~~~text
inputLines (List<String>)
        │ parse
        ▼
parsedOrders (List<Order>)
        │ filter PAID + target month
        ▼
paidInMonth (List<Order>)
        │ sort amount DESC, ID ASC
        ▼
rankedOrders (List<Order>)
        ├───────────────┐
        │ sum amounts   │ map format
        ▼               ▼
totalPaidVnd       displayParts
(BigDecimal)       (List<String>)
                        │ join
                        ▼
                    details (String)
~~~

At each boundary, a debugger can inspect the list, element count, and invariants. All local variables have **inferred static types**, not a "dynamic" type.

**Trade-off:** Additional `List`s are materialized, increasing memory usage and pass count. In a system reading millions of rows, consider keeping the pipeline lazy and extracting only named predicates, comparators, and helper methods.

## 7. Complete Java 17+ Example Runnable Under Java 10 Rules

The file **`OrderPipelineRefactorDemo.java`** below:
- Requires no libraries outside the JDK.
- Uses only APIs and syntax compatible with **Java 10**.
- Uses `var` for local variables with clear initializers.
- Uses `BigDecimal` and `LocalDate`.
- Contains both `detailsInline` and `buildReportStepwise` implementations.
- Verifies output, count, and total with checks that always execute regardless of `-ea`.
- Includes a test confirming the parser rejects malformed lines.

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public class OrderPipelineRefactorDemo {

    enum Status {
        PAID, PENDING, REFUNDED
    }

    static final class Order {
        final String id;
        final String customer;
        final LocalDate date;
        final Status status;
        final BigDecimal amountVnd;

        Order(String id, String customer, LocalDate date,
              Status status, BigDecimal amountVnd) {
            this.id = id;
            this.customer = customer;
            this.date = date;
            this.status = status;
            this.amountVnd = amountVnd;
        }

        static Order parse(String line) {
            if (line == null) {
                throw new IllegalArgumentException("Missing input line");
            }

            var columns = line.split("\\|", -1);
            if (columns.length != 5) {
                throw new IllegalArgumentException("Expected five fields");
            }

            var id = columns[0].trim();
            var customer = columns[1].trim();

            if (id.isEmpty() || customer.isEmpty()) {
                throw new IllegalArgumentException(
                        "ID and customer are required");
            }

            var date = LocalDate.parse(columns[2].trim());
            var status = Status.valueOf(columns[3].trim());

            var amountText = columns[4].trim();
            if (!amountText.matches("[0-9]+")) {
                throw new IllegalArgumentException(
                        "VND amount must be an unsigned integer");
            }

            var amountVnd = new BigDecimal(amountText);
            if (amountVnd.signum() <= 0) {
                throw new IllegalArgumentException(
                        "VND amount must be positive");
            }

            return new Order(id, customer, date, status, amountVnd);
        }
    }

    static final class Report {
        final int paidCount;
        final BigDecimal totalPaidVnd;
        final String details;

        Report(int paidCount, BigDecimal totalPaidVnd, String details) {
            this.paidCount = paidCount;
            this.totalPaidVnd = totalPaidVnd;
            this.details = details;
        }
    }

    static Comparator<Order> amountDescendingThenId() {
        return Comparator
                .comparing((Order order) -> order.amountVnd)
                .reversed()
                .thenComparing(order -> order.id);
    }

    static boolean inMonth(Order order, LocalDate firstDay,
                           LocalDate endExclusive) {
        return !order.date.isBefore(firstDay)
                && order.date.isBefore(endExclusive);
    }

    static String formatItem(Order order) {
        return order.id + "(" + order.amountVnd.toPlainString() + ")";
    }

    // Single Stream pipeline style:
    static String detailsInline(List<String> inputLines,
                                LocalDate firstDay) {
        var endExclusive = firstDay.plusMonths(1);

        return inputLines.stream()
                .map(Order::parse)
                .filter(order -> order.status == Status.PAID
                        && inMonth(order, firstDay, endExclusive))
                .sorted(amountDescendingThenId())
                .map(OrderPipelineRefactorDemo::formatItem)
                .collect(Collectors.joining(", "));
    }

    // Splitting intermediate results into local variables:
    static Report buildReportStepwise(List<String> inputLines,
                                      LocalDate firstDay) {
        var endExclusive = firstDay.plusMonths(1);

        var parsedOrders = inputLines.stream()
                .map(Order::parse)
                .collect(Collectors.toList());

        var paidInMonth = parsedOrders.stream()
                .filter(order -> order.status == Status.PAID)
                .filter(order -> inMonth(
                        order, firstDay, endExclusive))
                .collect(Collectors.toList());

        var ranking = amountDescendingThenId();
        var rankedOrders = paidInMonth.stream()
                .sorted(ranking)
                .collect(Collectors.toList());

        var displayParts = rankedOrders.stream()
                .map(OrderPipelineRefactorDemo::formatItem)
                .collect(Collectors.toList());

        var details = String.join(", ", displayParts);

        var totalPaidVnd = rankedOrders.stream()
                .map(order -> order.amountVnd)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        return new Report(
                rankedOrders.size(), totalPaidVnd, details);
    }

    public static void main(String[] args) {
        var inputLines = List.of(
                "ORD-104|Lan|2026-10-02|PAID|150000",
                "ORD-101|Minh|2026-10-04|PAID|200000",
                "ORD-102|Lan|2026-09-30|PAID|300000",
                "ORD-103|Mai|2026-10-05|PENDING|500000",
                "ORD-106|Binh|2026-10-02|PAID|200000",
                "ORD-107|Ha|2026-10-08|PAID|75000",
                "ORD-108|Ha|2026-11-01|PAID|99000",
                "ORD-109|Linh|2026-10-11|REFUNDED|100000"
        );

        var firstDay = LocalDate.of(2026, 10, 1);
        var report = buildReportStepwise(inputLines, firstDay);
        var inlineDetails = detailsInline(inputLines, firstDay);

        // Verify with if instead of relying on whether Java assert is enabled.
        if (!inlineDetails.equals(report.details)
                || report.paidCount != 4
                || report.totalPaidVnd.compareTo(
                        new BigDecimal("625000")) != 0) {
            throw new AssertionError(
                    "Refactoring changed the expected result");
        }

        boolean invalidRowRejected;
        try {
            Order.parse("INVALID");
            invalidRowRejected = false;
        } catch (IllegalArgumentException expected) {
            invalidRowRejected = true;
        }

        System.out.println("Month: "
                + firstDay.toString().substring(0, 7));
        System.out.println("Eligible orders: " + report.paidCount);
        System.out.println("Total paid: "
                + report.totalPaidVnd.toPlainString() + " VND");
        System.out.println("Order details: " + report.details);
        System.out.println("Equivalent detail: "
                + inlineDetails.equals(report.details));
        System.out.println("Invalid row rejected: " + invalidRowRejected);
    }
}
~~~

### Compile and Run Commands

Using JDK 17+ that supports the Java 10 target:

~~~bash
javac --release 10 OrderPipelineRefactorDemo.java
java OrderPipelineRefactorDemo
~~~

Or compile with the compiler's current version:

~~~bash
javac OrderPipelineRefactorDemo.java
java OrderPipelineRefactorDemo
~~~

**Exact stdout of the program:**

~~~text
Month: 2026-10
Eligible orders: 4
Total paid: 625000 VND
Order details: ORD-101(200000), ORD-106(200000), ORD-104(150000), ORD-107(75000)
Equivalent detail: true
Invalid row rejected: true
~~~

**Why is this output deterministic?**
- `LocalDate.of(2026, 10, 1)` fixes the month; it does not use `LocalDate.now()`.
- Exactly four orders are `PAID` and fall in `[2026-10-01, 2026-11-01)`.
- The sum is `200000 + 200000 + 150000 + 75000 = 625000`.
- The comparator sorts by amount descending; `ORD-101` precedes `ORD-106` when amounts are equal.
- Both `detailsInline` and `buildReportStepwise` invoke the same parse, filter, sort, and format rules, so the details strings match on this dataset.
- The `INVALID` line does not have five fields; the parser throws `IllegalArgumentException`, and the check prints `true`.

**No database, network, system clock, or randomness is needed**, so stdout is reproducible.

### Note on `--release 10`

The APIs used in the example are all present in Java 10: `List.of`, `LocalDate`, `BigDecimal`, `Comparator`, `Collectors.toList`, and `var`. Depending on a very new JDK compiler, some older `--release` targets may no longer be supported; in that case, compile with defaults on a modern JDK to study the refactoring semantics, or use a suitable compiler if you genuinely need a Java 10 target.

**Do not replace `.collect(Collectors.toList())` with `.toList()` when `--release 10` is still required.** `Stream.toList()` was only introduced in Java 16. Using `Collectors.toList()` here is intentional for source/API compatibility, not a recommendation regarding mutability of the resulting List (the API makes no guarantee about concrete list type or mutability).

## 8. Explaining Each Local Variable in the Refactored Version

### 8.1. `endExclusive` Expresses the Time Window Clearly

~~~java
var endExclusive = firstDay.plusMonths(1);
~~~

Instead of calling `firstDay.plusMonths(1)` in multiple places, the name `endExclusive` expresses a **half-open interval**:

~~~text
[firstDay, endExclusive)
~~~

October 1 is included, while November 1 is excluded. Naming it explicitly helps prevent bugs if the code is later extended to timezones.

### 8.2. `parsedOrders` Marks the Converted Data Type

~~~java
var parsedOrders = inputLines.stream()
        .map(Order::parse)
        .collect(Collectors.toList());
~~~

The inferred type is `List<Order>`, not `List<String>`. The name indicates the data has passed through the parser, helping to:
- Inspect the record count before filtering;
- Catch input structural errors;
- Set a breakpoint after parsing;
- Avoid accidentally using raw text in business steps.

In the original code, all parsing happened inside the pipeline; stage-by-stage debugging was harder. In the split version, `parsedOrders` is an actual computed `List`.

### 8.3. `paidInMonth` Is the Filtered Result with Business Meaning

~~~java
var paidInMonth = parsedOrders.stream()
        .filter(order -> order.status == Status.PAID)
        .filter(order -> inMonth(
                order, firstDay, endExclusive))
        .collect(Collectors.toList());
~~~

The name clearly states **paid and within the month**. We do not have to guess what `filter1` means. The `inMonth` helper also isolates date-range logic for testing boundary cases.

### 8.4. `ranking` and `rankedOrders` Separate Policy from Data

~~~java
var ranking = amountDescendingThenId();
var rankedOrders = paidInMonth.stream()
        .sorted(ranking)
        .collect(Collectors.toList());
~~~

`ranking` has static type `Comparator<Order>`. `rankedOrders` has static type `List<Order>`.

A named comparator answers: *By what criteria are we sorting?* It is a rule that reads independently of whether the data is stored in a `List` or formatted as a `String`.

### 8.5. `displayParts` Contains Presentation Data Only

~~~java
var displayParts = rankedOrders.stream()
        .map(OrderPipelineRefactorDemo::formatItem)
        .collect(Collectors.toList());

var details = String.join(", ", displayParts);
~~~

The domain object `Order` is converted to `String` specifically in the presentation stage. If the formatting changes, neither the filter conditions nor the comparator need edits.

**Creating `displayParts` is not mandatory in every application.** If used only once, `.map(...).collect(Collectors.joining(", "))` is usually more concise and allocates less.

### 8.6. `totalPaidVnd` Shows Both Unit and Operation

~~~java
var totalPaidVnd = rankedOrders.stream()
        .map(order -> order.amountVnd)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

The name clarifies **total money in VND**, avoiding confusion with order count. `BigDecimal.ZERO` produces 0 when the input set is empty. Because amounts are parsed from positive integer digits, `toPlainString()` output is predictable.

### 8.7. `report` and `inlineDetails` Are Used for Cross-Checking

~~~java
var report = buildReportStepwise(inputLines, firstDay);
var inlineDetails = detailsInline(inputLines, firstDay);
~~~

This pair verifies the refactor: identical raw data and rules must produce identical details. The program also checks expected total amount and count.

**Matching output on one dataset does not prove equivalence across all inputs.** Production code must also test edge cases, exception order, and side effects.

## 9. Behavior-Preserving Refactoring Process

### Step 1 — Lock Down the Input/Output Contract

Before changing anything:
- What is the input type?
- Can data be null, empty, or malformed?
- What are the exact filtering rules?
- What is the sort/ordering contract?
- What unit and precision does aggregation use?
- Are there side effects, transactions, or I/O?
- Which exceptions are part of the contract?

Without understanding the contract, a change "for readability" can accidentally become a **feature change**.

### Step 2 — Write Baseline Result Tests

Include:
- Normal dataset;
- Empty list;
- Single element;
- First day and last day of the month;
- Dates outside the month;
- Two orders with the same amount;
- Statuses other than `PAID`;
- Lines missing fields or with invalid amounts;
- Null input if a null policy is required.

Test **count**, **total**, and **order details**, because an improperly ordered pipeline can still yield the right total.

### Step 3 — Name Meaningful Boundaries

For example:

~~~text
raw input
→ parsed records
→ eligible records
→ ranked records
→ aggregate / rendered output
~~~

Name variables after **what state the data has reached**, not after statement order.

### Step 4 — Choose Local Variable vs. Helper Method

A local variable fits when:
- An intermediate value needs to be inspected or reused multiple times;
- The scope is short;
- The name is meaningful;
- Memory overhead is acceptable.

A helper method fits when:
- A predicate, comparator, or formatter needs independent unit testing;
- It can be reused;
- A lambda is too long;
- You want to keep a single pipeline to avoid extra `List`s.

**Do not turn every trivial expression into a method or variable**, forcing readers to jump around constantly.

### Step 5 — Preserve Validation, Filtering, and Side-Effect Order

Stream pipelines are **lazy**. For example:

~~~java
var stream = rawLines.stream().map(Order::parse);
~~~

Merely declaring `stream` typically **does not run the parser yet**. The stream is consumed only when a terminal operation runs.

In the split version:

~~~java
var parsedOrders = rawLines.stream()
        .map(Order::parse)
        .collect(Collectors.toList());
~~~

all input is parsed before filtering. If there is malformed data that the original pipeline only partially touched due to short-circuiting, when or whether an exception is thrown may differ.

**Refactoring must not arbitrarily suppress parsing errors** by pre-filtering raw strings before parsing without a business requirement.

### Step 6 — Measure Memory/Performance on Hot Paths

Multiple `collect(toList())` calls allocate multiple `List`s:
- `parsedOrders`;
- `paidInMonth`;
- `rankedOrders`;
- `displayParts`.

Across a few hundred records, the overhead may be an acceptable trade-off for readability. Across millions of records, peak heap and GC pressure can be significant.

Use a profiler or benchmark matching your workload to decide. Never claim "the refactor is faster" simply by looking at the code.

## 10. When to Split Logic While Keeping a Single Stream

Clarity does not require creating a `List` at every stage. A balanced version:

~~~java
var endExclusive = firstDay.plusMonths(1);

java.util.function.Predicate<Order> isPaidInMonth =
        order -> order.status == Status.PAID
                && inMonth(order, firstDay, endExclusive);

var ranking = amountDescendingThenId();

var details = orders.stream()
        .filter(isPaidInMonth)
        .sorted(ranking)
        .map(OrderPipelineRefactorDemo::formatItem)
        .collect(Collectors.joining(", "));
~~~

**This is an illustrative excerpt inside the lesson's class**, assuming `orders` is an already-parsed `List<Order>`. Predicate and comparator names stay clear with only one terminal operation.

Another option is moving steps into helper methods:

~~~java
static boolean isEligible(Order order, LocalDate start,
                          LocalDate endExclusive) {
    return order.status == Status.PAID
            && inMonth(order, start, endExclusive);
}
~~~

Then call:

~~~java
var details = orders.stream()
        .filter(order -> isEligible(
                order, firstDay, endExclusive))
        .sorted(amountDescendingThenId())
        .map(OrderPipelineRefactorDemo::formatItem)
        .collect(Collectors.joining(", "));
~~~

The code remains meaningful without extra `List`s at each boundary. **Naming the policy** is often the highest-value refactoring step for pipelines processing large datasets.

## 11. Do Not Reuse the Same Stream After a Terminal Operation

A common mistake:

~~~java
var paidStream = orders.stream().filter(Order::isPaid);

// var count = paidStream.count();
// var total = paidStream
//         .map(Order::amountVnd)
//         .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

Two terminal operations on the same `paidStream` are invalid: a Stream can only be consumed once.

If you need both count and total:
- Create a fresh Stream from a repeatable collection;
- Materialize a `List` at the appropriate boundary;
- Or write a collector/aggregation in a single pass.

Example assuming `Order` has `isPaid()` and `amountVnd()` methods:

~~~java
var paidOrders = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.toList());

var count = paidOrders.size();
var total = paidOrders.stream()
        .map(Order::amountVnd)
        .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

This snippet **is not standalone runnable code**, but illustrates saving the result as a `List` so it can be traversed again. The runnable program in Section 7 uses fields `status` and `amountVnd` instead of those two getters.

**Distinction:** A variable `var stream = ...` still has type `Stream` and remains a lazy pipeline. It **does not magically become a filtered result**, even if the variable name contains `paid`.

## 12. Mistakes That Easily Alter Semantics

### 12.1. Reordering Parse and Filter

Not equivalent:

~~~java
lines.stream()
        .map(Order::parse)
        .filter(order -> order.status == Status.PAID);
~~~

and:

~~~java
lines.stream()
        .filter(line -> line.contains("|PAID|"))
        .map(Order::parse);
~~~

The second snippet could skip malformed input or match a `"|PAID|"` substring appearing elsewhere in the record. A raw-text filter cannot silently replace typed validation.

### 12.2. Changing Short-Circuit Operations

An original pipeline using `findFirst`, `anyMatch`, or `limit` may **avoid processing the entire source**. If you refactor by collecting all elements upfront, you may:
- Parse more records;
- Increase CPU/heap usage;
- Trigger errors that previously would not have occurred;
- Alter side effects;
- Increase I/O if the source is a file or network stream.

Preserve lazy processing when early termination is part of the contract.

### 12.3. Changing Sort Order

Without a tie-breaker:
- Results may depend on encounter order;
- Changing the source collection can change the output;
- Even if count and total are right, report details may violate requirements.

In this lesson, amount descending then ID ascending is the stated contract.

### 12.4. Using `peek` for Side Effects

`peek` can be useful for observing items while debugging, but you should not perform critical business mutations assuming every element always passes through it. Stream optimizations and short-circuiting can affect how often the callback runs.

When you need to write to a DB, send a message, or call an API, establish an explicit **side-effect boundary** with proper transaction, retry, and idempotency mechanisms.

### 12.5. Losing Monetary Precision

Do not switch from `BigDecimal` to `double` just to get a shorter `sum()` call. With money, precision, currency, and rounding policy may be part of the contract.

### 12.6. Changing Exception and Validation Order

If the original code checks for `null` before calling a service, a refactor should not inadvertently call the service first and throw later. With I/O, transactions, or security, error and side-effect ordering can be critical.

### 12.7. Changing List Mutability

`List.of` returns an unmodifiable collection. `Collectors.toList()` **makes no guarantees** about concrete implementation type or mutability. `Stream.toList()` from Java 16 returns an unmodifiable list.

When refactoring collection handling, decide **whether the result needs to be mutated**. If you need a mutable `ArrayList`:

~~~java
var mutableOrders = orders.stream()
        .filter(Order::isPaid)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

This is an illustrative snippet requiring appropriate imports and members if used standalone. Do not rely on a current JDK returning `ArrayList` from `Collectors.toList()` as an API guarantee.

## 13. Post-Refactor Testing: Case Matrix

| Case | Expected result | Why it is needed |
| --- | --- | --- |
| Empty input | Count 0, total 0, empty details | Reduce/join must not fail |
| One PAID order in month | Count 1 | Tests minimal logic |
| PENDING order in month | Excluded | Ensures status filtering |
| REFUNDED order in month | Excluded | Excludes refunded amounts |
| PAID on 2026-10-01 | Included | Inclusive start boundary |
| PAID on 2026-10-31 | Included | Last day of month still valid |
| PAID on 2026-11-01 | Excluded | Exclusive end boundary |
| Same amount, different ID | ID ascending | Verifies tie-breaking |
| Line missing fields | Rejected | Does not skip corrupted data |
| Invalid ISO date | Rejected | Does not misparse |
| Unsupported status | Rejected | Does not default to PAID |
| Negative/zero/non-numeric amount | Rejected | Preserves invariant |
| High data volume | Runs within memory budget | Materialization has a cost |

An additional test when using the exercise class:

~~~java
var report = buildReportStepwise(
        java.util.List.<String>of(),
        java.time.LocalDate.of(2026, 10, 1));
~~~

**This is an excerpt calling a method within the class, not a standalone program.** With empty input, expect:
- `report.paidCount == 0`;
- `report.totalPaidVnd.compareTo(BigDecimal.ZERO) == 0`;
- `report.details.equals("")`.

For automated testing:
- Use JUnit or the project's appropriate test framework (current version in the project);
- Extract parser/filter/comparator when unit tests need to target them individually;
- Add property-based tests if many invariants must hold;
- Use integration tests for real side effects.

**A single passing sample stdout does not by itself prove equivalence across all inputs.**

## 14. How to Name Variables for Easy Code Review

| Vague name | Clear name | Meaning |
| --- | --- | --- |
| `x` | `rawOrderLines` | Unparsed strings |
| `data` | `parsedOrders` | Parsed domain objects |
| `list1` | `paidInMonth` | Filtered by payment status and month |
| `list2` | `rankedOrders` | Sorted |
| `cmp` | `amountDescendingThenId` | Comparator policy |
| `date2` | `endExclusive` | Start of next period |
| `num` | `paidOrderCount` | Count |
| `sum` | `totalPaidVnd` | Total amount in VND |
| `str` | `orderDetails` | Display string |
| `ok` | `isEligibleForBilling` | Boolean condition |

Helpful rules:
- Nouns for data: `parsedOrders`, `summary`.
- Verbs for actions: `parseOrders`, `calculateTotal`.
- Clear affirmative form for booleans: `isPaid`, `hasAccess`.
- Include units where ambiguity is possible: `amountVnd`, `durationMillis`, `sizeBytes`.
- When a variable holds processed data, its name should reflect that state: `validatedRequest`, `normalizedEmails`.
- Avoid mechanically long names. `eligibleOrders` may be enough if the method or context already specifies the month and business scope.

**Never use `var` as an excuse for poor naming.** Without the type on the left, both the variable name and the initializer need higher clarity.

## 15. When to Use Explicit Types Instead of `var`

You can write:

~~~java
var ranking = amountDescendingThenId();
~~~

If the method name is clear, `Comparator<Order>` is easy to infer.

Yet when you want to emphasize the contract:

~~~java
Comparator<Order> ranking = amountDescendingThenId();
List<Order> orders = new ArrayList<>();
BigDecimal totalPaidVnd = calculateTotal(orders);
~~~

is also completely reasonable.

Choose **explicit types** when:
- You want to constrain the variable to an interface like `List<Order>` rather than concrete `ArrayList<Order>`;
- The initializer is too vague;
- Generic type inference can produce an unintended type;
- The helper API's return type is something readers should see immediately;
- A change in the initializer should not silently change the local variable's static type.

Choose `var` when:
- The initializer is `new SomeDescriptiveType(...)`;
- The method name makes the return type obvious;
- A generic type is overly verbose and adds no new information;
- The scope is short;
- The variable name clearly states what it holds.

**There is no "always use `var`" or "never use `var`" rule.** The OpenJDK Project Amber Style Guidelines emphasize using local type inference when it makes code more readable, not merely to reduce character count.

## 16. Memory and Performance: The Cost of Intermediate Lists

In the stepwise version, `collect(Collectors.toList())` keeps additional results in memory:
- `parsedOrders` retains all parsed objects.
- `paidInMonth` retains references to qualifying objects.
- `rankedOrders` retains references in sorted order.
- `displayParts` retains formatted Strings.

They do not necessarily **deep-clone** every `Order` object, yet they still allocate new `List` structures, reference arrays, and `String`s. On millions of records, the overhead can be substantial.

Still, the split version helps when:
- `rankedOrders` is reused for multiple summaries;
- You need to debug stage by stage;
- Parsing/validation is expensive and should not be repeated;
- The dataset is moderate and maintainability comes first.

The single-pass pipeline helps when:
- Data volume is large;
- Steps are used only once;
- Intermediate results do not need to be retained;
- Long-lived inspection of intermediate states is unnecessary.

**Balanced solution:** extract named functions, predicates, and comparators while still executing on a single Stream.

Do not declare "splitting variables is faster" or "splitting variables is slower" without measuring allocations, peak heap, GC pauses, and execution time on a real workload. When optimizing, profile/benchmark and preserve correctness.

## 17. Common Pitfalls During Practice

**Pitfall 1 — Naming every variable `tmp`, `data`, `list1`.**  
Meaningless; names should explain data state or business purpose.

**Pitfall 2 — Thinking `var` lets a variable change type on reassignment.**  
False. The inferred type is the local variable's static type.

**Pitfall 3 — Using `var` with a `null` initializer.**  
There is no valid inferred type; compilation fails.

**Pitfall 4 — Writing `var list = new ArrayList<>()` and assuming the element type is `Order`.**  
False. An explicit type argument or target type is needed.

**Pitfall 5 — Reusing a Stream after a terminal operation.**  
Invalid. Use a List, create a new Stream, or design a combined aggregator.

**Pitfall 6 — Materializing every step without considering heap usage.**  
Can raise memory and GC pressure; separating logic does not require materializing every collection.

**Pitfall 7 — Reordering `filter` and `map` without checking.**  
Can change validation and exception behavior.

**Pitfall 8 — Abusing `peek` for side effects.**  
Do not place business mutations in an operation without a strict execution-count contract.

**Pitfall 9 — Testing only total amount and skipping sort order.**  
Sorting or tie-breaking can be broken even when the total matches.

**Pitfall 10 — Using `LocalDate.now()` in a demo requiring fixed output.**  
Output depends on the run date; use a fixed date or inject a `Clock` for tests.

**Pitfall 11 — Using `double` for money because it is shorter.**  
Can lose precision. Keep the proper domain type.

**Pitfall 12 — Reusing a single variable `data` while constantly mutating its contents.**  
Easy to confuse raw, parsed, and filtered states. Distinct names at boundaries aid code review.

**Pitfall 13 — Assuming `Collectors.toList()` always returns a mutable `ArrayList`.**  
The API makes no such guarantee. Choose `toCollection(ArrayList::new)` if required.

**Pitfall 14 — Using `Stream.toList()` while compiling with `--release 10`.**  
Will not work: `Stream.toList()` was added in Java 16.

**Pitfall 15 — Turning every one-line expression into a local variable.**  
Often adds clutter and widens scope; extract only results worth naming.

**Pitfall 16 — Comparing two versions on different input datasets.**  
Does not prove semantic equivalence. Keep inputs, environment, and contracts identical.

**Pitfall 17 — Refactoring a pipeline with network/DB calls without checking call counts.**  
Side effects, retries, and transaction boundaries can change. Test those separately.

## 18. Code Review Checklist

1. Are the input/output and business contract described?
2. Are variables named like `parsedOrders`, `paidInMonth`, `rankedOrders` instead of `list1`, `list2`?
3. Does each local variable add new information?
4. Is `var` used for clear initializers, and explicit types where needed?
5. Are type and generic contracts preserved after switching to `var`?
6. Is invalid-data validation preserved?
7. Are date boundaries and timezone semantics preserved?
8. Are sort order and tie-breaking preserved?
9. Are precision, currency, and units preserved?
10. Is reusing a Stream after a terminal operation avoided?
11. Were consequences checked when turning a lazy pipeline into multiple `List`s?
12. Are side-effect counts, exceptions, and transactions preserved per contract?
13. Are empty input and malformed data tested?
14. Are two items with the same primary sort key tested?
15. Are before-and-after outputs tested for equivalence?
16. Is peak memory checked if the dataset is large?
17. Are overly fragmented local variables removed if they hurt readability?
18. Are helper methods used where reuse or isolated testing is needed?
19. Are variable scopes kept short and close to usage?
20. Does the code compile/run on the target JDK with the expected stdout?

## 19. Self-Check Questions

**1. What is the goal of splitting a processing pipeline?**  
To clarify meaningful stages so code is easier to debug, review, and test without altering the business contract.

**2. Why does `var` fit intermediate local variables?**  
Because the compiler infers the type from the initializer, reducing long generic type repetition in source code while keeping Java statically typed.

**3. Is `var` dynamic typing?**  
No. The Java compiler determines the static type at declaration.

**4. What does the name `parsedOrders` mean?**  
Data that has been converted from raw lines into domain objects and structurally validated.

**5. What does the name `paidInMonth` indicate?**  
Orders that have passed the `PAID` status check and the selected month's date range.

**6. Why use `endExclusive`?**  
To clearly express a half-open interval `[start, end)` and avoid off-by-one confusion on the final day.

**7. Which two criteria does the example's comparator use?**  
Amount descending, then ID ascending.

**8. What is the expected total amount?**  
625000 VND for the four qualifying orders.

**9. Why is `BigDecimal` needed?**  
To perform decimal arithmetic suited to currency, avoiding unnecessary binary floating-point rounding errors.

**10. Can two terminal operations be called on the same Stream?**  
No. A Stream can only be used once.

**11. How can logic be separated without creating multiple Lists?**  
Name predicates, comparators, and helper methods while keeping a single Stream pipeline.

**12. Why can eager materialization change behavior?**  
It changes when lazy operations, exceptions, and side effects execute, and may eliminate short-circuiting.

**13. Does `Stream.toList()` belong to Java 10?**  
No; that API was added in Java 16. Use an appropriate collector when targeting Java 10 compatibility.

**14. Does `final var` turn a mutable `List` into an immutable one?**  
No; it only forbids reassigning the local variable, without freezing the object itself.

**15. Does matching output on one dataset prove equivalence for all inputs?**  
Not yet. Edge-case tests, side-effect checks, and performance measurements are needed where appropriate.

## 20. Summary

- Splitting a complex processing chain into local variables **makes data state visible at each boundary**.
- `var` from **Java 10 / JEP 286** keeps local declarations concise while remaining **statically typed**.
- Good names include `parsedOrders`, `paidInMonth`, `rankedOrders`, and `totalPaidVnd`; vague names defeat the refactor.
- **Do not inadvertently change processing order, validation, sorting, or rounding** when the goal is purely refactoring.
- Streams are lazy and single-use; Lists are materialized data that can be traversed again. Splitting a pipeline into multiple Lists can increase allocations and heap usage.
- You can keep a single pipeline and extract **named predicates/comparators/helpers** to balance readability and memory.
- When types or interfaces matter, **explicit type declarations** remain necessary; `var` is not mandatory.
- For Java 10 compatibility, use appropriate APIs such as `Collectors.toList()`, rather than `Stream.toList()` added later.
- **Refactored results must be verified** with tests covering count/total/order, invalid data, and side-effect behavior.
- Optimize performance using measurements from real workloads, not line count.

**Official, currently applicable references:**
- [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286).
- [OpenJDK Project Amber — Local Variable Type Inference Style Guidelines](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-style-guide.md).
- [OpenJDK Project Amber — Local Variable Type Inference FAQ](https://github.com/openjdk/amber-docs/blob/master/site/guides/lvti-faq.md).
- [Dev.java — Using the Var Type Identifier](https://dev.java/learn/language-basics/using-var/).
- [Oracle Java SE 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html).
- [Oracle Java SE 25 — Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html).
- [Oracle Java SE 25 — Collectors API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collectors.html).
- [Oracle Java SE 25 — BigDecimal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html).
