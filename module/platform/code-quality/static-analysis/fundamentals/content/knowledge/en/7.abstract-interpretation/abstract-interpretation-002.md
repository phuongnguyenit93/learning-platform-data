# Concrete Domains, Abstract Domains, and Their Relationship

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a **concrete domain** containing states/values that can occur at runtime from an **abstract domain** describing those states using finite or more tractable information.
- Explain the two mappings **abstraction** `α` and **concretization** `γ`, and state the **soundness** condition: the abstract model does not omit concrete behaviors within the committed analysis scope.
- Use the **sign domain** and **interval domain** to compute approximations of value sets, information order, branch joins, and state transitions.
- Distinguish **soundness** from **precision**, and recognize why a warning can be a *false positive* even when the tool analyzes accurately according to its model.
- Relate abstract interpretation to **CFGs**, data-flow analysis, loops, nullness/overflow warnings, security, and Java tools in IDEs, builds, and CI.

This lesson belongs to the **Abstract Interpretation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module studies static analysis of Java source code and bytecode: from control flow, data flow, and abstract interpretation to bug-detection rules, security risks, triaging false alarms, and integrating tools into development workflows. Understanding the relationship between concrete and abstract domains answers two crucial questions: **"What does the tool know for certain?"** and **"What is merely a possibility caused by approximation?"**

## 1. Why Replace Real State Sets with Abstract Descriptions?

Consider a Java method:

```java
static int adjust(int input, boolean enabled) {
    int value = input;
    if (enabled) {
        value = value + 1;
    }
    return value;
}
```

At method entry, `input` can take very many `int` values; `enabled` has two values. For programs with many variables, loops, heap objects, library calls, and multiple threads, the number of states and paths can be enormous. Enumerating every run to deduce all properties is usually infeasible.

Instead of remembering every value precisely, a tool can record:

- `input` **may be negative, 0, or positive**;
- after condition `input > 0`, the value on the true branch is **definitely positive**;
- after `value = 0`, `value` is **definitely equal to 0**;
- after joining two branches, the value **belongs to a shared set of possibilities**.

That is the idea of **abstract interpretation**: replacing a very large state domain with a smaller domain of descriptions, then computing over those descriptions. The tool accepts losing some detail so it can analyze the whole program or a large portion of it at reasonable cost.

> **Principle:** Abstraction is structured approximation tied to program semantics. It is not merely guessing from variable names or matching text patterns.

## 2. What Is a Concrete Domain?

The **concrete domain** represents states or values according to the program's actual semantics. In a simple model tracking only integer values of variable `x`, we can choose:

\[
\mathbb Z=\{\ldots,-2,-1,0,1,2,\ldots\}.
\]

To describe **all possible values** of `x` at a program point, the object of analysis is not a single number but **a set of numbers**:

\[
C=\mathcal P(\mathbb Z),
\]

where `\mathcal P` denotes the *power set* (the set of all subsets).

Examples:

- `\{-2,0\}`: at that point only two values are possible in the model.
- `\{1,2,3\}`: one of three values.
- `\mathbb Z`: any integer is possible.
- `\varnothing`: no value/state reaches that point.

For programs with multiple variables, the concrete model usually tracks entire **states**:

\[
\sigma:\mathrm{Var}\to\mathrm{Value},\qquad
\Sigma=\{\text{concrete states conforming to the model}\}.
\]

Then the concrete domain is typically `\mathcal P(\Sigma)`, rather than just `\mathcal P(\mathbb Z)`. A state may record `x=2`, `y=5`, objects on the heap, exception state, etc. A set of states represents the different runs that can reach a location.

### What Must Be Noted About Concrete Domains in Java?

For ease of learning, many examples in this lesson use mathematical integers `\mathbb Z`. However, Java `int` has values from `-2^{31}` to `2^{31}-1` and integer operations have **overflow** rules. Beyond integers, there are `null`, object references, exceptions, arrays, the heap, and library behaviors.

Therefore, a practical model must specify **which semantics** it is approximating. If a domain over `\mathbb Z` is used to analyze Java `int` addition while ignoring overflow, conclusions about the sign of the result may be wrong. The algebraic examples below use `\mathbb Z` where explicitly noted; Java examples only assert safety when the concrete operations match Java semantics.

## 3. Abstract Domain: Replacing Values with Properties

