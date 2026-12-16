# Testing Rules and Executors with JUnit

A data-quality suite finishes without throwing an exception. Ten events arrived, eight rules are registered, the result table holds 80 check rows, and the fact table has 4 rows summing to 21,000 VND. Is the data ready for Finance? **Not yet.** The source manifest expects 12 events, only nine arrived by cutoff, and the observed rows contain a business-key duplicate, a zero amount, a blank customer ID, a missing conditional email, and an unresolved status.

A test such as `assertDoesNotThrow(engine::run)` can stay green while data is corrupted, the executor drops checks, or downstream consumers receive invalid records. The topic **“Testing Rules and Executors with JUnit”** belongs to the **Java Implementation** chapter in the **DATA_QUALITY** module, evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than format checks alone—applying data profiling, rules/metrics, anomaly detection, defective-record handling, and SQL/Java pipeline monitoring.

Focus is **Java 17 and JUnit Jupiter 5**: independent test oracles, intentionally faulty fixtures, `@Test`/`@ParameterizedTest`/`@MethodSource`, `Clock.fixed`, typed result models, exact reconciliation, regression/metamorphic/fault-injection tests, PostgreSQL integration, and CI separation. All sources, thresholds, dates, and events here are **hypothetical learning fixtures**. Code snippets are presented for study and **have not been compiled or executed during authoring**.

> **Principle:** A **passing JUnit test** means the implementation returned the exact outcome specified by the oracle—even when that outcome is a **data FAIL**. It never means the data snapshot is READY. You must independently test rule correctness, executor completeness, measurement reliability, record decisions, and consumer hard gates.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **rule unit tests**, **executor unit tests**, **integration/contract tests**, **property/metamorphic tests**, **fault-injection tests**, **concurrency tests**, and **end-to-end tests**.
2. Design **business oracles independent** of production code validating outcomes, reason codes, subject keys, measurement states, and provenance.
3. Use JUnit Jupiter 5 `@Test`, `@BeforeEach`, `@ParameterizedTest`, `@MethodSource`, `@ValueSource`, `@NullAndEmptySource`, `@TestFactory`, `@Tag`, and `assertAll`.
4. Write deterministic tests with `Clock.fixed`/`Clock.offset` instead of using `Thread.sleep` for cutoffs.
5. Separate `PASS`/`FAIL`/`UNKNOWN`/`NOT_APPLICABLE`/`ERROR` without turning missing measurements into `PASS`.
6. Verify **result counts, unique event–rule pairs, and rule coverage**, rejecting missing or duplicated results.
7. Check **independent expected manifests** against observed arrivals, separating on-time from as-of completeness.
8. Test business-key uniqueness across tenant/source/order/event kind, keeping canonical source events distinct from retry attempts.
9. Protect accepted-only materialization and **exact key/time/value/currency parity**.
10. Construct test matrices spanning NULLs, missing fields, boundary values, mutations, version drift, reference timeouts, and concurrent writes.
11. Interpret the golden fixture: **12 expected / 10 observed / 9 on-time**, **80 checks = 66 PASS + 7 FAIL + 1 UNKNOWN + 6 N/A**, **4 accepted / 6 quarantined**, and **Finance BLOCK**.
12. Structure CI so green code tests never substitute for runtime data product readiness gates.

## 2. Testing Rules Differs from Testing Executors

A **rule** produces a single verdict for one subject:

```text
raw event + immutable EvaluationContext + RuleSpec
           ↓
  CheckResult(outcome, reason, evidence)
```

For example, `required.customer` must return `FAIL/MISSING_CUSTOMER` on whitespace-only strings. Rule unit tests verify that contract.

An **executor** must guarantee much more:

```text
source snapshot + canonical event IDs
        + pinned rule catalog + context
                   ↓
     run each required (event,rule) pair
                   ↓
     validate result identity/finality
                   ↓
     rollup count/rate with denominator
                   ↓
     ACCEPTED / QUARANTINED / PENDING
                   ↓
     manifest → observed source completeness
                   ↓
     accepted → published fact exact parity
                   ↓
     consumer-specific READY/BLOCK/UNKNOWN
```

If an executor accidentally hits `continue` on a NULL customer, a row may **silently lose seven rule checks**. Individual rule unit tests stay green, yet executor coverage tests catch `MISSING_REQUIRED_RULE_RESULT`.

| Test Type | Target | What Must Be Asserted |
|---|---|---|
| Rule unit | Single field / single event | Outcome **and** reason code |
| Executor coverage | N events × R rules | Exactly `N×R` **unique pairs** |
| Rollup | Check results | Exact numerators, denominators, UNKNOWN/N/A |
| Decision | Multiple rule outcomes/event | Accepted/quarantine/pending and all reasons |
| Manifest | Source inventory | Expected vs observed by cutoff and as-of |
| Publication | Accepted vs facts | Exact keys **and** values |
| Integration | SQL/Java/reference/storage | Identical semantics and snapshot alignment |
| Failure injection | Missing dependencies / timeouts | `ERROR`/`UNKNOWN`, never silent `PASS` |
| Consumer policy | Source + quality + parity | `READY`/`BLOCK`/`UNKNOWN` per purpose |

## 3. Pinning Context Before Writing Expected Values

A test suite must fix every contextual parameter up front:

```text
service              DATA_QUALITY
module_chapter       Java Implementation
source_snapshot      source-W0-v1
run_id               dq-junit-W0-v1
tenant/source        T1 / ORDER_API
rule_set_version     dq-rules-v1

business grain:
  tenant + source + normalized_order_id + event_kind
source event identity:
  tenant + source + event_id

event window UTC:
  [2026-12-10T10:00:00Z, 2026-12-10T10:10:00Z)
receipt cutoff:
  2026-12-10T10:15:00Z (inclusive)
evaluation as-of:
  2026-12-10T10:20:00Z
future allowance:
  PT60S

verified manifest:
  P0 expected unique events = 6
  P1 expected unique events = 6
  total expected            = 12

observed at as-of:
  P0 = 6, P1 = 4, total = 10
observed by cutoff:
  P0 = 6, P1 = 3, total = 9
```

**Expected counts** must originate from an independent verified manifest/contract rather than equating `expected=observed`. Here, the manifest carries **counts** rather than an inventory of every expected ID—so we know **two event IDs are missing by count**, without fabricating who they are or what amounts they carry.

## 4. Golden Fixture: Ten Canonical Events, Eight Rules

All events carry `eventKind='SALE_CONFIRMED'`, currency `VND`, and `eventAt` stepping sequentially from `10:00Z` to `10:09Z` across event IDs `E001..E010`. Arrivals normally lag `eventAt` by 30 seconds, except E009 arriving at `10:17Z` (late) and E010 at `10:15Z` (cutoff inclusive). `E001–E006` belong to P0 and `E007–E010` belong to P1.

| Event | Order | Status | Customer | Email | Amount VND | Defect |
|---|---|---|---|---|---:|---|
| E001 | O001 | SUBMITTED | C001 | NULL | 1,000 | None |
| E002 | O002 | FULFILLED | C002 | a@example.test | 2,000 | None |
| E003 | O003 | SUBMITTED | **'   '** | NULL | 3,000 | Customer missing |
| E004 | O004 | SUBMITTED | C004 | NULL | **0** | Nonpositive amount |
| E005 | O005 | FULFILLED | C005 | **NULL** | 5,000 | Missing conditional email |
| E006 | O006 | **NULL** | C006 | NULL | 6,000 | Invalid status; email applicability UNKNOWN |
| E007 | **O007** | SUBMITTED | C007 | NULL | 7,000 | Business duplicate with E009 |
| E008 | O008 | FULFILLED | C008 | b@example.test | 8,000 | None |
| E009 | **O007** | SUBMITTED | C009 | NULL | 9,000 | Duplicate **and** late |
| E010 | O010 | SUBMITTED | C010 | NULL | 10,000 | None (arrived exactly at cutoff) |

There are **8 mandatory rules**:

| Rule | Dimension | Core Predicate |
|---|---|---|
| `CUSTOMER_REQUIRED` | Completeness | Non-blank customer |
| `AMOUNT_POSITIVE` | Validity | Amount != NULL and > 0 |
| `STATUS_VALID` | Validity | `SUBMITTED` or `FULFILLED` |
| `EMAIL_IF_FULFILLED` | Completeness | `FULFILLED` requires email; `SUBMITTED` N/A; unknown status → `UNKNOWN` |
| `BUSINESS_UNIQUE` | Uniqueness | One event ID per business key |
| `RECEIVED_BY_CUTOFF` | Timeliness | `receivedAt <= cutoff` |
| `EVENT_IN_WINDOW` | Validity | `start <= eventAt < end` |
| `EVENT_NOT_FUTURE` | Timeliness | `eventAt <= asOf + 60s`; NULL `eventAt` → N/A (and window FAIL) |

**Accuracy** and **consistency** checks can be added via reference lookups, SQL parity, or cross-system contract tests; these eight demo rules **must not** be represented as covering all six production DQ dimensions on their own.

### 4.1. Oracles Must Be Written Before Calling the Implementation

| Rule | PASS | FAIL | UNKNOWN | N/A |
|---|---:|---:|---:|---:|
| `CUSTOMER_REQUIRED` | 9 | 1 | 0 | 0 |
| `AMOUNT_POSITIVE` | 9 | 1 | 0 | 0 |
| `STATUS_VALID` | 9 | 1 | 0 | 0 |
| `EMAIL_IF_FULFILLED` | 2 | 1 | 1 | 6 |
| `BUSINESS_UNIQUE` | 8 | 2 | 0 | 0 |
| `RECEIVED_BY_CUTOFF` | 9 | 1 | 0 | 0 |
| `EVENT_IN_WINDOW` | 10 | 0 | 0 | 0 |
| `EVENT_NOT_FUTURE` | 10 | 0 | 0 | 0 |
| **Total** | **66** | **7** | **1** | **6** |

```text
events                         10
rules per event                 8
check result observations      80
PASS                           66
FAIL                            7
UNKNOWN                         1
NOT_APPLICABLE                  6

unique failed event IDs         6
  E003 MISSING_CUSTOMER
  E004 NON_POSITIVE_AMOUNT
  E005 MISSING_FULFILLED_EMAIL
  E006 INVALID_STATUS + UNKNOWN email
  E007 DUPLICATE_BUSINESS_KEY
  E009 DUPLICATE_BUSINESS_KEY + LATE_RECEIPT

accepted E001,E002,E008,E010   4
quarantined                    6
accepted amount VND         21000

source at cutoff               9/12 = 75%
source at as-of               10/12 = 83.3333%
Finance full-source          BLOCK
```

**Seven FAILs count rule violation occurrences, not failing events.** E009 incurs two FAILs; E006 incurs one FAIL plus one UNKNOWN. Unique quarantined records total **six event IDs**. Tests must assert both violation counts and exact ID sets.

## 5. Independent Test Oracles Decoupled from Production Code

**Wrong:**

```java
var actual = engine.evaluate(fixture);
var expected = engine.evaluate(fixture);
assertEquals(expected, actual);
```

This checks repeatability only, proving nothing about rule correctness. Similarly, `assertTrue(actual != null)` is far too weak.

**Much better:**

```java
assertEquals(
    Outcome.FAIL,
    resultFor("E003", Rule.CUSTOMER_REQUIRED).outcome()
);
assertEquals(
    "MISSING_CUSTOMER",
    resultFor("E003", Rule.CUSTOMER_REQUIRED).reasonCode()
);
```

A JUnit test **PASSES when the rule accurately detects bad data**. Conversely, if production code returns PASS on E003, JUnit must FAIL. Expected reasons and IDs come from **manually verified fixtures and source contracts**, never from running the code under test to build its own oracle.

### 5.1. Do Not Assert Only One Aggregate Count

`assertEquals(80, checks.size())` still passes when an event misses rule A while emitting two duplicate entries for rule B. Assert **80 unique `(eventId, ruleId)` pairs** plus matching run, snapshot, and as-of metadata.

### 5.2. Do Not Assert Only the `FAIL` Enum

If the engine mislabels E003’s blank customer as `INVALID_AMOUNT`, ticketing automation routes incidents to the wrong team. Assert outcome, **reason code**, **subject key**, **rule version**, **measurement status**, and **evidence ref**.

## 6. JUnit Jupiter 5 with Java 17

Illustrative Maven POM for a **standalone demo project** (never create or edit a repository POM for this documentation task). Dependency versions shown are pinned examples, **not claims of the latest available release**.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
 xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>edu.example</groupId>
  <artifactId>quality-junit-demo</artifactId>
  <version>1.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Exercise layout:

