# Consistency Within a File, Module, and Team

> **Chapter:** Conventions and Consistency  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and changeable.

## Learning Objectives

After this lesson, you can:

1. Explain how **consistency** helps readers predict code structure and behavior, while distinguishing it from forcing every piece of code to look identical.
2. Recognize consistency across three scopes: **within a file**, **across module components**, and **within team workflows**.
3. Distinguish **formal** conventions (formatting, naming, ordering) from **semantic** conventions (data units, error handling, absence states, API behavior).
4. Apply Java rules to clarify data types, method names, return contracts, side effects, and tests without unintentionally altering business logic.
5. Propose mechanisms to establish, enforce, and evolve conventions using **canonical examples, automated tools, code review, and recorded decisions**.
6. Plan prioritized remediation for inconsistent code areas, recognizing when "style alignment" introduces compatibility risks or reduces readability.

## 1. Why Is Consistency a Code Quality Attribute?

Imagine onboarding onto a Java project. Within the same orders module:

- `findOrder` returns `null` when data is missing.
- `getCustomer` returns `Optional.empty()` in the same situation.
- `loadInvoice` throws an exception when the record does not exist.
- One place represents money as `long amountVnd`, another uses `double amount`, and a third uses the string `"250000"` without explaining units.
- One controller returns errors as `{"code":"..."}`, while another returns free-form strings.
- Some files name methods with clear verbs, while others use `process()` or `handle()` for unrelated behaviors.

Each individual choice may have had a reason. Yet without a **rule explaining why they differ**, readers must re-infer the contract of every function. Even a small change requires extra checks, increasing the risk of introducing incompatible handling.

**Consistency** means that cases sharing the same purpose and context are represented, handled, and verified in a **predictable** way, while meaningful differences are expressed **explicitly**.

Consistency is valuable because it lowers cognitive cost:

- **Readable:** newcomers know the expected names, locations, and structure of what they need to find.
- **Changeable:** update a rule in the right place without guessing which convention each method uses.
- **Reliable:** error, data, and permission contracts are not interpreted differently due to coding habits.
- **Testable:** the team aligns on how boundaries, edge cases, and test names should be written.
- **Collaborative:** code review focuses on behavior and design instead of repeating debates over whitespace, imports, or casing.

Crucially: **consistency does not automatically mean correctness**. If an entire project swallows `InterruptedException` or returns `null` on database failure, that is a **wrong** consistency that needs changing. Good conventions must serve correctness, readability, and evolvability—not merely visual uniformity.

## 2. Three Scopes: File, Module, and Team

| Scope | Key question | Convention examples | Risk when inconsistent |
| --- | --- | --- | --- |
| **A file** | Do nearby parts express meaning and organization the same way? | Variable names, expression length, error paths, method ordering, immutability usage | Readers must switch mental models between sections of the same class |
| **A module** | Do components serving the same capability follow shared contracts and boundaries? | Money/units, errors, `Optional`, packages, DTOs, transactions, query policies | Broken integrations, incompatible data, scattered rules |
| **A team** | Does everyone know the active rules, rationale, tools, and how to change them? | Formatter, review checklist, design decisions, test conventions, migration plan | PRs re-litigate old debates; everyone edits their own way |

The three scopes are related yet **not identical**. A class can be formatted perfectly while still returning errors that violate the module's contract. A module can have a consistent API while unclear team review practices let new bugs slip through.

### Consistency Does Not Mean Absolute Uniformity

An immutable DTO, a JDBC adapter, a state machine, and an HTTP orchestrator have **different responsibilities**. Do not force them all into the same method count, constructor layout, or exception style. Instead, ask:

> "When two parts perform **the same kind of responsibility**, can readers predict how they are written and behave? When they are different kinds, is the boundary of difference easy to recognize?"

If two different conventions exist because of **two different contracts**, state the scope explicitly. Intentional differences are not inconsistency.

## 3. Consistency Within a File: Building Predictable Reading

A Java file typically contains package/imports, type declaration, fields, constructors, public methods, and helper functions. Specific ordering should follow the chosen standard, while helping readers identify **structure and responsibility**.

### 3.1. Names Express Meaning the Same Way

Example in a pricing class:

~~~java
long totalVnd = 0L;
long taxVnd = 0L;
long discountVnd = 0L;
long amountDueVnd = totalVnd + taxVnd - discountVnd;
~~~

Sharing the `Vnd` unit suffix keeps readers from guessing among `total`, `price`, and `money`. If another variable is a tax percentage, name it `taxRate` rather than `taxVnd` because **the meaning differs**.

