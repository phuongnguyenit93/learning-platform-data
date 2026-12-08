# Coordinating Check Layers Instead of Relying on One Tool

A Java project can be impeccably formatted, have zero Checkstyle warnings, and compile cleanly yet still grant free shipping wrongly at the exact 500,000 VND threshold. Another project has hundreds of green unit tests yet creates duplicate orders when two requests with the same ID arrive concurrently. A system passing integration tests can still run slow, exhaust memory, or leak secrets in production.

None of the tools in those examples necessarily malfunctioned. Each tool only inspects **one slice** of code quality. In the **Automated Checks** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is learning how to **coordinate checking layers with distinct scopes**—from coding conventions to correctness, integration, operations, and security—so Java code stays reliable, understandable, and easy to change.

Key principle: **one checking layer reporting green is useful evidence within its scope, not a certification that the whole system is right**.

## 1. "Checking layers" are evidence layers, not architectural folders

In this lesson, a *checking layer* does not mean `controller`, `service`, or `repository` packages. It means a group of verification techniques answering a specific class of question:

| Checking layer | Question it helps answer | Example tools or techniques | What it does not prove on its own |
| --- | --- | --- | --- |
| **Formatting and conventions** | Does code follow agreed layout and naming conventions? | Formatter, Spotless, Checkstyle | Business formulas are right |
| **Compilation and type checking** | Is code syntactically valid, type-correct per Java rules, and buildable? | `javac` via Maven/Gradle | Runtime results are right for all inputs |
| **Static analysis** | Are there suspicious code patterns or analyzable rule violations? | PMD, SpotBugs, Error Prone, and tailored rules | All logic bugs or runtime interactions |
| **Unit tests** | Does one unit satisfy its contract on tested inputs? | JUnit 5, AssertJ, or other assertion libraries | Real DBs, networks, and service contracts work |
| **Integration tests** | Do connected components, storage, and transactions interact properly? | Tests against real DBs, brokers, or adapters in test env | Every user journey or all production loads |
| **Contract tests** | Do API providers and consumers share the same schema, errors, and versions? | OpenAPI/schema checks, consumer-driven contracts | Business correctness across all states |
| **End-to-end tests** | Do critical user journeys traverse components and finish rightly? | Cross-system API/business flow tests | All rare branches or internal root causes |
| **Non-functional tests** | Under load, faults, or contention, does the system hold committed limits? | Load tests, concurrency tests, failure injection | Safety under untested conditions |
| **Security & supply-chain checks** | Are secrets exposed, known risky dependencies present, or configs unsafe? | Secret scanning, dependency scanning, config checks | Zero novel vulnerabilities or business authorization bugs |

This is not a mandate to install **one separate tool per row**. One tool can span multiple categories, while one category may need several checks. What matters is **no critical question goes unasked**, and each layer's results are read within their exact scope.

### 1.1. Why must layers complement one another?

Suppose a program contains:

```java
if (amountDueVnd > FREE_SHIPPING_THRESHOLD_VND) {
    shippingFeeVnd = 0L;
}
```

If the confirmed policy is **"from 500,000 VND and up,"** using `>` fails at the boundary. A formatter can lay it out neatly, the compiler accepts its syntax, static rules cannot know business requirements, and tests using only 600,000 VND orders will pass.

A test designed **from requirements** with `amountDueVnd == 500_000L` is positioned to catch the bug. Conversely, that test is insufficient to tell whether discount data retrieved from the database maps accurately.

### 1.2. Many similar tools do not guarantee complementary evidence

Running two different formatters on the same codebase can produce oscillating diffs because their conventions conflict. Running five similarly configured static analyzers can emit thousands of duplicate warnings without ever catching a post-commit timeout bug.

A better way to select checks is asking:

1. **Which concrete risk needs prevention or detection?**
2. **What evidence already exists and what is missing?**
3. **Does a new tool check a different failure mode?**
4. **Is execution and warning-triage cost proportionate?**
5. **Who owns acting when the check fails?**

