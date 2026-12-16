# Symbolic Values Instead of a Concrete Input

> **Learning context:** This lesson belongs to the **Symbolic Execution** chapter in the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explains the principles of static analysis for Java source code and bytecode, from control flow, data flow, and abstract interpretation to bug detection rules and security risks; it also guides how to read warnings, check for false positives, and apply tools in the IDE, build, and CI. Here, we focus on the core idea of *symbolic execution*: **instead of immediately picking a concrete input, represent the input symbolically and track the conditions required for each execution path to occur**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **concrete execution** and **symbolic execution**.
2. Explain the concepts of **symbolic value**, **symbolic expression**, **symbolic state**, **path condition**, and **SMT/SAT solver**.
3. Manually trace the branches of a Java method, updating expressions and conditions at each branch.
4. Understand how to ask a solver to find a **concrete input** that triggers a bug, or determine that a path is **infeasible**.
5. Recognize key assumptions about Java `int`, `null`, arrays, exceptions, and library calls when interpreting results.
6. Explain **path explosion**, loop bounding, symbolic vs. concolic execution, and the relationship with abstract interpretation.
7. Read path-based warnings in the IDE/build/CI according to evidence rather than assuming every warning is true or false by default.

## 1. Two Ways of Observing the Same Program

Consider a simple Java method:

```java
static int addFee(int amount) {
    int total = amount + 5;
    return total;
}
```

With **concrete execution**, we pick an input:

```text
amount = 10
total  = 10 + 5 = 15
return 15
```

We know the exact result of **that single run**, but we do not directly know the result for all other inputs.

With **symbolic execution**, we do not bind `amount` to a concrete number yet. Instead, we set:

```text
amount = A              // A is the symbolic input value
total  = A + 5          // symbolic expression
return A + 5
```

The result is **an expression that depends on the input**. When we later learn `A = 10`, we substitute it to get `15`. When `A = 20`, the result is `25`. We do not need to run each value separately to form the expression above.

**Key point:** The symbol `A` is not a Java string or a new runtime variable. It is a mathematical name in the analyzer's model representing the value that the parameter `amount` can take. In Java, `amount` still has type `int`; the symbol `A` must be understood with the corresponding domain and semantics, not automatically as an unbounded mathematical integer.

### Three Layers of Meaning to Distinguish

| Concept | Example | Role |
| --- | --- | --- |
| **Concrete value** | `amount = 10` | Describes a single run with a specific input |
| **Symbolic value** | `amount = A` | Represents an input whose value has not been chosen |
| **Symbolic expression** | `total = A + 5` | Describes the relationship between program values and inputs |

The goal is not to replace Java with another language, but to **interpret Java statements using expressions and constraints** to reason about many inputs at once.

## 2. At a Branch, an Expression Becomes a Path Condition

Add a condition:

```java
static int classify(int score) {
    int adjusted = score + 5;
    if (adjusted >= 10) {
        return 1;
    }
    return 0;
}
```

Call the input symbol `S`. After the assignment:

```text
score    = S
adjusted = S + 5
```

At the `if` statement, we have two directions:

- **True branch:** must satisfy `S + 5 >= 10`.
- **False branch:** must satisfy `S + 5 < 10`.

We attach each branch's condition to the **path condition** (denoted `PC` or `φ`).

For example, assuming **no overflow occurs** and the arithmetic is described using mathematical integers:

```text
Path 1:
  PC = S + 5 >= 10
  return 1

Path 2:
  PC = S + 5 < 10
  return 0
```

In this case, they can be simplified to `S >= 5` and `S < 5`, respectively, if addition has been proven not to overflow. For Java `int` in general, such simplification is **not always sound**: for instance, `S = Integer.MAX_VALUE` causes `S + 5` to overflow into a negative number. An engine that handles Java accurately must preserve 32-bit integer semantics or bound the value range to rule out overflow.

### Four Core Terms

- **Symbolic input:** a value that has not been chosen yet but has a type domain, e.g., `S` of type `int`.
- **Symbolic store/state:** a mapping from program variables to symbolic values/expressions, e.g., `adjusted ↦ S + 5`.
- **Path condition:** the conjunction of conditions that must hold for the program to follow the current path.
- **Path feasibility:** whether there exists at least one valid input that satisfies all path constraints.