An **abstract domain** is a set of descriptions representing sets of concrete values/states. Each abstract element answers a specific kind of question.

For instance, if we only care about the **sign of an integer**, we do not need to know whether `x=27` or `x=140`: both are **positive**. A simple sign domain sufficient to express combinations of signs is:

\[
\mathrm{Signs}=\{-,0,+\},\qquad
A=\mathcal P(\mathrm{Signs}).
\]

Since `Signs` has three elements, this abstract domain has only `2^3=8` elements. They can be named:

| Abstract element | Sign set | Meaning of concrete values |
|---|---|---|
| `\bot` (*bottom*) | `\varnothing` | No feasible value |
| **NEG** | `\{-\}` | Negative numbers only |
| **ZERO** | `\{0\}` | Zero only |
| **POS** | `\{+\}` | Positive numbers only |
| **NON_POS** | `\{-,0\}` | Non-positive numbers (`x\le 0`) |
| **NON_NEG** | `\{0,+\}` | Non-negative numbers (`x\ge 0`) |
| **NON_ZERO** | `\{-,+\}` | Nonzero numbers |
| `\top` (*top*) | `\{-,0,+\}` | No sign excluded |

In this table, `\bot` and `\top` **are not Java values**. They are symbols of the analysis domain: `\bot` means no state is represented; `\top` means the model knows no sign is excluded yet.

For example, we can write `x^\#=\mathrm{NON\_NEG}` to state that the **abstract description** of `x` is non-negative. The symbol `\#` is commonly used to distinguish abstract entities from concrete ones.

### Do Not Confuse "Unknown" with "None"

- `\top`: the value **can be any negative, zero, or positive number** in this domain; it does not mean the variable is uninitialized.
- `\bot`: **no state** is in the described set; it typically indicates an unreachable location or a branch eliminated by a condition.
- `\mathrm{NON\_ZERO}`: can be negative **or** positive; it does not commit to a single specific value.

To detect uninitialized variables, a tool may need a separate domain describing initialization state; the sign domain alone is not enough.

## 4. Relationship Between the Two Domains: `α` and `γ`

There are two fundamental mappings:

\[
\alpha:C\to A\qquad\text{(abstraction)},
\]

\[
\gamma:A\to C\qquad\text{(concretization)}.
\]

For the sign domain over `\mathbb Z`:

- **`\alpha(X)`** takes the **set of signs present** in the concrete number set `X`.
- **`\gamma(a)`** takes **all integers whose signs are included in description** `a`.

We define:

\[
\mathrm{sgn}(n)=
\begin{cases}
- & n<0,\\
0 & n=0,\\
+ & n>0;
\end{cases}
\]

\[
\alpha(X)=\{\mathrm{sgn}(n)\mid n\in X\},
\qquad
\gamma(a)=\{n\in\mathbb Z\mid \mathrm{sgn}(n)\in a\}.
\]

Examples:

| Concrete value set `X` | `\alpha(X)` | `\gamma(\alpha(X))` |
|---|---|---|
| `\{7\}` | POS | All positive integers |
| `\{-2,0\}` | NON_POS | All non-positive integers |
| `\{-2,3\}` | NON_ZERO | All nonzero integers |
| `\{-5,0,8\}` | `\top` | All of `\mathbb Z` |
| `\varnothing` | `\bot` | `\varnothing` |

Notably: `\{-2,0\}` is abstracted to NON_POS, yet concretizing it back gives **also -1, -3, -100...**. These are extra values because the model remembers only the signs, no longer the exact two original values.

### Coverage Property (Sound Over-Approximation)

An abstract model is **sound with respect to coverage** when every concrete value/state to be analyzed lies in the set represented by the abstract element:

\[
X\subseteq\gamma(a).
\]

In particular, for the abstraction function of the sign domain:

\[
X\subseteq\gamma(\alpha(X)).
\]

When reusing abstract information, we may pick up **extra values that are not necessarily reachable**, but we must not drop real values belonging to the committed model. This is the basis for tools to make conclusions like "definitely cannot be 0".

For instance, `a=\mathrm{NON\_ZERO}` means every corresponding state in `\gamma(a)` has `x\ne 0`. If the abstract representation is sound at a division point, the tool can rule out a division-by-0 exception caused by that operand alone. Conversely, `a=\top` only says 0 has not been ruled out; **it does not prove the program will actually divide by 0**.

