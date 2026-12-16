# Undecidability and Its Practical Implications for Developers

A Java static analysis tool can detect `NullPointerException` risks, untrusted data flows reaching an SQL API, resource misuse, or abnormal control paths **without running the program on every input**. Yet why can the tool still raise false alarms (*false positives*) or miss bugs (*false negatives*)? Part of the answer lies in **undecidability**: for certain questions about the behavior of **arbitrary programs**, no general algorithm exists that both always terminates and always returns the right answer in every case.

This lesson belongs to the **Guarantees and Limits** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. The content connects theoretical limits of source/bytecode analysis with practical techniques such as CFGs, data flow, abstract interpretation, symbolic execution, Java library modeling, and handling warnings in IDEs, builds, and CI.

**Learning objectives:** after this lesson, you can explain the halting problem and the idea behind undecidability proofs; distinguish **undecidability**, **computational intractability**, and **insufficient information**; understand why tools must choose approximations or scope bounds; explain the relationship between soundness, false positives, and false negatives; and make evidence-based engineering decisions when a SAST tool reports an issue or stays silent.

## 1. What Does “Decidable” Mean?

A **decision problem** poses a question with two answers: **Yes/No**. For example:

- “Does this code contain an assignment to variable `count`?”
- “Is there any execution path causing this method to dereference a `null` reference?”
- “Does the program terminate for all valid inputs?”

The three questions look similar, yet their fundamental difficulty differs.

**Decidable** means there exists a general algorithm that **halts after finitely many steps on every input in the problem domain** and returns the correct Yes/No answer. The algorithm may consume vast time or memory and the problem is still decidable.

**Undecidable** means **no algorithm exists** that satisfies both requirements simultaneously across the **entire class of inputs under consideration**. That does not mean:

- **any specific instance** cannot be solved;
- useful tools cannot be built to detect many defects;
- nothing can be proven about a concrete program;
- every question about software is undecidable;
- today's computers are “not powerful enough” and will solve it once hardware gets faster.

Undecidability is a limit **on the existence of a general algorithm**, not simply processing speed.

### Three Common Types of Questions

| Question | Typical Category | What Can Be Done in Practice? |
|---|---|---|
| “Does the AST contain a call to a method named `close`?” | Finite structural check, decidable | Traverse the tree/nodes to answer; still needs symbol resolution to identify the exact method |
| “Is a Java local variable *definitely assigned* before being read?” | Language/compiler-bounded problem, decidable | Java compiler runs control-flow analysis under concrete rules |
| “Does every Java program halt on every input?” | General form undecidable in sufficiently expressive computation models | Prove for specific cases, or use approximations/resource limits; no perfect general solution |
| “Will a symbolic engine finish exploring millions of paths within 30 seconds?” | Practical budget/complexity question | Reduce scope, prioritize, or summarize states |

**Note on models:** undecidability theorems are usually stated over idealized computation models of sufficient power, with unbounded inputs and resources. A specific physical machine with finite RAM and time is a finite system in another sense. Changing the model to finitely many states can make a problem theoretically decidable by brute force, yet does not turn it into a practical analysis method. When referring to “the halting problem for arbitrary Java” in this lesson, we consider general program semantics capable of simulating unbounded computation, not a process forcibly killed by the OS after a fixed timeout.

## 2. The Halting Problem

State the problem:

> Given the code of a program `P` and an input `x`, decide whether executing `P(x)` **terminates**.

There are many cases easy to analyze:

```java
static int twice(int value) {
    return value * 2; // No loop; terminates when called under normal conditions
}
```

And many simple cases that **definitely do not terminate normally**:

```java
static void spinForever() {
    while (true) {
        // Loop with no normal exit path.
    }
}
```

These examples do not prove a general tool can decide accurately for **all** programs. Trouble arises when a program is flexible enough to simulate **another program** and halting behavior depends on the simulation outcome.

A conceptual form:

```text
simulateUntilHalt(program, input):
    simulate program(input), step by step
    if the simulation terminates then return
    if it does not terminate then keep simulating forever
```

On an arbitrary input, knowing whether the simulation ever returns brings us straight back to the halting problem itself.

### Turing's Proof-by-Contradiction Idea

Suppose a perfect decider exists:

```text
HALTS(program, input) -> true / false
```

This decider **always halts** and **correctly** answers whether `program(input)` terminates. Construct a program `CONTRARY` taking a program's code as input:

```text
CONTRARY(code):
    if HALTS(code, code) == true:
        while true:
            pass                 // Deliberately never terminates
    else:
        return                   // Terminates immediately
```

Now run `CONTRARY(CONTRARY)`, interpreting the input as the **encoding of the program itself**:

- If `HALTS(CONTRARY, CONTRARY)` returns `true`, `CONTRARY` enters the infinite loop, hence **does not halt**. The decider answered wrong.
- If `HALTS(CONTRARY, CONTRARY)` returns `false`, `CONTRARY` executes `return`, hence **halts**. The decider also answered wrong.

Both cases contradict the assumption that `HALTS` is always right. Therefore **no such general decider exists** for a sufficiently expressive computation model.

This is **pseudocode illustrating the argument**, not an example of a real Java library implementing `HALTS`. The core idea is **self-reference and inverting the prediction**, not a lack of clever algorithms to recognize `while (true)`.

## 3. Why Does This Relate to Java Bugs?

Bug questions usually do not just ask “is some syntax present?” but rather:

> “Is there **at least one feasible execution path** to the buggy statement?”  
> “Do all permitted runs of this method avoid that bug?”

In the general case, **reachability of a program point** can be constructed to depend on whether an arbitrary simulation terminates.

### Example Reducing the Halting Problem to NPE Reachability

Consider **Java pseudocode** assuming `simulateUntilHalt` accurately simulates a computation and has two possibilities: returning normally after the simulated machine halts, or running forever; it does not throw exceptions or exit otherwise:

```java
static void triggerAfterSimulation(Machine machine, Input data) {
    simulateUntilHalt(machine, data); // May never return

    Object reference = null;
    reference.toString();             // Null dereference if reached
}
```

If the simulated machine **halts**, the simulation call returns and `reference.toString()` executes, throwing `NullPointerException`. If the simulated machine **does not halt**, that line is never executed.

Hence, an algorithm able to decide **accurately and generally** whether the NPE line **ever executes** for every method of this form would also decide whether the simulated machine halts. This contradicts the halting problem.

**Scope-accurate conclusion:** deciding **whether a runtime error can occur along an execution path** of a general program can be undecidable. However, spotting a `reference.toString()` right after `reference = null` is a **syntactic/data-flow signal** easy to recognize. The hard question is **whether the path reaching it is feasible**.

### Do Not Equate “Dangerous Line Exists” with “Failing Run Exists”

```java
static void neverDereferenceOnThisPath(int value) {
    if (value > 0 && value < 0) {
        Object object = null;
        object.toString();
    }
}
```

The condition `value > 0 && value < 0` cannot be true for the same `value` in this snippet. A sufficiently precise path analysis can prune the branch, even though a null-dereference pattern clearly appears in the code.

Conversely:

```java
static void maybeDereference(String name) {
    if (name == null) {
        name.length();
    }
}
```

With `name == null`, the true branch leads to NPE. Over a parameter domain permitting `null`, this is a buggy path **with a concrete input**, requiring no solution to a general undecidable problem.

**Lesson:** Theory tells us **no tool can automatically and perfectly solve the entire class of programs**; it does not stop us from accurately proving specific cases via path analysis or testing.

## 4. What Does Rice's Theorem Say—and Not Say?

A theoretical result often accompanying the halting problem is **Rice's theorem**. In general form, it states that every **non-trivial semantic property** of a **partial computable function** is undecidable when inspecting programs describing that function.