```text
src/main/java/QualityRuleEngine.java
src/test/java/QualityRuleEngineTest.java
```

Commands learners can run inside the demo project:

```text
mvn -B test
mvn -B -Dtest=QualityRuleEngineTest test
```

Do not assume these commands were executed during Markdown authoring. JUnit Jupiter imports `org.junit.jupiter.api.Test`, never mixing in JUnit 4’s `org.junit.Test` unless a vintage engine is explicitly configured.

## 7. Typed, Immutable Result Model

Avoid returning a bare `boolean passed`. Each check requires:

```text
run ID, source snapshot ID
event subject ID, rule ID/version
Outcome: PASS/FAIL/UNKNOWN/NOT_APPLICABLE/ERROR
Measurement: FINAL/PROVISIONAL/MISSING/UNTRUSTED
reason code for FAIL/UNKNOWN/ERROR
restricted evidence ref
evaluated as-of
```

`Outcome.FAIL` paired with `Measurement.FINAL` is **completely valid**: measurement completed and proved bad data. `Outcome.PASS` paired with `MISSING_MEASUREMENT` is contradictory and must be rejected.

`NOT_APPLICABLE` applies only when the rule is **proven** out of scope for the record. For `status=SUBMITTED`, email required = `N/A`; for `status=NULL`, email applicability cannot be determined → **`UNKNOWN`**. Never convert `UNKNOWN` into `PASS` or `N/A` to polish denominators.

## 8. Java 17: Testable Demo Engine for JUnit

The code below fits into a **single file `QualityRuleEngine.java`** in the demo project, needing no DB, queue, or external reference service. Java `record` types isolate context, check results, decisions, source metrics, and parity. `Clock` is injected so every check evaluates against **one fixed as-of instant**.