Diversity of **detection capability** matters far more than the number of tool logos on a project page.

## 2. Three-tier feedback model: fast, integration, and system

Checking layers can be organized by when they deliver feedback:

```mermaid
flowchart TD
    A["Code change"] --> B["Local: formatter / compile / unit tests"]
    B --> C["Pull request: style / static analysis / unit tests"]
    C --> D["PR or dedicated CI: integration / contract"]
    D --> E["Pre-release: E2E / performance / risk checks"]
    E --> F["Deploy and observe: health / metrics / logs"]
    F --> G["Detect real-world issues"]
    G --> H["Update specs, tests, and improvements"]
    H --> A
```

**Fast loops** help authors catch issues in small scope: formatting, compilation, relevant unit tests. **Integration loops** verify boundaries such as databases, brokers, HTTP, schemas, and transactions. **System loops** verify key journeys, load, failure handling, and live observability.

The diagram does not require strictly sequential execution. Much work can run in parallel; ordering depends on cost and reliability. Just never equate **fast checks** with **complete checks**.

### 2.1. Example execution-location matrix

| Check type | Developer machine | Every pull request | Scheduled or pre-release |
| --- | --- | --- | --- |
| Format/style | Run frequently, auto-fix assisted | Mandatory check without auto-editing files | Only when tool/config changes |
| Compile/unit tests | Run on edited scope | Mandatory on affected modules | Optionally run full suite |
| Static analysis | Fast rules where helpful | Mandatory agreed rule set | Deep scans on schedule if slow |
| Integration/contract | Run on demand in controlled env | Run when CI infra permits | Expand across configurations/versions |
| E2E | Selected *smoke* flows | Selected critical, stable flows | Full suite per release strategy |
| Load/fault/concurrency | Unit invariant tests where apt | Small checks on risky edits | Controlled load and failure injection |
| Dependency/secret scan | Quick check when changing deps | Block confirmed policy risks | Re-scan when new risk intel arrives |

This table is a **suggested organization**, not a rigid standard. Safety-critical systems, payments, or core infrastructure edits may demand deeper layers before every merge.

## 3. End-to-end example: shipping quote

Suppose a quoting API has confirmed rules:

- Merchandise subtotal and discount amount are non-negative integers in VND.
- Discount never exceeds merchandise subtotal.
- Amount due equals merchandise subtotal minus discount.
- Express delivery always costs 30,000 VND.
- Standard delivery is free for members when **amount due is 500,000 VND or more**, inclusive of the exact threshold.
- All other standard deliveries cost 15,000 VND.
- Total charge equals amount due plus shipping fee, without silent `long` overflow.

This lesson omits taxes, remote areas, and multi-currency handling. Stating scope keeps tests from assuming unconfirmed policies.

### 3.1. Java 17 code under inspection

File `ShippingQuotePolicy.java`:

```java
package com.example.quality;

import java.util.Objects;

public final class ShippingQuotePolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 15_000L;
    private static final long EXPRESS_FEE_VND = 30_000L;

    public enum DeliverySpeed {
        STANDARD, EXPRESS
    }

    public record Request(
            long merchandiseSubtotalVnd,
            long discountAmountVnd,
            boolean member,
            DeliverySpeed speed) {}

    public record Quote(
            long amountDueVnd,
            long shippingFeeVnd,
            long totalChargeVnd) {}

    private ShippingQuotePolicy() {}

    public static Quote quote(Request request) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(request.speed(), "speed");

        if (request.merchandiseSubtotalVnd() < 0
                || request.discountAmountVnd() < 0
                || request.discountAmountVnd()
                > request.merchandiseSubtotalVnd()) {
            throw new IllegalArgumentException("invalid amounts");
        }

        long amountDueVnd = request.merchandiseSubtotalVnd()
                - request.discountAmountVnd();

        long shippingFeeVnd;
        if (request.speed() == DeliverySpeed.EXPRESS) {
            shippingFeeVnd = EXPRESS_FEE_VND;
        } else if (request.member()
                && amountDueVnd >= FREE_THRESHOLD_VND) {
            shippingFeeVnd = 0L;
        } else {
            shippingFeeVnd = STANDARD_FEE_VND;
        }

        long totalChargeVnd =
                Math.addExact(amountDueVnd, shippingFeeVnd);

        return new Quote(
                amountDueVnd, shippingFeeVnd, totalChargeVnd);
    }
}
```