For method names, have rules on **verbs and side-effect level**. For example:

- `calculateAmountDue(...)`: suggests returning a computed value without sending a payment.
- `saveOrder(...)`: expresses a data-writing action.
- `findById(...)`: needs a clear contract for missing results.
- `requireOrder(...)`: can represent a mandatory lookup throwing an error if missing, if that is the defined convention.

Names are not absolute proof of behavior; they must **match implementation and contract**. Avoid renaming solely to look neat when public APIs or external callers depend on old names.

### 3.2. Align Input Handling and Error Paths

Consider two methods in the same class:

~~~java
String displayName(Customer customer) {
    if (customer == null) {
        return "";
    }
    return customer.name();
}

String email(Customer customer) {
    return customer.email(); // Can NPE if customer is null.
}
~~~

If `customer` is a required input in both, differing behavior for `null` forces callers to memorize each exception. If the difference is genuinely required (for instance, display name uses a fallback while email is mandatory for sending notifications), separate the intent and make it explicit:

~~~java
import java.util.Objects;

static String displayNameOrFallback(Customer customer) {
    if (customer == null || customer.name() == null) {
        return "Customer";
    }
    return customer.name();
}

static String requiredEmail(Customer customer) {
    Objects.requireNonNull(customer, "customer");
    return Objects.requireNonNull(
            customer.email(), "customer email");
}
~~~

The snippet assumes `Customer` has `name()` and `email()` returning `String`. These are **two distinct contracts with clear names**, not a reason to force a single null policy across every field.

### 3.3. A Variable Should Not Silently Change Meaning Across Lines

~~~java
long amount = subtotalVnd;
amount = amount * 90 / 100; // After VIP discount?
amount -= couponVnd;       // After coupon?
~~~

The code may work under a policy, yet the name `amount` does not reveal which step has been applied. Intermediate values named after their stage are usually easier to read:

~~~java
long subtotalVnd = sumLines(lines);
long afterVipVnd = applyVipDiscount(subtotalVnd, isVip);
long amountDueVnd = applyCoupon(afterVipVnd, couponVnd);
~~~

`sumLines`, `applyVipDiscount`, and `applyCoupon` are illustrative functions not defined here. They show how to express **distinct stages with unit-consistent names**. Splitting only helps when each function has a clear responsibility, contract, and tests without forcing readers to jump through excessive layers.

### 3.4. Formatting Aids Reading, Does Not Replace Meaning

Spacing, line breaks, imports, and brace placement make code easy to scan. Use a shared formatter; avoid manually restyling an entire file when editing a single condition.

Yet a cleanly formatted method can still be wrong on permissions, integer overflow, or currency units. **Consistent formatting is a foundation for readability and review, not a certificate of correctness.**

## 4. Consistency Within a Module: Behavioral Contracts Matter More Than Appearances

Within a module, the most consequential choices usually involve **data units, errors, absence, state, and side-effect boundaries**. They determine whether components understand one another.

### 4.1. Unit and Data-Type Conventions

One service uses `long amountDueVnd`, another uses `double amount`, and a controller sends `"amount":"250.00"`: this discrepancy cannot be solved by a formatter.

If a module handles whole VND, you might specify:

- Variables and fields holding whole amounts use `long` with a `Vnd` suffix.
- Additions/multiplications that can overflow must have overflow guards.
- Discount rates and rounding rules must be documented separately rather than inferred from data types.
- Public DTOs must state units and numeric ranges; do not switch to strings for large numbers without updating the contract.

If a module supports multiple currencies, a `Money` type holding currency, amount, and decimal rules may be needed. **Do not force `long Vnd` onto multi-currency features just for syntactic uniformity.**

### 4.2. Conventions for Missing Data or Errors

A contract may define:

| Situation | Representation in hypothetical module | Why |
| --- | --- | --- |
| Successful lookup with no record | `Optional.empty()` in repository query | Absence is a valid outcome |
| Unable to connect to DB | Exception or explicit failure type | Must not pretend "not found" |
| Valid list with zero elements | `List.of()` | Represents an empty list result |
| Required data missing | Explicit validation error | `null` is not valid input |
| PATCH API omits a field | Keep existing value (if contract defines) | Distinct from sending `null` to clear |

This is an **illustrative convention**, to be adapted to actual modules and frameworks. What matters is that functions of the same kind do not randomly mix returning `null`, empty, and throwing exceptions for the same situation.