```java
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class QualityRuleEngine {
    private QualityRuleEngine() {}

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }
    public enum Measurement {
        FINAL, PROVISIONAL,
        MISSING_MEASUREMENT, UNTRUSTED_EVIDENCE
    }
    public enum Disposition {
        ACCEPTED, QUARANTINED, PENDING
    }
    public enum Readiness {
        READY, BLOCK, UNKNOWN
    }
    public enum Rule {
        CUSTOMER_REQUIRED,
        AMOUNT_POSITIVE,
        STATUS_VALID,
        EMAIL_IF_FULFILLED,
        BUSINESS_UNIQUE,
        RECEIVED_BY_CUTOFF,
        EVENT_IN_WINDOW,
        EVENT_NOT_FUTURE
    }

    static void requireText(String value) {
        if (value==null || value.isBlank()) {
            throw new IllegalArgumentException(
                "MISSING_REQUIRED_ID"
            );
        }
    }

    public record Manifest(
        String ref,
        Map<String,Integer> expected,
        boolean closed,
        boolean verified
    ) {
        public Manifest {
            requireText(ref);
            expected=Map.copyOf(expected);
            for (var entry:expected.entrySet()) {
                requireText(entry.getKey());
                if (entry.getValue()<0)
                    throw new IllegalArgumentException(
                        "NEGATIVE_EXPECTED_COUNT"
                    );
            }
        }
        public long totalExpected() {
            return expected.values().stream()
                .mapToLong(Integer::longValue).sum();
        }
    }

    public record Context(
        String runId,
        String snapshot,
        String tenant,
        String source,
        String ruleVersion,
        Instant windowStart,
        Instant windowEnd,
        Instant cutoff,
        Instant asOf,
        Duration futureAllowance,
        Manifest manifest
    ) {
        public Context {
            requireText(runId);
            requireText(snapshot);
            requireText(tenant);
            requireText(source);
            requireText(ruleVersion);
            Objects.requireNonNull(windowStart);
            Objects.requireNonNull(windowEnd);
            Objects.requireNonNull(cutoff);
            Objects.requireNonNull(asOf);
            Objects.requireNonNull(futureAllowance);
            Objects.requireNonNull(manifest);
            if (!windowStart.isBefore(windowEnd)
                || cutoff.isBefore(windowEnd)
                || asOf.isBefore(cutoff)
                || futureAllowance.isNegative()) {
                throw new IllegalArgumentException(
                    "INVALID_TIME_CONTEXT"
                );
            }
        }
    }

    public record Event(
        String id,
        String tenant,
        String source,
        String partition,
        String orderId,
        String kind,
        String status,
        String customerId,
        String email,
        Long amountMinor,
        String currency,
        Instant eventAt,
        Instant receivedAt
    ) {
        public Event {
            requireText(id);
            requireText(tenant);
            requireText(source);
            requireText(partition);
            requireText(kind);
            requireText(currency);
            Objects.requireNonNull(receivedAt);
        }
    }

    public record BusinessKey(
        String tenant,String source,
        String orderId,String kind
    ) {}

    public record Check(
        String runId,
        String snapshot,
        String eventId,
        Rule rule,
        Outcome outcome,
        Measurement measurement,
        String reason,
        String evidenceRef,
        Instant asOf
    ) {
        public Check {
            requireText(runId);
            requireText(snapshot);
            requireText(eventId);
            requireText(evidenceRef);
            Objects.requireNonNull(rule);
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(measurement);
            Objects.requireNonNull(asOf);
            if (outcome==Outcome.PASS
                && measurement!=Measurement.FINAL) {
                throw new IllegalArgumentException(
                    "PASS_NEEDS_FINAL_EVIDENCE"
                );
            }
            if (outcome==Outcome.FAIL
                || outcome==Outcome.UNKNOWN
                || outcome==Outcome.ERROR) {
                requireText(reason);
            }
            if ((outcome==Outcome.PASS
                || outcome==Outcome.NOT_APPLICABLE)
                && reason!=null) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_REASON"
                );
            }
        }
    }

    public record RuleCounts(
        long pass,long fail,
        long unknown,long na,long error
    ) {
        public long total() {
            return pass+fail+unknown+na+error;
        }
    }

    public record SourceMetric(
        long expected,long asOfUnique,long onTimeUnique,
        Map<String,Long> seenByPart,
        Map<String,Long> onTimeByPart,
        Measurement measurement,
        Outcome outcome,
        String reason
    ) {
        public SourceMetric {
            seenByPart=Map.copyOf(seenByPart);
            onTimeByPart=Map.copyOf(onTimeByPart);
        }
    }

    public record Decision(
        String eventId,
        Disposition disposition,
        List<String> reasons
    ) {
        public Decision {
            reasons=List.copyOf(reasons);
        }
    }

    public record Fact(
        String snapshot,String tenant,String source,
        String eventId,String orderId,
        Instant eventAt,long amountMinor,String currency
    ) {}

    public record Parity(
        boolean exact,List<String> differences,long total
    ) {
        public Parity {
            differences=List.copyOf(differences);
        }
    }
    public record Gate(
        Readiness readiness,List<String> reasons
    ) {
        public Gate {
            reasons=List.copyOf(reasons);
        }
    }

    static Instant time(String text) {
        return Instant.parse(
            "2026-12-10T"+text+"Z"
        );
    }
    static String id(String prefix,int n) {
        return prefix+String.format(
            Locale.ROOT,"%03d",n
        );
    }
    public static String normalize(String raw) {
        if (raw==null)return null;
        String value=raw.strip();
        return value.isEmpty()?null:value;
    }

    public static Context fixtureContext(Clock clock) {
        return new Context(
            "dq-junit-W0-v1","source-W0-v1",
            "T1","ORDER_API","dq-rules-v1",
            time("10:00:00"),time("10:10:00"),
            time("10:15:00"),clock.instant(),
            Duration.ofSeconds(60),
            new Manifest(
                "manifest-W0-v1",Map.of(
                    "P0",6,"P1",6
                ),true,true
            )
        );
    }

    public static List<Event> fixture() {
        List<Event> out=new ArrayList<>();
        for(int i=1;i<=10;i++) {
            Instant eventAt=time(String.format(
                Locale.ROOT,"10:%02d:00",i-1
            ));
            Instant received=i==9?time("10:17:00")
                :i==10?time("10:15:00")
                :eventAt.plusSeconds(30);
            String status=i==6?null:
                (i==2||i==5||i==8)
                    ?"FULFILLED":"SUBMITTED";
            String email=i==2?"a@example.test"
                :i==8?"b@example.test":null;
            out.add(new Event(
                id("E",i),"T1","ORDER_API",
                i<=6?"P0":"P1",
                i==9?"O007":id("O",i),
                "SALE_CONFIRMED",status,
                i==3?"   ":id("C",i),
                email,i==4?0L:1000L*i,
                "VND",eventAt,received
            ));
        }
        return List.copyOf(out);
    }

    public static Outcome customerOutcome(String raw) {
        return normalize(raw)==null
            ?Outcome.FAIL:Outcome.PASS;
    }
    public static Outcome cutoffOutcome(
        Instant received,Instant cutoff
    ) {
        return received.isAfter(cutoff)
            ?Outcome.FAIL:Outcome.PASS;
    }
    public static Outcome futureOutcome(
        Instant eventAt,Instant asOf,
        Duration allowance
    ) {
        if (eventAt==null)
            return Outcome.NOT_APPLICABLE;
        return eventAt.isAfter(asOf.plus(allowance))
            ?Outcome.FAIL:Outcome.PASS;
    }
    static boolean inWindow(Instant t,Context ctx) {
        return t!=null
            && !t.isBefore(ctx.windowStart())
            && t.isBefore(ctx.windowEnd());
    }

    public static void validateInput(
        Context ctx,List<Event> events
    ) {
        Set<String> ids=new HashSet<>();
        for(Event e:events) {
            if (!ctx.tenant().equals(e.tenant())
                || !ctx.source().equals(e.source())) {
                throw new IllegalArgumentException(
                    "SOURCE_SCOPE_MISMATCH"
                );
            }
            if (!ids.add(e.id())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_CANONICAL_EVENT_ID"
                );
            }
            if (e.receivedAt().isAfter(ctx.asOf())) {
                throw new IllegalArgumentException(
                    "RECEIPT_AFTER_ASOF"
                );
            }
        }
    }

    static Check result(
        Context ctx,Event e,Rule r,
        Outcome outcome,String reason
    ) {
        return new Check(
            ctx.runId(),ctx.snapshot(),e.id(),
            r,outcome,Measurement.FINAL,reason,
            "restricted://demo/dq/"+e.id(),
            ctx.asOf()
        );
    }

    public static List<Check> evaluate(
        Context ctx,List<Event> events
    ) {
        validateInput(ctx,events);
        Map<BusinessKey,Long> groupSizes=
            new HashMap<>();
        for(Event e:events) {
            String order=normalize(e.orderId());
            if(order!=null) {
                groupSizes.merge(
                    new BusinessKey(
                        e.tenant(),e.source(),
                        order,e.kind()
                    ),1L,Long::sum
                );
            }
        }
        List<Check> checks=new ArrayList<>();

        for(Event e:events) {
            // 1. Customer required.
            Outcome cust=customerOutcome(e.customerId());
            checks.add(result(ctx,e,Rule.CUSTOMER_REQUIRED,
                cust,cust==Outcome.FAIL
                    ?"MISSING_CUSTOMER":null));

            // 2. Positive monetary amount.
            Outcome amount=e.amountMinor()!=null
                && e.amountMinor()>0
                    ?Outcome.PASS:Outcome.FAIL;
            String amountReason=e.amountMinor()==null
                ?"MISSING_AMOUNT"
                :amount==Outcome.FAIL
                    ?"NON_POSITIVE_AMOUNT":null;
            checks.add(result(ctx,e,Rule.AMOUNT_POSITIVE,
                amount,amountReason));

            // 3. Status domain.
            boolean known="SUBMITTED".equals(e.status())
                ||"FULFILLED".equals(e.status());
            checks.add(result(ctx,e,Rule.STATUS_VALID,
                known?Outcome.PASS:Outcome.FAIL,
                known?null:"INVALID_STATUS"));

            // 4. Email applicability.
            if("FULFILLED".equals(e.status())) {
                boolean missing=normalize(e.email())==null;
                checks.add(result(ctx,e,Rule.EMAIL_IF_FULFILLED,
                    missing?Outcome.FAIL:Outcome.PASS,
                    missing?"MISSING_FULFILLED_EMAIL":null));
            } else if("SUBMITTED".equals(e.status())) {
                checks.add(result(ctx,e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.NOT_APPLICABLE,null));
            } else {
                checks.add(result(ctx,e,Rule.EMAIL_IF_FULFILLED,
                    Outcome.UNKNOWN,"UNRESOLVED_STATUS_DEPENDENCY"));
            }

            // 5. One distinct event per business key.
            String order=normalize(e.orderId());
            if(order==null) {
                checks.add(result(ctx,e,Rule.BUSINESS_UNIQUE,
                    Outcome.FAIL,"MISSING_BUSINESS_KEY"));
            } else {
                BusinessKey key=new BusinessKey(
                    e.tenant(),e.source(),order,e.kind()
                );
                boolean unique=groupSizes.getOrDefault(
                    key,0L)==1L;
                checks.add(result(ctx,e,Rule.BUSINESS_UNIQUE,
                    unique?Outcome.PASS:Outcome.FAIL,
                    unique?null:"DUPLICATE_BUSINESS_KEY"));
            }

            // 6. Received by inclusive cutoff.
            Outcome cutoff=cutoffOutcome(
                e.receivedAt(),ctx.cutoff());
            checks.add(result(ctx,e,Rule.RECEIVED_BY_CUTOFF,
                cutoff,cutoff==Outcome.FAIL
                    ?"LATE_RECEIPT":null));

            // 7. Event in half-open source window.
            boolean inside=inWindow(e.eventAt(),ctx);
            checks.add(result(ctx,e,Rule.EVENT_IN_WINDOW,
                inside?Outcome.PASS:Outcome.FAIL,
                inside?null:e.eventAt()==null
                    ?"MISSING_EVENT_TIME":"EVENT_OUTSIDE_WINDOW"));

            // 8. Future-time sanity.
            Outcome future=futureOutcome(
                e.eventAt(),ctx.asOf(),
                ctx.futureAllowance());
            checks.add(result(ctx,e,Rule.EVENT_NOT_FUTURE,
                future,future==Outcome.FAIL
                    ?"FUTURE_EVENT_TIME":null));
        }
        return List.copyOf(checks);
    }

    public static Map<Rule,RuleCounts> rollup(
        List<Check> checks
    ) {
        Map<Rule,RuleCounts> counts=
            new EnumMap<>(Rule.class);
        for(Rule rule:Rule.values()) {
            long p=0,f=0,u=0,na=0,err=0;
            for(Check check:checks) {
                if(check.rule()!=rule)continue;
                switch(check.outcome()) {
                    case PASS -> p++;
                    case FAIL -> f++;
                    case UNKNOWN -> u++;
                    case NOT_APPLICABLE -> na++;
                    case ERROR -> err++;
                }
            }
            counts.put(rule,new RuleCounts(p,f,u,na,err));
        }
        return Map.copyOf(counts);
    }

    public static SourceMetric sourceMetric(
        Context ctx,List<Event> events
    ) {
        validateInput(ctx,events);
        Map<String,Long> seen=new HashMap<>();
        Map<String,Long> onTime=new HashMap<>();
        for(Event e:events) {
            seen.merge(e.partition(),1L,Long::sum);
            if(cutoffOutcome(e.receivedAt(),ctx.cutoff())
                ==Outcome.PASS) {
                onTime.merge(e.partition(),1L,Long::sum);
            }
        }
        long expected=ctx.manifest().totalExpected();
        long cutoffCount=onTime.values().stream()
            .mapToLong(Long::longValue).sum();

        if(!ctx.manifest().closed()
            ||!ctx.manifest().verified()) {
            return new SourceMetric(
                expected,events.size(),cutoffCount,
                seen,onTime,Measurement.UNTRUSTED_EVIDENCE,
                Outcome.UNKNOWN,"UNVERIFIED_MANIFEST");
        }
        if(expected==0) {
            return new SourceMetric(
                0,events.size(),cutoffCount,seen,onTime,
                Measurement.FINAL,
                events.isEmpty()?Outcome.UNKNOWN:Outcome.FAIL,
                "ZERO_EXPECTED_REQUIRES_POLICY");
        }
        boolean extraPartition=seen.keySet().stream()
            .anyMatch(p->!ctx.manifest()
                .expected().containsKey(p));
        boolean asOfMatch=ctx.manifest().expected()
            .entrySet().stream()
            .allMatch(k->seen.getOrDefault(
                k.getKey(),0L)==k.getValue());
        boolean onTimeMatch=ctx.manifest().expected()
            .entrySet().stream()
            .allMatch(k->onTime.getOrDefault(
                k.getKey(),0L)==k.getValue());
        boolean ready=!extraPartition&&asOfMatch
            &&onTimeMatch&&events.size()==expected
            &&cutoffCount==expected;
        return new SourceMetric(
            expected,events.size(),cutoffCount,
            seen,onTime,Measurement.FINAL,
            ready?Outcome.PASS:Outcome.FAIL,
            ready?null:"SOURCE_COVERAGE_GAP");
    }

    public static List<Decision> decide(
        Context ctx,List<Event> events,List<Check> checks
    ) {
        Map<String,List<Check>> byEvent=
            checks.stream().collect(
                Collectors.groupingBy(Check::eventId));
        List<Decision> out=new ArrayList<>();

        for(Event e:events) {
            List<Check> group=byEvent.getOrDefault(
                e.id(),List.of());
            long distinctRules=group.stream()
                .map(Check::rule).distinct().count();
            if(group.size()!=Rule.values().length
                ||distinctRules!=Rule.values().length) {
                out.add(new Decision(e.id(),
                    Disposition.PENDING,
                    List.of("MISSING_OR_DUPLICATE_RULE_RESULT")));
                continue;
            }
            boolean fail=false;
            boolean unknown=false;
            List<String> reasons=new ArrayList<>();

            for(Check c:group) {
                if(!ctx.runId().equals(c.runId())
                    ||!ctx.snapshot().equals(c.snapshot())
                    ||!ctx.asOf().equals(c.asOf())
                    ||c.measurement()!=Measurement.FINAL) {
                    unknown=true;
                    reasons.add("UNTRUSTED_RESULT_CONTEXT");
                }
                if(c.outcome()==Outcome.FAIL) {
                    fail=true;
                    reasons.add(c.reason());
                } else if(c.outcome()==Outcome.UNKNOWN
                    ||c.outcome()==Outcome.ERROR) {
                    unknown=true;
                    reasons.add(c.reason());
                }
            }
            out.add(new Decision(e.id(),
                fail?Disposition.QUARANTINED
                    :unknown?Disposition.PENDING
                        :Disposition.ACCEPTED,
                reasons));
        }
        return List.copyOf(out);
    }

    public static List<Fact> acceptedFacts(
        Context ctx,List<Event> events,
        List<Decision> decisions
    ) {
        Map<String,Event> raw=events.stream()
            .collect(Collectors.toMap(
                Event::id,e->e));
        Set<String> accepted=new HashSet<>();
        Set<BusinessKey> business=new HashSet<>();
        List<Fact> facts=new ArrayList<>();

        for(Decision d:decisions) {
            if(d.disposition()!=Disposition.ACCEPTED)
                continue;
            if(!accepted.add(d.eventId()))
                throw new IllegalStateException(
                    "DUPLICATE_ACCEPTED_DECISION");
            Event e=raw.get(d.eventId());
            if(e==null||e.amountMinor()==null
                ||e.amountMinor()<=0||e.eventAt()==null
                ||!inWindow(e.eventAt(),ctx)
                ||normalize(e.orderId())==null) {
                throw new IllegalStateException(
                    "INVALID_ACCEPTED_FACT");
            }
            BusinessKey key=new BusinessKey(
                e.tenant(),e.source(),
                normalize(e.orderId()),e.kind());
            if(!business.add(key))
                throw new IllegalStateException(
                    "DUPLICATE_ACCEPTED_BUSINESS_KEY");

            facts.add(new Fact(
                ctx.snapshot(),e.tenant(),e.source(),
                e.id(),normalize(e.orderId()),e.eventAt(),
                e.amountMinor(),e.currency()));
        }
        return List.copyOf(facts);
    }

    public static Parity parity(
        Context ctx,List<Event> events,
        List<Decision> decisions,List<Fact> facts
    ) {
        Map<String,Event> raw=events.stream()
            .collect(Collectors.toMap(
                Event::id,e->e));
        Set<String> accepted=decisions.stream()
            .filter(d->d.disposition()==Disposition.ACCEPTED)
            .map(Decision::eventId).collect(Collectors.toSet());
        Map<String,Fact> materialized=new HashMap<>();
        List<String> differences=new ArrayList<>();

        for(Fact f:facts) {
            if(materialized.putIfAbsent(f.eventId(),f)!=null)
                differences.add("DUPLICATE_FACT:"+f.eventId());
        }
        for(String id:accepted) {
            Event e=raw.get(id);
            Fact f=materialized.get(id);
            if(e==null||f==null) {
                differences.add("MISSING_FACT:"+id);
            } else if(!ctx.snapshot().equals(f.snapshot())
                ||!e.tenant().equals(f.tenant())
                ||!e.source().equals(f.source())
                ||!Objects.equals(
                    normalize(e.orderId()),f.orderId())
                ||!Objects.equals(e.eventAt(),f.eventAt())
                ||!Objects.equals(
                    e.amountMinor(),f.amountMinor())
                ||!e.currency().equals(f.currency())) {
                differences.add("VALUE_MISMATCH:"+id);
            }
        }
        for(Fact f:facts) {
            if(!accepted.contains(f.eventId()))
                differences.add("EXTRA_FACT:"+f.eventId());
        }
        long total=0;
        for(Fact f:facts) {
            total=Math.addExact(total,f.amountMinor());
        }
        return new Parity(
            differences.isEmpty(),differences,total);
    }

    public static Gate financeGate(
        SourceMetric source,List<Decision> decisions,
        Parity parity
    ) {
        List<String> reasons=new ArrayList<>();
        boolean unknown=false;
        if(source.measurement()!=Measurement.FINAL
            ||source.outcome()==Outcome.UNKNOWN) {
            unknown=true;
        } else if(source.outcome()!=Outcome.PASS) {
            reasons.add("SOURCE_NOT_COMPLETE_ON_TIME");
        }
        if(decisions.stream().anyMatch(
            d->d.disposition()==Disposition.QUARANTINED))
            reasons.add("CRITICAL_ROW_FAILURE");
        if(decisions.stream().anyMatch(
            d->d.disposition()==Disposition.PENDING))
            unknown=true;
        if(!parity.exact())
            reasons.add("ACCEPTED_FACT_PARITY_FAILED");
        if(unknown)reasons.add("UNKNOWN_OR_PENDING_EVIDENCE");

        boolean hasHard=reasons.stream().anyMatch(
            s->!s.equals("UNKNOWN_OR_PENDING_EVIDENCE"));
        return new Gate(
            hasHard?Readiness.BLOCK
                :unknown?Readiness.UNKNOWN:Readiness.READY,
            reasons);
    }
}
```

### 8.1. Assumptions in This Code

- Inputs are **canonical source events**, not raw delivery attempts. Same-ID retries/conflicts must be resolved earlier; `validateInput` rejects duplicate IDs instead of erasing evidence.
- Raw fields such as `customerId`, `status`, `email`, and `amountMinor` may be `NULL` for rule evaluation.
- `String.strip()` defines fixture normalization; Java and PostgreSQL `BTRIM()` can differ on Unicode whitespace. Production must pin a normalization policy/version.
- `Map.copyOf` protects manifests from mutation of external maps across immutable `String`/`Integer` pairs.
- Every `Check` takes `Measurement.FINAL` in this nominal fixture; production also handles `PROVISIONAL`/`MISSING`/`UNTRUSTED` from orchestration.
- `acceptedFacts` is a **candidate projection**, not a real database/outbox write.
- `financeGate` encodes a hypothetical full-source policy without automatic limited-use waivers.
- The code omits external reference accuracy, CDC corrections, distributed concurrency, ACL/PII retention, and cryptographic manifest signatures—each requires dedicated integration tests.

## 9. Java JUnit 5: Test Class Exercising the Engine Directly

Place this example into `QualityRuleEngineTest.java`. JUnit 5 creates a fresh test instance per method by default; `@BeforeEach` constructs a context from `Clock.fixed`. Each test runs against the pinned snapshot with no fake networks or clock mocks needed.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.*;
import java.util.*;
import java.util.stream.*;

import org.junit.jupiter.api.*;
import org.junit.jupiter.params.*;
import org.junit.jupiter.params.provider.*;

public class QualityRuleEngineTest {
    QualityRuleEngine.Context ctx;
    List<QualityRuleEngine.Event> events;

