# Debt in Design, Testing, Dependencies, and Knowledge

A quoting feature still works properly today, yet every time the shipping fee source changes, the team must modify three business classes, manually run dozens of scenarios, and ask a single colleague about the pricing rules. The library calling an external service has not been updated in ages, making JDK upgrades increasingly difficult. These costs do not necessarily show up in today's production bug count, but they make **future changes slower, riskier, and harder to predict**.

That is one way to recognize **technical debt**. Within the **Technical Debt** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on four places where debt commonly accumulates: **design, testing, dependencies, and knowledge**. The topic ties directly to the module's goal: understanding the attributes that determine whether source code is **reliable, understandable, and easy to change**.

Technical debt does not mean every ugly piece of code must be fixed immediately. What matters is identifying **trade-offs**, **ongoing costs of continued use**, **risks**, and **verifiable ways to reduce the debt**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish technical debt from software bugs, feature requests, and sound design choices.
2. Identify debt in code structure, test protection levels, dependencies, and operational knowledge.
3. Explain why the four types of debt can amplify one another's impact.
4. Record debt as concrete issues with evidence, an owner, and completion criteria.
5. Prioritize remediation by impact, change frequency, incident probability, and transition cost rather than merely code smell counts.
6. Plan incremental debt reduction using Java refactoring, testing, dependency management, and design decision records.

## 1. What Is Technical Debt?

The "debt" metaphor describes a situation where a current choice saves time or effort in the short term while potentially creating **additional cost** in future modifications, extensions, operations, or incident handling.

You can think of it as:

- **Principal:** the effort required to address the current root cause, such as decoupling a class tightly bound to an SDK.
- **"Interest":** the extra cost the team keeps bearing while unaddressed, such as editing multiple business flows every time the SDK changes.
- **Accumulated risk:** the probability or impact of incidents rising over time, such as an unsupported dependency or only one person knowing how to recover data.

This is a **management metaphor**, not a financial loan with a standard interest formula. Principal and "interest" are often hard to convert precisely into money; they can be estimated via change duration, bug frequency, operational burden, or risk level.

### Debt Can Be Created Intentionally or Unintentionally

| How It Forms | Example | How to View It |
| --- | --- | --- |
| **Intentional trade-off** | Using a temporary adapter to ship a partner integration by a release milestone. | Can be reasonable if scope, review date, and removal plan are recorded. |
| **Initial lack of information** | At design time, it was unknown that more fee sources would be added. | Debt can emerge as requirements evolve; not necessarily due to poor initial decisions. |
| **Lack of capability or process** | Features are added without adding tests or updating dependencies. | Debt grows steadily without maintenance guardrails. |
| **Environmental shift** | JDK, libraries, or old infrastructure reach end of support even though app code has not changed. | Debt can arise because context outside the system changed. |

A once-reasonable decision can **become debt** when change frequency, user scale, or operational risk is no longer the same.

### Distinguishing Technical Debt from Other Issues

| Concept | Primary Question | Example |
| --- | --- | --- |
| **Existing bug** | Which contract is the software currently violating? | A 500,000 cart is still charged shipping despite a free-shipping contract at that threshold. |
| **Missing feature** | Which capability has not been implemented yet? | Shipping calculation for a new region is not supported yet. |
| **Technical debt** | What makes future edits, verification, or operations costlier/riskier? | Shipping fee rule is duplicated across four services, forcing every change to edit four places. |
| **Intentional simple design** | Is there evidence that a more complex structure is needed yet? | A small class depending directly on a stable value object. |

An issue can fall into **multiple categories**: a duplicated rule is design debt; when one copy is forgotten, it simultaneously creates a bug. However, **never label active security flaws or ongoing data loss as "debt" to delay handling them**. Those bugs require corresponding incident processes.

## 2. Four Places Where Technical Debt Commonly Accumulates

| Debt Type | Typical Symptoms | Incurred "Interest" | Evidence to Look For |
| --- | --- | --- | --- |
| **Design debt** | Tight coupling, mixed responsibilities, duplicated rules. | One change touches many classes, hard to swap adapters, prone to cascading bugs. | Co-change file history, circular dependencies, review time, regression cases. |
| **Test debt** | Tests missing error branches, flaky, happy-path only, heavy mocks mirroring implementation. | Every edit needs manual checks, slow deploys, bugs slip through. | Scenarios lacking evidence, flaky test rate, recurring bugs. |
| **Dependency debt** | Outdated dependencies, unsupported, fragmented versions, old API lock-in. | Hard to upgrade JDK, hard to patch risks, version conflicts, non-reproducible builds. | Direct/transitive dependency inventory, support releases, upgrade builds and tests. |
| **Knowledge debt** | Rules live only in one person's head, outdated runbooks, missing decision rationale. | Slow onboarding, incident response tied to individuals, old decisions re-debated. | Repeated questions, docs mismatching behavior, missing ADRs, oral operational practices. |