Symbolic execution across branches can be pictured as **cloning the state at a branch point**, then adding the corresponding true or false condition to each copy.

## 3. Central Example: Finding an Input That Causes Division by Zero

Consider the method:

```java
static int calculate(int quantity) {
    if (quantity < 0) {
        throw new IllegalArgumentException("negative quantity");
    }

    int divisor = quantity - 2;

    if (quantity <= 5) {
        return 100 / divisor;
    }

    return 0;
}
```

When reading the code by eye, we may suspect that `divisor == 0` causes an `ArithmeticException`. But suspicion is not enough: we must find **a path that satisfies the branch conditions** and causes the division to receive a zero denominator.

Assign symbol `Q` to parameter `quantity` at the start. Initial state:

```text
Store: quantity ↦ Q
PC:    true
Type:  Q is a Java int value
```

### 3.1. First Branch: `quantity < 0`

When passing through `if (quantity < 0)`, the engine explores two branches.

**Branch A — condition true:**

```text
PC_A = Q < 0
Result: throw IllegalArgumentException
Example input: Q = -1
```

This path terminates with an intentional contract exception. It does not reach the division.

**Continuation branch — condition false:**

```text
PC_1 = Q >= 0
Store: quantity ↦ Q
```

At the assignment `int divisor = quantity - 2;`, we update the state:

```text
Store:
  quantity ↦ Q
  divisor  ↦ Q - 2

PC: Q >= 0
```

### 3.2. Second Branch: `quantity <= 5`

From `PC_1`, the engine splits into two branches again.

**Branch B — condition true, reaches division:**

```text
PC_B = (Q >= 0) AND (Q <= 5)

Store:
  quantity ↦ Q
  divisor  ↦ Q - 2

Expression at division:
  100 / (Q - 2)
```

For integer division to throw `ArithmeticException`, we must add the **error condition**:

```text
Q - 2 == 0
```

Ask the solver to check:

\[
(Q \ge 0)\ \land\ (Q \le 5)\ \land\ (Q - 2 = 0)
\]

A simple solution is **`Q = 2`**.

Substituting into the code:

```text
quantity = 2
quantity < 0     → false
divisor = 2 - 2  → 0
quantity <= 5    → true
100 / 0          → ArithmeticException
```

This is a **concrete reproducing input**, not merely a warning based on an approximated set of values.

**Branch C — condition false, returns 0:**

```text
PC_C = (Q >= 0) AND (Q > 5)
Result: return 0
Example input: Q = 6
```

This path does not reach the division. The value `divisor = Q - 2` was still computed earlier, but with `Q > 5` in the `int` domain it does not cause an error in Java subtraction because `Q - 2` stays in range; and it is not used for division in branch C.

### 3.3. Path Tree

```mermaid
flowchart TD
    E["Entry: quantity = Q; PC = true"] --> N{"Q < 0?"}
    N -->|"true"| A["PC: Q < 0; throw IllegalArgumentException"]
    N -->|"false"| D["PC: Q >= 0; divisor = Q - 2"]
    D --> M{"Q <= 5?"}
    M -->|"false"| C["PC: Q > 5; return 0"]
    M -->|"true"| B["PC: 0 <= Q <= 5; 100 / (Q-2)"]
    B --> Z{"Q - 2 == 0?"}
    Z -->|"true"| X["SAT: Q = 2; ArithmeticException"]
    Z -->|"false"| Y["Division completes normally"]
```

The diagram only separates the paths needed for the example; when analyzing general programs, other calls and operations can introduce additional exception edges.

### 3.4. Symbolic State Table

| Path | Path condition | `divisor` expression | Outcome |
| --- | --- | --- | --- |
| A | `Q < 0` | Not created yet | Throws `IllegalArgumentException` |
| B, error | `0 <= Q <= 5` and `Q - 2 == 0` | `Q - 2` | Solution `Q=2`, throws `ArithmeticException` |
| B, normal | `0 <= Q <= 5` and `Q - 2 != 0` | `Q - 2` | Returns integer quotient |
| C | `Q > 5` | `Q - 2` | Returns `0` |

