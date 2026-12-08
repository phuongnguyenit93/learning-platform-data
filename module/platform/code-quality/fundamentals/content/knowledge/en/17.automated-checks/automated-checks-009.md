# False Positives, False Negatives, and Analysis Assumptions

An automated checking tool can catch a dangerous statement in seconds, yet it can also warn about safe code or miss a bug that only appears in production. If a team treats every warning as a guaranteed bug, review time is wasted and developers start turning rules off. If a team treats a "green" report as absolute proof that code is bug-free, critical risks may go untested.

This lesson belongs to the **Automated Checks** chapter of **CODE_QUALITY_FUNDAMENTALS**. Per the module's goal, automated checks should help make source code **reliable, understandable, and easy to change**. The focus here is distinguishing **false positives**, **false negatives**, and **analysis limits and assumptions**, then using evidence to handle results consistently.

## 1. Which question is the tool answering?

Before judging results, understand the type of check being used.

| Check category | Information tool can observe | Example findings | What it does not prove on its own |
| --- | --- | --- | --- |
| **Formatter / style checker** | Text, syntax, or code layout per rules | Wrong indentation, non-conforming names | Algorithm and business logic are right |
| **Static analysis** | Source/bytecode, types, data flow, preset rules | Possible null dereference, potentially unclosed resource | Every runtime path, config, and real input is safe |
| **SAST** | Security-related structures and data flows | Untrusted input may reach sensitive operations | A warning is definitely exploitable in production |
| **Architecture check** | Class/package/module dependencies in scanned scope | Package cycles, forbidden dependency direction | Business boundaries are always sensible |
| **Unit / integration tests** | Execution behavior with chosen inputs and environment | Wrong threshold result, error connecting to mock DB | Every input and every state has been tried |
| **Coverage** | Code/branches executed per measurement method | Lines not executed by tests | Executed lines produced right outputs |
| **Performance test / benchmark** | Time and resources under defined workload | Higher p95, large allocations | Identical results across all machines and loads |

A formatter can reliably identify layout violations against its configuration. By contrast, a SAST tool analyzing complex execution paths must **approximate** program behavior. Thus, "right or wrong" must be evaluated **against the specific goal, scope, and rule**, not the tool's brand name.

A warning such as "possible null dereference" means the tool sees a **possibility** under its model; it does not necessarily confirm a given execution will throw `NullPointerException`.

## 2. What are false positives and false negatives?

Using these two terms accurately requires defining **ground truth** and **rule scope**.

- **Positive:** the tool flags a code snippet or behavior as violating the rule under evaluation.
- **Negative:** the tool does not flag it.
- **False positive (FP):** the tool warns, yet after verification there is sufficient ground that **the violation condition the rule seeks does not exist** in that case.
- **False negative (FN):** a violation condition **exists and falls within the scope the tool is expected to detect**, yet the tool does not warn.

For example, suppose a rule seeks untrusted inputs concatenated into **SQL syntax**, yet in the actual code column names are picked from a fixed server-side allowlist while user data is bound via parameters. If the tool still claims user data enters SQL syntax, the finding may be an FP **after verifying the full path**.

Conversely, if code has a genuine object-level authorization bug while the active scanner only checks dangerous SQL APIs and does not support permission-logic checks, that is a **scope gap**, not necessarily an FN of the *SQL rule*. Naming this accurately helps the team add the right check type instead of demanding one rule do work outside its design.

### 2.1. Result matrix

| Actual state within evaluated scope | Tool warns | Tool does not warn |
| --- | --- | --- |
| Violation exists per rule | **TP — True Positive** | **FN — False Negative** |
| No violation exists per rule | **FP — False Positive** | **TN — True Negative** |

Suppose during review you find a warning "cannot be exploited in the current environment." **Do not rush to label it FP.** The rule may accurately flag a dangerous code pattern while external controls lower exploitability. In that case, the finding can still be true regarding the **code pattern**, while **deployment risk** is lower. Those are two separate conclusions.

Similarly, "no evidence of bug" does not mean "proven bug-free." Until verified, use **needs investigation / inconclusive** rather than forcing a finding into FP or TP.

