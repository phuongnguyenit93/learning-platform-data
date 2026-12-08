# Consistency Within a System

## Learning Objectives

After this lesson, you can:

1. Explain **consistency** as a dimension of source code quality and why it affects reliability, readability, and modifiability.
2. Spot inconsistency in naming, code organization, error handling, contract definitions, data representation, and testing.
3. Distinguish **conventions that should be standardized** from **intentional differences** arising from business needs or technical boundaries.
4. Propose ways to maintain consistency in a Java project using clear conventions, reference examples, automated checks, and code reviews.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the attributes that determine whether source code is reliable, understandable, and easy to change. Consistency is a vital attribute because readers routinely predict unfamiliar code based on parts they already know.

## 1. What Does Consistency Mean?

**Consistency within a system** is the degree to which components share conventions, representations, and handling principles when solving **the same kind of problem**. When a developer understands how the system validates input, returns errors, or calls repositories in one feature, they can apply that understanding when reading another feature.

Example: two APIs both receive order data. The first returns HTTP 400 with a structured error code when quantity is invalid; the second returns HTTP 200 and the string `"FAILED"`. Both may be syntactically valid, yet API consumers must learn two contradictory contracts. As a result, callers handle errors inconsistently and the team struggles to maintain both.

**Consistency does not mean every piece of code must look identical.** A price calculation may require **BigDecimal**, whereas measuring execution time uses nanosecond integers. That difference reflects the nature of the data. The goal is: **same meaning follows the same rule; different meaning expresses the difference clearly**.

### Distinguishing Related Concepts

- **Source-code consistency:** conventions, structure, contracts, and behaviors across components playing the same role in the system.
- **Correctness:** whether actual results meet requirements. Two functions can be consistently wrong in the exact same way; thus consistency does not replace correctness checks.
- **Absolute uniformity:** forcing one identical form onto every situation. Jamming every component into one mold can make design less clear.
- **Data consistency in distributed systems:** which consistency model governs data across replicas or services. That is a distinct topic from this lesson's focus, though data-handling conventions also affect code quality.

## 2. Why Does Consistency Increase Quality?

Suppose a project has 20 data-processing services. If each service defines its own rules for input validation, logging, and error codes, anyone joining or editing must re-verify every place before modifying a feature. Conversely, a documented and routinely applied approach reduces the assumptions that must be checked.

| Benefit | Mechanism creating the benefit | Observable example |
| --- | --- | --- |
| **Readability** | Familiar structure cuts time spent locating handling logic | Knowing domain errors map to HTTP responses at the same boundary layer |
| **Maintainability** | Stable conventions pinpoint edit locations and impact scope | Money rounding rules have one clear owner |
| **Fewer bugs** | Prevents conflicting handling of the same scenario | Invalid inputs are rejected uniformly |
| **Testability** | Similar contracts yield similar test patterns and shared test fixtures | Endpoints consistently have tests for status codes and response structure |
| **Effective collaboration** | Code reviews focus on semantics instead of recurring style debates | Formatters automatically settle line wrapping and import order |
| **Easier system growth** | New features have reliable reference points | New team members build similar features using a reference feature |

The strongest impact comes from consistency in **contracts and technical decisions**, not just whitespace or brace placement. A system can be formatted impeccably yet remain hard to maintain if services define the same business status differently.

## 3. Aspects of Consistency to Observe

### 3.1. Domain Language and Naming

Names must reflect the same meaning across all related places. For instance, if the system uses **customerId** for customer identity, having some components call the same value **clientCode** or **userKey** without clear reason causes confusion.

In Java, follow standard naming conventions: **UpperCamelCase** for classes, **lowerCamelCase** for methods/variables, **UPPER_SNAKE_CASE** for constants; and align domain vocabulary such as **subtotal**, **discount**, and **total**. Names should distinguish genuinely distinct concepts: pre-discount **subtotal** and post-discount **payableAmount** should not be collapsed into an ambiguous `"amount"`.

Signs worth revisiting:

- Multiple unexplained names for the same concept.
- Same name with different units: **timeout** in milliseconds in one place and seconds in another.
- Method names suggesting one behavior while performing extra side effects: **calculateTotal()** also saving the order.
- Cryptic internal abbreviations whose meaning varies across teams.

