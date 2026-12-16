# Defining Properties, Scope, and Assumptions Before Claiming Correctness

## Learning Objectives

A static analysis tool reporting **“no errors found”** does not mean the entire Java program is correct. Conversely, a **“possible null dereference”** warning does not automatically prove that the defect will definitely occur at runtime. To assess the value of a result, three questions must be answered first:

1. **Which property** is being checked?
2. **Which scope** of the program and behavior is included in the analysis?
3. **Which assumptions** about inputs, environment, and semantics must hold for the conclusion to be valid?

This lesson belongs to the **Guarantees and Limits** chapter in the Java source code and bytecode static analysis module. The goal is not to learn a specific tool, but to build a way of expressing and verifying **conditional correctness** when using CFGs, data flow, abstract interpretation, symbolic execution, security rules, and results from IDEs, builds, and CI.

After this lesson, you can:

- Write a **clear verifiable property**, distinguishing safety, functional computation results, API contract preservation, and business behavior.
- State **preconditions**, **postconditions**, invariants, normal paths, and exceptional paths.
- Define boundaries for **methods, systems, inputs, runtime, dependencies, and threading models**.
- Correctly interpret terms such as **sound**, **complete**, **false positive**, **false negative**, **SAT**, **UNSAT**, and **UNKNOWN** within an analysis's committed scope.
- Recognize when proofs over mathematical integers differ from JVM `int`/`long` behavior.
- Write an analysis result summary that can be independently reviewed in a pull request or CI.

## 1. “Correct” Relative to What?

Consider the method:

```java
static int divide(int total, int count) {
    if (count == 0) {
        throw new IllegalArgumentException("count must be non-zero");
    }
    return total / count;
}
```

We can ask several different questions:

- **P1 — Arithmetic safety:** Does the division in the method ever use a zero denominator on a normal execution path reaching that statement?
- **P2 — Input contract:** Does a call with `count == 0` throw the exact required exception type?
- **P3 — Result correctness:** Is the quotient rounded according to business rules?
- **P4 — Security:** Is the caller authorized to view the value `total`?
- **P5 — Termination:** Does the method terminate for all valid inputs and conforming environments?

Checking P1 **does not prove** P2–P5. For example, Java integer division truncates toward 0, so `divide(5, 2)` returns 2. If the business rule requires rounding up, the division does not crash, yet the result still fails the requirement.

**Correctness is always a relation between actual behavior and a specification.** One cannot claim “the program is correct” without specifying the specification to be satisfied.

### 1.1. Three Layers of Information That Must Be Kept Separate

| Component | Question Answered | Example |
| --- | --- | --- |
| **Property specification** (*property*) | What is to be proven or detected? | “No division by zero denominator” |
| **Scope** (*scope*) | Over which calls, paths, threads, and components? | “Within `divide`, all `int` values passed directly to the method” |
| **Assumptions** (*assumptions*) | Which conditions are taken as true prior to analysis? | “Java `int` semantics; code is not modified during checking” |

A claim missing any one of these three parts is easily over-interpreted beyond the evidence actually available.

### 1.2. Absence of Error Class X Is Not Absence of All Errors

Suppose an analyzer has a rule checking `NullPointerException` and reports nothing. This does not confirm that:

- The program has no SQL injection.
- The program does not leak connections.
- Pricing/tax formulas satisfy business contracts.
- Every recursive path terminates without exhausting the stack.
- The application avoids race conditions.

Each class of property requires appropriate rules, data representations, and analysis scope.

## 2. Writing Properties in a Checkable Form

A useful property must be concrete enough that others know **which states constitute a violation**.

### 2.1. Safety Properties

A typical safety property states that **a bad state or event must never occur**.

Examples:

- Do not dereference `null`.
- Do not access an array out of bounds.
- Do not divide an integer by 0.
- Do not use a stream after closing it.
- Do not pass untrusted data directly into an SQL sink.

For a program point `L`, we can express a query:

```text
bad(s) = (pc(s) == L) AND (denominator(s) == 0)
```

The objective is to determine whether any **reachable** state `s` satisfies `bad(s)`. If it is proven that no such state exists within a model with adequate coverage, we rule out division by 0 **at L**.

### 2.2. Functional Properties

```java
static int max(int a, int b) {
    return a >= b ? a : b;
}
```

A result specification can be:

```text
result >= a
result >= b
result == a OR result == b
```

This specification is more precise than saying “the function returns the largest number.” It states what must be checked on all normal returns.

However, to prove more complete code, one needs to know the domains of `a` and `b`, exception-throwing paths, potential state mutations, and operator semantics.

### 2.3. Liveness Properties Are Not Always Safety Properties

For example, “Every accepted request eventually receives a response” is a property about **progress over time** (*liveness*). A program can avoid entering any local error state yet still wait forever, deadlock, or experience continuous resource starvation.

Many analyzers that detect bug patterns or point-in-program errors **cannot prove general liveness**. If a problem requires liveness, conditions regarding the scheduler, synchronization, network, and time must be described using suitable techniques and models.