- **Semantic property**: depends on the function/behavior computed, not merely the textual shape of the program.
- **Non-trivial**: true for at least one computable function and false for at least one other computable function.
- **Scope**: properties of the **computed function**, in a general computation model; not a statement that “every software-related property is undecidable.”

Examples **outside** the claim above: “does the code contain a `while` token?”, “does the method signature have an `@Override` annotation?”, “does source code violate a naming rule?” These are syntactic/metadata properties decidable by finite checks.

Certain properties of **execution traces**, memory, security, or concurrency are not proven undecidable merely by invoking Rice's theorem; one must specify the exact property and build a suitable argument, typically via a **reduction** from a known undecidable problem.

### Why Know the Theorem Yet Not Invoke It Mechanically?

A claim that “all bugs are undecidable because of Rice's theorem” is overly broad and imprecise. Over a **restricted set of programs**, many questions are decidable. For instance, the Java compiler can check types and definite-assignment rules; a model checker can exhaustively search an entire **finite-state** system if the model and resources allow.

What matters is **asking the right question**: “is there a token sequence?” is worlds apart from “is there a run that actually triggers a bug?”, and a loop-free method with no external calls is easier to prove than a system with heap, reflection, and environmental interactions.

## 5. Three Limits to Keep Distinct: Undecidability, Complexity, Incomplete Models

| Limit Type | Meaning | Java Analysis Example | Way to Handle |
|---|---|---|---|
| **Undecidability** | No algorithm exists that is both correct and always terminating for **all** inputs of the general problem | Halting of an arbitrary program; reachability of a statement constructed to depend on halting | Narrow the problem, accept approximations, or prove conditionally |
| **Computational intractability** (*complexity/scalability*) | Theoretically decidable yet too expensive in time/memory | Rapidly growing state exploration; many branches, heap, and threads | Summarize, reduce states, set budgets, analyze by priority |
| **Missing model or data** | Tool does not observe full behavior, or lacks contracts/config | Reflection, JNI, HTTP bindings, dependency injection, native code, libraries without summaries | Add entry points, dependencies, framework models, tests, or declare assumptions |

All three issues can coexist. For example, checking a finite set of states is **theoretically decidable**, yet cannot finish within CI time; simultaneously, reflection leaves the bytecode-built call graph incomplete. Increasing timeouts solves **part of the cost issue**, does not make the general problem decidable, and does not automatically fix a wrong model.

### Path Explosion Is Not the Same as Undecidability

With `n` independent branching statements, the path count can grow roughly as `2^n`. A symbolic executor can exhaust its budget even if the program has no infinite loops. This is **path explosion**, a complexity and resource obstacle.

Conversely, even if an engine had arbitrarily fast servers on demand, a general halting decider still **would not exist** in the theorem's model. Do not treat “powerful enough hardware” as a cure for theoretical limits.

## 6. Why Are Static Analysis Tools Still Useful?

Because tools **do not try to solve the general problem perfectly**. Instead, they adopt one or more approaches:

1. **Restricting language or property:** checking only a defect class or program construct subset that has finite algorithms.
2. **Conservative approximation:** representing reachable behavior sets via an abstract domain, accepting excess to avoid dropping modeled behaviors.
3. **Focusing on bug candidates:** using heuristics or patterns to flag risky spots; offering no guarantee of covering every bug.
4. **Proving only partially:** proving safety for functions/scopes meeting conditions, leaving the remainder as *unknown*.
5. **Bounding depth and time:** prioritizing running within IDE/CI budgets, explicitly reporting scope limits and unanalyzed reasons.
6. **Combining tools:** static analysis, unit/integration tests, fuzzing, runtime monitoring, and code review reinforce one another's evidence.

There is no single best choice across all situations. A very fast syntactic rule can be hugely helpful for spotting dangerous APIs; an analyzer using CFG, data flow, and deeper heap modeling can reduce false alarms at higher resource cost. A formal verifier can confirm a specific property if given suitable invariants and assumptions.

