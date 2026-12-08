# Turning Conventions Into Examples and Easy-to-Browse Documentation

A coding convention creates value only when people working with the codebase **know the convention exists, understand when it applies, and can follow it correctly**. Saying "write clear names" is rarely enough for two developers to make identical choices. Conversely, a short document with right/wrong examples, rationale, and links to sample code lets newcomers apply it right away without guessing what reviewers want.

This lesson belongs to the **Conventions and Consistency** chapter of **CODE_QUALITY_FUNDAMENTALS**. Per the module's goal, conventions should support source code that is **reliable, understandable, and changeable**, rather than merely making every file look visually alike. The topic focuses on turning conventions into **executable examples**, **documentation searchable right when needed**, and **processes that stay aligned with real code**.

## 1. Why "We Agreed in the Team" Is Still Not Enough

Imagine a team agreed on "consistent error handling". When a new requirement arrives, three people might implement it very differently:

- The first catches every exception and returns `null`.
- The second throws `IllegalArgumentException` for both invalid input and database failures.
- The third returns a result object with an explicit status while letting I/O errors propagate to the orchestrator layer.

All three may believe they follow "consistent error handling", because the agreement never answered **which errors, at which boundary, and what information must be preserved**.

A useful convention must solve three problems:

1. **Discoverability:** authors know where to find guidance without asking colleagues.
2. **Understandability and actionability:** examples show expected behavior and when it does not apply.
3. **Verifiability:** reviews or tools can spot important deviations, and maintainers know how to handle intentional exceptions.

Conventions are not just for cutting debates in code reviews. They also serve as a **working contract** helping future maintainers predict structure, logic placement, naming, and error handling.

## 2. Which Kinds of Conventions Should Be Expressed With Examples?

Not all conventions have equal impact.

| Convention kind | Common questions | Impact when inconsistent |
| --- | --- | --- |
| **Formatting** | How are indentation, braces, and wrapping done? | Noisy diffs, wasted review time |
| **Naming** | How are classes, methods, constants, units, and domain concepts named? | Hard to read, easy to misread meaning |
| **Structure** | Where do business rules live; which layer owns I/O adapters? | Circular dependencies, changing one thing touches many places |
| **Data contracts** | How are `null`, missing data, boundary values, and mutable objects handled? | Wrong behavior, state bugs, or duplicate validation |
| **Error handling** | How are input errors, business rejections, and infrastructure failures classified? | Lost causes, wrong retries, inconsistent responses |
| **Testing** | How are tests named, which boundaries must be tested, when to use fakes? | Hard-to-read tests, high coverage that misses bugs |
| **Logging and security** | What goes in logs, which secrets stay out, where are permissions checked? | Data leaks, hard diagnostics, missing controls |
| **Docs and decisions** | When rules change, what gets updated and where are reasons recorded? | Stale docs contradicting code |

For **formatting**, a formatter is usually the best enforcement source. For **business rules and responsibility boundaries**, documentation needs examples, rationale, and tests; a formatter cannot decide when VIP customers receive discounts.

**Principle:** invest documentation and checks proportionate to the consequence of getting it wrong. No need for pages explaining every space, yet clarify rules prone to data bugs, authorization gaps, or accidental feature breakage.

## 3. What Components Should a Good Convention Entry Have?

Example convention: **money values in the problem domain must state units clearly**.

A record can be as brief as:

~~~markdown
### JAVA-NAMING-04 — Currency Names Include Units

Scope:
- Java code in pricing and order components.

Convention:
- For money represented as whole VND integers, names include the Vnd suffix.
- Use business-meaningful names: subtotalVnd, shippingFeeVnd.
- Avoid amount or price when unit and role are unclear.

Do:
    long shippingFeeVnd = 30_000L;

Avoid:
    long fee = 30_000L;

Reason:
- Reduces confusion among VND, cents, and other monetary values.
- Readers see the unit right at the usage site.

Limits:
- Does not replace a Money model when supporting multiple currencies and rounding rules.

Verification:
- Code review and unit-conversion boundary tests.

