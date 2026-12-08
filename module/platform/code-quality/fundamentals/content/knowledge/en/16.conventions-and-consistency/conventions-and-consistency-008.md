# Justified Exceptions Instead of Mechanical Compliance

A Java project mandates that method names clearly express business meaning, code follows a formatter, and logic should not be duplicated. Those conventions make code easier for team members to read, modify, and review. Yet mechanical compliance can sometimes backfire: renaming a public method can break legacy clients; forcing every method to have a single return statement can create deep nesting; or merging two snippets that look alike yet follow distinct business rules into one shared function can couple two features unnecessarily.

In the **Conventions and Consistency** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, understand that code quality is not measured by how many formal rules are followed blindly. The goal is keeping source code **reliable, understandable, and changeable**. A justified exception is a **deliberate, scoped, explainable, and verifiable** decision—not an excuse to legitimize personal taste or skip quality checks.

> Follow shared conventions by default. Diverge only when there is a clear technical or business reason, the benefit outweighs the cost of lost consistency, and the exception's scope is controlled.

## 1. Why Are Conventions Needed Before Talking About Exceptions?

A **convention** is a practice agreed upon by a team or ecosystem to cut down repetitive minor decisions. Examples in a Java project:

- Class names use **UpperCamelCase**; method and variable names use **lowerCamelCase**.
- Code formatting follows one unified formatter.
- Directories, packages, and filenames reflect project structure.
- APIs return results and report errors under a consistent contract.
- I/O operations follow clear resource management rules.
- Each module has published logging, testing, and documentation rules.

When components share the same ways of expressing ideas, readers guess less:

| With consistent conventions | When every place does its own thing |
| --- | --- |
| Functionality can be predicted from names and structure | Must read deeply into every method to learn how to use it |
| Code reviews focus on logic and risk | Reviews spend time debating formatting |
| Formatters and linters are easy to automate | Unrelated cosmetic edits clutter diffs |
| New team members onboard into modules faster | Must memorize many unexplained exceptions |
| When modifying APIs, caller expectations are clearer | Each API has unpredictable error and data conventions |

**The value of conventions lies in reducing cognitive load**, not turning every rule into an independent goal. Arbitrary exceptions erode that benefit; justified exceptions prevent conventions from undermining their original purpose.

## 2. Distinguishing Conventions, Guidelines, and Hard Constraints

Not every "rule" can be exempted in the same way.

| Requirement kind | Examples | How to handle when diverging |
| --- | --- | --- |
| **Presentation conventions** | Line wrapping, local variable naming | Can consider small exceptions if readability improves |
| **Design guidelines** | Avoid long methods, minimize dependencies, limit duplication | Weigh trade-offs in context |
| **API contracts** | Parameters, exceptions, JSON field names, retry semantics | Must preserve compatibility or manage contract changes |
| **Business invariants** | Reject negative quantities; never double-charge a single request | Never drop just to "make code shorter" |
| **Safety/security requirements** | Access control checks, SQL parameter binding, secret protection | Only replace with approved safeguards; never disable arbitrarily |
| **Platform/system constraints** | Memory limits, external protocols, supported Java version | Must satisfy environment contract or update supported scope |

For instance, a team rule "avoid multiple returns in a method" can consider an exception when **guard clauses** are clearer. However, you cannot cite "wanting flexibility" to skip authorization checks or accept invalid business states.

If a rule is a mandatory organizational, legal, or interface constraint, changing it must follow the **appropriate approval process**. A comment in code does not make contract-violating behavior valid.

## 3. What Makes an Exception Justified?

A sound exception should answer seven questions:

1. **What is the default convention?** Can a reviewer point to the rule under consideration?
2. **What concrete context makes the rule unsuitable?** Is there a business, compatibility, platform, or measured constraint?
3. **What happens if we enforce the rule anyway?** Does it hurt comprehension, introduce bugs, or raise change cost?
4. **What alternatives were considered?** Could we honor the convention via a simpler redesign?
5. **Where is the exception bounded?** One expression, one method, one adapter, or an entire module?
6. **How do we verify the exception causes no harm?** Are there specific tests, measurements, or compatibility checks?
7. **Who reviews the decision and when?** Is the exception permanent due to contracts, or temporary during a migration?