    @BeforeEach
    void init() {
        Clock fixed=Clock.fixed(
            Instant.parse("2026-12-10T10:20:00Z"),
            ZoneOffset.UTC);
        ctx=QualityRuleEngine.fixtureContext(fixed);
        events=QualityRuleEngine.fixture();
    }

    List<QualityRuleEngine.Check> checks() {
        return QualityRuleEngine.evaluate(ctx,events);
    }

    QualityRuleEngine.Check checkFor(
        String eventId,QualityRuleEngine.Rule rule
    ) {
        return checks().stream().filter(
            c->c.eventId().equals(eventId)
                &&c.rule()==rule)
            .findFirst().orElseThrow();
    }

    @Test
    void allEightRulesRunOnceForEachOfTenEvents() {
        var actual=checks();
        assertEquals(80,actual.size());
        assertEquals(80,actual.stream()
            .map(c->c.eventId()+":"+c.rule())
            .distinct().count());
        assertTrue(actual.stream().allMatch(c->
            c.runId().equals(ctx.runId())
            &&c.snapshot().equals(ctx.snapshot())
            &&c.asOf().equals(ctx.asOf())
            &&c.measurement()
                ==QualityRuleEngine.Measurement.FINAL));
    }

    @Test
    void exactGoldenOutcomeCounts() {
        var actual=checks();
        assertAll(
            ()->assertEquals(66,actual.stream().filter(
                c->c.outcome()==QualityRuleEngine.Outcome.PASS
            ).count()),
            ()->assertEquals(7,actual.stream().filter(
                c->c.outcome()==QualityRuleEngine.Outcome.FAIL
            ).count()),
            ()->assertEquals(1,actual.stream().filter(
                c->c.outcome()==QualityRuleEngine.Outcome.UNKNOWN
            ).count()),
            ()->assertEquals(6,actual.stream().filter(
                c->c.outcome()
                    ==QualityRuleEngine.Outcome.NOT_APPLICABLE
            ).count())
        );
    }

    @Test
    void exactReasonsMatterMoreThanJustFailureCount() {
        assertAll(
            ()->assertEquals("MISSING_CUSTOMER",
                checkFor("E003",
                    QualityRuleEngine.Rule.CUSTOMER_REQUIRED)
                    .reason()),
            ()->assertEquals("NON_POSITIVE_AMOUNT",
                checkFor("E004",
                    QualityRuleEngine.Rule.AMOUNT_POSITIVE)
                    .reason()),
            ()->assertEquals("MISSING_FULFILLED_EMAIL",
                checkFor("E005",
                    QualityRuleEngine.Rule.EMAIL_IF_FULFILLED)
                    .reason()),
            ()->assertEquals("INVALID_STATUS",
                checkFor("E006",
                    QualityRuleEngine.Rule.STATUS_VALID)
                    .reason()),
            ()->assertEquals("LATE_RECEIPT",
                checkFor("E009",
                    QualityRuleEngine.Rule.RECEIVED_BY_CUTOFF)
                    .reason())
        );
    }

    @Test
    void unknownStatusIsNotEmailNotApplicable() {
        var unknown=checkFor("E006",
            QualityRuleEngine.Rule.EMAIL_IF_FULFILLED);
        var na=checkFor("E001",
            QualityRuleEngine.Rule.EMAIL_IF_FULFILLED);
        assertAll(
            ()->assertEquals(
                QualityRuleEngine.Outcome.UNKNOWN,
                unknown.outcome()),
            ()->assertEquals(
                "UNRESOLVED_STATUS_DEPENDENCY",
                unknown.reason()),
            ()->assertEquals(
                QualityRuleEngine.Outcome.NOT_APPLICABLE,
                na.outcome())
        );
    }

    @Test
    void bothBusinessDuplicateMembersFail() {
        var ids=checks().stream()
            .filter(c->c.rule()
                    ==QualityRuleEngine.Rule.BUSINESS_UNIQUE
                &&c.outcome()
                    ==QualityRuleEngine.Outcome.FAIL)
            .map(QualityRuleEngine.Check::eventId)
            .collect(Collectors.toSet());
        assertEquals(Set.of("E007","E009"),ids);
    }

    @Test
    void oneEventMayHaveTwoBlockingFailures() {
        var reasons=checks().stream()
            .filter(c->c.eventId().equals("E009")
                &&c.outcome()
                    ==QualityRuleEngine.Outcome.FAIL)
            .map(QualityRuleEngine.Check::reason)
            .collect(Collectors.toSet());
        assertEquals(Set.of(
            "DUPLICATE_BUSINESS_KEY","LATE_RECEIPT"
        ),reasons);
    }

    @Test
    void manifestAndCutoffAreIndependentOfRulePasses() {
        var source=QualityRuleEngine.sourceMetric(
            ctx,events);
        assertAll(
            ()->assertEquals(12,source.expected()),
            ()->assertEquals(10,source.asOfUnique()),
            ()->assertEquals(9,source.onTimeUnique()),
            ()->assertEquals(6L,
                source.seenByPart().get("P0")),
            ()->assertEquals(4L,
                source.seenByPart().get("P1")),
            ()->assertEquals(3L,
                source.onTimeByPart().get("P1")),
            ()->assertEquals(
                QualityRuleEngine.Outcome.FAIL,
                source.outcome()),
            ()->assertEquals(
                QualityRuleEngine.Measurement.FINAL,
                source.measurement())
        );
    }

    @Test
    void exactAcceptedAndQuarantinedKeys() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var accepted=decisions.stream()
            .filter(d->d.disposition()
                ==QualityRuleEngine.Disposition.ACCEPTED)
            .map(QualityRuleEngine.Decision::eventId)
            .collect(Collectors.toSet());
        var quarantined=decisions.stream()
            .filter(d->d.disposition()
                ==QualityRuleEngine.Disposition.QUARANTINED)
            .map(QualityRuleEngine.Decision::eventId)
            .collect(Collectors.toSet());
        assertAll(
            ()->assertEquals(
                Set.of("E001","E002","E008","E010"),
                accepted),
            ()->assertEquals(
                Set.of("E003","E004","E005",
                       "E006","E007","E009"),
                quarantined)
        );
    }

    @Test
    void exactAcceptedFactKeysAndMoney() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var facts=QualityRuleEngine.acceptedFacts(
            ctx,events,decisions);
        var parity=QualityRuleEngine.parity(
            ctx,events,decisions,facts);
        assertAll(
            ()->assertEquals(4,facts.size()),
            ()->assertEquals(21000,parity.total()),
            ()->assertTrue(parity.exact(),
                ()->parity.differences().toString())
        );
    }

    @Test
    void financeMustBlockEvenIfSubsetParityIsPass() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var facts=QualityRuleEngine.acceptedFacts(
            ctx,events,decisions);
        var parity=QualityRuleEngine.parity(
            ctx,events,decisions,facts);
        var source=QualityRuleEngine.sourceMetric(
            ctx,events);
        var gate=QualityRuleEngine.financeGate(
            source,decisions,parity);
        assertTrue(parity.exact());
        assertEquals(QualityRuleEngine.Readiness.BLOCK,
            gate.readiness());
        assertTrue(gate.reasons().contains(
            "SOURCE_NOT_COMPLETE_ON_TIME"));
    }

    @ParameterizedTest
    @ValueSource(strings={""," ","  ","\t"})
    void blankCustomersFail(String value) {
        assertEquals(QualityRuleEngine.Outcome.FAIL,
            QualityRuleEngine.customerOutcome(value));
    }

    @ParameterizedTest
    @NullAndEmptySource
    void missingCustomerVariantsFail(String value) {
        assertEquals(QualityRuleEngine.Outcome.FAIL,
            QualityRuleEngine.customerOutcome(value));
    }

    static Stream<Arguments> cutoffBoundaries() {
        Instant cutoff=Instant.parse(
            "2026-12-10T10:15:00Z");
        return Stream.of(
            Arguments.of(cutoff.minusNanos(1),
                QualityRuleEngine.Outcome.PASS),
            Arguments.of(cutoff,
                QualityRuleEngine.Outcome.PASS),
            Arguments.of(cutoff.plusNanos(1),
                QualityRuleEngine.Outcome.FAIL));
    }

    @ParameterizedTest
    @MethodSource("cutoffBoundaries")
    void inclusiveCutoffBoundary(
        Instant received,QualityRuleEngine.Outcome expected
    ) {
        assertEquals(expected,
            QualityRuleEngine.cutoffOutcome(
                received,ctx.cutoff()));
    }

    static Stream<Arguments> futureBoundaries() {
        Instant asOf=Instant.parse(
            "2026-12-10T10:20:00Z");
        return Stream.of(
            Arguments.of(asOf.plusSeconds(60),
                QualityRuleEngine.Outcome.PASS),
            Arguments.of(asOf.plusSeconds(60).plusNanos(1),
                QualityRuleEngine.Outcome.FAIL));
    }

    @ParameterizedTest
    @MethodSource("futureBoundaries")
    void futureAllowanceBoundary(
        Instant eventAt,QualityRuleEngine.Outcome expected
    ) {
        assertEquals(expected,
            QualityRuleEngine.futureOutcome(
                eventAt,ctx.asOf(),ctx.futureAllowance()));
    }

    @Test
    void finalPassCannotHaveMissingMeasurement() {
        assertThrows(IllegalArgumentException.class,
            ()->new QualityRuleEngine.Check(
                ctx.runId(),ctx.snapshot(),"E001",
                QualityRuleEngine.Rule.CUSTOMER_REQUIRED,
                QualityRuleEngine.Outcome.PASS,
                QualityRuleEngine.Measurement.MISSING_MEASUREMENT,
                null,"restricted://demo/E001",ctx.asOf()));
    }

    @Test
    void missingMandatoryRuleMakesEventPending() {
        var one=List.of(events.get(0));
        var results=QualityRuleEngine.evaluate(ctx,one);
        var partial=results.stream()
            .filter(c->c.rule()
                !=QualityRuleEngine.Rule.CUSTOMER_REQUIRED)
            .toList();
        var decisions=QualityRuleEngine.decide(
            ctx,one,partial);
        assertEquals(QualityRuleEngine.Disposition.PENDING,
            decisions.get(0).disposition());
    }

    @Test
    void duplicateCanonicalEventIdIsRejected() {
        var repeated=List.of(events.get(0),events.get(0));
        assertThrows(IllegalArgumentException.class,
            ()->QualityRuleEngine.evaluate(ctx,repeated));
    }

    @Test
    void manifestMustBeVerified() {
        var unverified=new QualityRuleEngine.Manifest(
            "manifest-W0-v2",Map.of("P0",6,"P1",6),
            true,false);
        var altered=new QualityRuleEngine.Context(
            ctx.runId(),ctx.snapshot(),ctx.tenant(),
            ctx.source(),ctx.ruleVersion(),ctx.windowStart(),
            ctx.windowEnd(),ctx.cutoff(),ctx.asOf(),
            ctx.futureAllowance(),unverified);
        var source=QualityRuleEngine.sourceMetric(
            altered,events);
        assertEquals(QualityRuleEngine.Outcome.UNKNOWN,
            source.outcome());
        assertEquals(
            QualityRuleEngine.Measurement.UNTRUSTED_EVIDENCE,
            source.measurement());
    }

    @Test
    void exactParityDetectsMutatedAmount() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var facts=new ArrayList<>(
            QualityRuleEngine.acceptedFacts(
                ctx,events,decisions));
        var old=facts.get(0);
        facts.set(0,new QualityRuleEngine.Fact(
            old.snapshot(),old.tenant(),old.source(),
            old.eventId(),old.orderId(),old.eventAt(),
            old.amountMinor()+1,old.currency()));
        var result=QualityRuleEngine.parity(
            ctx,events,decisions,facts);
        assertFalse(result.exact());
        assertTrue(result.differences().stream()
            .anyMatch(x->x.startsWith("VALUE_MISMATCH:")));
    }

    @Test
    void permutationsPreserveOutcomesPerEventRule() {
        var golden=checks().stream()
            .collect(Collectors.toMap(
                c->c.eventId()+":"+c.rule(),
                QualityRuleEngine.Check::outcome));
        var shuffled=new ArrayList<>(events);
        Collections.shuffle(shuffled,new Random(424242L));
        var changed=QualityRuleEngine.evaluate(
            ctx,shuffled).stream().collect(Collectors.toMap(
                c->c.eventId()+":"+c.rule(),
                QualityRuleEngine.Check::outcome));
        assertEquals(golden,changed);
    }

    @Test
    void laterFixedClockIsSeparateAsOf() {
        var shifted=Clock.offset(
            Clock.fixed(Instant.parse(
                "2026-12-10T10:20:00Z"),ZoneOffset.UTC),
            Duration.ofMinutes(5));
        var later=QualityRuleEngine.fixtureContext(shifted);
        assertEquals(Instant.parse(
            "2026-12-10T10:25:00Z"),later.asOf());
        assertNotEquals(ctx.asOf(),later.asOf());
    }

    @TestFactory
    Stream<DynamicTest> goldenAcceptedIdChecks() {
        var decisions=QualityRuleEngine.decide(
            ctx,events,checks());
        var byId=decisions.stream()
            .collect(Collectors.toMap(
                QualityRuleEngine.Decision::eventId,
                QualityRuleEngine.Decision::disposition));
        return Stream.of("E001","E002","E008","E010")
            .map(id->DynamicTest.dynamicTest(
                "accepted "+id,()->assertEquals(
                    QualityRuleEngine.Disposition.ACCEPTED,
                    byId.get(id))));
    }
}
```

### 9.1. How to Read the Test Class Properly

- `@BeforeEach` builds a clean fixture against a fixed clock context for every test method.
- `allEightRulesRunOnceForEachOfTenEvents` checks **80 results and 80 distinct pairs**, never just one count.
- `exactGoldenOutcomeCounts` asserts **literal expected `66/7/1/6`**, without calling production code to derive expecteds.
- `unknownStatusIsNotEmailNotApplicable` (expanded in section 10) protects the unknown-status branch: **`UNKNOWN` is not `NOT_APPLICABLE`**.
- `@MethodSource` passes real `Instant` objects rather than locale-sensitive string comparisons.
- `financeMustBlock...` proves the consumer gate stays `BLOCK` even when accepted fact parity `PASS`es.
- `@TestFactory` spawns dynamic tests from an **oracle-defined list of expected accepted IDs**.
- We do not claim these tests were compiled or executed here; treat the code as a lab exercise requiring compilation and integration verification in your own environment.

## 10. Testing `UNKNOWN`, `N/A`, `ERROR`, and Measurement States

Rule outcomes span at least five states:

| Outcome | Meaning | Permitted to `ACCEPT` Hard Rule? |
|---|---|---|
| `PASS` | Sufficient evidence, rule satisfied | Yes, if all other gates pass |
| `FAIL` | Sufficient evidence, rule violated | No; quarantine |
| `UNKNOWN` | Dependency/semantics unprovable | No; pending / block |
| `NOT_APPLICABLE` | Proven inapplicable to subject | Not `PASS`, yet non-blocking if other hard rules pass |
| `ERROR` | Evaluator/connector aborted | No; pending / incident |

`Measurement.FINAL` differs from `Outcome.PASS`. **`FINAL + FAIL`** is a valid outcome proving data defects; **`MISSING_MEASUREMENT + PASS`** is illegal and must throw. When a collector fails to run, **never** write `failedCount=0` and report `PASS`.

### 10.1. Conditional Email — A Critical Trap

```text
E001: status SUBMITTED, email NULL
      → email NOT_APPLICABLE

