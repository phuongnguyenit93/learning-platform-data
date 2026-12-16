# Gradually Refactoring Imperative Code While Preserving Observable Behavior

A long-running production system often contains imperative code that is hard to read: loops, accumulator variables, nested `if` branches, database access, audit logging, and exception handling interleaved together. Rewriting it straight into `stream().map().filter().collect()` may look cleaner yet **does not guarantee identical behavior**. Numeric totals might match while notification order flips, a callback executes an extra time, an exception gets swallowed, or a write occurs earlier than before.

This lesson presents **incremental refactoring from imperative code to functional style** while continuously verifying **observational equivalence**. The goal is not eliminating every loop, but **extracting pure calculations, keeping effects at explicit boundaries, and changing only one assumption at a time**.

Motivating example:

```java
// Legacy code: business rules, result accumulation, and
// audit logging interleaved inside the same loop.
for (RawLine line : requestLines) {
    audit.record("start:" + line.id);
    if (line.sku == null) {
        audit.record("reject:" + line.id + ":SKU");
        continue;
    }
    // ... parse, lookup, validate, calculate, accumulate ...
}
```

A design with the pure region extracted can keep the loop at the orchestration layer:

```java
for (RawLine line : requestLines) {
    audit.record("start:" + line.id);
    LineDecision decision = decideLine(line, catalog);
    audit.record(decision.auditEvent);
    // ... accumulate per exact legacy contract ...
}
```

**Key difference:** `decideLine` can be tested independently on immutable data, while the loop remains useful to preserve **audit order, per-record processing, and early failure termination**. A good refactor **does not have to turn an entire program into one expression**.

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module, building on *pure functions*, immutability, higher-order functions, composition, lazy evaluation, side-effect management, and Functor/Monad laws. Those tools guide reasoning and restructuring, yet applying them in real Java requires accounting for exceptions, aliasing, I/O, transactions, concurrency, object identity, overflow, and library contracts.

**Version note:** examples and the complete program use Java 8+; newer APIs are noted where mentioned. The full program needs no external libraries. This is a guide to **refactoring strategy and design evaluation**; a single green test run is never a mathematical proof of the entire system.

## Learning Objectives

After this lesson, learners will be able to:

1. Define **preserving observable behavior** precisely for stakeholders and system contracts.
2. List observations to preserve: outputs, errors, mutations, I/O order/counts, final state, and protocol behavior.
3. Distinguish **behavior-preserving refactoring** from **intentional business rule changes**.
4. Build **characterization tests** and *golden-master/differential tests* as baselines for legacy code.
5. Follow the sequence: **introduce seams → extract pure functions → model value objects → compose → measure/compare**.
6. Know when `map`, `filter`, `flatMap`, `reduce`, and `collect` preserve semantics and when they do not.
7. Preserve short-circuiting, evaluation order, side-effect order, and exception precedence.
8. Spot behavioral drift when switching loop to Stream, eager to lazy, mutable to immutable, or sequential to parallel.
9. Analyze risks of normalizing `null`, replacing exceptions with `Result`, fixing overflow, or changing `equals`/reference identity.
10. Use a standalone Java 8 harness to compare **legacy and refactored versions on identical inputs**.
11. Plan small-slice migrations with rollback capability, API contracts, and production observability.
12. Evaluate trade-offs among readability, correctness, performance, allocations, resource lifecycles, and abstraction complexity.

## 1. Gradual Migration Is Not a Big-Bang Rewrite

Three distinct activities easily get mixed together:

| Change type | Goal | What to verify |
| --- | --- | --- |
| Behavior-preserving refactor | Restructure code, keep contract | Defined observations stay unchanged |
| Requirement change | Intentionally alter output/error policy | Updated specs and tests |
| Optimization | Reduce CPU/memory/I/O or latency | Same correctness **plus** measured cost |
| Bug fix | Remove flawed legacy behavior | Bug case and corrected behavior documented |
| Architectural migration | Separate core from adapters | Both business and effect contracts |

One patch can combine several goals, yet when regressions occur, **root causes become hard to trace** because multiple assumptions changed simultaneously.

**Guiding rule:** keep each refactor step narrow and isolate what is allowed to change. For instance, “extract parser as a pure function without altering `null` handling” is far easier to verify than “convert all order processing to functional style”.

### Why Not Rewrite All at Once?

Imperative code often hides **implicit rules**: check A before B, log rejected rows too, skip invalid rows while continuing the batch, or throw immediately on numeric limits. A “clean” rewrite can accidentally erase those rules.

**Preserving behavior** begins with **discovering the real contract**, not picking libraries or data types first.

## 2. Observational Equivalence: Define What Can Be Observed

Given two programs `P` and `Q`, conceptually:

\[
P \simeq_{\mathcal{O}} Q
\]

where \(\mathcal{O}\) is the **chosen set of observations**. Two programs are equivalent if observations within contract match under accepted conditions.

A practical observation tuple:

\[
Obs(P,x) =
(\text{result},\ \text{error},\ \text{effectTrace},\
\text{finalState})
\]

Here `x` is an input (including required environment snapshots), `effectTrace` is the observable sequence of events like audits, I/O, or callbacks, and `finalState` captures relevant persisted or mutated state.

Example:

```text
P("BOOK-1", "2")
  result      = total 2000
  error       = none
  effectTrace = ["start:A", "accept:A"]
  finalState  = unchanged

Q("BOOK-1", "2")
  result      = total 2000
  error       = none
  effectTrace = ["accept:A", "start:A"]
  finalState  = unchanged
```

If audit order is part of the contract, **P and Q are not equivalent** even though the total amount matches.

### Not Every Observable Detail Needs Bit-for-Bit Preservation

Document which observations belong to the **contract** and which are implementation details free to change. Execution time can improve within an SLA; object memory addresses may not matter under **value semantics**; debug logs may lack ordering contracts. Conversely, audit trails, transactions, and wire protocols carry strict requirements.

**You cannot claim “two programs behave identically in every Java context”** merely because `equals` on return values is `true`.

## 3. Observation Matrix to Agree On Before Refactoring

| Category | Question before editing | Regression example |
| --- | --- | --- |
| Result | Same value, format, and ordering? | List order reversed |
| Errors | Same class, code, and failure timing? | `NumberFormatException` turns into `null` |
| Side effects | Same invocation count and sequence? | Audit written after email sent |
| State | Identical post-state of caller inputs and DB? | Caller's input list mutated |
| Resources | Are streams, files, sockets closed properly? | Forgot to close `Files.lines` |
| Identity | Do callers observe `==` or aliasing? | Returns new object instead of existing instance |
| Ordering | Encounter order or first-match required? | `findAny` replaces `findFirst` |
| Concurrency | Sequential, thread-safe, idempotent contract? | `parallelStream` introduces race |
| Timing | Timeouts, deadlines, backpressure? | Laziness surfaces failures too late |
| Arithmetic | Overflow, rounding, NaN, `BigDecimal` scale? | `double` drifts after regrouping |
| Security | Authorization checked at the same boundary? | Authorization skipped |
| Protocol | HTTP status codes, response bodies, events? | `404` turns into `500` |

A practical matrix includes columns for **“must preserve / free to vary / intentionally changing”** per observation type. Never assume every system shares the same contract.

### Equivalent Over Which Domain?

If old code threw on `quantityText = null` while new code returns business error `INVALID_QUANTITY`, that is a **behavior change** even if nicer to callers. Separate it into its own **commit/step** with updated specifications and tests.

## 4. Establish a Baseline with Characterization Tests

**Characterization testing** records what the system *actually does* before asserting what it *should do*. This is vital for legacy code lacking complete specs or tests.

Sample baseline table:

| Input | Current outcome | Current trace |
| --- | --- | --- |
| Valid SKU, quantity `2` | `Ok` | `start`, `accept` |
| Blank SKU | skip row | `start`, `reject:SKU` |
| Quantity `"abc"` | skip row | `start`, `reject:QTY` |
| Missing SKU | skip row | `start`, `reject:NOT_FOUND` |
| Insufficient stock | skip row | `start`, `reject:STOCK` |
| Price multiplication overflow | `ArithmeticException` | `start` before error |
| Multiple rows | keeps accepted input order | trace in input order |

**Caution:** characterization tests do not legitimize legacy bugs. They **expose existing behavior** so the team decides what to preserve and what to fix separately.

### Three Foundational Test Groups

