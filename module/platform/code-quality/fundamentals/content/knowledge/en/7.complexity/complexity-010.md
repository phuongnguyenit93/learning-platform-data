# Limits of Splitting Code by Line Count

In the **Complexity** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine a common misconception when improving source code: **simply splitting a long method into many short methods will make the code simpler**.

Splitting code often helps, yet **line count is a signal to inspect, not a complete measure of complexity**. A 60-line method with three clear business steps can be easier to understand than a chain of 12 five-line methods that a reader must trace just to find which condition actually decides the result. Conversely, a 12-line method packed with nested expressions, hidden state, and unpredictable side effects can be very hard to maintain.

The goal of **CODE_QUALITY_FUNDAMENTALS** is to understand the attributes that determine whether source code is **reliable, understandable, and modifiable**. Therefore, the question to ask when splitting code is:

> **After splitting, is it easier for a maintainer to understand behavior, find where to edit, and verify the result?**

If the only answer is “each method is shorter now,” the improvement may be merely cosmetic.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **code length**, **control-flow complexity**, **cognitive complexity**, and **coordination complexity between components**.
2. Explain why splitting methods by line count can relocate complexity from one place to many places without eliminating it.
3. Identify signs of beneficial splitting: clear responsibilities, meaningful names, small interfaces, reduced hidden state, and sensible test boundaries.
4. Identify excessive splitting: chains of intermediate helpers, passing many parameters, call-order dependencies, and jumping across multiple files to understand one rule.
5. Preserve behavior during refactoring, including condition evaluation order, exceptions, rounding, transactions, and side effects.
6. Evaluate refactorings by cost of reading, editing, testing, and reviewing rather than relying solely on line-count metrics.

## 2. Why Is Line Count Insufficient to Measure Complexity?

Length is the amount of code expressed within a scope: lines, statements, or tokens. It is easy to measure and useful to **flag areas worth inspecting**, yet by itself it does not show how hard the logic is.

Compare two Java examples:

~~~java
int maxOfThree(int a, int b, int c) {
    int max = a;
    if (b > max) {
        max = b;
    }
    if (c > max) {
        max = c;
    }
    return max;
}
~~~

~~~java
int result(int a, int b, int c) {
    return a > b ? (a > c ? a : c) : (b > c ? b : c);
}
~~~

The second example has fewer lines, yet requires decoding nested ternary branches. Both versions pick the largest of three numbers with identical behavior including ties, yet the first version usually lets newcomers trace the conditions more easily.

A long method may also consist mostly of **structured data declarations** or linear processing steps. Conversely, a very short method might call multiple external tasks, spawn asynchronous flows, or apply an unpredictable business condition.

### 2.1. Four Dimensions to Distinguish

| Dimension | Evaluation question | What line count fails to show |
| --- | --- | --- |
| **Code length (size)** | How many lines does it take to express the code? | Purpose, difficulty per line, coupling level. |
| **Control-flow complexity** | How many conditions, branches, loops, and paths must be examined? | Moving branches into helpers can leave total business branches unchanged. |
| **Cognitive complexity** | How many conditions, states, and relationships must the reader hold in mind? | A short method full of vague names can be very hard to understand. |
| **Coupling complexity** | How many methods, classes, contracts, and call orders must be understood to explain behavior? | After splitting into many helpers, navigation cost can rise. |

Complexity can also be **algorithmic** (time and memory relative to input size) or **operational** (retries, transactions, distribution, network failures). Splitting files does not automatically improve those aspects.

### 2.2. A Mental Model for Comprehension Cost

To explain a feature's behavior, a reader typically needs to:

~~~text
Find the entry point
      ↓
Understand conditions and processing order
      ↓
Follow important calls
      ↓
Connect data, state, and side effects
      ↓
Determine outcomes and failure cases
~~~

Extracting a method can lower effort in the “understand local conditions” step, yet raise effort in “follow calls” if names lack sufficient information.