Debt types often **reinforce each other**. If code is hard to decouple from an old SDK, upgrading dependencies requires a big refactor; because tests are insufficient, the team fears refactoring; because no one knows the design rationale, everyone picks quick patches. Treating symptoms in isolation may fail to break the cycle.

```mermaid
flowchart LR
    A["Tightly coupled design"] --> B["Costly dependency upgrades"]
    B --> C["Delayed upgrades"]
    C --> D["Future changes become riskier"]
    E["Insufficient tests"] --> D
    F["Unrecorded knowledge"] --> A
    F --> E
    D --> A
```

The diagram illustrates **one pattern of risk loop**, not claiming every project follows this exact sequence.

## 3. Design Debt: Code That Runs but Is Hard to Change

Design debt appears when the current structure forces a reasonable change to **touch multiple unrelated responsibilities** or requires the editor to understand details that should have been hidden behind a boundary.

### Signs Worth Investigating

- A business class performs calculations while also instantiating an HTTP client, calling SQL, and sending emails.
- Multiple modules directly import the same external service's SDK or DTOs.
- Pricing, access control, or state transition rules are duplicated across multiple places.
- Modules that ought to separate responsibilities depend circularly on one another.
- A long method contains branches for many distinct use cases.
- Simply changing storage technology forces edits to business logic and dozens of tests.

**Many imports or many lines are not proof by themselves.** Look for concrete impact: increased change time, recurring change patterns, bugs from missing an edit site, or hard-to-write tests due to tight coupling.

### Java Example: Quoting Logic Coupled to Infrastructure Details

Suppose an application computes a total from merchandise subtotal and shipping fee. An initial design might look like:

```java
// Illustrative example of a structure with design debt.
// ShippingHttpClient is an assumed available technical adapter.
final class CheckoutService {
    private final ShippingHttpClient http = new ShippingHttpClient();

    long totalMinor(long goodsMinor, String zone) {
        long feeMinor = http.fetchShippingFee(zone);
        return goodsMinor + feeMinor;
    }
}
```

This is an illustrative snippet, **not a standalone compilable example** without `ShippingHttpClient`. It highlights three problems:

1. `CheckoutService` instantiates the HTTP client itself, tying unit tests of total-amount logic to live connections and configuration.
2. Addition can overflow `long` and lacks negative-value checks per contract.
3. Switching from HTTP to another fee source forces the calculation class itself to know conversion details.

The fix goal is not adding lots of interfaces. We just need a **small boundary for the fee data** the application actually requires.

### Separating Application Policy from the Adapter

**`CheckoutQuoteService.java` — Java 17 example:**

```java
import java.util.Objects;

@FunctionalInterface
interface ShippingFeeSource {
    long feeMinorFor(String zone);
}

record CheckoutQuote(
        long goodsMinor,
        long shippingMinor,
        long totalMinor) {}

final class CheckoutQuoteService {
    private final ShippingFeeSource shippingFees;

    CheckoutQuoteService(ShippingFeeSource shippingFees) {
        this.shippingFees = Objects.requireNonNull(shippingFees);
    }

    CheckoutQuote quote(long goodsMinor, String zone) {
        if (goodsMinor < 0 || zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        long fee = shippingFees.feeMinorFor(zone);
        if (fee < 0) {
            throw new IllegalStateException("Invalid shipping fee");
        }

        return new CheckoutQuote(
                goodsMinor, fee, Math.addExact(goodsMinor, fee));
    }
}
```

At runtime, an HTTP adapter can still supply the fee; however, the **total calculation logic** only knows `ShippingFeeSource`. The application composition root is responsible for supplying the real implementation.

A limitation to understand: extracting an interface **does not** solve adapter timeouts, malformed responses, or differing currencies. `ShippingFeeSource`'s contract must also specify currency units, errors, and reliability; the adapter needs separate integration testing. In this example, all values are assumed to share the same minor currency unit and currency.

## 4. Test Debt: Lacking Evidence to Change Confidently

Test debt is not merely "under 80% code coverage." It occurs when **the system lacks sufficiently reliable evidence** to modify or release without relying on manual testing, guessing behavior, or accepting regression risk.