| Property Type | Example | Model That May Be Needed |
| --- | --- | --- |
| **Safety** | Do not use `null` as a receiver | Nullness + CFG/data flow |
| **Functional** | Result lies within valid price bounds | Postconditions, arithmetic, invariants |
| **Resource** | Every owned stream is closed before its lifecycle ends | Typestate, ownership, exceptional CFG |
| **Information flow** | Untrusted input does not reach an SQL sink via string concatenation | Taint source/sink + call graph |
| **Liveness/termination** | Task eventually finishes | Decreasing variant/invariant, timing/concurrency model |

Simply because a tool says “quality” or “security” does not mean it checks all of the property types above.

## 3. Preconditions, Postconditions, and Invariants

A rigorous way to write the correctness of a code segment `C` is a **Hoare triple**:

```text
{P} C {Q}
```

Where:

- `P` is the **precondition** on the state before executing `C`.
- `C` is the operation or program segment under consideration.
- `Q` is the **postcondition** on the state after `C` terminates normally.

For **partial correctness**, the statement usually means: if `P` holds and `C` **terminates normally**, then `Q` holds. This statement **does not guarantee that `C` will terminate**. **Total correctness** additionally requires termination under the model and precondition, along with other requirements depending on how exceptional paths are defined.

### 3.1. Discounted Price Calculation Example

Assumed specification:

- `price` is a non-negative price in the smallest currency unit.
- `discountPercent` is an integer percentage from 0 to 100.
- The result is the remaining price, **rounded down** to an integer currency unit.
- Invalid inputs are explicitly rejected.

```java
static int discountedPrice(int price, int discountPercent) {
    if (price < 0 || discountPercent < 0 || discountPercent > 100) {
        throw new IllegalArgumentException("invalid discount input");
    }

    return (int) (((long) price * (100 - discountPercent)) / 100);
}
```

For the valid input domain, excluding abnormal process termination from the environment, we can state:

```text
P:
  0 <= price <= Integer.MAX_VALUE
  0 <= discountPercent <= 100

Q:
  result == floor(price * (100 - discountPercent) / 100)
  0 <= result <= price
```

In `Q`, multiplication and division are understood over **mathematical integers** to express the business specification. The Java code casts `price` to `long` **before multiplication**, so the maximum product does not exceed `Integer.MAX_VALUE * 100` and fits in `long`. Division on non-negative numbers truncates toward 0, which equals flooring. Since the result does not exceed `price`, casting back to `int` preserves the value.

### 3.2. Key Point: P Must Be Justified

If someone writes “assume `discountPercent` is always between 0 and 100” while the data comes directly from HTTP with no validation, **P must not be treated as a given fact**.

To apply the conclusion:

1. Specify who is responsible for ensuring `P`.
2. Confirm that guards, annotations, API contracts, or caller evidence actually establish `P`.
3. Check that `P` is maintained up to the point of use.
4. If `P` can be false, separately check the invalid-input path and its required behavior.

In the example, the method actively checks inputs and throws an exception before computing; thus the price calculation **only runs on domain P** according to the current code.

### 3.3. Invariants Connecting Multiple Steps

A loop typically needs an invariant maintained after each iteration:

```java
static int countPositive(int[] values) {
    int count = 0;
    for (int i = 0; i < values.length; i++) {
        if (values[i] > 0) {
            count++;
        }
    }
    return count;
}
```

Assuming `values != null`, we have the invariant:

```text
0 <= i <= values.length
0 <= count <= i
count == number of positive elements in values[0..i-1]
```

This invariant helps argue that the final result is the number of positive elements. However, **`values != null` is a precondition that must be stated**, and guaranteeing that `count` does not overflow is tied to the actual bounds of array length and the loop.

Correctness cannot be concluded merely because the code has `for` and `count++`. An appropriate result specification and invariant are required.

## 4. Scope: What Exactly Is Being Checked?

A correctness statement should specify at least the following scope dimensions:

| Scope Dimension | Question to Answer | Why It Matters |
| --- | --- | --- |
| **Entry points** | Which methods, endpoints, or event handlers are considered? | Another entrypoint may introduce dangerous values |
| **Execution paths** | Are all branches, loops, and recursion considered, or depth-bounded? | Unexplored paths may contain violations |
| **Inputs** | Arbitrary `int` or only validated values? Is `null` considered? | Narrow preconditions yield narrow guarantees |
| **Control flow** | Are `throw`, `catch`, `finally`, and try-with-resources modeled? | Defects may lie on exceptional paths |
| **Calls** | Intraprocedural, interprocedural, conservative call graph, or library summaries? | Bugs may cross method boundaries |
| **Heap state** | Are points-to, aliasing, fields, arrays, and escape modeled? | Two references may point to the same object |
| **Concurrency** | Are other threads, interleavings, and happens-before considered? | Single-threaded results do not imply race freedom |
| **Platform** | Which Java/JVM version, libraries, OS, and configuration? | Actual runtime may differ from the model |
| **Time/resources** | Are termination and stack/heap budgets proven? | Valid logic does not guarantee no OOM/StackOverflow |
| **External properties** | Are authorization, secrets, and business rules checked? | Syntactically valid code does not satisfy business rules by itself |