### 2.2. Precision and detection capability

On a suitably verified labeled dataset, common metrics are:

- **Precision:** `TP / (TP + FP)` — of all warnings emitted, how many are valid.
- **Recall / sensitivity:** `TP / (TP + FN)` — of all real in-scope violations, how many the tool caught.
- **False positive rate:** `FP / (FP + TN)` — of all truly non-violating cases, how many were falsely flagged.
- **False negative rate:** `FN / (TP + FN)` — of all real violations, how many were missed.

**Hypothetical** example: in a set of 1,000 cases verified under the same rule, there are 20 true violations; the tool catches 15, misses 5, and falsely flags 49 clean cases. Then:

| Metric | Illustrative value |
| --- | ---: |
| TP | 15 |
| FN | 5 |
| FP | 49 |
| TN | 931 |
| Precision | `15 / 64 ≈ 23.4%` |
| Recall | `15 / 20 = 75%` |
| False positive rate | `49 / 980 = 5%` |

Even with a 5% false positive rate across safe cases, true positives can remain a small fraction of alerts when **real violations are rare**. That is one reason not to evaluate tools solely by alert counts or FP rates without denominators.

**Practical limit:** in a normal repository, teams mostly review **emitted warnings**. Without knowing missed defects, you cannot deduce recall or false negative rates from alert counts alone. Assessing missed issues requires labeled benchmarks, complementary tests, independent reviews, or real defect data.

## 3. Why must tools rely on assumptions?

Modern programs invoke libraries, run multiple threads, use reflection, query databases, read runtime config, and talk to external systems. To analyze within acceptable time, tools rely on **simplified models**.

Common assumptions or limits:

| Assumption / limit | What the tool can do | Related risk |
| --- | --- | --- |
| **Known call set** | Build a call graph from visible source/bytecode | Reflection, dynamic plugins, or callbacks can hide call paths |
| **Complete library models** | Predict how library calls process data | Third-party libraries or custom wrappers may lack models |
| **Distinguishing trusted vs. untrusted data** | Trace input from source to sink | Mistaking safe data for tainted or losing indirect input flows |
| **Recognizing sanitizer/guard effectiveness** | Credit a sanitizer or guard | Missing valid defenses causes FPs; crediting weak guards causes FNs |
| **Interprocedural state tracking** | Reason across multiple methods | Depth limits, context sensitivity, and aliasing can drop state |
| **Modeling runtime environment** | Analyze against known configuration | Feature flags, permissions, schemas, or profiles alter behavior |
| **Modeling concurrency** | Inspect variable accesses and possible orderings | Race conditions, deadlocks, and load-only bugs may be missed |
| **Path feasibility assumptions** | Approximate branch conditions | Warning on infeasible paths or skipping rare combinations |
| **Full source scan scope** | Inspect files included in config | Generated files, excluded modules, or out-of-scope artifacts get skipped |
| **Encoded business contracts** | Evaluate against known rules | Tools do not automatically know users may only view their own orders |

The exact same code snippet can produce different results if **analyzer version, rules, config, scope, or dependency models** change. Therefore, two reports should never be compared by raw counts without noting these differences.

### 3.1. Not every assumption is wrong

Analysis assumptions are how tools **trade off cost and precision**. A linter enforcing "`UPPER_SNAKE_CASE` constants" runs fast and consistently. It only needs the project to **agree** on that convention, not predict runtime behavior.

A SAST tool may deliberately favor broad detection to avoid missing critical vulnerabilities, accepting higher FPs. Another analyzer may warn only on strong proof, lowering FPs at the cost of higher FNs. The right choice depends on **check purpose and error cost**.

## 4. Java example: dynamic SQL warning where data flow is controlled

Suppose an invoice listing API lets users sort by **creation date** or **total amount**. SQL column names cannot be bound with `?` like ordinary values, so part of the query selects from fixed syntax fragments.

### 4.1. Explicitly controlled version

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

enum InvoiceSort {
    CREATED_AT("created_at"),
    TOTAL_VND("total_vnd");

    private final String column;

    InvoiceSort(String column) {
        this.column = column;
    }