Owner / review cadence:
- Payments domain owning team; revisit when adding another currency.
~~~

For most conventions, include at minimum:

- **Title and scope:** which language, module, component kind, or scenario it governs.
- **Affirmative rule:** state clearly what to do; avoid vague slogans like "write clean code".
- **Do and avoid examples:** brief, contextual, showing the exact difference.
- **Reason:** tie to reliability, understandability, changeability, or real risk.
- **How to verify:** formatter, linter, tests, review, or architecture checks.
- **Exceptions and review trigger:** when the rule does not fit and who decides.

Do not force every entry to have the same length. A formatting rule can simply link to formatter config; an authorization rule must express business conditions and negative test examples.

## 4. Writing Contrastive Examples: One Problem, Two Approaches

Good examples show readers **the effect of the convention**, rather than merely slapping "bad" and "good" labels.

### 4.1. Naming by Meaning and Unit

Unclear example:

~~~java
long p = 500000;
long x = p / 10;
return p - x;
~~~

Readers cannot tell whether `p` is list price, total, or deposit; nor do they know the unit or discount rule.

Clearer expression:

~~~java
long subtotalVnd = 500_000L;
long vipDiscountVnd = subtotalVnd / 10;
long amountAfterDiscountVnd =
        subtotalVnd - vipDiscountVnd;
return amountAfterDiscountVnd;
~~~

This alone does not fix all business bugs: you still must check **when** a customer gets 10% off, whether numeric types fit, and whether rounding rules are acceptable. Yet clear names help readers and reviewers ask the right questions.

### 4.2. Rules for Handling Invalid Data

Example that masks errors:

~~~java
static long calculateTotal(long amountVnd) {
    if (amountVnd < 0) {
        return 0L;
    }
    return amountVnd;
}
~~~

This snippet silently converts negative values to 0. If business rules forbid negatives, invalid input is obscured and reports may be wrong.

An illustrative convention could be **"detect invariant-violating input at the domain boundary; never silently substitute another domain-meaningful value"**:

~~~java
static long calculateTotal(long amountVnd) {
    if (amountVnd < 0) {
        throw new IllegalArgumentException(
                "amountVnd must not be negative");
    }
    return amountVnd;
}
~~~

Throwing `IllegalArgumentException` is not mandatory everywhere. An API may return a coded error; a batch job may record an error row and continue. What needs consistency is **the invalid-data policy**, expressed at the right boundary—not banning every other feedback mechanism.

### 4.3. Behavioral Test Naming

Uninformative name:

~~~java
@Test
void testPrice1() {
    assertEquals(0L, ShippingPolicy.feeVnd(500_000L));
}
~~~

Behavior-expressing name:

~~~java
@Test
void waivesShippingAtExactThreshold() {
    assertEquals(0L, ShippingPolicy.feeVnd(500_000L));
}
~~~

Readers immediately see this tests **the exact threshold**, so if it fails after a policy change they know which scenario broke. The value `500_000L` and expected outcome must come from the specification, not copied from a potentially buggy production expression.

### 4.4. Putting "Avoid" Examples in Proper Scope

An absolute ban on `null` can confuse a team working with libraries or contracts that use missing values. Instead of writing "never use null", write:

> Within core domain methods, required inputs must be validated; when missing data is a valid state, model it explicitly via an appropriate type or result. In adapters, `null` from external libraries may be accepted yet must be mapped to the domain contract before passing inward.

Examples should show **applicability conditions**, **data flow**, and **where exceptions live**. The clearer a convention's scope, the less readers have to guess.

## 5. Complete Example: A Convention Expressed With Java and Tests

Suppose team docs state:

> "Data used for order totals must have clear names and units, be immutable after intake; invalid data is rejected; monetary addition and multiplication must detect overflow; calculation logic has no I/O dependencies."

This is an **illustrative convention** for the lesson, not a default policy for every project. To make it actionable, documentation should show input, processing, and tests together.

### 5.1. Data Model

Java 17 example:

~~~java
import java.util.List;
import java.util.Objects;