E005: status FULFILLED, email NULL
      → email FAIL / MISSING_FULFILLED_EMAIL

E006: status NULL, email NULL
      → STATUS_VALID FAIL
      → EMAIL_IF_FULFILLED UNKNOWN
```

Writing `if (!"FULFILLED".equals(status)) return N/A` misclassifies E006 as `N/A`. Tests must verify both outcome and reason code:

```java
var emailOfE006=checks().stream()
    .filter(c->c.eventId().equals("E006")
        &&c.rule()==QualityRuleEngine.Rule.EMAIL_IF_FULFILLED)
    .findFirst().orElseThrow();

assertAll(
    ()->assertEquals(
        QualityRuleEngine.Outcome.UNKNOWN,
        emailOfE006.outcome()),
    ()->assertEquals(
        "UNRESOLVED_STATUS_DEPENDENCY",
        emailOfE006.reason())
);
```

E006 stays `QUARANTINED` due to `STATUS_VALID` blocking FAIL while retaining `UNKNOWN` evidence. An event holding only hard `UNKNOWN` and zero FAILs must become `PENDING`/`BLOCK`, never `ACCEPTED`.

## 11. `@ParameterizedTest` and Boundary Testing

Parameterized tests verify uniform **business expectations** across many inputs. Use `@NullAndEmptySource` for null/empty strings, `@ValueSource` for blanks or simple scalars, and `@MethodSource` for `Instant`/`Duration`.

### 11.1. Amount Boundaries

| Input | Expected |
|---|---|
| NULL | `FAIL/MISSING_AMOUNT` |
| -1 | `FAIL/NON_POSITIVE_AMOUNT` |
| 0 | `FAIL/NON_POSITIVE_AMOUNT` |
| 1 | `PASS` |
| 1,000 | `PASS` |
| `Long.MAX_VALUE` | `PASS` at field validity, though sums may overflow |

Values `-1, 0, 1` catch mutations replacing `> 0` with `>= 0` or `< 0`. For decimal currencies, apply `BigDecimal`/currency policies rather than floating point for authoritative parity.

### 11.2. Cutoff Boundaries

```text
cutoff=10:15:00Z, inclusive

10:14:59.999999999Z  → PASS
10:15:00Z            → PASS
10:15:00.000000001Z  → FAIL
```

Have `@MethodSource` emit `Stream<Arguments>` of typed `Instant`s. Never rely on `Thread.sleep`, which turns CI runs flaky.

### 11.3. Window and Future Boundaries

```text
source window [10:00Z,10:10Z)

10:00:00Z              → in-window PASS
10:09:59.999999999Z    → PASS
10:10:00Z              → FAIL

asOf10:20Z + future allowance60s
10:21:00Z              → future rule PASS
10:21:00.000000001Z    → future rule FAIL
```

An event at `10:21` sits outside the business window, so **it can PASS the future predicate while still FAILING the window rule**. Isolated predicate passes never imply the event is `ACCEPTED`.

## 12. `Clock.fixed` and `Clock.offset` for Non-Flaky Tests

Anti-pattern:

```java
boolean isFuture = eventAt.isAfter(
    Instant.now().plusSeconds(60));
```

Results can shift mid-test. Replace with:

```java
Clock fixed=Clock.fixed(
    Instant.parse("2026-12-10T10:20:00Z"),
    ZoneOffset.UTC);
Instant asOf=fixed.instant();

boolean future=eventAt.isAfter(
    asOf.plusSeconds(60));
```

To test an advanced as-of:

```java
Clock shifted=Clock.offset(
    fixed,Duration.ofMinutes(5));
Instant nextAsOf=shifted.instant();
// 2026-12-10T10:25:00Z
```

**Capture once:** inject `Context.asOf` into every rule. Never sample the clock inside each rule separately and merge disparate instants into one `FINAL` snapshot. Shifting as-of opens a fresh run/revision identity while preserving historical cutoff metrics.

## 13. Executor Completeness Tests Need Exact Key Sets

There are **10 events × 8 required rules = 80 checks**. Verify two independent invariants:

1. `checks.size() == 80`.
2. Count of **distinct `(eventId, ruleId)`** pairs also equals 80.

If an event drops `CUSTOMER` while running `STATUS` twice, condition 1 holds while condition 2 catches the bug. Across multiple tenants/snapshots, check keys must also span namespace, snapshot, run, rule version, and measurement revision.

### 13.1. Missing Rule Result

```java
var one=List.of(events.get(0));
var all=QualityRuleEngine.evaluate(ctx,one);
var partial=all.stream()
    .filter(c->c.rule()
        !=QualityRuleEngine.Rule.CUSTOMER_REQUIRED)
    .toList();
var decision=QualityRuleEngine.decide(
    ctx,one,partial).get(0);

assertEquals(
    QualityRuleEngine.Disposition.PENDING,
    decision.disposition());
```

**Zero FAILs** never proves **all checks ran and PASSED**. Missing mandatory rule outcomes are execution/measurement defects requiring fail-closed `PENDING`.

### 13.2. Duplicate Rule Result

If an event receives nine checks because one rule persisted twice, classify it as `PENDING/CONFLICT`. Never blindly `DISTINCT` results when differing payloads/digests can share an ID; compare digests, rule versions, and raise an incident where needed.

## 14. Uniqueness Tests: Retries Differ from Business Duplicates

E007 and E009 carry distinct source event IDs while colliding on business key `O007`, so uniqueness fails **both**. Conversely, E007 delivered twice with the same event ID and payload is a benign delivery retry—not two business events.

```text
delivery_id D7, event_id E007, payload hash H7
delivery_id R7, event_id E007, payload hash H7
    → benign retry / one canonical event effect

delivery_id R7, event_id E007, payload hash H8
    → same-ID payload conflict; quarantine

event_id E007, business key O007
event_id E009, business key O007
    → business duplicate group, 2 affected IDs
```

The demo engine **accepts canonical events** and rejects duplicate IDs. Integration tests for the ingestion layer must verify delivery attempts, payload conflicts, and idempotency **prior** to business rules—never use `SELECT DISTINCT` or pick latest `receivedAt` to turn tests green.

## 15. Source Manifest Tests: Did All Expected Sources Arrive?

Source quality cannot be verified from arrived rows alone. Verified fixture manifest:

| Partition | Expected unique | Observed as-of | On-time | Missing as-of | Missed cutoff |
|---|---:|---:|---:|---:|---:|
| P0 | 6 | 6 | 6 | 0 | 0 |
| P1 | 6 | 4 | 3 | **2** | **3** |
| Total | **12** | **10** | **9** | **2** | **3** |

Source as-of coverage:

\[
10/12 \approx 83.3333\%.
\]

On-time coverage:

\[
9/12 = 75\%.
\]

E009 arrived by as-of yet missed the cutoff. Never rewrite historical cutoff status to PASS just because the event arrived afterward. **Never invent fake IDs E011/E012** when a manifest supplies expected counts without a key list.

### 15.1. Unverified Manifest

Setting `verified=false` must return `Measurement.UNTRUSTED_EVIDENCE` and `Outcome.UNKNOWN`, never PASS. Even when `observed == expected`, there is no authoritative guarantee that the full source population was accounted for.

### 15.2. Zero Expected Does Not Default to 100%

When `expected=0` and `observed=0`, `0/0` is undefined—require an explicit valid-empty source contract. The demo returns `UNKNOWN/ZERO_EXPECTED_REQUIRES_POLICY` instead of turning automatically green. When `expected=0` yet `observed > 0`, raise unexpected source alerts.

## 16. Row Decisions and Error Sets

The fixture exhibits **7 FAIL occurrences**:

```text
E003 MISSING_CUSTOMER
E004 NON_POSITIVE_AMOUNT
E005 MISSING_FULFILLED_EMAIL
E006 INVALID_STATUS
E007 DUPLICATE_BUSINESS_KEY
E009 DUPLICATE_BUSINESS_KEY
E009 LATE_RECEIPT
```

Add `EMAIL_IF_FULFILLED=UNKNOWN` on E006, which does not count as a FAIL occurrence. There are **six unique failed IDs**: `E003, E004, E005, E006, E007, E009`.

Decision precedence:

```text
blocking FAIL → QUARANTINED
else missing/duplicate rule result,
     UNKNOWN/ERROR/nonfinal hard evidence → PENDING
else → ACCEPTED
```

Expected accepted IDs: **`E001, E002, E008, E010`**. `N/A` on `SUBMITTED` email checks does not block acceptance when every required rule passes.

## 17. Accepted-to-Fact Parity Must Verify Keys and Values

Accepted facts:

| Event | Order | Event time UTC | Amount VND |
|---|---|---|---:|
| E001 | O001 | 10:00 | 1,000 |
| E002 | O002 | 10:01 | 2,000 |
| E008 | O008 | 10:07 | 8,000 |
| E010 | O010 | 10:09 | 10,000 |

Correct sum: **21,000 VND**. Still, `count=4` and `sum=21,000` **never suffice**:

- Dropping E001, adding E009, and tweaking amounts can still preserve count=4 / sum=21,000.
- Two offsetting amount errors cancel out in sums.
- Mutated event timestamps or currencies leave amount sums unchanged.
- Fact tables can carry matching event IDs from the wrong snapshot, tenant, or source.

Tests must verify **exact event ID, order ID, timestamp, amount, and currency**, pinning publication revisions in production. Mutating any fact amount by `+1` must turn `parity.exact()` false; if it remains true, assertions are too weak.

## 18. Finance Readiness Is Not JUnit Success

All of these statements hold simultaneously:

```text
JUnit suite:
  PASS — engine returns exact 7 expected rule failures