### Common Manifestations

| Manifestation | Observable Consequence | Improvement Direction |
| --- | --- | --- |
| Testing only the happy path. | Bugs on boundary inputs, timeouts, and invalid state transitions. | Write negative/boundary tests per contract. |
| Tests check only `not null` or status `200`. | Wrong outputs while tests stay green. | Verify values, invariants, error codes, and side effects. |
| Tests overuse mocks mirroring implementation. | Internal refactors break tests even when behavior is unchanged. | Test through meaningful APIs/ports; mock at true boundaries. |
| Flaky tests due to time, network, or shared data. | Team loses trust and starts ignoring CI. | Inject clocks, isolate data, deterministic environments. |
| No integration tests at key boundaries. | Adapters and DB fail despite green unit tests. | Contract/integration tests for protocols, schemas, transactions. |
| Tests take too long so they are rarely run. | Slow feedback; bugs surface near release. | Tier fast/slow tests; scope appropriately. |

### JUnit 5: Increasing Evidence Without Real HTTP

Building on `CheckoutQuoteService` from Section 3, we can write tests whose expectations are **independent of implementation**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CheckoutQuoteServiceTest {

    @Test
    void calculatesTotalFromGoodsAndShipping() {
        ShippingFeeSource source = zone -> {
            assertEquals("LOCAL", zone);
            return 15_000L;
        };
        CheckoutQuoteService service = new CheckoutQuoteService(source);

        assertEquals(
                new CheckoutQuote(100_000L, 15_000L, 115_000L),
                service.quote(100_000L, "LOCAL"));
    }

    @Test
    void rejectsInvalidRequestBeforeCallingExternalPort() {
        AtomicInteger calls = new AtomicInteger();
        ShippingFeeSource source = zone -> {
            calls.incrementAndGet();
            return 15_000L;
        };
        CheckoutQuoteService service = new CheckoutQuoteService(source);

        assertThrows(IllegalArgumentException.class,
                () -> service.quote(-1L, "LOCAL"));
        assertThrows(IllegalArgumentException.class,
                () -> service.quote(100L, " "));
        assertEquals(0, calls.get());
    }

    @Test
    void rejectsInvalidFeeAndOverflow() {
        CheckoutQuoteService invalid = new CheckoutQuoteService(
                zone -> -1L);
        assertThrows(IllegalStateException.class,
                () -> invalid.quote(100L, "LOCAL"));

        CheckoutQuoteService overflow = new CheckoutQuoteService(
                zone -> 1L);
        assertThrows(ArithmeticException.class,
                () -> overflow.quote(Long.MAX_VALUE, "LOCAL"));
    }
}
```

These tests verify **summation, invalid inputs, invalid return values, and integer overflow** without spinning up an HTTP server. They cut manual testing costs during logic edits. However, a fake `ShippingFeeSource` does not prove the real HTTP fee source returns the right structure, unit, and error codes; that part must be protected at the adapter via appropriate contract or integration tests.

### Tests Should Be Independent of Implementation Choices

A test asserting "`http.fetchShippingFee()` was called exactly once" can couple tightly to implementation details when the contract only requires the right total. Once caching is added, some requests no longer call HTTP while behavior remains right. Tests should assert **promises that genuinely must hold**; internal calls should only be verified if their frequency or side effects are part of the contract.

### Characterization Tests When Legacy Code Is Unclear

For untested legacy code, before refactoring you can record cases of **currently observed behavior** (*characterization tests*). The purpose is detecting unintended shifts during migration.

However, characterization tests **do not confirm legacy behavior is business-correct**. If legacy code miscalculates a threshold fee, a test recording the wrong value should only serve as a clearly labeled migration tool; once true requirements are confirmed, add contract tests and fix the bug separately.

## 5. Dependency Debt: Risk Outside Code Written by the Team

A Java application uses a JDK, frameworks, libraries, and build plugins. Each dependency can pull in **transitive dependencies**. As they age or turn incompatible, change and incident-handling costs can rise even if application code barely changes.

### Forms of Dependency Debt to Distinguish

- **Unsupported libraries:** no patches or new compatibility guidance.
- **Versions too far behind upgradable releases:** each major upgrade brings large API and behavior changes.
- **Unobserved transitive dependencies:** one library pulls in many components nobody knows are present.
- **Version conflicts:** two dependency branches require incompatible versions of the same library.
- **Non-reproducible builds:** dynamic versions or artifact resolution cause two builds of the same commit to yield different dependency graphs.
- **App code tied directly to library-specific APIs:** switching providers requires wide edits across business logic.

Not every old version has an exploitable vulnerability. Conversely, a "latest" library version is not automatically safe or compatible. Evaluate **actual version, runtime environment, exploit paths, support status, and upgradability**.

### Direct and Transitive Dependencies

```mermaid
flowchart TD
    APP["Java Application"] --> A["HTTP Client A"]
    APP --> B["Framework B"]
    A --> C["JSON Library C"]
    B --> C
    B --> D["Logging Library D"]