- **Targeted examples:** `null`, empty, negative, valid/invalid numbers, overflow, duplicate IDs.
- **Differential / golden-master:** run both versions on identical inputs, comparing *result + trace + error*.
- **Property / metamorphic tests:** invariants, ordering, non-mutation, composition, data-derived properties.

A golden master can capture old bugs; pair it with **contract review and boundary testing** rather than blindly blessing every snapshot.

## 5. Incremental Migration Path in Small Slices

```mermaid
flowchart TD
    A["Running imperative code"] --> B["Document observation contract"]
    B --> C["Characterization tests"]
    C --> D["Introduce seams, isolate dependencies"]
    D --> E["Extract 1 pure function on data"]
    E --> F["Differential tests"]
    F --> G{"Observations preserved?"}
    G -->|No| H["Revert / fix one change"]
    H --> E
    G -->|Yes| I["Extract next step"]
    I --> J["Re-verify and measure performance"]
    J --> K["Roll out with monitoring"]
```

Safe sequence:

1. Build a **test harness** capturing old behavior.
2. Document allowed inputs and dependencies.
3. Extract normalization, parsing, validation, or math into **named functions**.
4. **Keep the loop and side effects in place** during early slices.
5. Replace **one branch cluster** with a `Decision`/`Result` once error precedence is understood.
6. Only after equivalence passes, consider Streams or deeper composition.
7. Separate I/O from the core along **real transaction boundaries**.
8. Measure performance and concurrency risks separately; never equate “fewer lines” with “faster”.

**Every step must be reversible:** small patches, reproducible tests, and clear change descriptions.

## 6. Seams: Isolate Dependencies Before Changing Computation Style

A **seam** is a point where a real dependency can be substituted in tests without modifying business logic.

Code coupled directly to the environment:

```java
static boolean isExpired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

To test against fixed instants, extract:

```java
static boolean isExpired(Instant deadline, Instant now) {
    return now.isAfter(deadline);
}
```

Boundary caller:

```java
Instant now = clock.instant();
boolean expired = isExpired(deadline, now);
```

`clock` is a caller-provided `Clock`. Calling `Instant.now()` at different moments **is not equivalent** to capturing one `now` snapshot for a whole batch if old requirements expected “live” time. Thus extracting time preserves behavior only when **read-timing semantics** match or are updated intentionally.

Likewise with databases:

```text
Legacy: lookup(x) inside every loop iteration
New:    snapshot whole table, then process
```

These **are not equivalent by default** if concurrent updates happen between lookups. Snapshotting is a **data-consistency decision**, not mere code cleanup.

## 7. Extract Pure Functions Before Removing Loops

Suppose element handling contains:

```java
String sku = raw.sku == null
    ? ""
    : raw.sku.trim().toUpperCase(Locale.ROOT);

if (sku.isEmpty()) {
    audit.record("reject:" + raw.id + ":SKU");
    continue;
}
```

Low-risk refactoring step:

```java
static String normalizeSku(String raw) {
    return raw == null
        ? ""
        : raw.trim().toUpperCase(Locale.ROOT);
}
```

At the call site:

```java
String sku = normalizeSku(raw.sku);
if (sku.isEmpty()) {
    audit.record("reject:" + raw.id + ":SKU");
    continue;
}
```

This is **extract method**: outputs and audit order stay identical, while normalization can now be unit-tested directly:

```text
normalizeSku(null)       = ""
normalizeSku("   ")      = ""
normalizeSku(" book-1 ") = "BOOK-1"
```

If the new version called `Objects.requireNonNull(raw)`, it changed the **null policy**; do not call that an unconditional behavior-preserving refactor.

## 8. Turn Business Branches into a `Decision`

From multiple `continue` statements, introduce an internal result value:

```text
LineDecision =
    Accepted(AcceptedLine, "accept:<id>")
  | Rejected(reason, "reject:<id>:<reason>")
```

In Java 8 (without standard sealed classes or records):

```java
final class Decision {
    final AcceptedLine accepted; // null means rejected, example only
    final String event;

    Decision(AcceptedLine accepted, String event) {
        this.accepted = accepted;
        this.event = event;
    }
}
```

This **packages the decision and intended audit string as data** without calling `audit.record` directly.

**Keeping the outer loop intact** preserves an important guarantee: each row still emits `start` before evaluation and one decision event afterward. If arithmetic throws an exception, the application retains the exact **preceding audit entries**.

In larger codebases, `Result<AcceptedLine,RejectReason>` or a stricter sum type avoids nullable fields. Yet on a first migration slice, introducing heavy abstractions prematurely can **increase risk**.

## 9. Pure Results Differ from Executed Effects

A function:

```java
Decision decideLine(RawLine line, Map<String, Product> catalog);
```

produces only a value in our model. By contrast:

```java
audit.record(decision.event);
```

is a **side effect** needing clear ownership and ordering.

Do not immediately rewrite the whole loop into:

```java
List<Decision> decisions = lines.stream()
    .map(line -> decideLine(line, catalog))
    .collect(Collectors.toList());

for (Decision decision : decisions) {
    audit.record(decision.event);
}
```

without checking the contract. If a later row throws an exception, the new version **writes zero audits**, whereas the legacy version already logged earlier rows. It also buffers every result in memory before emitting effects instead of streaming row-by-row.

**Equal final values on success do not imply equal *prefix effect traces* on failure.**

## 10. Observation Traces Include Both Order and Multiplicity

Given events:

```text
["start:A", "accept:A", "start:B", "reject:B:QTY"]
```

You cannot compare only **sets**:

```text
set(eventsOld) == set(eventsNew)
```

when the contract specifies **order and counts**. Compare ordered lists/sequences:

```java
oldTrace.equals(newTrace);
```

to assert exact order. In concurrent systems lacking a total order but enforcing **partial orders**, verify critical constraints like “authorization before write” and “commit before publish” rather than demanding identical cross-thread interleavings.

### Key Concept: Linearization Point

If a concurrent API promises each operation appears to take effect atomically at a single logical instant, changing execution paths can shift the **linearization point** or break linearizability. Passing a single-run test does not prove concurrency contracts hold. This lesson does not construct linearizability proofs; treat it as a **boundary requiring dedicated evaluation** before parallelizing or moving transactions.

## 11. Errors and Early Exits Are Also Behavior

A refactor can match on valid inputs while altering failure cases:

```java
// Legacy:
int n = Integer.parseInt(text);