You can think of **comprehension cost ≈ local logic reading cost + cost of following relationships between parts + cost of finding and holding context**. This is a qualitative analysis tool, **not a precise scoring formula**; these components can interact.

## 3. When Does Splitting Actually Help?

A good extraction places a **nameable concept** inside a sensible boundary. At the call site, the name communicates intent; when details need editing, readers know exactly where to open.

### 3.1. Split by Responsibility, Not Length

Suppose quote processing comprises three decisions:

1. Validate order data.
2. Apply discount policy.
3. Calculate shipping fee and total.

If one team maintains discount policy and another maintains shipping fees, separating those two policies has a clear basis: **they change for different reasons**.

If the whole feature is merely comparing two numbers with no sign of variants emerging, creating an interface, a factory, and three helper classes can make it harder to understand.

### 3.2. Names Must Replace Some Reading Effort

Names like `calculateMembershipDiscount`, `validatePaymentRequest`, and `isEligibleForRefund` convey business meaning. Names like `processStep1`, `handleData`, `doCalculation`, or `helper2` force the reader to open the implementation just to learn the purpose.

A helpful check:

> “Reading only the method name at the call site, do I understand **why** this step exists?”

If not, extraction may just add another layer hiding information.

### 3.3. Boundaries Need Simple Contracts

A good helper generally takes the data it needs, returns an easily explained result, and has few hidden dependencies. If calling a helper requires knowing which three object fields were already populated in earlier steps, that method is not genuinely independent.

Verifiable benefits include:

- A rule can be tested independently with explicit inputs.
- When a policy changes, edit locations and impact scope are easy to identify.
- The main flow stays concise at the conceptual level without losing key steps.
- Duplicated code sharing the same meaning is consolidated under one responsible source.
- Reviewers can check boundary contracts instead of reading duplicated detail blocks in many places.

Not every extraction must deliver all of these; what matters is **a practical reason substantial enough to outweigh adding another call and boundary**.

## 4. Mechanical Splitting Can Harm Understandability

### 4.1. Splitting by Line Count Produces Meaningless Names

Consider the earlier example:

~~~java
int calculateFee(int subtotalCents) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
    if (subtotalCents >= 500_000) {
        return 0;
    }
    return 30_000;
}
~~~

With a rule like “maximum three lines per method,” we might end up with:

~~~java
int calculateFee(int subtotalCents) {
    check1(subtotalCents);
    return check2(subtotalCents) ? 0 : value1();
}

void check1(int amount) {
    if (amount < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
}

boolean check2(int amount) {
    return amount >= 500_000;
}

int value1() {
    return 30_000;
}
~~~

The latter has shorter methods, yet readers must open `check1`, `check2`, and `value1` to understand three things immediately visible in one function. There is no new responsibility, no new variant, and no meaningful reuse. **Complexity was converted into navigation and naming overhead.**

For a small, clear rule used in one place, **keeping the original method** can be the better choice.

### 4.2. Forwarding Chains Adding No Information

~~~java
void handle(Request request) {
    process(request);
}

void process(Request request) {
    execute(request);
}

void execute(Request request) {
    send(request);
}
~~~

When methods merely forward arguments without establishing a contract, authorization, transaction, or clear behavior, readers must hop through multiple middlemen just to find the call that actually does work.

A thin wrapper can still be useful when it serves as a stable API boundary, a data-type adapter, or an error/access-control point. Yet that wrapper should **express an explainable responsibility**, not exist merely to trim line counts.

### 4.3. Implicit State Makes Helpers Depend on Call Order

~~~java
class QuoteBuilder {
    private long subtotal;
    private long discount;

    void loadSubtotal(Order order) {
        subtotal = order.subtotalCents();
    }

    void applyDiscount() {
        discount = subtotal / 10;
    }

    long total() {
        return subtotal - discount;
    }
}
~~~

Every method is short, yet `applyDiscount` works only after `loadSubtotal` has run, and `total` depends on state left by prior steps. If an instance is reused, stale data from an earlier call can leak in.

In this case, a function accepting parameters and returning a clear result is easier to test and harder to misuse:

~~~java
static long discountedTotal(long subtotalCents) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
    return subtotalCents - subtotalCents / 10;
}
~~~