### 4.3. Error Conventions Across Layers

A module can distinguish:

- **Input error:** request violates contract.
- **Not found:** lookup succeeded, yet resource does not exist.
- **Unauthorized/forbidden:** principal is not allowed to perform the action on the resource.
- **State conflict:** operation invalid for current state or concurrent modification occurred.
- **Dependency failure:** database, network, or external service unavailable.

The domain layer should express business errors; the HTTP boundary maps them to published status/error schemas. Do not scatter `return null` in one service and `throw RuntimeException("bad")` in another simply due to different authors.

**Note:** HTTP 401, 403, 404, 409, 422, and 5xx have distinct meanings; exact status codes must follow the public contract and non-disclosure policies. "Consistency" does not mean turning every error into a single HTTP status code.

### 4.4. Transaction and Side-Effect Conventions

In the same orders module, if `createOrder` writes to the DB then sends an email, while `updateOrder` sends an email before DB commit, the team needs to understand why the order differs.

Questions to align on:

1. Who owns the transaction; under which conditions does rollback occur?
2. Do non-DB operations (payment, email, event publishing) have retries/idempotency?
3. When an external system times out after processing, how is business state reconciled?
4. Under what shared policy are logs and audits recorded?
5. Do background tasks enforce the same ownership and permission checks?

Using the same operation order solely for uniformity can be **wrong for business logic**. Record **the reason for differences** when workflows have different commit or consistency boundaries.

## 5. Java Example: Same Meaning, Three Conflicting Contracts

Suppose the same module has three order lookup methods:

~~~java
// All three try to look up an order by ID, yet contracts are ambiguous.
Order getOrder(long id) {
    return repository.find(id).orElse(null);
}

Order loadOrder(long id) {
    return repository.find(id)
            .orElseThrow(() -> new RuntimeException("missing"));
}

Optional<Order> lookupOrder(long id) {
    try {
        return repository.find(id);
    } catch (RuntimeException ignored) {
        return Optional.empty(); // Error hidden as "not found".
    }
}
~~~

`repository`, `Order`, and imports are omitted in this anti-example; the goal is to compare **three ways of communicating results**. In particular, the third method can cause a database timeout to be interpreted as a missing record.

### 5.1. Choose Consistent Contracts at the Module Boundary

Assume the module specifies: `findById` uses `Optional` when a query succeeds with no data; DB failures propagate via appropriate errors; `requireById` serves cases where the record is mandatory.

~~~java
import java.util.Objects;
import java.util.Optional;

record Order(long id, String customerId) {}

interface OrderRepository {
    Optional<Order> findById(long id);
}

final class OrderQueries {
    private final OrderRepository repository;

    OrderQueries(OrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Optional<Order> findById(long id) {
        return repository.findById(id);
    }

    Order requireById(long id) {
        return findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));
    }
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(long id) {
        super("Order not found: " + id);
    }
}
~~~

In this example:

- The same missing-data case is represented **consistently** with `Optional.empty()` in the optional query API.
- The "must exist" case has its own **name and exception**, rather than every caller calling `get()` and getting a context-free `NoSuchElementException`.
- Database errors are not converted into empty. The repository contract must be upheld properly in implementations.
- Two methods differ because **caller intent differs**, not out of arbitrary style choices.

When exposing exceptions to a public API, do not automatically leak internal identifiers, sensitive data, or DB details in error responses. The HTTP layer should map errors according to authorization and resource-existence non-disclosure policies.

### 5.2. Behavior Alignment Does Not Mean Merging All Methods

Having `searchOrders` return an empty list when there are no matches makes sense; do not force it to return `Optional<List<Order>>` unless there is a separate absence state to distinguish.

`createOrder` might return `OrderCreated` or a new ID while throwing business errors on invalid data. Forcing every method to return `Optional` just for type uniformity makes code **less clear**.

**Principle:** identical choices for **identical cases**, with differences for **different semantics** made explicit via types and names.

## 6. Names, Packages, and Ownership Boundaries at the Module Level

Consistent naming and placement help newcomers know where to find code:

~~~text
orders/
  domain/
    Order.java
    OrderPricing.java
  application/
    CheckoutService.java
    OrderQueries.java
  infrastructure/
    JdbcOrderRepository.java
  api/
    OrderController.java
    OrderResponse.java
~~~

This is an **illustrative layout**, not a mandatory structure. A small module can be simpler; a large module might organize by vertical features instead of layers. The goal is **consistent homes for responsibilities**.

Ask:

- Do HTTP DTOs live near controllers or domain? Is there a clear conversion convention?
- Do repository interfaces express domain/application needs or leak every DB detail?
- Are pricing policies reused from one place or copied across handlers?
- Do packages named `common` or `helpers` have narrow enough purposes?
- Can newcomers quickly locate where errors, logging, and validation are defined?

Do not create swarms of empty packages just to resemble a template architecture. **Consistent structure must come with cohesion and sensible dependency direction.**

## 7. Consistency in External API and Data Contracts

Internal consistency can evolve gradually; public contracts have **independent consumers** and demand greater caution.

Suppose API v1 returns:

~~~json
{
  "orderId": "OD-42",
  "totalVnd": 250000,
  "status": "PAID"
}
~~~

The team wants to standardize on `amountDueVnd` in new endpoints. **Do not rename the JSON field and delete `totalVnd` immediately** just because the new naming standard looks nicer. Legacy clients may depend on that field.

A possible migration path:

1. Confirm the **exact meaning** of `totalVnd` (pre- or post-discount, unit).
2. Add `amountDueVnd` during an expansion phase while keeping `totalVnd` with the same contractual value.
3. Update documentation and contract tests, announcing the new name and deprecation schedule for the old name.
4. Migrate consumers, testing both new-provider/old-client and old-provider/new-client during parallel rollouts.
5. Remove the old field only according to the agreed versioning/deprecation policy.

**Internal consistency must never silently break external compatibility.** Often an adapter accepting legacy names is a better practical choice than forcing every client to upgrade on the same day.

### "Standardizing" Does Not Mean Silently Changing Units

Two APIs both using `amount`, where one is whole VND and the other is USD cents, **do not share the same semantic type**. Changing names without clarifying currency/scale only hides the issue. Before standardizing formats, standardize **the business concept**.

## 8. Test Conventions Are Part of Design

Production code following consistent contracts paired with arbitrary test conventions can still make failures hard to diagnose.

Useful conventions at the module or team level:

- Test names state **condition and behavior**, not just `testMethod1`.
- Arrange/Act/Assert or an equivalent structure is used consistently when it aids readability.
- Fakes/mocks are used at boundaries with purpose; tests do not verify every internal call outside the contract.
- Tests use concrete data, boundaries, and clear failure messages, without accidental dependence on execution order.
- Clocks, ID generators, or time-dependent dependencies are controlled when repeatable tests are desired.
- Error cases and unauthorized users are tested proportionate to risk.
- Unit/integration/contract/E2E levels are chosen by **which failure class they catch**, not by class names.

JUnit 5 example for the query contract in Section 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Optional;

class OrderQueriesTest {
    @Test
    void missingOrderIsEmptyForOptionalLookup() {
        OrderRepository repository = id -> Optional.empty();
        OrderQueries queries = new OrderQueries(repository);

        assertTrue(queries.findById(42L).isEmpty());
    }

    @Test
    void missingOrderThrowsForRequiredLookup() {
        OrderRepository repository = id -> Optional.empty();
        OrderQueries queries = new OrderQueries(repository);

        assertThrows(OrderNotFoundException.class,
                () -> queries.requireById(42L));
    }

    @Test
    void infrastructureFailureIsNotConvertedToEmpty() {
        OrderRepository repository = id -> {
            throw new IllegalStateException("DB unavailable");
        };
        OrderQueries queries = new OrderQueries(repository);

        assertThrows(IllegalStateException.class,
                () -> queries.findById(42L));
    }

    @Test
    void existingOrderIsPreserved() {
        OrderRepository repository = id ->
                Optional.of(new Order(id, "C-17"));
        OrderQueries queries = new OrderQueries(repository);

        assertEquals(new Order(42L, "C-17"),
                queries.requireById(42L));
    }
}
~~~

This test verifies the **component-level Java contract** with a substitute repository; it does not yet prove how real SQL/ORM handles missing rows and real DB failures. Integration tests at the data boundary are needed when that is a source of risk.

When tests differ in naming or structure across frameworks or test types, keep shared principles **at the level of intent and evidence** rather than forcing every test into the same line count.

## 9. Team Conventions: Keeping Decisions From Relying on Personal Memory

At the team level, good conventions should satisfy:

1. **Discoverable:** newcomers know which document or starting point describes the standard.
2. **Positive and negative examples:** not just "write clean code", but what to do in comparable scope.
3. **Rationale:** explains which readability, compatibility, correctness, or security property the standard protects.
4. **Appropriate tooling:** formatting and linting are automated where possible; reviewers are not turned into whitespace checkers.
5. **Owner and change process:** how outdated standards are proposed for revision, who decides, and what migration looks like.
6. **Room for deliberate exceptions:** with scope, rationale, and tests, without making exceptions the default practice.

### An Illustrative Team Decision Table

| Decision | Proposed convention | Rationale | Exceptions to document |
| --- | --- | --- | --- |
| Java formatting | Use the same formatter on modified files | Reduce cosmetic diffs | Generated code owned by tools |
| VND money names | `amountDueVnd`, `subtotalVnd` | Avoid unit ambiguity | Multi-currency domains use a Money type |
| Optional lookup | `Optional<T>` | Avoid confusion with errors | Library APIs with different contracts require adapters |
| Database errors | Propagate/clarify error, do not return empty | Preserve failure signal | Fallbacks with clear business spec and observability |
| Current time | Inject `Clock` in logic needing testability | Repeatable tests | Small app code without complex time rules |
| API responses | Dedicated DTOs, do not expose entities directly | Control contract and data | Approved internal APIs with dedicated contracts |
| PR structure | Separate large format changes from behavioral fixes when sensible | Keep history reviewable | Mandatory changes tied directly to migrations |

This table is an **example**, not a confirmed decision set for the current repository. A team may choose different decisions provided they have rationale, clear scope, and consistent enforcement.

## 10. Automating What Can Be Automated

Formatting rules and certain classes of bugs can be checked automatically, freeing code review to focus on design and business logic.

| Rule type | Common tool/mechanism | Limitations |
| --- | --- | --- |
| Indentation, line endings, whitespace | `.editorconfig`, IDE formatter | Cannot prove an API is correct |
| Java formatting/imports | Spotless, team-chosen formatter | Can create large diffs; versions/configs must align |
| Naming, style, and static checks | Checkstyle, PMD, static analysis | Must select rules and manage false positives |
| Java bug patterns | Error Prone, SpotBugs, or suitable tools | Does not replace business tests or architecture review |
| API contracts | Schema/contract tests, OpenAPI validation | May not catch all semantic changes |
| Dependency & architecture rules | Architecture tests/static rules when suitable | Cannot capture full business rationale |
| Tests and repeatability | Unit/integration tests, CI pipelines | Only proves tested cases and environments |

An illustrative `.editorconfig` example:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.java]
indent_style = space
indent_size = 4
trim_trailing_whitespace = true
~~~

**Do not copy this configuration verbatim into every project.** If a repository already chose tabs or another formatter, examine existing constraints and align first. The goal of configuration is **reducing repetitive human decisions**, not replacing design decisions.

### When Running Auto-Formatters

- Use **one unified version/configuration** across IDEs and CI to avoid formatting flipping back and forth.
- Prefer checking formatting in PRs; if formatting the entire codebase, do it separately or on a planned schedule so diff history stays readable.
- Do not hand-edit generated files if the generator source is what should change.
- For long-lived repositories, start by scoping checks to new or modified files, then expand systematically.
- Never treat zero lint warnings as proof of no security vulnerabilities, race conditions, or ambiguous contracts.

## 11. Priority Order When Conventions Conflict

In practice, conflicts arise:

- Legacy code in a file uses one brace and naming style.
- New module standards specify another.
- An external library enforces API names outside internal conventions.
- API v1 must preserve old names to protect consumers.

Not every case can be solved by "just follow the current file". Use a **deliberation order** like this:

1. **Correctness, security, and public contracts:** never sacrifice these for style uniformity.
2. **Language/framework/protocol constraints:** obey mandatory rules for proper integration.
3. **Published conventions for the area being edited:** follow the active standard rather than inventing personal preferences.
4. **Justified local consistency:** when no higher standard exists, prefer the style used for similar responsibilities.
5. **Verified improvement:** if the current standard clearly causes bugs or friction, propose changing it with scope and plan.

This is a **suggested decision order**, not an immutable hierarchy for every organization. When constraints conflict, document the intentional choice so future readers do not have to guess.

### Example of a Valid Exception

A public API exposes JSON field `totalVnd` to legacy clients. Internally, the new standard is `amountDueVnd`. A solution is a mapper outputting **both fields** during the transition period without immediately breaking the old contract. That keeps **internals consistent with the new name** while the boundary preserves compatibility.

Do not try to "eliminate exceptions" by breaking public payloads even if every internal unit test stays green.

## 12. Consistency Differs From Mechanical Sameness