// Refactored:
int n;
try {
    n = Integer.parseInt(text);
} catch (NumberFormatException ex) {
    n = 0;
}
```

This **changes behavior** on malformed inputs; it is not a preserving substitution. Conversely:

```java
// Preserve exception if contract requires it:
static int parseQuantity(String text) {
    return Integer.parseInt(text);
}
```

Also check **error precedence**: if both SKU and quantity are invalid and legacy checked SKU first, never swap to parsing quantity first just because a pipeline reads “nicer”.

**No stack trace does not mean correct:** refactoring to `.filter(...)` to drop bad rows **silently discards rejections** without throwing.

## 12. Immutability Aids Reasoning, Yet Copying Changes Semantics and Cost

Functional steps are easier to verify on immutable snapshots. Example:

```java
List<RawLine> snapshot = Collections.unmodifiableList(
    new ArrayList<>(input)
);
```

This makes a **structural copy of the `List`**; if `RawLine` is mutable, elements can still change. If copy timing differs from legacy read timing, outputs diverge when callers mutate sources concurrently.

Distinguish three cases:

1. **Legacy inputs already immutable by contract** → snapshotting preserves values while adding allocation cost.
2. **Legacy deliberately observed live mutations** → snapshotting alters semantics.
3. **Legacy read unsynchronized mutable data without protection** → “preserving a race” is not a goal; fixing the race is a contract change requiring dedicated testing.

An object with `final` fields holding a mutable `List` **is not deeply immutable**. Inspect the **object graph**, not just the `final` keyword.

## 13. Complete Java 8 Program: Two Implementations, One Contract

The lab below demonstrates a **deliberately scoped migration**. An order processor reads `RawLine` items, looks up products in a stable catalog `Map`, and logs ordered events to an `AuditSink`.

**Contract preserved in this demo:**

- Iterate rows in **input order**.
- Record `start:<id>` **before processing** each row.
- When data is invalid, record `reject:<id>:<reason>` and **continue to the next row**.
- When valid, record `accept:<id>` and add `AcceptedLine` to the report.
- Check errors in exact order: `SKU → QTY → NOT_FOUND → STOCK → pricing`.
- If `long` multiplication or addition overflows, **throw `ArithmeticException`** rather than turning it into a business rejection.
- Reports and event traces must match on both valid and invalid inputs.
- Sample inputs use immutable value objects and a stable `Map` throughout each run.

`Legacy` uses a loop with multiple `continue` branches. `Refactored` **keeps the audit loop** while moving decision logic into pure `decideLine`.

Save as `GradualRefactorDemo.java`:

```text
javac GradualRefactorDemo.java
java GradualRefactorDemo
```

Requires no JUnit or FP libraries beyond Java 8.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Random;

public final class GradualRefactorDemo {

    static final class RawLine {
        final String id;
        final String sku;
        final String quantityText;

        RawLine(String id, String sku, String quantityText) {
            this.id = Objects.requireNonNull(id, "id");
            this.sku = sku;                  // May be null from raw source.
            this.quantityText = quantityText; // May be null.
        }
    }

    static final class Product {
        final String sku;
        final long priceCents;
        final int available;

        Product(String sku, long priceCents, int available) {
            this.sku = Objects.requireNonNull(sku);
            if (priceCents < 0 || available < 0) {
                throw new IllegalArgumentException("Invalid catalog");
            }
            this.priceCents = priceCents;
            this.available = available;
        }
    }

    static final class AcceptedLine {
        final String id;
        final String sku;
        final int quantity;
        final long subtotalCents;

        AcceptedLine(
            String id, String sku, int quantity, long subtotalCents
        ) {
            this.id = id;
            this.sku = sku;
            this.quantity = quantity;
            this.subtotalCents = subtotalCents;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof AcceptedLine)) return false;
            AcceptedLine x = (AcceptedLine) other;
            return quantity == x.quantity
                && subtotalCents == x.subtotalCents
                && Objects.equals(id, x.id)
                && Objects.equals(sku, x.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(id, sku, quantity, subtotalCents);
        }

        @Override
        public String toString() {
            return id + ":" + sku + "×" + quantity
                + "=" + subtotalCents;
        }
    }

    static final class Report {
        final List<AcceptedLine> accepted;
        final long totalCents;

        Report(List<AcceptedLine> accepted, long totalCents) {
            this.accepted = Collections.unmodifiableList(
                new ArrayList<>(accepted)
            );
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Report)) return false;
            Report x = (Report) other;
            return totalCents == x.totalCents
                && accepted.equals(x.accepted);
        }

        @Override
        public int hashCode() {
            return Objects.hash(accepted, totalCents);
        }

        @Override
        public String toString() {
            return "Report{accepted=" + accepted
                + ", totalCents=" + totalCents + "}";
        }
    }

    interface AuditSink {
        void record(String event);
    }

    static final class Trace implements AuditSink {
        private final List<String> events = new ArrayList<>();

        @Override
        public void record(String event) {
            events.add(event);
        }

        List<String> snapshot() {
            return Collections.unmodifiableList(
                new ArrayList<>(events)
            );
        }
    }

    // Legacy path: conditions and effects interleaved in loop.
    static final class Legacy {
        static Report process(
            List<RawLine> input,
            Map<String, Product> catalog,
            AuditSink audit
        ) {
            List<AcceptedLine> accepted = new ArrayList<>();
            long total = 0;

            for (RawLine line : input) {
                audit.record("start:" + line.id);

                String sku = line.sku == null
                    ? ""
                    : line.sku.trim().toUpperCase(Locale.ROOT);

                if (sku.isEmpty()) {
                    audit.record("reject:" + line.id + ":SKU");
                    continue;
                }

                final int quantity;
                try {
                    quantity = Integer.parseInt(
                        line.quantityText
                    );
                } catch (NumberFormatException ex) {
                    audit.record("reject:" + line.id + ":QTY");
                    continue;
                }

                if (quantity <= 0 || quantity > 1000) {
                    audit.record("reject:" + line.id + ":QTY");
                    continue;
                }

                Product product = catalog.get(sku);
                if (product == null) {
                    audit.record(
                        "reject:" + line.id + ":NOT_FOUND"
                    );
                    continue;
                }

                if (quantity > product.available) {
                    audit.record("reject:" + line.id + ":STOCK");
                    continue;
                }

                long subtotal = Math.multiplyExact(
                    product.priceCents,
                    (long) quantity
                );

                accepted.add(new AcceptedLine(
                    line.id, sku, quantity, subtotal
                ));
                audit.record("accept:" + line.id);
                total = Math.addExact(total, subtotal);
            }

            return new Report(accepted, total);
        }
    }

    // Value object describing decision without emitting audit yet.
    static final class Decision {
        final AcceptedLine accepted; // null if rejected.
        final String auditEvent;

        private Decision(
            AcceptedLine accepted, String auditEvent
        ) {
            this.accepted = accepted;
            this.auditEvent = auditEvent;
        }

        static Decision accept(AcceptedLine line) {
            return new Decision(
                line,
                "accept:" + line.id
            );
        }

        static Decision reject(String id, String reason) {
            return new Decision(
                null,
                "reject:" + id + ":" + reason
            );
        }
    }

    // Two small transformations, separated from side effects.
    static String normalizeSku(String input) {
        return input == null
            ? ""
            : input.trim().toUpperCase(Locale.ROOT);
    }

    // Skip Result in the first slice: keep policy that all
    // parse/range failures map to QTY, matching legacy code.
    static Integer parseQuantityOrNull(String raw) {
        final int value;
        try {
            value = Integer.parseInt(raw);
        } catch (NumberFormatException ex) {
            return null;
        }
        return value > 0 && value <= 1000
            ? Integer.valueOf(value)
            : null;
    }

    // Functional core: decides solely from two stable inputs.
    static Decision decideLine(
        RawLine line,
        Map<String, Product> catalog
    ) {
        String sku = normalizeSku(line.sku);
        if (sku.isEmpty()) {
            return Decision.reject(line.id, "SKU");
        }

        Integer quantity = parseQuantityOrNull(
            line.quantityText
        );
        if (quantity == null) {
            return Decision.reject(line.id, "QTY");
        }

        Product product = catalog.get(sku);
        if (product == null) {
            return Decision.reject(line.id, "NOT_FOUND");
        }

        if (quantity > product.available) {
            return Decision.reject(line.id, "STOCK");
        }

        long subtotal = Math.multiplyExact(
            product.priceCents,
            (long) quantity
        );

        return Decision.accept(new AcceptedLine(
            line.id, sku, quantity, subtotal
        ));
    }

    // Refactored path: effects stay at exact positions.
    static final class Refactored {
        static Report process(
            List<RawLine> input,
            Map<String, Product> catalog,
            AuditSink audit
        ) {
            List<AcceptedLine> accepted = new ArrayList<>();
            long total = 0;

            for (RawLine line : input) {
                audit.record("start:" + line.id);

                Decision decision = decideLine(line, catalog);

                if (decision.accepted != null) {
                    accepted.add(decision.accepted);
                }

                audit.record(decision.auditEvent);

                if (decision.accepted != null) {
                    total = Math.addExact(
                        total,
                        decision.accepted.subtotalCents
                    );
                }
            }

            return new Report(accepted, total);
        }
    }

    // Captures chosen observations under the same test setup.
    static final class Observation {
        final Report report;
        final RuntimeException exception;
        final List<String> auditTrace;

        Observation(
            Report report,
            RuntimeException exception,
            List<String> auditTrace
        ) {
            this.report = report;
            this.exception = exception;
            this.auditTrace = auditTrace;
        }

        boolean equivalentTo(Observation other) {
            Class<?> leftError = exception == null
                ? null
                : exception.getClass();
            Class<?> rightError = other.exception == null
                ? null
                : other.exception.getClass();

            return Objects.equals(report, other.report)
                && Objects.equals(leftError, rightError)
                && auditTrace.equals(other.auditTrace);
        }

        @Override
        public String toString() {
            return "Observation{report=" + report
                + ", error=" + (
                    exception == null
                        ? "none"
                        : exception.getClass().getSimpleName()
                )
                + ", trace=" + auditTrace + "}";
        }
    }

    static Observation observe(
        List<RawLine> input,
        Map<String, Product> catalog,
        boolean newVersion
    ) {
        Trace trace = new Trace();
        Report report = null;
        RuntimeException exception = null;

        try {
            report = newVersion
                ? Refactored.process(input, catalog, trace)
                : Legacy.process(input, catalog, trace);
        } catch (RuntimeException ex) {
            exception = ex;
        }

        return new Observation(
            report,
            exception,
            trace.snapshot()
        );
    }

    static int testCount = 0;

    static void equivalent(
        String name,
        List<RawLine> input,
        Map<String, Product> catalog
    ) {
        Observation oldRun = observe(
            input, catalog, false
        );
        Observation newRun = observe(
            input, catalog, true
        );

        if (!oldRun.equivalentTo(newRun)) {
            throw new AssertionError(
                name + " differs"
                    + "\nOLD " + oldRun
                    + "\nNEW " + newRun
            );
        }
        testCount++;
    }

    static RawLine row(
        String id,
        String sku,
        String quantity
    ) {
        return new RawLine(id, sku, quantity);
    }

    static Map<String, Product> catalog() {
        Map<String, Product> map = new HashMap<>();
        map.put("BOOK-1", new Product(
            "BOOK-1", 1000L, 5
        ));
        map.put("PEN", new Product(
            "PEN", 250L, 30
        ));
        map.put("HUGE", new Product(
            "HUGE", Long.MAX_VALUE, 2
        ));
        return Collections.unmodifiableMap(map);
    }

    // Generates deterministic inputs to compare across combinations.
    static List<RawLine> randomBatch(
        Random random,
        int batchNumber
    ) {
        String[] skus = {
            " BOOK-1 ", "PEN", "MISSING", "", null, "HUGE"
        };
        String[] quantities = {
            "1", "2", "0", "-1", "abc", "6", null, "1001"
        };

        int size = random.nextInt(8);
        List<RawLine> rows = new ArrayList<>();

        for (int i = 0; i < size; i++) {
            rows.add(row(
                "B" + batchNumber + "-" + i,
                skus[random.nextInt(skus.length)],
                quantities[random.nextInt(quantities.length)]
            ));
        }

        return rows;
    }

    public static void main(String[] args) {
        Map<String, Product> products = catalog();

        List<RawLine> sample = Arrays.asList(
            row("A", " book-1 ", "2"),
            row("B", "BOOK-1", "abc"),
            row("C", "PEN", "3"),
            row("D", "MISSING", "1"),
            row("E", "", "1"),
            row("F", "BOOK-1", "6")
        );

        equivalent("sample", sample, products);
        equivalent("empty", Collections.<RawLine>emptyList(),
            products);
        equivalent("null-fields", Arrays.asList(
            row("NULL1", null, "2"),
            row("NULL2", "PEN", null)
        ), products);
        equivalent("duplicate-id", Arrays.asList(
            row("DUP", "PEN", "1"),
            row("DUP", "PEN", "2")
        ), products);
        equivalent("overflow", Arrays.asList(
            row("GOOD", "PEN", "1"),
            row("BIG", "HUGE", "2")
        ), products);

        Random random = new Random(20261207L);
        for (int i = 0; i < 200; i++) {
            equivalent(
                "generated-" + i,
                randomBatch(random, i),
                products
            );
        }

        Observation demo = observe(sample, products, true);
        System.out.println(demo);
        System.out.println(
            "PASS " + testCount + " differential checks"
        );
    }
}
```