## 5. Precision Order, Lattice, Join, and Meet

An abstract domain is usually equipped with a **partial order** `\sqsubseteq`, which here represents the **tighter or equal description** relation:

\[
a\sqsubseteq b \iff a\subseteq b
\quad\text{(viewing elements as sets of signs).}
\]

Example:

\[
\bot\sqsubseteq\mathrm{NEG}\sqsubseteq\mathrm{NON\_POS}\sqsubseteq\top.
\]

`NEG` is more precise than `NON_POS` because it consists of only one sign; `NON_POS` is more precise than `\top` because it excludes positive signs. Under this order:

- `\bot` is the least element.
- `\top` is the greatest element.
- **Join** `a\sqcup b` is the smallest description broad enough to cover both `a` and `b`.
- **Meet** `a\sqcap b` is the shared information when intersecting two constraints.

Because we chose the sign domain to be exactly the power set of the three signs:

\[
a\sqcup b = a\cup b,\qquad
a\sqcap b = a\cap b.
\]

Examples:

| Operation | Result | Interpretation |
|---|---|---|
| `POS\sqcup ZERO` | NON_NEG | Result may be positive or 0 |
| `NEG\sqcup POS` | NON_ZERO | May be negative or positive, excluding 0 |
| `NON_POS\sqcup POS` | `\top` | All three signs may appear |
| `NON_NEG\sqcap NON_POS` | ZERO | Constrained to be both non-negative and non-positive |
| `NEG\sqcap POS` | `\bot` | No integer is both negative and positive |

Hasse diagram of the sign domain, with arrows pointing from a less precise element to a more precise element directly below it:

```mermaid
flowchart TB
    TOP["TOP {- , 0, +}"]
    NP["NON_POS {- , 0}"]
    NZ["NON_ZERO {- , +}"]
    NN["NON_NEG {0, +}"]
    NEG["NEG {-}"]
    ZERO["ZERO {0}"]
    POS["POS {+}"]
    BOT["BOTTOM {}"]

    TOP --> NP
    TOP --> NZ
    TOP --> NN
    NP --> NEG
    NP --> ZERO
    NZ --> NEG
    NZ --> POS
    NN --> ZERO
    NN --> POS
    NEG --> BOT
    ZERO --> BOT
    POS --> BOT
```

Each edge represents a direct sign-set inclusion relationship; the property `a\sqsubseteq b` goes **from the smaller element up to the larger element** in the partial order, even though arrows in the diagram are drawn from TOP down to BOTTOM for readability.

### What Happens Where Two Branches Merge?

```java
static int select(boolean selected) {
    int value;
    if (selected) {
        value = -3;
    } else {
        value = 0;
    }
    return value;
}
```

On the true branch, the abstract value of `value` is NEG; on the false branch it is ZERO. At the **join point**, the tool must cover both:

\[
\mathrm{NEG}\sqcup\mathrm{ZERO}=\mathrm{NON\_POS}.
\]

Flow diagram:

```text
                [selected ?]
               /            \
          true /              \ false
             v                v
       [value=-3]         [value=0]
          NEG                ZERO
             \                /
              \              /
               v            v
          [join: value=NON_POS]
                       |
                 [return value]
```

After the join, the tool **no longer remembers that `value` is only -3 or 0** if it keeps only the element NON_POS. Other negative numbers are treated as abstract possibilities even though they cannot actually occur in this example.

## 6. Galois Connection: Specifying the Exact Meaning of `α` and `γ`

In many abstract interpretation designs, `\alpha` and `\gamma` form a **Galois connection**. With order `\subseteq` on the concrete domain and `\sqsubseteq` on the abstract domain:

\[
\alpha(X)\sqsubseteq a
\quad\Longleftrightarrow\quad
X\subseteq\gamma(a).
\]

In words:

- `\alpha(X)\sqsubseteq a`: element `a` is broad enough to include the best abstract description of `X`.
- `X\subseteq\gamma(a)`: all concrete values in `X` are covered by element `a`.

In the sign domain defined above, this biconditional is **true**, not merely a mnemonic. It guarantees `\alpha(X)` is the **smallest abstract element in information order** that still represents all elements of `X`.

From this follow the properties:

\[
X\subseteq\gamma(\alpha(X)),
\qquad
\alpha(\gamma(a))\sqsubseteq a.
\]

For **this specific eight-element sign domain**, we also have `\alpha(\gamma(a))=a` for all `a`; however, one should not assume every abstract domain design satisfies that equality. There are redundant representations or other domains using a Galois connection where the general condition is only `\sqsubseteq`.

> Not every tool explicitly writes or computes `\alpha` and `\gamma` as two visible functions in code. They are a **mathematical model** for explaining and verifying the soundness of approximation.

## 7. Not Only Data Abstraction: Operations Must Also Be Abstracted

To analyze a program, a tool needs to know **how a statement can change the abstract state**. Given a concrete transformation `f` and an abstract version `f^\#`, the soundness requirement can be written:

\[
\{f(x)\mid x\in\gamma(a)\}
\subseteq
\gamma(f^\#(a)).
\]

Here it is assumed `f` is an operation that **does not throw an exception** on the values considered. For statements that may fail or produce multiple states, the formula is extended to include normal results, exceptional results, and the corresponding state structure.

An abstract transfer may **over-cover**, provided it does not drop concrete results. If we have `\alpha` and `\gamma`, the most precise abstract transfer on the chosen domain has the form:

\[
f^\#_{\mathrm{best}}(a)=
\alpha(\{f(x)\mid x\in\gamma(a)\}).
\]

In practice, a tool may use another approximate transfer because the best transfer is too expensive to compute.

### Example: Constant Assignment and Integer Addition

In the sign domain:

- Statement `x = -5` yields `x^\#=\mathrm{NEG}`.
- Statement `x = 0` yields `x^\#=\mathrm{ZERO}`.
- Statement `x = 7` yields `x^\#=\mathrm{POS}`.
- If `x^\#=\mathrm{POS}`, `x+1` over **mathematical integers** is always positive, so it can yield `POS`.
- If `x^\#=\mathrm{NON\_POS}`, `x+1` may be negative, 0, or positive: the result must be `\top`.

Why does the last case need `\top`?

| Concrete value `x` | Sign of `x` | `x+1` | Result sign |
|---:|---|---:|---|
| -3 | NEG | -2 | NEG |
| -1 | NEG | 0 | ZERO |
| 0 | ZERO | 1 | POS |

NON_POS allows all three inputs above, so a sound transfer must cover all three output signs.

**Java note:** `int` has overflow. The conclusion "POS plus 1 is always POS" is false for `Integer.MAX_VALUE + 1` because the Java result is `Integer.MIN_VALUE`. A Java tool must model modulo/overflow arithmetic or bound the value domain so addition is safe; mathematical integer rules cannot be applied directly to every `int` expression.

## 8. An Example Where Precision Loss Causes a False Positive

Consider a complete Java method:

```java
static int compute(boolean flag) {
    int x;
    if (flag) {
        x = -2;
    } else {
        x = 0;
    }

    int y = x + 1;
    if (y == 0) {
        throw new IllegalStateException("Unexpected zero");
    }
    return y;
}
```

**Actual behavior** has only two cases:

| `flag` | `x` | `y=x+1` | Enters `y==0` branch? |
|---|---:|---:|---|
| `true` | -2 | -1 | No |
| `false` | 0 | 1 | No |

So a warning "may reach `throw` branch" would be a **false positive** for this program.

However, if a tool **joins the two branches using the sign domain before analyzing the addition**:

```text
   [flag ?]
    /    \
   v      v
 x=-2    x=0
  NEG    ZERO
    \    /
     \  /
      v
  x = NON_POS
       |
   y = x + 1
       |
    y = TOP
       |
    [y == 0 ?]
      /     \
   maybe  maybe
```

Explanation:

1. At the join point, `x^\#=\mathrm{NEG}\sqcup\mathrm{ZERO}=\mathrm{NON\_POS}`.
2. `\gamma(\mathrm{NON\_POS})` includes **-1**, even though `x` can actually only be -2 or 0.
3. If `x=-1`, then `x+1=0`; hence the abstract transfer gives `y^\#=\top`.
4. `\top` includes ZERO, so the analyzer **cannot prove the `y==0` branch infeasible**.

This is a key point: **a model can be sound yet imprecise**. A false alarm does not mean the `\alpha/\gamma` coverage relation was violated; it can be the consequence of introducing impossible states.

### How to Improve Precision?

- **Keep paths separate** longer (*path sensitivity*): compute `-2+1=-1` on the true branch and `0+1=1` on the false branch, then join the results into NON_ZERO.
- **Use a finite constant-set domain**: retain `x\in\{-2,0\}` (while the value count does not exceed a threshold).
- **Combine domains** or use relational analysis when needed: preserve constraints between variables or between branch conditions and values.
- **Use testing/review to verify** the path before treating a high-severity warning as a real bug.

Each option trades off time, memory, and precision; a tool should not necessarily run full path-sensitive analysis on every method across an entire project.

## 9. The Interval Domain: Another Form of Approximation

The **interval domain** describes a numeric variable by an interval:

\[
[l,u]=\{n\in\mathbb Z\mid l\le n\le u\}.
\]

This domain typically adds `-\infty`, `+\infty`, and `\bot` to express all possibilities or no possibility:

\[
\gamma_I([l,u])=
\{n\in\mathbb Z\mid l\le n\le u\},
\qquad
\gamma_I(\bot)=\varnothing.
\]

A best abstraction for a non-empty set `X` is the smallest interval covering `X`; for `X=\{-2,0\}` we get `[-2,0]`:

\[
\alpha_I(\{-2,0\})=[-2,0].
\]

Yet the interval `[-2,0]` also includes **-1**, even though the concrete data does not contain -1.

### Interval Domain Example for Addition

Suppose operands are guaranteed to be integers that do not overflow in the computation considered:

\[
x\in[2,4],\qquad y\in[10,15].
\]

Then:

\[
x+y\in[2+10,4+15]=[12,19].
\]

The result covers all concrete sums. If on a specific path we additionally know `x=2` and `y=10`, the abstract domain can be refined to `[12,12]` on that path.

### Comparing Precision by the Property to Be Proved

Consider the concrete set `X=\{-2,2\}`:

| Domain | Result | Information retained | Information lost |
|---|---|---|---|
| Sign domain | NON_ZERO | Definitely nonzero | Magnitude unknown |
| Interval domain | `[-2,2]` | Value always in [-2,2] | Does not exclude 0 |

When checking **division by 0**, the sign domain is better in this case. When checking **array index lies in [0,9]**, the interval domain is usually more useful. No single domain is always "better" for every property.

Additionally, for Java `int`, the interval domain must handle overflow; interval addition over mathematical integers may fail to cover actual Java results if wrap-around is ignored. One can choose an interval domain with modulo semantics, add overflow checks, or widen the result to a safe interval.

## 10. Per-Variable Domains and Relational Domains

Many common analysis domains are **non-relational**: they describe each variable separately, for example:

```text
x in [0, 10]
y in [0, 10]
```

This description cannot record the constraint `x=y`. It also includes spurious states such as `x=0, y=10`.

Consider the program:

```java
static void sameValue(int x) {
    int y = x;
    if (x != y) {
        throw new AssertionError("Impossible without intervening writes");
    }
}
```

By Java semantics, right after `y=x` with no intervening assignments modifying `x` or `y`, `x!=y` is **always false**. If an analyzer keeps only two independent intervals for `x` and `y`, it may miss the equality relationship and fail to prove the `throw` branch infeasible.

**Relational domains** store constraints between variables, such as `x-y=0` or inequalities of the form `x-y\le c`. Related domain families include *difference-bound matrices*, *octagons*, and *polyhedra*. They are generally more precise for inter-variable relationships but more expensive to compute and store.

Remember: sign, interval, and relational domains are all **choices of description**, not different versions of runtime data. Designers pick domains based on the bugs to detect and acceptable cost.

## 11. Condition Refinement and Control Flow

Abstract interpretation typically runs on a **CFG** (control-flow graph):

1. Each node/block maintains abstract states at entry and exit.
2. Assignment statements use *transfer functions* to update state.
3. `if` conditions filter information along true and false branches.
4. Where multiple branches meet, `\sqcup` merges the states.
5. Loops iterate until a fixed point (or use acceleration techniques).

Java example:

```java
static int divideWhenPositive(int divisor) {
    if (divisor > 0) {
        return 100 / divisor;
    }
    return 0;
}
```

At method entry, with no precondition, `divisor` may be negative, 0, or positive: `\top`. On the `divisor > 0` branch, the sign domain is refined to POS. On the remaining branch, it becomes NON_POS. Since POS **excludes 0**, in the true branch the integer division `100 / divisor` cannot cause `ArithmeticException` due to division by 0.

Diagram:

```text
       [divisor: TOP]
              |
       [divisor > 0 ?]
         /          \
      true           false
       |               |
 [divisor: POS]   [divisor: NON_POS]
       |               |
 [100 / divisor]    [return 0]
       |
 [return result]
```

Condition filtering is interpreted via **meet** or a dedicated *assume/guard* operation. With our sign domain, the true branch is `\top\sqcap\mathrm{POS}=\mathrm{POS}`. The tool must accurately model Java's `>0` semantics for filtering to be sound.

A check `if (x != 0)` lets variable `x` take the description NON_ZERO on the true branch. If a tool does not track this condition and keeps `\top`, it may emit a division-by-0 warning **even though the path to the division already checked to exclude 0**.

### The Nullness Domain Uses the Same Principle

Not every domain tracks integers. For Java references, one can choose:

```text
Nullness = {NULL, NON_NULL}
A_null = P(Nullness)
TOP = {NULL, NON_NULL}
BOTTOM = {}
```

Example:

```java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

On the path to `name.length()`, the abstract value of `name` is refined to NON_NULL, so a `NullPointerException` warning caused by `name` being `null` at this location is unfounded if the path model is accurate. This is the same `\alpha/\gamma` idea, except the domain tracks **nullability** instead of integer sign.

In security analysis, another domain may track **tainted/untainted** data state, combining *sources*, *sanitizers*, and *sinks*. Soundness must be defined with respect to **the specific data policy and sanitizer semantics**; sign-domain rules cannot be used to deduce SQL safety.

## 12. Loops, Fixed Points, and Widening

Loops create back edges in the CFG. Analysis must find an abstract description covering states across many iterations:

```java
static int count() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return i;
}
```

With a sufficiently precise interval analysis, the state at the loop header can cover `i\in[0,100]`; on loop exit, `i=100`. However, updating naively via:

```text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ... -> [0,100]
```

requires many iteration rounds. For unbounded loops or domains of infinite height, iteration may not stop quickly—or at all—without acceleration mechanisms.

**Widening** (`\nabla`) expands descriptions in a controlled way to force convergence. For example, an interval widening may raise a growing upper bound to `+\infty` instead of incrementing by one unit at a time. Afterward, **narrowing** or condition-based refinement can recover some precision, depending on the algorithm.

| Concept | Purpose | Consequence |
|---|---|---|
| **Fixed point** | Find a stable state under data-flow transfer functions | Representation covers relevant iterations |
| **Widening** | Guarantee or speed up convergence in domains with long/infinite ascending chains | Can over-expand state, increasing false positives |
| **Narrowing** | Tighten a conservative post-widening result when justified | Can improve precision; not guaranteed to be exact |

For the **finite** eight-element sign domain, monotone iteration on a finite CFG reaches a fixed point without needing widening to guarantee termination. Widening is especially important when the domain allows unbounded ascending chains, such as intervals over extended `\mathbb Z`.

In Java, even though `int` is finite, using mathematical intervals with `\pm\infty` remains a common design and overflow must be handled per actual semantics. Do not use the loop example as proof that every tool infers `i=100` exactly at exit: the result depends on the domain, widening, guard refinement, and analysis limits.

## 13. Soundness, Precision, and Three Kinds of Conclusions

Suppose the set of concrete states actually able to reach location `p` is `R_p`, and the abstract result is `a_p`.

**Soundness at that location** requires:

\[
R_p\subseteq\gamma(a_p).
\]

Within the defined model, the tool **must not drop a real state** from the approximated result. Yet `\gamma(a_p)` may still contain states that **cannot actually be reached**.

To conclude that a safety property `P` holds on all concrete states, a strong sufficient way is to prove:

\[
\gamma(a_p)\subseteq\{s\mid P(s)\}.
\]

If the abstract set still intersects states violating `P`, we only know **safety has not been proved yet**. From that alone, we cannot conclude with certainty that a real violating state exists.

| Analysis result | Valid meaning | What must NOT be inferred |
|---|---|---|
| Abstraction proves **cannot be 0** | If model/transfer are sound, no division by 0 due to this value on analyzed paths | No bugs of any kind anywhere |
| Abstraction says **may be 0** | Dangerous states remain in the approximation | A division-by-0 run definitely exists |
| Warning after proving a concrete path is feasible | Stronger evidence of an actual bug | Every environment and input hits the bug |
| No warnings from current rule set | No issues found under applied checks and tool limits | The program is completely bug-free or secure |

**Precision** is how tight the approximation is. A larger element under `\sqsubseteq` can cover more unnecessary states, making it harder for the analyzer to prove properties. **Soundness** and **precision** are not interchangeable labels: an analyzer can be sound yet imprecise.

### Where Do False Positives and False Negatives Come From?

- **False positives** can appear when a sound over-approximation produces spurious states: such as interval `[-1, 1]` containing 0 even though the actual set is `{-1, 1}`. This is an acceptable consequence of sound but insufficiently precise analysis.
- **False negatives** appear when a real bug exists that the tool fails to detect. This can happen when rules do not cover that bug pattern, analysis paths are cut off, library models are missing, or due to reflection, native code, concurrent threads, or an invalid assumption. One cannot infer from "uses abstract interpretation" that **every practical analyzer** is sound for all bug types in all situations.

Results must be understood in their specific scope: a tool can be sound for one class of instructions/properties while offering no equivalent guarantee in other features.

## 14. Connection to Source Code, Bytecode, and Java Tools

The concept of concrete/abstract domains **does not depend** on whether a tool reads source code or bytecode. However, tool inputs differ:

| Context | Input representation | What to inspect when designing or reading results |
|---|---|---|
| **Source analysis** | AST, types, symbols, CFG from source | Branch conditions, statement structure, original line positions |
| **Bytecode analysis** | JVM instructions, operand stack, local slots, CFG from `.class` | Compiler transformations applied, bytecode jumps, retained types and metadata |
| **Interprocedural analysis** | Calls, parameters, return values, and method summaries | Are library models, dynamic dispatch, aliases, fields, and heap handled? |
| **IDE** | Source code possibly mid-edit | Error-recovering parser, incomplete model, instant warnings |
| **Build/CI** | Code and artifacts of a fixed project revision | Java config, rules, baseline, matching source/bytecode |

For example, a bytecode analyzer may track `iload`/`istore` operations, jump instructions, `invokevirtual`, array accesses, and exception edges. It still needs an abstract domain to describe possible values; it cannot inspect a single bytecode instruction in isolation and conclude all runtime behavior.

Source analysis has an advantage when mapping warnings to Java snippets and understanding conditions; bytecode analysis can inspect compiled libraries. Both approaches can use different domains such as **constant propagation**, **sign**, **interval**, **nullness**, **taint**, or relational domains.

With Java tools, prioritize reading **the rule's evidence**: e.g., which condition makes an object potentially `null`, which operand can be 0, which source feeds user data to an SQL sink, or which path pushes a value out of bounds. When a warning appears not to match reality, check **model precision** before calling it a tool bug.

## 15. Self-Check Exercises

In exercises about the sign domain, use the exact eight-element domain defined above: `A=\mathcal P(\{-,0,+\})`, order `\subseteq`, and operations over **mathematical integers** unless Java is explicitly specified.

### Question 1 — Abstracting a Value Set

Given `X=\{-8,0,5\}`. Compute `\alpha(X)` and explain whether `\gamma(\alpha(X))` contains only those three numbers.

### Question 2 — Join and Meet

Compute:

1. `\mathrm{NEG}\sqcup\mathrm{ZERO}`.
2. `\mathrm{NON\_NEG}\sqcap\mathrm{NON\_POS}`.
3. `\mathrm{NON\_ZERO}\sqcup\mathrm{ZERO}`.

### Question 3 — Negative Does Not Mean -2

Given `x^\#=\mathrm{NEG}`, compute a description for `y=x+1` over mathematical integers. Can we conclude `y^\#=\mathrm{NEG}`? Why?