Maintain a **small glossary** for concepts spanning multiple features; there is no need to write heavy documentation for every local variable.

### 3.2. Style and Component Structure

Conventions for imports, indentation, braces, package layout, and member ordering help readers recognize structure faster. This is ideal to automate using formatters, IDEs, and linters.

At the architecture level, components with the same responsibility should follow the pattern chosen by the team. For example, if a project normally flows through **controller → application service → repository**, a new controller should not embed database queries and business rules simply because "writing it there is faster."

However, adding an extra abstraction layer merely to look uniform is not always good. A batch file processor may legitimately need a different flow than an HTTP controller. Inspect actual responsibilities and boundaries before standardizing.

### 3.3. Input, Output, and Error Contracts

A **contract** states clearly what a component accepts, what it returns, and how it reacts when a request cannot be fulfilled.

Within the same family of APIs, establish consistent decisions on:

| Question | Example of a clear convention |
| --- | --- |
| How are invalid inputs handled? | Return HTTP 400 and a structured error code rather than sometimes throwing and sometimes returning `"false"` |
| When a resource does not exist? | Return HTTP 404 with code **RESOURCE_NOT_FOUND** |
| When there is a state conflict? | Return HTTP 409 when a request conflicts with current state, if API semantics fit |
| On success? | Use published response schemas; avoid returning an object in one place and hard-to-parse strings in another |
| When returning errors? | Never expose stack traces, passwords, tokens, or infrastructure details in public responses |

Hypothetical error contract example:

~~~json
{
  "code": "INVALID_QUANTITY",
  "message": "quantity must be greater than zero",
  "requestId": "req-8f2c"
}
~~~

This is one design choice, not a mandatory format for every API. What matters is that APIs in the same group share **principles for status codes, structure, and field meanings**; specific codes and messages must still reflect the actual situation.

Beyond HTTP, consistency applies to Java methods too: query methods in the same group should not arbitrarily alternate between returning **null**, returning **Optional**, and throwing exceptions for the same "not found" state without documented rules. Choose what fits each API's semantics and state it clearly in the contract.

### 3.4. Data Representation and Calculation Rules

Hard-to-spot bugs frequently stem from silent differences in **units, time, currency, precision, or rounding**.

- Currency: standardize amount representation, currency codes, and rounding policies. **BigDecimal** avoids many binary errors of **double**, yet does not by itself decide rounding mode or decimal scale required by business rules.
- Time: distinguish **Instant**, local time, or time zones explicitly, especially at API and storage boundaries. Never let one place treat timestamps as seconds and another as milliseconds.
- Identifiers: distinguish internal IDs, public IDs, and business codes; never swap them arbitrarily.
- Statuses: finite sets like **CREATED**, **PAID**, and **CANCELLED** must be defined and used uniformly. Do not let services use different strings for the same status without a mapping layer.
- Condition checks: rules like "quantity must be > 0" or "orders get discounted from threshold X" need one primary owner rather than duplicated copies with mismatched comparison operators.

For example, if one page displays prices in VND while an API processes thousands of VND without stating so, code can look valid and still miscalculate. Unit conventions must appear in data types, field names, or contract docs.

### 3.5. Logging, Security, and Observability

Within the same system, similar flows should follow unified principles for log levels, request correlation info, error classification, and excluded data. For instance, **requestId** or **traceId** links events belonging to the same request.

Never log full requests everywhere in the name of "uniform logging": payloads may hold personal data or secrets. Good conventions specify **what is logged**, **what must be masked**, and **when to alert**.

### 3.6. Testing and Verifying Changes

Code parts with similar characteristics should be verified by equivalent principles. If every new endpoint has an "invalid input" case, tests should assert the same essential aspects: status code, error code, response structure, and absence of unintended side effects.

Testing consistency does not mean copy-pasting every test; tests must prove concrete behavior. Do not inflate coverage with assertions unrelated to the contract.

## 4. Java Example: Same Rule, Different Implementations

Consider two parts of a retail app that both compute **line-item total**. This is a hypothetical example to illustrate the issue.