Rule executor:
  evaluated all 80 event-rule pairs

Decisions:
  4 ACCEPTED, 6 QUARANTINED

Fact projection:
  exact parity PASS across 4 accepted events

Source:
  received by cutoff only 9 of 12

Finance:
  full-source readiness BLOCK
```

Never ship logic resembling `if (testGreen && factCount == acceptedCount) READY`. Code release gates and data product publication gates are **distinct decisions**.

## 19. Test Doubles: Stubs, Fakes, Mocks, and `Clock`

| Double Type | When to Use | Warning |
|---|---|---|
| Pure function inputs | Requiredness / validity | Needs no mocking framework. |
| `Clock.fixed` | Now / as-of / cutoff timing | Does not prove real source clocks are accurate. |
| Stub | Deterministic reference lookup responses | Test miss/timeout branches too, not just found. |
| Fake | In-memory result/idempotency store | Does not replicate DB transaction isolation. |
| Mock | Verify retries / calls to external clients | Avoid brittle over-specification of call order. |
| Integration database | Unique constraints, SQL NULLs, transactions | Run strictly in isolated test namespaces/schemas. |

Illustrative fake idempotency store:

```java
final class FakeResultStore {
    private final Map<String,String> digests=
        new HashMap<>();

    void save(String key,String digest) {
        String previous=digests.putIfAbsent(
            key,digest);
        if(previous!=null
            &&!previous.equals(digest)) {
            throw new IllegalStateException(
                "RESULT_ID_CONFLICT");
        }
    }
    int size() { return digests.size(); }
}
```

Retrying the same key + same digest is a no-op; same key + differing digest must conflict rather than **silently overwriting or doing `DO NOTHING`**. Even so, fakes never substitute for real PostgreSQL transaction/concurrency integration tests.

## 20. Testing Dependency Timeouts and Reference Accuracy

Accuracy rules using external reference lookups have three key outcomes:

```text
verified reference found, value matches
    → PASS
verified reference absent
    → FAIL / REFERENCE_NOT_FOUND
reference timed out / version unverifiable
    → UNKNOWN/ERROR + missing measurement
```

Model lookup results explicitly with sealed types:

```java
sealed interface LookupAnswer
    permits Found,NotFound,Unavailable {}

record Found(String canonicalId)
    implements LookupAnswer {}
record NotFound()
    implements LookupAnswer {}
record Unavailable(String causeCode)
    implements LookupAnswer {}
```

Stub each branch in JUnit asserting exact owners and reasons. Never catch `Exception` and return `REFERENCE_NOT_FOUND` on connector timeouts: proven absence in a verified reference differs sharply from **being unable to reach the reference**.

## 21. Property and Metamorphic Tests

Static fixtures verify known examples; metamorphic tests verify **invariants under valid transformations**.

### 21.1. Shuffling Input Event Order

Permuting the source event list under fixed snapshot/rules must keep `(eventId, ruleId) → (outcome, reason)` identical. `permutationsPreserveOutcomesPerEventRule` pins a seed for reproducibility.

### 21.2. Adding Benign Delivery Retries

At the raw attempt layer, adding identical retries increments attempt counts while leaving distinct canonical source counts and fact counts invariant. Passing duplicate IDs straight into `evaluate()` throws per canonical contract—which is expected.

### 21.3. Adding a Business Duplicate Event

Appending `E011` referencing order `O001` with a **distinct event ID** must cause both `E001` and `E011` to fail uniqueness. Never slip `eventId` into the business key. Update test manifests/revisions consistently when adding events so unrelated source gaps don’t mask findings.

### 21.4. Incrementing Expected Manifest Counts

Increasing `P1` expected from 6 to 7 while observed remains 10:

- Expected becomes 13, missing-asOf becomes 3;
- Missed-cutoff becomes 4;
- Per-event field outcomes stay **unchanged**;
- Finance stays `BLOCK`.

### 21.5. Mutating Accepted Facts

Alter an order ID, amount, currency, or `eventAt` in an accepted fact: parity must `FAIL`. Offsetting mutations across two rows that preserve sums must still `FAIL` during **per-key comparison**.

## 22. Mutation Testing on Rule Code

Code mutation testing differs from fixture mutation: tools or reviewers alter code logic and expect JUnit to catch the broken behavior:

| Mutant | Test Catching It |
|---|---|
| `amount > 0` → `amount >= 0` | E004 `amount=0` |
| `groupSize > 1` → `> 2` | `O007` having exactly two events |
| `receivedAt > cutoff` → `>= cutoff` | E010 arriving right at cutoff |
| E006 unknown email → `N/A` | Null-status branch assertion |
| Drop manifest check | Source 10/12 FAIL check |
| Drop result count check | Missing rule triggers `PENDING` |
| Drop amount parity check | Fact amount `+1` mutation |
| Make `windowEnd` inclusive | Event exactly at `endExclusive` |
| Return PASS on caught exception | Reference timeout test |
| Fail only the first duplicate member | Exact affected event ID set |

High mutation scores strengthen test confidence without replacing domain contract reviews; equivalent mutants or out-of-scope branches don’t automatically mean product bugs.

## 23. PostgreSQL 15+: Reconciling the Fixture Against JUnit

SQL queries below use `VALUES` CTEs without creating tables; never execute tests against production. First verify business-key uniqueness matching exact grain:

```sql
WITH canonical (
  event_id,tenant_id,source_system,
  order_id,event_kind
) AS (
  VALUES
  ('E001','T1','ORDER_API','O001','SALE_CONFIRMED'),
  ('E002','T1','ORDER_API','O002','SALE_CONFIRMED'),
  ('E003','T1','ORDER_API','O003','SALE_CONFIRMED'),
  ('E004','T1','ORDER_API','O004','SALE_CONFIRMED'),
  ('E005','T1','ORDER_API','O005','SALE_CONFIRMED'),
  ('E006','T1','ORDER_API','O006','SALE_CONFIRMED'),
  ('E007','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E008','T1','ORDER_API','O008','SALE_CONFIRMED'),
  ('E009','T1','ORDER_API','O007','SALE_CONFIRMED'),
  ('E010','T1','ORDER_API','O010','SALE_CONFIRMED')
)
SELECT
  tenant_id,source_system,
  BTRIM(order_id) AS order_key,
  event_kind,
  COUNT(DISTINCT event_id) AS event_ids,
  ARRAY_AGG(event_id ORDER BY event_id)
    AS affected_events
FROM canonical
GROUP BY tenant_id,source_system,
         BTRIM(order_id),event_kind
HAVING COUNT(DISTINCT event_id)>1;
```

Expected: **one business group `O007`, two events `E007/E009`**. SQL and Java must share normalized business keys, namespaces, and canonical populations. `COUNT(DISTINCT event_id)` never replaces upstream same-ID payload conflict validation.

### 23.1. SQL NULL Logic Trap

```sql
-- Incomplete: status NULL evaluates to UNKNOWN in NOT IN.
WHERE status_code NOT IN ('SUBMITTED','FULFILLED');

-- Proper check for invalid status:
WHERE status_code IS NULL
   OR status_code NOT IN ('SUBMITTED','FULFILLED');
```

E006’s NULL status must return `STATUS_VALID=FAIL`. Whenever JUnit and SQL diverge, check `NULL`/`UNKNOWN` semantics, `NOT IN` traps, normalization rules, and source snapshots.

### 23.2. SQL Counts for Customer, Amount, and Email

```sql
WITH raw (
  event_id,status_code,customer_id,
  email,amount_minor
) AS (
  VALUES
  ('E001','SUBMITTED','C001',
   NULL::TEXT,1000::BIGINT),
  ('E002','FULFILLED','C002',
   'a@example.test',2000::BIGINT),
  ('E003','SUBMITTED','   ',
   NULL::TEXT,3000::BIGINT),
  ('E004','SUBMITTED','C004',
   NULL::TEXT,0::BIGINT),
  ('E005','FULFILLED','C005',
   NULL::TEXT,5000::BIGINT),
  ('E006',NULL::TEXT,'C006',
   NULL::TEXT,6000::BIGINT),
  ('E007','SUBMITTED','C007',
   NULL::TEXT,7000::BIGINT),
  ('E008','FULFILLED','C008',
   'b@example.test',8000::BIGINT),
  ('E009','SUBMITTED','C009',
   NULL::TEXT,9000::BIGINT),
  ('E010','SUBMITTED','C010',
   NULL::TEXT,10000::BIGINT)
)
SELECT
  COUNT(*) AS observed,
  COUNT(*) FILTER (
    WHERE NULLIF(BTRIM(customer_id),'') IS NULL
  ) AS missing_customer,
  COUNT(*) FILTER (
    WHERE amount_minor IS NULL
       OR amount_minor<=0
  ) AS invalid_amount,
  COUNT(*) FILTER (
    WHERE status_code IS NULL
       OR status_code NOT IN (
         'SUBMITTED','FULFILLED'
       )
  ) AS invalid_status,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
  ) AS fulfilled_applicable,
  COUNT(*) FILTER (
    WHERE status_code='FULFILLED'
      AND NULLIF(BTRIM(email),'') IS NULL
  ) AS missing_fulfilled_email