record OrderLine(String sku, long unitPriceVnd, int quantity) {
    OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                    "unitPriceVnd must not be negative");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
    }
}

record OrderDraft(String requestId, List<OrderLine> lines) {
    OrderDraft {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException(
                    "requestId is required");
        }
        Objects.requireNonNull(lines, "lines");
        lines = List.copyOf(lines);
    }
}
~~~

Choices reflecting the convention:

- **`unitPriceVnd`:** name states both role and unit.
- **`OrderLine`, `OrderDraft`:** data grouped by domain concepts rather than HTTP or database classes.
- **Compact constructors:** enforce invariants at construction time.
- **`List.copyOf`:** prevents callers from mutating list structure after `OrderDraft` creation while rejecting `null` elements.

Here `OrderLine` holds immutable fields, so structural list copying is sufficient. If elements held mutable references, a **shallow copy** would not guarantee deep immutability. Also, the example allows an empty list with total 0; real business rules must confirm that condition before adopting it.

### 5.2. Calculation Logic

~~~java
import java.util.Objects;

final class OrderTotalCalculator {
    static long subtotalVnd(OrderDraft order) {
        Objects.requireNonNull(order, "order");

        long subtotalVnd = 0L;
        for (OrderLine line : order.lines()) {
            long lineTotalVnd = Math.multiplyExact(
                    line.unitPriceVnd(), (long) line.quantity());
            subtotalVnd = Math.addExact(subtotalVnd, lineTotalVnd);
        }
        return subtotalVnd;
    }
}
~~~

The calculation reads no files, makes no network calls, and writes no database; results depend strictly on inputs. **`Math.multiplyExact`** and **`Math.addExact`** throw `ArithmeticException` on `long` overflow instead of silently producing wrong totals.

This function illustrates **conventions on responsibility boundaries and data safety**, not a requirement that every calculation be `static`. If pricing rules depend on configuration, use an object supplied with an immutable policy and explicit inputs.

### 5.3. Tests Expressing the Convention's Intent

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    @Test
    void sumsLineTotalsInVnd() {
        OrderDraft order = new OrderDraft(
                "REQ-01",
                List.of(
                        new OrderLine("A", 120_000L, 2),
                        new OrderLine("B", 30_000L, 1)));

        assertEquals(270_000L,
                OrderTotalCalculator.subtotalVnd(order));
    }

    @Test
    void rejectsNegativeUnitPrice() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderLine("A", -1L, 1));
    }

    @Test
    void detectsOverflow() {
        OrderDraft order = new OrderDraft(
                "REQ-02",
                List.of(new OrderLine("A", Long.MAX_VALUE, 2)));

        assertThrows(ArithmeticException.class,
                () -> OrderTotalCalculator.subtotalVnd(order));
    }

    @Test
    void keepsSnapshotWhenCallerChangesOriginalList() {
        List<OrderLine> original = new ArrayList<>();
        original.add(new OrderLine("A", 10_000L, 1));

        OrderDraft order = new OrderDraft("REQ-03", original);
        original.clear();

        assertEquals(10_000L,
                OrderTotalCalculator.subtotalVnd(order));
    }
}
~~~

The test suite clarifies **business outcomes**, **invalid data**, **overflow**, and **list ownership**. Thus, documentation examples show not just presentation style, but also **how to verify the rules**.

This snippet targets Java 17 and JUnit 5. When placing into real project docs, confirm the corresponding Java version, libraries, package layout, and business rules. Never copy an example assuming it automatically covers constraints like multi-currency, transactions, or authorization.

## 6. Easy-to-Browse Docs Must Answer Questions in Few Steps

A convention has little value if readers must open ten pages and ask several people just to locate an example.

An **illustrative** doc structure for a Java repository:

~~~text
README.md
CONTRIBUTING.md
docs/
  conventions/
    README.md
    java-style.md
    domain-boundaries.md
    errors-and-logging.md
    testing.md
    exceptions.md
  decisions/
    ADR-001-sample.md
~~~