Many code patterns **should not** be copied blindly:

### 12.1. Using Exceptions vs. Optional

`findById` returns `Optional.empty()` when missing; `requireById` throws an error in that situation. Two behaviors differ because **usage contracts differ**, not as a consistency violation.

### 12.2. Floating-Point vs. Money

Using `double` for physical measurements with tolerances and `BigDecimal`/smallest-unit integers for money is not inconsistency. It is **choosing types by meaning**.

### 12.3. Authorization

A read-only public data endpoint and a refund endpoint need different control layers. Forcing both to use the same `isLoggedIn` flag to be "consistent" can create security vulnerabilities.

### 12.4. Synchronous vs. Asynchronous

A tiny CPU calculation can return directly; a long-running report job may need a job ID, status, and cancellation mechanism. Consistency here lies in **selection rules and status definitions**, not forcing every API to be synchronous.

### 12.5. Structure by Responsibility

An immutable DTO, repository adapter, domain aggregate, and HTTP controller do not need identical class structure. Each responsibility group can have its own conventions. What to avoid is **the same kind of responsibility solved arbitrarily by personal preference**.

## 13. When Should a Module's Convention Change?

Signs that a current convention no longer fits:

- The team repeatedly encounters bugs from misunderstanding `null`, units, timestamps, or error codes.
- Every API change touches many places because data is represented in multiple ways.
- Code reviews repeat the same feedback despite docs, lacking automated checks.
- An old decision creates high maintenance cost after technology or requirements shifted.
- Tests are hard to write because conventions accidentally mix business logic with external dependencies.
- Newcomers frequently ask "how does this function differ from that one?" without any business reason.

However, **differing from a new standard does not automatically make immediate rewriting worthwhile**. Before changing, weigh:

| Question | Why does it matter? |
| --- | --- |
| What problem has actually been observed? | Avoid preference-driven churn with no real benefit |
| What is the blast radius? | Internal code, public APIs, stored data, migrations, SDKs |
| Can behavior be preserved? | Refactors differ from contract changes or business fixes |
| What is the churn/diff cost? | Review load, merge conflicts, loss of useful `git blame` |
| Are there tests for old and new behavior? | Ensure one bug is not traded for another |
| Must both approaches coexist during migration? | Legacy clients or data may require compatibility |
| Are tools available to enforce the new convention? | Without them, drift will quickly return |

Do not rename thousands of identifiers in bulk just to report "100% consistency" before assessing API or build impact.

## 14. Safe Convention Migration Process

A stepwise approach:

~~~mermaid
flowchart TD
    A["Observe inconsistency"] --> B["Identify impact and scope"]
    B --> C["Choose convention + justified exceptions"]
    C --> D["Add tests/contracts protecting behavior"]
    D --> E["Small changes by area"]
    E --> F["Verify outputs and boundaries"]
    F --> G["Automate and document convention"]
    G --> H["Track adoption in PRs"]
~~~

### Step 1 — Pick a Problem With Real Cost

For instance: in the orders module, queries inconsistently return `null` and empty, causing services to mishandle "not found" repeatedly. This target is more concrete than "the entire repo must use Optional".

### Step 2 — Write Down Contracts and Scope Before Editing

Define: for successful lookup methods, `Optional.empty()` means not found; DB errors stay distinct. Identify legacy APIs that must remain via adapters or temporary parallel support.

### Step 3 — Build Regression Evidence

Test at least three cases: found, not found, and infrastructure failure. If crossing HTTP/JSON or DB, add tests at real boundaries. Do not rely on "it compiles" to prove compatibility.

### Step 4 — Migrate Class by Class With Ownership

Internal APIs can be updated in one class along with callers and verified before moving to the next group. For public APIs, use expand/migrate/contract so active consumers do not break.

### Step 5 — Standardize Tooling

Formatters handle style, static analysis catches certain bug patterns, and contract tests guard contracts. Do not build complex custom lint rules if maintenance cost exceeds the rule's value.

### Step 6 — Document Exceptions and Update Review Practices

Changes to a new standard should include **good/bad examples**, an owner, and guidance on handling legacy code. Reviewers must distinguish "not yet migrated on schedule" from "new code violating convention".

### Step 7 — Evaluate After Adoption

Track real signals: whether data-misinterpretation bugs drop, PRs have fewer style arguments, onboarding time improves, migration regressions occur, and CI stability holds. Do not measure value solely by the number of formatted files.

## 15. End-to-End Scenario: Aligning Contracts in an Orders Team