```

A fix in JSON library C may require assessing impact across both A and B. Reviewing only the direct `implementation(...)` list is therefore insufficient.

### Identification and Handling Process

1. **Inventory current dependencies.** Include direct, transitive, JDK, runtime, and build plugins where relevant; use dependency reports or SBOMs.
2. **Determine support status and risk.** Check vendor advisories, API changes, security notices, and support policies.
3. **Assess actual exposure.** An advisory does not automatically mean every app using the library is exploitable; inspect version, configuration, and relevant call paths.
4. **Choose an upgrade path.** Upgrade in sensible groups; avoid swapping the entire runtime and framework simultaneously if root causes become hard to isolate.
5. **Run tests across boundaries.** Unit, adapter contract, integration, schema, serialization, and affected operational scenarios.
6. **Evaluate rollback readiness.** When protocols or schemas change, is reverting to the previous version still safe?
7. **Remove unused dependencies.** Do not only bump versions; shrinking the dependency surface can also be a goal.

### Example Inspection Command, Not Required to Run in This Lesson

For a Gradle project, inspect a dependency in the runtime configuration:

```shell
./gradlew dependencyInsight --dependency example-client --configuration runtimeClasspath
```

This is an **illustrative command**: `example-client` is a placeholder to replace with a real dependency, and `runtimeClasspath` may vary by module. Other toolchains (Maven, SBOM managers) have equivalent commands. Dependency graph output only tells you what is used; it **does not by itself prove** the code is safe or compatible.

### Do Not Fix Dependency Debt by Disabling Checks

If an upgrade breaks tests, disabling tests, suppressing warnings, or turning off signature/integrity checks just to make the build green usually **shifts debt from dependencies into testing and supply-chain security**.

Instead, identify whether failures stem from API changes, altered behavior, new configuration, unsuitable test data, or genuine regressions. Deferring an upgrade can be reasonable for a time, provided you record **risk level and review deadline**, rather than merely "later."

## 6. Knowledge Debt: A System Is More Than Source Code

A system can have clean code and good tests yet remain hard to maintain if key decisions are unrecorded. Examples:

- Only one person knows why a certain payment transaction type must not be retried.
- A fee threshold sits in configuration, yet nobody knows who approved it.
- The data recovery runbook references old table names; only during an outage is it discovered unusable.
- Newcomers do not know which service owns customer data or how to release compatible APIs.
- Meetings keep re-arguing previously settled decisions that lack recorded rationale or trade-offs.

**Knowledge debt** is the cost and risk caused by development/operations information being **hard to find, outdated, oral-only, or unowned**.

### Missing Documentation Is Not Always Debt

A small helper with clear naming and tests may not need a dedicated doc page. Long documentation that repeats code or is outdated is more dangerous than having none.

Information should be documented when it **cannot be safely inferred from code alone**, or when others need it to make decisions:

| Knowledge Type | Examples to Record | Typical Appropriate Location |
| --- | --- | --- |
| **Public contract** | Inputs, outputs, error codes, states, and limits. | API spec, JavaDoc, contract tests. |
| **Business invariants** | Why fees cannot be negative, when price is locked. | Domain types, tests, concise business docs. |
| **Architectural rationale** | Why synchronous calls were chosen over events for payments. | Architecture Decision Record (ADR). |
| **Operational procedures** | Shedding load or recovery steps when upstream fails. | Runbooks with appropriate access control. |
| **Dependencies and ownership** | Which service owns a schema, who approves contract changes. | Service catalog, module ownership. |
| **Build/release process** | Build commands, environments, rollback conditions. | Verified developer guides and CI/CD configs. |

**Key principle:** record the right information for the **right audience**, where they look, with a way to verify it remains valid.

### ADRs: Record the Decision, Not Just the Outcome

A short ADR might read:

```markdown
# ADR-007: Decouple Shipping Fee Source from Quoting Logic

Status: Accepted
Date: 2026-11-16

## Context
Quoting logic instantiates the HTTP client directly. Business tests need network
access and changing providers forces edits to the total-calculation class.