### 4.1. “All Paths” Must Be Clearly Defined

A symbolic execution analysis may solve every query **it generated** yet still miss paths due to loop unrolling bounds, recursion depth, or timeouts. In that case:

```text
“No bug-triggering query solved as SAT”
≠
“No bug-triggering execution path exists in the entire program”
```

The conclusion is only strong when **query generation coverage** and **model soundness** are also explained.

### 4.2. Intraprocedural vs. Interprocedural Scope

```java
static String fetch(String id) {
    return repositoryLookup(id);
}

static int length(String id) {
    return fetch(id).length();
}
```

If a tool does not know the contract of `repositoryLookup`, it may treat the result as `MAYBE_NULL` and warn. If the tool has proven that `repositoryLookup` never returns `null` on any normal return path in the model, it can rule out a warning **due to returning null** at this call site.

Even so, that conclusion does not imply:

- `repositoryLookup` never throws an exception.
- The repository always has a network/DB connection.
- `id` is valid or the caller has access permissions.
- The caller is not canceled, timed out, or resource-limited.

A **non-null return summary** is not a comprehensive contract covering all side effects of the callee.

### 4.3. Single-Threaded vs. Multi-Threaded Scope

```java
final class Counter {
    int count;

    void increment() {
        count++;
    }
}
```

In a sequential call, `count++` reads and then writes back the value. That is insufficient to prove **no lost updates** if multiple threads call it concurrently, because the increment is not atomic under standard Java semantics.

To claim concurrency safety, thread policies, synchronization, and the Java Memory Model must be analyzed. Results from an analyzer with only a single-threaded CFG **do not automatically extend** to correctness under all interleavings.

## 5. Assumptions: What Is Taken as True Before Proving?

An **assumption** is a condition introduced into the model that the analysis itself may **not prove from the code under inspection**. For example:

- “Input `orderId` has already been validated.”
- “This object is never `null`.”
- “The third-party library returns a non-`null` string.”
- “Only one thread accesses the object.”
- “A method annotated `@Pure` truly has no side effects.”
- “No dynamically loaded code or reflection needs to be considered.”
- “The deployment environment always supplies required secrets/config.”

Assumptions make verification tractable, but if they **do not match runtime**, the conclusion may no longer hold.

### 5.1. Assumptions Can Be Proven at Another Boundary

```java
static int squareNonNegative(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value < 0");
    }
    return value * value;
}
```

The guard proves `value >= 0` in the computation branch. However, the property “`result >= 0`” is **not proven** by this guard alone because `int` multiplication can overflow and produce a negative result.

For `value = 50_000`, the mathematical product `2_500_000_000` exceeds `Integer.MAX_VALUE`; the Java `int` result wraps around and becomes negative. Therefore, the conclusion “non-negative input ⇒ non-negative square” is **false under Java `int` semantics**.

If we want to return the result as a `long`:

```java
static long squareNonNegative(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value < 0");
    }
    return (long) value * value;
}
```

For `value` in `[0, Integer.MAX_VALUE]`, the maximum product is smaller than `Long.MAX_VALUE`, so it does not overflow `long`. Here, the assumption about the `int` domain and the choice of data type are part of the argument, not an implementation detail that can be ignored.

### 5.2. Java Data Types Are Not Infinite Arithmetic

| Topic | Actual Java Semantics | Reasoning Pitfall |
| --- | --- | --- |
| `int` | 32-bit signed integer; addition/multiplication can overflow | Using unbounded mathematical integers |
| `long` | 64-bit signed integer; can also overflow | Assuming switching to `long` eliminates all overflow |
| Integer division | Truncates fractional part toward 0 | Assuming floor rounding for all signs |
| `null` | References can be `null` unless guaranteed otherwise | Relying on variable names or unenforced annotations |
| Arrays | Bounds-checked and can throw exceptions | Assuming loop indices stay valid even if array/aliases change |
| Floating point | Has `NaN`, infinities, ±0, and rounding | Applying real-number laws unconditionally |
| Libraries | Have their own contracts, exceptions, and side effects | Treating every call as a pure function |

**A proof should not be called “sound for Java”** if its arithmetic, exception, or heap model only matches part of real Java semantics.

### 5.3. Do Not “Borrow” Results from Untrusted Annotations

An annotation or documentation comment may claim `@NonNull`, `@Pure`, or “thread safe.” Different tools may:

- Verify contract enforcement inside the method.
- Trust the annotation as an assumption.
- Not support that annotation at all.
- Apply the annotation only on part of the data flow.

Therefore, an analysis report should state the **source of assumptions** and whether they were **verified** or merely **trusted**.