### Question 4 — Interval Domain and the "Nonzero" Property

The actual value of `x` can only be `-2` or `2`. How do the sign domain and interval domain represent `x`? Which domain proves `x\ne 0` in this situation?

### Question 5 — Branch Filtering

```java
static int divide(int divisor) {
    if (divisor != 0) {
        return 50 / divisor;
    }
    return 0;
}
```

At method entry, `divisor^\#=\top`. What is the abstract value of `divisor` on the true branch? Is there a risk of division by 0 on normal paths entering the division?

### Question 6 — Evaluating Warnings from Branch Merging

```java
static int sample(boolean flag) {
    int x = flag ? -2 : 0;
    int y = x + 1;
    return y == 0 ? 1 : 2;
}
```

Can the actual result of `sample` be 1? Why might an analyzer using the sign domain and early branch merging say `y==0` "may be true"?

### Question 7 — Domain and Precision

A tool is verifying that **an array index is always in [0,9]**. Should it prefer the sign domain or the interval domain? Is an interval domain alone enough to prove all security properties?

### Question 8 — Soundness or Definite Bug?

A sound tool outputs `x^\#=\top` at `100/x`. From that result, can we say "a definite division-by-0 bug was detected"? What is needed for a stronger conclusion?

### Answers and Explanations

| Question | Answer |
|---|---|
| **1** | `\alpha(X)=\top` because all three signs appear. `\gamma(\top)=\mathbb Z` contains infinitely many other numbers; abstraction lost the specific values. |
| **2** | Respectively **NON_POS**, **ZERO**, `\top`. Join uses sign-set union, meet uses intersection. |
| **3** | **No**. If `x=-1` then `x+1=0`; if `x` is negative far enough from 0 then the result is negative. Thus the best description is **NON_POS** for `NEG+1` over `\mathbb Z`, not NEG. |
| **4** | Sign domain: **NON_ZERO**. Interval domain: `[-2,2]`, which includes 0 in the approximation. The sign domain proves nonzero. |
| **5** | On the true branch: **NON_ZERO**. For just integer division by `divisor` on this path, division by 0 cannot occur because the guard excluded 0. |
| **6** | **No**; `y` can only be -1 or 1 so it always returns 2. Merging `x` into NON_POS forgets `x` is only -2 or 0; NON_POS includes -1, so `y=x+1` may be approximated as `\top`. |
| **7** | The **interval domain** is better suited to checking index bounds. However, a single interval domain cannot express all data relationships, aliasing, taint flows, or security policies. |
| **8** | **No**; `\top` only indicates the analysis has not ruled out 0. More precise analysis or proving a feasible path and input actually bringing `x=0` to the division is required. |