A team maintains three applications sharing the orders module: backend, admin tool, and reporting. Current discrepancies:

| Issue | Current behavior | Risk |
| --- | --- | --- |
| Money names | `amount`, `total`, `totalVnd` | Unit/meaning confusion |
| Order lookup | Returns `null`, empty, or throws | Callers miss cases |
| Time | `LocalDateTime` without zone in some places, `Instant` in others | Wrong timestamps when deployed across regions |
| HTTP errors | JSON error codes sometimes, free text other times | Clients cannot handle errors reliably |
| Authorization | Controller checks role, another service skips owner | Unauthorized order access |
| Tests | Happy-path tests exist, few negative/boundary tests | Hard-to-catch regressions |

The team agrees on a **scoped set of decisions**:

- Internally, order amounts are `amountDueVnd` as whole VND integers where business rules apply; do not alter legacy API fields without a compatibility plan.
- Optional queries return `Optional<Order>`, mandatory lookups have distinctly named APIs; infrastructure failures never become empty.
- Absolute instants use `Instant`; calendar dates use `LocalDate` paired with a zone when converted to instants.
- Error APIs follow a stable schema/code; internal exceptions are never exposed directly.
- Object/tenant ownership checks run on the execution path rather than relying on UI or generic roles.
- Tests cover success, not found, failures, unauthorized access, and risk-relevant boundaries.

### Two Changes Handled Differently

**Change A — formatting and local variable naming:** renaming `x` to `amountDueVnd` in a non-public method without changing behavior. Can be reviewed as a small refactor after verifying scope.

**Change B — API contract:** renaming JSON `totalVnd` to `amountDueVnd`. This is a **potentially consumer-breaking change**, requiring an expansion path and compatibility testing, and must not be mixed into a formatting PR.

Good conventions help reviewers spot **these two risk levels** right away.

### Sample Decision Record

~~~text
Decision: Money values inside the orders module
Status: Agreed for new code; legacy code migrated gradually
Scope: Application/domain inside orders module
Rule: Names carry Vnd suffix for whole amounts under current business rules
Reason: Avoid confusion with rates, percentages, or foreign currencies
Exceptions: API v1 keeps totalVnd field for compatibility
Verification: Pricing unit tests, JSON contract tests, static checks where suitable
Migration: Prioritize code being edited; do not change public APIs off-schedule
Owner: Orders module owning team
~~~

This is an **illustrative template**, not an actual decision already in force in a project. The value of the record lies in stating *rule, reason, scope, exceptions, and verification method*.

## 16. Code Review: Evidence-Based Feedback Over Preference

A less helpful comment:

> "I prefer `get()` over `find()`, change it to match."

A clearer comment:

> "The module's `findById` methods currently return `Optional.empty()` when lookup succeeds with no record. Returning `null` here forces callers into special checks that are easy to miss. Can we keep the `Optional<Order>` contract and add tests for found/not-found/DB-error?"

The second comment cites **the existing convention within scope**, **the risk**, **a proposal**, and **how to verify**. It also leaves room to push back if the new method genuinely carries a different meaning.

### When Current Standards Have No Answer

Reviewers should not impose personal preference and label it "team convention". Instead:

1. Ask what kind of behavior is being implemented and which existing cases it resembles.
2. Compare options on readability, correctness, compatibility, and cost of change.
3. Choose a decision in the smallest sufficient scope.
4. Record it so the next review does not re-debate it.
5. Automate if the rule is stable enough and machine-checkable.

This ensures **consistency emerges from shared decisions**, not from the loudest reviewer.

## 17. Checklist When Reading and Editing Code

### Within a File

- [ ] Variable/method names reflect the same unit and semantic conventions.
- [ ] Similar functions express success paths, error paths, and nullability predictably.
- [ ] Variables do not silently change meaning, forcing readers to trace assignment history.
- [ ] Formatting/import rules are applied via the chosen tool or configuration.
- [ ] Side effects, data read timing, and responsibility boundaries are recognizable.
- [ ] When deviating from a local pattern, the business reason is explained.

### Within a Module

- [ ] Money, time, ID, and status types have consistent meaning across boundaries.
- [ ] Not found, empty data, missing input, and errors are distinguished per contract.
- [ ] Mappings across domain, DB, and API do not silently alter units or drop states.
- [ ] Packages and class names help locate the owner of a rule.
- [ ] Transactions, retries, and idempotency have clear owners.
- [ ] Action/resource authorization is enforced consistently across access paths.
- [ ] Tests reflect risks in both pure logic and critical integration boundaries.