**Not guaranteeing perfection** differs from **having no value**: tools catch real defects early, enforce code standards, and direct attention to risky paths before bugs reach production.

## 7. Soundness, Completeness, False Positives, and False Negatives

To understand limits precisely, one must **fix the kind of claim a tool makes**. Suppose the question is “does an execution path trigger error `E`?” and the tool marks some programs as “`E` may occur.”

- **True positive (TP):** the tool warns and a real buggy path exists under the defined contract/scope.
- **False positive (FP):** the tool warns yet no real buggy path exists within that scope.
- **False negative (FN):** a real bug exists yet the tool does not warn.
- **True negative (TN):** no bug exists and the tool does not warn.

| Reality / Tool | **Warning Present** | **No Warning** |
|---|---|---|
| **Bug exists** | TP | FN |
| **No bug exists** | FP | TN |

### Over-Approximation

A *may*-analysis that is **sound** in the sense of enveloping the concrete behaviors it models may use domains like `MAYBE_NULL` or `[-∞,+∞]`. If a path **cannot** cause NPE across the entire abstract state set, the tool has grounds to prove no NPE occurs on that path, **assuming the model is accurate**.

Yet because the approximation contains many behaviors that are **not actually feasible**, the tool can report a potential NPE even when no application input reaches the error path: a **false positive**.

Conceptually:

\[
Behaviors_{\mathrm{concrete}}
\subseteq
\gamma(Behaviors_{\mathrm{abstract}})
\]

This inclusion holds meaning only when the tool accurately models Java semantics, libraries, call paths, and inputs **within the stated scope**. A call graph missing a callback can break the coverage assumption even if the internal data-flow algorithm has nice mathematical properties.

### Under-Approximation and Finding Witnesses

A tool testing concrete paths can produce a **witness**: an input and execution path reproducing the defect. If the witness is verified under accurate execution semantics, it is strong evidence that **a bug exists**. Yet because the tool explores only a fraction of paths, it may **miss** other bugs.

This motivates concolic execution, fuzzing, and concrete testing: *finding a counterexample* is very useful, while *not finding one* does not mean the program is safe.

### Caution on Using the Terms Sound/Complete

In academic literature, “soundness” and “completeness” can be defined by the **direction of conclusions** of the system: safety-property prover, bug detector, model-to-reality relation, or deductive logic. Therefore, never use “sound” in isolation to claim a tool **has zero false positives** or **zero false negatives**.

In technical discussions, write **more explicitly**:

- “The analysis over-approximates all modeled feasible paths; false alarms may remain.”
- “Each witness was replayed and confirmed a buggy behavior; no guarantee of finding all bugs.”
- “This rule detects only a syntactic pattern; no full guarantee over execution paths.”
- “The `safe` result holds only under the following assumptions on entry points, libraries, and concurrency.”

Phrasing in terms of **behaviors, scope, and conditions** is more useful than an absolute label.

## 8. Abstract Interpretation: Trading Precision for Convergence

In **abstract interpretation**, an abstract state represents many runtime states. A simple nullness domain may have:

```text
                  MAYBE_NULL (⊤)
                   /       \
                 NULL     NON_NULL
                   \       /
                 UNREACHABLE (⊥)
```

If one branch assigns `null` and another assigns a non-`null` string, the **join** at the merge point may yield `MAYBE_NULL`. This is a choice to **cover both possibilities**, not an assertion that inputs exist driving the real program along each branch.

In loops, the tool propagates information until reaching stability. For interval domains with infinite ascending chains like `[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ ...`, **widening** can relax the result to `[0,+∞]` to guarantee convergence. The result is a **post-fixpoint** covering modeled behaviors, yet may be far wider than the actual value set.

### Java Example: Overly Wide Result Is Not Runtime Behavior

