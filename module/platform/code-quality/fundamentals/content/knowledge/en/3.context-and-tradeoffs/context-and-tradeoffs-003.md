# Experimental Code, Internal Tools, and Long-Lived Code

Source code quality is not determined solely by how neat the code looks or how many tests it has. The same technical solution may be reasonable in a two-day experiment yet insufficiently reliable for a service serving customers for many years. Conversely, applying every process and abstraction layer of a large system to a small experiment can waste effort without adding commensurate value.

This lesson belongs to the **Context and Trade-Offs** chapter of **CODE_QUALITY_FUNDAMENTALS**: understanding the properties that determine whether source code is **reliable, understandable, and changeable**. The focus is on how to calibrate quality investment based on intended use, consequences of failure, and expected code lifespan.

## 1. Three Common Contexts

### 1.1. Experimental Code: Prioritizing Fast Learning and Reducing Uncertainty

Experimental code can be a **proof of concept (PoC)**, a prototype, or a **spike** to investigate a technical question. For example:

- Can library A handle the new data format?
- Is the clustering algorithm accurate enough on a sample dataset?
- Does this API integration approach meet response-time requirements?

The primary value of experimental code is **evidence to support a decision**. Success can be the conclusion “this option is not suitable”, as long as the experiment answers the question posed.

For code that runs only locally, uses mock data, and is intended to be discarded, a team can accept a short file, minimal abstraction, manual tests with documented results, and documentation focused on how to run it and what was learned. Multiple layers, complex configuration systems, or a full deployment pipeline are not necessarily required.

However, the word “experimental” does not automatically permit ignoring safety. If an experiment calls a real API, uses sensitive data, consumes expensive resources, or can alter production data, commensurate controls are required: least-privilege access, blast-radius limits, secret protection, and the ability to stop or recover.

**Done criteria:** the hypothesis question has been answered, execution conditions and limitations of the results are recorded, and the proceed/pivot/stop decision is clear.

### 1.2. Internal Tools: Prioritizing Getting the Job Done, Safety, and Operability

Internal tools are programs serving staff, operations, development teams, or back-office processes: generating reports, reconciling data, converting formats, supporting incident response, migrating data, or automating repetitive tasks.

An internal tool may have few users yet hold **very high privileges**. For example, a data migration script operated by just two engineers can modify millions of records. In that case, safety and correctness requirements can be **higher** than those of a public website displaying static content.

Characteristic questions:

- Do users understand the inputs, parameters, errors, and run results?
- Does re-running duplicate effects or destroy data?
- Is there a preview mode (**dry-run**), scope limiting, confirmation for dangerous operations, or appropriate backups?
- Are messages clear enough for operators to tell which records succeeded, failed, and need follow-up?
- Who maintains it when the original author is no longer using it directly?

For tools run periodically and depended upon by multiple people, requirements for testing, error handling, documentation, and release management increase over time. The label “internal” **does not mean** “it just needs to run”.

### 1.3. Long-Lived Code: Prioritizing Safe Change Across Many Lifecycles

Long-lived code can be a production service, a shared library, a multi-version application, or a core business system. It is typically modified many times by multiple people, carries dependencies, and has users expecting stability.

Quality value must be considered both **today** and for **future modifications**:

- Correct behavior for normal, boundary, and error cases; regression tests in place.
- Clear enough responsibility boundaries and business rules for newcomers to read and understand.
- Design and interfaces stable enough that changes stay within a controlled scope.
- Appropriate monitoring, logs, metrics, or traces to help diagnose issues.
- Processes for release, compatibility, data migration, and rollback when changes carry risk.

“Long-lived” does not mean designing every future feature upfront. Premature abstraction also creates burden; invest in **places certain to change** and keep the structure simple enough for known needs.

## 2. Comparing Quality Investment by Context

The following table describes **starting points**, not rigid standards. When failure consequences are severe, assurance levels must increase regardless of code category.