### 4.1. Inconsistent Implementation

~~~java
// In cart: uses double, clamps negative values to 0.
double cartLineTotal(double unitPrice, int quantity) {
    return Math.max(0, unitPrice * quantity);
}

// In order: uses BigDecimal, checks only quantity.
BigDecimal orderLineTotal(BigDecimal price, int quantity) {
    if (quantity < 0) {
        throw new IllegalArgumentException("quantity");
    }
    return price.multiply(BigDecimal.valueOf(quantity));
}
~~~

Both methods handle one concept yet have significant discrepancies:

1. One uses **double**, the other **BigDecimal** for money.
2. Negative unit price or quantity becomes 0 in the cart, while in orders it produces a negative amount or throws.
3. Quantity 0 is accepted in the second method even though the business may require positive quantities.
4. Fixing the rule for the cart will not necessarily fix results in orders.

This inconsistency can cause mismatches between the amount shown to the customer and the amount recorded on the order. Renaming the methods to look alike does not solve it, because the disagreement sits in the **contract and data representation**.

### 4.2. Unifying the Contract at the Rule Owner

Suppose the system confirms that **unit price is non-negative, quantity must be positive**, and line total equals unit price times quantity. We can create a shared component with no I/O dependencies:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class LineAmounts {
    private LineAmounts() {}

    public record Line(BigDecimal unitPrice, int quantity) {
        public Line {
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (unitPrice.signum() < 0) {
                throw new IllegalArgumentException("unitPrice must be non-negative");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
        }

        public BigDecimal total() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static BigDecimal sum(List<Line> lines) {
        Objects.requireNonNull(lines, "lines");
        return lines.stream()
                .map(Line::total)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
~~~

Both cart and order can share the **line-item total** rule because the meaning is identical. Callers remain responsible for distinct rules such as taxes, shipping fees, discounts, or payment status.

The snippet uses **record**, available in Java 17. The example leaves currency code, decimal scale, and rounding undecided; a real system must define them at the proper business boundary. Avoid expanding the shared class into a "mega utility for every monetary calculation" if calculations have different contracts.

### 4.3. Testing the Unified Contract

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class LineAmountsTest {
    @Test
    void sumsLinesUsingTheSameRule() {
        var lines = List.of(
                new LineAmounts.Line(new BigDecimal("50.00"), 2),
                new LineAmounts.Line(new BigDecimal("25.00"), 1));

        assertEquals(new BigDecimal("125.00"), LineAmounts.sum(lines));
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new LineAmounts.Line(new BigDecimal("10.00"), 0));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
                () -> new LineAmounts.Line(new BigDecimal("-1.00"), 1));
    }
}
~~~

The example uses **JUnit Jupiter (JUnit 5)**. Tests confirm the shared rule; the team still needs separate tests for distinct behaviors of cart and order. In particular, if the business allows **negative refund lines**, that is a separate concept needing its own contract; never quietly relax **Line**'s checks and alter every consumer.

### 4.4. When Should Code Not Be Shared?

Two components may look similar today yet have **different reasons to change**. For example, a refund fee follows payment regulations, while a merchandise discount follows promotional policy. Even if both multiply by a percentage today, merging them into one business class creates unwanted coupling.

Distinguish two levels:

- **Consistency of rules:** both parts follow the same conventions for money representation, validation, and naming.
- **Sharing implementation:** only share code when both parts truly share **the same contract and the same reason to change**.

Not every few duplicated lines are a design flaw. Sometimes two separate, clear snippets following the same conventions are easier to maintain than an overly broad shared abstraction.

## 5. Spotting Inconsistency in Real Projects

Consistency cannot be evaluated with a single tool. Compare components **of the same kind** and ask whether differences are justified by requirements or technical boundaries.

| Sign | What to verify | Risk |
| --- | --- | --- |
| Some error APIs return proper HTTP codes while others always return 200 | Is there a shared API contract or legacy compatibility constraint? | Clients misinterpret success/failure |
| Same money concept stored as double in one place and integer smallest-unit in another | What are the unit, currency, rounding, and value range? | Precision errors or amount mismatches |
| Two paths calculate the same discount rule | Who owns the rule and are boundary tests present? | Editing one place while missing the other |
| One controller calls repository directly; another uses a service | Is this an intentional exception or organic drift? | Hard to locate business logic, hard to test |
| Some places throw exceptions, others return null for "not found" | Do the methods truly share the same semantics? | Unhandled results, runtime errors |
| Certain flows log entire payloads | Do payloads hold secrets, personal info, or sensitive IDs? | Data leaks, compliance issues |
| Reviews repeatedly raise the same formatting comments | Can that rule be automated? | Wasted time and easy to overlook |

A strong signal to investigate is **a single business change requiring edits in multiple seemingly unrelated spots**. This often indicates scattered rules or undefined contracts. However, prove that those spots truly share the same rule before merging them.

## 6. How to Build and Maintain Consistency

### Step 1: Discover Existing Conventions and Define Scope

Before introducing a new standard, read well-working components with the same responsibility as the area being edited. Document decisions with broad impact: naming, error responses, layer boundaries, money/time representations, null handling, and testing strategy.

Do not adopt a historical anomaly as the standard merely because it appeared first. When the same problem is handled two ways, compare correctness, compatibility, and maintenance impact to choose the standardization path.

### Step 2: Document Decisions Actionably

A good convention states **scope, rule, rationale, and example**. For example:

> **Scope:** New internal REST APIs. **Rule:** Input validation errors return HTTP 400 with `code`, `message`, and `requestId` fields. **Rationale:** Clients can handle errors uniformly and trace requests. **Exceptions:** Legacy APIs with public contracts require separate migration plans.

Such a convention is easier to follow and review than vague directives like "write clean code." For long-lived architectural decisions, teams can keep a brief **ADR (Architecture Decision Record)** noting options, rationale, and trade-offs.

### Step 3: Provide Reference Examples

A reference feature or illustrative code snippet complete with success handling, errors, and tests helps newcomers do things right from the start. Prefer actively maintained examples; stale examples can accidentally reinforce outdated conventions.

### Step 4: Automate Checkable Rules

| Need | Suitable tool or mechanism |
| --- | --- |
| Uniform Java formatting | Formatters like google-java-format or Spotless |
| Naming, imports, certain code rules | Checkstyle, PMD, IDE settings |
| Detecting certain latent bug patterns | SpotBugs, Error Prone |
| Verifying contract behavior | JUnit and unit/integration/contract test suites |
| Preventing non-compliant code from merging | CI running builds, tests, and configured checks |

Formatters standardize line breaks; they **cannot guarantee** two APIs share error semantics. Business contracts still require proper tests and reviews. Tool warnings must also be evaluated in context due to potential false positives.

### Step 5: Enforce in Code Reviews

For each change, reviewers can ask:

1. Does a similar component already solve this problem? If so, which requirement explains any new difference?
2. Do terminology, units, error rules, and business ownership match the rest of the system?
3. Do tests verify key conventions and boundary cases?
4. If this is an exception, are its rationale and scope clear so others do not copy it wrongly?

Feedback should cite concrete evidence. For example: "Sibling resource-creation APIs return 400 with `INVALID_INPUT` for bad data; this endpoint returns 200, which may mislead clients. Could we use the shared error handler or document a compatibility requirement here?"

### Step 6: Improve Gradually While Protecting Compatibility

In a live system, changing error formats, API field names, or data structures all at once can break existing clients and historical data. A cautious approach:

- **Prioritize high-risk areas:** money, authorization, state, and inter-service contracts before purely cosmetic differences.
- **Set the standard for new code:** require new features to follow the chosen conventions.
- **Clean up when touching related code:** bundle justified improvements with sufficient tests instead of unfocused whole-system rewrites.
- **Migrate public boundaries cleanly:** use versioning, adapters, or compatibility phases when needed; monitor clients before retiring legacy contracts.
- **Document exceptions:** note why an exception remains, who owns it, and when to revisit.

Alignment across teams grows from **examples, explanations, and continuous feedback**, not from a rulebook alone.

## 7. Trade-offs Easily Overlooked

### Match Old Conventions or Improve Design?

Prevalent conventions are not always good. A legacy system might represent dates as strings or return vague error codes. When evidence shows bugs and maintenance costs, propose a better convention, define its adoption boundary, and plan migration. Keeping flawed practices simply because "it's always been that way" is also a quality problem.

### Local or System-Wide Consistency?

In large systems, different service groups may have distinct requirements and tech stacks. Standardize **communication contracts, shared terminology, and security policies** system-wide, while allowing different internal layouts when justified. Every service does not need the exact same package structure or internal libraries.

### How Many Rules Are Enough?

The more granular rules become, the costlier they are to maintain and the more they constrain flexibility. First pick conventions that prevent misunderstandings, bugs, or cascading changes; automate mechanical checks. If you cannot explain the risk a rule mitigates, reconsider whether that rule is needed.

### When Is an Exception Justified?

Differences are justified when there are **different requirements, different contracts, different boundaries, or compatibility constraints**. Exceptions should be explicit enough that others do not infer any component may adopt the new style freely. For instance, an asynchronous event ingestor needs different failure handling than a synchronous API; both can still obey a common policy on traceability, zero data loss, and error reporting.

## 8. Practice Scenario

An application has two APIs that update order status:

**API A — update shipping status**

- Authorizes the caller before updating.
- If the order does not exist, returns HTTP 404 with code **ORDER_NOT_FOUND**.
- If the state transition is invalid, returns HTTP 409 with code **INVALID_TRANSITION**.
- Logs with **requestId**, without logging authentication tokens.

**API B — cancel order**

- Accesses the repository directly inside the controller without checking caller authorization.
- If the order does not exist, returns HTTP 200 with the string **"FAILED"**.
- If already shipped, silently ignores the request.
- Logs the entire request, including fields containing tokens.

Try answering these questions before checking the hints:

1. Which differences are primarily **consistency** issues, and which also introduce **correctness or security** risks?
2. If both APIs share the same version and have no legacy-client constraints, which contracts should be aligned?
3. Which tests would prove API B complies with critical contracts?
4. Should both APIs be merged immediately into one controller and one shared method? Why or why not?

### Analysis Hints

API B carries serious risks: missing authorization is a security flaw; silently ignoring invalid state can trick callers into believing cancellation succeeded; logging tokens risks secret exposure. Differences in error codes, flow structure, and logging policy show conventions are not applied consistently.

If business requirements and API contracts permit, both should enforce authorization at a trusted boundary, return structured errors with proper status codes, and log only safe fields. Tests can cover: unauthorized caller; non-existent order; canceling a shipped order; successful cancellation; error responses; and verifying sensitive data never appears in logs. Tests must reflect confirmed contracts and run in an appropriate environment.

There is no basis to merge shipping updates and order cancellation into one method yet. They may have distinct transition preconditions and side effects. The aim is **shared control principles and contracts**, while keeping each business operation's responsibility distinct.

## 9. Knowledge Self-Check

**Question 1.** If every class uses the exact same formatter, can we conclude the system is consistent?

*Hint:* Not yet. Formatters only assist syntactic uniformity; they do not prove contracts, data rules, or responsibility organization.

**Question 2.** Two code sections both multiply price by quantity. Should they be placed in a shared class?

*Hint:* Only if they truly share the same meaning, contract, and reason to change. If one computes sales charges and the other computes refunds, check business differences first.

**Question 3.** A long-standing endpoint uses a different error structure with many dependent clients. Should it be changed immediately to match new endpoints?

*Hint:* Never change arbitrarily. Assess compatibility, migration plans, or API versioning, and clarify which convention applies to new endpoints.

**Question 4.** Pick one inconsistent convention in your own project. How would you document the rule, check impact, and automate parts of it?

*Hint:* Specify scope, expected behavior, good/bad examples, verification methods, exceptions, and ownership.

## Key Takeaways

Consistency helps developers **predict accurately how a system works** based on known conventions. It shows up in vocabulary, structure, contracts, data, errors, observability, and testing. Maintaining consistency requires reasoned conventions, reference examples, automated tooling, and code reviews, while respecting genuine differences rooted in business logic or architecture. A reliable, understandable, and easy-to-change system is one where **similar decisions are handled predictably**, and exceptions are clearly explained.