This is merely an organizational pattern; projects do not need these exact folder names, nor does it imply workers should create these files. What matters is a **visible entry point** and pages answering reader questions by topic.

### 6.1. The Entry Page Is a Map, Not a Copy of Everything

Example content of `docs/conventions/README.md`:

~~~markdown
# Java Development Conventions

Start from:
- Formatting and naming: java-style.md
- Domain logic / I/O boundaries: domain-boundaries.md
- Error handling and logging: errors-and-logging.md
- Writing tests: testing.md
- Approved exceptions: exceptions.md

Pre-PR checks:
- Run the repository's configured formatter/linter commands.
- Run relevant tests.
- Use the PR checklist when modifying rules or public APIs.

If a rule does not fit:
- State rationale clearly and propose a rule change or scoped exception.
- Do not disable checks broadly on your own.
~~~

This page **routes readers**, without duplicating detailed content from child pages. When the same rule is maintained independently in README, wiki, and team docs, updates easily leave three conflicting versions.

### 6.2. Detail Pages Should Flow From Question to Example

An error-handling guide might organize as:

1. **When it applies:** at API, use-case, domain, or adapter boundaries.
2. **Core rules:** how invalid input, business errors, and infrastructure failures are classified.
3. **Do/avoid examples:** Java code with clear error messages.
4. **How to verify:** required tests and supporting tools.
5. **Exceptions:** e.g., an adapter translating external library errors.
6. **Related links:** retries, logging, transactions, or ADRs.

Someone fixing an API bug should go straight to **error-handling rules** instead of reading the entire architecture manual.

### 6.3. Page Titles and Tables of Contents Match Common Questions

Prefer titles like **"Handling Missing Data"**, **"Naming Money and Time"**, and **"Choosing Unit vs. Integration Tests"** over `misc-01`, `best-practices-v2`, or "Other Topics". Readers and repository search will find the right spot easily.

Synonyms also help: "exception", "error", "failure", "`null`", "Optional". Still, avoid duplicating content just for keyword stuffing. Put a question/link index on the landing page instead.

## 7. Keeping Examples Short Without Misleading Readers

A few-line snippet is easy to copy, yet omitting too many assumptions can teach the wrong rule.

A documentation example should answer:

- **Language and version:** Java 17 or another version?
- **Inputs and contract:** can parameters be `null` or negative, and what units apply?
- **Expected behavior:** does the snippet illustrate formatting only or also business logic?
- **Dependencies:** JDK only, JUnit, SLF4J, or another library?
- **Limitations:** does the sample omit auth, transactions, monitoring, or full error handling?
- **Verification:** are there tests or exact expected outputs?

An effective presentation pattern is **context -> unsuitable example -> suitable example -> why -> limits**.

### 7.1. Do Not Make the "Bad Example" Overly Extreme

If a bad example simultaneously uses poor names, has a bug, leaks data, and runs unsafe database queries, readers cannot tell **which issue is the focus of the convention**. Change as few details as possible to highlight one clear point.

Example explaining camelCase in Java:

~~~java
// Avoid if team convention uses camelCase for method names.
long calculate_total(long subtotalVnd) {
    return subtotalVnd;
}

// Prefer.
long calculateTotal(long subtotalVnd) {
    return subtotalVnd;
}
~~~

Both snippets show the naming difference without extra business logic. Of course, real method names must describe actual behavior; here the goal is **the naming rule**, not an architecture example.

### 7.2. Long Examples Need an Entry Point and Outcome

When multi-layer examples are needed, supply a diagram and reading order:

~~~mermaid
flowchart LR
    A[Input-receiving adapter] --> B[Orchestrating use case]
    B --> C[Domain business rules]
    C --> B
    B --> D[Persistence or output adapter]
~~~

Note explicitly that **arrows show runtime data flow**, not automatically source-code dependency direction. The goal is helping newcomers see where logic belongs and what to test—not forcing every small app into four layers.

### 7.3. Security Examples Must Not Pretend to Be Complete Solutions