Eliminating implicit state can improve reasoning far more than shaving off a few lines.

### 4.4. Passing Too Many Parameters and Intermediate Results

If extracting part of a long method requires a helper taking 10 parameters and returning an 8-field object just to “get local variables out,” we may be **cutting across a naturally cohesive block of logic**. Before introducing an intermediate object, check:

- Does the helper represent its own domain concept?
- Do those parameters naturally belong to one data type?
- Should any state simply be computed directly where it is used?
- Are we passing data around solely to keep a code block under a line threshold?

A new data type helps when it represents a real concept such as `ShippingPolicy`; it helps far less when it is merely `MethodParameters1` bundling every local variable from the old method.

## 5. Java Example: Same Business Logic, Three Ways to Organize

Suppose an order-quoting application has a simple policy:

- Merchandise subtotal (`subtotalCents`) must be non-negative.
- **Premium** customers with orders of at least 200,000 minor currency units receive **10% off subtotal**, rounded down to the nearest minor unit.
- Orders with subtotal of at least 500,000 ship free; below that, shipping is 30,000.
- The shipping threshold is based on **pre-discount subtotal**.
- Total payable equals subtotal minus discount plus shipping fee.
- For orders with invalid input data, throw an error.

To focus on structural complexity, examples use Java 17+ with `record` and `long`. Minor currency units avoid floating-point arithmetic on money. This example scope does not address taxes, multiple currencies, time-varying policies, or payment transactions.

Data types:

~~~java
record Customer(boolean premium) {}
record Order(long subtotalCents, Customer customer) {}
record Quote(long discountCents, long shippingCents, long totalCents) {}
~~~

### 5.1. Option A: One Short, Cohesive, Easy-to-Follow Method

~~~java
import java.util.Objects;

final class QuoteService {
    static Quote quote(Order order) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(order.customer(), "customer");

        long subtotal = order.subtotalCents();
        if (subtotal < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long discount = order.customer().premium() && subtotal >= 200_000
                ? subtotal / 10
                : 0;
        long shipping = subtotal >= 500_000 ? 0 : 30_000;
        long total = Math.addExact(
                Math.subtractExact(subtotal, discount), shipping);

        return new Quote(discount, shipping, total);
    }
}
~~~

Behavior reads sequentially: validate → compute discount → compute shipping → compute total → return quote. Related calculations sit together in one short scope with no mutable object state.

**Strengths:** few navigation hops, entire calculation visible at once, easily testable as a pure function. **Limitation:** if discount or shipping rules frequently grow variants, this single method must be edited whenever a new variant appears.

While the policy remains simple, **there is no compelling reason to force extra method splits**.

### 5.2. Option B: Splitting to Hit a Line-Count Target

~~~java
final class SplitByLineCount {
    static Quote quote(Order order) {
        validate(order);
        long subtotal = order.subtotalCents();
        long d = part1(order, subtotal);
        long s = part2(subtotal);
        return part3(subtotal, d, s);
    }

    private static void validate(Order order) {
        java.util.Objects.requireNonNull(order, "order");
        java.util.Objects.requireNonNull(order.customer(), "customer");
        if (order.subtotalCents() < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
    }

    private static long part1(Order order, long subtotal) {
        return order.customer().premium() && subtotal >= 200_000
                ? subtotal / 10 : 0;
    }

    private static long part2(long subtotal) {
        return subtotal >= 500_000 ? 0 : 30_000;
    }

    private static Quote part3(long subtotal, long d, long s) {
        long total = Math.addExact(Math.subtractExact(subtotal, d), s);
        return new Quote(d, s, total);
    }
}
~~~

Calculations produce the same results as Option A for valid data, yet calling `part1`, `part2`, `part3` forces readers to inspect each implementation. Parameters `d` and `s` also obscure domain meaning. Splitting removed zero conditions or formulas.

Even if a tool reports fewer lines per method, **total comprehension and change cost can rise**.

### 5.3. Option C: Splitting by Rules with Independent Reasons to Change

If over time discounts and shipping are genuinely maintained as separate policies, you can write:

~~~java
import java.util.Objects;

final class QuoteServiceByPolicy {
    static Quote quote(Order order) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(order.customer(), "customer");