> **Note on Question 3:** In the eight-element sign domain, `NEG+1` over `\mathbb Z` gives **NON_POS** because a negative `x` cannot produce a positive result when adding 1, though it can produce a negative or 0 result. Do not confuse this with `NON_POS+1=\top` in Section 7, where `x=0` yields a positive result. This difference illustrates how choosing the exact abstract element directly affects conclusions.

## 16. Checklist When Reading an Abstract Interpretation Result

1. **What is the concrete domain?** Mathematical integers, Java `int` with overflow, `null` references, heap objects, or states including exceptions?
2. **Which property does the abstract domain track?** Sign, value interval, constant, nullability, taint, or inter-variable relationships?
3. **What does each abstract element mean concretely?** Which possibilities does `\top` represent, and does `\bot` denote unreachability?
4. **Do `\alpha` and `\gamma` cover accurately?** Are all real states inside the abstract description?
5. **Are transfer functions sound for Java semantics?** Check overflow, unboxing, exceptions, library calls, and assumed behavior.
6. **Do branch conditions refine values?** Inspect the CFG, guards, join points, and loops.
7. **Where could precision be lost?** Early joins, non-relational domains, widening, missing library models, or dynamic calls.
8. **Does the warning say "may" or "proven"?** Do not treat an approximation possibility as a runtime bug that definitely happens.
9. **What is the right verification step?** Construct a counterexample input, test paths, inspect contracts, or switch to a relational/path-sensitive analysis if needed.

**Remember:** the **concrete domain** describes real states/values under program semantics, the **abstract domain** groups them into more tractable properties, and `\alpha` and `\gamma` specify how the two worlds relate. **Soundness** requires not omitting concrete behaviors within the model scope; **precision** indicates whether the model introduces many impossible cases. Abstract interpretation becomes practical when transfer functions, CFG branches, and loops preserve that relationship, helping detect Java risks and evaluate false positives with evidence.