Code showing only blank-input rejection **does not prove** an API is safe against injection, data exposure, or missing authorization. When illustrating security conventions, separate **input contract**, **parameter binding**, **object-level authorization**, and **runtime config** instead of lumping them under "validated".

Easy-to-browse docs must also stay honest about snippet limits; if code merely conveys an idea, label it "illustrative, not a complete production implementation".

## 8. Combining Documentation With Automated Tools

The strongest conventions pair **human-readable explanation** with **matching verification mechanisms**.

| Rule type | Supporting mechanism | Do not expect tools to solve |
| --- | --- | --- |
| Formatting | Project-configured formatter | Business meaning or correctness |
| Imports, names, common structure | Checkstyle, PMD, or equivalent linters if configured | That every variable name makes sense or every exception is justified |
| Selected Java bug and API patterns | Suitable static analyzer | Real-data risks or external contract errors |
| Package architecture rules | Architecture tests or dependency analyzers | Whether the boundary itself makes business sense |
| Behavioral contracts | JUnit 5, integration tests, contract tests | Unmodeled paths or failures |
| Secrets accidentally committed | Secret scanning within permitted scope | Every form of runtime or log data leak |
| Docs and links | Markdown/link checks, reviewing examples and commands | Whether explanations are clear and accurate |

### 8.1. Example Formatting Config to Curb Debates

A team may standardize a config like:

~~~ini
# Illustrative example, not automatically applied to the current project.
root = true

[*.java]
charset = utf-8
indent_style = space
indent_size = 4
end_of_line = lf
insert_final_newline = true
~~~

This is an **example of recording formatting rules**, not an assertion that this repository uses this config. For Java, the team's official formatter may govern further details like brace placement and wrapping; never hand-edit files to "match docs" when the codebase's formatter follows different rules.

Once tooling is consistent, docs only need **the run command and config location**. Never ask reviewers to spend time debating individual spaces that tools verify automatically.

### 8.2. Which Conventions Must Be Verified by Tests?

Rules about **correctness** often need behavioral tests, such as:

- Negative prices must be rejected.
- Fees are waived right at the threshold.
- Another tenant's data must never be returned.
- Retrying the same request does not create duplicate transactions per contract.

These rules cannot be protected by a formatter alone. In this lesson's example, `OrderTotalCalculatorTest` does not prove variable names look pretty—it proves **business invariants** tied to the team's coding standards.

### 8.3. Checks Should Only Block With Solid Grounds

If a linter warns and the team enforces **fail build**, distinguish error tiers:

- **Mandatory:** clear bugs, security flaws, data contracts, or agreed architectural rules.
- **Advisory:** context-dependent readability concerns needing review and allowing exceptions.
- **Auto-fix:** presentation formatting that preserves meaning.

Setting blocking thresholds too aggressively or enforcing groundless rules drives developers to disable tools. Conversely, checking nothing lets documentation fall into neglect. The aim is **controlling risk and lowering collaboration cost**, not maximizing warning counts.

## 9. One Canonical Source of Conventions, Multiple Paths to It

A codebase may have READMEs, wikis, issues, chat threads, onboarding docs, and code comments. The problem is not mentioning conventions in many places, but **having multiple places claim to be the canonical version with conflicting content**.

A sound management approach:

1. Pick **one canonical source** for conventions: usually version-controlled docs near the repo or a doc system with clear owners and edit history.
2. From READMEs, onboarding guides, or PR templates, **link** to the canonical source instead of copying full text.
3. When a rule spans multiple modules, document **applicability scope** and where exceptions belong.
4. Update examples, configs, and docs in the **same change** when contracts genuinely change.
5. Keep decision history when a new rule reverses a major architectural choice.

A helpful test for newcomers: "Starting from the project README, can you reach the error-handling convention in two or three clicks?" If not, docs may be accurate yet **hard to look up**.

### 9.1. Precedence When Sources Seem to Conflict

If formatter, docs, and a legacy file disagree:

- Check **active rules** and the tool configuration currently enforced in the project.
- Determine whether the legacy file is heritage code, an intentional exception, or pending migration.
- Never copy a snippet solely because it has existed for a long time.
- Upon finding a conflict, open an issue/PR updating docs or checks and record the decision.