Within this modeled scope, the class performs no I/O and holds no shared mutable state, allowing independent unit testing. Different checking layers ask distinct questions of **this exact code**:

| Checking question | Example evidence |
| --- | --- |
| Does code compile on the target JDK? | Clean compilation |
| Do type names, whitespace, and imports conform? | Formatter/style check passes |
| Are there `null` paths or arithmetic errors to review? | Static analysis and contract review |
| Is the 500,000 threshold inclusive? | Unit tests at 499,999, 500,000, and 500,001 |
| Does express shipping override member perks? | Condition-combination unit tests |
| Does the HTTP layer pass the right delivery speed? | Request-mapping contract/integration tests |
| When persisted, are units and totals consistent? | Integration tests with real schema and data |
| Under load, does the API exceed response targets? | Load tests per workload and agreed thresholds |

### 3.2. Unit tests protect rules invisible to formatters

File `ShippingQuotePolicyTest.java`, same package, using JUnit 5:

```java
package com.example.quality;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingQuotePolicyTest {
    @ParameterizedTest
    @CsvSource({
        "STANDARD, true, 499999, 0, 15000",
        "STANDARD, true, 500000, 0,     0",
        "STANDARD, true, 500001, 0,     0",
        "STANDARD, false, 600000, 0, 15000",
        "EXPRESS, true, 600000, 0,  30000",
        "STANDARD, true, 600000, 100000, 0",
        "STANDARD, true, 600000, 100001, 15000"
    })
    void shippingFeeFollowsConfirmedRules(
            ShippingQuotePolicy.DeliverySpeed speed,
            boolean member,
            long subtotalVnd,
            long discountVnd,
            long expectedFeeVnd) {

        var request = new ShippingQuotePolicy.Request(
                subtotalVnd, discountVnd, member, speed);
        var result = ShippingQuotePolicy.quote(request);

        long expectedAmountDueVnd = subtotalVnd - discountVnd;
        assertEquals(expectedAmountDueVnd, result.amountDueVnd());
        assertEquals(expectedFeeVnd, result.shippingFeeVnd());
        assertEquals(expectedAmountDueVnd + expectedFeeVnd,
                result.totalChargeVnd());
    }

    @Test
    void rejectsDiscountGreaterThanSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingQuotePolicy.quote(
                        new ShippingQuotePolicy.Request(
                                100_000L, 100_001L, true,
                                ShippingQuotePolicy.DeliverySpeed.STANDARD)));
    }

    @Test
    void rejectsUnknownDeliverySpeed() {
        assertThrows(NullPointerException.class,
                () -> ShippingQuotePolicy.quote(
                        new ShippingQuotePolicy.Request(
                                100_000L, 0L, true, null)));
    }

    @Test
    void rejectsOverflowInsteadOfReturningWrongCharge() {
        assertThrows(ArithmeticException.class,
                () -> ShippingQuotePolicy.quote(
                        new ShippingQuotePolicy.Request(
                                Long.MAX_VALUE, 0L, false,
                                ShippingQuotePolicy.DeliverySpeed.EXPRESS)));
    }
}
```

Cases in `@CsvSource` derive from **confirmed rules**, not by copying outputs from production code as the oracle. Exact-threshold cases catch accidental edits from `>=` to `>`, even though formatters, compilers, and static rules stay green.

In the test, adding values to compute `expected` uses only small numbers safe from `long` overflow. Overflow is tested separately expecting `ArithmeticException`. This prevents writing a test whose expected computation overflows identically to buggy code under test.