## Decision
CheckoutQuoteService depends on ShippingFeeSource.
The HTTP adapter implements this contract in the infrastructure layer.

## Rationale and Trade-Offs
Unit tests are decoupled from network; adds one interface and wiring.
No change to the external quoting API contract.

## Consequences and Verification
Test values, invalid inputs, and overflow at the application layer.
Test HTTP mapping/status/timeouts at the adapter.

## Review When
Multiple currencies are introduced or price-locking rules change.
```

This is a **hypothetical example document**, not a decision approved by a specific organization. ADRs should carry statuses such as *Proposed*, *Accepted*, *Superseded* by convention and link to replacements when decisions change. Do not erase historical rationale just to make docs look "clean."

### Avoid Creating New Documentation Debt

Documentation can drift from code (*documentation drift*). Therefore:

- Assign an owner to important docs or runbooks.
- Tie docs to executable tests/contracts where fitting.
- Review documentation within the same change that affects behavior.
- State version, feature flag, and environment scope when needed.
- Rehearse high-risk runbooks; do not merely read them and assume they work.
- Never put passwords, tokens, or sensitive data into ADRs/runbooks for "operational convenience."

Knowledge should be **shared and verifiable**, not merely shifting dependency from one person onto a forgotten document.

## 7. Four Debt Types Interacting in a Java Change

Suppose a team is tasked with replacing the shipping fee provider:

| Current State | What Happens When Swapping the Provider |
| --- | --- |
| **Design:** service instantiates SDK across multiple classes. | Must swap SDK APIs across multiple files; risk of missing branches. |
| **Testing:** tests only check positive totals. | Hard to tell if conversion miscalculates price or currency; manual checks needed. |
| **Dependencies:** old SDK pulls in an old serializer. | Upgrading one SDK alters the dependency graph and data parsing. |
| **Knowledge:** timeout and retry handling are undocumented. | Implementer may default to retrying errors despite side effects. |

Simply swapping the SDK leaves the rest of the risk loop intact. A more systematic plan:

1. Confirm the contract and mandatory invariants: currency units, thresholds, errors, and side effects.
2. Write tests for critical behaviors before swapping infrastructure.
3. Introduce a clear-purpose port/adapter boundary if it narrows change scope.
4. Upgrade the dependency and verify JSON mapping, errors, and timeouts in the adapter.
5. Document retry, currency, and rollback decisions; update runbooks.

Not every change needs all five steps at full depth. Verification depth should match risk; yet **a good change should reduce at least one root cause, rather than shifting debt elsewhere**.

## 8. How Do You Know a Debt Item Deserves Priority?

A technical debt backlog holds dozens of items: "refactor class X," "rewrite tests," "upgrade framework." Without impact and evidence, ordering them is hard.

### Prioritize by Cost and Risk

A structured discussion considers:

1. **Impact:** does the debt affect money, data, security, availability, or team velocity?
2. **Touch frequency:** is the code area edited often or plagued by recurring bugs?
3. **Incurred surcharge:** how much extra effort, manual testing, or incident work does each change add?
4. **Delay risk:** will end-of-support dependencies, staff turnover, compatibility deadlines, or traffic growth worsen the issue?
5. **Paydown cost:** can it be tackled in small steps; does it need data migration or public contract changes?
6. **Strength of evidence:** are there concrete numbers/failure cases, or just a feeling the "code looks messy"?

### Sample Priority Matrix

| Illustrative Debt Item | Evidence | Potentially Reasonable Priority |
| --- | --- | --- |
| Refund flow lacks timeout retry tests. | Handles critical transactions; idempotency unverified. | High because error consequences can be severe. |
| An authentication library reached end of support. | Vendor announced EOL; app uses it at auth boundary. | High; evaluate upgrade roadmap and early mitigations. |
| Quoting requires editing five files together for one rule. | Several recent PRs touched all five files and missed tests once. | Medium/high depending on frequency and impact. |
| A helper has six parameters yet clear meaning and rarely changes. | No bugs or repeated edits related to it. | Low; may not need refactoring yet. |
| DB connection-loss runbook is outdated. | Game-day drill failed; recovery time dragged out. | High if it impacts production recovery. |

These levels are **illustrative qualitative assessments**. No scoring table or formula replaces judgment grounded in the real system context.

### Estimating "Interest" per Change

Suppose a team observes that updating a fee rule incurs an average of **2 hours of extra work** because multiple copies must be updated. If the same change happens **10 times per year**, a rough estimate is:

```text
Expected extra cost based on observation
    ≈ 2 hours/change × 10 changes/year
    ≈ 20 hours/year