### Within a Team

- [ ] Active conventions are discoverable, reasoned, and illustrated with examples.
- [ ] Formatters/linters/CI enforce what machines can verify reliably.
- [ ] Reviews focus on behavior without imposing personal preferences as unwritten rules.
- [ ] There is a path to propose changes and scoped/time-bounded exceptions.
- [ ] Migrations do not silently mix formatting with breaking API/business changes.
- [ ] Newcomers can determine which standard applies without polling every author.

## 18. Common Misconceptions

**"Consistency means every class looks alike."** DTOs, domain aggregates, adapters, and controllers have different purposes. Consistency means **same semantics, same representation**.

**"Just follow old code—it's right."** Legacy code may contain anti-patterns or bugs. Weigh correctness and improvement paths.

**"A formatter is enough."** A formatter does not decide whether to return null on DB failure, what currency unit applies, or who may view data.

**"Same name means same behavior."** Two `amount` fields may differ in currency or scale; contracts must express that.

**"A good convention should have as many rules as possible."** Too many low-value rules make code review and CI expensive. Prioritize rules guarding real risks.

**"Renaming a public field for consistency is a safe refactor."** APIs/JSON, DBs, or SDKs have consumers; renaming can be a breaking change.

**"Using `Optional` for everything is more consistent."** Do not force writes, infrastructure failures, and empty lists into the same representation.

**"Disagreeing on style is the newcomer's fault."** If conventions are neither documented nor enforced by tools, the team relies on personal memory.

**"Every file must be reformatted in the same PR."** Huge diffs hide bugs and cause conflicts; consider separating style migrations.

**"Green lint means code is definitely reliable."** You still need business tests, permission checks, integration error handling, and design review.

## 19. Practice Exercises

### Exercise A — Identify Meaningful Differences

In a module, you see:

~~~java
Order find(long id);             // Returns null when missing.
Optional<Order> lookup(long id); // Returns empty when missing.
List<Order> search(String term); // Returns empty list when no results.
~~~

Answer:

1. Do the first two methods share the same kind of responsibility?
2. Should all of them be changed to return `Optional`? Why or why not?
3. Through which return type or mechanism should DB errors surface?
4. Which tests would you write to prevent unexpected behavioral changes?
5. If `find` is a public API with existing consumers, what does an improvement path need?

### Exercise B — Weighing Consistency vs. Correctness

In a payments module, all calculations currently use `double`. One person suggests keeping `double` because "the team is being consistent"; another proposes moving to a more exact money representation.

Compare arithmetic risks, data/API scope, regression tests, migration costs, and how to record the decision. Why is **consistency with a bug** not a goal worth preserving?

### Exercise C — Reviewing a Pull Request

A PR reformats 1,000 files, renames a JSON field, and fixes a discount rule. Propose how to split the changes, which contract tests are needed, and a strategy to keep style diffs from hiding behavioral changes.

### Exercise D — Designing Team Conventions

Write a short decision record for: representing "data not found"; logging DB errors; and naming money fields. Each decision must include **scope, rule, reason, exception, and verification**.

## 20. Self-Check Questions

1. Why does consistency improve readability even if it does not fix all bugs on its own?
2. Distinguish the three consistency levels within **a file**, **a module**, and **a team**, with one example each.
3. Do two methods using `Optional` and exceptions necessarily lack consistency? When is the difference right?
4. How do money or time conventions differ from indentation conventions?
5. Why does a green lint run not prove an API contract is correct?
6. A module has two definitions of "not found". What risks arise if a reader confuses them?
7. Why should a public API JSON field not be renamed solely for a new internal naming standard?
8. When replacing an old convention, what evidence distinguishes a refactor from a behavioral change?
9. Why might generated code or library integrations be justified exceptions to team conventions?
10. When a file has not adopted a new standard yet, under what conditions do you prioritize "consistent with file" versus "consistent with module"?
11. What parts should a good review comment about inconsistency contain?
12. Name two ways to reduce style debates while keeping the right to revise conventions when justified.

## Key Takeaways

**Consistency is not making every snippet look the same; it is helping readers predict how cases with the same meaning are represented and handled.** Within a file, keep names, data flow, and error paths easy to follow. Within a module, protect contracts for units, states, errors, permissions, and side effects. Within a team, document reasoned conventions, automate machine-checkable parts, and migrate along safe paths. Good standards always serve correctness, readability, and changeability—never placing surface uniformity above those goals.