    String sqlColumn() {
        return column;
    }
}

final class InvoiceReader {
    static int countMatching(
            Connection connection,
            long ownerId,
            InvoiceSort sort) throws SQLException {

        if (connection == null || sort == null) {
            throw new IllegalArgumentException("missing input");
        }

        // Select only from fixed column names defined in source code.
        String sql = "SELECT id FROM invoices "
                + "WHERE owner_id = ? ORDER BY "
                + sort.sqlColumn();

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setLong(1, ownerId);

            try (ResultSet rows = statement.executeQuery()) {
                int count = 0;
                while (rows.next()) {
                    count++;
                }
                return count;
            }
        }
    }
}
~~~

A naive rule looking merely for **a SQL string concatenated with an expression** may warn here. Upon inspection:

- `sort` is an `InvoiceSort` enum value, not an arbitrary SQL fragment from the client.
- `sqlColumn()` only returns one of two constants declared in the enum.
- `ownerId` is passed as a **bound parameter** via `PreparedStatement`.
- No free-form input enters query syntax along the examined path.

For a **rule detecting SQL injection from user values**, warning on `sort.sqlColumn()` may be an FP after verifying the full path and its assumptions. Yet if the rule is **"disallow any SQL string concatenation,"** this snippet is a **real convention violation**, even without an injection path in the checked model. Outcomes depend on **what the rule actually claims**.

Additionally, this example focuses on SQL syntax control. It does not prove `ownerId` is trustworthy, that the caller is authorized to read those records, or that authorization policies hold. `ownerId` must come from authenticated context and active access controls in a real system.

### 4.2. Converting strings to enums safely at the boundary

The API layer may accept `sortBy` as a string. Never pass that string straight to SQL; map it to an allowed choice:

~~~java
final class SortParser {
    static InvoiceSort parse(String sortBy) {
        if (sortBy == null || sortBy.isBlank()
                || "date".equals(sortBy)) {
            return InvoiceSort.CREATED_AT;
        }
        if ("total".equals(sortBy)) {
            return InvoiceSort.TOTAL_VND;
        }
        throw new IllegalArgumentException(
                "Unsupported sort field");
    }
}
~~~

Rejected values must never "fall back" to passing raw strings into `ORDER BY`. Refactoring away the parser in favor of passing free-form strings breaks the safety assumption, even if the query method looks similar.

### 4.3. Tests verify assumptions, yet do not replace full review

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class SortParserTest {
    @Test
    void acceptsOnlyKnownSortOptions() {
        assertEquals(
                InvoiceSort.CREATED_AT,
                SortParser.parse("date"));
        assertEquals(
                InvoiceSort.TOTAL_VND,
                SortParser.parse("total"));
    }

    @Test
    void rejectsUnknownSortOption() {
        assertThrows(
                IllegalArgumentException.class,
                () -> SortParser.parse("other_field"));
    }

    @Test
    void usesStableDefault() {
        assertEquals(
                InvoiceSort.CREATED_AT,
                SortParser.parse(null));
    }
}
~~~

Tests prove several parser cases honor the chosen contract. Protecting boundaries may also require **integration tests** with the database checking permission mapping and data limits. Testing only the parser does not prove the SQL query executes safely across the whole system.

## 5. Java example: false negative from missing business-rule understanding

A tool can see a parameterized SQL query and report "no SQL injection." Yet the endpoint can still fail on **object-level authorization**.

Consider finding an order by ID:

~~~java
String sql = "SELECT id, owner_id, total_vnd "
        + "FROM orders WHERE id = ?";
~~~

The SQL avoids concatenating input into syntax; that is a good signal for one risk class. Yet if any authenticated user can change `orderId` and retrieve someone else's data, the system violates access policy despite zero injection warnings.

To defend, the application must enforce actual access policies. In a simple "each customer sees only their own orders" rule, queries can restrict ownership:

~~~java
String sql = "SELECT id, owner_id, total_vnd "
        + "FROM orders WHERE id = ? AND owner_id = ?";
~~~

Here `ownerId` must come from the server-authenticated identity. Real rules may be richer, involving shared access, admin roles, tenants, and order states.