```

This is an **illustrative estimate** built on assumptions, not a certain forecast or complete ROI calculation. Future change counts can vary; per-edit cost fluctuates; bug risk, review, delayed opportunities, and refactor effectiveness must also be weighed.

A debt item with small "time interest" still takes high priority if a single bug results in data loss, leaked secrets, or duplicate transactions.

## 9. Recording Debt as an Actionable Item

Poor entry:

> "Checkout code is awful, must rewrite."

It states no specific bug, impact, or completion criteria.

A useful template:

| Field | Example Content |
| --- | --- |
| **ID** | `DEBT-CHECKOUT-07`. |
| **Debt type** | Design + testing. |
| **Location** | `CheckoutService` and shipping fee adapter. |
| **Symptoms** | Every fee change edits multiple classes; unit tests require network. |
| **Evidence** | Two recent edits caused regressions from missed branches; tests fail offline. |
| **Impact** | Longer dev time; risk of miscalculating totals when swapping fee source. |
| **Suspected cause** | Business code directly instantiates and uses the HTTP client. |
| **Proposal** | Extract `ShippingFeeSource`, add value and error tests, adapter contract tests. |
| **Trade-offs** | Adds one interface and wiring; public API unchanged. |
| **Owner** | Assigned module owner/team. |
| **Definition of Done** | Tests run offline; swapping fee source only edits adapter/wiring; API behavior preserved. |
| **Review point** | Before the next provider switch or planning cycle. |

Completion criteria should be **observable outcomes**, not "refactored cleanly." For instance, "no need to edit the pricing class to swap adapters" is far more verifiable than "better architecture."

### What Signals Can Be Used?

| Signal | What It Suggests | Limitations |
| --- | --- | --- |
| Files often changing together. | Coupling or duplicated rules. | Large feature changes can legitimately edit many files. |
| Branch coverage, mutation testing. | Gaps in tests and assertion quality. | High coverage does not prove every contract is right. |
| Flaky-test rate, CI duration. | Test debt and slow feedback. | Must separate infra causes from test design. |
| Dependency age/support/advisories. | Dependency debt and update risk. | Old libraries do not automatically have exploitable flaws. |
| Onboarding duration, repeated questions. | Knowledge debt. | Can also reflect organizational factors beyond docs. |
| Bug fix time, rollback rate. | Debt "interest" and operational risk. | Many other factors also influence these. |

**Do not optimize a number until you lose sight of the real goal.** Pushing coverage to 100% with weak assertions, silencing all dependency alerts via suppressions, or writing hundreds of unused doc pages can polish dashboards without reducing actual debt.

## 10. Choosing an Appropriate Paydown Strategy

Not every debt item requires "rewriting the system."

### Pay Down When Touching the Code Area

When modifying a feature in a class with duplicated logic, you can pair a **small tested refactor** with the needed change. This fits when extra cost is small, boundaries are clear, and tests suffice to guard behavior.

For example, when adding a new fee zone, first unify shared fee rules into one policy and add boundary tests. Still, keep **behavior-preserving refactors** and **business changes** reviewable/rollbackable as distinct steps when risk is high.

### Planned Debt Reduction Cycles

When upgrading frameworks, replacing EOL libraries, or breaking large module cycles, dedicated work with clear goals, verification milestones, and budget may be needed.

Include intermediate steps with standalone value:

- Write characterization and contract tests.
- Migrate one consumer to the new interface.
- Bring dependency versions onto a supported branch.
- Update a runbook and rehearse it.

Avoid long "full rewrite" projects with **no milestones proving risk has dropped**.

### Accept Debt Intentionally

Sometimes it should not be addressed immediately because:

- The code area is scheduled for retirement.
- Current refactoring cost exceeds expected benefit over remaining lifetime.
- External contracts need to stabilize to avoid rework.
- Risk exists, yet usage limits and temporary mitigations are in place.

**Accepting debt does not mean forgetting it.** Document rationale, review conditions, and an owner. If the debt involves an actively exploited flaw or urgent data-loss risk, use incident response rather than claiming "the debt isn't due yet."

## 11. A Step-by-Step Debt Reduction Plan for Java

Suppose the goal is reducing debt in the quoting flow described earlier:

```mermaid
flowchart TD
    A["Confirm current behavior and risks"] --> B["Write value/boundary and error tests"]
    B --> C["Extract ShippingFeeSource port"]
    C --> D["Migrate callers, keep external API stable"]
    D --> E["Upgrade and test HTTP adapter"]
    E --> F["Write ADR, update runbook"]
    F --> G["Re-evaluate against completion criteria"]