**Accuracy in this example:** On path B, `0 <= Q <= 5`, so the subtraction `Q - 2` cannot overflow for Java `int`. Therefore, the condition `Q - 2 = 0` has the exact same solution `Q=2` whether modeled with mathematical integers or 32-bit integers. In expressions without such range constraints, `int` modeling must be handled more carefully.

## 4. How Does an SMT/SAT Solver Help?

When paths accumulate many conditions, solving by hand is no longer effective. Symbolic execution is commonly paired with a **constraint solver**.

A solver answers questions of the form:

> Does there exist an assignment of values to the symbolic inputs such that **all constraints** hold simultaneously?

Result statuses to distinguish:

| Solver result | Meaning assuming the model is built accurately |
| --- | --- |
| **SAT** (*satisfiable*) | There exists an assignment satisfying the formula passed to the solver; a model can be extracted as an input candidate |
| **UNSAT** (*unsatisfiable*) | No assignment satisfies the entire formula under consideration |
| **UNKNOWN / timeout / modeling error** | Inconclusive; should not automatically be treated as SAT or UNSAT |

### 4.1. A Model Is Not Automatically a Verified Bug

When the solver finds `Q = 2`, we should still **run or re-verify** the Java program:

- Do the constraints accurately reflect Java's operations, types, and exceptions?
- Were any library calls modeled too simplistically?
- Are configuration, time, database state, or file conditions outside the model?
- Does the path depend on other objects, heap state, or threads?

In the `calculate` example, the model `Q=2` is easy to reproduce and requires no special environmental conditions. In real systems, however, the solver may only prove **SAT of the model**, with no guarantee that a corresponding execution trace exists if the model is missing constraints or uses approximations.

### 4.2. How Does SMT Differ from SAT?

**SAT** solves the satisfiability of propositional logic formulas. **SMT** (*Satisfiability Modulo Theories*) extends this with theories such as bit-vectors, integer arithmetic, arrays, or uninterpreted functions. For Java, the **32-bit bit-vector** theory is often useful to describe `int` operations with overflow.

For example, the constraints of the central problem can be understood as:

```text
Java int Q (32-bit)
Q >= 0
Q <= 5
Q - 2 == 0
```

You do not need to write SMT-LIB files to understand the idea. The essence is **translating branch conditions into a formula**, then relying on the solver to prove satisfiability and find concrete values.

## 5. A Path That Looks Dangerous Is Actually Infeasible

Seeing a division whose denominator can be `0` does not always mean the division is reachable.

```java
static int impossiblePath(int value) {
    if (value > 0) {
        if (value <= 0) {
            return 10 / value;
        }
    }
    return 0;
}
```

Let the input be `V`. Reaching the division requires both:

```text
PC = (V > 0) AND (V <= 0)
```

This is a contradiction. The solver returns **UNSAT**, so the execution path through `return 10 / value;` is infeasible. In this simple example, the impossibility can even be recognized by condition reasoning without a general solver.

### Comparing the Two Conclusions

- For `calculate(2)`: there exists a model satisfying both the branch conditions and the error condition → **feasible error path**.
- For `impossiblePath`: the conditions to reach the dangerous line cannot hold together → **infeasible path**.

This is why **the path condition matters more than merely inspecting statement syntax**. A checker that only matches the pattern "division by a variable" without considering branches easily produces false alarms.

### 5.1. Losing Correlation Also Creates Spurious Paths

Consider the code:

```java
static int guardedLength(boolean enabled) {
    String label = null;

    if (enabled) {
        label = "ready";
    }

    if (enabled) {
        return label.length();
    }

    return 0;
}
```

Along actual paths, when `enabled == true`, `label` is already `"ready"`; when `enabled == false`, `label.length()` does not execute.

An analysis that does not preserve the relationship between `enabled` and `label` may merge them into "`enabled` unknown, `label` may be `null`" and report a possible `NullPointerException` on the `length()` line. Symbolic execution keeps separate path constraints and can eliminate this case if the model is complete.