## 6. Static Analysis Guarantees: Soundness and Completeness

In safety property verification, an analysis that is **sound** via *over-approximation* retains all reachable states in the model, even if it includes unrealistic states.

If:

```text
ReachableConcreteStates ⊆ AbstractStatesRepresented
```

and there are **no** bad states in the right-hand set, we can conclude there are **no bad states** in the concrete set on the left, **under the chosen semantics and assumptions**.

However, if the abstract set contains a bad state, that **does not prove the state is reachable**. It may simply be an artifact of lost precision.

### 6.1. Example of a False Positive Due to Approximation

```java
static int divideBySign(boolean flag) {
    int divisor = flag ? -1 : 1;
    return 100 / divisor;
}
```

The actual set of denominators is `{-1, 1}`, which does not contain 0. If an analyzer uses a single interval domain, after joining branches it may compute `[-1, 1]`, which contains 0. A divide-by-zero rule may warn because it **cannot rule out** 0.

This can be a **false positive** even though the over-approximation remains sound: the model is wider than actual behavior. Path conditions must be checked before concluding.

### 6.2. False Negatives and Invalid Analysis Assumptions

```java
static int readLength(String input) {
    return input.length();
}
```

If callers can pass `null` and there is no guard, the program has a path causing `NullPointerException`. A tool that ignores nullness in this method, trusts an unsubstantiated annotation, or fails to analyze the relevant entrypoint may **not emit a warning**.

Not every Java analyzer provides a comprehensive soundness guarantee. Some tools primarily search for **common bug patterns** using heuristics to optimize speed and signal-to-noise ratio. You must read the documentation of each specific rule, scope, and limitation rather than inferring guarantees from the label “static analysis.”

### 6.3. Knowing Which Meaning of “Complete” Is Intended

In logic and verification tools, the term **complete** may be used in different ways: a decision procedure able to decide all formulas in a theory class, or a detector able to find all violations within a defined scope.

To avoid ambiguity, reports should state directly:

- Does the tool **cover all relevant behaviors** within scope?
- If a true bug exists within scope, is the process **guaranteed to detect it**?
- If a bug is reported, is there a **guarantee that a real counterexample exists**?
- On UNKNOWN/timeout, are results kept as **inconclusive**?

Do not use “complete” as a synonym for “finished running the process.”

### 6.4. Four Reporting States to Keep Distinct

| Work State | Evidence | Appropriate Conclusion |
| --- | --- | --- |
| **Proved a property in scope** | Proof/UNSAT of all relevant obligations on a sound, scope-complete model | Property holds **within scope and assumptions** |
| **Found a reproducible bug** | Error path and valid concrete input or equivalent credible witness | Specific violation requiring action |
| **Unconfirmed warning** | Conservative model shows a potentially violating path | Requires path and assumption investigation |
| **Undetermined/incomplete** | Timeout, missing model, depth limit, or rule not executed | Cannot claim either safety or a confirmed defect |

“No warnings” can fall into several different rows depending on the tool's actual commitments and coverage.

## 7. SAT, UNSAT, UNKNOWN: Always Tied to a Query

With symbolic execution, one way to check property `Q` at a selected point is to search for a **counterexample**:

```text
PC ∧ NOT(Q)
```

Where `PC` is the path condition and `Q` is the property that must hold.

- **SAT:** the formula has a solution in the model; it is a **candidate counterexample** for `Q`.
- **UNSAT:** no solution violates `Q` along the encoded path.
- **UNKNOWN:** the solver could not determine whether the formula has a solution.

Example:

```java
static int ratio(int total, int count) {
    if (count <= 0) {
        return 0;
    }
    return total / count;
}
```

At the division, `PC` includes `count > 0`. With `Q = (count != 0)`:

```text
PC ∧ NOT(Q)
= (count > 0) ∧ (count == 0)
= UNSAT
```

The UNSAT query here proves division by 0 cannot occur at the division **on the analyzed path**. If paths to the division are fully covered and the model is accurate, the conclusion can be elevated to a safety property at that statement.

### 7.1. UNSAT Does Not Mean All Paths in the Application Are Safe

If an analyzer only explores paths with at most 3 loop iterations, an UNSAT result speaks about **cases modeled within that bound**, unless there is an additional invariant/proof showing no other cases remain.

If the solver returns UNSAT for 100 queries while the symbolic executor aborts the 101st path due to timeout, the overall system result is **incomplete**, not UNSAT across all behaviors.

### 7.2. SAT Does Not Always Mean a Real Bug Was Reproduced

A symbolic model may:

- Over-approximate strings/heap too broadly.
- Omit constraints on objects or aliases.
- Model exceptions inaccurately.
- Mismatch the library version running at runtime.
- Omit constraints from validation at the actual entrypoint.

In such cases the solver returns SAT for the constructed formula, yet the counterexample may be infeasible on the real JVM. Attempt to reproduce the input and execution path before confirming a defect.