FROM raw;
```

Expected: **observed 10, missingCustomer 1, invalidAmount 1, invalidStatus 1, fulfilledApplicable 3, missingEmail 1**. SQL `BTRIM` and Java `strip()` can differ on Unicode whitespace; this fixture uses ASCII spaces, while production requires cross-runtime whitespace tests.

## 24. SQL Manifest Counts and Receipt Cutoff

```sql
WITH manifest(part_id,expected_unique) AS (
  VALUES ('P0',6),('P1',6)
),
observed(part_id,event_id,received_at) AS (
  VALUES
  ('P0','E001',TIMESTAMPTZ '2026-12-10T10:00:30Z'),
  ('P0','E002',TIMESTAMPTZ '2026-12-10T10:01:30Z'),
  ('P0','E003',TIMESTAMPTZ '2026-12-10T10:02:30Z'),
  ('P0','E004',TIMESTAMPTZ '2026-12-10T10:03:30Z'),
  ('P0','E005',TIMESTAMPTZ '2026-12-10T10:04:30Z'),
  ('P0','E006',TIMESTAMPTZ '2026-12-10T10:05:30Z'),
  ('P1','E007',TIMESTAMPTZ '2026-12-10T10:06:30Z'),
  ('P1','E008',TIMESTAMPTZ '2026-12-10T10:07:30Z'),
  ('P1','E009',TIMESTAMPTZ '2026-12-10T10:17:00Z'),
  ('P1','E010',TIMESTAMPTZ '2026-12-10T10:15:00Z')
),
counts AS (
  SELECT part_id,
    COUNT(DISTINCT event_id) AS asof_unique,
    COUNT(DISTINCT event_id) FILTER (
      WHERE received_at<=
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
    ) AS cutoff_unique
  FROM observed
  WHERE received_at<=
    TIMESTAMPTZ '2026-12-10T10:20:00Z'
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(c.asof_unique,0) AS observed_asof,
  COALESCE(c.cutoff_unique,0) AS observed_cutoff,
  m.expected_unique-
    COALESCE(c.asof_unique,0) AS missing_asof,
  m.expected_unique-
    COALESCE(c.cutoff_unique,0) AS missed_cutoff
FROM manifest m LEFT JOIN counts c
  ON c.part_id=m.part_id
ORDER BY m.part_id;
```

Expected: **P0: 6/6/6; P1: 6/4/3**. Late event E009 separates as-of from cutoff counts. In production, verify manifest `closed/verified`, unexpected partitions, event identities, and source snapshot as-of before finalizing.

## 25. SQL Accepted-to-Fact Exact Parity

```sql
WITH accepted(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   1000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   2000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   8000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   10000::BIGINT,'VND')
),
facts(
  event_id,order_id,event_at,amount_minor,currency_code
) AS (
  VALUES
  ('E001','O001',
   TIMESTAMPTZ '2026-12-10T10:00:00Z',
   1000::BIGINT,'VND'),
  ('E002','O002',
   TIMESTAMPTZ '2026-12-10T10:01:00Z',
   2000::BIGINT,'VND'),
  ('E008','O008',
   TIMESTAMPTZ '2026-12-10T10:07:00Z',
   8000::BIGINT,'VND'),
  ('E010','O010',
   TIMESTAMPTZ '2026-12-10T10:09:00Z',
   10000::BIGINT,'VND')
),
diff AS (
  SELECT CASE
    WHEN a.event_id IS NULL THEN 'EXTRA_FACT'
    WHEN f.event_id IS NULL THEN 'MISSING_FACT'
    WHEN a.order_id IS DISTINCT FROM f.order_id
      OR a.event_at IS DISTINCT FROM f.event_at
      OR a.amount_minor IS DISTINCT FROM f.amount_minor
      OR a.currency_code IS DISTINCT FROM f.currency_code
      THEN 'VALUE_MISMATCH'
    ELSE 'MATCH'
  END AS parity
  FROM accepted a FULL OUTER JOIN facts f
    ON a.event_id=f.event_id
)
SELECT parity,COUNT(*) FROM diff
GROUP BY parity ORDER BY parity;
```

Expected **`MATCH=4`**, no other categories. Production join keys must include tenant/source/snapshot/version and check for duplicate fact identities prior to `FULL OUTER JOIN`. Never declare Finance `READY` just from fact parity `PASS` while sources remain incomplete and events stay quarantined.

## 26. Integration Testing with PostgreSQL, Queues, and References

Pure unit tests never verify database transaction isolation, storage unique constraints, offset ACKs, or source timeouts. An authorized integration suite must:

1. Target an isolated **PostgreSQL test database/schema**, never production.
2. Pin PostgreSQL version/image, JDBC driver, and schema migrations.
3. Seed identical source manifests, canonical events, and raw attempts.
4. Assert exact SQL vs Java parity across outcomes, event IDs, reason codes, metrics, currencies, and timestamps.
5. Verify unique constraints and concurrent same-key inserts.
6. Inject crashes before, between, and after decision+fact commits and before offset ACKs.
7. Verify retries with identical payloads stay idempotent, while conflicting digests open incidents rather than hiding behind `ON CONFLICT DO NOTHING`.
8. Test outbox/publication revisions, consumer ACKs, and late source corrections.
9. Tear down scoped test schemas safely without truncating production tables.

Testcontainers helps where infrastructure allows, provided image versions and cleanup are controlled. Never use H2/SQLite as complete substitutes for `PostgreSQL TIMESTAMPTZ`, `NULL`, `JSONB`, collations, or transaction isolation.

## 27. Testing Concurrency Without Relying on `Thread.sleep`

Classic race:

```text
Worker A: SELECT NOT EXISTS(key=O007) → true
Worker B: SELECT NOT EXISTS(key=O007) → true
Worker A: INSERT
Worker B: INSERT
```

Without a **database `UNIQUE` constraint and transaction discipline**, both commit duplicate rows. In-memory fake `HashSet`s cannot prove real storage race immunity.

Use latches/barriers to align two workers over separate DB connections/transactions at the exact checkpoint, asserting **one logical effect + explicit conflict/retry**, bounded timeouts, and cleanup. Never use `Thread.sleep(100)` as synchronization—CI load makes it unreliable.

## 28. Property, Mutation, and Version Regression

| Transformation | Expected Invariant / Reaction |
|---|---|
| Shuffle input events | Identical `(event, rule) → (outcome, reason)` map |
| Benign raw delivery retry | Attempt count increments; canonical count stays unchanged |
| Same event ID with changed payload | Identity conflict rather than picking a winner |
| Add distinct event sharing business key | Both colliding records fail uniqueness |
| Expected manifest +1 | Source gap +1; per-event field outcomes unchanged |
| Upgrade rule v1 → v2 | New run/version; verify compatibility diffs |
| Update reference snapshot | Re-evaluate impacted accuracy rules |
| Alter accepted fact amount or time | Exact parity fails |
| Drop mandatory check | Disposition becomes `PENDING`, never `ACCEPT` |
| Return PASS on timeout | Fault-injection test catches and FAILS |
| Change `amount > 0` → `>= 0` | E004 catches mutant |
| Change cutoff inclusive → exclusive | E010 boundary catches mutant |

Seed metamorphic shuffles deterministically. Code mutation frameworks require project tooling; high mutation scores add confidence without substituting for business contract reviews.

## 29. Test Lifecycle, Isolation, and Performance

- `@BeforeEach` constructs clean per-test fixtures and contexts.
- Never share mutable static repositories or stateful non-thread-safe `Clock`s across parallel tests.
- Never chain test state across methods via `@TestMethodOrder`.
- Remember `@TestFactory` does **not** re-run `@BeforeEach` before each dynamic test child; capture immutable variables cleanly.
- Group rule/manifest/parity behaviors clearly using `@Nested`.
- Separate fast vs DB checks via `@Tag("unit")` and `@Tag("integration")`—never treat skipped mandatory integration gates as `PASS`.
- Use `assertAll` to report all independent mismatches together for better diagnostics.
- Unit tests don’t need millions of events: crisp boundary and counterexample fixtures catch bugs faster.
- Keep load/memory/GC benchmarks separate from fast CI unit runs.
- Log opaque evidence refs rather than raw PII in test assertions or CI outputs.

## 30. CI: Code Release Differs from Data Publication

```text
compile + lint
     ↓
JUnit fast rule/executor tests
     ↓
contract/version and property/mutation smoke
     ↓
PostgreSQL/reference integration
     ↓
transaction/concurrency/fault injection
     ↓
staging end-to-end
     ↓
code release approval
     ↓
production data snapshot quality checks
     ↓
consumer-specific publication gate
```

A green build never guarantees production batches pass source completeness, uniqueness, or financial accuracy. Run continuous production monitors tracking expected vs actual evaluations, `MISSING_MEASUREMENT` statuses, stale manifests, quarantine trends, accepted-to-fact parity, and consumer-applied generations.

### 30.1. What Must Test Failures Report?

```text
test name and assertion
expected vs actual
event ID / rule ID / reason code
run ID / source snapshot
rule/schema/normalization/reference version
as-of/source cutoff
random seed (if property test)
CI build/database version (if integration)
restricted evidence reference
```

Never dump raw emails, customer IDs, or payment payloads into CI logs for debugging; stick to surrogate fixture values and opaque refs.

## 31. Test Case Matrix (80 Cases)

This is a **proposed suite of 80 test cases**, not a claim that 80 automated JUnit tests have already executed.

| ID | Scenario | Expected |
|---|---|---|
| Q01 | Blank run ID | Reject context |
| Q02 | Missing snapshot ID | Reject context |
| Q03 | `windowStart >= windowEnd` | Reject |
| Q04 | `cutoff` before `windowEnd` | Reject |
| Q05 | `asOf` before `cutoff` | Reject |
| Q06 | Negative future allowance | Reject |
| Q07 | Negative manifest expected count | Reject |
| Q08 | Mutate Map after Manifest creation | Expected map stays immutable |
| Q09 | Unverified manifest | `UNKNOWN/UNTRUSTED` |
| Q10 | Unclosed manifest | `UNKNOWN` |
| Q11 | Expected P0/P1 = 6/6 | Total 12 |
| Q12 | Observed P0/P1 = 6/4 | Total 10 |
| Q13 | On-time P0/P1 = 6/3 | Total 9 |
| Q14 | Source as-of coverage | `10/12` |
| Q15 | Source on-time coverage | `9/12` |
| Q16 | Expected partition with 0 observed | Source `FAIL` |
| Q17 | Unexpected partition observed | Source `FAIL` |
| Q18 | Expected 0, observed 0 | Empty policy `UNKNOWN` |
| Q19 | 10 events × 8 rules | 80 results |
| Q20 | 80 distinct `(event, rule)` pairs | No missing/duplicate pair |
| Q21 | PASS count | 66 |
| Q22 | FAIL occurrences | 7 |
| Q23 | UNKNOWN count | 1 |
| Q24 | N/A count | 6 |
| Q25 | E003 whitespace customer | `MISSING_CUSTOMER` |
| Q26 | NULL customer | `FAIL` |
| Q27 | Empty/tab customer | `FAIL` |
| Q28 | Non-blank customer | `PASS` |
| Q29 | E004 amount 0 | `FAIL` |
| Q30 | Amount -1 | `FAIL` |
| Q31 | Amount NULL | `FAIL MISSING_AMOUNT` |
| Q32 | Amount 1 | `PASS` |
| Q33 | E006 status NULL | `FAIL INVALID_STATUS` |
| Q34 | Unknown status enum | `FAIL` |
| Q35 | `FULFILLED` valid email | `PASS` |
| Q36 | E005 `FULFILLED` NULL email | `FAIL` |
| Q37 | `SUBMITTED` NULL email | `N/A` |
| Q38 | Status NULL email check | `UNKNOWN`, not `N/A` |
| Q39 | Email applicable count | 3 |
| Q40 | Email PASS/applicable | `2/3` |
| Q41 | E007/E009 shared business key | Both fail |
| Q42 | Same order, distinct tenant | Distinct namespaces |
| Q43 | Same order, distinct source | Distinct namespaces |
| Q44 | Duplicate canonical event ID | Reject input |
| Q45 | Same ID, differing raw payload | Conflict/quarantine |
| Q46 | E009 past cutoff | `FAIL` late |
| Q47 | E010 exact cutoff | `PASS` |
| Q48 | Cutoff + 1ns | `FAIL` |
| Q49 | Event at `windowStart` | `PASS` |
| Q50 | Event at `windowEnd` | `FAIL` |
| Q51 | EventAt NULL | Window `FAIL`, future `N/A` |
| Q52 | Event at `asOf + 60s` | Future `PASS` |
| Q53 | Event at `asOf + 60s + 1ns` | Future `FAIL` |
| Q54 | `Clock.fixed` | Deterministic as-of |
| Q55 | `Clock.offset(+5m)` | New as-of |
| Q56 | `now()` per rule | Nondeterminism check |
| Q57 | 7 overlapping FAILs | 6 distinct failed IDs |
| Q58 | Accepted keys | `E001, E002, E008, E010` |
| Q59 | Quarantined keys | `E003, E004, E005, E006, E007, E009` |
| Q60 | Accepted total | `21,000 VND` |
| Q61 | Exact accepted fact parity | `PASS` |
| Q62 | Fact missing E001 | `MISSING_FACT` |
| Q63 | Fact extra E009 | `EXTRA_FACT` |
| Q64 | Fact amount altered | `VALUE_MISMATCH` |
| Q65 | Fact timestamp altered | `VALUE_MISMATCH` |
| Q66 | Fact currency altered | `VALUE_MISMATCH` |
| Q67 | Equal count/sum, swapped IDs | Key parity `FAIL` |
| Q68 | Missing required rule result | `PENDING` |
| Q69 | Duplicate rule result | `PENDING` |
| Q70 | `PASS + MISSING_MEASUREMENT` | Constructor rejects |
| Q71 | `FAIL` without reason | Constructor rejects |
| Q72 | Hard `UNKNOWN` only | `PENDING` |
| Q73 | Hard `FAIL + UNKNOWN` | `QUARANTINED`, preserve both |
| Q74 | Manifest `FAIL`, parity `PASS` | Finance `BLOCK` |
| Q75 | Shuffled events | Per-key outcomes invariant |
| Q76 | Same result ID + matching digest retry | Idempotent |
| Q77 | Same result ID + differing digest | Conflict |
| Q78 | SQL `NULL NOT IN` trap | Cross-runtime divergence caught |
| Q79 | Two concurrent fact inserts | DB unique constraint gate |
| Q80 | Green JUnit while data bad | Consumer stays `BLOCK` |

## 32. Twenty Worked Exercises with Solutions

### 32.1. Exercise A — Green Test on Bad Data

JUnit asserts E003 must return `FAIL/MISSING_CUSTOMER`. When the engine returns `FAIL` accurately, should JUnit pass or fail?

**Answer A:** **Pass (green).** The test verifies the engine caught the defect accurately. JUnit fails only if the implementation returns the wrong outcome, reason, or identity.

### 32.2. Exercise B — Verifying Coverage

With 10 canonical events × 8 rules, is asserting `checks.size() == 80` sufficient?

**Answer B:** **No.** You must verify 80 distinct `(event, rule)` keys with matching context/rule versions so no event drops one rule while another runs twice.

### 32.3. Exercise C — Outcome Counts

66 `PASS`, 7 `FAIL`, 1 `UNKNOWN`, 6 `N/A`. What is the sum?

**Answer C:** **80**; neither `N/A` nor `UNKNOWN` converts into `PASS`. E006’s email check is `UNKNOWN` due to NULL status and sits outside the known-applicable denominator.

### 32.4. Exercise D — Conditional Email

E002, E005, and E008 are `FULFILLED` (two valid emails, one missing). Six are `SUBMITTED`, and E006 has NULL status.

**Answer D:** Email outcomes: `PASS 2 / FAIL 1 / N/A 6 / UNKNOWN 1`. Known applicable = 3, giving pass share `2/3 ≈ 66.67%`—never divide `2/10`.

### 32.5. Exercise E — Zero Amount

E004 has amount `0`. A code mutant flips `amount > 0` to `amount >= 0`.

**Answer E:** E004 must return `FAIL/NON_POSITIVE_AMOUNT`; the mutant returns `PASS`, failing the JUnit assertion. Cover `-1`, `1`, and `NULL` alongside `0` to guard all bounds.

### 32.6. Exercise F — NULL Status

E006 has NULL status and NULL email while customer and amount are valid.

**Answer F:** `STATUS_VALID FAIL`; `EMAIL_IF_FULFILLED UNKNOWN`; disposition is `QUARANTINED` due to hard FAIL while retaining the `UNKNOWN` evidence.

### 32.7. Exercise G — Business-Key Duplicate

E007 and E009 have different event IDs yet share `O007`.

**Answer G:** Both fail uniqueness. Never collapse across distinct event IDs or pick latest `receivedAt`. Absent source correction authority, quarantine the entire colliding group.

### 32.8. Exercise H — Late Overlapping Event

E009 fails both uniqueness and cutoff. By how much do FAIL occurrences increase vs unique failed events?

**Answer H:** **Two violations** yet **one unique failed event** (`E009`). Across the whole fixture, 7 FAIL occurrences touch 6 distinct IDs.

### 32.9. Exercise I — Inclusive Cutoff

E010 arrives at `10:15:00Z`; policy permits `<= cutoff`.

**Answer I:** `PASS`. Testing exact `cutoff` and `cutoff + 1ns` catches any mutant flipping `>` to `>=` in the lateness check.

### 32.10. Exercise J — `Clock.fixed`

Why avoid `Thread.sleep` when verifying as-of behavior?

**Answer J:** CI timing and thread scheduling cause flakiness. Use `Clock.fixed(10:20Z)` and `Clock.offset(+5m)`, capturing `asOf` once per run without rewriting historical metrics on replay.

### 32.11. Exercise K — Manifest Source Coverage

Expected 12, observed at as-of 10, observed by cutoff 9.

**Answer K:** As-of `10/12 ≈ 83.33%`, on-time `9/12 = 75%`; missing at as-of = 2 by count, missed cutoff = 3. Never fabricate IDs for unarrived events.

### 32.12. Exercise L — Missing Mandatory Rule

E001 has seven checks (all PASS/N/A), missing `CUSTOMER_REQUIRED`.

**Answer L:** Disposition `PENDING` (`MISSING_OR_DUPLICATE_RULE_RESULT`), never `ACCEPT`. Zero FAILs never proves every required rule ran.

### 32.13. Exercise M — Same Run Key with Differing Digest

Two workers emit the same `(runId, eventId, ruleVersion)` with conflicting digests.

**Answer M:** Raise a conflict—never last-writer-wins or silent `DO NOTHING`. Keep evidence, pin input/rule/ref versions, replay cleanly, and block hard publication.

### 32.14. Exercise N — Accepted Amount

Accepted E001, E002, E008, E010 carry `1000, 2000, 8000, 10000 VND`.

**Answer N:** **4 fact keys totaling `21,000 VND`**. This is the accepted subset only, not the authoritative total across all 12 expected source events.

### 32.15. Exercise O — Counts/Sum Match Yet Keys Differ

Facts show count 4 and sum 21,000, yet E001 is missing and quarantined E009 took its place.

**Answer O:** Exact parity `FAIL`: missing E001, extra E009. Requires keyed `FULL OUTER` reconciliation rather than count/sum parity alone.

### 32.16. Exercise P — Manifest `verified=false`

12 rows were observed, yet the source manifest was unverified.

**Answer P:** Source completeness is `UNKNOWN/UNTRUSTED_EVIDENCE`, not `FINAL PASS`; require an authoritative verified manifest. Finance cannot become `READY` from observed counts alone.

### 32.17. Exercise Q — Reference Lookup Timeout

An accuracy rule’s reference call times out; the developer returns `REFERENCE_NOT_FOUND`.

**Answer Q:** Wrong. Timeouts represent `ERROR/UNKNOWN/MISSING_MEASUREMENT`, not confirmed absence in a verified reference. Stub `Found`/`NotFound`/`Unavailable` cleanly to cover every branch.

### 32.18. Exercise R — Permuting Input Order

Shuffle the 10 events without changing data or context.

**Answer R:** The `(eventId, ruleId) → (outcome, reason)` map and accepted ID set must stay identical even if list iteration order changes. Always log seeds on property-test failures.

### 32.19. Exercise S — Concurrent Inserts

Two workers both verify a business key is absent and concurrently insert facts.

**Answer S:** Enforce database unique constraints, transaction conflict handling, idempotency keys, and integration concurrency tests synced with barriers/latches. `SELECT` before `INSERT` never closes races, and in-memory fakes never verify DB isolation.

### 32.20. Exercise T — Does a Green Build Mean Data Is `READY`?

JUnit tests pass; engine produces 80 accurate checks and passes accepted fact parity; source sits at `10/12`, on-time at `9/12`, with 6 quarantined events.

**Answer T:** **Finance `BLOCK`.** JUnit proved the engine catches failures cleanly; data readiness demands verified manifests, clean hard outcomes/measurements, decisions, exact parity, and consumer policy gates. Never substitute a green build for runtime data gates.

## 33. Runbook for Building a `DATA_QUALITY` JUnit Suite

1. Lock rule contracts, grains, namespaces, applicability, and hard gates.
2. Pin source snapshots, as-of/cutoffs, verified manifests, and rule/reference/normalization versions.
3. Author **manual independent oracles**: expected IDs, per-rule outcomes/reasons, and rollup counts.
4. Model immutable Java records and inject `Clock`.
5. Write unit tests for NULL, blank, domain, amount, and temporal boundaries.
6. Test conditional applicability `UNKNOWN` and `N/A` branches.
7. Test exact-key business uniqueness per namespace.
8. Assert **one required result per `(event, rule)` pair**.
9. Enforce `Measurement` `FINAL`/`UNKNOWN`/`MISSING` invariants.
10. Assert result provenance, reason codes, and restricted evidence refs.
11. Verify rollup numerators and denominators against explicit populations.
12. Reconcile source manifests against observed partitions and cutoffs.
13. Verify exact accepted, quarantined, and pending IDs alongside all reasons.
14. Verify accepted→fact **key, timestamp, amount, and currency** parity.
15. Test consumer readiness gates independently of JUnit pass status.
16. Inject missing rules, duplicate results, and conflicting digest faults.
17. Add `@ParameterizedTest` boundaries and seeded metamorphic shuffles.
18. Add PostgreSQL SQL/Java parity, `NULL`, and UTC tests.
19. Add transaction, concurrency, and fault-injection integration suites.
20. Enforce CI tags cleanly—never silently skip mandatory integration gates.
21. Protect test evidence from PII exposure while preserving versions for replay.
22. Monitor runtime source completeness, collector health, and consumer gates post-release.

### 33.1. Final Golden Oracle Scorecard

```text
Service                 DATA_QUALITY
Source snapshot         source-W0-v1
Rule set                dq-rules-v1
As-of                   2026-12-10T10:20:00Z
Cutoff                  2026-12-10T10:15:00Z
Manifest                CLOSED, VERIFIED