### Reading the Output

On `sample`:

```text
start:A -> accept:A
start:B -> reject:B:QTY
start:C -> accept:C
start:D -> reject:D:NOT_FOUND
start:E -> reject:E:SKU
start:F -> reject:F:STOCK
```

Accepted lines are A and C with subtotals `2000` and `750` cents; `totalCents` is `2750`. The program prints the refactored `Observation` and reports **205 differential checks**: 5 hand-written cases and 200 deterministic seeded cases.

**What is verified:** on the tested inputs, both versions match on `Report` by `equals`, **runtime exception class** on failure, and **audit trace sequence**. Stack traces are not compared verbatim since line numbers naturally shift during refactoring; latency and memory are omitted since they require separate measurement.

**Limitations:** this listing **is not compiled/executed inside this document** and does not prove equivalence for all inputs. `AuditSink` here is an in-memory recorder; real I/O can fail or exhibit different timing. `ArithmeticException` and prefix trace tests illustrate one slice of observations rather than covering transactions, cancellation, and concurrency of real systems.

## 14. Why Does the Refactored Version Still Keep `for`?

Compare the orchestration block:

```java
for (RawLine line : input) {
    audit.record("start:" + line.id);
    Decision decision = decideLine(line, catalog);

    if (decision.accepted != null) {
        accepted.add(decision.accepted);
    }
    audit.record(decision.auditEvent);

    if (decision.accepted != null) {
        total = Math.addExact(
            total, decision.accepted.subtotalCents
        );
    }
}
```

The loop acts as the **imperative shell**:

- Emits real events at exact points.
- Accumulates results in local scope.
- Governs ordering and exception behavior.
- Avoids materializing every `Decision` before emitting events.

`decideLine` is the **functional core**: takes one row and a stable catalog, returning decision data or throwing the contracted arithmetic exception.

In an initial migration slice, keeping the `for` loop is **safer and clearer** than using a Stream with `peek` to emit audits.

### Does Local Mutation in the Shell Mean “Bad FP”?

No. The goal is **controlling mutation**. A local `ArrayList` accumulator not shared across threads and unexposed until finished is a sound implementation choice. What matters is **keeping shared mutable state out of business rules**.

## 15. Checking Effects When an Exception Occurs Mid-Batch

Consider the input:

```text
1. PEN, quantity=1
2. HUGE, quantity=2
3. BOOK-1, quantity=1
```

`HUGE` costs `Long.MAX_VALUE` with quantity `2`, so `Math.multiplyExact` throws `ArithmeticException`.

In both demo versions:

```text
start:1
accept:1
start:2
<ArithmeticException>
```

Neither `accept:2` nor `start:3` appears. This **preserves the prefix trace** before failure.

Refactoring to `input.stream().map(GradualRefactorDemo::decideLine).collect(toList())` and auditing **afterward** loses the `start`/`accept` events prior to the crash. That is a real change in effect timing.

### Why Comparing Exception Classes Alone Is Not Always Enough

In the demo, checking only exception class matches our **chosen contract**. Real systems may also need to compare:

- Error codes.
- `getCause()` and wrapped exceptions.
- HTTP status codes or response bodies.
- Failures recorded to audit logs.
- Transaction rollback or commit scope.
- Persisted state modified so far.

**Always expand the observation tuple to match the real contract**, rather than blindly copying the example's comparator.

## 16. Distinguish “Preserving Right Behavior” from “Intentionally Fixing Wrong Behavior”

Suppose stakeholders want blank SKUs to change from:

```text
reject:SKU and continue processing the batch
```

to:

```text
Err(INVALID_SKU) and abort the whole batch
```

That is a **switch to fail-fast policy**, no longer equivalent to legacy code on blank SKUs.

Separate the work:

1. **Refactor A:** extract `normalizeSku` and `decideLine`, still recording `reject` and continuing.
2. **Business change B:** abort batch on bad SKU, updating specs and tests.
3. **Technical change C:** consider `Result<T,E>` for clearer error modeling.
4. **Rollout D:** monitor error codes and rejection rates as expected.

Mixing A + B + C into one giant PR makes it hard to tell whether a regression stems from **syntax, error modeling, or the new policy**.

## 17. Layer-by-Layer Oracles: Value, Effect, State

Good verification separates three oracles:

```text
Value oracle:
  reportOld == reportNew under value semantics

Effect oracle:
  auditTraceOld == auditTraceNew in exact order

State oracle:
  post-execution external state / inputs match
```

For database writers, the state oracle inspects **rows actually inserted/updated**, write counts, versions, and transaction status (in isolated tests). For message publishers, it checks **publish counts and correlation order** per contract.

Avoid blanket `verify(any())` mocks that prove a call happened while ignoring **order and count**. Match assertions to the contract without over-coupling tests to irrelevant internal details.

## 18. Small Handcrafted Refactors First, Property-Based Checks Second

In `main`, handcrafted cases cover:

- Empty batch.
- Null SKU and null quantity.
- Malformed quantities.
- Duplicate IDs (not auto-merged).
- Insufficient stock.
- Overflow.
- Multi-row ordering.

Fixed-seed generation exercises extra combinations, catching counterexamples missed by small suites while still remaining **finite testing**.

When a discrepancy appears, **shrink the counterexample** down to one or two rows, simplify SKU/quantity to edge values, and save both input and seed. Add that minimal counterexample to the handcrafted suite so it persists even if the generator changes.

**Never use non-deterministic external state** during equivalence checks unless varying environment state is itself under test. Differential tests work best when **both versions see identical snapshots and conditions**.

## 19. Converting a `for` Loop to a Stream: Not Just Syntax

Compare a sequential loop:

```java
List<Integer> squares = new ArrayList<>();
for (int number : numbers) {
    if (number > 0) {
        squares.add(number * number);
    }
}
```

with a pipeline:

```java
List<Integer> squares = numbers.stream()
    .filter(n -> n > 0)
    .map(n -> n * n)
    .collect(Collectors.toList());
```

When `numbers` is ordered, unmutated during execution, callbacks are side-effect-free, and output is treated as an **encounter-ordered list of values**, both can be equivalent.

Still, ask:

- Did the old loop **log, record metrics, or call callbacks** inside branches?
- Was the accumulator list shared with the caller?
- If `numbers` is null or contains nulls, do exceptions match?
- Did `break` or `continue` occur at a different spot than the new `filter`?
- Can multiplication overflow, and does the contract expect **wraparound** or **throw**?
- Could another thread mutate `numbers`?
- Do callers depend on **the exact collection class, mutability, or reference identity**?

**Non-preserving example:**

```java
for (int n : numbers) {
    if (n <= 0) {
        audit.record("ignored:" + n);
        continue;
    }
    output.add(n * n);
}
```

Refactoring to `.filter(n -> n > 0).map(...)` **drops all `ignored` events**. If auditing is contracted, that substitution is invalid.

### `peek` Is Not a Reliable Audit Step

```java
numbers.stream()
    .peek(n -> audit.record("seen:" + n))
    .filter(n -> n > 0)
    .count();
```

Stream pipelines and terminals can optimize away stages based on source size or short-circuiting; side-effecting `peek`/`map` callbacks **must never hold mandatory business events**. Keep orchestration owning critical audits.

## 20. `filter` and `map` Order Cannot Be Swapped Arbitrarily

Two pipelines:

```java
values.stream()
    .map(Integer::parseInt)
    .filter(n -> n > 0)
    .collect(Collectors.toList());
```

and:

```java
values.stream()
    .filter(s -> !s.isEmpty())
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

are not equivalent: one `filter` checks **parsed integers**, the other checks **raw strings**. Inputs like `"-3"` or `"N/A"` diverge immediately.

Even with pure functions:

```java
stream.map(f).filter(p);
```

is not generally identical to:

```java
stream.filter(p).map(f);
```

because `p` expects `f`'s **output type and domain meaning**; rewriting onto raw inputs requires `p(f(x))`, which may evaluate `f` twice or shift exception timing.

### Early Termination Is Part of Behavior

With:

```java
List<String> raw = Arrays.asList("10", "N/A");

Optional<Integer> first = raw.stream()
    .map(Integer::parseInt)
    .findFirst();
```

on an ordered sequential Stream, `findFirst` can return `10` without parsing `"N/A"`. Replacing it with `.collect(toList()).get(0)` **forces full materialization** and throws `NumberFormatException` on `"N/A"`.

Never compare only **happy-path outputs** and declare two pipelines equivalent.

## 21. Collectors and Result Immutability

A loop might return a mutable `ArrayList`:

```java
List<String> result = new ArrayList<>();
result.add("A");
return result;
```

While refactored code returns an unmodifiable view:

```java
return Collections.unmodifiableList(
    new ArrayList<>(result)
);
```

Initially their contents match, yet afterward:

```java
returned.add("B");
```

**behaves differently**: one succeeds while the other throws `UnsupportedOperationException`. If callers were allowed to mutate the returned list by contract, that breaks the API.

### Do Not Assume Mutability from Collector Names

```java
.collect(Collectors.toList())
```

in Java 8 **makes no guarantee** on the exact `List` class, mutability, serializability, or thread safety. Never write a contract assuming “definitely returns a mutable `ArrayList`” based on one JDK version's behavior.

If a mutable `ArrayList` is truly required:

```java
.collect(Collectors.toCollection(ArrayList::new))
```

If an unmodifiable snapshot is truly required:

```java
List<String> tmp = stream.collect(Collectors.toList());
return Collections.unmodifiableList(
    new ArrayList<>(tmp)
);
```

Switching from a mutable to an immutable contract **can be a good design improvement**, provided you publish and test it as an explicit API change rather than calling it a pure syntax refactor.

### Duplicate Keys in `toMap`

```java
Map<String, User> byEmail = users.stream()
    .collect(Collectors.toMap(
        User::email,
        Function.identity()
    ));
```

On duplicate emails, `toMap` without a merge function **throws `IllegalStateException`**. Imperative code:

```java
for (User u : users) {
    map.put(u.email(), u);
}
```

instead **keeps the last entry** for duplicate keys. They are **not equivalent** on duplicate inputs.

To preserve **last-wins** semantics on an ordered sequential stream with no concurrent updates:

```java
.collect(Collectors.toMap(
    User::email,
    Function.identity(),
    (first, second) -> second
))
```

Still verify assumptions before switching to parallel/unordered streams or `toConcurrentMap`. When order sensitivity is high, keeping an explicit loop with documented merge logic is often clearer.

## 22. `reduce` Is Safe Only When Combine Laws Match

Simple sum:

```java
int sum = numbers.stream().reduce(0, Integer::sum);
```

Regrouping a `reduce` safely requires valid **identity** and **associativity**.

Formally:

\[
e \oplus x = x = x \oplus e
\]

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

For instance, subtraction:

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

violates those laws; results vary with partitioning. Being parallelizable syntactically never makes a combine function **mathematically or business-valid**.

### Mutation Inside Accumulators

Never replace:

```java
List<Integer> out = new ArrayList<>();
for (Integer n : numbers) {
    out.add(n);
}
```

with a `reduce` passing **a single shared mutable `List`** as identity and mutating it in parallel.

Use a properly designed `Collector`:

```java
List<Integer> out = numbers.parallelStream()
    .collect(Collectors.toList());
```

With a valid Collector, Stream manages isolated accumulators per contract. If accumulating errors while preserving order and metadata, verify collector characteristics and **never assume collectors are `CONCURRENT`**.

### Overflow and Grouping

Standard `int` addition wraps modulo \(2^{32}\), whereas `Math.addExact` can throw. If legacy code had:

```java
total = Math.addExact(total, amount);
```

changing parenthesization inside `reduce` can **trigger overflow exceptions on different intermediate groups**, even when the exact mathematical total fits. Preserve **failure behavior** explicitly rather than relying solely on integer addition associativity.

## 23. Switching Exceptions to `Result` Is a Contract Change Unless Standardized

Legacy API:

```java
int parse(String text) {
    return Integer.parseInt(text);
}
```

throws `NumberFormatException` on malformed input.

New API:

```java
Result<Integer, ParseError> parse(String text);
```

returns `Err(INVALID_NUMBER)` instead of throwing. While **cleaner at call sites**, this changes:

- Return type and caller code.
- Exception class/message/stack trace.
- How callbacks handle failures.
- Error precedence and how many steps run.
- How errors map across HTTP or job boundaries.

Use **two phases** to lower risk:

1. Keep the legacy API intact while extracting parsing into a **pure helper** that still throws as before.
2. Introduce the new `Result` API and update **contracts, tests, and callers** deliberately when switching error models.

### Never Conflate Data Errors with Infrastructure Failures

```text
SKU does not exist => Err(NOT_FOUND)
DB disconnected    => never turn into Err(NOT_FOUND)
```

Adapters can map `SQLException` into a structured infrastructure error preserving `cause` per policy. Never catch `Exception` and return `Optional.empty()` just so pipelines “never throw”.

### Error Precedence Under `flatMap`

```text
normalize SKU
  -> parse quantity
  -> lookup product
  -> ensure stock
```

Swapping `parse quantity` and `lookup product` changes which error returns when **both fields are bad**, even if both functions are individually pure. `flatMap` is associative, **not commutative** across dependent steps.

## 24. `Optional`, `null`, and Lazy Fallbacks Can Shift Semantics

Refactoring a null-check:

```java
String name = storedName != null
    ? storedName
    : computeFallback();
```

into:

```java
String name = Optional.ofNullable(storedName)
    .orElse(computeFallback());
```

passes an already-evaluated argument to `orElse`, so `computeFallback()` **executes even when `storedName` is non-null**.

If the fallback is costly or does I/O, the two differ in **effect timing and execution count**. To keep deferred evaluation:

```java
String name = Optional.ofNullable(storedName)
    .orElseGet(() -> computeFallback());
```

`orElseGet` defers the fallback, though it **does not cache** across repeated calls.

### `Optional.map` Differs from Arbitrary Nullable Composition

In Java 8:

```java
Function<String, String> f = x -> null;
Function<String, String> g =
    x -> x == null ? "DEFAULT" : x;