        long subtotal = order.subtotalCents();
        if (subtotal < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long discount = membershipDiscount(order.customer(), subtotal);
        long shipping = shippingFee(subtotal);
        long total = Math.addExact(
                Math.subtractExact(subtotal, discount), shipping);

        return new Quote(discount, shipping, total);
    }

    private static long membershipDiscount(Customer customer, long subtotal) {
        return customer.premium() && subtotal >= 200_000
                ? subtotal / 10
                : 0;
    }

    private static long shippingFee(long subtotal) {
        return subtotal >= 500_000 ? 0 : 30_000;
    }
}
~~~

The difference is not line count, but the two names `membershipDiscount` and `shippingFee` describing **two responsibilities that can evolve independently**. At the call site, readers see the pricing sequence; when editing the discount policy, they know where to go and can focus on its boundary cases.

Still, if each rule remains a single comparison with no real independent change, Option A **may still be easier to read**. A “clean” extraction is not automatically mandatory.

### 5.4. Comparing the Three Options

| Criterion | A: cohesive single method | B: split by line count | C: split by responsibility |
| --- | --- | --- | --- |
| Reading the entire calculation | Directly in one place. | Must open three vaguely named helpers. | Read flow in one place, inspect rules when needed. |
| Business responsibilities | Visible in one method. | Split into poorly named parts. | Explicitly names discount and shipping. |
| Boundary overhead | Minimal. | Higher, with no clear benefit. | Has overhead, worthwhile when policies evolve. |
| Changing fee threshold | Edit in quote method. | Edit `part2`, remembering what `part2` means. | Edit `shippingFee`. |
| Ensuring correctness | Depends on tests, contracts, and reviews. | Does not rise just by adding helpers. | Also requires tests, contracts, and reviews. |

The three options illustrate **a contextual decision**. No “max N lines per method” rule can pick the right answer without understanding the domain and team.

## 6. Preserving Behavior Matters More Than Cutting Lines

Splitting is commonly performed during a **refactoring**: improving structure while preserving observable behavior. Moving statements into helpers can alter behavior if not checked carefully.

### 6.1. Check Order and Exceptions

~~~java
if (order == null) {
    throw new IllegalArgumentException("Missing order");
}
if (order.customer() == null) {
    throw new IllegalArgumentException("Missing customer");
}
~~~

Do not merge or reorder checks arbitrarily if callers rely on specific exception types and error messages. `order.customer()` throws `NullPointerException` when `order` is `null`. Even changing an error message can break tests or API contracts.

In Options A–C, calling `Objects.requireNonNull` in the same order gives all versions the same input-error convention. In real codebases, confirm the **existing contract** rather than inventing new exception types during refactoring.

### 6.2. Side Effects and Execution Timing

~~~java
if (hasPermission(user) && reserveInventory(order)) {
    confirmOrder(order);
}
~~~

`hasPermission` and `reserveInventory` may touch external state. Reordering them or calling `reserveInventory` before checking permission can create unintended side effects. Java evaluates `&&` left-to-right with short-circuiting; extracting helpers in a way that alters order changes behavior.

When refactoring, verify:

- Which calls can write data, emit events, call APIs, or write logs?
- Which conditions must run before side effects?
- Where do exceptions arise, and are they handled equivalently?
- Can state change between calls?
- Do steps share a transaction or synchronization boundary?

### 6.3. Arithmetic, Rounding, and Overflow

In the quoting example, `subtotal / 10` rounds down to the smallest currency unit per the illustrative policy. Replacing it with `Math.round(subtotal * 0.1)` can yield different answers due to rounding and floating-point arithmetic, even if shorter.

Likewise, replacing `Math.addExact` with `+` changes behavior on `long` overflow. **Method extraction is not an excuse to silently alter algorithms** when the task scope is preserving behavior.

### 6.4. Resources and Transactions

With databases, a long block of code may execute inside a single transaction. Splitting operations into independent services where each opens its own transaction can change atomicity. When one step succeeds and the next fails, data can enter states the old version never allowed.

For resources like streams or connections, placing early `return`s inside helpers must be checked against cleanup mechanisms like `try-with-resources`.

**Lesson:** new source-code boundaries do not automatically align with **transaction, synchronization, and resource-lifecycle boundaries**. Those execution boundaries must be preserved explicitly.

## 7. Test to Evaluate Refactorings, Not Just Count Methods

A test suite for the quoting example can protect conditions and boundary values. The tests below use JUnit 5, assuming `Customer`, `Order`, `Quote`, and `QuoteServiceByPolicy` are declared as in Section 5 within an appropriate source set.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class QuoteServiceByPolicyTest {
    @Test
    void premiumCustomerGetsDiscountAtMinimum() {
        Quote quote = QuoteServiceByPolicy.quote(
                new Order(200_000, new Customer(true)));

        assertEquals(20_000, quote.discountCents());
        assertEquals(30_000, quote.shippingCents());
        assertEquals(210_000, quote.totalCents());
    }

    @Test
    void premiumCustomerBelowDiscountThresholdHasNoDiscount() {
        Quote quote = QuoteServiceByPolicy.quote(
                new Order(199_999, new Customer(true)));

        assertEquals(0, quote.discountCents());
        assertEquals(30_000, quote.shippingCents());
        assertEquals(229_999, quote.totalCents());
    }

    @Test
    void shippingUsesSubtotalBeforeDiscount() {
        Quote quote = QuoteServiceByPolicy.quote(
                new Order(500_000, new Customer(true)));

        assertEquals(50_000, quote.discountCents());
        assertEquals(0, quote.shippingCents());
        assertEquals(450_000, quote.totalCents());
    }

    @Test
    void regularCustomerDoesNotGetDiscount() {
        Quote quote = QuoteServiceByPolicy.quote(
                new Order(500_000, new Customer(false)));

        assertEquals(0, quote.discountCents());
        assertEquals(500_000, quote.totalCents());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> QuoteServiceByPolicy.quote(
                        new Order(-1, new Customer(true))));
    }