Do not assume "newest code is always the standard". Recent code may have merged without thorough review; docs may also be outdated. Confirm with owners what counts as active convention.

## 10. Recording Exceptions to Preserve Reasoned Consistency

General conventions cannot cover every situation. An exception can be reasonable when:

- An SDK or framework mandates specific names, signatures, or lifecycles.
- Compatibility is required for an API used by active customers.
- Auto-generated code follows its own generator standards.
- A critical hot path was measured and optimized with evidence.
- A domain model needs a representation different from general guidelines.

**Exceptions do not mean "anything goes".** Record them briefly:

~~~markdown
### Exception: LEGACY-API-02
Related rule: JAVA-NAMING-04
Scope: get_customer_id() method in legacy compatibility adapter
Reason: preserve signature depended upon by API clients
Evidence: supported version contract
Owner: integrations team
Review condition: when legacy API version reaches end of support
Control: adapter maps into domain camelCase names
~~~

This example only illustrates an **exception record**, not a mandate to use those exact field names. Once the legacy version loses support, the team can retire the exception and unify names.

For tool warnings, suppression comments should carry **the smallest scope and reason**, never silencing an entire directory to dodge one issue. For mandatory security controls, exceptions may also need separate approval, time bounds, and compensating controls.

## 11. Maintaining Documentation Alongside Code Lifecycle

Convention docs easily drift as frameworks, business rules, and tooling evolve. Writing docs the first time is only part of the work.

### 11.1. When Adding or Updating a Convention

A PR changing a convention should specify:

- What real issue is happening: repeated review debates, regressions, inconsistency, or onboarding friction?
- What does the new rule solve and where does it apply?
- Which existing code examples need updating?
- Which check tools change and does blocking severity shift?
- Does legacy code need gradual migration or can it remain as-is?
- From when do consumers need to know about the change?
- Which prior decisions or exceptions are superseded?

Updating examples and verification in the same PR avoids a gap where "docs teach one style while CI demands another".

### 11.2. Handling Outdated Conventions

When guidance no longer fits, do not erase all traces silently while teams still need to read legacy code. You can:

1. Mark as **superseded** or **applies to legacy versions only**.
2. Link to the new convention and rationale.
3. Note migration scope and end-of-support dates if applicable.
4. Remove old links from onboarding pages or add clear redirects.

Especially for error handling, authorization, or data contracts, changing conventions may require migration plans and compatibility tests—not just Markdown edits.

### 11.3. Conventions Must Never Become "Immutable Laws"

Consistency helps readers predict code, yet when a rule costs more than it returns, the team must be able to revisit it. Base evaluations on **comprehension, defect rates, change velocity, and coordination cost**, not one person's aesthetic taste.

## 12. Documentation Workflow Applicable to a Java Team

### Step 1 — Gather Real Questions

Inputs can come from code review comments, recurring issues, onboarding questions, and production incidents. Examples: "When to use `Optional`?", "Validate at controller or domain?", "Can request bodies be logged?".

Do not start by writing a giant handbook covering every imaginable topic. Prioritize conventions currently costing team time or carrying high risk.

### Step 2 — Choose One Canonical Source and Searchable Structure

Link from README/CONTRIBUTING or familiar entry points. Organize by **task** or **problem the reader wants to solve**, with a short index, keywords, and relative links.

### Step 3 — Write Affirmative Rules and Scope

Replace "use exceptions sensibly" with "the domain layer rejects invalid state; adapters translate transport errors into results/errors the use case can handle; never swallow unexpected errors".

If a rule cannot state clear applicability conditions, it may not yet be mature enough for team-wide enforcement.

### Step 4 — Create Contrastive Examples and Tests Where Needed

Examples should resolve the exact ambiguity, use meaningful data names, and avoid mixing unrelated bugs. For security or pricing rules, include behavioral tests and note snippet limits.

### Step 5 — Pair With Appropriate Verification