### 7.3. UNKNOWN Is a Result That Must Be Reported Clearly

UNKNOWN does not mean “safe because no bug was found,” nor does it mean “buggy.” It can arise from timeouts, missing theory support, or exhausted resource budgets. Reporting systems should retain an **INCONCLUSIVE** status, along with the reason and the unresolved portion of scope.

## 8. Case Study: Narrow Property Passes While Business Result Fails

Suppose a system calculates a final price:

```java
static int amountAfterDiscount(int price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("invalid input");
    }
    return price * (100 - percent) / 100;
}
```

A tool can prove:

- `100 - percent` lies in `[0,100]` along the computation path.
- The denominator of the final division is the constant 100, which **cannot be 0**.
- Invalid input conditions are checked before computation.

Yet that **does not prove business-level result correctness**: `int` multiplication can overflow.

### 8.1. A Counterexample

With `price = 50_000_000` and `percent = 10`, the mathematical result is:

```text
price * (100 - percent) = 4,500,000,000
amount = floor(4,500,000,000 / 100) = 45,000,000
```

The product exceeds Java's `int` limit. Multiplication executes before division and can overflow, causing the `int` expression result to **not equal 45,000,000**.

A “no division by 0” rule can **PASS completely legitimately** while the price calculation requirement still fails.

### 8.2. Fixing the Code and Adjusting the Guarantee Statement

```java
static int amountAfterDiscount(int price, int percent) {
    if (price < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("invalid input");
    }
    return (int) (((long) price * (100 - percent)) / 100);
}
```

To state that the fixed version is correct, we must specify:

**Property Q:** for valid `price` and `percent`, returns `floor(price * (100 - percent) / 100)` over mathematical integers, and `result` belongs to `[0,price]`.

**Scope:** all calls to the method with Java `int` inputs, along the normal termination flow of the computation branch. For invalid inputs, the method throws `IllegalArgumentException`.

**Assumptions:** Java semantics of `(long)` cast and integer multiplication/division; no concurrent operations or libraries affecting the result within this method.

**Rationale:** `price` is non-negative and at most `Integer.MAX_VALUE`, and `(100-percent)` lies in `[0,100]`, so the product fits in `long`. Dividing by non-negative 100 produces the integer quotient matching the floor-rounding specification. Since the result does not exceed `price`, casting to `int` does not alter the result.

If the business requires **rounding to the nearest unit**, a different specification and computation are still needed. A mathematical proof holds only **for the stated Q**.

### 8.3. Tests Support, But Do Not Replace, Specifications

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DiscountTest {

    static int amountAfterDiscount(int price, int percent) {
        if (price < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid input");
        }
        return (int) (((long) price * (100 - percent)) / 100);
    }

    @Test
    void computesLargeValidPrice() {
        assertEquals(45_000_000, amountAfterDiscount(50_000_000, 10));
    }

    @Test
    void supportsBoundaryDiscounts() {
        assertEquals(0, amountAfterDiscount(300, 100));
        assertEquals(300, amountAfterDiscount(300, 0));
    }

    @Test
    void rejectsInvalidPercentage() {
        assertThrows(IllegalArgumentException.class,
                () -> amountAfterDiscount(100, 101));
    }
}
```

These tests check a few important cases, including a value that previously overflowed. **One must not claim “proven correct for all `int` values” merely because three tests pass.** Domain-based reasoning and arithmetic semantics are what are needed to reach such a general claim.

## 9. Security Properties Require Data Scope and Library Models

Consider:

```java
static ResultSet findUser(Connection connection, String name)
        throws SQLException {

    String sql = "SELECT id FROM users WHERE username='" + name + "'";
    Statement statement = connection.createStatement();
    return statement.executeQuery(sql);
}
```

An SQL injection warning does not depend solely on whether string concatenation occurs. To state the security property, one must clarify:

- **Source:** Is `name` passed from HTTP or an untrusted source?
- **Sink:** Is `Statement.executeQuery` used to execute SQL whose structure is determined by the string?
- **Scope:** Only this method, or also controller/service/repository?
- **Library assumptions:** Does the analyzer model JDBC, dynamic queries, and how drivers execute SQL?
- **Security condition:** Can user data alter **query syntax**, or is it only supplied as a **parameter value**?

A safer design uses parameterization:

```java
static void printMatchingUsers(Connection connection, String name)
        throws SQLException {

    String sql = "SELECT id FROM users WHERE username = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong(1));
            }
        }
    }
}
```

A parameterized query separates input data from SQL structure. However, it **does not automatically prove** that:

- The caller is authorized to view that account.
- No data leaks through logs.
- There is no SQL injection in other queries.
- No data exposure arises from database permission misconfiguration.
- All other resources in the application are closed.

### 9.1. Taint Analysis Can Miss Real Flows or Report False Positives

If an analyzer does not recognize `request.getParameter` as a source or does not properly model the JDBC sink, it can miss a dangerous path (*false negative*). If it treats a string bound via a placeholder as still capable of altering SQL structure, it can produce a false alarm (*false positive*).

A “no injection” conclusion must be documented in terms of **injection type, sources/sinks, entrypoints, call graph, and library models considered**, not merely by the fact that the tool ran successfully.

## 10. Resources, Aliasing, and Exceptions: An Example of Omitted Scope

```java
static int firstByte(Path path, boolean skip) throws IOException {
    InputStream stream = Files.newInputStream(path);

    if (skip) {
        return -1;
    }

    int value = stream.read();
    stream.close();
    return value;
}
```

Looking only at the normal path `skip == false` and assuming `read` always completes shows `close()`. However, the property **“an owned resource is always closed when the method ends”** fails on:

- The `skip == true` early-return branch.
- The path where `read()` throws `IOException`, skipping `close()`.

A fix:

```java
static int firstByte(Path path, boolean skip) throws IOException {
    if (skip) {
        return -1;
    }
    try (InputStream stream = Files.newInputStream(path)) {
        return stream.read();
    }
}
```

To evaluate a resource property, one must inspect **exceptional paths**, ownership responsibility, and closing obligations. In other APIs, aliasing or ownership transfer may exist: a stream returned open to a caller **is not automatically a leak in a factory**.

“There is a `close` call in the source” is not sufficient evidence of a valid resource lifecycle.

### 10.1. Does the Analysis Include Exceptions?

A CFG with only normal edges may fail to capture control transfer when `read` throws an exception. If leaks must be checked along every exit path, an **exceptional CFG** or an equivalent effect model is an essential requirement.

One should also ask whether `close` itself can throw an exception and what the contract is after a close failure. `try-with-resources` guarantees the **language-level cleanup attempt** on the defined exit paths; it does not guarantee that every library's close operation will always succeed.

## 11. Designing an Auditable “Correctness Claim”

A statement usable in code reviews or analysis reports should follow a structure:

```text
CLAIM_ID:
PROPERTY:
SCOPE:
ASSUMPTIONS:
SEMANTICS:
ANALYSIS_METHOD:
EVIDENCE:
RESULT:
EXCLUSIONS:
TOOL_AND_VERSION:
```

Illustrative example for the fixed `amountAfterDiscount`:

```text
CLAIM_ID: DISCOUNT-001