### 3.3. What do static analysis and review add?

An analyzer can spot **potential bug patterns** such as `null` dereferences, unclosed resources, or API misuse. It may also emit warnings needing inspection that turn out safe in context.

For `ShippingQuotePolicy`, never conclude "all bugs checked" just from zero warnings. You still need:

- Invalid-input tests verifying error contracts.
- Tests at exact thresholds, delivery speeds, and discounts.
- Review confirming integer VND matches API boundary formats.
- Checking where the live app builds `Request` to avoid swapping **pre-** and **post-**voucher amounts.

**Analysis granularity** and **test level** may inspect the same code, yet answer different questions. Combined, they provide far stronger assurance than any single layer alone.

## 4. Same feature, yet bugs can surface at other boundaries

Suppose endpoint `POST /quotes` accepts JSON, converts it into `Request`, runs `ShippingQuotePolicy.quote(...)`, and returns JSON.

```mermaid
flowchart LR
    C["Client"] --> H["HTTP / JSON adapter"]
    H --> P["ShippingQuotePolicy"]
    H --> D["Database / pricing source"]
    P --> H
    H --> C
    E["Unit test"] -.-> P
    K["Contract test"] -.-> H
    I["Integration test"] -.-> D
    X["End-to-end test"] -.-> C
```

Even when `ShippingQuotePolicy` is right, other failures can occur:

| Failure scenario | Appropriate checking layer | Why `quote` unit tests are insufficient |
| --- | --- | --- |
| JSON sends `"EXPRESS"` yet adapter maps wrongly to `STANDARD` | Request-mapping contract/integration test | Unit tests receive a valid enum, bypassing JSON |
| SQL stores money in different units than Java | Data and schema integration test | Unit tests do not touch the database |
| Two requests with the same ID create duplicate quotes/orders | DB constraint and concurrency/idempotency check | Pure calculation creates no records |
| Serialization bug omits `totalChargeVnd` | Response JSON contract test | Unit tests only read Java records |
| HTTP timeout occurs after creating order | Failure/integration/E2E state and retry test | Does not simulate network or commits |
| p99 latency spikes under high DB load | Load test + metrics | One fast unit call cannot prove full-flow speed |
| Caller lacks permission to access quote | Authorization tests, security review | `quote` has no user identity context |

Remember that **the layer detecting a bug** is not necessarily where the **root cause** sits. An E2E test may reveal a wrong outcome caused by adapter mapping; fixing belongs in the adapter, paired with lower-tier tests to catch it earlier next time.

### 4.1. Integration tests must exercise the real properties under test

Suppose an inventory reservation service uses a database. When two requests race for the last slot, two separate steps like "`SELECT remaining`, then `UPDATE`" can suffer a race condition without proper atomicity.

A conceptual SQL design:

```sql
-- Inside an appropriate transaction per DBMS:
UPDATE course_capacity
SET remaining = remaining - 1
WHERE course_id = :courseId
  AND remaining > 0;

-- Proceed to create enrollment ONLY IF exactly 1 row updated.
-- If enrollment creation fails: roll back in the same transaction.
-- Enforce UNIQUE(course_id, student_id)
-- to prevent duplicate enrollments.
```

Unit tests with a fake repository confirm `Service` calls `reserve` per policy. Only **integration tests against a real database or sufficiently faithful engine** verify transactions, constraints, races, and driver error mapping. The SQL snippet alone is not a complete implementation: transaction boundaries, isolation levels, affected-row checks, duplicate errors, and rollback paths are also required.

### 4.2. Contract tests verify promises at the boundary

Example published quote response JSON:

```json
{
  "amountDueVnd": 500000,
  "shippingFeeVnd": 0,
  "totalChargeVnd": 500000
}
```

When clients rely on these exact three fields with agreed names and units, **field names belong to the contract**. Refactoring internal Java variables rarely breaks contract tests; renaming `totalChargeVnd` to `total` in the API breaks clients even though math didn't change.