Source:
  expected unique       12
  observed as-of        10
  on-time                9
  missing as-of          2
  missed cutoff          3
  as-of coverage        83.3333%
  on-time coverage      75%

Rule engine:
  required rules         8
  canonical events      10
  checks                80
  PASS                  66
  FAIL                   7
  UNKNOWN                1
  NOT_APPLICABLE         6
  unique failed events   6

Decisions:
  ACCEPTED               4 (E001,E002,E008,E010)
  QUARANTINED            6 (E003,E004,E005,
                           E006,E007,E009)
  PENDING                0

Accepted-only fact:
  exact keys             4
  total VND minor    21000
  key/value parity     PASS

Finance full-source      BLOCK
JUnit expected result:
  tests PASS when engine correctly identifies
  all the above violations and gates
```

## 34. Pitfalls to Avoid

| Pitfall | Consequence | Correct Approach |
|---|---|---|
| Asserting only no exceptions | Misses silent business errors | Assert exact outcomes and reasons |
| Computing expected from production method | Circular oracle | Literal golden fixture oracle |
| Green JUnit ⇒ data `READY` | Bypasses runtime data gates | Separate consumer readiness policy |
| Checking only total 80 results | Missing/duplicate pairs cancel out | Assert 80 exact `(event, rule)` keys |
| Checking only total FAIL count | Wrong event IDs or reasons slip | Per-event assertions |
| Counting `N/A` as `PASS` | Inflated denominator/rate | Isolate `N/A` |
| NULL status mapped to `N/A` email | Hides dependency uncertainty | Emit `UNKNOWN` |
| FAIL + UNKNOWN yet dropping UNKNOWN reason | Incomplete RCA | Retain all violation reasons |
| Treating 7 FAILs as 7 faulty events | Double-counts E009 | Count distinct failed event IDs |
| Omitting `amount=0` test | Mutant `>= 0` escapes | Boundary assertions (`-1, 0, 1`) |
| Taking observed as expected | Source appears self-100% | Verify independent manifest |
| Testing P0 only | Misses P1 source gaps | Partition-level manifest checks |
| Mixing delivery retries into business events | False duplicates | Canonical source identity layer |
| `DISTINCT` before payload-conflict check | Conceals source conflicts | Retain attempt evidence first |
| Putting amount in business key | Hides duplicate `O007` | Contract-defined business key |
| Calling `Instant.now()` per rule | Flaky / drifting as-of | Inject `Clock.fixed` once |
| Using `Thread.sleep` for synchronization | Flaky race tests | Fixed clocks and explicit barriers |
| Comparing timestamp strings | Timezone/offset ordering errors | Typed `Instant` comparisons |
| Omitting exact cutoff boundary | Off-by-one `>` vs `>=` | `±1ns` parameterized boundary tests |
| SQL `NOT IN` over NULLs | E006 status silently skipped | `IS NULL OR NOT IN` |
| Relying on H2/SQLite for all DB semantics | Diverges from PostgreSQL behavior | Run real PostgreSQL integration |
| Checking fact count alone | Key/value swaps pass parity | Exact `FULL OUTER` key/value parity |
| Accepting rows missing required rules | Silent rule bypass | Fail closed to `PENDING` |
| `PASS + MISSING_MEASUREMENT` | Fake-green verdicts | Constructor invariant guards |
| Mapping reference timeouts to `NOT_FOUND` | Misdirected RCA | `UNKNOWN/ERROR` |
| Treating fake stores as concurrency proof | DB races survive in prod | Constraint/transaction tests |
| Shared mutable fixtures | Test execution order dependence | Clean immutable per-test setup |
| Unseeded random shuffles | Unreproducible property failures | Log fixed random seeds |
| Skipping integration suites while passing CI | Unchecked storage contracts | Fail CI if required gates skip |
| Logging raw customer IDs/emails | PII leak in CI artifacts | Restricted opaque evidence refs |
| Mutating FAIL to PASS on waiver | Loses historical audit trail | Track separate approved waivers |
| Updating rule version without updating oracle | Semantic drift | Pin versioned fixtures |
| Declaring full-source READY on subset parity | Source gaps remain unaddressed | Combine manifest + hard quality gates |

## 35. Conclusion

**Testing rules and executors with JUnit** must prove not only that single predicates hold, but that the entire pipeline **runs every mandatory rule, returns typed outcomes/reasons, preserves context/evidence, computes accurate denominators, classifies records safely, and reconciles materialized facts**. With JUnit Jupiter 5 and Java 17, enforce **independent oracles**, `@ParameterizedTest` boundaries, `Clock.fixed` determinism, negative/fault-injection cases for missing/unknown states, and PostgreSQL integration suites for storage contracts that mocks cannot replicate.

The fixture holds **12 expected source events with 10 observed by as-of and 9 by cutoff**. Running 8 rules across 10 events produces **80 observations: 66 PASS, 7 FAIL, 1 UNKNOWN, 6 NOT_APPLICABLE**, quarantining six distinct events while four accepted facts sum to **21,000 VND** with exact parity PASS. **JUnit passes because the engine faithfully reports every violation and gate, while Finance remains BLOCKED due to incomplete sources and critical quality failures.**

A solid test suite **never turns bad data green**; instead it ensures systems identify, prove, isolate, and report defects faithfully so consumers rely on data only when every required quality gate truly passes.