```java
static int bounded(int limit) {
    if (limit < 0 || limit > 100) {
        throw new IllegalArgumentException("out of range");
    }
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

On the normal return path, `limit` lies in `[0,100]`, `i` starts at 0 and only increments up to `limit`. There is no `int` overflow here; hence `i` cannot exceed 100 at `return`.

An interval analysis applying widening early without narrowing back may retain `i ∈ [0,+∞]` and fail to prove the upper bound 100. If a rule checking `i <= 100` emits a warning, the cause may be **precision limits of the domain/algorithm**, not real behavior exceeding 100.

Solutions may use **widening with thresholds**, **narrowing**, *relational domains*, or a proven invariant. These improvements help solve **certain** concrete questions better; they do not eliminate undecidability of the general problem class.

## 9. Symbolic Execution: SAT Does Not Always Mean a Bug Happened

In **symbolic execution**, the tool turns parameters into symbolic expressions, picks branches, and sends **path constraints** to a solver.

```java
static int quotient(int total, int items) {
    if (items < 0) {
        throw new IllegalArgumentException();
    }
    int denominator = items - 1;
    return total / denominator;
}
```

To reach the division, `items >= 0` is needed; for the denominator to be 0, `items - 1 == 0` is needed. The solver can find:

```text
SAT
items = 1
total = 10
```

This is a **candidate input**. Running `quotient(10, 1)` on this Java code causes integer division with denominator 0 to throw `ArithmeticException`. Then we have **runtime evidence** of the exception, yet still must check the API contract to decide whether that is a bug or an intended input rejection.

Important:

- **SAT**: constraints of the **solver model** have a solution; does not yet mean the program ran.
- **UNSAT**: the submitted formula has no solution; does not mean all program paths are safe.
- **UNKNOWN/timeout**: inconclusive within solver limits.
- **Successful replay**: event observed on a concrete build and environment.
- **No witness found**: may result from loop bounds, search budget, or missing entry points.

Java has finite integer semantics: `int` addition can overflow. If a solver improperly uses unbounded mathematical integers, it might report UNSAT for a path Java actually takes. Thus evidence is not only “a powerful solver,” but also **whether the model matches Java**.

## 10. Narrow-Scope Questions Remain Solvable

Undecidability does not prevent developers from **designing problems to be decidable** or provable within a concrete scope.

### 10.1. Syntax and Type Checking

The Java compiler has finite rules to check syntax, types, and definite assignment per the language specification. A statement like:

```java
static int invalid(boolean flag) {
    int value;
    if (flag) {
        value = 10;
    }
    return value; // Compile error: not definitely assigned on all paths
}
```

is rejected for failing definite-assignment rules. No general halting problem solution is needed to conclude this. This example is not a “runtime bug let through by the compiler,” but a **compile error checked by static analysis**.

### 10.2. Finite Paths and Explicit Preconditions

```java
static int safeDivide(int total, int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must be nonzero");
    }
    return total / divisor;
}
```

Along the path to the division, `divisor != 0` has been checked; one can prove no `ArithmeticException` **from integer division by 0** is thrown at this statement. The conclusion does not say the method never throws exceptions (the guard throws intentionally), nor prove all other behaviors are correct.

### 10.3. Finite-State Model Checking

If we have a model with a **finite number of states**, state-traversal techniques can check reachability or suitable properties. In theory, exhaustive state exploration can yield complete conclusions **for that model**.

Yet real systems can produce massive state spaces from heap, thread counts, and interleavings; a finite model may omit parts of the environment or truncate input bounds. Therefore, “successfully model-checked” must always be accompanied by **model, bounds, and assumptions**.

### 10.4. Proofs Using Invariants or Contracts

Instead of asking a tool to infer everything automatically, developers can supply:

- **Precondition:** valid inputs.
- **Postcondition:** conditions the result must satisfy if the function returns.
- **Loop invariant:** what always holds at the start of loop iterations.
- **Ranking function/variant:** a quantity in a well-ordered domain that decreases across loop iterations and helps prove termination when conditions are complete.

For instance, a loop on `i` from 0 to 100 can use invariant `0 <= i && i <= 100` and prove it is preserved. If a **termination proof** is needed, the loop condition and a suitably bounded progress measure must also be checked.

A verifier can check specific proof obligations if encoded in a solver-supported theory, or manual proofs may be added. A tool failing/refusing to solve an invariant does not by itself prove the program wrong.

## 11. Modeling Limits in Real-World Java

Beyond undecidability, a SAST report also depends on **the set of behaviors the analyzer can see**.

| Application Mechanism | Modeling Risk | Impact on Warnings |
|---|---|---|
| **Dynamic dispatch / interfaces** | May miss virtual call targets | Misses side effects, return values, or data paths |
| **Reflection / method handles** | Call/field targets determined at runtime | Call graph or heap model misses edges |
| **Dependency injection, proxies, AOP** | Framework instantiates objects and wraps calls | Misreads preconditions, transactions, validation, or callbacks |
| **JNI / native code** | Semantics of non-Java libraries unseen | Heap/file/network operations may go untracked |
| **Concurrency** | Many interleavings of accesses across threads | Races/deadlocks hard to check, models may have to approximate |
| **I/O, DB, filesystem, network** | Behavior affected by environment | Cannot determine runtime state from one method's code alone |
| **Generated code / bytecode transforms** | Actual executed code differs from pre-processed source | Must analyze the right build phase and artifacts |
| **Wrong API model version** | Nullness, exception, or security contracts differ from assumptions | Can cause both FP and FN |

For instance, `@Transactional` in Spring **does not mean Java automatically guarantees a transaction** for every method call. Proxying mechanisms, internal calls `this.method()`, transaction manager configuration, and other interception details affect behavior. An analysis treating the annotation as an unconditional guarantee may **miss real risks**.

Similarly, `@NotNull` or `@Valid` does not cause every Java call to be validated automatically; one must know which tool/runtime processes the annotation and on **which call paths**. This is a **model/contract** issue, distinct from undecidability theorems.

## 12. How to Read “Safe,” “Possibly Buggy,” and “Unknown” Conclusions

Some engines distinguish three result types instead of forcing everything into Yes/No:

| Conclusion | Responsible Reading |
|---|---|
| **Property proved** | Property proven **within the scope and assumptions** of the published model |
| **Potential issue** | An abstract path/pattern/state could not rule out the defect; feasibility assessment needed |
| **Concrete witness reproduced** | Behavior executed and observed on a specific build/input |
| **Inconclusive / unknown** | Insufficient information, budget exhausted, or solver inconclusive |
| **No findings** | No warnings from executed rules/scope; **does not** mean “zero bugs” |
| **Suppressed** | Warning filtered by policy; does not by itself reflect safe code |

Even a “proved” conclusion cannot be separated from its **premises**: Java version, analyzed bytecode, entry point list, concurrency assumptions, library summaries, and environment. A valid proof on a flawed model may still fail to apply to the real system.

### Example Illustrating a False Positive from Ignoring Branches

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

A tool seeing only that the `String` parameter “may be null” and warning at `length()` without accounting for the `return` branch can produce a **false positive**. A reasonable path-aware CFG analysis knows paths reaching `length()` have `input != null`.

One need not invoke undecidability theory to explain this warning: the proximate cause may be **insufficient path sensitivity**. Knowing undecidability helps users understand why tools must bound approximations, yet handling a specific warning still relies on **concrete data paths, conditions, and assumptions**.

## 13. Workflow for Handling Warnings in IDEs, Builds, and CI

When a static analyzer reports an issue in a Java project, a useful workflow is:

1. **Identify the exact property:** is the warning NPE, resource leak, SQL injection, unreachable code, data race, or just style? Do not apply one evidence standard to every kind.
2. **Trace the path to the defect site:** inspect sources, sinks, variables, fields, CFG branches, and call paths involved. Read stack/path traces if provided by the tool.
3. **Determine conclusion strength:** mere pattern match, over-approximation, solver SAT, replayed witness, or completed proof?
4. **Check assumptions:** entry points, valid inputs, frameworks, library versions, build config, Java numeric types, aliasing/concurrency.
5. **Seek a counterexample or local proof:** write boundary unit tests, integration tests, fuzzing, or reason from invariants/contracts.
6. **Fix root causes when evidence confirms:** add proper checks, replace unsafe APIs, manage resources, isolate mutable state, or strengthen contracts.
7. **If a justified false positive:** record a brief explanation, narrow suppression to the relevant line/rule; avoid disabling a broad warning category.
8. **If unverified:** keep status **unknown/unverified** with known limits, rather than arbitrarily marking it safe or definitely buggy.

### Dividing Responsibilities Across Tool Layers

| Layer | Value Typically Provided | What Not to Expect |
|---|---|---|
| **IDE** | Early feedback on types, nullness, patterns, and small paths | Full runtime analysis with all dependencies at zero cost |
| **Compiler/build** | Clear language errors, configured source/bytecode rules | Proving the system free of all runtime bugs |
| **SAST in CI** | Cross-function data tracking, source–sink checks, prioritized alerts | Zero false positives or missing no runtime paths |
| **Unit/integration tests** | Observed evidence on concrete inputs | Covering all values/branches/conditions outside test scope |
| **Fuzzing/concolic** | Finding inputs triggering real behaviors, expanding coverage | Proving safety merely because no crash was found |
| **Conditional formal proof** | Strong guarantees for stated properties when premises hold | Automatically proving everything about arbitrary applications |

Java tools like PMD, Error Prone, SpotBugs, or specialized SAST engines have **different models, scopes, and rules**. Do not assign uniform “sound” or “complete” guarantees across all tools. When configuring CI, verify **specific rules**, scanned file/bytecode classes, modeled libraries and frameworks, and analysis budgets.

A pipeline should retain a **baseline**, analyzer version, new warnings, evidence-backed triage decisions, and regression tests for reproduced bugs. Generating no new warnings is a useful signal, **not a theorem proving the project completely safe**.

## 14. When Should a Guarantee Be Trusted?

A guarantee claim is valuable when five questions can be answered clearly:

| Question | Example of a Good Answer |
|---|---|
| **Which property is guaranteed?** | “`null` cannot be dereferenced at this `name.length()` call on modeled paths.” |
| **Over which code scope?** | “Java module X, bytecode from commit Y, entry point public handler Z.” |
| **Based on which premises?** | “Input `name` passed through `Objects.requireNonNull` on all paths to the call; no reassignment.” |
| **What might the tool have missed?** | “Native calls and reflection in out-of-scope branches are not modeled.” |
| **Is there cross-checking evidence?** | “CFG/proof path, boundary tests, and configuration snapshot available.” |

If these questions cannot be answered, do not present “SAST proved the code safe” to development or security teams. More accurate wording is “No defects in category A were found within analysis scope B under assumptions C.”

**Do not turn undecidability into an excuse for unsafe code.** Even though no perfect general analyzer can exist, developers can still write clear guards, use APIs with strong contracts, avoid unnecessary shared state, and design systems so important properties are **easy to check**.

## 15. Misconceptions to Avoid

| Misconception | More Accurate Statement |
|---|---|
| “Undecidability means machines cannot detect bugs.” | Only that no **general, always-halting, always-correct** algorithm exists for the entire undecidable class. |
| “Every program property is undecidable.” | Syntax checks, type checks, and many properties on restricted models are decidable. |
| “Anything flagged by a static analyzer is definitely a bug.” | A *may* warning can be a false positive due to approximation. |
| “Zero warnings means zero bugs.” | Could result from rule limits, call paths, model gaps, budgets, or false negatives. |
| “Solver returning SAT means runtime threw an exception.” | SAT proves a **formula** has a solution, not that it has been replayed on real Java. |
| “UNSAT on a few paths means the whole program is safe.” | One must prove relevant buggy paths were covered and the model is accurate. |
| “Removing widening solves the problem.” | Can prevent convergence or make analysis too slow, and cannot overcome undecidability. |
| “Faster hardware makes undecidable problems decidable.” | Speed only improves costs of existing algorithms; it does not create a nonexistent general decider. |
| “A specific problem is hard, so it must be undecidable.” | Computational hardness differs from lacking an always-right/always-halting algorithm. |
| “Rice's theorem proves every SAST rule is undecidable.” | Rice has a specific semantic scope; many syntactic/type rules are decidable. |
| “Suppressing fixes the bug.” | Suppression alters the report, not program behavior. |

## 16. Self-Check Exercises

**Exercise 1 — Decision Questions.** Classify two requests: (a) “Find every occurrence of the word `while` in a finite source file”; (b) “Given an arbitrary program and arbitrary input, always determine whether the program halts.” Why do the answers differ?

**Exercise 2 — Reduction to NPE.** A method simulates an arbitrary machine and only then dereferences `null`. If a tool returns the right Yes/No answer to “is the NPE line reachable?” for **every** method of this form, which problem would it solve?

**Exercise 3 — Soundness.** A nullness analysis covers all possibilities in the model and reports `MAYBE_NULL` at a call. Can we conclude an NPE definitely occurs? When can we prove **no NPE from a null receiver**?

**Exercise 4 — Finite Problem.** A system is bounded strictly to 20 states with a complete state transition diagram. Is reachability of a bad state decidable? What might still make applying this to a real Java application difficult?

**Exercise 5 — Distinguishing Complexity.** A loop-free program has 30 independent conditions. A symbolic executor times out due to too many paths. Is that proof that this specific problem is undecidable?

**Exercise 6 — Self-Checking a Java Defect.**

```java
static int read(String text) {
    if (text == null) {
        return -1;
    }
    return text.length();
}
```

If a tool still reports NPE at `text.length()`, what information should be checked before concluding it is a true positive or false positive?

**Exercise 7 — SAT and Replay.** A tool generates input `items=1` allowing division `total/(items-1)` and reports SAT. Why should one not yet record “runtime bug confirmed”? After which step can one say a behavior actually occurred?

**Exercise 8 — Guarantee Scope.** Which report phrasing is more accurate: “This codebase is completely safe,” or “No new warnings for enabled rules on modules scanned in CI”? Why?

### Suggested Answers

1. (a) **Decidable**: finite file scan. (b) **Undecidable** in the general halting-problem model; no algorithm both always terminates and is always right across all program–input pairs.
2. It would decide the **halting problem**: the simulated machine halts if and only if the program reaches the `null` dereference (under the exact-simulation assumption with no other exit paths).
3. No. `MAYBE_NULL` means the possibility was not ruled out. One can prove no NPE from a null receiver if on every path to the call, the reference is definitely `NON_NULL` and the model accurately covers all relevant effects.
4. **Yes**, finite states can be traversed. A real Java application may have enormous state/heap/interleaving counts or a model omitting environment interactions, making practical full coverage hard.
5. **No**. This is primarily a **complexity and budget** difficulty (*path explosion*), not proof that the problem under consideration is undecidable.
6. Check the CFG: the `text == null` branch returns early; the condition reaching `length()` is `text != null`. Check whether the tool analyzes paths, parameter values, side effects, and code scope accurately.
7. SAT is a solution to symbolic constraints, without runtime observation. **Replay** the input on the corresponding build/harness, confirm the exact path and exception; then compare against specifications before confirming a bug.
8. The second phrasing is scope-accurate and verifiable. Zero new warnings does not cover all bugs, all library versions, all runtime inputs, or disabled rules.

**Remember:** Undecidability does not mean **programs cannot be analyzed**, but rather that **no general, always-halting, always-accurate decider can exist** for semantic problems like the halting problem. Java static analysis is valuable because it knows how to **bound scope**, **approximate behavior**, and **clarify evidence**. When using SAST in an IDE, build, or CI, distinguish theoretical limits from cost/modeling difficulties, and always read warnings alongside their stated conditions, precision, and limits.