If a tool **is configured and claims to check object-level authorization** yet misses the missing permission check here, that is an FN against that goal. If the tool only checks SQL injection, this is an **out-of-scope vulnerability**, not an accounting error by the injection rule. Making this distinction stops teams from mistaking "0 warnings" for complete security proof.

### 5.1. Tests verifying denied behavior

A trustworthy business authorization test requires at least two identities and two distinct owned objects:

~~~java
@Test
void userCannotReadAnotherUsersOrder() {
    // Arrange: Alice and Bob own separate orders.
    // Act: Alice attempts to access Bob's orderId.
    // Assert: access must be denied or Bob's data never exposed.
}
~~~

This is a **test skeleton**, not a complete runnable JUnit test: running it requires real data models, app wiring, and authentication setup. What matters is asserting **expected security denial**, rather than only verifying HTTP 200 for a valid login.

## 6. False positive does not mean "annoying warning"

At least four states are commonly conflated:

| Case | Label to use | Why |
| --- | --- | --- |
| Analyzer misreads data flow; violation condition does not exist | **False positive** if evidence is strong | Rule reported wrongly on the analyzed case |
| Rule spots a genuinely risky pattern, yet exposure is currently low | **Valid finding, potentially low risk** | Pattern exists; context lowers likelihood/impact |
| Finding may be valid, yet runtime/permission details are missing | **Needs investigation** | Insufficient grounds to conclude |
| Real weakness accepted within controlled bounds | **Accepted risk / exception** per process | Accepting risk does not make the condition vanish |
| Rule clashes with team-chosen conventions | **Needs config or scope change** | Code is not inherently wrong under all conventions |

For instance, a warning "method exceeds 50 lines" can be **accurate per the rule** even if the team considers the method clear and not worth splitting. Never mark FP when the tool counted accurately. Evaluate the rule, scope, priority, or record a justified exception.

Conversely, if an analyzer repeatedly misses dangerous code variants within its claimed scope, low warning counts cannot support claiming "we are safe."

## 7. Where can false negatives come from?

### 7.1. Unscanned code regions

Suppose scan config excludes an internal module, generated sources, integration glue paths, or unanalyzed libraries. If a bug sits in unscanned regions, "0 errors" holds only for the **actually scanned scope**.

Document explicitly:

- Commit and branch analyzed.
- Included modules, files, and artifact types.
- Excluded code or library classes.
- Enabled rule set and disabled rules.
- Tool, language, and build configuration versions.

A rule failing to run due to missing classpath or build failure also differs from running completely and finding zero issues.

### 7.2. Call paths via reflection or dynamic configuration

Java can select implementations via reflection, `ServiceLoader`, dependency injection, plugins, or config-driven class names. Analysis building call graphs solely from static calls can miss paths activated at runtime.

That is why **integration tests, config checks, and runtime observability** are needed at key boundaries.

### 7.3. Incomplete library contract modeling

A data-flow analyzer must know which functions return untrusted data, which sanitize it, and which send it to sinks. If an internal wrapper is treated as an "unknown" function, analysis can turn overly conservative (false warnings) or overly optimistic (missed dangerous flows).

When adding new libraries or wrappers, review tool modeling capabilities and corresponding rules; never assume recognition lists are static.

### 7.4. State- and concurrency-dependent bugs

Code can be safe per single request yet break when two threads update a mutable field:

~~~java
final class SharedRequestHandler {
    private String currentRequestId;

    String handle(String requestId) {
        currentRequestId = requestId;
        // During processing, another thread can overwrite the field.
        return currentRequestId;
    }
}
~~~

A static analyzer without thread-interleaving models or framework lifecycle scope knowledge may stay silent. Sequential unit tests pass too. Verifying state ownership, concurrent execution, and framework lifecycle configuration supplies the missing evidence.

The fix is usually **local variables / per-call parameters**, not merely slapping `volatile` on a shared field.

### 7.5. Business-semantics-dependent bugs

The rule "VIP customers receive free shipping" resides in product specs; a Java linter cannot infer it. Pricing bugs pass every static rule and surface in boundary tests.