A note like "written this way because it's faster" is insufficient without evidence where optimization genuinely matters. Likewise, "the team likes this style" is a reason to **adopt a new convention**, not to let every file invent its own format.

### 3.1. Comparing Arbitrary Exceptions vs. Justified Exceptions

| Criterion | Arbitrary exception | Justified exception |
| --- | --- | --- |
| Rationale | "I'm used to writing it this way" | "Renaming would break active public clients" |
| Scope | Ignores rule across an entire module | Keeps one legacy adapter; new APIs follow convention |
| Evidence | None | Compatibility tests, usage data, or relevant benchmarks |
| Risk | Unrecorded | Documented with mitigations |
| Reviewers | Cannot tell why it differs | Understand context and alternatives |
| Duration | Left open indefinitely | Has a review trigger or long-term rationale |

**An exception is not automatically a bug**, nor is it a "new convention" for the whole project. It is a scoped decision, while the default rule remains in force elsewhere.

## 4. Java Example: Guard Clauses Instead of Forcing One Return Point

Suppose an old convention encourages one return statement per method. The original intent may have been making exit paths and cleanup easier to track. Yet for a method checking multiple independent conditions, rigid enforcement creates deep nesting:

~~~java
public String labelFor(User user) {
    String result;
    if (user == null) {
        result = "UNKNOWN";
    } else {
        if (!user.active()) {
            result = "INACTIVE";
        } else {
            if (user.vip()) {
                result = "VIP";
            } else {
                result = "STANDARD";
            }
        }
    }
    return result;
}
~~~

If the contract states: missing user is UNKNOWN; inactive user is INACTIVE; otherwise distinguish VIP, a clearer way to write it is:

~~~java
public String labelFor(User user) {
    if (user == null) {
        return "UNKNOWN";
    }
    if (!user.active()) {
        return "INACTIVE";
    }
    if (user.vip()) {
        return "VIP";
    }
    return "STANDARD";
}
~~~

In both examples, **User** is an illustrative domain type with state-query methods. Assume **active()** and **vip()** are pure, stable reads without side effects.

**Reason for exception:** allow multiple returns to express exclusions right at the top of the method, reducing nesting depth and showing condition priority clearly.

**Scope:** only control-flow layout inside the method; does not change return contracts or error handling. A team may decide to update its convention to allow guard clauses generally when consistently helpful; then no per-use exception record is needed.

**What must be preserved:** never bypass cleanup or alter side effects. For resources managed with **try-with-resources**, returning inside `try` still closes them. If code relies on manual cleanup at the end of a method, redesign resource lifecycles before adding early returns.

### 4.1. Exceptions Do Not Mean Every Return Is Good

A method with ten returns scattered between state updates can still be very hard to follow. When decision logic gets complex, consider extracting well-named rules, returning a suitable result type, or simplifying the state machine.

The goal is **reducing reasoning effort**, not replacing "only one return" with "the more returns the better".

## 5. Java Example: Using `var` or Explicit Types?

Many teams prefer explicit type declarations so readers see data types directly. Since Java 10, **var** for local variables reduces repetition:

~~~java
var items = new ArrayList<OrderLine>();
~~~

Here, the resulting type appears right on the right-hand side and is easy to deduce. Writing the full type name is also valid yet repeats information:

~~~java
ArrayList<OrderLine> items = new ArrayList<OrderLine>();
~~~

In another context, **var** can hide an important type:

~~~java
var result = repository.findById(userId);
~~~

If **repository**'s contract is unfamiliar, readers may not immediately tell whether **result** is **Optional<User>**, **User**, or another wrapper type. You may prefer:

~~~java
Optional<User> user = repository.findById(userId);
~~~

For JDBC resources, explicit types can also highlight lifecycle responsibility:

~~~java
try (Connection connection = dataSource.getConnection()) {
    // Borrow Connection; close runs on block exit.
}
~~~

**var does not disable static type checking in Java**: the compiler infers the type from the initializer expression. The trade-off here is **human readability**, not `var` being "type-unsafe". Both forms work well depending on how obvious the type is and project conventions.

### Reasonable Exception

A project requiring explicit types by default can allow **var when the type is obvious from a constructor or clearly named factory**, while keeping explicit types when the return type carries key contract meaning. State this as a shared guideline instead of leaving each author to guess without criteria.