```

When `Optional.map(f)` sees `null`, it turns into `empty`; `map(f.andThen(g))` can recover `"DEFAULT"`. Never apply Functor laws **unconditionally** to `null`-returning callbacks when preserving Java `Optional` semantics.

**Contracts must define** whether `null` means valid absence, bad data, or an invariant violation; never let a syntax refactor decide for the product.

## 25. Reference Identity, Aliasing, and Object-Returning APIs

Legacy method:

```java
List<String> currentItems() {
    return backingList;
}
```

returns the **same reference** as the internal list. New method:

```java
List<String> currentItems() {
    return new ArrayList<>(backingList);
}
```

returns a copy.

On initial inspection, both lists pass `.equals()`; yet afterward:

```java
List<String> x = service.currentItems();
x.add("X");
```

one mutates `backingList` while the other does not. In Java, **aliasing is observable behavior** whenever callers can mutate.

### Identity Can Be Observed Even Without Mutation

```java
Money a = calculatePrice(input);
Money b = calculatePrice(input);

boolean sameReference = a == b;
```

If a refactor replaces two allocations with a cached instance, `sameReference` flips. If the contract promises **value semantics** and forbids relying on `==`, caching is valid under that observation model; otherwise verify carefully.

### Deep Immutability and Snapshot Timing

`Collections.unmodifiableList(original)` returns a **read-only view**; mutating `original` still changes what the view shows. For a structural snapshot, copy with `new ArrayList<>(original)` before wrapping. Even then, mutable elements are not deep-copied.

**Switching from a live view to a snapshot** changes semantics whenever the backing source can mutate.

## 26. Arithmetic: Right Formula Does Not Mean Bit-for-Bit Equivalence

In real numbers:

\[
(a+b)+c = a+(b+c)
\]

Yet in Java `double`:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
```

Regrouping additions changes **results** due to floating-point rounding.

### Currency and Rounding

Two expressions:

```text
round(unitPrice * quantity * rate)
```

and:

```text
round(unitPrice * rate) * quantity
```

do not always match. This matters deeply for taxes, discounts, payroll, and per-transaction fees.

When legacy code uses `BigDecimal`, check:

- Scale and `RoundingMode`.
- `equals` compares value and scale, while `compareTo` compares numeric order.
- Where rounding occurs per step.
- Unit conversion and currency boundaries.

**Never simultaneously refactor to stream/reduce and change the monetary model** without regression tests covering rounding policies and boundaries.

## 27. Do Not Lose I/O and Resource Lifecycles

Legacy code:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
```

`processLine` is illustrative. `reader` closes on `try-with-resources` exit even if processing throws.

Refactored to Stream:

```java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(line -> processLine(line));
}
```

In Java 8, `Files.lines` returns a Stream bound to an OS file handle; keep **`try-with-resources`** and never return the Stream past the resource scope so callers consume a closed stream.

A refactor like:

```java
Stream<String> lines = Files.lines(path);
return lines.filter(...);
```

leaves **callers unclear on who owns closing the Stream**, risking file-descriptor leaks or lazy-evaluation failures.

### Equivalence Includes Close-Time Exceptions

`try-with-resources` preserves cleanup failures as **suppressed exceptions** when both body and `close()` throw. Switching to manual closing can drop suppressed exceptions. Check `Caused by`, `Suppressed`, and close paths when error details are contracted.

## 28. Concurrency Is Never a “Free” Refactor

Sequential code:

```java
List<Quote> quotes = requests.stream()
    .map(this::calculateQuote)
    .collect(Collectors.toList());
```

changed to:

```java
List<Quote> quotes = requests.parallelStream()
    .map(this::calculateQuote)
    .collect(Collectors.toList());
```

can alter:

- Which thread executes callbacks.
- Order and timing of callback **side effects** if any exist.
- Which exception surfaces first when multiple items fail.
- CPU, memory, contention, and GC pressure.
- Data races when callbacks touch shared mutable state.
- Coupling to thread-local transaction or security contexts.

For genuinely pure `calculateQuote` taking immutable inputs and returning values, parallelism is easier to consider — yet **never guaranteed faster**. Measure against data size and per-element cost.

### `forEach` and `forEachOrdered`

On parallel streams, `forEach` **does not preserve encounter order**. `forEachOrdered` preserves encounter order when the source is ordered, yet does not turn DB-writing callbacks into atomic transactions or eliminate coordination costs.

When write order is a hard contract, a clear sequential shell is often far safer than “fixing” it with `forEachOrdered` while transactions remain unmanaged.

### Risk of “Passing Only in Sequential Tests”

Code appending to a shared `ArrayList` inside `parallelStream().forEach(list::add)` can silently lose elements. Sequential differential tests **cannot verify concurrency safety**. Treat concurrency as a **separate test axis**.

## 29. Laziness, `Supplier`, and Caching: Evaluation Count Is a Design Concern

Refactoring eager evaluation:

```java
long total = expensivePureCalculation();
return total + total;
```

into lazy evaluation:

```java
Supplier<Long> total =
    () -> expensivePureCalculation();
return total.get() + total.get();
```

executes the calculation **twice**. For pure non-throwing functions, values match, yet CPU, I/O, or exception timing changes.

Conversely, if `expensivePureCalculation()` hits a DB or generates an ID, running twice alters **business behavior**.

### Memoization Is Not Automatically Preserving

Computing eagerly once:

```java
// Conceptual:
long computed = expensivePureCalculation();
Supplier<Long> cached = () -> computed;
```

shifts **computation timing** back to eager. *Lazy + memoized* needs deliberate design covering concurrency, `null`s, exceptions, and cache lifetimes.

Long-lived caches increase **retained heap**. Closures capturing large lists pin entire object graphs until tasks finish or get collected.

**Never treat “pure callback” as proof that memory, timing, and resource-lifecycle changes are harmless.**

## 30. Gradual Rollout on Live Production Systems

In production, refactoring carries **release risk**, not just unit-test risk.

A *strangler / slice-by-slice* rollout plan:

1. **Measure legacy behavior:** rejection rates by reason, processing latency, error counts, contracted event order.
2. **Capture deterministic fixtures:** store valid and failing cases, policy versions, and snapshots.
3. **Extract one small logic slice:** e.g., SKU normalization while keeping audit placement intact.
4. **Run offline/shadow comparisons on authorized data:** evaluate both versions, ensuring **shadow runs emit no real side effects**.
5. **Enable progressively** with proper tests and observability in place.
6. **Monitor divergence:** outputs, error codes, p95/p99 latency, DB query counts, rejection rates.
7. **Keep a clean rollback path:** preserve versions without corrupting schemas or persisted records.
8. **Expand scope** incrementally once metrics confirm safety.

### Shadow Execution Must Prevent Double Effects

Never do:

```java
legacy.placeOrder(request);
refactored.placeOrder(request);
```

if both write to databases or send emails. That “comparison” places orders twice.

A safer pattern:

```text
request + snapshot
    -> legacy pure decision (no commit)
    -> new pure decision (no commit)
    -> compare expected value/error/trace
    -> execute real effects along ONE path only