Do not call that an FN of a formatting linter, yet treat it as an **evidence gap in the quality workflow if relying only on linters**.

## 8. Even a passing test can create a false-negative illusion

In dynamic testing, "no error found" depends on **test cases, oracles, and environment**. Example:

~~~java
final class ShippingPolicy {
    static long feeVnd(long subtotalVnd) {
        // Wrong if spec says "free from 500,000 VND and up".
        return subtotalVnd > 500_000L ? 0L : 30_000L;
    }
}
~~~

A test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingPolicyIncompleteTest {
    @Test
    void checksSomeValues() {
        assertEquals(30_000L, ShippingPolicy.feeVnd(400_000L));
        assertEquals(0L, ShippingPolicy.feeVnd(600_000L));
    }
}
~~~

The test still passes even though the code is wrong at **exactly 500,000 VND**. If automated checks are expected to catch threshold regressions yet lack exact-threshold inputs, this illustrates a **bug missed by the test suite**, not a flaw in any static rule.

An added test:

~~~java
@Test
void waivesShippingAtExactThreshold() {
    assertEquals(0L, ShippingPolicy.feeVnd(500_000L));
}
~~~

will fail on the buggy version. Guided by the specification, fix `>` to `>=` and rerun the relevant suite.

### 8.1. High coverage can still miss bugs

Both the "fee" and "free" paths executed on inputs 400,000 and 600,000. Coverage reports show all conditional branches executed, yet **arithmetic boundary correctness was never tested**.

Coverage locates unexecuted code; it does not directly measure oracle quality or business scenario completeness.

### 8.2. Mutation testing helps evaluate detection power

Mutation testing deliberately flips `>=` to `>`, or alters constants, and checks whether tests fail. When tests only check inputs far from boundaries, mutants survive despite full line execution.

Mutation score is a complementary signal, not absolute proof: equivalent mutants, mutation operators, flaky tests, and tool configuration all shape the report.

## 9. Trade-off between broad detection and precise alerting

When tuning a rule, teams often balance:

- **Prioritize recall:** try to catch as many suspicious cases as possible; may generate more alerts requiring triage.
- **Prioritize precision:** warn only with strong proof; reduces noise but may miss complex variants.

Not every threshold tweak is a strict zero-sum trade-off. Better data-flow models or tighter config can **lower both FPs and FNs simultaneously**. Before disabling a rule, check whether source/sink models, context, or framework awareness can be improved.

### 9.1. Cost of false positives

- Wastes review and investigation time.
- Triggers alert fatigue, burying real defects.
- Pushes teams to disable rules or suppress en masse.
- Makes teams reluctant to enforce automated checks in CI.

### 9.2. Cost of false negatives

- Breeds false confidence that code has no issues.
- Lets severe defects reach production.
- Increases late remediation costs.
- Obscures which tests or reviews are missing.

For **formatting**, annoying FPs mostly affect collaboration friction; for **access control or data loss**, FNs carry severe impact. Therefore, thresholds and handling policies should match the **risk of each issue class**, rather than applying one build-blocking policy uniformly.

## 10. Workflow for triaging an automated warning

Good warnings deserve handling via **evidence and clear status**, not reviewer gut feeling.

### Step 1 — Read the exact rule and scope

Record tool/analyzer version, rule ID, message, source line, commit, module, and scan scope. Identify whether the tool checks a **convention violation**, **potential runtime error**, or **security data flow**.

### Step 2 — Inspect code in context

Read callers/callees, guard conditions, data flow, and data types. For security alerts, trace source, propagation, sink, and active controls. For resource alerts, check object lifecycles, `try-with-resources`, and exception paths.

### Step 3 — Verify whether the flagged condition is real

Use:

- Code inspection and library contracts.
- Tests with representative or boundary inputs.
- Runtime configuration and permission checks.
- Integration/contract tests for APIs, databases, and frameworks.
- Safe reproduction in authorized test environments for security checks.

Never require exploiting production when safe test verification provides sufficient grounds.

### Step 4 — Classify by evidence