PROPERTY:
  For valid price and discount percentage, returns
  floor(price * (100 - percent) / 100) and 0 <= result <= price.

SCOPE:
  Method amountAfterDiscount(int, int);
  normal return paths for all valid inputs in the int domain.

ASSUMPTIONS:
  price >= 0;
  percent in [0, 100];
  invalid inputs must throw IllegalArgumentException.

SEMANTICS:
  Java 32-bit signed int;
  64-bit signed long;
  long cast before multiplication; integer division truncates toward 0.

ANALYSIS_METHOD:
  Guard inspection and mathematical bound checking of each operation;
  cross-checked with boundary tests and Java code.

EVIDENCE:
  (long)price * (100 - percent) fits within long range;
  product is non-negative; quotient lies in [0, price];
  cast to int does not overflow the value.

RESULT:
  Stated property holds under the assumptions/model.

EXCLUSIONS:
  Does not prove other rounding modes;
  does not consider authorization, concurrency, or hardware faults.

TOOL_AND_VERSION:
  No solver/analyzer used in this illustrative example;
  fill in actual details when reporting from a tool.
```

This claim **does not try to turn the entire program into “proven correct.”** It can be audited piece by piece and updated when requirements or code change.

### 11.1. Writing Conclusions Proportional to Evidence

| Available Evidence | Appropriate Phrasing | Overstated Phrasing |
| --- | --- | --- |
| Three JUnit tests pass | “The tested cases passed” | “Correct for all inputs” |
| Nullness rule reports nothing in a method | “No issues detected under the executed rule/scope” | “No NPE can occur anywhere in the application” |
| UNSAT for `PC ∧ bad` at one site | “No defect-triggering solution at this site in the analyzed model and PC” | “All APIs are completely safe” |
| SAT model reproduces the defect | “Concrete counterexample exists for property P” | “The entire program is buggy on all paths” |
| Analyzer timeout | “Inconclusive due to resource/time limit” | “No bugs found so PASS” |
| Review confirms precondition | “Input contract is enforced at the reviewed entrypoint” | “All future callers will uphold the contract” |

The ability to **state limits accurately** is part of engineering competence, not a sign of unhelpful uncertainty.

## 12. How to Read a Warning Before Fixing or Suppressing

When an analyzer emits a warning, it can be processed in this order:

1. **Read the rule ID and property.** Which specific defect is the rule looking for: NPE, SQL injection, dead store, resource leak, or a heuristic bug pattern?
2. **Identify the program point.** Where is the issue reported? Which resources/variables are involved?
3. **Check scope.** Does it traverse caller/callee, exceptions, loops, and relevant entrypoints?
4. **Look for implicit assumptions.** Which annotations, API models, preconditions, object types, or numeric types are being trusted?
5. **Trace data and control flow.** Is there an actual path from input to the defect site? What conditions make it feasible or infeasible?
6. **Confirm evidence.** If a counterexample exists, try to reproduce it. If the warning may be a false positive, prove the path is ruled out by justified conditions.
7. **Prioritize fixing real defects.** Do not just hide the warning; fix guards, contracts, ownership, parameterized queries, or business logic as appropriate.
8. **Document narrow suppressions if needed.** State the invariant/assumption and scope; avoid suppressing an entire rule category for one false positive.
9. **Re-run analysis and tests.** Verify the fix does not introduce new error paths.
10. **Leave an audit trail.** Rule, tool version, configuration, and analysis scope should be recorded in the PR/CI for future reviewers.

### 12.1. False Positives Do Not Mean “The Tool Is Useless”

False alarms can be the cost of conservative approximation. For instance, an interval domain includes 0 even when actual paths only take `-1` or `1`. If a tool cannot track branch correlation, it must reason cautiously.

The right response is to **verify assumptions and paths**. Do not disable all nullness, taint, or resource analyses because of one infeasible warning.

### 12.2. No Warnings Does Not Mean “Verified”

A rule might be disabled, classes might not be analyzed, a library might lack a model, or the tool might stop early. When a CI pipeline passes, also ask **which rules ran on which modules under which limits**.

## 13. Integrating Correctness Claims into Java Builds, IDEs, and CI

### 13.1. IDE: Tie Properties to the Smallest Code Unit

In an IDE, when seeing a `Possible null dereference` warning, do not start with “the IDE is wrong.” Identify:

- Which variable can be `null`?
- Where does that value originate?
- Do guards cover every path to the dereference?
- Does a library call or alias invalidate the condition?
- Is the warned location reachable under valid inputs?

This reasoning usually fixes defects faster than mechanically changing annotations or adding suppressions.

### 13.2. Build: Ensure Analyzer Configuration Actually Executes

A familiar Maven command example:

```bash
mvn -B clean verify
```

This command runs the lifecycle and configured plugins. It **does not automatically enable** every rule of SpotBugs, PMD, or SonarJava. Bytecode analyzers must run after compiling `.class` files; source analyzers may have their own classpath, JDK, and configuration requirements.

To compare reports across runs, control:

- JDK version and build method.
- Analyzer version and ruleset.
- Scanned modules, source sets, and artifacts.
- Warning thresholds, suppressions, and baselines.
- Libraries, annotations, and framework configurations.
- Timeouts, memory limits, and depth limits, depending on tool capabilities.

If configuration changes, the scope and precision of conclusions may also change.

### 13.3. CI: Avoiding “False Green”

A pipeline that only blocks builds on severe warnings is a **quality control policy**, not by itself a proof that the entire system is correct. Statuses can be classified as:

| CI/Triage Status | Meaning | Action |
| --- | --- | --- |
| **Verified violation** | Confirmed defect within check scope | Prioritize fix and add regression test |
| **Potential violation** | Potentially defective path, not yet confirmed | Investigate and control risk |
| **Proved for property/scope** | Sufficient evidence to rule out violation under assumptions | Record property, scope, assumptions |
| **Inconclusive** | Timeout, missing model, or unfinished analysis | Report inconclusive; do not treat as proof |
| **No reported issue** | Tool found nothing under executed rules | Do not phrase as an absolute guarantee |

Prefer the workflow **compile → static analysis → test → review evidence → merge decision**. This combination detects both programming bugs and business-logic deviations that an isolated rule does not cover.

## 14. Practice Exercises

### Exercise 1 — Reframing an Overly Broad Statement

A report states:

> “The analyzer reported no NPEs, so the application is completely safe.”

**Task:** Rewrite it more accurately.

**Suggested solution:** “Within the scanned methods/modules, with the configured version, rules, and nullness model, the analyzer detected no NPEs. This does not prove that other properties, unanalyzed paths, or library calls lacking models are safe.”

### Exercise 2 — Distinguishing Preconditions from Code-Enforced Guarantees

```java
static int twice(int number) {
    return number * 2;
}
```

Someone says “`number >= 0`, so the result is always >= 0.”

**Task:** Identify two flaws in that argument.

**Suggested solution:** (1) There is no evidence that every caller ensures `number >= 0`; that is an unproven assumption. (2) Even if `number >= 0`, `int` multiplication can overflow and produce a negative result. To mathematically guarantee a non-negative result across the entire non-negative `int` domain, one can return `long` with a cast before multiplication.

### Exercise 3 — Writing a Counterexample Query

```java
static int ratio(int total, int units) {
    if (units <= 0) {
        throw new IllegalArgumentException();
    }
    return total / units;
}
```

**Task:** Write `PC ∧ bad` to search for division by 0 at `return`. Is the result SAT or UNSAT?

**Suggested solution:** `PC = units > 0`; `bad = units == 0`; the query `units > 0 ∧ units == 0` is **UNSAT**. The conclusion applies to the examined division site and does not by itself prove the ratio formula is business-correct.

### Exercise 4 — Exceptional Paths Change Conclusion Scope

```java
static String read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    byte[] bytes = in.readAllBytes();
    in.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