    @Test
    void rejectsMissingCustomer() {
        assertThrows(NullPointerException.class,
                () -> QuoteServiceByPolicy.quote(new Order(100_000, null)));
    }
}
~~~

These tests verify the **observable contract** via return values and exceptions. They do not depend on whether the policy sits in one method or three private methods, allowing maintainers to restructure safely with evidence for critical behavior.

For a behavior-preserving refactoring, you can run the same cases against **before and after versions**, comparing outputs, exceptions, and side effects. If users already rely on an existing behavior, any unintended change must be caught before accepting the refactoring.

Higher coverage or test counts do not automatically prove a refactoring is safe. Check whether tests use the right oracles, hit boundaries, and cover areas prone to behavioral drift.

## 8. Splitting Does Not Automatically Reduce Algorithmic Complexity

Consider checking whether any product code appears on a blocklist. Simple approach:

~~~java
static boolean hasBlockedProduct(
        java.util.List<String> productCodes,
        java.util.List<String> blockedCodes) {
    for (String code : productCodes) {
        if (blockedCodes.contains(code)) {
            return true;
        }
    }
    return false;
}
~~~

With `n` product codes and `m` blocked codes, if `blockedCodes` is a standard list, `contains` can scan up to `m` elements, giving worst-case time **O(n × m)**. Extracting the check into a helper:

~~~java
static boolean isBlocked(
        String code, java.util.List<String> blockedCodes) {
    return blockedCodes.contains(code);
}
~~~

does not change the underlying algorithm; the outer loop still triggers repeated linear scans.

When requirements and data fit, a set can be used:

~~~java
static boolean hasBlockedProduct(
        java.util.List<String> productCodes,
        java.util.List<String> blockedCodes) {
    java.util.Set<String> blocked = new java.util.HashSet<>(blockedCodes);
    for (String code : productCodes) {
        if (blocked.contains(code)) {
            return true;
        }
    }
    return false;
}
~~~

Assuming reasonable hash distribution, building the `HashSet` takes O(m) average time and each lookup takes near O(1) average time, yielding **O(n + m) expected time** at the cost of O(m) extra memory. That is an **algorithm and data-structure change**, not merely splitting lines. Building the set may not pay off if lists are tiny or the function is rarely called.

Big-O does not capture readability, yet this example shows you must address **the true source of complexity**: method splitting improves code organization, whereas changing the algorithm reduces operations on large inputs.

## 9. Reading Quality Metrics in Context

### 9.1. Lines of Code (LOC)

LOC helps spot overly long methods to review, monitor module size trends, or notice a component taking on too many responsibilities.

However, LOC is affected by formatting, comments, blank lines, multi-line expressions, and coding style. Never conclude “A is better than B” just because A has 20 lines and B has 40.

### 9.2. Cyclomatic Complexity

Cyclomatic complexity reflects the number of linearly independent paths in the control-flow graph for an analyzed scope. Branching conditions usually increase the metric; exact values depend on the model and tool.

Moving branches into helpers can lower the **caller method's** score while all business decisions still live in the helpers. You cannot look only at one top-level score and claim **overall behavior got simpler**.

### 9.3. Cognitive Complexity

Cognitive complexity tools aim to reflect factors that make control flow hard to follow, such as nesting and control jumps. They are helpful for spotting code worth reviewing carefully.

However, tools do not know domain meaning, team familiarity, or the cost of jumping across files. Splitting methods can lower per-method scores while forcing readers through a deeper call graph.

### 9.4. Coupling, Cohesion, and Change Impact

A module with good **cohesion** focuses on one related responsibility; **coupling** between modules measures how tightly they depend on each other. Splitting many classes just to keep each class short can raise coupling without clarifying responsibilities.

A practical question: when rule A changes, how many places must be edited and how many other parts risk impact? If “a minor tweak” requires touching four helpers, two intermediate DTOs, and a factory, the structure imposes notable coordination cost.

### 9.5. Putting Metrics into One Picture

| Signal | Useful question to ask | What not to infer |
| --- | --- | --- |
| Long method | Is it mixing multiple responsibilities or branches? | That slicing it into short functions is automatically good. |
| High cyclomatic complexity | Do more branches and error paths need testing? | That extracting branches into helpers removes logical risk. |
| High cognitive complexity | Are there deeply nested conditions or hard-to-trace flows? | That a low score guarantees fast human comprehension. |
| Too many small helpers | Is there a missing overarching concept or redundant wrappers? | That every small helper is bad. |
| Many classes edited for one requirement | Do responsibility boundaries match axes of change? | That everything belongs in one file. |
| Regression tests break easily on refactor | Are tests coupled to implementation details, or did behavior change? | That failing tests should simply be deleted. |

Metrics should **open a quality investigation**, not replace reviewer judgment.

## 10. When Should Code Stay Together?

There are cases where reading one continuous block is more valuable than splitting into multiple methods:

- **Small algorithms with tightly coupled steps:** understanding step three requires seeing variables computed in steps one and two; splitting can inflate parameter lists and data plumbing.
- **Linear data transformations:** sequential, straightforward steps with minimal state can read cleanly in one place.
- **Logic inside an explicit resource or transaction scope:** readers need to see operation order and cleanup guarantees together.
- **Small single-use rules:** extraction may add no meaningful name or independent testability.
- **Conditions that must be viewed together:** when splitting hides an important correlation between checks.

Keeping code together does not mean accepting arbitrarily huge methods. When a block accumulates multiple reasons to change, hard-to-follow branches, or unrelated data, consider splitting by responsibility.

### 10.1. “More Lines” Is Sometimes a Form of Transparency