| Status | When to use | Action |
| --- | --- | --- |
| **Confirmed issue / TP** | Violation condition is confirmed | Fix root cause, add regression test, verify deployment |
| **False positive / FP** | Evidence shows rule misreported this specific case | Document rationale, tune model/rule, or narrowly suppress |
| **Needs investigation** | Path or mitigating controls remain unclear | Assign owner, plan verification |
| **Out of scope** | Case falls outside rule or tool scope | Record limit, add appropriate check type if needed |
| **Accepted risk** | Real issue accepted via authorized decision | Rationale, expiration date, compensating controls, review trigger |
| **Fixed / verified** | Fixed with verification evidence | Link test, PR, and deployment status |

Never mark FP just to clean up dashboards. Nor mark "fixed" if source changed while an unpatched version still runs in an affected environment.

### Step 5 — Pick the right remediation lever

- **Fix code** when the warning is valid and code can improve.
- **Adjust analyzer config** when a rule hits the wrong scope or lacks a model.
- **Add tests** when cases slipped through due to missing inputs or oracles.
- **Update conventions** when a rule conflicts with a justified team decision.
- **Suppress locally** when verified and clearly justified.
- **Re-evaluate risk** when new runtime dependencies, inputs, or permissions appear.

### Step 6 — Monitor after changes

A new analyzer version can raise or drop alert counts without a single code edit. Separate **tool drift** from **code-quality change**; spot-check representative warnings on major upgrades.

## 11. Suppressions and exceptions: document rationale, never hide problems

An annotation or comment silencing a rule may be necessary, yet it is a **controlled decision**. The example below illustrates structure only and does not claim this rule ID exists in your tool:

~~~java
// Conceptual example, not a universal annotation across all analyzers.
// Suppress rule XYZ at the exact verified location.
// Reason: sortColumn comes strictly from an allowlist enum.
// Reference: decision SEC-012; review if sortBy parsing changes.
~~~

A high-quality suppression records:

1. Which rule and exact location are suppressed?
2. Why is the alert an FP or why is the exception accepted?
3. What evidence or tests back the conclusion?
4. Who owns reviewing it?
5. What condition invalidates the rationale?

**Never** turn off all of SAST or exclude an entire module just to silence a few confusing warnings. Nor treat adding `@SuppressWarnings` as proof code is safe: annotations alter reporting, not runtime behavior.

For real risks, separate **risk acceptance** workflows from **false-positive disposition**. A time-bound accepted flaw remains an active risk to monitor.

## 12. Preventing false negatives by combining multiple evidence layers

No single automated tool guarantees catching every defect. Check types should **complement one another**:

~~~mermaid
flowchart TD
    A[Quality rules and assumptions] --> B[Static analysis / SAST]
    A --> C[Unit and property tests]
    A --> D[Contract / integration tests]
    A --> E[Architecture and business review]
    B --> F[Synthesize evidence and limits]
    C --> F
    D --> F
    E --> F
    F --> G{Sufficient evidence for risk level?}
    G -- Yes --> H[Conditional release decision]
    G -- No --> I[Add targeted checks]
    I --> F
~~~

Examples:

- **Formatter and style rules:** establish consistent formatting, yet do not replace business tests.
- **Static analysis:** spots common anti-patterns, yet does not replace runtime tests.
- **Exact-boundary tests:** verify fee formulas, yet do not prove SQL queries or TLS certificates are right.
- **Integration tests:** verify connectivity and contracts, yet do not guarantee permissions across every role and tenant.
- **Security review:** catches flaws where tools lack business semantics.
- **Operational observability:** surfaces issues appearing only under specific load or config, yet does not replace pre-release prevention.

This diversity builds **more independent evidence**, reducing the risk that all steps share the same flawed assumption. Even so, multiple tools all reporting "green" are not independent if they share the same mock, incomplete config, or excluded module.

## 13. Tuning rules from real-world outcomes

A tool becomes trustworthy in a project only when **calibrated against its stack, conventions, and real bugs**.

### 13.1. Build verified positive and negative fixture sets

Maintain small fixtures:

- **Positive cases:** code genuinely violating the rule; the rule must warn.
- **Negative cases:** safe or compliant code; the rule must not warn.
- **Boundary cases:** near-miss patterns where subtle differences flip the conclusion.
- **Regression cases:** historical bugs or FPs seen in the project.