A contract test should verify data types, field names, required fields, error codes, and compatibility. It **does not automatically prove** free-shipping rules work at every threshold; business tests remain necessary.

## 5. Organizing checking layers in Gradle and CI

The commands below are **organizational samples**, not claims that any repository already includes these plugins or tasks. Configure and verify compatible versions before adopting.

### 5.1. Give each command a clear responsibility

```bash
# If Spotless is installed: confirm formatting complies.
./gradlew spotlessCheck

# If Checkstyle is installed: enforce enabled conventions.
./gradlew checkstyleMain checkstyleTest

# Compile and run unit tests per current build config.
./gradlew test

# If a dedicated integrationTest task is defined:
./gradlew integrationTest

# Run default verification checks wired into Gradle:
./gradlew check
```

On Windows, use `gradlew.bat` accordingly. `integrationTest` **is not built into every project by default**; it runs only when the build defines that test suite or task. `check` runs whatever tasks are wired in Gradle config—it does not automatically cover E2E, dependency scanning, load tests, or all integration tests.

### 5.2. A pipeline can run cheap steps early and parallel independent steps

Pseudo-pipeline grouping example, **not syntax for a specific CI provider**:

```text
Pull request
  ├─ Fast checks:
  │    format-check
  │    style-check
  │    compile
  │    unit-tests
  │
  ├─ Integration checks:
  │    database-migrations
  │    database-integration-tests
  │    api-contract-tests
  │
  ├─ Risk checks:
  │    dependency/secret scan
  │    architecture boundaries
  │
  └─ Review gate:
       mandatory steps pass
       no unresolved blocking warnings
       human reviewer confirms business logic and risks

Pre-release or scheduled:
  ├─ end-to-end critical journeys
  ├─ load / soak / fault injection
  └─ deployment environment configuration checks
```

A sound policy specifies **which jobs block merges versus merely warn**, how flaky tests are handled, and who may approve exceptions. A 20-step pipeline where 10 steps are routinely bypassed creates false security.

### 5.3. Never let CI silently edit source and pass

In CI, run formatters in **check** mode. If CI auto-formats without committing reviewed changes, the repository still keeps non-compliant source while jobs report success. Developers run `apply` locally; PRs carry formatting diffs explicitly for review.

Likewise, if an analyzer generates reports yet CI always exits zero despite high-severity violations, treat that as **advisory alerting**, not a **quality gate**.

## 6. Choosing checking layers from a risk table

Instead of starting with "which tools should we install?", start with which failures the product cannot tolerate:

| Risk | Contract to protect | Primary evidence | Supporting check layers |
| --- | --- | --- | --- |
| Threshold edit breaks quote calculation | Exact boundaries and customer tiers | Decision-table unit tests | Business rule review |
| Connection leaks when DB errors occur | Connections return to pool | Integration tests, fault injection | Static analysis and `try-with-resources` review |
| Duplicate payment processing | One `requestId` never charges twice | Integration/concurrency/idempotency tests | Schema constraints, observability |
| Schema change breaks clients | Public fields and errors stay compatible | Provider/consumer contract tests | Versioning review |
| Divergent code styles per author | Formatting and names match conventions | Formatter/linter gate | Domain naming review |
| Change spikes p99 latency | Defined SLO holds | Load tests under matching workload | Profiling, metrics |
| Dependency carries disclosed risk | Do not ship dependencies breaching risk policy | Dependency scan and triage | Upgrade compatibility review |
| Broken authorization logic | No unauthorized data reads or writes | Negative authorization tests | Threat modeling, security review |

One risk may demand **multiple pieces of evidence**. Preventing duplicate charges requires idempotency-key contracts, atomic storage constraints, concurrency tests, and timeout reconciliation. No single "scan all" command covers everything.

### 6.1. Distinguish machine-detectable bugs from specification gaps