```

If legacy code cannot yet separate decision from effect, use **isolated environments, mocks/fakes, or read-only snapshots**. Never enable shadow execution against live production I/O without assessing double-effect risks.

## 31. Evaluating the Design: Better Along Which Dimensions?

Never judge a refactor by **fewer lines of code**. Use an evidence-based criteria table:

| Criterion | Question | Appropriate evidence |
| --- | --- | --- |
| Behavior preservation | Do results, errors, and effects match contract? | Differential and characterization tests |
| Locality | Are rules separated from I/O and hidden state? | Dependency review, unit tests |
| Readability | Does each stage have clear names, types, contracts? | Code review, bug walkthroughs |
| Testability | Can bugs be reproduced with minimal inputs? | Unit tests, shrunk counterexamples |
| Performance | Are latency, allocations, and peak heap acceptable? | Benchmarks/profilers under realistic load |
| Resources | Are I/O, streams, caches, and pools managed? | Resource tests, production telemetry |
| Modifiability | Can rules evolve with minimal shell changes? | Change-impact review |
| Operational risk | Are rollback, idempotency, and telemetry ready? | Deployment plan, runbooks |

**Hard gate:** if contracted behavior breaks, high scores on “readability” or “functional style” **never compensate** for the regression. When a behavior change is approved, update the contract and evaluate against the new baseline.

### Structured Before–After Comparison

Example:

| Aspect | Before | After | Conclusion |
| --- | --- | --- | --- |
| SKU validation | Inline in loop | Pure `normalizeSku` | Easier to test |
| Quantity validation | `try/catch` in loop | `parseQuantityOrNull` | Preserves `QTY` failure |
| Audit | Logged in loop | Logged in shell | Order preserved |
| Result | Mutable accumulator then `Report` | Same | Type/value preserved |
| Overflow error | `ArithmeticException` | `ArithmeticException` | Error class preserved |
| Resources | No I/O in demo | No I/O added | Scope preserved |
| Concurrency | Sequential | Sequential | No unverified parallelism |
| Unit testability | Must run entire loop | Test `decideLine` directly | Clear improvement |

Also document **what has not improved yet**. For example, `Decision` in the demo still uses a nullable field; moving to a stricter sum type can be a **follow-up slice** with its own preservation tests.

## 32. Three Scenarios Requiring a Keep-or-Change-Contract Decision

### Scenario A — CSV Importer Needs All Errors Reported

Legacy stopped at the first invalid row; product now wants **all invalid rows**. While `Validation` is a great fit, it **is not equivalent** to legacy fail-fast behavior.

Sensible plan:

```text
Refactor A: extract pure parse/validate, keep fail-fast.
Product change B: specify multi-row error report schema.
Refactor C: introduce Validation/traverse per new contract.
Release D: notify and verify clients reading the error format.
```

Lesson: **changing error-composition semantics is a business change whenever clients observe errors**.

### Scenario B — Mandatory Audit Before State Mutation

Legacy flow:

```text
authorize -> audit -> update -> publish
```

Someone suggests running audit and publish “in parallel for speed”. If audit order, transactions, or post-commit publishing are contracted, this change requires **modeling ordering and failures explicitly** rather than trusting `CompletableFuture` or `parallelStream` names.

Separation can look like:

```text
pure: decide(command, snapshot) -> Decision
shell: authorize -> persist/commit -> publish per policy
```

However, **exact shell sequence must obey system requirements**. Never move audit after commit if the legacy contract requires recording beforehand, unless approved.

### Scenario C — Making Pricing Pure

Legacy function:

```java
long quote(String sku, int quantity) {
    return db.findPrice(sku) * quantity;
}
```

(Pseudocode omitting nulls, transactions, and overflow.)

Extracting:

```java
long quote(long unitPriceCents, int quantity) {
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

simplifies rule testing yet **is not a drop-in replacement**:

- The new function accepts a **pre-fetched price**, so who reads it and when?
- Legacy `*` wrapped on overflow, whereas `Math.multiplyExact` throws.
- Do currency and rounding still match?
- Is price read inside the same transaction/snapshot?
- Do callers observe DB exceptions?

To perform a pure refactor first, keep legacy arithmetic and read timing in the shell; treat **fixing overflow** as a separate evaluated change.

## 33. Anti-Patterns That Commonly Break Behavior

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Replacing loop with side-effecting `forEach` untested | Shifts order or timing | Keep sequential shell / verify contract |
| Logging audits inside `peek` | Lazy/elided optimization risks | Audit at explicit boundary |
| `.map(f).collect(...)` then auditing | Drops prefix effects on mid-batch crash | Keep interleaving or update contract |
| Comparing only result `.equals` | Ignores logs, errors, DB state | Use full observation tuple |
| Swapping `findFirst` for `findAny` | Changes selected item | Preserve encounter-order rule |
| Replacing `List` with `HashSet` to “dedup” | Loses order and duplicate counts | Define explicit duplicate policy |
| `toMap` without merge replacing `Map.put` | Throws on duplicate keys | Add merge function matching contract |
| `reduce` with non-associative combiner | Grouping-dependent results | Use lawful operations |
| Changing `*` to `multiplyExact` in same refactor | Changes overflow behavior | Separate bug fix |
| Replacing lazy branch with `orElse` | Runs fallback eagerly | Use `orElseGet` to preserve laziness |
| Returning `Result.err` instead of throwing without spec update | Breaks callers expecting exceptions | Versioned contract migration |
| Mapping every exception to `NOT_FOUND` | Hides infra outages | Classify errors and preserve cause |
| Snapshotting whole dataset when legacy read live | Changes consistency semantics | Document snapshot point |
| Caching objects by identity | Alters `==` / aliasing | Establish value semantics |
| Adding `parallelStream` “for speed” | Races, ordering bugs, overhead | Benchmark + concurrency tests |
| Shadowing two I/O-performing paths | Doubles external effects | Shadow pure decisions or sandbox |
| No rollback path | High deployment risk | Feature flags / versions / runbooks |
| Skipping tests because “syntax-only refactor” | Misses edge cases | Characterization + differential tests |

**No single style fits every situation.** Good code upholds contracts, clarifies rules, and lowers future risk. If a `for` loop with local mutation reads cleaner than seven nested `flatMap` calls, keep the `for` loop in the shell.

## 34. Practice Exercises with Solutions

### Exercise 1. Identifying Observational Equivalence

Two versions both return `total = 500`, yet one logs audits as `start → accept` and the other as `accept → start`.

**Solution:** Not equivalent if audit ordering is contracted. Equal `total` verifies only one component of the observation tuple.

### Exercise 2. Characterization Tests vs. Business Tests

Legacy accepts quantity `"0"` even though new specs require positive quantities.

**Solution:** Characterization tests capture the current fact that `"0"` is accepted so scope is clear. New business tests specify `"0"` must fail. Separate **preserving refactor** from **contract-changing bug fix**.

### Exercise 3. Introducing a Seam for Time

```java
boolean expired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

**Solution:** Extract `expired(deadline, now)` and read `now` at the boundary. Verify whether the contract expects one timestamp per batch or per item.

### Exercise 4. Why Isn't a DB-Writing Stream Pure?

```java
users.stream().map(u -> repository.save(u)).count();
```

**Solution:** `map` still executes I/O. Worse, `count` can optimize away invoking mappers under certain sized sources. Never put mandatory writes in `map` side effects.

### Exercise 5. Preserving Trace on Overflow

Legacy emits `start:A`, `accept:A`, `start:B`, then throws `ArithmeticException` on B.

**Solution:** The new version must preserve this **prefix** if pre-failure audits are observed. Do not batch all decisions before auditing.

### Exercise 6. Loop Counting Positive Numbers

Given a stable `List` and pure predicate, can a `for` loop counting positives be replaced with `stream().filter(n -> n > 0).count()`?

**Solution:** Yes, when only the count is observed, no side effects or aliasing exist, and return types match (`count` returns `long`; if callers expect `int`, define conversion/overflow handling).

### Exercise 7. What Errors Does `filter` Drop?

Legacy emits `reject:QTY` on invalid quantities. New code uses `.filter(q -> q > 0)` and keeps remaining items.

**Solution:** New code loses rejection events and reasons, breaking the audit contract.

### Exercise 8. When Does `findFirst` Differ from `findAny`?

**Solution:** Whenever the source has encounter order and the contract requires the first match in that order; `findAny` makes no first-element promise, especially in parallel.

### Exercise 9. `toMap` and Duplicate Keys

Legacy calls `map.put(email, user)`; new code uses `Collectors.toMap(User::email, identity())` with no merge function.

**Solution:** On duplicate emails, legacy overwrites while new code throws `IllegalStateException`. Supply the matching merge policy and check ordering/concurrency.

### Exercise 10. Subtraction Inside Parallel `reduce`

```java
numbers.parallelStream().reduce(0, (a, b) -> a - b);
```

**Solution:** Invalid. Subtraction is non-associative and `0` is not a two-sided identity; results vary across partitions.

### Exercise 11. Is `Math.multiplyExact` Just “Cleaner Code”?

**Solution:** No. It throws `ArithmeticException` on overflow whereas primitive `long *` wraps silently. Outside non-overflowing inputs, behavior changes.

### Exercise 12. Why Not Casually Replace `orElseGet` with `orElse`?

**Solution:** `orElse` eagerly evaluates its fallback argument before the call even when `Optional` is present, altering cost, I/O, and invocation counts.

### Exercise 13. Replacing Exceptions with `Result`

Legacy throws `NumberFormatException`; new code returns `Err(INVALID_NUMBER)`. Is this a pure refactor?

**Solution:** No, because **error type and propagation mechanics** change. It may be a worthwhile improvement, requiring updated contracts and caller tests.

### Exercise 14. Does Fixing Aliasing Preserve Semantics?

Legacy returns `backingList`; new code returns `new ArrayList<>(backingList)`.

**Solution:** No if callers were permitted to mutate the returned list to affect service state. Initial element equality is insufficient.

### Exercise 15. Is `unmodifiableList(original)` an Immutable Snapshot?

**Solution:** No. It is a read-only view through the wrapper; mutating `original` still alters what the view shows. Copy first for a structural snapshot, and handle mutable elements for deep immutability.

### Exercise 16. Floating-Point Associativity

With `a=1e16, b=-1e16, c=1.0`, are `(a+b)+c` and `a+(b+c)` equal?

**Solution:** No: typically `1.0` vs. `0.0` in IEEE 754 `double`. Regrouping is not bit-for-bit preserving.

### Exercise 17. Risks of Not Closing `Files.lines`

**Solution:** This Stream owns a file handle. Wrap it in `try-with-resources` or equivalent ownership management so errors or completion never leak handles.

### Exercise 18. `parallelStream` with Shared `ArrayList`

```java
List<Integer> output = new ArrayList<>();
numbers.parallelStream().forEach(output::add);
```

**Solution:** Data race because `ArrayList` does not support concurrent unsynchronized adds. Use `collect(Collectors.toList())` or a lawful accumulation strategy.

### Exercise 19. Dangerous Shadow Execution

Running both legacy and refactored paths so **both send real emails**.

**Solution:** Sends duplicate emails. Shadow only pure decisions or run in isolated sandboxes with real side effects disabled.

### Exercise 20. Why Computing Once Can Differ from Computing Twice

`nextId()` increments a counter. Replacing two calls with one cached value.

**Solution:** Alters mutation count and returned IDs, breaking equivalence. Common subexpression elimination is safe only with proof of purity and observability scope.

### Exercise 21. Catalog Snapshots and Inventory

Pure `ensureStock` confirms stock on a snapshot. Can the system write the order immediately without conflict checks?

**Solution:** No. Live inventory may have changed concurrently. The boundary needs transactions, conditional updates, version checks, and conflict policies.

### Exercise 22. Can Pure Composed Steps Be Reordered?

`map(f).map(g)` fuses to `map(f.andThen(g))` for valid callbacks, yet can we swap `g` before `f`?

**Solution:** Not in general. Functor composition preserves `f` then `g`; it is not commutative.

### Exercise 23. Value Equality vs. Reference Identity

Two `Money(100)` instances have different references yet `equals` is true. A cache returns the same instance for both calls.

**Solution:** Values stay identical, while `==` changes; if identity is part of the contract, test it or avoid reference-sharing caches.

### Exercise 24. Designing a Differential Test Comparator

A system returns an ordered error list, writes audits, and throws typed errors. Is comparing output list size enough?

**Solution:** No. Compare output contents and order, error classes/codes per contract, and audit traces; add DB post-state if observed.

### Exercise 25. Production Bug Doesn't Reproduce Locally on Same Input

**Solution:** Check data snapshots, config, read timestamps, locale/timezone, concurrent writes, transactions, and hidden dependencies. “Same text payload” does not mean **same environment state**.

### Exercise 26. A Refactor Increases p99 Latency Sharply

Values and traces still match. Is the deployment acceptable?

**Solution:** Depends on SLAs and resource limits. Value equivalence does not waive performance requirements; benchmark and profile under representative load.

## 35. Lab Acceptance Matrix

For `GradualRefactorDemo`, with catalog `BOOK-1`, `PEN`, `HUGE`:

| ID | Input | Observations to compare |
| --- | --- | --- |
| T01 | Empty batch | Empty report, total `0`, empty trace |
| T02 | `BOOK-1`, quantity `2` | Accepted line, subtotal `2000`, trace `start/accept` |
| T03 | `null` SKU | `reject:SKU` and continues |
| T04 | Whitespace SKU | `reject:SKU` |
| T05 | `null` quantity | `reject:QTY` |
| T06 | Quantity `"abc"` | `reject:QTY` |
| T07 | Quantity `"0"` | `reject:QTY` |
| T08 | Quantity `"-1"` | `reject:QTY` |
| T09 | Quantity `"1001"` | `reject:QTY` |
| T10 | SKU missing from catalog | `reject:NOT_FOUND` |
| T11 | `BOOK-1`, quantity `"6"` | `reject:STOCK` |
| T12 | `PEN`, quantity `"3"` | Accepted line, subtotal `750` |
| T13 | Two lines sharing same ID | Not auto-deduplicated; both kept if valid |
| T14 | Valid line then overflowing line | Audit prefix preserved; identical exception class |
| T15 | Multiple errors on one line | Reports only first error in check order |
| T16 | 200 seeded random batches | Compares report, error, and trace |

This is an **example test matrix**, not a replacement for production transaction/database testing. Whenever policies change, update expected observations with explicit rationale.

### What to Do When a Test Fails?

1. Record **minimal case, input, and seed**.
2. Inspect layer by layer: `Report`, `exception`, `auditTrace`.
3. Determine whether outputs diverged first or traces diverged first.
4. Locate the most recent refactor step introducing the delta.
5. Fix or revert **one change**.
6. Add a regression test from the counterexample.
7. Only after restoring equivalence, move to the next slice.

## 36. Pre-Approval Refactoring Checklist

1. **Separated refactoring, bug fixes, and business changes?**
2. **Specified input domains and environment snapshots?**
3. **Documented value, format, and ordering contracts?**
4. **Documented error classes, codes, and causes to preserve?**
5. **Defined error precedence when multiple faults occur?**
6. **Compared required audit/I/O order and counts?**
7. **Verified trace prefixes when exceptions occur mid-batch?**
8. **Checked mutations on inputs and caller-visible state?**
9. **Assigned clear owners for transactions, DB connections, and resources?**
10. **Preserved timeout, termination, and cleanup contracts?**
11. **Checked whether callers rely on reference identity or mutable collections?**
12. **Tested nulls, empties, negatives, duplicates, and boundaries?**
13. **Accounted for overflow, `Math.addExact`, `double`, and rounding?**
14. **Preserved stage order and short-circuiting?**
15. **Avoided turning lazy fallbacks into eager `.orElse`?**
16. **Accounted for `Stream` laziness and which terminal invokes callbacks?**
17. **Avoided hiding mandatory audits in `peek`/`map`?**
18. **Verified valid identities and associative combiners in `reduce`?**
19. **Defined duplicate-key merge policies for collectors?**
20. **Distinguished snapshots, live views, and deep immutability?**
21. **Avoided parallel execution of shared-mutable callbacks?**
22. **Added dedicated concurrency tests where contracted?**
23. **Closed `Files.lines`/I/O with clear ownership?**
24. **Separated pure computations from effects where feasible?**
25. **Used clear function names and value objects to surface hidden logic?**
26. **Avoided over-complex abstractions and unreadable nested lambdas?**
27. **Added characterization and differential tests with edge cases?**
28. **Used property generators and shrinking on tricky cases?**
29. **Verified shadow execution emits zero duplicate side effects?**
30. **Measured latency, allocations, and heap on representative load?**
31. **Scoped changes small enough for safe rollback?**
32. **Documented any intentionally approved contract changes?**
33. **Added production monitoring and alerts on error-rate shifts?**
34. **Run integration/transaction tests after pure refactors?**
35. **Can explain why the new version is better beyond “fewer lines”?**

## 37. Summary: Functional Style Is a Risk-Reduction Tool, Not a Cosmetic Goal

A memorable strategy:

```text
1. Measure legacy behavior and write the contract.
2. Capture characterization tests.
3. Create seams for external dependencies.
4. Extract one small pure decision.
5. Let the shell keep owning audits, I/O, and ordering.
6. Run differential tests on identical snapshots.
7. Expand slice by slice; benchmark separately.
8. Perform intentional business changes in dedicated steps.
```

**Core takeaway:** from a sprawling imperative block, we can carve out small, pure, immutable, composable functions **without sacrificing correctness**. Yet **preserving observable behavior** goes far beyond matching return values. It encompasses errors, side-effect order and counts, post-execution state, resource ownership, arithmetic semantics, and concurrency guarantees promised to callers.

A `for` loop in the orchestration layer often remains the cleanest choice when it keeps transactions and audits crystal clear. `map`, `flatMap`, `collect`, immutable data, and `Result` earn their place when they model rules accurately and simplify testing — not simply because they look “functional”. By **extracting one pure computation at a time, comparing both values and effects on identical snapshots, and isolating intentional contract changes**, teams modernize imperative code toward functional programming safely, legibly, and with solid engineering evidence.