Example with dynamic SQL:

| Case | Expected injection-rule behavior |
| --- | --- |
| Free-form input string concatenated into SQL condition | Warn when data flow is supported |
| Input value bound into `PreparedStatement` | Do not warn on properly bound value |
| Column name selected from server-side constant enum | Do not conclude injection merely due to concatenation |
| Column name taken verbatim from request | Warn or require review per modeling depth |
| Unanalyzed reflection call path | Document limit, add tests if risky |

These tests are trustworthy only when **expected outcomes are reviewed independently**, not copied from the analyzer's current output.

### 13.2. Verify impact of configuration edits

When enabling/disabling rules, adjusting thresholds, or upgrading analyzers:

1. Record before/after configuration and edit intent.
2. Run against the same codebase or labeled fixture suite.
3. Compare TP, FP, and previously missed cases **where reliable labels exist**.
4. Verify the tool scans all target modules and completes without errors.
5. Evaluate runtime, triage load, and prioritization impact.
6. Set CI policy: block confirmed new bugs, warn conditionally, or report only.
7. Store assumptions and review milestones.

Never optimize warning counts down to zero by dropping modules or disabling most rules. **Fewer warnings do not automatically mean higher reliability.**

### 13.3. Never count raw findings alone

A report with 100 findings might have 90 formatting issues, 8 review items, and 2 critical defects. Another report has 3 findings, all exposing customer records. Comparing "100 is worse than 3" is meaningless without flaw type, impact, scope, and evidence.

To track process effectiveness, look at:

- Median time from alert to evidence-backed conclusion.
- Confirmed vs. FP rate in **reviewed samples** and how representative the sample is.
- Severe bugs escaping to production that fell within rule/test scope.
- Share of key rules backed by positive and negative regression fixtures.
- Active suppressions past their review deadline.
- Scan-scope drift across versions or environments.

Never collapse all criteria into one "code quality" score and deduce exact system risk from it.

## 14. Document analysis assumptions so future readers understand results

When decisions lean heavily on tool output, document **what reports can and cannot prove**.

~~~markdown
### CHECK-009 — <rule or check group name>
- Goal: <violation class sought>
- Tool/analyzer and version:
- Commit, module, artifact, and scan scope:
- Config, rule IDs, and excluded parts:
- Assumptions on call graph, libraries, inputs, runtime:
- Does it support reflection/concurrency/frameworks?
- Positive-case evidence:
- Negative-case evidence:
- Verified FPs and rationale:
- Known FNs or scope gaps:
- Risk if a violation slips through:
- CI/review policy when a finding appears:
- Owner and review conditions:
~~~

For example, a team using an analyzer for `null` violations might note: "We enforce this rule on Java code in the three core modules. Certain framework reflection paths are not traced by the analyzer. Therefore, zero `null` warnings do not replace integration tests with missing payloads or controller contract checks."

This keeps readers from **over-interpreting a green report** while clarifying which checks to add if frameworks or project layouts change.

## 15. Common misunderstandings

**"A warning means there is definitely a bug."** No. Read the rule, check conditions, and conclude by evidence. Still, an unverified warning cannot be ignored casually either.

**"False positive means the code carries zero risk."** Wrong. FP only says the warning missed on one specific condition; other bugs may still exist or risks shift as context changes.

**"No warnings mean zero bugs."** Wrong. Tools only check scenarios they are designed and configured to inspect.

**"Disabling noisy rules improves report quality."** Metrics look cleaner while detection power drops. Diagnose FP root causes and tune with verification.

**"Tests and 100% coverage mean zero FNs."** Not true. Boundary inputs, weak oracles, out-of-scope side effects, or environment drift can still hide bugs.

**"Any accepted warning is an FP."** No. A real issue can be accepted as risk under bounded conditions, yet keeps its status and ownership.

**"Warning drop after upgrade means code improved."** It may reflect changed analyzer logic, shifted scan scope, or disabled rules. Compare only with consistent context.