If business requirements merely say "free shipping on large orders," no tool knows what "large" means or whether it applies before or after vouchers. Writing unit tests against an ambiguous spec only hardens a potentially wrong guess.

Proper sequence:

1. Confirm rules and edge cases with stakeholders.
2. Write testable acceptance criteria.
3. Select matching tests and contracts.
4. Run them alongside required compilation, formatting, and analysis.
5. Inspect ripple effects across other boundaries.

**Test oracle quality**—the basis for determining expected truth—matters just as much as test count.

## 7. When tools contradict or all report green

### 7.1. One tool warns while tests pass

Suppose a static analyzer suspects an `InputStream` goes unclosed, yet file-reading unit tests pass. Do not silence the alert solely because tests are green: tests may verify content without observing stream lifecycles.

Better steps:

- Clarify who owns the resource and when it must close.
- Check whether the warning reflects a real code path.
- Add tests confirming resource closure on both normal and error paths.
- Fix with `try-with-resources` where apt, or document a scoped, justified suppression if false.

Conversely, if analyzers are silent while the 500,000-threshold unit test fails, prioritize fixing behavior because the contract is broken.

### 7.2. All tools are green yet the product still breaks

This happens when:

- Specs are wrong or vague, and all tests share the flawed assumption.
- Tests use overly simple fixtures lacking edge cases.
- Fake repositories omit real transactions/constraints.
- Contract tests check schemas without checking value semantics.
- E2E tests skip rare failure branches.
- Under load or concurrency, thread interleavings expose bugs absent sequentially.
- Production configuration differs from test environments.

Read green results as **"executed checks found no violations within tested scope,"** never "the software has zero remaining bugs."

### 7.3. E2E failures do not pinpoint root causes on their own

E2E tests exercise cross-system journeys. On failure, decompose: request/response, business logic, DB, inter-service communication, timeouts, and config.

A strong improvement pattern is **fixing at the source**, then adding the lowest-tier test that reliably catches that class of failure. For example, an E2E failure caused by mis-mapped `deliverySpeed` means fixing the adapter, adding adapter contract/integration tests, and keeping an E2E test for the core journey.

## 8. Avoiding three traps: duplication, alert fatigue, and flaky tests

### 8.1. Duplicated cost without new evidence

You do not need hundreds of E2E tests checking the exact same calculation if unit tests cover branches thoroughly and a few E2E tests confirm integration wiring. Nor should you delete all E2E tests merely because unit tests are green.

**The test pyramid** is a balancing model: abundant fast, stable unit tests; selective integration and end-to-end checks. Exact ratios vary by product, risk, and cost—no universal percentage fits every team.

### 8.2. Alert overload causing teams to tune out

Analyzers can emit floods of irrelevant alerts. Address this by:

- Picking rules by risk and real signal value.
- Separating merge blockers from review warnings.
- Using baselines so legacy debt does not obscure new issues.
- Requiring rationale and scope for suppressions.
- Tracking high-FP rules for tuning.
- Avoiding massive formatting edits inside business-fix PRs.

The goal is not "0 alerts at any cost," but **every remaining alert is understood and handled per policy**.

### 8.3. Flaky tests erode trust in pipelines

Tests tied to `Thread.sleep(...)`, wall-clock time, shared mutable state, or external services flip unpredictably between green and red. Never dismiss every failure as "just flaky."

Improvements:

- Inject `Clock` when time is an input.
- Use latches/barriers or observable conditions for concurrency tests.
- Isolate data, resources, and configuration between tests.
- Enforce bounded timeouts and cleanup in `finally`.
- Preserve traces for intermittent failures and diagnose root causes.
- If temporarily quarantining a test, assign an owner and restoration criteria.

**Auto-retrying tests until green** can mask real race bugs. Diagnostic retries differ from merge-approval rules.

## 9. Coverage, analysis scores, and test counts must be read accurately

Metrics help observe check quality, yet cannot replace specifications and reasoning:

| Metric | What it reveals | What it cannot establish |
| --- | --- | --- |
| Line/branch coverage | How many lines/branches executed in tests | Assertions are right or edge cases complete |
| Mutation score | How many synthetic code edits tests caught within tool scope | All real bugs will be caught |
| Test count | How many cases ran | Independence, value, or oracle quality |
| Static analysis warnings | How many suspicious patterns current rules matched | Zero warnings mean zero bugs |
| Cyclomatic complexity | Independent control paths per tool formula | High score guarantees wrong code |
| E2E pass rate | Share of executed scenarios passing under test conditions | All business paths and environments are right |
| Pipeline duration | Automated feedback latency | Fast pipeline implies thorough checks |

For example, `100% line coverage` on `if (amount > 500_000)` is achievable using only 400,000 and 600,000. If specs say "500,000 and up," the missing boundary check is a logic gap invisible to line coverage.

Similarly, mutation testing helps spot weak assertions, yet requires sensible operator config, equivalent-mutant handling, and compute budgets. Never treat one single score as an absolute quality standard.

## 10. Building a triage workflow when a checking layer fails

A useful pipeline does more than turn red; it guides developers from evidence to decision.

```mermaid
flowchart TD
    A["A checking layer fails"] --> B{"Reproduces deterministically?"}
    B -- "Yes" --> C["Read rule/test and affected contract"]
    B -- "Unclear" --> D["Gather logs, seed, environment, schedule"]
    D --> C
    C --> E{"Bug in implementation or flaw in check?"}
    E -- "Implementation bug" --> F["Fix at right boundary + regression test"]
    E -- "Wrong spec/test" --> G["Confirm requirement, update oracle"]
    E -- "Inapplicable warning" --> H["Record justified exception"]
    F --> I["Re-run related layers"]
    G --> I
    H --> I
    I --> J["Review missing scope and impact"]
```

**The goal of triage** is uncovering real risks and strengthening evidence, not merely turning CI badges green. For instance, if Checkstyle flags a non-conforming name, internal identifiers can be renamed; if it is a public API field bound by compatibility, consider versioning or adapters instead of breaking clients.

### 10.1. Sample check-results summary in a pull request

```text
Change: fix free-shipping threshold
Contract: STANDARD member, amountDueVnd >= 500000
          yields shippingFeeVnd = 0

Local:
  formatter-check: PASS
  compile: PASS
  unit tests: PASS (below/at/above threshold cases)

CI:
  style/static analysis: PASS under current rules
  API contract: PASS (fields and types unchanged)
  database integration: NOT APPLICABLE (change touches no persistence)
  E2E critical quote: PASS

Limits:
  Load behavior not re-tested as I/O paths are unchanged;
  existing performance monitors stay active and revisit if scope grows.
```

This is a **reporting template**, not live output from running a project. Real reports should include commit ID, tool versions, config, timestamps, and links to logs/test reports. `NOT APPLICABLE` must include a **reason**, never serving to skip an unaddressed risk.

## 11. Workflow to choose checking layers for a new feature

A decision sequence before writing code:

1. **Lock down contracts:** inputs, outputs, error cases, invariants, compatibility, and non-functional requirements.
2. **Analyze risks:** what can fail across data, concurrency, infrastructure, security, and operations?
3. **Pick the cheapest meaningful evidence:** unit tests for pure rules, integration for DB, contract for APIs, E2E for journeys.
4. **Add repeatable automated checks:** formatters, linters, compilation, and suitable static analysis rules.
5. **Set risk-based quality gates:** define mandatory PR checks alongside scheduled/pre-release deeper checks.
6. **Ensure reproducibility:** pin tool versions, test data, config, and environments as needed.
7. **Review gaps:** what bugs escape current layers? Is post-release observability needed?
8. **Feed real bugs back:** turn production defects into rules, edge-case tests, or clarified contracts to prevent recurrence.

You do not need every tool on day one. **Grow check depth by risk** while keeping pipelines understandable and stable, rather than installing a long list nobody owns.