```

### Step 1 — Confirm the Contract

Before editing code, know:

- What unit do goods and shipping fees use, and are they the same currency?
- Does 0 mean truly free shipping or an upstream error?
- On upstream timeout, does the system error out or fall back; is stale data allowed?
- Are there any side effects when "just calculating a quote"?
- Must the quoting API keep its current schema and error codes?

This is where **knowledge debt** surfaces. If these questions lack answers, extracting classes too early may cement a misunderstood contract.

### Step 2 — Establish Test Evidence

Write tests against the contract rather than HTTP client internals. Test values, invalid inputs, upstream errors, overflow, and serialization/deserialization failures if needed. Separate:

- Unit tests for calculations and policies in `CheckoutQuoteService`.
- Adapter/contract tests for HTTP request-response, currency, and timeouts.
- Integration tests for behavior relying on real data or transactions.

**Do not turn "current-behavior tests" into business requirements** when legacy code is suspected wrong.

### Step 3 — Swap One Boundary, Not Everything at Once

Have `CheckoutQuoteService` accept `ShippingFeeSource`, keeping the HTTP adapter in the infrastructure layer. At startup, instantiate the implementation and pass it to the service. If using a DI framework, the principle is the same; no specific framework is required.

### Step 4 — Upgrade Dependencies and Verify

Check client version, error handling, serialization, timeouts, pooling, and TLS config against the contract. Run adapter tests with appropriate stubs, then integration tests where possible. Never use mocked unit test results to conclude a real HTTP provider remains compatible.

### Step 5 — Turn Knowledge into Usable Assets

Write a short ADR on dependency direction and trade-offs, update integration examples, upstream error handling guides, and rollback plans. Link executable parts to tests or CI to reduce documentation drift.

### Step 6 — Evaluate Whether Debt Really Decreased

Verifiable criteria:

| Before | Expected After | How to Verify |
| --- | --- | --- |
| Unit tests need live HTTP. | Quoting logic tests offline. | Run `CheckoutQuoteServiceTest` without starting an HTTP server. |
| Swapping providers edits business service. | Only adapter/wiring changes if contract holds. | Swap in another fake/adapter in a test build. |
| Unclear who owns timeout logic. | Error contract has owner and tests. | Inspect ADR/contract tests and simulate timeout scenario. |
| Old dependencies untracked. | Inventory with versions, support status, upgrade path. | Review dependency report and upgrade test results. |
| Currency rules only oral. | Units and bounds documented and tested. | Value tests, adapter mapping, and contract docs. |

If you merely move the HTTP client into another class while every service still imports old SDK DTOs and tests remain happy-path only, you may have **relocated debt** without solving the root cause.

## 12. Prevent New Debt from Accumulating Faster Than Paydown

Debt reduction will not last if every new feature repeats the same debt-creating habits.

### Development-Time Guardrails

1. **Review responsibility boundaries:** business modules should not know HTTP/DB details without clear reason.
2. **Add tests for real risks:** boundary inputs, states, errors, side effects, and external contracts.
3. **Check dependencies in CI:** know what new components enter and watch major version shifts.
4. **Record unusual decisions:** why a temporary path was chosen, what debt is accepted, and review triggers.
5. **Maintain ownership:** know who owns modules, runbooks, and contracts.
6. **Track trends over time:** test duration, flakiness, recurring bugs, and upgrade costs.

Do not turn everything into a hard gate. Small projects can start with a review checklist and a few reliable checks; projects with heavy security or transaction consequences need stronger automated constraints.

### Avoid Creating "Process Debt"

If the process requires filling out a long form for every minor change, docs quickly become box-ticking. Focus on **information that drives decisions and verification**: what is being traded off, who is affected, when to review, and what evidence proves the issue resolved.

## 13. Common Misconceptions

**"Technical debt is just bad code."** Debt also lives in unreliable tests, hard-to-upgrade dependencies, and unpreserved operational knowledge.

**"More interfaces means less debt."** Unnecessary abstractions carry costs too. Extract only when it creates a meaningful boundary and shrinks change impact.

**"High test coverage means zero test debt."** Tests can execute many lines with weak assertions, skip integration failures, and flake easily.

**"Old libraries automatically have vulnerabilities."** Verify advisories, versions, usage paths, and actual support; do not equate age with exploitability.

**"Upgrading every dependency to latest removes debt."** API breaks, compatibility risks, and new test needs can arise. The goal is supported, fitting versions with safety evidence.

**"Writing lots of docs pays off knowledge debt."** Unowned, inaccessible, or out-of-sync docs merely shift dependency from people to paper.

**"Debt is always due to careless developers."** Debt can be an intentional trade-off or the result of changing requirements and environments.

**"We must pay off all debt before building features."** Unrealistic for most systems. Prioritize by impact and weave debt reduction into areas undergoing change.

**"A full rewrite guarantees zero debt."** Rewrites can lose domain knowledge, introduce new bugs, and delay value. Verification milestones and transition costs are essential.

**"Debt is closed when the ticket moves to Done."** You must prove behavior, upgradability, or change cost improved against acceptance criteria.

## 14. Checklist for Evaluating a New Debt Item

When encountering confusing code or a tool warning, answer:

1. **What is the specific issue?** Design, testing, dependencies, knowledge, or a combination?
2. **Is it a bug needing immediate fixing?** Are contracts violated, data lost, or urgent security risks present?
3. **What costs are incurring?** Edit time, manual tests, incidents, on-call, or JDK upgrade roadmap?
4. **Is there evidence?** Repeated PRs, flaky tests, advisories, failed runbook drills, or user feedback?
5. **What happens if unfixed?** Over the next three months, are changes, traffic spikes, support deadlines, or handovers coming?
6. **Which boundary is enough to reduce debt?** Can fixing one rule owner, adding tests, or adding an adapter suffice instead of rewriting?
7. **What are the side effects of fixing?** API compatibility, data migrations, build, environment, and rollout risk?
8. **How to verify completion?** Which tests, metrics, or maintenance tasks will prove improvement?
9. **Who owns it and when to review?** If deferring intentionally, rationale and date must be explicit.
10. **How to prevent re-accumulation?** Which review rules, tests, dependency policies, ADRs, or process improvements help?

## 15. Self-Check Questions

**Question 1.** A Java class instantiates an HTTP client itself and is hard to test offline. Is this technical debt?

*Hint:* It can be design debt if the structure makes provider swaps costly or error-prone; it can also create test debt. Look for evidence of cost/risk rather than just spotting the `new` keyword.

**Question 2.** A project has 90% line coverage but never tests payment timeouts after the provider already processed the charge. Why might test debt still exist?

*Hint:* Coverage does not prove all contracts or critical failure cases are verified. Risk of retries creating duplicate transactions may remain untested at the integration level.

**Question 3.** A library has not been upgraded in years yet remains vendor-supported and works correctly. Must it be replaced immediately?

*Hint:* Do not judge by age alone. Assess support lifecycle, advisories, usage scope, upgradability, and cost of delay.

**Question 4.** A data recovery runbook is known only by word of mouth and has not been re-tested since a schema change. What kind of debt is this and why is it dangerous?

*Hint:* Knowledge debt; recovery time depends on individuals and unverified instructions, risking wrong actions during real incidents.

**Question 5.** Separating quoting logic from the HTTP adapter without adding tests or updating retry decisions—is that enough to resolve all related debt?

*Hint:* Not yet. Design debt may drop, but test and knowledge debt remain; adapters and dependencies still need verification.

**Question 6.** Why is a backlog item "Refactor checkout cleanly" harder to prioritize than one with evidence and completion criteria?

*Hint:* Impact, cost, risk, and target outcome are unknown. Clarifying hard-to-change behaviors, approach, and verification enables evidence-based decisions.

**Question 7.** A temporary decision is recorded in an ADR with a review date. Does that mean it is no longer debt?

*Hint:* Not quite. Documenting makes it **managed debt**, not zero cost. Address or consciously accept it based on benefit/risk.

## Takeaways

- **Technical debt lives not only in code**, but also in design, testing, dependencies, and the knowledge needed for maintenance/operations.
- **Principal and "interest" are useful metaphors** for remediation cost and ongoing cost over time; do not treat them as exact financial figures.
- **Debt types amplify one another**: tight design makes library upgrades hard, missing tests make changes risky, missing knowledge slows both down.
- **Measure by real impact and evidence**: edit frequency, recurring bugs, flakiness, support status, and recoverability; do not merely count smells, coverage, or tickets.
- **Incremental, verifiable paydown** is usually safer than milestone-free rewrites; accepted debt still needs an owner and review point.
- **The ultimate goal is lowering future cost and risk of change** while keeping current business contracts intact.

**Decision question:** "If this issue stays unfixed, which upcoming changes become slower or more dangerous; and what evidence shows the proposed fix actually reduces that cost/risk?"