**Task:** Why is saying “always closes the stream before returning” too strong?

**Suggested solution:** If `readAllBytes` throws an exception, `close` does not run. The claim ignores exceptional paths. `try-with-resources` can be used to ensure the close mechanism is invoked upon exiting the block; one still needs to check `close`'s contract if actual release effectiveness matters.

### Exercise 5 — “Correct” Under Two Different Specifications

```java
static int half(int number) {
    return number / 2;
}
```

**Task:** What does `half(-3)` return? Is it correct if the requirement is “Java integer division”? Is it correct if the requirement is “mathematical floor rounding”?

**Suggested solution:** Java returns `-1` (truncating toward 0). Under Java integer division specification it is correct; under `floor(-3 / 2) = -2` it is wrong. One cannot say “the division is wrong” without stating the rounding rule.

### Exercise 6 — Missing Library Models

A taint tool reports no issues in the pipeline HTTP → helper → JDBC. The helper uses reflection to invoke an SQL builder library, and the analyzer does not support that call pattern.

**Task:** Is the conclusion “no SQL injection” valid?

**Suggested solution:** Not yet. The call graph and library model miss the reflective edge, so a source → sink path may be missed. One must inspect runtime/API usage, ensure parameterization, extend the model, or perform additional security review; report the scope as insufficient.