An explicit lookup table can be longer yet easier to audit than a clever short algorithm full of unpredictable branches. For instance, with a finite set of status codes and distinct mapping rules, a clear, well-tested `switch` often helps reviewers check every case better than complex reflection or dynamic config.

Do not replace an easy-to-audit structure with a hard-to-trace mechanism just to reduce visible line count.

## 11. When Should You Split a Method, Class, or Module?

Splitting should reflect **boundaries of responsibility and change**. Start with three questions:

1. **Does this block do one thing that can be given its own name?** If yes, extracting a method can clarify intent.
2. **Does it have its own data and invariants?** If yes, a dedicated data type or class with clear responsibility may fit.
3. **Does it have a different lifecycle, dependencies, policy, or owning team?** If yes, a module boundary may be warranted.

Scale extraction to actual need. For instance, to vary a price threshold, a parameter or validated configuration usually suffices—do not spin up a microservice. When policies genuinely differ and evolve independently, separating components with explicit contracts can lower change cost.

### 11.1. Trade-offs of Extraction

| Potential benefit | Cost to weigh |
| --- | --- |
| Names a rule and reduces noise at the call site. | Adds a navigation step when inspecting implementation. |
| Creates an independent testing point. | Can invite tests tightly coupled to private implementation details. |
| Isolates volatile policies. | Adds interfaces, types, or parameters to maintain. |
| Narrows component responsibility. | Increases coupling and edit points if split along the wrong boundary. |
| Reuses a rule with identical meaning. | Risks creating a “shared utility” holding unrelated responsibilities. |
| Enables independent deployment or ownership of a module. | Increases integration, versioning, monitoring, and operational cost. |

A quality extraction **increases clarity at both the call site and the definition**, rather than merely making the call site look tidy.

## 12. Review Case Study: Splitting 240 Lines into 24 Methods

A pull request replaces a 240-line request-handling method with 24 methods of roughly 10 lines each. The author notes: “Eliminated long method; all functions are now under the 15-line limit.”

During review, the team finds:

- Many helpers are named `step1`, `step2`, `handleResult`.
- Six helpers read and mutate a single `ProcessingContext` object holding many mutable fields.
- Determining when an order gets rejected requires opening 11 methods.
- Several exceptions are caught and replaced with defaults, whereas the old version propagated errors.
- All existing tests pass, yet there are no tests for external service timeouts.

### 12.1. Why Cannot We Conclude “It Got Simpler”?

The 15-line cap was met, yet readers must trace **many calls and shared mutable state**. Changing exception handling may have broken the contract. Existing tests miss timeout scenarios, so a critical regression could slip through.

The fix is not simply merging everything back together. Determine:

- Which business responsibilities can genuinely be separated?
- Which steps merely pass data or mutate state without a meaningful name?
- Can mutable `ProcessingContext` be replaced by explicit stage outputs?
- Which failure cases belong to the contract and require tests?
- During review, can success and failure paths be explained with a brief flow diagram?

### 12.2. A Reasonable Refactoring Direction

Suppose the feature comprises: **validate request → check policy → reserve inventory → create order → send confirmation**. One orchestrator method calling steps with business names makes the overall flow readable. Complex policy logic moves to dedicated components; storage and external service calls get explicit error and result contracts.

If reserving inventory and creating the order require special consistency guarantees, design that boundary at the business and infrastructure level—not by line count. Add integration tests for mid-flow failures and appropriate compensating actions.

The goal is for **readers to see intent, boundaries, and side effects**, not to inflate method count.

## 13. Decision Process When Considering Splitting Code

Apply this sequence during refactoring or code review:

**Step 1 — Describe behavior before editing.** Identify inputs, outputs, errors, side effects, and invariants to preserve. List risky boundary cases.

**Step 2 — Pinpoint the source of confusion.** Are readers tripped up by deep nesting, mixed responsibilities, long-lived state variables, unclear names, poor algorithms, or external dependencies? Do not assume line count is the cause.