However, symbolic execution does not **by default** eliminate every false alarm: when it must merge states, bound paths, or summarize calls, the tool can also lose information.

## 6. Symbolic State Contains More Than Numeric Variable Expressions

In the early examples, we tracked `int` and arithmetic operations. Real Java programs also have references, arrays, the heap, exceptions, and method calls.

A symbolic state can be described as a triple:

\[
(\ell,\ \sigma,\ \varphi)
\]

where:

- `ℓ`: the current location in source code or bytecode;
- `σ`: a mapping from variables and memory state to symbolic expressions/objects;
- `φ`: the path condition.

An engine may also store the stack, heap, call stack, resource states, or environment information. The exact representation depends on the tool.

### 6.1. Variable Reassignment Changes the Symbolic Expression

```java
static int incrementTwice(int input) {
    int result = input;
    result = result + 1;
    result = result * 2;
    return result;
}
```

If the input is `I`:

```text
Initially:
  input  ↦ I

After result = input:
  result ↦ I

After result = result + 1:
  result ↦ I + 1

After result = result * 2:
  result ↦ (I + 1) * 2
```

If the tool uses **SSA (Static Single Assignment)** representation or version numbering, it may write:

```text
result_0 = I
result_1 = result_0 + 1
result_2 = result_1 * 2
```

Version numbering distinguishes successive assignments; it does not create extra runtime variables. Note that if the input is a Java `int`, addition and multiplication must preserve overflow semantics if we want to prove properties true for all inputs.

### 6.2. With References, `null` and the Heap Must Be Considered

```java
static int firstLength(String[] entries) {
    if (entries == null || entries.length == 0) {
        return 0;
    }
    return entries[0].length();
}
```

The first condition guards against:

- The case `entries == null`;
- The case where the array is non-null but empty.

However, `entries[0]` **can still be `null`**. A reproducing input:

```java
firstLength(new String[] { null }); // NullPointerException
```

An engine aiming to find the error path must model:

```text
entries != null
entries.length > 0
entries[0] == null
```

This is not just adding an integer constraint: `entries` is a reference to an array, and `entries[0]` is the reference value of an element. The analyzer must appropriately represent the relationship between **arrays, lengths, elements, and nullability**.

### 6.3. Aliasing Makes the Problem Harder

Two references can point to the same object:

```java
static void updateBoth(int[] left, int[] right) {
    if (left == right && left != null && left.length > 0) {
        left[0] = 7;
        System.out.println(right[0]); // 7 because both references share the same array
    }
}
```

If the tool models `left` and `right` as two independent memory regions, it may draw the wrong conclusion about `right[0]`. Symbolic analysis of object-oriented programs must track **alias relations** and heap side effects, or use approximations that soundly cover possible aliasing.

### 6.4. Exceptions Create Additional Paths

```java
static int divideOrDefault(int divisor) {
    try {
        return 10 / divisor;
    } catch (ArithmeticException error) {
        return -1;
    }
}
```

There is a path `divisor == 0` leading to `ArithmeticException`, but this exception is handled by `catch`, and the method returns `-1`.

If an analysis rule asks **"is a division by 0 executed?"**, the answer is yes. If it asks **"does an unhandled exception escape the method along this path?"**, the answer is no. The same path condition can support different conclusions depending on **the property being checked**.

## 7. Java Semantics: A Wrong Model Can Produce Wrong Conclusions

A symbolic expression cannot be interpreted using only ordinary school algebra if it represents Java source or JVM bytecode.

### 7.1. `int` Overflow

```java
static boolean hasWrapped(int number) {
    return number + 1 < number;
}
```

In unbounded mathematical integers, `N + 1 < N` is always false. But with 32-bit Java `int`:

```java
hasWrapped(Integer.MAX_VALUE); // true
```

Because `Integer.MAX_VALUE + 1` overflows to `Integer.MIN_VALUE`. If the engine models `int` as an unbounded integer and concludes the `true` branch is impossible, that conclusion is wrong for Java.