Formatters for layout, lint for static patterns, tests for contracts, architecture tests for selected boundaries, review for semantic conditions. Never demand a tool solve problems outside its scope.

### Step 6 — Test Lookup With Someone Unfamiliar With the Rule

Present a concrete scenario: "I need to handle `null` input from an SDK—what should I do?" The tester should locate the doc independently, pick the matching example, and explain exception cases. If they misinterpret it, the issue may lie in the doc, not just the reader.

### Step 7 — Connect to PRs and Onboarding

A brief PR checklist might ask:

- Are active naming conventions and data contracts followed?
- Were required formatters/checks executed?
- Are there examples or tests for significant new rules?
- If an exception exists, are scope and rationale documented?
- If a shared convention changed, was the canonical doc updated?

Do not turn checklists into hundreds of boxes people check mechanically.

### Step 8 — Prune Redundant Content

Once common questions are answered cleanly on one page, avoid spawning near-duplicate copies elsewhere. Judge documentation by whether it helps readers **find and apply the right practice**, not page count.

## 13. Illustrative Quick-Lookup Table

The top of documentation can include a table like this so readers jump straight to the right section:

| What are you doing? | Convention to check | Example or check needed |
| --- | --- | --- |
| Writing a pricing function | Unit-bearing names and data invariants | `subtotalVnd`, overflow and threshold tests |
| Receiving data from API/SDK | Boundary contract validation | Missing values, wrong types, new states |
| Accessing the database | Domain/I/O boundary and safe query rules | Mapping, query, and object-level auth tests |
| Logging an incident | Selective logging and data protection | No tokens logged; controlled correlation IDs |
| Adding a new method | Naming, responsibilities, and tests | Behavior-reflecting name, boundary tests |
| Adding a new dependency | Version, scope, and dependency boundaries | Owner, risks, integration tests |
| Handling exceptions | Classifying domain, I/O, and error messages | Never return `null` to hide out-of-contract errors |
| Editing legacy code off-standard | Migration and exception policy | Keep compatibility, record reason and roadmap |
| Writing a new guide | Convention record template | Scope, do/avoid, why, how to verify |

This table works best when each row has **real links** to corresponding pages in the repository. Never put broken placeholder paths in official docs where readers hit 404 errors.

## 14. Evaluating Effectiveness With Real Signals

Use these questions to judge whether documentation actually helps the team:

| Signal | Interpretation | Caution |
| --- | --- | --- |
| Repeated questions drop | Readers can look up rules themselves | Newcomers might just hesitate to ask; interview them |
| Onboarding time on routine tasks drops | Examples and navigation work | Depends on task difficulty and prior experience |
| Reviews have fewer formatting arguments | Formatter and guides align | Does not automatically mean business quality rose |
| Fewer recurring bugs of the same class | Tests, conventions, and reviews may be working | Compare against change volume and risk |
| Fewer vague exceptions | Rule scope is clearer | Do not ban justified exceptions |
| Code and docs change together | Lower risk of stale docs | Inspect content quality, not just file counts |
| Newcomers find guidance without asking | Searchability improved | Do not measure page views alone |

Never set a KPI of "more rules is better". A small, accurate, easy-to-browse convention set beats a long, repetitive document nobody reads.

## 15. Common Mistakes

**"Once we have a style guide, everyone will follow it."** No. Without entry points, examples, and checks, newcomers may not know it exists or when it applies.

**"Just pick any working file as the canonical example."** Not necessarily. That file may contain historical decisions, exceptions, or undetected bugs. Canonical examples should be reviewed against current standards.

**"Stuffing everything onto one page makes it easier to find."** Not necessarily. One giant page without an index or keywords can be harder to search than several task-oriented pages with a clear landing map.

**"A few-line example doesn't need to state assumptions."** False if readers might copy it into production systems. At minimum note scope and limits when omitting auth, transactions, config, or error handling.

**"Formatters can replace code review."** No. Formatters manage appearance; they do not decide whether pricing math or authorization policies are right.