**"FPs and FNs can be measured accurately just by reviewing findings."** No. Reviewing findings estimates sample precision; estimating recall/FN requires knowing or sampling unflagged cases too.

**"A security tool can check all business rules."** No. Policies like order ownership or monetary caps depend on system semantics and contracts.

**"Unsure what code runs? Just suppress."** Wrong. Missing knowledge must be marked **unverified** with an owner to clarify.

## 16. Practice exercises

### Case A — SAST reports SQL injection

The tool flags a string-concatenated SQL query. Review shows the concatenated part is a column name from a fixed `enum`, while input values bind via `PreparedStatement`.

**Question:** what should you conclude?

**Hint:** read the rule's goal. If it seeks untrusted data entering SQL syntax, verify the whole path; if none exists, you may conclude FP for that warning. If the rule forbids all SQL string concatenation, it is a real convention violation. Either way, verify data access permissions separately.

### Case B — "0 warnings" report yet authorization bug exists

An endpoint uses a safe ORM yet lets users read records of other tenants. Active scanners only enable injection and hardcoded-password rules.

**Question:** is this an FN of the injection rule?

**Hint:** no. This is an authorization-check gap outside the injection rule's scope. Add object-level permission reviews/tests, or matching rules if supported. Never use "0 warnings" as overall safety proof.

### Case C — Nullability rule warns erroneously

An analyzer warns a value may be `null`. Code already checks and returns early, yet the guard sits inside a helper the tool does not understand.

**Question:** what must be done before suppressing?

**Hint:** verify the helper genuinely blocks every relevant `null` path, check contracts and boundary tests. If truly an FP, improve analyzer annotations/models or apply a narrow suppression with evidence. Never assume safety solely from a method named `validate`.

### Case D — Same code, warnings drop by half

After upgrading an analyzer, warnings drop from 200 to 100 with zero source changes.

**Question:** can you claim quality improved 50%?

**Hint:** no. Compare configs, scan scopes, rule IDs, counting methods, and analysis logs. Some FPs may have been fixed, yet some rules may no longer run. Inspect sample findings and known defects before concluding.

### Case E — Test passes despite wrong fee calculation

Policy grants free shipping from 500,000 VND and up; code uses `>`. Tests only run 400,000 and 600,000 and report high branch coverage.

**Question:** why was the bug missed?

**Hint:** test inputs did not trigger the boundary case even though both main branches ran. Add a 500,000 case backed by the specification oracle, watch it fail, then fix and regression-test.

### Case F — Using suppress on a real-impact issue

A static check confirms a code path logs tokens. The team says logs are internal only and marks it FP.

**Question:** is that conclusion right?

**Hint:** if tokens are actually logged, the finding is valid; internal log exposure only affects risk and controls. Stop logging secrets and audit log access/retention, rather than using FP to close the issue.

## 17. Checklist when receiving or operating automated check results

- **Goal:** which violation class is the tool seeking, under what rule and scope?
- **Accurate labels:** did we distinguish TP, FP, FN, out-of-scope, and unverified?
- **Assumptions:** how well does the tool model call graphs, sources/sinks, libraries, runtime, and business boundaries?
- **Scope:** were target modules, files, build artifacts, and rules actually analyzed?
- **Evidence:** did we inspect data flow, conditions, contracts, and concrete behavior?
- **Correctness:** for business rules, do tests have proper oracles and boundaries?
- **Risk:** what are the consequences if a warning is true or a defect is missed?
- **Suppression:** are there rationale, narrow scope, owner, and review triggers?
- **Metric reliability:** are precision/recall computed on reliably labeled samples or guessed solely from reports?
- **Over time:** when upgrading tools or editing configs, were scope and labeled fixtures re-checked?
- **Action:** did we fix root causes, add tests, or add tools for discovered gaps?

**False positives, false negatives, and analysis assumptions** help teams judge the true value of automated checks. A warning is an invitation to verify, while a zero-warning report is a scoped conclusion. When you understand what tools assume, record evidence, and pair the right test layers, automated checks help **catch real defects, cut noise, and keep code reliable, understandable, and easy to change**—fulfilling the goal of **CODE_QUALITY_FUNDAMENTALS**.