**Step 3 — Name the responsibility to extract.** If you cannot give it a meaningful name, first clarify conditions, reduce state, or clean up local structure. Never create helpers just to satisfy a line threshold.

**Step 4 — Choose the smallest useful split scope.** Prefer extracting a cohesive block. Move to a new class or module only when there is a real data, policy, or ownership boundary.

**Step 5 — Read at both levels.** Looking at the caller, is the main flow clear? Opening the helper, is the logic self-contained with a clear contract? Do you have to jump across multiple files to explain one small condition?

**Step 6 — Verify behavior.** Run relevant tests; check exceptions, side-effect ordering, transactions, rounding, and boundary data. Add tests where meaningful gaps appear.

**Step 7 — Evaluate post-change benefit.** Can reviewers find where to make edits faster, deal with less implicit state, and touch fewer places per change? If only per-method line count dropped, reconsider.

### 13.1. Example Explaining Trade-offs in a PR

> “Discount and shipping policies are now updated independently by two teams. I extracted both calculations into domain-named methods so editors can locate the exact rule quickly. The quote method still shows the sequence, rounding, and total calculation; tests at the 200,000 and 500,000 thresholds protect behavior. I kept the final sum inline at the call site because it is a short calculation best read alongside the quote.”

A note like this lets reviewers check **reason for change, responsibilities, and evidence**, far more helpful than “reduced line count.”

## 14. Self-Check Questions

1. A 70-line function builds a single report through sequential steps. Should it be split into seven 10-line functions? Which signals decide?
2. An 8-line function contains four nested ternary operators. Why does low line count not prove it is readable?
3. After extracting methods, the caller's cyclomatic score drops, yet business branch count stays unchanged. What can you conclude, and what can you not conclude?
4. A helper takes 12 parameters and changes alongside three other helpers on every feature request. What boundary should you re-examine?
5. When extracting fee logic into `ShippingPolicy`, which tests verify that behavior did not change?

**Answer hints:**

- For question 1, look for independent responsibilities, tracking difficulty, and navigation cost; no need to split just for crossing a line threshold.
- For question 2, nested conditionals and unclear names raise cognitive load.
- For question 3, the caller may be locally simpler, yet you must read the helpers to evaluate the full feature.
- For question 4, the extracted slice may lack a real responsibility of its own or data may be poorly grouped.
- For question 5, test at the threshold, just below it, eligible/ineligible customers, input exceptions, rounding, and any contracted side effects.

## 15. Practical Checklist for Review and Refactoring

- [ ] I know the specific source of confusion; I am not using code length as the sole reason to split.
- [ ] The extracted responsibility has a clear business or technical name.
- [ ] After splitting, the main flow can be understood without opening many vague helpers.
- [ ] Helpers accept explicit inputs and return clear outputs, minimizing reliance on implicit state or call order.
- [ ] I did not create forwarding wrappers or intermediate objects solely to keep methods under a line limit.
- [ ] Rules that change together stay within a clearly responsible scope.
- [ ] Splitting preserves input contracts, exceptions, evaluation order, and side effects.
- [ ] Calculations involving money, time, arithmetic, or transactions are checked at boundary values.
- [ ] Algorithmic complexity, memory, I/O, and integration impacts are assessed separately.
- [ ] LOC, cyclomatic, and cognitive complexity metrics are used as review prompts, not absolute targets.
- [ ] Tests verify observable behavior without coupling tightly to private helper structure.
- [ ] Another maintainer can quickly identify where to edit when requirements change.

## 16. Conclusion

**Splitting by line count has limited value**: it can improve presentation and help isolate a clear responsibility, yet it can also add call layers, hidden state, and tracking overhead. Reducing lines per method does not by itself reduce business decisions, algorithmic difficulty, or integration risks.

In **CODE_QUALITY_FUNDAMENTALS**, good code structure helps maintainers **understand behavior, trust what has been verified, and edit the right place with minimal unintended impact**. Split based on **intent, responsibility, and evidence of change cost**, while keeping simple, cohesive logic together when that is the easiest way to understand it.