An SMT solver with 32-bit bit-vectors can represent this operation accurately. Another tool might use an integer domain with overflow warnings or restrict input ranges before algebraic simplification.

### 7.2. Integer Division and Type Conversion

```java
static boolean isTwo(int a, int b) {
    return a / b == 2;
}
```

The condition `a / b == 2` must be understood according to **Java integer division** when `b != 0`, including truncation toward 0. With `a=5, b=2`, the result is `2`. With `a=-5, b=2`, the result is `-2`.

The path `b == 0` throws an exception; there is no normal quotient value to put into the comparison. If the engine uses floating-point division or treats division by 0 as an arbitrary value without modeling the exception, results can be wrong.

### 7.3. Short-Circuit Expressions

```java
static boolean check(String value) {
    return value != null && value.length() > 3;
}
```

The right-hand side is only evaluated when `value != null`. Therefore, `value.length()` does not execute with `value == null` on valid paths of the method.

Conversely:

```java
static boolean wrongOrder(String value) {
    return value.length() > 3 && value != null;
}
```

The dereference happens **before** the `null` check on the right; `wrongOrder(null)` throws `NullPointerException`. Symbolic execution must respect Java's **evaluation order** and short-circuit operators.

### 7.4. Library Calls and Environment

Not every method can be easily translated into a formula:

```java
String data = remoteClient.read();
if (data.length() > 10) {
    // ...
}
```

`remoteClient.read()` may make a network call, access out-of-process state, or throw exceptions. If the tool lacks a model, it may treat the result as a fresh symbol, assume the method has only certain behaviors, or stop analyzing that path.

Conclusions about feasibility depend on the **API model**. A solver solution is not proof that the remote system can actually return that exact value under the configuration in question.

## 8. Why Can the Number of Paths Explode?

Each independent branch can increase the number of paths. With `n` independent boolean conditions, the number of branch combinations can reach up to **`2^n`**.

Conceptual example:

```java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
```

Three branches can produce 8 combinations, from `a=b=c=false` to `a=b=c=true`. With 20 independent branches, the theoretical bound on combinations is `2^20 = 1_048_576`. Not every path is feasible; the solver can prune contradictory branches, but the count can still remain large.

Loops are even harder because the iteration count depends on inputs:

```java
static int sum(int limit) {
    int total = 0;
    for (int i = 0; i < limit; i++) {
        total += i;
    }
    return total;
}
```

If `limit` is a symbolic input, the tool can consider cases of 0 iterations, 1 iteration, 2 iterations, and so on. One cannot assume every loop has a small finite iteration count in the model.

### Approaches to Controlling Cost

| Approach | Idea | Trade-off |
| --- | --- | --- |
| **Depth/iteration bounding** | Explore only up to a configured number of branches or iterations | May miss bugs on deeper paths |
| **Solver pruning** | Discard branches whose conditions are `UNSAT` | Costs solver time, but reduces spurious paths |
| **Path merging / state merging** | Merge similar states | Reduces separate paths, may increase expression complexity or lose precision |
| **Function summary** | Replace calls with a summary of effects | Depends on accuracy and completeness of the summary |
| **Search heuristics** | Prioritize new or dangerous paths | Does not guarantee full coverage |
| **Concolic / test-guided exploration** | Use concrete execution values to guide path discovery | Depends on seeds and execution budget |
| **Combining with abstract interpretation** | Use abstract information to prune or compact paths | Limited by abstract domain and integration design |

**Consequence:** A tool failing to find a buggy input after 30 seconds or 1,000 paths does not mean it has proven the program safe. We must distinguish "`UNSAT` for the modeled formula" from "no SAT found within the search budget."

## 9. Symbolic Execution, Concolic Execution, and Abstract Interpretation

These three concepts are related but not identical.