### Exercise 7 — UNSAT Yet Analysis Is Incomplete

A symbolic executor solves every generated query as UNSAT but unrolls loops at most 5 times.

**Task:** Can we conclude the property holds for any number of loop iterations?

**Suggested solution:** No, unless there is an additional proof that a bound of 5 covers all relevant behaviors or an invariant rules out errors beyond the bound. UNSAT of the solved queries does not cover ungenerated paths.

### Exercise 8 — Writing a Checklist for a Business Requirement

Requirement: “When a customer is not logged in, they must not view another person's order information.”

**Task:** State the property, scope, assumptions, and minimum evidence to collect.

**Suggested solution:**

- **Property:** For unauthenticated requests, every path returning sensitive order data must reject or avoid disclosing contents.
- **Scope:** Order-viewing endpoints, called services/repositories, caches, and error/exception paths that could leak data.
- **Assumptions:** Authentication state is trustworthy; middleware executes properly; tokens/sessions and user–order mappings obey contracts.
- **Evidence:** Authorization checks at all entrypoints, flow analysis to response-writing sinks, cross-account access tests, and cache/exception/log reviews. A clean nullness checker is insufficient to prove this access-control property.

## 15. Checklist Before Claiming “Correct”

Before accepting a correctness conclusion, review:

- [ ] **Property** is clearly stated, with definable violation conditions.
- [ ] **Scope** specifies entrypoints, methods/modules, normal paths, and exceptional paths.
- [ ] **Input domain** and preconditions are documented; responsibility for enforcing them is known.
- [ ] **Java semantics** are accurately modeled for numeric types, null, heap, exceptions, and relevant libraries.
- [ ] **Call graph/aliasing/concurrency** are handled to the depth required by the property.
- [ ] **Analysis limits** (timeout, unroll, recursion, rule coverage) are recorded.
- [ ] **Results** distinguish confirmed defects, potential warnings, in-scope proofs, and inconclusive outcomes.
- [ ] **Evidence** is auditable: formulas, invariants, paths, tests, tool versions, and configurations.
- [ ] **What remains unproven** is stated transparently.
- [ ] **CI/review** does not equate “no warnings seen” with “absolute safety.”

## 16. Conclusion

- **Correctness must be tied to a specification**, not merely to compiling, running, or having zero warnings.
- A verification claim needs **property — scope — assumptions — semantics — evidence**.
- **Partial correctness** and **total correctness** differ on termination; checking one safety property does not automatically prove liveness, performance, or business correctness.
- **Soundness** is meaningful relative to a chosen model and property. Conservative approximations can produce false positives; limited scope, heuristics, or missing models can produce false negatives.
- **SAT/UNSAT/UNKNOWN** refer to specific formulas; a symbolic executor's path coverage is a separate question.
- **Java arithmetic, exceptions, aliasing, libraries, and concurrency** are major sources of assumptions. Ignoring them can turn a valid model-level conclusion into a false runtime conclusion.
- Integrating static analysis into IDEs, builds, and CI is a way to **collect evidence and manage risk**, not to stamp “proven correct” onto the entire system.

The most reliable phrasing is not “the system is correct,” but rather: **“Which property was proven or checked, within what scope, under what assumptions, with what evidence, and what limits remain?”** Only when all five parts are answered do you have a solid foundation for judging the value of static analysis warnings and making responsible engineering decisions.