**"Naming conventions are just aesthetics."** Names and units clarify contracts and prevent semantic mistakes; still, never value aesthetics above correctness and security.

**"Green lint means code is maintainable."** No. Automated rules see only slice of structure and never replace tests, business review, or risk assessment.

**"Every exception is a violation."** No. Exceptions may be required for compatibility or frameworks; what matters is documented reason, scope, owner, and review trigger.

**"All legacy code must convert to the new standard immediately."** Not required. Mass rewrites create noisy diffs and regression risks. Apply rules to new/modified code with a fitting migration plan.

**"The less documentation changes, the better."** No. As rules, tools, or business logic change, docs must update too. Stable yet wrong docs harm more than controlled updates.

**"Every example must include full frameworks to look like production."** Not necessarily. Examples focused on one convention can use plain Java, adding adapters/frameworks only when illustrating that exact boundary.

## 16. Practice Scenarios

### Scenario A — Two Reviewers Give Contradictory Feedback

One insists every service return `Optional`; another wants exceptions thrown when records are missing. Team docs only say "avoid null".

**Question:** How should the convention be written so future reviews do not restart from scratch?

**Hint:** Distinguish "not found is a valid business outcome" from "not found violates a mandatory precondition". State scope across repository, use-case, and API layers; include examples and error mappings. Never choose `Optional` or exceptions out of syntax taste.

### Scenario B — CI Passes, Yet Newcomer Code Is Hard to Understand

A method passes formatter and linter checks yet is named `processData`, calls multiple APIs, mutates order state, and writes files; newcomers cannot tell where to test.

**Question:** Which conventions are missing?

**Hint:** Conventions on method responsibilities, I/O vs. domain boundaries, side-effect contracts, and testing strategy are missing. Automated formatting does not catch structural and semantic flaws.

### Scenario C — Docs and Sample Code Contradict Each Other

A wiki page demands returning `null` when missing, new example files use `Optional`, and some legacy services throw exceptions.

**Question:** Which document is the canonical source?

**Hint:** Do not guess. Identify convention owners and active contracts, establish one canonical source, update links, and explain legacy/exception cases. Never copy the contradiction onto a fourth page.

### Scenario D — New Convention Affects Backward-Compatible APIs

The team switches to camelCase while external clients call methods under old names across multiple released library versions.

**Question:** Should we rename immediately to make the linter green?

**Hint:** Evaluate public contracts and compatibility. Keep an adapter at the old boundary, switch internal names, document the exception and deprecation schedule; avoid breaking APIs solely to satisfy presentation rules.

### Scenario E — Logging Docs Accidentally Teach Secret Exposure

An HTTP error-handling snippet logs all request headers for "easy debugging". Newcomers copy it into real services.

**Question:** What needs fixing in the example?

**Hint:** Replace with selective fields like correlation ID and error category; state explicitly which data must never be logged and log access controls. Verify sensitive-data policies, not just formatting or variable names.

## 17. Checklist Before Publishing a Convention

- **Right problem:** which specific bug, comprehension cost, or change friction does it address?
- **Right scope:** which modules, layers, languages, and versions does it cover?
- **Discoverable:** is it linked from README, onboarding, or where the team looks first?
- **Actionable:** does it show clear do/avoid examples, inputs, outputs, and reasons?
- **Honest:** do examples disclose assumptions, limits, and required dependencies?
- **Right verification level:** formatter/lint, tests, architecture checks, or business review?
- **Consistent:** do docs align with active tool configurations and sample code?
- **Exception path:** when the rule does not fit, who decides and where is it recorded?
- **Clear owner:** who updates docs when frameworks or requirements change?
- **Effective:** can a newcomer find and apply it without needing a live walkthrough?

Turning conventions into **clear examples and easy-to-browse documentation** converts tacit knowledge held by a few people into shared team practice. When rules include scope, rationale, contrastive examples, and matching verification, they help teams **write more reliable code, read faster, and change with lower risk**. In **CODE_QUALITY_FUNDAMENTALS**, consistency earns its value when serving those goals—not merely when files look visually similar.