| Method | Core idea | Useful output | Common limitations |
| --- | --- | --- | --- |
| **Concrete execution** | Run with known inputs | Observed output, stack trace, reproducible failure | Only covers inputs actually tried |
| **Symbolic execution** | Replace some inputs with symbols, accumulate path conditions | Constraint formulas, feasibility evidence, bug input candidates | Path explosion, solver cost, and heap/library modeling |
| **Concolic execution** | Combine concrete runs with symbolic tracking along the same path | Generate new tests by negating a branch condition | Depends on seeds, depth, and environment controllability |
| **Abstract interpretation** | Represent many states with an abstract domain, propagate conservatively | Safety reasoning, nullability, value intervals, invariants | Can over-approximate states and produce false positives |

**Do not impose rigid boundaries:** A symbolic executor may use abstract states and merging; abstract interpretation may be path-sensitive; symbolic execution may use solvers and some approximations. The table describes **the intuition of each dominant working model**.

### 9.1. Concolic: From One Input to a New Input

Suppose:

```java
static String verdict(int n) {
    if (n < 0) {
        return "invalid";
    }
    if (n == 2) {
        return "special";
    }
    return "normal";
}
```

A concrete run with `n=3` follows:

```text
n < 0  → false
n == 2 → false
return "normal"
```

During execution, a concolic engine can record the constraint:

```text
N >= 0 AND N != 2
```

To explore another branch, it can keep the prefix of conditions and **negate** the next condition:

```text
N >= 0 AND N == 2
```

The solver finds `N=2`; the next run can enter the `"special"` branch. To enter the `"invalid"` branch, negate the first condition to `N < 0` and pick, for example, `N=-1`.

This is a constraint-driven way to generate test inputs, rather than purely random data generation.

## 10. False Positives, False Negatives, and Result Confidence

In static analysis, what matters is not only **whether a warning exists**, but also **which path is claimed and what evidence supports it**.

### 10.1. Warnings with Reproducible Evidence

In `calculate`, the statement `100 / divisor` has solution `quantity=2` and the Java computation genuinely divides by 0. If input 2 is permitted, this is a warning with a concrete, easily verifiable path.

A JUnit 5 test illustrating this when `calculate` resides in the same test class or is invoked via the appropriate class name:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void quantityTwoCausesArithmeticException() {
        assertThrows(ArithmeticException.class, () -> calculate(2));
    }

    private static int calculate(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
        int divisor = quantity - 2;
        if (quantity <= 5) {
            return 100 / divisor;
        }
        return 0;
    }
}
```

This test **confirms the existing bug** rather than the fix. After fixing, the test must be updated to check the expected behavior according to the contract. For example, one might explicitly reject `quantity=2` with `IllegalArgumentException`, or redesign the formula to avoid dividing by 0 if that input is valid in the domain.

### 10.2. False Positives Due to Over-Approximated Models

If a symbolic executor treats an input-checking method as returning an arbitrary boolean without knowing the method's contract, it may allow paths that cannot occur in practice.

For instance, the tool's model might treat `service.isValidated()` as toggling true and false independently of the state that `service.validate()` just established. In that case, a warning arising from the spurious path may be a false positive.

To reach that conclusion, one must **verify preconditions/contracts** and path feasibility, rather than simply asserting that the system "always calls validate."

### 10.3. False Negatives Due to Exploration Limits

An engine may:

- Stop analyzing paths beyond a certain number of loop iterations;
- Skip unmodeled library calls;
- Fail to track all aliases;
- Stop when the solver times out;
- Prioritize certain paths while omitting others.

Consequently, having no warnings **does not mean** the tool proved all behaviors safe. One must read the scope, budget, modeling conditions, and incomplete analysis outcomes.

### 10.4. Using SAT, UNSAT, and "Unknown" Properly

- `SAT` + valid model + accurate semantic reproduction → strong evidence for a bug.
- `UNSAT` for **a properly interpreted path and model** → that path is infeasible within the model's scope.
- Solver returns `UNKNOWN` or tool skips the path → **inconclusive**.
- Broad approximations causing `SAT` on a spurious state → can produce false positives.
- Missing real behaviors causing a false `UNSAT` relative to the real program → can lead to false negatives and invalid safety claims.

One solver result cannot be turned into a system-wide guarantee without stating the scope and assumptions clearly.

## 11. Reading a Symbolic Execution Trace in IDE/Build/CI

An illustrative report:

```text
Rule: POSSIBLE_ARITHMETIC_EXCEPTION
Method: calculate(int quantity)
Sink: 100 / divisor
Symbolic input: Q