| Aspect | Isolated experimental code | Internal tools | Long-lived code |
| --- | --- | --- | --- |
| Primary goal | Validate hypotheses, learn fast | Complete tasks reliably, reduce manual work | Deliver stable functionality and evolve continuously |
| Expected lifespan | Short, with a defined stop point | One-off, batched, or periodic | Many versions, many years, or indefinite |
| Functional requirements | Correct for the stated test and sample data | Correct for operators' actual data, actions, and errors | Correct according to business contracts and required compatibility |
| Testing | Verify hypotheses, key cases, record outcomes | Typical data cases, input errors, re-runs, side effects | Unit, integration, regression, and other levels per risk |
| Code structure | Clear enough to test and verify | Separate dangerous actions from processing logic; clear error messages | Clear responsibility boundaries, cohesion, reasonable extensibility |
| Documentation | Purpose, how to run, limitations of findings | Usage guide, permissions, parameters, error handling, owner | Contracts, key design decisions, operations, changes |
| Observability | Record the test, timing, and results | Report counts of processed records, errors, and run status | Logs/metrics/tracing and alerts commensurate with impact |
| Recoverability | Experimental results can be discarded | Consider dry-run, backups, checkpoints, idempotency | Deployment, rollback, or incident remediation strategies |
| Cost to prioritize | Time to get an answer | Risk of data impact and operational effort | Total cost of ownership and risk across many changes |

**Minimum common baseline:** clear purpose, verifiable success conditions, no exposed secrets, and no unintended impact on data or systems outside the permitted scope. How these requirements are implemented can vary by context.

## 3. Evaluating Context Through Actual Risk

Instead of asking “is this prototype or production?”, ask **what happens if the code fails and who will have to handle the consequences**.

### 3.1. Factors Determining Investment Level

1. **Severity of impact:** does a mistake only corrupt test data, or can it lose money, lose real data, affect customers, or compromise access control?
2. **Blast radius:** does it run on one machine with mock data, or affect multiple services, accounts, and records?
3. **Frequency of use:** run once or daily? Do other business processes depend on it?
4. **Number of maintainers and turnover likelihood:** does one author still remember every assumption, or will a multi-person team take over?
5. **Frequency of requirement changes:** are experiment results fixed, or do rules change with each business cycle?
6. **Detectability and recoverability:** can mistakes be spotted immediately, re-run, reverted, or recovered?
7. **Actual lifespan:** planned to be discarded after a week, yet showing signs it will keep being called for months?
8. **Security and organizational requirements:** does it use real data, personal information, privileged accounts, or fall under mandatory processes?

Assess by **impact and likelihood**, then weigh prevention cost, detectability, and remediation. For example, low likelihood but impacting all payment data still requires strict controls.

### 3.2. Classification Examples: All Called “Scripts” but Different Responsibilities

| Scenario | Context to prioritize | Appropriate choice |
| --- | --- | --- |
| Running an algorithm on 100 mock records to compare two libraries | Isolated experiment | Small, easily changed code; save hypothesis, sample data, results |
| Generating a weekly order status report for operations | Recurring internal tool | Input validation, error handling, consistent reporting, designated owner |
| One-off run to update prices on all real orders | High-risk tool | Scope approval, dry-run, viable backup/rollback, record-count checks, action logs |
| Fee-calculation API used by multiple products over many years | Long-lived code | Clear contract, regression tests, compatibility, operational observability |

Line count or user count **is not enough** to determine risk level. A 50-line tool modifying real data may need tighter controls than a 2,000-line experimental library.

## 4. End-to-End Example: Order Status Statistics

Suppose a team needs to count orders by status: **NEW**, **PAID**, **CANCELLED**.

### Phase A — Testing a Hypothesis with Sample Data

The goal is to determine whether the counting algorithm fits the expected data shape:

~~~java
import java.util.List;

class CountPrototype {
    public static void main(String[] args) {
        List<String> statuses =
                List.of("PAID", "NEW", "PAID", "CANCELLED");

        long paid = statuses.stream()
                .filter("PAID"::equals)
                .count();

        System.out.println("PAID = " + paid);
    }
}
~~~

This snippet suffices to answer a small question: with the dataset above, the number of **PAID** orders is **2**. It is **not yet** a complete reporting tool: it counts only one status, hardcodes data, and has no handling for bad files or invalid inputs. That is not a defect needing immediate fixing if the experiment's scope is only that.

However, if the result informs an important decision, you must add a representative dataset, confirm counting rules, and note the limits of the conclusion. One successful run on four elements does not prove readiness for real data.

### Phase B — Turning Into Core Logic of an Internal Tool

When the report is used regularly, the logic should validate allowed statuses and fail clearly if source data does not match expectations. Java 9+ example:

~~~java
import java.util.Collection;
import java.util.Collections;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;

final class OrderStatusReport {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");