## 12. Common misconceptions

| Misconception | Why it falls short | Better perspective |
| --- | --- | --- |
| "Zero linter warnings means code is right." | Linters only know configured rules | Test behavior and verify specs |
| "Green unit tests mean DB is safe." | Fakes do not replicate transactions, constraints, or races | Integration and concurrency tests |
| "E2E tests cover everything." | Expensive, fewer scenarios, poor at edge cases | Combine unit/contract/integration |
| "100% coverage guarantees zero bugs." | Every line can execute without checking true semantics | Strong oracles, edge inputs, invariants |
| "Adding more analyzers raises quality." | Overlapping rules and noisy alerts | Select by risk and detection scope |
| "Green CI means QA'd for all environments." | CI checks specific config, data, and workload | State limits and test target environments |
| "Just retry flaky tests until green." | Masks races, timing bugs, and resource issues | Diagnose root cause, control environment |
| "Only check before merge." | Dependency and config risks emerge later | Pair periodic scans with observability |
| "A bug caught by E2E only needs another E2E test." | Similar bugs fail faster and cheaper at lower tiers | Add regression tests at the right boundary |
| "Having a `check` task means all checks ran." | Gradle `check` runs only wired tasks | Inspect actual pipeline and reports |

## 13. Practice exercise

**Scenario:** a course enrollment system exposes `POST /enrollments`. Confirmed rules: each class holds at most 30 students; a student holds at most one active enrollment per class; on success, persist the record and emit `EnrollmentCreated`; when full, create no new enrollment. Multiple app instances share one database and message broker.

Current pipeline includes formatting, Checkstyle, and 20 unit tests using a fake repository. All pass, yet two production bugs happened: two students claimed the final slot concurrently, and confirmation emails sent twice when the broker redelivered an event.

Tasks:

1. **Build a risk matrix:** across capacity, duplicate enrollment, event handling, API compatibility, and performance, identify which checking layer catches each bug.
2. **Design unit tests:** pick three boundary or rejection cases; explain why a fake repository cannot prove capacity holds under contention.
3. **Design integration tests:** describe two concurrent requests racing for the 30th slot, required constraints and transactions, and DB state to assert afterward.
4. **Design contract tests:** specify response schemas for success/full, error codes, and fields clients may rely on.
5. **Design failure tests:** broker redelivers `EnrollmentCreated` with the same ID; verify notification side effects do not duplicate against contract.
6. **Propose quality gates:** which steps run on every PR versus periodically; how to handle concurrency tests if flaky?
7. **Assess evidence:** if all steps above pass, which risks still require live production monitoring?

**Self-check guide:** formatting and Checkstyle unify conventions rather than checking capacity. Unit tests verify rules without proving real DB transactions. The 30-seat cap requires conditional writes/constraints and storage-level concurrency tests. Event consumers need ID-based deduplication if contracts forbid duplicate emails; counting `send()` calls in a unit test proves nothing about broker redelivery. Contract tests protect API payloads; E2E covers core journeys; monitoring catches risks beyond test scope.

## 14. Key takeaways

- **Each checking layer has a bounded detection scope.** Passing one layer does not prove passing all.
- **Combine distinct evidence:** formatting, compilation, static analysis, unit, integration, contract, E2E, and non-functional checks.
- **Start from risks and contracts**, not tool lists; ensure accurate oracles and meaningful boundaries.
- **Balance fast feedback with selective deep checks**, keeping CI both trustworthy and practical for the team.
- **Read metrics in scope:** coverage, mutation score, and alert counts do not substitute for actual correctness.
- **Use real bugs to strengthen missing layers**, instead of merely rerunning to green or adding redundant tools.

Code quality is not produced by a "magic tool." It comes from a chain of grounded decisions: **defining what must hold, selecting appropriate independent observations, automating repeatable checks, and honestly reviewing remaining evidence gaps**. When checking layers support one another, teams modify code backed by verified contracts and evidence rather than a single green checkmark.