Path:
  quantity < 0       : false
  quantity <= 5      : true
  divisor = Q - 2
  divisor == 0       : true

Constraints:
  Q >= 0
  Q <= 5
  Q - 2 == 0

Solver: SAT
Model: Q = 2
Consequence: ArithmeticException (integer division by zero)
```

This is a **hypothetical format**, not the standard output of any specific tool.

When receiving such a report:

1. **Read the sink:** Which operation, API call, or access is actually dangerous?
2. **Check the symbolic source:** Is the input part of a public API, and are there unmodeled business constraints?
3. **Read branch order:** Are each true/false condition followed in Java's evaluation order?
4. **Check types:** Are `int`, `long`, wrappers, `String`, arrays, and references modeled accurately?
5. **Cross-check the model:** Use the suggested concrete input to reproduce; inspect values at each step.
6. **Check exception paths:** Is the error handled by `catch`, or does `finally` alter the outcome?
7. **Assess impact:** Does the exception disrupt a request, leak information, or break a contract?
8. **Fix and test:** Add guards or adjust logic per business rules, and add a regression test to CI.
9. **If non-reproducible:** Check library models, environmental conditions, heap state, and solver limits; do not dismiss the warning arbitrarily.

### Example of an Intentional Fix Direction

If the contract confirms that `quantity == 2` is **invalid**, a guard can be added:

```java
static int calculateChecked(int quantity) {
    if (quantity < 0 || quantity == 2) {
        throw new IllegalArgumentException("unsupported quantity");
    }

    int divisor = quantity - 2;

    if (quantity <= 5) {
        return 100 / divisor;
    }

    return 0;
}
```

On the path to the division, we have:

```text
quantity >= 0
quantity != 2
quantity <= 5
therefore divisor = quantity - 2 != 0
```

This is an example of how **constraining before the point of use** makes the error condition `UNSAT`. However, whether rejecting `quantity=2` matches the business rules must be verified. If `2` is a valid value, the formula or API design must be revised according to product requirements rather than blocking inputs arbitrarily.

## 12. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "A symbolic value is a random input." | A symbol represents **many possible values**; no random choice is needed upfront. |
| "A symbolic path is definitely a real execution path." | Only when the **path condition is feasible** and the model accurately reflects the program. |
| "`SAT` always means a bug exists." | SAT shows the formula has a solution; one must check the property, environmental conditions, and reproduction. |
| "`UNSAT` means the program has no bugs." | UNSAT usually applies only to **one formula/path/property** under consideration. |
| "Using mathematical integers for Java `int` is always right." | Java `int` has overflow, integer division, and specific exceptions. |
| "Checking that an array is non-null means elements are non-null." | An array can contain `null` elements even when the array itself is valid. |
| "Having a `catch` means there is no exception path." | The exception still arises and flows to the handler; distinguish handled exceptions from those escaping the method. |
| "No warnings means every branch has been checked." | Path explosion, timeouts, and missing models can cause tools to miss paths. |
| "Symbolic execution is always more accurate than any abstract interpreter." | Accuracy depends on the domain, model, path merging, solver, and analysis budget. |

## 13. Practice Exercises

### Exercise 1 — Replacing Concrete Values with Symbols

Given:

```java
static int transform(int input) {
    int a = input + 3;
    int b = a * 2;
    return b;
}
```

Call the input `I`. Write the symbolic expressions for `a`, `b`, and the return value; compute the result if `I=4`. Under what circumstances must algebraic simplification consider `int` overflow?

### Exercise 2 — Computing Path Constraints

```java
static int select(int n) {
    if (n < 0) {
        return -1;
    }
    if (n > 10) {
        return 1;
    }
    return 0;
}
```

Write the path conditions for the three return paths. Find a concrete input for each path.

### Exercise 3 — Finding a Solution for Division by Zero

```java
static int divide(int input) {
    if (input >= 1 && input <= 4) {
        int denominator = input - 3;
        return 20 / denominator;
    }
    return 0;
}
```

Construct the formula combining the branch condition and the error condition, then find a model that triggers `ArithmeticException`.

### Exercise 4 — Distinguishing SAT and UNSAT

```java
static int impossible(int n) {
    if (n > 10) {
        if (n < 5) {
            return 10 / (n - 3);
        }
    }
    return 0;
}
```

Is the path to the division feasible? Present the constraints and explain.

### Exercise 5 — Analyzing Arrays

```java
static int nameSize(String[] names) {
    if (names == null || names.length == 0) {
        return 0;
    }
    return names[0].length();
}
```

Describe the constraints of the path causing `NullPointerException` and construct a Java input that reproduces the bug.

### Exercise 6 — Java Integers

```java
static boolean surprising(int n) {
    return n + 1 < n;
}
```

If an engine uses unbounded mathematical integers, can it find the `true` branch? With Java `int`, state which input makes that branch true and explain.

### Exercise 7 — Evaluating a Report

A tool reports `SAT` for an error path without providing a concrete model, and that path contains a call to an external service with no formal model. Can we conclude that a real bug definitely occurs? List three things to check before fixing or suppressing.

### Suggested Answers

- **Exercise 1:** `a=I+3`, `b=(I+3)*2`, return `(I+3)*2`; with `I=4`, gives `14`. If simplifying or using a solver for all `int` values, 32-bit overflow semantics must be preserved.
- **Exercise 2:** Returning `-1`: `N<0` (e.g., `-2`). Returning `1`: `N>=0 AND N>10` (e.g., `11`). Returning `0`: `N>=0 AND N<=10` (e.g., `5`).
- **Exercise 3:** `1<=I<=4 AND I-3=0`, model `I=3`. Then the denominator is 0 and `20/0` throws `ArithmeticException`.
- **Exercise 4:** `N>10 AND N<5` is contradictory, so `UNSAT`. There is no real path to the division on that branch.
- **Exercise 5:** `names!=null AND names.length>0 AND names[0]==null`. Input `new String[] { null }`.
- **Exercise 6:** With mathematical integers, `N+1<N` cannot be true. With `int`, `n=Integer.MAX_VALUE` makes `n+1` overflow to `Integer.MIN_VALUE`, so the expression is true.
- **Exercise 7:** Not sufficient. Need to (1) check whether the formula matches Java semantics and preconditions, (2) see whether the external service model permits that state/result, (3) find an input, environment state, or trace to reproduce; also check timeouts/confidence of the result.

## 14. Key Takeaways

- Concrete execution chooses one input and observes the outcome; **symbolic execution** keeps the input as `X` and computes expressions depending on `X`.
- Each branch adds a condition to the **path condition**; a path is only feasible if its constraints are simultaneously satisfiable.
- In the `calculate` example, the path to the division carries condition `0<=Q<=5`, while the error requires `Q-2=0`. The solver finds **`Q=2`**, providing a reproducing input for `ArithmeticException`.
- **SAT** means the formula has a model, **UNSAT** means no model exists in the modeled scope, **UNKNOWN** means inconclusive. A model still needs verification against real semantics and environment.
- For Java, results depend on how **overflow, short-circuiting, references, heap, arrays, exceptions, method calls, and libraries** are modeled.
- Symbolic execution can find witnesses and rule out contradictory paths, yet suffers from **path explosion** and resource limits; finding no bugs does not equate to proving global safety.
- When reading warnings from IDE/build/CI, examine **symbolic source, branch conditions, error condition, solver model, and reproducibility** before deciding to fix or mark as a false positive.

**Glossary:** symbolic value, symbolic expression, symbolic state, symbolic store, path condition, path feasibility, constraint solving, SAT, UNSAT, SMT, model, witness, concolic execution, symbolic execution, path explosion, aliasing, bit-vector, false positive, false negative.

**Further reading:** Classic concepts of symbolic execution by James C. King (1976), dynamic symbolic execution/concolic testing, and Java type/expression rules in the *Java Language Specification*. This lesson illustrates general principles; it does not assert that any specific Java tool implements every technique or guarantees full path coverage.