    static Map<String, Long> countByStatus(
            Collection<String> statuses) {

        Objects.requireNonNull(statuses, "statuses");

        Map<String, Long> counts = new TreeMap<>();
        for (String status : statuses) {
            if (status == null || !ALLOWED_STATUSES.contains(status)) {
                throw new IllegalArgumentException(
                        "Unsupported status: " + status);
            }
            counts.merge(status, 1L, Long::sum);
        }

        return Collections.unmodifiableMap(counts);
    }
}
~~~

This code:

- Counts **all valid statuses** instead of only PAID.
- Throws an error when seeing an unexpected status, avoiding silently producing wrong statistics.
- Returns an unmodifiable map through the return interface, preventing callers from accidentally mutating the result.
- Separates calculation from file reading, displaying results, or sending reports; those tasks can change independently.

**Limitations to state clearly:** this is only **calculation logic**. A real tool still needs a proper data-format reader (e.g., a CSV library handling quotes per standard), rules for missing data, reporting which line failed, authentication, and operational procedures. For a read-only report, a **dry-run** may be unnecessary; for a tool that updates data, a dry-run or equivalent control may be an essential requirement.

A small JUnit 5 test for the core logic:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderStatusReportTest {
    @Test
    void countsSupportedStatuses() {
        Map<String, Long> result = OrderStatusReport.countByStatus(
                List.of("PAID", "NEW", "PAID"));

        assertEquals(2L, result.get("PAID"));
        assertEquals(1L, result.get("NEW"));
    }

    @Test
    void rejectsUnknownStatus() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderStatusReport.countByStatus(
                        List.of("PAID", "UNKNOWN")));
    }
}
~~~

### Phase C — Becoming a Long-Lived Component in the System

If the report is later used by multiple services and integrated into the main product, most of the work **no longer lies solely in counting**:

- Model statuses as a clear domain model, aligning meanings and how new statuses are handled.
- Define input/output contracts: required fields, version compatibility, time zones if aggregating by day, and how duplicate events are handled.
- Handle large volumes: stream, paginate, or aggregate at the data source when appropriate rather than loading all records into memory.
- Establish boundaries between business logic, data reading, and report exporting; test key boundaries.
- Monitor record counts, data errors, and processing time; design safe re-runs that do not produce wrong results.
- Have deployment, data migration, and recovery procedures matching the impact level.

A simple count can still sit at the core; sustainability comes from the **contracts, operations, and safe modifiability** around it. There is no need to create architectural layers upfront without a practical reason.

## 5. Common Trade-Offs

### 5.1. Speed of Producing Results vs. Assurance Level

Experimental code usually optimizes for **time to information**. Operational code with high failure consequences must prioritize **ability to produce correct, verifiable results**. Increasing tests and input validation has upfront cost, but can sharply reduce the cost of finding, fixing, and recovering from incidents.

How to decide: how much evidence does an experiment need to reach a conclusion? How much evidence does an operational tool need to be permitted to modify data? Those two thresholds can be very different.

### 5.2. Short Code vs. Maintainable Code

A short file can be easy to understand when only one person uses it, yet become hard to maintain when mixing business rules, database access, and sending notifications. Splitting classes too early also forces readers to jump across many files.

**Criterion:** does each part have a clear reason to change, and how many unrelated parts does changing one rule affect? Avoid using class count or line count as standalone quality metrics.

### 5.3. Reuse vs. Independence

Lumping every similar-looking piece of code into a shared function can create unnecessary coupling. Before sharing a component, determine **whether they share the same business meaning and typically change together**. In an experiment, copying a few lines may be acceptable; in a long-lived system, duplicating the same policy across many places increases the risk of incomplete edits.

### 5.4. Scalability vs. Operational Complexity

Handling millions of records is valuable when actual volume demands it. Using message queues, distributed caches, and multiple small services for a 100-row task can add excessive deployment, monitoring, and debugging overhead.

Measure or reasonably forecast **volume, speed, acceptable thresholds, and growth likelihood**, then choose an architecture accordingly. Do not use an unsubstantiated growth scenario to justify every layer of complexity.

## 6. When Experimental Code or Internal Tools Outlive Expectations

A common source of technical debt is **temporary code used long-term without re-evaluation**. The transition often happens quietly: experiment results prove useful, someone else starts running it weekly, and soon business operations depend on it.

Signals that call for re-evaluation:

- Other people or systems already depend on the output.
- It begins using real data, higher privileges, or workflows with hard-to-reverse consequences.
- Multiple people edit the code; the original author is no longer the primary operator.
- It needs periodic deployment, running across multiple environments, or supporting data versions.
- Past incidents took time to resolve, were hard to reproduce, or produced wrong results.
- Every small change requires edits in multiple places and causes regression bugs.

A step-by-step upgrade process can be used:

1. **Redefine goals and risk level:** confirm who uses it, what data it touches, failure consequences, and expected lifespan.
2. **Pin down depended-upon behavior:** document inputs/outputs, and add tests for edge cases, error cases, and critical functions.
3. **Remove dangerous assumptions:** hardcoded config and secrets, personal machine paths, overly broad permissions, silent error handling.
4. **Separate parts that need stability:** distinguish domain logic from infrastructure, define interfaces, and prepare runbooks and error diagnostics.
5. **Increase assurance commensurate with consequences:** integration tests, observability, rollback, change control, and dependency maintenance as needed.
6. **Decide to keep, rewrite, or replace:** weigh upgrade costs against risks and benefits. Do not default to rewriting every prototype.

Upgrading can happen incrementally; do not refactor everything just to achieve the appearance of a “big project”. For high-risk code lacking safety control evidence, **pausing production use** until critical requirements are met is an appropriate decision.

## 7. How to Decide and Record Trade-Offs

Before choosing an investment level, a team can briefly record:

| Question | Example answer for an internal reporting tool |
| --- | --- |
| Goal and users? | Operations team generating weekly reports |
| Data and access rights? | Read real order data; do not modify data |
| Consequences if wrong? | Business reports have missing or incorrect counts |
| Frequency, lifespan? | Weekly, expected at least one year |
| Priority controls? | Input validation, aggregation tests, clear error messages, read-only permissions |
| What is acceptable to defer? | Visual dashboard and automated email delivery |
| Re-evaluation conditions? | Multiple teams sharing it, volume growth, API needed |
| Who owns and confirms completion? | Tool owner together with business users |

Small decisions can be recorded in the **tool's own README** or in an issue; high-impact decisions should have a design record clearly stating the rationale, options considered, and review points. The goal is to help the next person understand **why the trade-off was accepted**, not to write documentation for bureaucracy's sake.

Total cost can be relatively assessed using a conceptual formula:

**Cost of ownership = initial build cost + change and operations cost + expected loss from bugs + upgrade or replacement cost.**

This is a thinking framework, not a formula that accurately measures every variable. Today's fastest solution is not necessarily the cheapest after many changes; yet sometimes over-engineering an experiment about to be discarded is also wasteful.

## 8. Misleading Claims

**“Prototypes don't need quality.”** Prototypes still must answer the question accurately and be transparent about assumptions and limits. If they touch real data, they still need proportional safety.

**“Internal tools don't need security.”** False. Operational privileges and internal data can cause major consequences if information leaks, parameters fail, or the tool is misused.

**“The more layers production code has, the better.”** False. Modifiability and understandability depend on appropriate boundaries, not on the number of abstraction layers.

**“Once written temporarily, you just polish it and ship to production.”** Not necessarily. You must revisit assumptions, data, contracts, tests, access rights, and operations. Sometimes the experimental foundation is not worth keeping.

**“Every code smell must be fixed before experimenting.”** Not necessarily. Some code smells do not hinder fast learning; however, if they make experiment results hard to verify, they need fixing.

**“Running successfully once means it's reliable.”** False. Reliability shows in handling varied inputs, errors, environment changes, repeated runs, and recovering when needed.

## 9. One-Minute Decision Self-Check

Before writing or reusing a piece of code, ask yourself:

- **Purpose:** what needs to be proved or who is being served?
- **Impact:** if wrong, what are the consequences and are they reversible?
- **Duration:** how long will the code be used and how many people need to understand it?
- **Evidence:** what tests, manual checks, or observations suffice to trust the result?
- **Change:** what decisions enable safe modification when requirements shift?
- **Boundary:** when must control levels be raised or the code retired?

Code quality in **CODE_QUALITY_FUNDAMENTALS** is therefore always tied to context: **experimental code** needs to produce reliable knowledge, **internal tools** need to complete tasks safely and clearly, and **long-lived code** needs to stay functionally correct across many changes. Investment levels may vary, but good decisions always rest on consequences, evidence, and lifecycle cost.