## 6. Java Example: Do Not Merge Every Similar-Looking Snippet Into One Function

The **DRY (Don't Repeat Yourself)** principle is often misread as "whenever two snippets share characters, extract a shared method".

Suppose two flows start with the same calculation:

~~~java
long reserveForRetail(long requestedVnd) {
    return Math.addExact(requestedVnd, 30_000L);
}

long estimateForWholesale(long requestedVnd) {
    return Math.addExact(requestedVnd, 30_000L);
}
~~~

Right now both calculations look identical. Suppose **retail** adds a fixed shipping fee while **wholesale** adds a separately negotiated logistics buffer. Because the two rules have **independent reasons to change**, merging them into:

~~~java
long addThirtyThousand(long amountVnd) {
    return Math.addExact(amountVnd, 30_000L);
}
~~~

creates only a technical-sounding abstraction that **describes no business rule**. When one policy changes, someone can easily edit the shared function and unintentionally break the other policy.

In such cases, **accepting deliberate duplication of a few lines** is sometimes clearer and safer than premature abstraction. If a genuinely shared concept emerges later, name and extract it based on **sharing the same rule**, not merely identical syntax.

Conversely, if two places must calculate **the exact same tax under one single policy**, leaving the formula scattered is risky. Then extracting a domain-named function with shared tests makes sense.

| Situation | Recommended action |
| --- | --- |
| Two snippets share syntax yet belong to independent policies | Keep separate and document why |
| Two places implement one rule that must stay synchronized | Consolidate under the rule's owner |
| A change in A must never affect B | Avoid unnecessary shared coupling |
| A policy change must apply to both A and B | Prefer a single source of truth |

The point is not "allow unlimited copy-paste", but **avoid confusing syntactic coincidence with duplicated domain knowledge**.

## 7. Exceptions for API Backward Compatibility

Published public API names or data fields may no longer match newer naming conventions. Renaming old names immediately can break clients, plugins, stored data, or dependent projects.

Suppose a Java library already released **getShipFee**, and the team later mandates specifying the **VND** unit in names:

~~~java
public final class ShippingApi {
    public long shippingFeeVnd(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalVnd >= 500_000L ? 0L : 30_000L;
    }

    /**
     * Preserved for existing callers.
     * Prefer shippingFeeVnd for new code.
     */
    @Deprecated(since = "2.0", forRemoval = false)
    public long getShipFee(long subtotalVnd) {
        return shippingFeeVnd(subtotalVnd);
    }
}
~~~

Here **getShipFee** breaks the new naming convention, yet keeping it is a **justified exception**:

- **Reason:** protect existing clients calling the old name.
- **Scope:** a single forwarding method without duplicating fee logic.
- **Verification:** old and new methods return identical results under the active contract.
- **Direction:** new code calls **shippingFeeVnd**; the old method has Javadoc and `@Deprecated`.
- **Limitation:** the example assumes both APIs share semantics. If a new version changes fee logic itself, **do not** blindly forward and alter legacy API behavior without a compatibility plan.

**@Deprecated** is a migration signal, not something that removes or blocks callers by itself. If removal is planned later, follow versioning policies, migration timelines, and consumer notices.

### 7.1. Compatibility Goes Beyond Method Names

Decisions affecting consumers include:

- Parameter order/types and return types.
- Error types, throw timing, and semantics of `null` or `Optional`.
- JSON field names, HTTP status codes, and business statuses.
- Event schemas, DB column names, and message processing order.
- Timeout, retry, and cancellation semantics.

Therefore, before "standardizing" a public API, distinguish **changing internal code presentation** from **changing the contract**. Legacy names can be wrapped in boundary adapters while internal code adopts the new convention.

## 8. Performance Exceptions: Only With Data and Boundaries

Conventions typically encourage readable expressions over premature optimization. On a hot path (*hot path*) called millions of times, a small optimization can matter. The condition is having **evidence from real workloads or proper benchmarks**, not merely a hunch that "loops beat Streams".

For example, if a system repeatedly validates product codes with the same regex:

~~~java
public boolean isValidSku(String sku) {
    return sku != null
            && sku.matches("[A-Z][A-Z0-9-]{0,19}");
}
~~~

In Java, **String.matches** compiles/processes the regex on each call. If profiling proves this check is a real hot spot, retain a precompiled **Pattern**:

~~~java
import java.util.regex.Pattern;

public final class SkuValidator {
    private static final Pattern SKU =
            Pattern.compile("[A-Z][A-Z0-9-]{0,19}");

    private SkuValidator() {}

    public static boolean isValid(String sku) {
        return sku != null && SKU.matcher(sku).matches();
    }
}
~~~

**Pattern** is thread-safe for sharing across threads per Java's contract; each call creates its own **Matcher**. This example avoids storing a **mutable Matcher** in a shared static field.

An exception is justified when:

1. Measurements show pattern compilation/creation is a significant cost.
2. The edit does not alter validation rules.
3. The optimized code remains readable and has boundary tests.
4. Benchmarks reflect real load and target environments.
5. Optimization does not introduce memory, concurrency, or cache-invalidation issues.

Measurements should record **input data, warmup, runtime, methodology, and comparison criteria**. For Java microbenchmarks, use appropriate tooling like JMH when needed, as JIT, GC, and naive timing loops easily mislead. Never claim concrete performance gains without actual verified measurements.

**Important:** for educational examples or features running a few times a day, complex optimizations rarely justify trading away clarity.

## 9. Exceptions Must Never Hide Risks

Sometimes someone finds a convention "annoying" and wants to bypass it:

~~~java
// Never cite shorter code to justify string-concatenating input into SQL.
String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
~~~

When searching by name, **PreparedStatement** with bound parameters remains mandatory. You cannot say "this is just an exception for one method" to bypass a required security control.

Similarly:

- Never skip **authorization checks** because an internal API has "few users".
- Never swallow operational exceptions so every method "returns the same shape".
- Never drop **try-with-resources** when resources must close and call it "simplification".
- Never use **suppress warnings** to mask type or null bugs without understanding the cause.
- Never alter **wire protocol formats** without accounting for active clients.

**Design-convention exceptions** differ from **Java Exceptions**. This lesson uses "exception" primarily as a **justified departure from a default convention**, not encouraging arbitrary throwing or catching of Java `Exception`s.

## 10. Suppressions and Tool Config: Keep Scope as Narrow as Possible

Formatters and linters help by enforcing conventions automatically so reviews focus on substance. Occasionally a warning does not fit an examined case.

For example, an adapter forced to call a deprecated legacy API to keep compatibility:

~~~java
final class LegacyClientAdapter {
    private final LegacyService service;

    LegacyClientAdapter(LegacyService service) {
        this.service = service;
    }

    @SuppressWarnings("deprecation")
    String loadLegacyValue(long id) {
        // Only this bridge uses the legacy API during client migration.
        return service.oldLookup(id);
    }
}
~~~

This is **illustrative** code with a hypothetical **LegacyService** exposing a deprecated **oldLookup** method. **@SuppressWarnings** behavior depends on compiler or tool warning keys; it does not magically silence every linter rule.

When suppression is truly needed:

- Place it on the **smallest scope** the tool supports.
- State a **concrete reason**, such as legacy client compatibility.
- Include **tests** or evidence protecting behavior.
- Track **removal conditions** or why it persists.
- Never bundle unrelated warnings into one module-wide exemption.

Do not disable a warning type project-wide simply because one case is inconvenient to fix. If a linter produces widespread false positives, revise **the convention or tool configuration** via a shared decision instead of opening uncontrolled personal exemptions.

### 10.1. Good Comments Explain "Why"

Low-value comment:

~~~java
// Keep old name because old name is needed.
~~~

More helpful comment:

~~~java
// Keep getShipFee in the public API so 1.x clients continue working;
// new code paths should use shippingFeeVnd.
~~~

The comment describes **compatibility constraints**, not syntax. When compatibility policy changes, update comments and migration docs too.

## 11. Recording Exception Decisions Proportionate to Impact

Not every small choice needs a lengthy architecture document. Yet an exception affecting multiple modules or lasting long-term should have a brief record so future maintainers do not guess.

| Field | Question to record |
| --- | --- |
| **Default convention** | What is the current rule? |
| **Exception** | What differs from the default, and in which file/class/API? |
| **Reason** | Which concrete constraint makes the default unsuitable? |
| **Alternatives** | Were keeping the convention or other designs considered? |
| **Evidence** | Which compatibility tests, benchmarks, incidents, or contracts apply? |
| **Risk/trade-offs** | What consistency loss, coupling, or maintenance cost results? |
| **Mitigations** | Which tests, adapters, docs, alerts, or scope limits protect it? |
| **Review trigger** | When or under what condition should the exception be removed? |

Example of a short record:

~~~text
Convention: New public APIs use names stating the monetary unit.
Exception: Continue providing getShipFee(long) on ShippingApi.
Reason: Legacy clients depend on the public method signature.
Scope: One forwarding bridge method marked @Deprecated.
Alternatives: Rename directly (breaking change),
              release parallel API (bridge chosen).
Required evidence: Equivalence tests for old/new at boundary values.
Risk: Two API names coexist, potentially confusing newcomers.
Mitigation: Javadoc points callers to shippingFeeVnd.
Review: When legacy client support ends under versioning policy.
~~~

For a line-wrapping exception in a tricky expression, a PR note and brief inline comment can suffice. Documentation weight should be **proportional to risk and blast radius**.

## 12. Testing to Protect Exceptions From Regression

Justified exceptions need verification like any other design decision. For the bridge API in Section 7, JUnit 5 tests ensure both names keep identical semantics while supported.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingApiCompatibilityTest {
    private final ShippingApi api = new ShippingApi();

    @Test
    void oldAndNewNamesAgreeBelowThreshold() {
        assertEquals(api.shippingFeeVnd(499_999L),
                api.getShipFee(499_999L));
    }

    @Test
    void oldAndNewNamesAgreeAtThreshold() {
        assertEquals(api.shippingFeeVnd(500_000L),
                api.getShipFee(500_000L));
    }

    @Test
    void oldAndNewNamesRejectNegativeValues() {
        assertThrows(IllegalArgumentException.class,
                () -> api.shippingFeeVnd(-1L));
        assertThrows(IllegalArgumentException.class,
                () -> api.getShipFee(-1L));
    }
}
~~~

JUnit 5 is an external testing library requiring corresponding dependencies. **@Deprecated** may emit warnings when calling the legacy API in tests, which does not invalidate tests. Suppress warnings with justification only when build rules require it.

These cases are valuable because they demonstrate **compatibility between two entry points**, especially at boundary values. If the legacy API previously had distinct behavior, the test oracle must follow the **legacy version's contract**, rather than assuming the new API is automatically the oracle.

### 12.1. Other Kinds of Evidence

| Exception type | Appropriate evidence |
| --- | --- |
| Multiple returns to flatten nesting | Branch/exception tests and control-flow review |
| Keeping legacy API name | Contract tests, client compatibility tests, deprecation plan |
| Optimizing a hot path | Methodical benchmarks/workloads, correctness & concurrency tests |
| Allowing duplication for independent rules | Separate tests per rule, docs explaining independent change reasons |
| Calling legacy API in an adapter | Adapter behavior tests, strict scope limits |
| Suppressing a tool warning | Proof warning does not apply and compensating guardrails |

**Do not treat a green test as proof for every trade-off.** Behavioral tests show outputs stay identical, not that code is more readable. Benchmarks measure performance without proving business correctness. Match evidence to the exception's reason.

## 13. Review Process When a Change Diverges From Conventions

An effective pull request discussion flow:

1. **Confirm the default convention:** avoid debating before agreeing which rule applies.
2. **Ask for contextual rationale:** compatibility, clarity, performance, security, or platform constraint?
3. **Check default alternatives:** could we follow the convention and still meet the goal?
4. **Compare options:** weigh correctness, readability, changeability, cost, and risk.
5. **Narrow the scope:** isolate with an adapter, helper, comment, or narrowest suppression.
6. **Verify contracts:** test boundary values, errors, side effects, legacy clients, and performance where relevant.
7. **Record the decision:** brief note in PR, code comment, or design doc if long-lived.
8. **Review periodically:** once original conditions expire, remove the exception to cut maintenance cost.

In review, asking **"which quality property does this convention protect?"** is usually more helpful than **"does this file follow the rule?"**. When everyone grasps the purpose, keeping defaults or granting exceptions becomes grounded.

### 13.1. When Exceptions Appear Frequently

If many methods need an "exception" to the exact same rule, **the convention itself may no longer fit**. For instance, if guard clauses repeatedly make code clearer without adding risk, the team can update the official rule.

Changing a shared convention requires:

- Clear goal and illustrative examples.
- Defined applicability boundaries for new vs. legacy code.
- Updating formatters, linters, or checklists.
- Avoiding mass cosmetic rewrites that clutter business diffs.
- Agreeing how legacy modules transition over time.

**Frequent exceptions of the same kind signal a rule needing revision**, not a reason to turn off all checks.

## 14. Common Misconceptions

**"Having conventions means zero exceptions allowed."** Conventions reduce complexity. Scoped, justified exceptions preserve that intent in special circumstances.

**"Personal preference is reason enough."** Habit or taste does not prove benefits exceed consistency costs. Ground reasons in behavior or concrete constraints.

**"Working code can skip formatters, naming conventions, and docs."** Correctness is one quality dimension. Consistent expression lets future readers understand, review, and edit safely.

**"Renaming for consistency is always a safe refactor."** Renaming a public API, JSON field, or event protocol can break callers even when internals compile cleanly.

**"Never duplicate any line of code."** Two syntactically identical snippets do not necessarily encode the same rule. Look at **reasons to change**, not just repeated lines.

**"Performance optimization is always valid grounds to break conventions."** Require bottleneck measurements and verify contracts and risks are not compromised.

**"`@SuppressWarnings` makes the issue go away."** Suppression hides a tool warning without fixing underlying bugs. Understand the root cause and narrow the scope.

**"An approved exception stays valid forever."** Once clients migrate, platform limits change, or benchmarks no longer hold, re-evaluate the exception.

## 15. Practice Scenarios

A team building a Java orders service has these conventions:

~~~text
A. New public method names must express clear business meaning.
B. Prefer a single return statement per method.
C. Do not duplicate logic.
D. Declare explicit types for every local variable.
E. Compiler and linter warnings must be resolved.
F. APIs must not change behavior outside published contracts.
~~~

The team is reviewing four pull requests:

1. **PR-1:** renames an old public method **getShipFee** to **shippingFeeVnd**, deleting the old name immediately to "match the standard"; external modules still call the old method.
2. **PR-2:** replaces three nested `if` levels with early-return guard clauses, preserving results, errors, and cleanup.
3. **PR-3:** merges two similar-looking calculations for **retail** and **wholesale** into one shared helper, even though each policy has its own owner and release schedule.
4. **PR-4:** puts **@SuppressWarnings** on an entire class because of one deprecated API call in an adapter.

Analyze using these questions:

1. Which PRs are **enforcing conventions mechanically** and risk backfiring?
2. Which exceptions should be allowed in a narrower scope? Why?
3. Which cases require **compatibility testing**, and which require **branch tests or independent business tests**?
4. Where should PR-4 limit its suppression, and what reason must be documented?
5. When should accepting an exception lead to **updating the shared convention**?
6. Propose a short decision-record template for keeping the legacy API.

**Comparison hints:** PR-1 must not delete an actively consumed API name immediately; provide the new name while keeping a deprecated adapter and compatibility tests. PR-2 can be a justified exception to the single-return rule when branches are clearer and cleanup is unaffected; if common, revisit the rule. PR-3 must examine whether both calculations share **the same domain knowledge** or coincidentally share numbers; mechanical merging creates unwanted coupling. PR-4 should narrow suppression to the single method or smallest supported scope, noting the compatibility constraint and removal condition.

## 16. Key Takeaways

- **Conventions** create consistency to reduce reading and change effort; they are not goals independent of software quality.
- A **justified exception** requires concrete context, trade-off analysis, narrow scope, matching evidence, and a review trigger.
- Be flexible on **presentation or structural conventions** when doing so makes code clearer and safer; never grant exceptions to skip **business invariants, security controls, or public contracts**.
- **API compatibility, independent business rules, and measured performance** can be valid reasons; personal taste and unmeasured optimizations rarely suffice.
- When the same exception recurs widely, consider **improving the shared convention** rather than piling up hard-to-maintain exemptions.
